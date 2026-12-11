"""Every figure and number in the README, computed from results/ alone (no searching).

Writes figures/*.png, results/summary.json (all estimates with 95% bootstrap intervals over
tasks) and results/report.md (the same numbers as tables).
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from library_tax.experiment import BUDGET, RESULTS
from library_tax.programs import HOLE, parse, size
from library_tax.search import BASE, make_grammar

LOG2B = math.log2(BUDGET)
FIGURES = Path("figures")
SOURCES = ("real", "positive", "negative")
TITLE = {"real": "ARC training", "positive": "Positive control", "negative": "Negative control"}
CELLS = ("base/uniform", "base/learned", "lib/uniform", "lib/learned")
BLUE, ORANGE, AQUA, INK, MUTED = "#257de0", "#f47230", "#00b894", "#191919", "#666666"
COLOUR = {"uniform": BLUE, "learned": ORANGE}
STYLE = {"font.size": 9, "axes.edgecolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED}
plt.rcParams.update({**STYLE, "axes.spines.top": False, "axes.spines.right": False})


def jsonl(path: Path) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f]


def cost(r: dict) -> float:
    """Search cost in bits: log2 evaluations, censored at the budget."""
    return math.log2(r["evals"]) if r["fit"] else LOG2B


def boot(stat, *arrays: np.ndarray, n: int = 10_000) -> dict:
    """Estimate and 95% percentile interval, resampling tasks with replacement (seed 0)."""
    m = len(arrays[0])
    if m == 0:
        return dict(est=None, lo=None, hi=None, n=0)
    idx = np.random.default_rng(0).integers(0, m, size=(n, m))
    draws = np.array([stat(*(a[i] for a in arrays)) for i in idx], dtype=float)
    lo, hi = np.nanpercentile(draws, [2.5, 97.5])
    return dict(est=float(stat(*arrays)), lo=float(lo), hi=float(hi), n=m)


def slope(x: np.ndarray, y: np.ndarray) -> float:
    return float(np.polyfit(x, y, 1)[0]) if len(x) > 2 and np.ptp(x) > 0 else math.nan


T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}


def t_interval(x: np.ndarray) -> dict:
    """Mean and 95% t-interval, for samples too small for a percentile bootstrap (2-9 values)."""
    n, est = len(x), float(np.mean(x)) if len(x) else None
    if not 1 < n < 10:
        return dict(est=est, lo=None, hi=None, n=n)
    half = T975[n - 1] * float(np.std(x, ddof=1)) / math.sqrt(n)
    return dict(est=est, lo=est - half, hi=est + half, n=n)


def sign_test(wins: int, losses: int) -> float:
    """Exact two-sided McNemar test: binomial sign test on the discordant pairs."""
    n, m = wins + losses, min(wins, losses)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(m + 1)) / 2**n) if n else 1.0


class Data:
    """Held-out records indexed by (source, task) and then by (library size, weighting)."""

    def __init__(self) -> None:
        self.records = jsonl(RESULTS / "searches.jsonl")
        runs = json.loads((RESULTS / "runs.json").read_text())
        self.runs = {(r["source"], r["fold"]): r for r in runs}
        self.held: dict = defaultdict(dict)
        for r in self.records:
            if r["stage"] == "heldout":
                self.held[r["source"], r["task"]][r["k"], r["weighting"]] = r
        path = RESULTS / "transfer.jsonl"
        self.transfer = jsonl(path) if path.exists() else []

    def tasks(self, source: str, which: str = "all") -> list[str]:
        ts = sorted(t for s, t in self.held if s == source)
        if which == "all":
            return ts
        return [t for t in ts if self.uses_library(source, t) == (which == "uses")]

    def k_stop(self, source: str, task: str, rule: str = "k_mdl") -> int:
        fold = next(iter(self.held[source, task].values()))["fold"]
        return self.runs[source, fold][rule]

    def cell(self, source: str, task: str, name: str) -> dict:
        rep, weighting = name.split("/")
        k = 0 if rep == "base" else self.k_stop(source, task)
        return self.held[source, task][k, weighting]

    def uses_library(self, source: str, task: str) -> bool:
        """A program found by either library configuration contains an abstraction."""
        return any(self.cell(source, task, c)["uses_library"] for c in CELLS[2:])

    def pairs(self, source: str, a: str, b: str, which: str = "all") -> list[tuple]:
        return [
            (self.cell(source, t, a), self.cell(source, t, b)) for t in self.tasks(source, which)
        ]

    def paired(self, source: str, a: str, b: str, which: str = "all", both: bool = False):
        """cost(b) - cost(a) per task, over tasks fit by at least one (or both) of the two."""
        rows = self.pairs(source, a, b, which)
        keep = [
            (x, y) for x, y in rows if (x["fit"] and y["fit"] if both else x["fit"] or y["fit"])
        ]
        return np.array([cost(y) - cost(x) for x, y in keep])

    def diff(self, source: str, a: str, b: str, which: str = "all", both: bool = False):
        """Mean paired cost(b) - cost(a) over tasks fit by at least one (or both) of the two."""
        return boot(np.mean, self.paired(source, a, b, which, both))

    def solve_diff(self, source: str, a: str, b: str) -> dict:
        """Paired difference in the share of all held-out tasks solved at the full budget."""
        rows = self.pairs(source, a, b)
        return boot(np.mean, np.array([float(y["solved"]) - float(x["solved"]) for x, y in rows]))


def table(data: Data, source: str) -> dict:
    """The 2x2: fit, solved, fit-but-wrong, mean bits (tasks fit in all four), mean cost."""
    recs = {c: [data.cell(source, t, c) for t in data.tasks(source)] for c in CELLS}
    rows = list(zip(*recs.values(), strict=True))
    all4 = [i for i, r in enumerate(rows) if all(x["fit"] for x in r)]
    anyfit = [i for i, r in enumerate(rows) if any(x["fit"] for x in r)]
    out = {}
    for c, rs in recs.items():
        bits = [rs[i]["bits"] for i in all4]
        out[c] = dict(
            fit=sum(r["fit"] for r in rs),
            solved=sum(r["solved"] for r in rs),
            wrong=sum(r["fit"] and not r["solved"] for r in rs),
            bits=float(np.mean(bits)) if bits else None,
            cost=float(np.mean([cost(rs[i]) for i in anyfit])),
        )
    return dict(cells=out, n=len(rows), n_all4=len(all4), n_any=len(anyfit))


PAIRS = {
    "library (uniform)": ("base/uniform", "lib/uniform"),
    "library (learned)": ("base/learned", "lib/learned"),
    "weights (base)": ("base/uniform", "base/learned"),
    "both levers": ("base/uniform", "lib/learned"),
}


def tax_refund(data: Data, source: str, only_with_library: bool = False) -> dict:
    """Tax on library-free tasks with uniform and learned weights, and the share refunded."""
    ts = data.tasks(source, "free")
    ts = [t for t in ts if data.k_stop(source, t) > 0] if only_with_library else ts
    rows = [[data.cell(source, t, c) for c in CELLS] for t in ts]
    rows = [r for r in rows if r[0]["fit"] or r[2]["fit"]]
    tu = np.array([cost(r[2]) - cost(r[0]) for r in rows])
    tl = np.array([cost(r[3]) - cost(r[1]) for r in rows])
    return refund_of(tu, tl)


def ratio(u: np.ndarray, v: np.ndarray) -> float:
    """Share of the uniform-weight tax `u` that learned weights refund, given their tax `v`."""
    return 1 - v.mean() / u.mean() if u.mean() else math.nan


def refund_of(tu: np.ndarray, tl: np.ndarray) -> dict:
    return dict(uniform=boot(np.mean, tu), learned=boot(np.mean, tl), refund=boot(ratio, tu, tl))


def fixed_k_tax(data: Data, source: str, k: int, max_base_evals: int = 0) -> dict:
    """The P3 tax and refund with a library of exactly k abstractions (exploratory).

    Library-free: neither library search at this k used an abstraction. With
    `max_base_evals`, only tasks the base search fits within that many evaluations.
    """
    rows = []
    for t in data.tasks(source):
        h, b = data.held[source, t], data.held[source, t][0, "uniform"]
        if (
            (k, "learned") not in h
            or h[k, "uniform"]["uses_library"]
            or h[k, "learned"]["uses_library"]
        ):
            continue
        if not (b["fit"] or h[k, "uniform"]["fit"]):
            continue
        if max_base_evals and not (b["fit"] and b["evals"] <= max_base_evals):
            continue
        tu = cost(h[k, "uniform"]) - cost(b)
        rows.append((tu, cost(h[k, "learned"]) - cost(h[0, "learned"])))
    tu, tl = np.array(rows).reshape(-1, 2).T
    return refund_of(tu, tl)


def fold_clusters(data: Data, source: str = "positive") -> dict:
    """The tax and refund at the MDL stop, resampling the five folds (libraries), not tasks."""
    rows = defaultdict(list)
    for t in data.tasks(source, "free"):
        r = [data.cell(source, t, c) for c in CELLS]
        if r[0]["fit"] or r[2]["fit"]:
            rows[r[0]["fold"]].append((cost(r[2]) - cost(r[0]), cost(r[3]) - cost(r[1])))
    folds = sorted(rows)

    def stats(sample) -> tuple[float, float, float]:
        tu, tl = np.array([x for f in sample for x in rows[f]]).T
        return tu.mean(), tl.mean(), ratio(tu, tl)

    rng = np.random.default_rng(0)
    draws = np.array([stats(rng.choice(folds, len(folds))) for _ in range(10_000)])
    lo, hi = np.nanpercentile(draws, [2.5, 97.5], axis=0)
    names = ("uniform", "learned", "refund")
    out: dict = {
        k: dict(est=float(e), lo=float(a), hi=float(b), n=len(folds))
        for k, e, a, b in zip(names, stats(folds), lo, hi, strict=True)
    }
    out["by_fold"] = {f: (len(rows[f]), stats([f])[2]) for f in folds}
    return out


def tiebreaks(data: Data) -> dict:
    """The positive control's 2x2 under five tie-break orders, and how often its library-free
    searches evaluate a candidate that contains an abstraction (results/tiebreaks.jsonl)."""
    path = RESULTS / "tiebreaks.jsonl"
    if not path.exists():
        return {}
    by: dict = defaultdict(dict)  # (order, task) -> cell -> record
    for r in jsonl(path):
        by[r["tiebreak"], r["task"]][f"{'base' if r['k'] == 0 else 'lib'}/{r['weighting']}"] = r
    again = [
        (data.cell("positive", t, c), v[c]) for (o, t), v in by.items() if o == 0 for c in CELLS
    ]
    same = sum(x["evals"] == y["evals"] and x["program"] == y["program"] for x, y in again)
    out: dict = dict(reproduced=same, of=len(again), orders={}, abstraction_evals={})
    for order in sorted({o for o, _ in by}):
        rows = [v for (o, _), v in by.items() if o == order]
        free = [
            not (v["lib/uniform"]["uses_library"] or v["lib/learned"]["uses_library"]) for v in rows
        ]
        pairs = [v for v in rows if v["base/uniform"]["fit"] or v["lib/uniform"]["fit"]]
        tu, tl, pay = [], [], []
        for v, f in zip(rows, free, strict=True):
            if not (v["base/uniform"]["fit"] or v["lib/uniform"]["fit"]):
                continue
            d = cost(v["lib/uniform"]) - cost(v["base/uniform"])
            if f:
                tu.append(d)
                tl.append(cost(v["lib/learned"]) - cost(v["base/learned"]))
            else:
                pay.append(d)
        out["orders"][order] = dict(
            **refund_of(np.array(tu), np.array(tl)),
            payoff=boot(np.mean, np.array(pay)),
            n=len(pairs),
        )
        if order == 0:
            free0 = [v for v, f in zip(rows, free, strict=True) if f and v["base/learned"]["fit"]]
            for w in COLOUR:
                lib = [v[f"lib/{w}"] for v in free0]
                share = np.array([x["lib_evals"] / x["evals"] for x in lib])
                rest = [math.log2(x["evals"] - x["lib_evals"]) for x in lib]
                base = [math.log2(v[f"base/{w}"]["evals"]) for v in free0]
                out["abstraction_evals"][w] = dict(
                    share=boot(np.mean, share),
                    pooled=sum(x["lib_evals"] for x in lib) / sum(x["evals"] for x in lib),
                    rest_minus_base=boot(np.mean, np.array(rest) - np.array(base)),
                )
    return out


def sweep(data: Data, source: str) -> dict:
    """Held-out cost against library size for both weightings, and each stop's regret."""
    ts = data.tasks(source)
    ks = np.arange(min(max(k for k, _ in data.held[source, t]) for t in ts) + 1)
    grid = {
        w: np.array([[cost(data.held[source, t][k, w]) for k in ks] for t in ts]) for w in COLOUR
    }
    keep = np.array([any(r["fit"] for r in data.held[source, t].values()) for t in ts])
    kept = [t for t, ok in zip(ts, keep, strict=True) if ok]
    runs = {f: r for (s, f), r in data.runs.items() if s == source and f >= 0}
    out = dict(ks=ks.tolist(), n=len(kept), k_mdl={f: r["k_mdl"] for f, r in runs.items()})
    out["k_uniform"] = {f: r["k_uniform"] for f, r in runs.items()}
    for w, g in grid.items():
        g = g[keep]
        curve = g.mean(axis=0)
        best = int(np.argmin(curve))
        res = dict(curve=curve.tolist(), argmin=best)
        res["band"] = [boot(np.mean, g[:, k]) for k in ks]
        res["slope"] = boot(np.mean, np.array([slope(ks, row) for row in g]))
        for rule in ("k_mdl", "k_uniform"):
            stop = np.array([min(data.k_stop(source, t, rule), ks[-1]) for t in kept], dtype=int)
            at_stop = g[np.arange(len(g)), stop]
            res[rule] = dict(regret=float(at_stop.mean() - curve[best]))
            res[rule]["vs_best"] = boot(np.mean, at_stop - g[:, best])
        out[w] = res
    return out


def unused_tax(data: Data, source: str) -> dict:
    """Sweep slope on tasks that no (k, weighting) solves with an abstraction (exploratory)."""
    held = [data.held[source, t] for t in data.tasks(source)]
    ks = np.arange(min(max(k for k, _ in h) for h in held) + 1)
    free = [h for h in held if any(r["fit"] for r in h.values())]
    free = [h for h in free if not any(h[k, w]["uses_library"] for k in ks for w in COLOUR)]
    out: dict = dict(n=len(free))
    for w in COLOUR:
        rows = [slope(ks, np.array([cost(h[k, w]) for k in ks])) for h in free]
        out[w] = boot(np.mean, np.array(rows))
    return out


def unigram(counts: dict, names: tuple) -> dict:
    total = sum(counts.get(n, 0) for n in names)
    return {n: (counts.get(n, 0) + 1) / (total + len(names)) for n in names}


def absorption(data: Data) -> dict:
    """Learned probability that moves from base ops to abstractions at the MDL stop."""
    out = {}
    for (s, f), r in sorted(data.runs.items()):
        k = r["k_mdl"]
        if f < 0 or k == 0:
            continue
        names = (*BASE, *(f"f{i + 1}" for i in range(k)))
        p0, pk = unigram(r["counts"][0], BASE), unigram(r["counts"][k], names)
        out[f"{s} fold {f}"] = dict(
            abstraction_mass=sum(pk[n] for n in names[len(BASE) :]),
            uniform_share=k / len(names),
            bits_added={b: math.log2(p0[b] / pk[b]) for b in BASE},
        )
    return out


def predicted_tax(data: Data, rate: float) -> dict:
    """Tax predicted from the change in the found program's bits, against the measured tax.

    Exploratory. For each library-free task fit by both cells of a pair, the prediction is
    `rate` (bits of search per bit) times the change in the base cell's program's length
    between the two grammars, with the costs the searches used.
    """
    out = {}
    for s in ("real", "positive"):
        for w in COLOUR:
            rows = []
            for t in data.tasks(s, "free"):
                base, lib = data.cell(s, t, f"base/{w}"), data.cell(s, t, f"lib/{w}")
                if lib["k"] == 0 or not (base["fit"] and lib["fit"]):
                    continue
                counts = [Counter(c) for c in data.runs[s, base["fold"]]["counts"]]
                names = {f"f{i + 1}": HOLE for i in range(lib["k"])}
                g0 = make_grammar({}, None if w == "uniform" else counts[0])
                gk = make_grammar(names, None if w == "uniform" else counts[lib["k"]])
                prog = parse(base["program"])
                found = (g0.bits(prog), gk.bits(parse(lib["program"])))
                if not np.allclose(found, (base["bits"], lib["bits"])):
                    raise ValueError(f"rebuilt grammar disagrees with the search on {s} {t}")
                rows.append((gk.bits(prog) - g0.bits(prog), cost(lib) - cost(base), size(prog)))
            d_bits, measured, nodes = np.array(rows).reshape(-1, 3).T
            out[f"{s}, {w}"] = dict(
                predicted=boot(np.mean, rate * d_bits),
                measured=boot(np.mean, measured),
                error=boot(np.mean, measured - rate * d_bits),
                r=float(np.corrcoef(d_bits, measured)[0, 1]),
                per_node=boot(slope, nodes, measured),
                predicted_per_node=boot(slope, nodes, rate * d_bits),
                sizes={int(n): int(c) for n, c in sorted(Counter(nodes.astype(int)).items())},
            )
    return out


def bound(data: Data) -> dict:
    """Check the counting bound on every fit record; decompose its gap on the held-out 2x2."""
    fit = [r for r in data.records + data.transfer if r["fit"]]
    unique = {}
    for s in SOURCES:
        for t in data.tasks(s):
            for c in CELLS:
                r = data.cell(s, t, c)
                if r["fit"]:
                    unique[s, t, r["k"], r["weighting"]] = r
    rows = list(unique.values())
    bits, le = np.array([r["bits"] for r in rows]), np.log2([r["evals"] for r in rows])
    level = np.log2([r["before"] + r["level_size"] for r in rows])
    trees = np.array([r["log2_trees"] for r in rows])
    parts = dict(total=bits - le, kraft=bits - trees, oe=trees - level, within=level - le)

    def search_id(r: dict) -> tuple:  # base/uniform searches are reused across stages and folds
        if (r["k"], r["weighting"]) == (0, "uniform"):
            return r["source"], r["task"]
        return r["source"], r["fold"], r["stage"], r["k"], r["weighting"], r["task"]

    distinct = list({search_id(r): r for r in fit}.values())
    return dict(
        violations=sum(math.log2(r["evals"]) > r["bits"] + 1e-9 for r in distinct),
        checked=len(fit),
        distinct=len(distinct),
        n=len(rows),
        pearson=float(np.corrcoef(bits, le)[0, 1]),
        median={k: boot(np.median, v) for k, v in parts.items()},
        points=dict(bits=bits.tolist(), log2_evals=le.tolist(), source=[r["source"] for r in rows]),
    )


def currency(data: Data) -> dict:
    """Slope of the change in log2 evaluations against the change in bits, for each lever."""
    rows = defaultdict(list)  # task -> [(lever, d_bits, d_cost)]
    for s in SOURCES:
        for t in data.tasks(s):
            base = data.cell(s, t, "base/uniform")
            for lever, other in (("library", "lib/uniform"), ("weights", "base/learned")):
                o = data.cell(s, t, other)
                if base["fit"] and o["fit"] and (lever == "weights" or o["k"] > 0):
                    rows[s, t].append((lever, o["bits"] - base["bits"], cost(o) - cost(base)))
    ids, levers = list(rows), ("library", "weights")

    def slopes(sample) -> list[float]:
        picked = [r for i in sample for r in rows[ids[i]]]
        pts = [np.array([r[1:] for r in picked if r[0] == lv]).reshape(-1, 2) for lv in levers]
        fits = [slope(p[:, 0], p[:, 1]) for p in pts]
        return [*fits, fits[0] - fits[1]]

    rng = np.random.default_rng(0)
    draws = np.array([slopes(rng.integers(0, len(ids), len(ids))) for _ in range(10_000)])
    out = {}
    for i, (name, est) in enumerate(
        zip((*levers, "difference"), slopes(range(len(ids))), strict=True)
    ):
        out[name] = dict(est=est, ci=np.nanpercentile(draws[:, i], [2.5, 97.5]).tolist())
    out["n"] = {lv: sum(r[0] == lv for v in rows.values() for r in v) for lv in levers}
    return out


def wakes(data: Data) -> list[dict]:
    """The full 400-task wake-sleep run, wake by wake, with the library learned after each."""
    out = []
    for w, h in enumerate(data.runs["real", -1]["history"]):
        recs = [r for r in data.records if r["stage"] == f"wake{w}" and r["fold"] == -1]
        out.append(
            dict(
                wake=w,
                fit=sum(r["fit"] for r in recs),
                solved=sum(r["solved"] for r in recs),
                wrong=sum(r["fit"] and not r["solved"] for r in recs),
                library=h["library"],
                uses=h["uses"],
            )
        )
    return out


def is_mirror_or_stack(text: str) -> bool:
    """`hcat` or `vcat` of the argument with itself or with its flip."""
    b, hole = parse(text), ("_",)
    sides = {("flip_lr", hole), ("flip_ud", hole), hole}
    return b[0] in ("hcat", "vcat") and hole in b[1:] and set(b[1:]) <= sides


def transfer(data: Data) -> dict:
    """Counts per cell on ARC-AGI-1 evaluation, and the paired gain in tasks solved."""
    cells: dict = defaultdict(dict)
    for r in data.transfer:
        cells[f"{'base' if r['k'] == 0 else 'lib'}/{r['weighting']}"][r["task"]] = r
    if not cells:
        return {}
    out: dict = dict(cells={}, fit_tasks={})
    for c, recs in cells.items():
        rs = list(recs.values())
        out["cells"][c] = dict(
            n=len(rs),
            fit=sum(r["fit"] for r in rs),
            solved=sum(r["solved"] for r in rs),
            wrong=sum(r["fit"] and not r["solved"] for r in rs),
        )
        out["fit_tasks"][c] = sorted(t for t, r in recs.items() if r["fit"])
    a, b = cells["base/uniform"], cells["lib/learned"]
    gain = np.array([float(b[t]["solved"]) - float(a[t]["solved"]) for t in sorted(a)])
    out["solved_gain"] = boot(np.sum, gain)
    out["gained"] = sorted(t for t in a if b[t]["solved"] and not a[t]["solved"])
    out["lost"] = sorted(t for t in a if a[t]["solved"] and not b[t]["solved"])
    out["sign_test_p"] = sign_test(len(out["gained"]), len(out["lost"]))
    out["gained_by_weights_alone"] = [
        t for t in out["gained"] if cells["base/learned"][t]["solved"]
    ]
    return out


def _sweep_figure(summary: dict) -> None:
    """Mean held-out search cost against library size, one panel per source."""
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.2), dpi=150)
    for ax, s in zip(axes, SOURCES, strict=True):
        sw = summary["sweep"][s]
        ks = np.array(sw["ks"])
        upper = max(COLOUR, key=lambda w: sw[w]["curve"][-1])
        for w, marker in (("uniform", "o"), ("learned", "s")):
            lo, hi = np.array([(b["lo"], b["hi"]) for b in sw[w]["band"]], dtype=float).T
            ax.fill_between(ks, lo, hi, color=COLOUR[w], alpha=0.15, lw=0)
            ax.plot(ks, sw[w]["curve"], color=COLOUR[w], lw=2, marker=marker, ms=3.5)
            end, up = (ks[-1], sw[w]["curve"][-1]), w == upper
            shift = dict(xytext=(4, 3 if up else -3), va="bottom" if up else "top")
            ax.annotate(w, end, textcoords="offset points", fontsize=8, **shift)
        stops = list(sw["k_mdl"].values())
        for k in stops:
            ax.axvline(k, color=MUTED, lw=0.6, ls=":")
        ax.axvline(np.median(stops), color=INK, lw=1, ls="--")
        trans = ax.get_xaxis_transform()
        ax.text(np.median(stops), 0.99, " MDL stop", va="top", fontsize=8, transform=trans)
        ax.set_title(f"{TITLE[s]} ({sw['n']} tasks)", fontsize=9)
        ax.set_xlabel("library size (abstractions)")
        ax.set_xlim(-0.5, ks[-1] + 3)
    axes[0].set_ylabel("held-out search cost\n(mean log$_2$ evaluations)")
    fig.tight_layout()
    fig.savefig(FIGURES / "sweep.png")
    plt.close(fig)


def _bound_figure(summary: dict) -> None:
    """log2 evaluations against the solution's description length."""
    pts = summary["bound"]["points"]
    fig, ax = plt.subplots(figsize=(4.6, 3.6), dpi=150)
    for s, colour, marker in zip(SOURCES, (BLUE, ORANGE, AQUA), "o^s", strict=True):
        m = [i for i, x in enumerate(pts["source"]) if x == s]
        x, y = np.array(pts["bits"])[m], np.array(pts["log2_evals"])[m]
        ax.scatter(x, y, s=9, marker=marker, color=colour, alpha=0.55, lw=0, label=TITLE[s])
    top = max(pts["bits"]) + 1
    ax.plot([0, top], [0, top], color=INK, lw=1)
    label = "bound: 2$^{bits}$ evaluations"
    ax.text(top * 0.36, top * 0.45, label, rotation=45, transform_rotates_text=True, fontsize=8)
    ax.set(xlabel="description length of the solution (bits)", ylabel="log$_2$ evaluations")
    ax.legend(frameon=False, fontsize=7, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIGURES / "bound.png")
    plt.close(fig)


def _solve_rate_figure(data: Data) -> None:
    """Held-out tasks solved within each budget, by cell and source."""
    budgets = 2 ** np.linspace(0, LOG2B, 200)
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.0), dpi=150)
    for ax, s in zip(axes, SOURCES, strict=True):
        for c in CELLS:
            recs = [data.cell(s, t, c) for t in data.tasks(s)]
            ev = np.array([r["evals"] if r["solved"] else np.inf for r in recs])
            rate = (ev[None, :] <= budgets[:, None]).mean(axis=1) * 100
            ls = "-" if c.startswith("lib") else "--"
            ax.plot(np.log2(budgets), rate, color=COLOUR[c.split("/")[1]], lw=1.6, ls=ls, label=c)
        ax.set_title(TITLE[s], fontsize=9)
        ax.set_xlabel("budget (log$_2$ evaluations)")
    axes[0].set_ylabel("held-out tasks solved (%)")
    axes[0].legend(frameon=False, fontsize=7, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIGURES / "solve_rate.png")
    plt.close(fig)


def figures(data: Data, summary: dict) -> None:
    FIGURES.mkdir(exist_ok=True)
    _sweep_figure(summary)
    _bound_figure(summary)
    _solve_rate_figure(data)


def _instrument_verdicts(s: dict) -> list[tuple[str, str, str, bool]]:
    """P0: the instrument and the scale of real tasks."""
    rec, kneg = [len(r) for r in s["recovered"].values()], list(s["negative_k_mdl"].values())
    w0 = s["wakes"][0]
    return [
        ("P0a", "positive control: every fold recovers >= 4 of 6", str(rec), min(rec) >= 4),
        ("P0b", "negative control: MDL keeps <= 1 per fold", str(kneg), max(kneg) <= 1),
        (
            "P0c",
            "ARC wake 0 fits 15-45, >= 1 fit-but-wrong",
            f"{w0['fit']} fit, {w0['wrong']} wrong",
            15 <= w0["fit"] <= 45 and w0["wrong"] >= 1,
        ),
    ]


def _bound_verdicts(s: dict) -> list[tuple[str, str, str, bool]]:
    """P1 and P2: the counting bound and one currency."""
    med, cu, bd = s["bound"]["median"], s["currency"], s["bound"]
    lib = cu["library"]["est"]
    return [
        (
            "P1a",
            "no search exceeds 2^bits evaluations",
            f"{bd['violations']} of {bd['distinct']}",
            bd["violations"] == 0,
        ),
        ("P1b", "median gap in [4, 12] bits", fmt(med["total"]), 4 <= med["total"]["est"] <= 12),
        (
            "P1c",
            "median OE saving in [1, 4] bits, under half the gap",
            fmt(med["oe"]),
            1 <= med["oe"]["est"] <= 4 and med["oe"]["est"] < med["total"]["est"] / 2,
        ),
        (
            "P2",
            "both slopes in [0.5, 1.0], within 0.3; r >= 0.8",
            f"{lib:.2f}, {cu['weights']['est']:.2f}; r = {bd['pearson']:.2f}",
            all(0.5 <= cu[k]["est"] <= 1 for k in ("library", "weights"))
            and abs(cu["difference"]["est"]) < 0.3
            and bd["pearson"] >= 0.8,
        ),
    ]


def _tax_verdicts(s: dict) -> list[tuple[str, str, str, bool]]:
    """P3: the library tax and its refund."""
    tax, sw = s["tax"]["real"], s["sweep"]
    slopes = (sw["negative"]["uniform"], sw["negative"]["learned"])
    return [
        (
            "P3a",
            "ARC library-free tax in [0.3, 2.0], CI above 0",
            fmt(tax["uniform"]),
            0.3 <= tax["uniform"]["est"] <= 2 and tax["uniform"]["lo"] > 0,
        ),
        (
            "P3b",
            "learned weights refund >= 50% of it",
            fmt(tax["refund"]),
            tax["refund"]["est"] >= 0.5,
        ),
        (
            "P3c",
            "negative sweep: uniform slope 0.1-0.4 (falsified outside 0.05-0.6), learned < a third",
            f"{fmt(slopes[0]['slope'], 3)}; {fmt(slopes[1]['slope'], 3)}",
            0.1 <= slopes[0]["slope"]["est"] <= 0.4
            and slopes[1]["slope"]["est"] < slopes[0]["slope"]["est"] / 3,
        ),
    ]


def _stop_verdicts(s: dict) -> list[tuple[str, str, str, bool]]:
    """P4: MDL's stopping point."""
    sw = s["sweep"]
    regret = {src: sw[src]["learned"]["k_mdl"]["vs_best"] for src in SOURCES}
    u_stop = {src: sw[src]["uniform"]["k_uniform"]["vs_best"] for src in SOURCES}
    return [
        (
            "P4a",
            "learned-weight regret of the MDL stop <= 0.25 in every source",
            "; ".join(f"{k} {fmt(v)}" for k, v in regret.items()),
            all(v["est"] <= 0.25 for v in regret.values()),
        ),
        (
            "P4b",
            "uniform optimum <= MDL stop; uniform-code stop regret <= 0.25",
            "; ".join(
                f"{k} argmin {sw[k]['uniform']['argmin']}, regret {fmt(v)}"
                for k, v in u_stop.items()
            ),
            all(sw[k]["uniform"]["argmin"] <= max(sw[k]["k_mdl"].values()) for k in SOURCES)
            and all(v["est"] <= 0.25 for v in u_stop.values()),
        ),
    ]


def _control_verdicts(s: dict) -> list[tuple[str, str, str, bool]]:
    """P5 and P6: the positive and negative controls."""
    neg = s["differences"]["negative"]
    nl = [neg["all"][f"library ({w})"] for w in COLOUR]
    return [
        (
            "P5a",
            "positive solve rate gain >= 30 points",
            fmt({k: 100 * v for k, v in s["solve_gain"].items()}, 1) + " points",
            s["solve_gain"]["est"] >= 0.3,
        ),
        (
            "P5b",
            "positive library-using tasks: change <= -2 bits",
            fmt(s["uses_both"]),
            s["uses_both"]["est"] <= -2,
        ),
        (
            "P6a",
            "negative: library minus base within 0.25 bits, CI includes 0",
            "; ".join(fmt(b) for b in nl),
            all(abs(b["est"]) <= 0.25 and b["lo"] <= 0 <= b["hi"] for b in nl),
        ),
        (
            "P6b",
            "negative: weights alone change cost by -2.5 to -0.3",
            fmt(neg["all"]["weights (base)"]),
            -2.5 <= neg["all"]["weights (base)"]["est"] <= -0.3,
        ),
    ]


def _real_task_verdicts(s: dict) -> list[tuple[str, str, str, bool]]:
    """P7 and P8: wake-sleep on ARC training tasks and the transfer to ARC evaluation."""
    w0, w2 = s["wakes"][0], s["wakes"][-1]
    tr = s["transfer"]["cells"] if s["transfer"] else {}
    base_fit, lib_fit = (tr.get(c, {}).get("fit", -1) for c in ("base/uniform", "lib/learned"))
    return [
        (
            "P7",
            "ARC wake-sleep: fits rise >= 2, final library has a mirror or stack",
            f"{w0['fit']} -> {w2['fit']}; {', '.join(s['mirror_or_stack']) or 'none'}",
            w2["fit"] - w0["fit"] >= 2 and bool(s["mirror_or_stack"]),
        ),
        (
            "P8",
            "evaluation: base/uniform fits 5-25, lib/learned at least as many",
            f"{base_fit} and {lib_fit}",
            5 <= base_fit <= 25 and lib_fit >= base_fit,
        ),
    ]


def verdicts(s: dict) -> list[tuple[str, str, str, bool]]:
    """Each registered prediction, what was observed, and whether it held (PREDICTIONS.md)."""
    groups = (
        _instrument_verdicts,
        _bound_verdicts,
        _tax_verdicts,
        _stop_verdicts,
        _control_verdicts,
        _real_task_verdicts,
    )
    return [v for group in groups for v in group(s)]


def fmt(b: dict, digits: int = 2) -> str:
    if b.get("est") is None:
        return "n/a"
    return f"{b['est']:.{digits}f} [{b['lo']:.{digits}f}, {b['hi']:.{digits}f}]"


CANNOT_FAIL = {  # added after the results: confirmations that could not have gone otherwise
    "P1a": " (could not fail: the search order makes it true by construction)",
    "P6a": " (could not fail once P0b held: with no abstractions the library cells are the"
    " base searches)",
}


def _verdict_lines(summary: dict) -> list[str]:
    v = summary["verdicts"]
    held = sum(ok for *_, ok in v)
    out = ["## Predicted versus observed", ""]
    out += [f"{held} of {len(v)} registered predictions held and {len(v) - held} were refuted, "]
    out[-1] += "by the criteria in PREDICTIONS.md."
    out += ["", "| | prediction | observed | verdict |", "|---|---|---|---|"]
    out += [
        f"| {i} | {p} | {o} | {'confirmed' if ok else 'refuted'}{CANNOT_FAIL.get(i, '')} |"
        for i, p, o, ok in v
    ]
    out += ["", "Verdicts score each prediction's stated range and conditions. Scoring by the "]
    out[-1] += "falsification clauses instead, which allow for uncertainty, changes only P1c: its "
    out[-1] += "clause names just the half-the-gap condition, which held."
    return [*out, ""]


def _source_lines(summary: dict, s: str) -> list[str]:
    t = summary["table"][s]
    out = [f"## {TITLE[s]}: {t['n']} held-out tasks", ""]
    out += [
        "| cell | fit | solved | fit-but-wrong | mean bits | mean log2 E |",
        "|---|---|---|---|---|---|",
    ]
    for c, v in t["cells"].items():
        bits = "n/a" if v["bits"] is None else f"{v['bits']:.2f}"
        out.append(
            f"| {c} | {v['fit']} | {v['solved']} | {v['wrong']} | {bits} | {v['cost']:.2f} |"
        )
    out += ["", f"Mean bits: the {t['n_all4']} tasks fit in all four cells. Mean log2 E: the "]
    out[-1] += f"{t['n_any']} tasks fit in any cell, unfit counted at {LOG2B:.0f}."
    out += ["", "| change in log2 E | all | uses library | library-free |", "|---|---|---|---|"]
    for p in PAIRS:
        cells = [summary["differences"][s][w][p] for w in ("all", "uses", "free")]
        out.append(f"| {p} | " + " | ".join(f"{fmt(c)} n={c['n']}" for c in cells) + " |")
    return [*out, ""]


def _tax_lines(summary: dict) -> list[str]:
    out = ["## Tax and refund on library-free held-out tasks", ""]
    out += ["Tax: change in log2 E, library at the MDL stop minus base, with uniform weights and, "]
    out[-1] += "on the same tasks, with learned weights (the P3a and P3b definitions)."
    out.append("")
    tax = {
        "real (registered)": summary["tax"]["real"],
        "real, folds that built a library (exploratory)": summary["tax_with_library"],
        "positive (P3 applied to a second source after the results)": summary["tax"]["positive"],
    }
    for s, tx in tax.items():
        out += [f"- {s}, n={tx['uniform']['n']}: uniform weights {fmt(tx['uniform'])}, "]
        out[-1] += f"learned weights {fmt(tx['learned'])}, refund {fmt(tx['refund'])}"
    fc = summary["fold_clusters"]
    out += ["- positive, resampling the five folds instead of tasks (exploratory): uniform "]
    out[-1] += f"{fmt(fc['uniform'])}, learned {fmt(fc['learned'])}, refund {fmt(fc['refund'])}; "
    out[-1] += "refund by fold: " + ", ".join(f"{v:.2f} (n={n})" for n, v in fc["by_fold"].values())
    return out


def _sweep_lines(summary: dict) -> list[str]:
    out = ["", "## Library-size sweep", ""]
    for s in SOURCES:
        sw = summary["sweep"][s]
        out += [f"- {s}, {sw['n']} tasks fit at any size: k_MDL by fold "]
        out[-1] += f"{list(sw['k_mdl'].values())}, k_U by fold "
        out[-1] += f"{list(sw['k_uniform'].values())}; argmin uniform {sw['uniform']['argmin']}, "
        out[-1] += f"learned {sw['learned']['argmin']}"
        for w, rule in (("learned", "k_mdl"), ("uniform", "k_mdl"), ("uniform", "k_uniform")):
            r = sw[w][rule]
            out += [f"  - {w} weights, stop at {rule}: regret {r['regret']:.2f}, "]
            out[-1] += f"vs best {fmt(r['vs_best'])}"
        out += [f"  - slope per abstraction: uniform {fmt(sw['uniform']['slope'], 3)}, "]
        out[-1] += f"learned {fmt(sw['learned']['slope'], 3)}"
    return out


def _bound_lines(summary: dict) -> list[str]:
    b = summary["bound"]
    out = ["", "## Counting bound", ""]
    out += [f"- violations: {b['violations']} of {b['distinct']} distinct fit searches "]
    out[-1] += f"({b['checked']} fit records; base searches recur across stages and folds)"
    out += [f"- held-out 2x2 pairs: {b['n']}; Pearson r(bits, log2 E) = {b['pearson']:.3f}"]
    out += [f"- median {k}: {fmt(v)} bits" for k, v in b["median"].items()]
    cu = summary["currency"]
    out += ["", "## One currency (slope of change in log2 E on change in bits)", ""]
    out += [
        f"- {k}: {cu[k]['est']:.3f} [{cu[k]['ci'][0]:.3f}, {cu[k]['ci'][1]:.3f}]"
        for k in cu
        if k != "n"
    ]
    return [*out, f"- pairs: {cu['n']}"]


def _wake_lines(summary: dict) -> list[str]:
    out = ["", "## Wake-sleep on all 400 training tasks", ""]
    out += [
        "| wake | fit | solved | fit-but-wrong | library after this wake |",
        "|---|---|---|---|---|",
    ]
    for w in summary["wakes"]:
        lib = "; ".join(f"{f} = {b} ({len(w['uses'][f])} tasks)" for f, b in w["library"].items())
        out.append(f"| {w['wake']} | {w['fit']} | {w['solved']} | {w['wrong']} | {lib or 'none'} |")
    out += ["", "Tasks using each abstraction of the final library:", ""]
    out += [f"- {f}: {', '.join(ts)}" for f, ts in summary["wakes"][-1]["uses"].items()]
    return out


def _control_lines(summary: dict) -> list[str]:
    out = ["", "## Controls", ""]
    out += [f"- positive, hidden abstractions recovered: {summary['recovered']}"]
    out += [f"- negative, MDL library size by fold: {summary['negative_k_mdl']}"]
    out += [
        f"- positive, solved share lib/learned minus base/uniform: {fmt(summary['solve_gain'], 3)}"
    ]
    out += [
        f"- positive, uses library and fit by both: change in log2 E {fmt(summary['uses_both'])}"
    ]
    return out


def _exploratory_lines(summary: dict) -> list[str]:
    out = ["", "## Exploratory analyses (not registered)", ""]
    out += ["Tax on library-free tasks fit by both cells, predicted as the weights lever's "]
    out[-1] += "exchange rate times the change in the base program's length, against the measured"
    out[-1] += (
        " tax (bits of search); tax per node is the slope of the measured tax on program size:"
    )
    for k, pt in summary["predicted_tax"].items():
        out += [f"- {k}, n={pt['measured']['n']}: predicted {fmt(pt['predicted'])}, "]
        out[-1] += f"measured {fmt(pt['measured'])}, measured minus predicted {fmt(pt['error'])}, "
        out[-1] += f"r = {pt['r']:.2f}, tax per node {fmt(pt['per_node'])} "
        out[-1] += f"(predicted {fmt(pt['predicted_per_node'])}); program sizes {pt['sizes']}"
    out.append("")
    out += ["Sweep slope (bits per abstraction) on tasks that no (k, weighting) solves with an "]
    out[-1] += "abstraction:"
    for s, u in summary["unused_tax"].items():
        out += [f"- {s}, n={u['n']}: uniform {fmt(u['uniform'], 3)}, "]
        out[-1] += f"learned {fmt(u['learned'], 3)}"
    out += ["", "Learned probability on abstractions at the MDL stop, and the base ops whose "]
    out[-1] += "learned cost rises most (bits) once the library is in place:"
    for run, a in summary["absorption"].items():
        top = sorted(a["bits_added"].items(), key=lambda kv: -kv[1])[:4]
        out += [f"- {run}: {a['abstraction_mass']:.2f} (uniform share {a['uniform_share']:.2f}); "]
        out[-1] += ", ".join(f"{b} {v:+.2f}" for b, v in top)
    return out


def _tiebreak_lines(tb: dict) -> list[str]:
    out = ["", "Positive control, held-out 2x2 under five tie-break orders, libraries and "]
    out[-1] += f"weights fixed (order 0 repeats {tb['reproduced']} of {tb['of']} searches exactly):"
    for o, v in tb["orders"].items():
        out += [f"- order {o}, {v['uniform']['n']} library-free tasks: uniform "]
        out[-1] += f"{fmt(v['uniform'])}, learned {fmt(v['learned'])}, refund {fmt(v['refund'])};"
        out[-1] += f" library-using tasks (n={v['payoff']['n']}): {fmt(v['payoff'])}"
    out += ["", "Positive control, library-free searches at the MDL stop: share of evaluated "]
    out[-1] += "candidates that contain an abstraction (mean per task; pooled), and log2 of the"
    out[-1] += " evaluations of the other candidates minus log2 E of the base search:"
    for w, v in tb["abstraction_evals"].items():
        out += [f"- {w} weights: {fmt(v['share'])}; pooled {v['pooled']:.2f}; other "]
        out[-1] += f"candidates minus base {fmt(v['rest_minus_base'])}"
    return out


def _robustness_lines(summary: dict) -> list[str]:
    out = ["", "## Robustness and mechanism (exploratory)", ""]
    out += ["Tax and refund with a library of exactly k abstractions (the P3 definitions; "]
    out[-1] += "library-free means neither library search at that k used an abstraction):"
    for key, v in summary["fixed_k"].items():
        out += [f"- {key}, n={v['uniform']['n']}: uniform {fmt(v['uniform'])}, learned "]
        out[-1] += f"{fmt(v['learned'])}, refund {fmt(v['refund'])}"
    if summary["tiebreaks"]:
        out += _tiebreak_lines(summary["tiebreaks"])
    out += ["", "Small samples, mean with a t-interval:"]
    return out + [f"- {k}, n={v['n']}: {fmt(v)}" for k, v in summary["small_n"].items()]


def _transfer_lines(summary: dict) -> list[str]:
    tr = summary["transfer"]
    if not tr:
        return []
    out = ["", "## Transfer to ARC-AGI-1 evaluation (one run)", ""]
    out += ["| cell | fit | solved | fit-but-wrong | tasks fit |", "|---|---|---|---|---|"]
    for c, v in tr["cells"].items():
        tasks = ", ".join(tr["fit_tasks"][c])
        out += [f"| {c} | {v['fit']} | {v['solved']} | {v['wrong']} | {tasks} |"]
    out += ["", f"Tasks solved, lib/learned minus base/uniform: {fmt(tr['solved_gain'], 0)}"]
    out += [f"(gained {', '.join(tr['gained'])}; lost {', '.join(tr['lost']) or 'none'}; "]
    out[-1] += f"exact sign test p = {tr['sign_test_p']:.3f}; of the gained, solved by "
    out[-1] += f"base/learned without the library: {', '.join(tr['gained_by_weights_alone'])})"
    return out


def report(summary: dict) -> str:
    """The summary as markdown tables, so every README number has a visible source."""
    out = ["# Results report", "", "Generated from results/ by `make reproduce`.", ""]
    out += _verdict_lines(summary)
    for s in SOURCES:
        out += _source_lines(summary, s)
    sections = (
        _tax_lines,
        _sweep_lines,
        _bound_lines,
        _wake_lines,
        _control_lines,
        _exploratory_lines,
        _robustness_lines,
        _transfer_lines,
    )
    for section in sections:
        out += section(summary)
    return "\n".join(out) + "\n"


def main() -> None:
    data = Data()
    runs = data.runs.items()
    summary = dict(
        table={s: table(data, s) for s in SOURCES},
        differences={
            s: {
                w: {p: data.diff(s, a, b, w) for p, (a, b) in PAIRS.items()}
                for w in ("all", "uses", "free")
            }
            for s in SOURCES
        },
        tax={s: tax_refund(data, s) for s in ("real", "positive")},
        tax_with_library=tax_refund(data, "real", only_with_library=True),
        unused_tax={s: unused_tax(data, s) for s in SOURCES},
        absorption=absorption(data),
        sweep={s: sweep(data, s) for s in SOURCES},
        bound=bound(data),
        currency=currency(data),
        wakes=wakes(data),
        transfer=transfer(data),
        recovered={f: r["recovered"] for (s, f), r in runs if s == "positive"},
        negative_k_mdl={f: r["k_mdl"] for (s, f), r in runs if s == "negative"},
        solve_gain=data.solve_diff("positive", "base/uniform", "lib/learned"),
        uses_both=data.diff("positive", "base/uniform", "lib/learned", "uses", both=True),
    )
    final = summary["wakes"][-1]["library"].values()
    summary["mirror_or_stack"] = [b for b in final if is_mirror_or_stack(b)]
    summary["predicted_tax"] = predicted_tax(data, summary["currency"]["weights"]["est"])
    summary["verdicts"] = verdicts(summary)
    summary["fold_clusters"] = fold_clusters(data)
    summary["fixed_k"] = {
        f"{s}, k={k}" + (", base fits within 64 evaluations" if cap else ""): fixed_k_tax(
            data, s, k, cap
        )
        for s in ("positive", "negative")
        for k in (5, 6, 7)
        for cap in (0, 64)
    }
    summary["tiebreaks"] = tiebreaks(data)
    uses = data.paired("real", "base/uniform", "lib/uniform", "uses")
    summary["small_n"] = {"real, library-using tasks, library (uniform)": t_interval(uses)}
    figures(data, summary)
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=1))
    (RESULTS / "report.md").write_text(report(summary))
    from library_tax import after_results, router, swapped, task_weights  # import this module

    text = report(summary)
    if task_weights.PATH.exists():
        s = task_weights.summary(data)
        (RESULTS / "task_weights.json").write_text(json.dumps(s, indent=1))
        text += task_weights.section(data, s)
    if after_results.PATH.exists() and task_weights.PATH.exists():
        s = after_results.summary(data)
        (RESULTS / "after_results.json").write_text(json.dumps(s, indent=1))
        text += after_results.section(s)
    if swapped.PATH.exists() and task_weights.PATH.exists():
        s = swapped.summary(data)
        (RESULTS / "swapped.json").write_text(json.dumps(s, indent=1))
        text += swapped.section(s)
        if router.PATH.exists():
            s = router.summary(data)
            (RESULTS / "router.json").write_text(json.dumps(s, indent=1))
            text += router.section(s)
    (RESULTS / "report.md").write_text(text)


if __name__ == "__main__":
    main()
