"""Analyses added after the results (PREDICTIONS.md, second addendum).

On the positive control: the refund averaged over the five tie-break orders, with intervals over
tasks and over folds; the cost on tasks whose generating program uses no recovered hidden
abstraction; the change in program length; the cost counted in primitive operations; and the
learned cost split into the abstractions' weight and the reweighting of the base ops. On the
negative control: the cost on tasks whose generating program contains no abstraction body. On
ARC: the library-using tasks whose program is right, and what the library adds on evaluation
beyond learned weights.

`run` repeats the searches these need (seconds) into results/after_results.jsonl; `summary`
and `section` read results/ only.
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import contextmanager

import numpy as np

from library_tax.analysis import (
    LOG2B,
    RESULTS,
    Data,
    boot,
    cost,
    fmt,
    jsonl,
    ratio,
    t_interval,
)
from library_tax.controls import control_tasks
from library_tax.experiment import BUDGET, DATA, N_CONTROL, folds_of
from library_tax.grids import BINARY, UNARY, Task, colour_feasible, load_tasks
from library_tax.library import match
from library_tax.programs import nodes, parse
from library_tax.search import Grammar, make_grammar, search
from library_tax.task_weights import WEIGHTINGS, taxes

PATH = RESULTS / "after_results.jsonl"
ORDERS, FORCED_K = 5, 6
HIDDEN_NAMES = ("mirror_h", "mirror_v", "rot90", "rot180", "tile_h", "tile_v")


@contextmanager
def counting_ops() -> Iterator[list[int]]:
    """Count every call of a primitive grid op (one call per op per grid) while inside."""
    calls, saved = [0], (dict(UNARY), dict(BINARY))

    def counted(f):
        def g(*args):
            calls[0] += 1
            return f(*args)

        return g

    for table in (UNARY, BINARY):
        for name, f in list(table.items()):
            table[name] = counted(f)
    try:
        yield calls
    finally:
        UNARY.update(saved[0])
        BINARY.update(saved[1])


def search_ops(task: Task, grammar: Grammar, budget: int, tiebreak: int = 0) -> tuple:
    """A search and its cost in primitive operations: op calls per training input, plus one
    for the leaf. A search without abstractions costs exactly its evaluations."""
    with counting_ops() as calls:
        r = search(task, grammar, budget, tiebreak)
    ops = calls[0] / len(task.train) + 1 if colour_feasible(task) else r.evals
    return r, ops


def zeroed(library: dict, counts: Counter) -> Grammar:
    """Learned weights with every abstraction's count set to zero (add-one gives it
    1/(T+N)); the base ops keep their counts in the rewritten corpus."""
    return make_grammar(library, Counter({s: n for s, n in counts.items() if s not in library}))


def run(budget: int = BUDGET) -> None:
    """Library searches at the MDL stop with an op counter (original order), and the
    zeroed-abstraction library on the library-free tasks in five orders."""
    data = Data()
    made = control_tasks("positive", load_tasks(DATA / "training"), N_CONTROL, 1)
    tasks = {t.name: t for t, _ in made}
    fold = folds_of(list(tasks.values()))
    free = set(data.tasks("positive", "free"))
    out = []
    for f in range(5):
        spec = data.runs["positive", f]
        k = spec["k_mdl"]
        library = {f"f{i + 1}": parse(b) for i, b in enumerate(spec["library"][:k])}
        grammars = {
            "uniform": make_grammar(library),
            "learned": make_grammar(library, Counter(spec["counts"][k])),
            "zeroed": zeroed(library, Counter(spec["counts"][k])),
        }
        for name in sorted(n for n in tasks if fold[n] == f):
            for w in ("uniform", "learned"):
                r, ops = search_ops(tasks[name], grammars[w], budget)
                stored = data.cell("positive", name, f"lib/{w}")
                if r.evals != stored["evals"]:
                    raise ValueError(f"{name} {w}: rerun disagrees with searches.jsonl")
                rec = dict(kind="ops", task=name, fold=f, k=k, weighting=w, tiebreak=0)
                out.append(rec | dict(fit=r.program is not None, evals=r.evals, ops=ops))
            if name not in free:
                continue
            for o in range(ORDERS):
                r = search(tasks[name], grammars["zeroed"], budget, o)
                rec = dict(kind="zeroed", task=name, fold=f, k=k, weighting="zeroed", tiebreak=o)
                out.append(rec | dict(fit=r.program is not None, evals=r.evals, ops=None))
    with open(PATH, "w") as fh:
        fh.writelines(json.dumps(x) + "\n" for x in out)


def boot_clusters(stat, groups: np.ndarray, *arrays: np.ndarray, n: int = 10_000) -> dict:
    """Estimate and 95% percentile interval, resampling whole groups with replacement."""
    labels = np.unique(groups)
    members = [np.flatnonzero(groups == g) for g in labels]
    rng = np.random.default_rng(0)
    draws = []
    for _ in range(n):
        idx = np.concatenate([members[i] for i in rng.integers(0, len(labels), len(labels))])
        draws.append(stat(*(a[idx] for a in arrays)))
    lo, hi = np.nanpercentile(np.array(draws, dtype=float), [2.5, 97.5])
    return dict(est=float(stat(*arrays)), lo=float(lo), hi=float(hi), n=len(labels))


def both_ways(stat, groups: np.ndarray, *arrays: np.ndarray) -> dict:
    """The same estimate with intervals over tasks and over folds."""
    return dict(tasks=boot(stat, *arrays), folds=boot_clusters(stat, groups, *arrays))


def hidden_in(program: str) -> set[str]:
    """Hidden abstractions named in a positive-control generating program."""
    return {n[0] for n in nodes(parse(program)) if n[0] in HIDDEN_NAMES}


def contains_body(program: str, bodies: list[str]) -> bool:
    """Whether some subtree of the program is an instance of one of the abstraction bodies."""
    tree = parse(program)
    return any(match(parse(b), n) is not None for b in bodies for n in nodes(tree))


def _orders(data: Data) -> dict:
    """Registered split, five orders: per-order refunds and the refund of each task's costs
    averaged over the orders, for every weighting, plus the saving on library-using tasks."""
    cell, _, per = taxes(data)
    kept = [set(k) for k, _, _ in per]
    tasks = sorted(set.intersection(*kept))
    fold = np.array([data.cell("positive", t, "base/uniform")["fold"] for t in tasks])
    m = {
        w: np.array([[dict(zip(k, tax[w], strict=True))[t] for k, tax, _ in per] for t in tasks])
        for w in WEIGHTINGS
    }
    avg = {w: m[w].mean(axis=1) for w in WEIGHTINGS}
    out: dict = dict(n=len(tasks), n_by_order=[len(k) for k in kept], folds=len(set(fold)))
    out["uniform"] = both_ways(np.mean, fold, avg["uniform"])
    out["uniform"]["by_order"] = m["uniform"].mean(axis=0).tolist()
    for w in WEIGHTINGS[1:]:
        out[w] = dict(
            by_order=[ratio(m["uniform"][:, o], m[w][:, o]) for o in range(ORDERS)],
            cost=both_ways(np.mean, fold, avg[w]),
            refund=both_ways(ratio, fold, avg["uniform"], avg[w]),
            given_back=both_ways(np.mean, fold, avg["uniform"] - avg[w]),
        )
    out["saving"] = {
        w: float(np.mean([s[w].mean() for _, _, s in per])) for w in ("uniform", "usage")
    }
    out["saving_by_order"] = [float(s["uniform"].mean()) for _, _, s in per]
    out["_cell"] = cell
    return out


def _generator_positive(data: Data, cell: dict) -> dict:
    """Tasks whose generating program uses no hidden abstraction their fold recovered."""
    program = {r["task"]: r["program"] for r in jsonl(RESULTS / "control_tasks.jsonl")}
    rows, folds = [], []
    for t in data.tasks("positive"):
        f = data.cell("positive", t, "base/uniform")["fold"]
        if hidden_in(program[t]) & set(data.runs["positive", f]["recovered"]):
            continue
        v = [cell[o, t] for o in range(ORDERS)]
        if not all(x["uniform", False]["fit"] or x["uniform", True]["fit"] for x in v):
            continue
        rows.append(
            [[cost(x[w, True]) - cost(x[w, False]) for x in v] for w in ("uniform", "usage")]
        )
        folds.append(f)
    a = np.array(rows)  # task, weighting, order
    u, lr = a[:, 0].mean(axis=1), a[:, 1].mean(axis=1)
    return dict(
        n=len(rows),
        uniform=boot(np.mean, u),
        learned=boot(np.mean, lr),
        refund=both_ways(ratio, np.array(folds), u, lr),
        refund_by_order=[ratio(a[:, 0, o], a[:, 1, o]) for o in range(ORDERS)],
    )


def _scope_positive(data: Data) -> dict:
    """What the registered library-free tasks are: generators, folds, programs seen in training."""
    program = {r["task"]: r["program"] for r in jsonl(RESULTS / "control_tasks.jsonl")}
    fold = {t: data.cell("positive", t, "base/uniform")["fold"] for t in data.tasks("positive")}
    free = data.tasks("positive", "free")
    rotations = {"rot90", "rot180"}
    seen = defaultdict(set)
    for t, f in fold.items():
        for g in range(5):
            if g != f:
                seen[g].add(program[t])
    missed = [
        t
        for t in free
        if not hidden_in(program[t]) & set(data.runs["positive", fold[t]]["recovered"])
    ]
    return dict(
        n=len(free),
        rotation_only=sum(hidden_in(program[t]) <= rotations for t in free),
        by_fold=[sum(fold[t] == f for t in free) for f in range(5)],
        none_recovered=len(missed),
        program_seen_in_training=sum(program[t] in seen[fold[t]] for t in free),
        program_seen_in_training_all=sum(program[t] in seen[fold[t]] for t in fold),
    )


def _generator_negative(data: Data) -> dict:
    """Negative control, forced library of six: the cost on every task, on tasks whose found
    program uses no abstraction (the report's split), and on tasks whose generating program
    contains none of the fold's six abstraction bodies."""
    program = {r["task"]: r["program"] for r in jsonl(RESULTS / "control_tasks.jsonl")}
    rows = []
    for t in data.tasks("negative"):
        h = data.held["negative", t]
        f = h[0, "uniform"]["fold"]
        if not (h[0, "uniform"]["fit"] or h[FORCED_K, "uniform"]["fit"]):
            continue
        bodies = data.runs["negative", f]["library"][:FORCED_K]
        used = h[FORCED_K, "uniform"]["uses_library"] or h[FORCED_K, "learned"]["uses_library"]
        du = cost(h[FORCED_K, "uniform"]) - cost(h[0, "uniform"])
        dl = cost(h[FORCED_K, "learned"]) - cost(h[0, "learned"])
        rows.append((contains_body(program[t], bodies), used, du, dl))
    a = np.array(rows, dtype=float)
    out = {}
    for name, keep in (
        ("all tasks", np.ones(len(a), bool)),
        ("found program uses no abstraction", a[:, 1] == 0),
        ("generating program contains no abstraction body", a[:, 0] == 0),
    ):
        tu, tl = a[keep, 2], a[keep, 3]
        out[name] = dict(
            uniform=boot(np.mean, tu), learned=boot(np.mean, tl), refund=boot(ratio, tu, tl)
        )
    counts = [
        data.runs["negative", f]["counts"][FORCED_K].get(f"f{i + 1}", 0)
        for f in range(5)
        for i in range(FORCED_K)
    ]
    out["training_uses"] = [min(counts), max(counts)]
    out["heldout_using"] = int(a[:, 1].sum())
    return out


def _length(data: Data) -> dict:
    """Change in the found program's length (bits), library minus base, on library-free tasks
    fit in all four cells, and the refund in length beside the refund in search."""
    rows = []
    for t in data.tasks("positive", "free"):
        c = {
            n: data.cell("positive", t, n)
            for n in ("base/uniform", "base/learned", "lib/uniform", "lib/learned")
        }
        if all(r["fit"] for r in c.values()):
            rows.append(
                (
                    c["lib/uniform"]["bits"] - c["base/uniform"]["bits"],
                    c["lib/learned"]["bits"] - c["base/learned"]["bits"],
                    cost(c["lib/uniform"]) - cost(c["base/uniform"]),
                    cost(c["lib/learned"]) - cost(c["base/learned"]),
                )
            )
    lu, ll, su, sl = np.array(rows).T
    return dict(
        uniform=boot(np.mean, lu),
        learned=boot(np.mean, ll),
        length_refund=boot(ratio, lu, ll),
        search_refund=boot(ratio, su, sl),
    )


def _ops(data: Data, recs: list[dict]) -> dict:
    """The original-order cost, saving and refund with each search priced in primitive ops."""
    ops = {(r["task"], r["weighting"]): r for r in recs if r["kind"] == "ops"}

    def op_cost(t: str, cell: str) -> float:
        rep, w = cell.split("/")
        if rep == "base":  # no abstractions: one op per evaluation
            return cost(data.cell("positive", t, cell))
        r = ops[t, w]
        return math.log2(r["ops"]) if r["fit"] else LOG2B

    out = {}
    for which in ("free", "uses"):
        ts = [t for t in data.tasks("positive", which)]
        ts = [
            t
            for t in ts
            if data.cell("positive", t, "base/uniform")["fit"]
            or data.cell("positive", t, "lib/uniform")["fit"]
        ]
        d = {
            w: (
                np.array(
                    [
                        cost(data.cell("positive", t, f"lib/{w}"))
                        - cost(data.cell("positive", t, f"base/{w}"))
                        for t in ts
                    ]
                ),
                np.array([op_cost(t, f"lib/{w}") - op_cost(t, f"base/{w}") for t in ts]),
            )
            for w in ("uniform", "learned")
        }
        out[which] = dict(
            evaluations={w: boot(np.mean, d[w][0]) for w in d},
            ops={w: boot(np.mean, d[w][1]) for w in d},
        )
        if which == "free":
            out[which]["refund"] = dict(
                evaluations=boot(ratio, d["uniform"][0], d["learned"][0]),
                ops=boot(ratio, d["uniform"][1], d["learned"][1]),
            )
            per = [ops[t, "uniform"]["ops"] / ops[t, "uniform"]["evals"] for t in ts]
            out[which]["ops_per_evaluation"] = boot(np.mean, np.array(per))
    return out


def _decomposition(data: Data, recs: list[dict], cell: dict) -> dict:
    """Per order: zeroed-abstraction library minus base (learned weights), and learned-weight
    library minus zeroed-abstraction library, on the registered library-free tasks."""
    z = {(r["tiebreak"], r["task"]): r for r in recs if r["kind"] == "zeroed"}
    free = data.tasks("positive", "free")
    out: dict = dict(base_reweighting=[], abstraction_weight=[])
    for o in range(ORDERS):
        v = [(cell[o, t], z[o, t]) for t in free]
        out["base_reweighting"].append(
            boot(np.mean, np.array([cost(r) - cost(c["usage", False]) for c, r in v]))
        )
        out["abstraction_weight"].append(
            boot(np.mean, np.array([cost(c["usage", True]) - cost(r) for c, r in v]))
        )
    hcat = []
    for f in range(5):
        spec = data.runs["positive", f]
        k = spec["k_mdl"]
        lib = {f"f{i + 1}": parse(b) for i, b in enumerate(spec["library"][:k])}
        g, b = zeroed(lib, Counter(spec["counts"][k])), make_grammar({}, Counter(spec["counts"][0]))
        hcat.append((g.cost["hcat"] / 8, b.cost["hcat"] / 8))
    out["hcat_bits"] = dict(zeroed=[h[0] for h in hcat], base_learned=[h[1] for h in hcat])
    return out


def _real(data: Data) -> dict:
    """ARC: library-using held-out tasks, which of them have a wrong program, and the saving
    on the others; on evaluation, tasks the library solves beyond learned weights alone."""
    uses = data.tasks("real", "uses")
    wrong = [
        t
        for t in uses
        if any(
            data.cell("real", t, c)["fit"]
            and not data.cell("real", t, c)["solved"]
            and data.cell("real", t, c)["uses_library"]
            for c in ("lib/uniform", "lib/learned")
        )
    ]
    right = [t for t in uses if t not in wrong]
    d = np.array(
        [
            cost(data.cell("real", t, "lib/uniform")) - cost(data.cell("real", t, "base/uniform"))
            for t in right
        ]
    )
    cells: dict = defaultdict(dict)
    for r in data.transfer:
        cells[f"{'base' if r['k'] == 0 else 'lib'}/{r['weighting']}"][r["task"]] = r["solved"]
    a, b = cells.get("base/learned", {}), cells.get("lib/learned", {})
    return dict(
        wrong=wrong,
        saving_right=t_interval(d),
        beyond_weights=sorted(t for t in a if b[t] and not a[t]),
        lost_to_weights=sorted(t for t in a if a[t] and not b[t]),
    )


def summary(data: Data) -> dict:
    recs = jsonl(PATH)
    orders = _orders(data)
    cell = orders.pop("_cell")
    return dict(
        orders=orders,
        scope=_scope_positive(data),
        generator_positive=_generator_positive(data, cell),
        generator_negative=_generator_negative(data),
        length=_length(data),
        ops=_ops(data, recs),
        decomposition=_decomposition(data, recs, cell),
        real=_real(data),
    )


def _pct(b: dict) -> str:
    return f"{100 * b['est']:.0f}% [{100 * b['lo']:.0f}, {100 * b['hi']:.0f}]"


def section(s: dict) -> str:
    """The analyses above for results/report.md."""
    o, sc, gp, gn = s["orders"], s["scope"], s["generator_positive"], s["generator_negative"]
    out = ["", "## Computed after the results (second addendum)", ""]
    out += ["All exploratory: none of these was registered before the results. Positive control "]
    out[-1] += "unless stated; refunds are 1 - mean learned cost / mean uniform cost."
    out += ["", f"**Five tie-break orders, registered split** ({o['n']} library-free tasks in "]
    out[-1] += f"every order, {o['folds']} folds). Each task's cost averaged over the orders; "
    out[-1] += "intervals resample tasks, then folds."
    by = ", ".join(f"{x:.2f}" for x in o["uniform"]["by_order"])
    out += ["", f"- uniform cost {fmt(o['uniform']['tasks'])}, folds {fmt(o['uniform']['folds'])};"]
    out[-1] += f" by order {by}"
    for w in WEIGHTINGS[1:]:
        v = o[w]
        by = ", ".join(f"{100 * x:.0f}%" for x in v["by_order"])
        out += [f"- {w}: cost {fmt(v['cost']['tasks'])}; refund {_pct(v['refund']['tasks'])}, "]
        out[-1] += f"folds {_pct(v['refund']['folds'])}; given back {fmt(v['given_back']['tasks'])}"
        out[-1] += f" bits, folds {fmt(v['given_back']['folds'])}; refund by order {by}"
    sv = ", ".join(f"{x:.2f}" for x in o["saving_by_order"])
    out += [f"- saving on library-using tasks, uniform weights, by order: {sv}; mean "]
    out[-1] += f"{o['saving']['uniform']:.2f}"
    out += ["", "**The library-free tasks.** "]
    out[-1] += f"{sc['n']} tasks; generating program uses only rotations: {sc['rotation_only']}; "
    out[-1] += f"by fold {sc['by_fold']}; no hidden abstraction of the generating program "
    out[-1] += f"recovered in the task's fold: {sc['none_recovered']}; generating program also "
    out[-1] += f"generates a training task of the fold: {sc['program_seen_in_training']} "
    out[-1] += f"(all held-out tasks: {sc['program_seen_in_training_all']} of 200)."
    out += ["", "**Split by the generator.** Positive: tasks whose generating program uses no "]
    out[-1] += (
        f"hidden abstraction their fold recovered, n={gp['n']}, costs averaged over the five "
    )
    out[-1] += f"orders: uniform {fmt(gp['uniform'])}, learned {fmt(gp['learned'])}, refund "
    out[-1] += f"{_pct(gp['refund']['tasks'])}, folds {_pct(gp['refund']['folds'])}; by order "
    out[-1] += ", ".join(f"{100 * x:.0f}%" for x in gp["refund_by_order"]) + "."
    out += [f"Negative, library of {FORCED_K} forced past MDL's stop (each abstraction used "]
    out[-1] += f"{gn['training_uses'][0]} to {gn['training_uses'][1]} times in its fold's training "
    out[-1] += f"corpus; {gn['heldout_using']} held-out tasks found a program that uses one):"
    for name in (
        "all tasks",
        "found program uses no abstraction",
        "generating program contains no abstraction body",
    ):
        v = gn[name]
        out += [f"- {name}, n={v['uniform']['n']}: uniform {fmt(v['uniform'])}, learned "]
        out[-1] += f"{fmt(v['learned'])}, refund {_pct(v['refund'])}"
    ln = s["length"]
    out += [
        "",
        f"**Program length** (library-free tasks fit in all four cells, n={ln['uniform']['n']}):",
    ]
    out[-1] += (
        f" the found program lengthens by {fmt(ln['uniform'])} bits with uniform weights and "
    )
    out[-1] += (
        f"{fmt(ln['learned'])} with learned weights, a refund of {_pct(ln['length_refund'])} "
    )
    out[-1] += f"in length against {_pct(ln['search_refund'])} in search on the same tasks."
    op = s["ops"]
    out += ["", "**Primitive operations** (original order; an abstraction candidate counts as "]
    out[-1] += "one evaluation but runs its body's ops; base searches cost one op per evaluation):"
    for which, label in (
        ("free", "cost to library-free tasks"),
        ("uses", "change on library-using tasks"),
    ):
        v = op[which]
        out += [
            f"- {label}, n={v['ops']['uniform']['n']}: uniform {fmt(v['evaluations']['uniform'])} "
        ]
        out[-1] += f"in evaluations, {fmt(v['ops']['uniform'])} in ops; learned "
        out[-1] += f"{fmt(v['evaluations']['learned'])}, {fmt(v['ops']['learned'])}"
    r = op["free"]["refund"]
    out += [f"- refund: {_pct(r['evaluations'])} in evaluations, {_pct(r['ops'])} in ops; ops per "]
    out[-1] += f"evaluation, library-free uniform searches: {fmt(op['free']['ops_per_evaluation'])}"
    dc = s["decomposition"]
    out += ["", "**Where the learned-weight cost comes from.** The library searched with learned "]
    out[-1] += "weights but every abstraction's count set to zero (the base ops keep their "
    out[-1] += "counts at the MDL stop), by order:"
    out += ["- minus base, learned weights (the base ops' reweighting): "]
    out[-1] += "; ".join(fmt(x) for x in dc["base_reweighting"])
    out += ["- learned-weight library minus it (the abstractions' weight): "]
    out[-1] += "; ".join(fmt(x) for x in dc["abstraction_weight"])
    hz, hb = dc["hcat_bits"]["zeroed"], dc["hcat_bits"]["base_learned"]
    out += [f"- hcat costs {min(hz):.2f} to {max(hz):.2f} bits in these weights against "]
    out[-1] += f"{min(hb):.2f} to {max(hb):.2f} in base learned weights"
    re_ = s["real"]
    out += [
        "",
        f"**ARC.** Library-using tasks with a wrong program: {', '.join(re_['wrong']) or 'none'};",
    ]
    out[-1] += f" saving on the other {re_['saving_right']['n']}, uniform weights, t-interval: "
    out[-1] += f"{fmt(re_['saving_right'])}. Evaluation, lib/learned against base/learned: gained "
    out[-1] += f"{', '.join(re_['beyond_weights']) or 'none'}, lost "
    out[-1] += f"{', '.join(re_['lost_to_weights']) or 'none'}."
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    run()
