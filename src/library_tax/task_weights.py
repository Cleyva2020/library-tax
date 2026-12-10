"""Weights that look at the task, on the positive control (the addendum in PREDICTIONS.md): by
the shape of the examples, or by library use, which no real system could know (a reference)."""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from library_tax.analysis import RESULTS, Data, boot, cost, jsonl, ratio
from library_tax.controls import control_tasks
from library_tax.experiment import BUDGET, DATA, N_CONTROL, _search, folds_of, parallel, record
from library_tax.grids import Task, load_tasks
from library_tax.library import rewrite, symbol_counts
from library_tax.programs import inline, nodes, parse
from library_tax.search import BASE, make_grammar

WEIGHTINGS, ORDERS, WORKERS, MIN_GROUP = ("uniform", "usage", "by shape", "by use"), 5, 4, 5
PATH = RESULTS / "task_weights.jsonl"


def shape(task: Task) -> str:
    """'larger', 'same' or 'smaller': output against input area, by majority of the examples."""
    (top, n), *rest = Counter(int(np.sign(o.size - i.size)) for i, o in task.train).most_common()
    return "same" if top == 0 or (rest and rest[0][1] == n) else ("smaller", "larger")[top > 0]


def training(data: Data) -> dict[int, tuple[dict, dict, dict]]:
    """fold -> ({task: (base program, program at the MDL stop)}, library, {task: use})."""
    last: dict = defaultdict(dict)
    for r in data.records:  # in wake order, so a later fit replaces an earlier one
        if r["source"] == "positive" and r["stage"].startswith("wake") and r["fit"]:
            last[r["fold"]][r["task"]] = r
    out = {}
    for fold, found in sorted(last.items()):
        spec = data.runs["positive", fold]
        libs = [{}] + [{f: parse(b) for f, b in h["library"].items()} for h in spec["history"]]
        steps = [[inline(parse(r["program"]), libs[int(r["stage"][4:])]) for r in found.values()]]
        library = {f"f{i + 1}": parse(b) for i, b in enumerate(spec["library"][: spec["k_mdl"]])}
        for name, body in library.items():
            steps.append([rewrite(p, name, body) for p in steps[-1]])
        if any(dict(symbol_counts(c)) != spec["counts"][k] for k, c in enumerate(steps)):
            raise ValueError(f"rebuilt training corpus disagrees with runs.json in fold {fold}")
        programs = dict(zip(found, zip(steps[0], steps[-1], strict=True), strict=True))
        use = {n: any(m[0] in library for m in nodes(p)) for n, (_, p) in programs.items()}
        out[fold] = programs, library, {n: "uses" if u else "free" for n, u in use.items()}
    return out


def run(budget: int = BUDGET) -> None:
    """Search every held-out task with its own group's weights, in five tie-break orders."""
    data, made = Data(), control_tasks("positive", load_tasks(DATA / "training"), N_CONTROL, 1)
    tasks = {t.name: t for t, _ in made}
    fold_of, shapes = folds_of(list(tasks.values())), {n: shape(t) for n, t in tasks.items()}
    jobs, meta = [], []
    for fold, (programs, library, use) in training(data).items():
        for name in sorted(n for n in tasks if fold_of[n] == fold):
            own = "uses" if data.uses_library("positive", name) else "free"
            for w, groups, group in (("by shape", shapes, shapes[name]), ("by use", use, own)):
                members = [n for n in programs if groups[n] == group]
                members = members if len(members) >= MIN_GROUP else list(programs)
                for i, lib in enumerate(({}, library)):
                    grammar = make_grammar(lib, symbol_counts([programs[n][i] for n in members]))
                    jobs += [(tasks[name], grammar, budget, o) for o in range(ORDERS)]
                    meta += [(fold, len(lib), w, group, grammar, name, o) for o in range(ORDERS)]
    with ProcessPoolExecutor(WORKERS) as pool:
        found = parallel(_search, jobs, pool)
    with open(PATH, "w") as out:
        for (fold, k, w, group, grammar, name, o), r in zip(meta, found, strict=True):
            rec = record("positive", fold, "task weights", k, w, tasks[name], grammar, r, {})
            out.write(json.dumps(rec | dict(group=group, tiebreak=o)) + "\n")


def measures(tax: dict, save: dict, n: int) -> dict:
    """One tie-break order: costs, savings, each refund with the bits it gives back, A1, A2."""
    u, usage, m = tax["uniform"], tax["usage"], {}
    for w in WEIGHTINGS:
        m[f"{w}, cost"], m[f"{w}, saving"] = boot(np.mean, tax[w], n=n), boot(np.mean, save[w], n=n)
        if w != "uniform":
            m[f"{w}, given back"] = boot(np.mean, u - tax[w], n=n)
            m[f"{w}, refund"] = boot(ratio, u, tax[w], n=n)
    m["A1"] = boot(lambda x, y, z: ratio(x, z) - ratio(x, y), u, usage, tax["by shape"], n=n)
    m["A1 in bits"] = boot(np.mean, usage - tax["by shape"], n=n)
    m["A2"] = boot(np.mean, save["by shape"] - save["usage"], n=n)
    return m


def summary(data: Data) -> dict:
    """The original order with 95% intervals, ranges over five orders, verdicts, mean bits."""
    cell: dict = defaultdict(dict)  # (order, task) -> (weighting, library cell?) -> record
    for r in jsonl(RESULTS / "tiebreaks.jsonl") + jsonl(PATH):
        cell[r["tiebreak"], r["task"]][r["weighting"].replace("learned", "usage"), r["k"] > 0] = r
    free, uses, per = data.tasks("positive", "free"), data.tasks("positive", "uses"), []
    for o in range(ORDERS):
        c = {t: cell[o, t] for t in free + uses}
        d = {t: {w: cost(v[w, True]) - cost(v[w, False]) for w in WEIGHTINGS} for t, v in c.items()}
        kept = [t for t in free if c[t]["uniform", False]["fit"] or c[t]["uniform", True]["fit"]]
        tax = {w: np.array([d[t][w] for t in kept]) for w in WEIGHTINGS}
        save = {w: -np.array([d[t][w] for t in uses]) for w in WEIGHTINGS}
        per.append(measures(tax, save, 10_000 if o == 0 else 1))
    for k, v in per[0].items():
        v["range"] = [min(p[k]["est"] for p in per), max(p[k]["est"] for p in per)]
    a1, a2, a3 = (per[0][k] for k in ("A1", "A2", "by use, refund"))
    verdicts = dict(
        A1=verdict(a1["est"] >= 0.2 and a1["lo"] > 0, a1["hi"] < 0.2),
        A2=verdict(a2["lo"] > -0.25, a2["hi"] < -0.25),
        A3=verdict(a3["est"] >= 0.5 and a3["lo"] > 0, a3["hi"] < 0.5),
    )
    mean_bits = {
        f"{w}, {x}": float(np.mean([cost(cell[0, t][w, x == "library"]) for t in free + uses]))
        for w in WEIGHTINGS
        for x in ("base", "library")
    }
    return dict(measures=per[0], verdicts=verdicts, mean_bits=mean_bits, folds=folds(data))


def verdict(confirmed: bool, refuted: bool) -> str:
    return "confirmed" if confirmed else "refuted" if refuted else "inconclusive"


def folds(data: Data) -> list[dict]:
    """Per training fold: tasks by shape and use, MI and H(use) in bits, abstraction share."""
    shapes = {r["task"]: r["group"] for r in jsonl(PATH) if r["weighting"] == "by shape"}
    out = []
    for fold, (programs, library, use) in training(data).items():
        sh, us, k = [shapes[n] for n in programs], list(use.values()), len(library)
        share = {}
        for groups in (shapes, use):
            for g in sorted({groups[n] for n in programs}):
                c = symbol_counts([p for n, (_, p) in programs.items() if groups[n] == g])
                share[g] = sum(c[f"f{i + 1}"] + 1 for i in range(k)) / (c.total() + len(BASE) + k)
        tasks = {f"{s}, {u}": c for (s, u), c in sorted(Counter(zip(sh, us, strict=True)).items())}
        out.append(dict(fold=fold, k=k, tasks=tasks, share=share, mi=info(sh, us), h=info(us, us)))
    return out


def info(xs: list, ys: list) -> float:
    """Mutual information in bits (the entropy when xs is ys)."""
    n, joint, px, py = len(xs), Counter(zip(xs, ys, strict=True)), Counter(xs), Counter(ys)
    return sum(c / n * math.log2(c * n / (px[x] * py[y])) for (x, y), c in joint.items())


if __name__ == "__main__":
    run()
