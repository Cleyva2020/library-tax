"""Every figure and number in the README, computed from results/ alone (no searching).

Writes figures/*.png, results/summary.json (all estimates with 95% bootstrap intervals over
tasks) and results/report.md (the same numbers as tables).
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from library_tax.experiment import BUDGET, RESULTS
from library_tax.programs import parse
from library_tax.search import BASE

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

    def diff(self, source: str, a: str, b: str, which: str = "all", both: bool = False):
        """Mean paired cost(b) - cost(a) over tasks fit by at least one (or both) of the two."""
        rows = self.pairs(source, a, b, which)
        keep = [
            (x, y) for x, y in rows if (x["fit"] and y["fit"] if both else x["fit"] or y["fit"])
        ]
        return boot(np.mean, np.array([cost(y) - cost(x) for x, y in keep]))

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
    refund = boot(lambda u, v: 1 - v.mean() / u.mean() if u.mean() else math.nan, tu, tl)
    return dict(uniform=boot(np.mean, tu), learned=boot(np.mean, tl), refund=refund)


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
    return dict(
        violations=sum(math.log2(r["evals"]) > r["bits"] + 1e-9 for r in fit),
        checked=len(fit),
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
    return out


def figures(data: Data, summary: dict) -> None:
    FIGURES.mkdir(exist_ok=True)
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


def fmt(b: dict, digits: int = 2) -> str:
    if b.get("est") is None:
        return "n/a"
    return f"{b['est']:.{digits}f} [{b['lo']:.{digits}f}, {b['hi']:.{digits}f}]"


def report(summary: dict) -> str:
    """The summary as markdown tables, so every README number has a visible source."""
    out = ["# Results report", "", "Generated from results/ by `make reproduce`.", ""]
    for s in SOURCES:
        t = summary["table"][s]
        out += [f"## {TITLE[s]}: {t['n']} held-out tasks", ""]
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
        out.append("")
    out += ["## Tax and refund on library-free held-out tasks", ""]
    out += ["Tax: change in log2 E, library at the MDL stop minus base, same weighting.", ""]
    tax = {**summary["tax"], "real, folds that built a library (exploratory)": None}
    tax[next(reversed(tax))] = summary["tax_with_library"]
    for s, tx in tax.items():
        out += [f"- {s}, n={tx['uniform']['n']}: uniform weights {fmt(tx['uniform'])}, "]
        out[-1] += f"learned weights {fmt(tx['learned'])}, refund {fmt(tx['refund'])}"
    out += ["", "## Library-size sweep", ""]
    for s in SOURCES:
        sw = summary["sweep"][s]
        out += [f"- {s}: k_MDL by fold {list(sw['k_mdl'].values())}, k_U by fold "]
        out[-1] += f"{list(sw['k_uniform'].values())}; argmin uniform {sw['uniform']['argmin']}, "
        out[-1] += f"learned {sw['learned']['argmin']}"
        for w, rule in (("learned", "k_mdl"), ("uniform", "k_mdl"), ("uniform", "k_uniform")):
            r = sw[w][rule]
            out += [f"  - {w} weights, stop at {rule}: regret {r['regret']:.2f}, "]
            out[-1] += f"vs best {fmt(r['vs_best'])}"
        out += [f"  - slope per abstraction: uniform {fmt(sw['uniform']['slope'], 3)}, "]
        out[-1] += f"learned {fmt(sw['learned']['slope'], 3)}"
    b = summary["bound"]
    out += ["", "## Counting bound", ""]
    out += [f"- violations: {b['violations']} of {b['checked']} fit records"]
    out += [f"- held-out 2x2 pairs: {b['n']}; Pearson r(bits, log2 E) = {b['pearson']:.3f}"]
    out += [f"- median {k}: {fmt(v)} bits" for k, v in b["median"].items()]
    cu = summary["currency"]
    out += ["", "## One currency (slope of change in log2 E on change in bits)", ""]
    out += [
        f"- {k}: {cu[k]['est']:.3f} [{cu[k]['ci'][0]:.3f}, {cu[k]['ci'][1]:.3f}]"
        for k in cu
        if k != "n"
    ]
    out += [f"- pairs: {cu['n']}", "", "## Wake-sleep on all 400 training tasks", ""]
    out += [
        "| wake | fit | solved | fit-but-wrong | library after this wake |",
        "|---|---|---|---|---|",
    ]
    for w in summary["wakes"]:
        lib = "; ".join(f"{f} = {b} ({len(w['uses'][f])} tasks)" for f, b in w["library"].items())
        out.append(f"| {w['wake']} | {w['fit']} | {w['solved']} | {w['wrong']} | {lib or 'none'} |")
    out += ["", "Tasks using each abstraction of the final library:", ""]
    out += [f"- {f}: {', '.join(ts)}" for f, ts in summary["wakes"][-1]["uses"].items()]
    out += [
        "",
        "## Controls",
        "",
        f"- positive, hidden abstractions recovered: {summary['recovered']}",
    ]
    out += [f"- negative, MDL library size by fold: {summary['negative_k_mdl']}"]
    out += [
        f"- positive, solved share lib/learned minus base/uniform: {fmt(summary['solve_gain'], 3)}"
    ]
    out += [
        f"- positive, uses library and fit by both: change in log2 E {fmt(summary['uses_both'])}"
    ]
    out += ["", "## Exploratory analyses (not registered)", ""]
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
    if tr := summary["transfer"]:
        out += ["", "## Transfer to ARC-AGI-1 evaluation (one run)", ""]
        out += ["| cell | fit | solved | fit-but-wrong | tasks fit |", "|---|---|---|---|---|"]
        for c, v in tr["cells"].items():
            tasks = ", ".join(tr["fit_tasks"][c])
            out += [f"| {c} | {v['fit']} | {v['solved']} | {v['wrong']} | {tasks} |"]
        out += ["", f"Tasks solved, lib/learned minus base/uniform: {fmt(tr['solved_gain'], 0)}"]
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
    figures(data, summary)
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=1))
    (RESULTS / "report.md").write_text(report(summary))


if __name__ == "__main__":
    main()
