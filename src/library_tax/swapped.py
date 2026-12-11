"""By-use weights given to the wrong group (PREDICTIONS.md, third addendum).

Each held-out positive-control task is searched with the library at the MDL stop and the by-use
weights of the group it does not belong to, in five tie-break orders. Beside the by-use arm
(right group) and usage weights (no group), this prices one routing mistake in each direction
and gives the misrouting rate at which a recogniser stops beating context-free weights.

`run` writes results/swapped.jsonl; `summary` and `section` read results/ only.
"""

from __future__ import annotations

import json
from collections import defaultdict

import numpy as np

from library_tax.analysis import RESULTS, Data, cost, jsonl
from library_tax.controls import control_tasks
from library_tax.experiment import BUDGET, DATA, N_CONTROL, folds_of, record
from library_tax.grids import load_tasks
from library_tax.library import symbol_counts
from library_tax.search import Grammar, make_grammar, search
from library_tax.task_weights import MIN_GROUP, ORDERS, training

PATH = RESULTS / "swapped.jsonl"
OTHER = {"uses": "free", "free": "uses"}
N_BOOT = 10_000


def group_grammar(programs: dict, library: dict, groups: dict, group: str) -> Grammar:
    """The by-use arm's library-cell weights for one group: add-one unigram counts of the
    group's training programs at the MDL stop, or of all of them if the group is too small."""
    members = [n for n in programs if groups[n] == group]
    members = members if len(members) >= MIN_GROUP else list(programs)
    return make_grammar(library, symbol_counts([programs[n][1] for n in members]))


def run(budget: int = BUDGET) -> None:
    """Search every held-out task with the other group's weights, in five orders, serially."""
    data, made = Data(), control_tasks("positive", load_tasks(DATA / "training"), N_CONTROL, 1)
    tasks = {t.name: t for t, _ in made}
    fold_of = folds_of(list(tasks.values()))
    with open(PATH, "w") as out:
        for fold, (programs, library, use) in training(data).items():
            for name in sorted(n for n in tasks if fold_of[n] == fold):
                own = "uses" if data.uses_library("positive", name) else "free"
                grammar = group_grammar(programs, library, use, OTHER[own])
                for o in range(ORDERS):
                    r = search(tasks[name], grammar, budget, o)
                    rec = record(
                        "positive", fold, "swapped", len(library), "by use, swapped",
                        tasks[name], grammar, r, {},
                    )  # fmt: skip
                    out.write(json.dumps(rec | dict(group=OTHER[own], own=own, tiebreak=o)) + "\n")


def measures(right: np.ndarray, usage: np.ndarray, swapped: np.ndarray, uses: np.ndarray) -> dict:
    """Per-task library-cell costs (bits, averaged over orders) under the right group's
    weights, usage weights and the wrong group's weights; `uses` marks library-using tasks.

    G: usage minus right on library-free tasks. L: swapped minus right on library-using tasks.
    The other way round: swapped minus usage on library-free tasks (loss), usage minus right on
    library-using tasks (gain). q*: misrouting rate, applied to every task, at which the mean
    over all tasks equals usage weights'. q* (uses only): the same when only library-using
    tasks are misrouted.
    """
    free = ~uses
    c_right, c_usage, c_swapped = right.mean(), usage.mean(), swapped.mean()
    g = (usage[free] - right[free]).mean()
    big_l = (swapped[uses] - right[uses]).mean()
    out = dict(
        G=g,
        L=big_l,
        L_minus_G=big_l - g,
        free_loss=(swapped[free] - usage[free]).mean(),
        uses_gain=(usage[uses] - right[uses]).mean(),
        C_right=c_right,
        C_usage=c_usage,
        C_swapped=c_swapped,
        q_star=(c_usage - c_right) / (c_swapped - c_right),
        q_star_uses=(c_usage - c_right) * len(right) / (swapped[uses] - right[uses]).sum(),
    )
    return {k: float(v) for k, v in out.items()}


def _interval(draws: list[dict], est: dict, n: int) -> dict:
    out = {}
    for k, v in est.items():
        lo, hi = np.nanpercentile([d[k] for d in draws], [2.5, 97.5])
        out[k] = dict(est=v, lo=float(lo), hi=float(hi), n=n)
    return out


def boot_measures(arrays: tuple, folds: np.ndarray, n: int = N_BOOT) -> dict:
    """`measures` with 95% percentile intervals over tasks (the repo's seed and draw) and over
    folds."""
    est, m = measures(*arrays), len(arrays[0])
    idx = np.random.default_rng(0).integers(0, m, size=(n, m))
    tasks = _interval([measures(*(a[i] for a in arrays)) for i in idx], est, m)
    labels = np.unique(folds)
    members = [np.flatnonzero(folds == f) for f in labels]
    rng, draws = np.random.default_rng(0), []
    for _ in range(n):
        i = np.concatenate([members[j] for j in rng.integers(0, len(labels), len(labels))])
        draws.append(measures(*(a[i] for a in arrays)))
    return dict(tasks=tasks, folds=_interval(draws, est, len(labels)))


def verdicts(t: dict) -> dict:
    """R1 and R2 by the third addendum's rules, on the intervals over tasks."""

    def rule(lo: float, hi: float, bound: float, above: bool) -> str:
        if (lo > bound) if above else (hi < bound):
            return "confirmed"
        if (hi < bound) if above else (lo > bound):
            return "refuted"
        return "inconclusive"

    return dict(
        R1=rule(t["L_minus_G"]["lo"], t["L_minus_G"]["hi"], 0.0, above=True),
        R2=rule(t["q_star"]["lo"], t["q_star"]["hi"], 0.2, above=False),
    )


def library_costs(data: Data) -> tuple[list[str], dict, list[dict]]:
    """Positive-control tasks, each one's library-cell cost under the right group's by-use
    weights, usage weights and the wrong group's, averaged over the five orders, and the
    swapped records."""
    lib: dict = defaultdict(dict)  # (weighting, task) -> order -> record
    for r in jsonl(RESULTS / "tiebreaks.jsonl"):
        if r["k"] > 0 and r["weighting"] == "learned":
            lib["usage", r["task"]][r["tiebreak"]] = r
    for r in jsonl(RESULTS / "task_weights.jsonl"):
        if r["k"] > 0 and r["weighting"] == "by use":
            lib["right", r["task"]][r["tiebreak"]] = r
    swapped = jsonl(PATH)
    for r in swapped:
        lib["swapped", r["task"]][r["tiebreak"]] = r
    tasks = data.tasks("positive")
    costs = {
        w: np.array([np.mean([cost(lib[w, t][o]) for o in range(ORDERS)]) for t in tasks])
        for w in ("right", "usage", "swapped")
    }
    return tasks, costs, swapped


def summary(data: Data) -> dict:
    """Library-cell costs per task averaged over the five orders, the measures and verdicts."""
    tasks, costs, swapped = library_costs(data)
    arrays = tuple(costs[w] for w in ("right", "usage", "swapped"))
    uses = np.array([data.uses_library("positive", t) for t in tasks])
    folds = np.array([data.cell("positive", t, "base/uniform")["fold"] for t in tasks])
    b = boot_measures((*arrays, uses), folds)
    return dict(
        n=len(tasks),
        n_uses=int(uses.sum()),
        unfit=sum(not r["fit"] for r in swapped),
        searches=len(swapped),
        measures=b,
        verdicts=verdicts(b["tasks"]),
    )


def section(s: dict) -> str:
    """The third addendum's results for results/report.md."""
    t, f, v = s["measures"]["tasks"], s["measures"]["folds"], s["verdicts"]

    def show(k: str) -> str:
        a, b = t[k], f[k]
        return (
            f"{a['est']:.2f} [{a['lo']:.2f}, {a['hi']:.2f}], folds [{b['lo']:.2f}, {b['hi']:.2f}]"
        )

    out = ["", "## By-use weights given to the wrong group (third addendum)", ""]
    out += ["Positive control, registered in PREDICTIONS.md before the searches ran. Library at "]
    out[-1] += (
        "the MDL stop; each task's log2 E averaged over five tie-break orders; tasks not fit "
    )
    out[-1] += f"count as 17 bits. {s['n']} tasks, {s['n_uses']} library-using; {s['unfit']} of "
    out[-1] += (
        f"{s['searches']} swapped searches did not fit. 95% intervals over tasks, then folds."
    )
    out += [""]
    rows = (
        ("G: library-free tasks, usage minus right group (bits)", "G"),
        ("L: library-using tasks, wrong group minus right group (bits)", "L"),
        ("L - G", "L_minus_G"),
        ("library-free tasks, wrong group minus usage (bits)", "free_loss"),
        ("library-using tasks, usage minus right group (bits)", "uses_gain"),
        ("mean over all tasks: right group", "C_right"),
        ("mean over all tasks: usage weights", "C_usage"),
        ("mean over all tasks: wrong group", "C_swapped"),
        ("q*: break-even misrouting rate, every task", "q_star"),
        ("q*: break-even misrouting rate, library-using tasks only", "q_star_uses"),
    )
    out += [f"- {label}: {show(k)}" for label, k in rows]
    out += ["", "| | prediction | observed | verdict |", "|---|---|---|---|"]
    out += [f"| R1 | L - G above 0 | {show('L_minus_G')} | {v['R1']} |"]
    out += [f"| R2 | q* below 0.20 | {show('q_star')} | {v['R2']} |"]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    run()
