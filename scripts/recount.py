"""Recount the registered predictions and the README's main table from the raw result files.

This is a second implementation of the numbers that `make reproduce` derives with the
`library_tax` package, and it shares no code with that package. It reads the search records in
results/, recomputes each statistic and interval from its definition in PREDICTIONS.md, prints it
beside the value stored in the committed summaries, and exits with status 1 on any mismatch.

Two conventions the registered text leaves open follow the reported values, and the other choice
is printed beside them for information. Bootstrap draws in which a ratio's denominator is zero are
left out (counted as minus infinity they would move the interval). The t interval for four
samples uses the table quantile 3.182, not the exact 3.18245.

Not covered, because the raw input is not in the repository:
- The outcome of each search (fit, evaluations, found program). Recomputing it means running the
  searches again (`make run`); the recount starts from those records.
- P0a, recovery of the planted abstractions: it is decided by running each learned abstraction on
  64 probe grids, which are not stored, and needs a grid interpreter, which this script leaves out.
- The router's fit behind T1 and T2. Its features come from the control tasks' grids, which are
  generated from ARC inputs and not stored. T1 and T2 are recounted from each task's stored
  prediction in results/router.jsonl.
"""

import json
import math
import re
import sys
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

RESULTS = Path(__file__).resolve().parent.parent / "results"
UNFIT_COST = 17.0  # log2 of the budget: the cost of a search that does not fit
RESAMPLES = 10_000
TOLERANCE = 1e-9
T_TABLE_3_DF, T_EXACT_3_DF = 3.182, 3.182446305284263  # 97.5% quantile of t, 3 degrees of freedom
SOURCES = ("real", "positive", "negative")
WEIGHTINGS = ("uniform", "learned")
CELLS = ((False, "uniform"), (False, "learned"), (True, "uniform"), (True, "learned"))
SYMBOLS = ("x", "flip_lr", "flip_ud", "transpose", "crop", "top_half", "bottom_half")
SYMBOLS += ("left_half", "right_half", "upscale2", "hcat", "vcat", "overlay")
BINARY = {"hcat", "vcat", "overlay"}

Record = dict[str, Any]
Stat = Callable[..., float]
Array = np.ndarray
Stops = dict[tuple[str, int], int]


class Interval(NamedTuple):
    """An estimate and its 95% interval; `note` reports the other choice of a convention."""

    est: float
    lo: float
    hi: float
    note: str = ""


def read_jsonl(name: str) -> list[Record]:
    return [json.loads(line) for line in (RESULTS / name).read_text().splitlines()]


def read_json(name: str) -> Any:
    return json.loads((RESULTS / name).read_text())


def cost(record: Record) -> float:
    return math.log2(record["evals"]) if record["fit"] else UNFIT_COST


def percentile_interval(est: float, draws: list[float]) -> Interval:
    """95% percentile interval over the draws in which the statistic is defined."""
    draws_array = np.array(draws, float)
    defined = np.isfinite(draws_array)
    lo, hi = np.percentile(draws_array[defined], [2.5, 97.5])
    note = ""
    if not defined.all():
        other = np.percentile(np.where(defined, draws_array, -np.inf), [2.5, 97.5])
        note = (
            f"{(~defined).sum()} of {len(draws)} draws have a zero denominator; "
            f"counted as -inf: [{other[0]:.4f}, {other[1]:.4f}]"
        )
    return Interval(est, float(lo), float(hi), note)


def bootstrap(stat: Stat, *columns: np.ndarray) -> Interval:
    """The statistic and its percentile interval, resampling rows (10,000 draws, seed 0)."""
    n = len(columns[0])
    rows = np.random.default_rng(0).integers(0, n, size=(RESAMPLES, n))
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = [stat(*(c[r] for c in columns)) for r in rows]
    return percentile_interval(stat(*columns), draws)


def bootstrap_folds(stat: Stat, folds: np.ndarray, *columns: np.ndarray) -> Interval:
    """As `bootstrap`, resampling whole folds instead of rows."""
    members = [np.flatnonzero(folds == f) for f in np.unique(folds)]
    rng = np.random.default_rng(0)
    draws = []
    for _ in range(RESAMPLES):
        rows = np.concatenate([members[i] for i in rng.integers(0, len(members), len(members))])
        with np.errstate(divide="ignore", invalid="ignore"):
            draws.append(stat(*(c[rows] for c in columns)))
    return percentile_interval(stat(*columns), draws)


def t_interval(x: np.ndarray) -> Interval:
    """Mean and t interval for four samples, with the table quantile."""
    assert len(x) == 4
    half, exact = (q * x.std(ddof=1) / 2 for q in (T_TABLE_3_DF, T_EXACT_3_DF))
    note = f"exact quantile: [{x.mean() - exact:.4f}, {x.mean() + exact:.4f}]"
    return Interval(x.mean(), x.mean() - half, x.mean() + half, note)


def mean(x: np.ndarray) -> float:
    return float(np.mean(x))


def refund(uniform: np.ndarray, learned: np.ndarray) -> float:
    return float(1 - learned.mean() / uniform.mean())


def slope(x: np.ndarray, y: np.ndarray) -> float:
    return float(np.polyfit(x, y, 1)[0])


def curve_slope(sizes: np.ndarray, costs: np.ndarray) -> float:
    """Slope over library size of the mean cost curve; `costs` has a row per task."""
    return slope(sizes, costs.mean(0))


# ---- library learning: description length and stopping points


def description_lengths(run: Record) -> tuple[list[float], list[float]]:
    """Definitions plus corpus at each library size, with the adaptive and the uniform code."""
    log2_factorial = np.concatenate([[0.0], np.cumsum(np.log2(np.arange(1, 4096)))])
    adaptive, uniform = [], []
    for k, counts in enumerate(run["counts"]):
        n_symbols, total = len(SYMBOLS) + k, sum(counts.values())
        sizes = [len(re.findall(r"\w+", body)) for body in run["library"][:k]]
        definitions = sum(size * math.log2(13 + i) for i, size in enumerate(sizes))
        tallies = log2_factorial[[total + n_symbols - 1, n_symbols - 1, total]] @ [1, -1, -1]
        arrangement = log2_factorial[total] - log2_factorial[list(counts.values())].sum()
        adaptive.append(definitions + tallies + arrangement)
        uniform.append(definitions + total * math.log2(n_symbols))
    return adaptive, uniform


def mdl_stop(lengths: list[float]) -> int:
    """Greedy MDL stops at the first addition that does not shorten the description."""
    k = 0
    while k + 1 < len(lengths) and lengths[k + 1] < lengths[k]:
        k += 1
    return k


def stopping_points(runs: list[Record]) -> tuple[Stops, Stops]:
    """Each fold's MDL stop, and the minimiser of its description length with the uniform code."""
    k_mdl, k_uniform = {}, {}
    for run in runs:
        adaptive, uniform = description_lengths(run)
        k_mdl[run["source"], run["fold"]] = mdl_stop(adaptive)
        k_uniform[run["source"], run["fold"]] = int(np.argmin(uniform))
    return k_mdl, k_uniform


# ---- the counting bound


def symbol_costs(run: Record, k: int, weighting: str) -> dict[str, int]:
    """Each symbol's cost in eighths of a bit, from uniform or add-one corpus weights."""
    symbols = list(SYMBOLS) + [f"f{i + 1}" for i in range(k)]
    counts, total = run["counts"][k], sum(run["counts"][k].values())
    uniform = weighting == "uniform"
    p = {
        s: 1 / len(symbols) if uniform else (counts.get(s, 0) + 1) / (total + len(symbols))
        for s in symbols
    }
    return {s: math.ceil(-8 * math.log2(p[s]) - 1e-9) for s in symbols}


def log2_trees(costs: dict[str, int], eighths: int) -> float:
    """log2 of the number of trees costing at most `eighths`/8 bits, by dynamic programming."""
    exact = [0] * (eighths + 1)
    for c in range(eighths + 1):
        for symbol, q in costs.items():
            if symbol == "x":
                exact[c] += q == c
            elif symbol in BINARY:
                exact[c] += sum(exact[a] * exact[c - q - a] for a in range(c - q + 1))
            elif q <= c:
                exact[c] += exact[c - q]
    return math.log2(sum(exact))


# ---- held-out searches


class Heldout:
    """Held-out searches by (source, task) and (library size, weighting)."""

    def __init__(self, searches: list[Record], k_mdl: Stops) -> None:
        self.records: dict[tuple[str, str], dict[tuple[int, str], Record]] = {}
        for r in searches:
            if r["stage"] == "heldout":
                self.records.setdefault((r["source"], r["task"]), {})[r["k"], r["weighting"]] = r
        self.k_mdl = k_mdl

    def tasks(self, source: str) -> list[str]:
        return sorted(task for s, task in self.records if s == source)

    def fold(self, source: str, task: str) -> int:
        return self.records[source, task][0, "uniform"]["fold"]

    def size(self, source: str, task: str, library: bool, fixed: int | None = None) -> int:
        """The library size of a cell: none, MDL's stop in the task's fold, or a fixed size."""
        if not library:
            return 0
        return self.k_mdl[source, self.fold(source, task)] if fixed is None else fixed

    def cell(self, source: str, task: str, library: bool, weighting: str) -> Record:
        return self.records[source, task][self.size(source, task, library), weighting]

    def uses_library(self, source: str, task: str, fixed: int | None = None) -> bool:
        k = self.size(source, task, True, fixed)
        return any(self.records[source, task][k, w]["uses_library"] for w in WEIGHTINGS)

    def difference(self, source: str, tasks: list[str], new: tuple, old: tuple) -> np.ndarray:
        """Change in cost, new cell minus old, on the tasks fit by at least one of them."""
        pairs = [(self.cell(source, t, *new), self.cell(source, t, *old)) for t in tasks]
        return np.array([cost(a) - cost(b) for a, b in pairs if a["fit"] or b["fit"]])

    def tax(self, source: str, fixed: int | None = None) -> list[Interval]:
        """P3's cost to library-free tasks with uniform and learned weights, and the refund."""
        tasks = [t for t in self.tasks(source) if not self.uses_library(source, t, fixed)]
        cells = [(self.records[source, t], self.size(source, t, True, fixed)) for t in tasks]
        cells = [(r, k) for r, k in cells if r[0, "uniform"]["fit"] or r[k, "uniform"]["fit"]]
        uniform, learned = (
            np.array([cost(r[k, w]) - cost(r[0, w]) for r, k in cells]) for w in WEIGHTINGS
        )
        return [
            bootstrap(mean, uniform),
            bootstrap(mean, learned),
            bootstrap(refund, uniform, learned),
        ]


# ---- the checks: each adds rows of (quantity, recounted value, reported value)


class Checks:
    def __init__(self) -> None:
        self.rows: list[tuple[str, Any, Any]] = []

    def add(self, name: str, recounted: Any, reported: Any) -> None:
        """Record a row; a reported {"est", "lo", "hi"} entry is read as an interval."""
        if isinstance(reported, dict):
            reported = Interval(reported["est"], reported["lo"], reported["hi"])
        self.rows.append((name, recounted, reported))


def check_libraries(checks: Checks, runs: list[Record], stops: tuple[Stops, Stops]) -> None:
    """P0b, the stops behind P4, P7's library and the README's abstractions-by-fold row."""
    summary = read_json("summary.json")
    for s in SOURCES:
        for name, by_fold in zip(("k_mdl", "k_uniform"), stops, strict=True):
            reported = list(summary["sweep"][s][name].values())
            checks.add(f"P0b, P4 {name} by fold, {s}", [by_fold[s, f] for f in range(5)], reported)
    final = next(r for r in runs if r["source"] == "real" and r["fold"] == -1)
    stack = r"[hv]cat\(a, (a|flip_(lr|ud)\(a\))\)"  # a grid beside or above itself or its flip
    found = [b for b in final["library"][: stops[0]["real", -1]] if re.fullmatch(stack, b)]
    checks.add("P7 mirror or stack in the final ARC library", found, summary["mirror_or_stack"])


def check_wakes_and_transfer(checks: Checks, searches: list[Record]) -> None:
    """P0c, P7's fit counts and P8."""
    summary = read_json("summary.json")
    full_run = [r for r in searches if r["source"] == "real" and r["fold"] == -1]
    fits = [sum(r["fit"] for r in full_run if r["stage"] == f"wake{w}") for w in range(3)]
    wrong = sum(r["fit"] and not r["solved"] for r in full_run if r["stage"] == "wake0")
    checks.add("P0c ARC wake 0 fit-but-wrong", wrong, summary["wakes"][0]["wrong"])
    checks.add("P0c, P7 ARC fits by wake", fits, [w["fit"] for w in summary["wakes"]])
    transfer = read_jsonl("transfer.jsonl")
    fits = [sum(r["fit"] for r in transfer if (r["k"] > 0, r["weighting"]) == c) for c in CELLS]
    reported = [summary["transfer"]["cells"][c]["fit"] for c in ("base/uniform", "lib/learned")]
    checks.add("P8 evaluation fits, base/uniform and lib/learned", [fits[0], fits[3]], reported)


def check_bound(checks: Checks, searches: list[Record], heldout: Heldout, runs: list[Record]):
    """P1a-P1c and P2's correlation. A search is counted once however often it recurs: base
    searches with uniform weights are the same in every fold and stage."""
    bound = read_json("summary.json")["bound"]
    distinct = {}
    for r in searches + read_jsonl("transfer.jsonl"):
        shared = r["k"] == 0 and r["weighting"] == "uniform"
        grammar = () if shared else (r["fold"], r["stage"], r["k"], r["weighting"])
        if r["fit"]:
            distinct[r["source"], r["task"], *grammar] = r
    violations = sum(math.log2(r["evals"]) > r["bits"] for r in distinct.values())
    checks.add(
        "P1a searches over 2^bits, distinct fit searches",
        [violations, len(distinct)],
        [bound["violations"], bound["distinct"]],
    )
    cells = [heldout.cell(s, t, *c) for s in SOURCES for t in heldout.tasks(s) for c in CELLS]
    fit = list({id(r): r for r in cells if r["fit"]}.values())  # identical searches once
    run = {(r["source"], r["fold"]): r for r in runs}
    bits, log2_e = np.array([r["bits"] for r in fit]), np.log2([r["evals"] for r in fit])
    grammars = [symbol_costs(run[r["source"], r["fold"]], r["k"], r["weighting"]) for r in fit]
    trees = np.array(
        [log2_trees(g, round(8 * r["bits"])) for g, r in zip(grammars, fit, strict=True)]
    )
    log2_generated = np.log2([r["before"] + r["level_size"] for r in fit])
    median = bound["median"]
    checks.add(
        "P1b median gap, bits - log2 E", bootstrap(np.median, bits - log2_e), median["total"]
    )
    checks.add("P1c median OE saving", bootstrap(np.median, trees - log2_generated), median["oe"])
    checks.add("P2 Pearson r(bits, log2 E)", np.corrcoef(bits, log2_e)[0, 1], bound["pearson"])


def check_currency(checks: Checks, heldout: Heldout) -> None:
    """P2: slope of the change in log2 E on the change in bits, per lever, pooled over sources;
    tasks are resampled jointly so that the difference of the slopes has an interval."""
    base = (False, "uniform")
    levers = {"library": ((True, "uniform"), base), "weights": ((False, "learned"), base)}
    every = [(s, t) for s in SOURCES for t in heldout.tasks(s)]
    pairs: dict[str, dict[tuple[str, str], tuple[float, float]]] = {lever: {} for lever in levers}
    for lever, (new, old) in levers.items():
        for s, t in every:
            a, b = heldout.cell(s, t, *new), heldout.cell(s, t, *old)
            if a["fit"] and b["fit"] and a is not b:  # a library of size 0 is the base search
                pairs[lever][s, t] = (a["bits"] - b["bits"], cost(a) - cost(b))
    tasks = [task for task in every if any(task in by_task for by_task in pairs.values())]

    def slopes(rows: np.ndarray) -> list[float]:
        xy = [np.array([by[tasks[i]] for i in rows if tasks[i] in by]) for by in pairs.values()]
        library, weights = (slope(d[:, 0], d[:, 1]) for d in xy)
        return [library, weights, library - weights]

    resamples = np.random.default_rng(0).integers(0, len(tasks), size=(RESAMPLES, len(tasks)))
    draws, est = np.array([slopes(r) for r in resamples]), slopes(np.arange(len(tasks)))
    reported = read_json("summary.json")["currency"]
    for i, name in enumerate(("library", "weights", "difference")):
        checks.add(
            f"P2 slope, {name}",
            percentile_interval(est[i], draws[:, i]),
            Interval(reported[name]["est"], *reported[name]["ci"]),
        )


def check_main_table(checks: Checks, heldout: Heldout) -> None:
    """P3a, P3b, P5, P6 and the README's main table, except the rows from the sweep."""
    summary = read_json("summary.json")
    for s in SOURCES:
        tasks, table = heldout.tasks(s), summary["table"][s]
        fit_any = sum(any(heldout.cell(s, t, *c)["fit"] for c in CELLS) for t in tasks)
        checks.add(
            f"held-out tasks and fit by any cell, {s}",
            [len(tasks), fit_any],
            [table["n"], table["n_any"]],
        )
        solved = [sum(heldout.cell(s, t, *c)["solved"] for t in tasks) for c in CELLS[::3]]
        reported = [table["cells"][c]["solved"] for c in ("base/uniform", "lib/learned")]
        checks.add(f"solved, base/uniform and lib/learned, {s}", solved, reported)
    taxes = [(s, None, summary["tax"][s]) for s in ("real", "positive")]
    for s, fixed, reported in [*taxes, ("negative", 6, summary["fixed_k"]["negative, k=6"])]:
        label = "P3a, P3b" if fixed is None else f"library of {fixed},"
        for name, interval in zip(reported, heldout.tax(s, fixed), strict=True):
            checks.add(f"{label} {name}, library-free tasks, {s}", interval, reported[name])
    lib, base, best = (True, "uniform"), (False, "uniform"), (True, "learned")
    uses = {s: [t for t in heldout.tasks(s) if heldout.uses_library(s, t)] for s in SOURCES}
    saving = heldout.difference("positive", uses["positive"], lib, base)
    checks.add(
        "saving on library-using tasks, positive",
        bootstrap(mean, saving),
        summary["differences"]["positive"]["uses"]["library (uniform)"],
    )
    saving = heldout.difference("real", uses["real"], lib, base)
    checks.add(
        "saving on library-using tasks, real, t-interval",
        t_interval(saving),
        summary["small_n"]["real, library-using tasks, library (uniform)"],
    )
    cells = {
        t: (heldout.cell("positive", t, *best), heldout.cell("positive", t, *base))
        for t in heldout.tasks("positive")
    }
    gain = np.array([float(a["solved"]) - b["solved"] for a, b in cells.values()])
    checks.add(
        "P5a solved share, lib/learned minus base/uniform",
        bootstrap(mean, gain),
        summary["solve_gain"],
    )
    both = [t for t in uses["positive"] if cells[t][0]["fit"] and cells[t][1]["fit"]]
    change = heldout.difference("positive", both, best, base)
    checks.add(
        "P5b change on library-using tasks fit by both",
        bootstrap(mean, change),
        summary["uses_both"],
    )
    levers = {
        "library (uniform)": (lib, base),
        "library (learned)": (best, (False, "learned")),
        "weights (base)": ((False, "learned"), base),
    }
    for name, (new, old) in levers.items():
        change = heldout.difference("negative", heldout.tasks("negative"), new, old)
        checks.add(
            f"P6 negative, {name}",
            bootstrap(mean, change),
            summary["differences"]["negative"]["all"][name],
        )


def check_sweep(checks: Checks, heldout: Heldout, k_uniform: Stops) -> None:
    """P3c, P4a, P4b and the README's per-abstraction and regret rows. Cost is averaged over the
    tasks fit at some size and weighting, up to the size every fold's sequence reaches."""
    summary = read_json("summary.json")["sweep"]
    for s in SOURCES:
        records = [heldout.records[s, t] for t in heldout.tasks(s)]
        sizes = np.arange(min(max(k for k, _ in r) for r in records) + 1)
        records = [r for r in records if any(r[k, w]["fit"] for k in sizes for w in WEIGHTINGS)]
        folds = [r[0, "uniform"]["fold"] for r in records]
        for w in WEIGHTINGS:
            costs = np.array([[cost(r[k, w]) for k in sizes] for r in records])
            best, reported = int(costs.mean(0).argmin()), summary[s][w]
            checks.add(
                f"P3c slope per abstraction, {w}, {s}",
                bootstrap(partial(curve_slope, sizes), costs),
                reported["slope"],
            )
            checks.add(f"P4 size with the least held-out cost, {w}, {s}", best, reported["argmin"])
            for name, by_fold in (("k_mdl", heldout.k_mdl), ("k_uniform", k_uniform)):
                regret = (
                    costs[np.arange(len(costs)), [by_fold[s, f] for f in folds]] - costs[:, best]
                )
                checks.add(
                    f"P4 regret at {name}, {w}, {s}",
                    bootstrap(mean, regret),
                    reported[name]["vs_best"],
                )


def check_task_weights(checks: Checks, heldout: Heldout) -> None:
    """A1-A3, in the registered tie-break order, on the registered split."""
    pos = heldout.tasks("positive")
    grouped = {
        (r["weighting"], r["k"] > 0, r["task"]): r
        for r in read_jsonl("task_weights.jsonl")
        if r["tiebreak"] == 0
    }
    for (lib, w), name in zip(CELLS, ("uniform", "usage", "uniform", "usage"), strict=True):
        grouped.update({(name, lib, t): heldout.cell("positive", t, lib, w) for t in pos})
    change = {
        w: np.array([cost(grouped[w, True, t]) - cost(grouped[w, False, t]) for t in pos])
        for w in ("uniform", "usage", "by shape", "by use")
    }
    uses = np.array([heldout.uses_library("positive", t) for t in pos])
    free = {w: c[~uses] for w, c in change.items()}
    measures = read_json("task_weights.json")["measures"]
    a1 = bootstrap(
        lambda u, a, b: refund(u, a) - refund(u, b),
        free["uniform"],
        free["by shape"],
        free["usage"],
    )
    checks.add("A1 refund, by shape minus usage", a1, measures["A1"])
    a2 = bootstrap(
        lambda a, b: b.mean() - a.mean(), change["by shape"][uses], change["usage"][uses]
    )
    checks.add("A2 saving, by shape minus usage", a2, measures["A2"])
    a3 = bootstrap(refund, free["uniform"], free["by use"])
    checks.add("A3 refund, by use", a3, measures["by use, refund"])


def five_order_costs(name: str, weighting: str, pos: list[str]) -> np.ndarray:
    """Each task's library-cell cost averaged over the five tie-break orders."""
    by_task: dict[str, list[float]] = {t: [] for t in pos}
    for r in read_jsonl(name):
        if r["weighting"] == weighting and r["k"] > 0:
            by_task[r["task"]].append(cost(r))
    assert all(len(c) == 5 for c in by_task.values())
    return np.array([np.mean(by_task[t]) for t in pos])


# R1, R2: arguments are the right-group, usage and wrong-group costs, and the library-using mask.
def routing_gain(right: Array, usage: Array, wrong: Array, uses: Array) -> float:
    """G: what the right group's weights save library-free tasks over usage weights."""
    return float((usage - right)[~uses].mean())


def routing_loss(right: Array, usage: Array, wrong: Array, uses: Array) -> float:
    """L: what the wrong group's weights cost library-using tasks."""
    return float((wrong - right)[uses].mean())


def loss_minus_gain(*columns: Array) -> float:
    return routing_loss(*columns) - routing_gain(*columns)


def break_even(right: Array, usage: Array, wrong: Array, uses: Array) -> float:
    """q*: the misrouting rate at which a recogniser's mean cost equals usage weights'."""
    return float((usage.mean() - right.mean()) / (wrong.mean() - right.mean()))


def check_routing(checks: Checks, heldout: Heldout) -> None:
    """R1, R2 (by-use weights given to the wrong group) and T1, T2 (the router's choice)."""
    pos = heldout.tasks("positive")
    right = five_order_costs("task_weights.jsonl", "by use", pos)
    usage = five_order_costs("tiebreaks.jsonl", "learned", pos)
    wrong = five_order_costs("swapped.jsonl", "by use, swapped", pos)
    uses = np.array([heldout.uses_library("positive", t) for t in pos])
    folds = np.array([heldout.fold("positive", t) for t in pos])
    routed = {
        r["task"]: r["router"] == "uses"
        for r in read_jsonl("router.jsonl")
        if r["kind"] == "prediction"
    }
    misrouted = np.array([routed[t] for t in pos]) != uses
    routed_cost = np.where(misrouted, wrong, right)
    swapped = read_json("swapped.json")["measures"]
    router = read_json("router.json")["routers"]["router"]
    columns = (right, usage, wrong, uses)
    for key, stat in (
        ("G", routing_gain),
        ("L", routing_loss),
        ("L_minus_G", loss_minus_gain),
        ("q_star", break_even),
    ):
        checks.add(f"R {key}", bootstrap(stat, *columns), swapped["tasks"][key])
        checks.add(f"R {key}, folds", bootstrap_folds(stat, folds, *columns), swapped["folds"][key])
    for key, stat, columns in (
        ("misrouted", mean, (misrouted.astype(float),)),
        ("saving", lambda u, c: u.mean() - c.mean(), (usage, routed_cost)),
    ):
        checks.add(f"T {key}", bootstrap(stat, *columns), router[key]["tasks"])
        checks.add(f"T {key}, folds", bootstrap_folds(stat, folds, *columns), router[key]["folds"])


# ---- comparison


def matches(recounted: Any, reported: Any) -> bool:
    if isinstance(recounted, Interval):
        return matches(recounted[:3], reported[:3])
    if isinstance(recounted, list | tuple):
        pairs = zip(recounted, reported, strict=False)
        return len(recounted) == len(reported) and all(matches(a, b) for a, b in pairs)
    if isinstance(recounted, str):
        return recounted == reported
    return math.isclose(recounted, reported, rel_tol=0, abs_tol=TOLERANCE)


def show(value: Any) -> str:
    if isinstance(value, Interval):
        return "{:.4f} [{:.4f}, {:.4f}]".format(*value[:3])
    return f"{value:.4f}" if isinstance(value, float) else str(value).replace("'", "")


def main() -> int:
    runs, searches = read_json("runs.json"), read_jsonl("searches.jsonl")
    k_mdl, k_uniform = stopping_points(runs)
    heldout, checks = Heldout(searches, k_mdl), Checks()
    check_libraries(checks, runs, (k_mdl, k_uniform))
    check_wakes_and_transfer(checks, searches)
    check_bound(checks, searches, heldout, runs)
    check_currency(checks, heldout)
    check_main_table(checks, heldout)
    check_sweep(checks, heldout, k_uniform)
    check_task_weights(checks, heldout)
    check_routing(checks, heldout)
    mismatches = 0
    for name, recounted, reported in checks.rows:
        ok = matches(recounted, reported)
        mismatches += not ok
        print(f"{name:<54} {show(recounted):<28} {show(reported):<28} {'ok' if ok else 'MISMATCH'}")
        if isinstance(recounted, Interval) and recounted.note:
            print(f"  information, not compared: {recounted.note}")
    print(f"{len(checks.rows)} quantities recounted, {mismatches} mismatched")
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
