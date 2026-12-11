"""A learned router for the by-use weights (PREDICTIONS.md, fourth addendum).

Per fold, a logistic regression on generic statistics of a task's training examples is fit to
the fold's training tasks and their by-use groups, and predicts each held-out task's group. No
search is needed: a held-out task's cost is the by-use arm's (right group) when the prediction
is right and the swapped arm's (wrong group) when it is wrong, five-order averages.

`run` fits and writes results/router.jsonl; `summary` and `section` read results/ only.
"""

from __future__ import annotations

import json
import math

import numpy as np

from library_tax.after_results import boot_clusters
from library_tax.analysis import RESULTS, Data, boot, jsonl
from library_tax.controls import control_tasks
from library_tax.experiment import DATA, N_CONTROL, folds_of
from library_tax.grids import Task, load_tasks
from library_tax.swapped import library_costs
from library_tax.task_weights import shape, training

PATH = RESULTS / "router.jsonl"
FEATURES = (
    "output/input height",
    "output/input width",
    "output/input area",
    "colours in input",
    "colours in output",
    "output left-right symmetric",
    "output up-down symmetric",
    "input left-right symmetric",
    "input up-down symmetric",
    "share of equal cells (same shape, else 0)",
)
PENALTY = 1.0  # L2 strength on standardised coefficients, fixed before any fit
GROUPS = ("free", "uses")


def features(task: Task) -> np.ndarray:
    """The FEATURES of a task, averaged over its training examples (test pairs are unused)."""
    rows = []
    for i, o in task.train:
        same = i.shape == o.shape
        rows.append(
            [
                o.shape[0] / i.shape[0],
                o.shape[1] / i.shape[1],
                o.size / i.size,
                len(np.unique(i)),
                len(np.unique(o)),
                float(np.array_equal(o, o[:, ::-1])),
                float(np.array_equal(o, o[::-1, :])),
                float(np.array_equal(i, i[:, ::-1])),
                float(np.array_equal(i, i[::-1, :])),
                float(np.mean(i == o)) if same else 0.0,
            ]
        )
    return np.mean(rows, axis=0)


def fit(x: np.ndarray, y: np.ndarray, penalty: float = PENALTY) -> dict:
    """L2-penalised logistic regression by Newton's method on standardised features.

    Minimises the summed log-loss plus penalty/2 times the squared coefficients (the intercept
    is not penalised). Features with no spread on the training tasks are left at zero.
    """
    mean, std = x.mean(axis=0), x.std(axis=0)
    std = np.where(std > 0, std, 1.0)
    z = np.column_stack([np.ones(len(x)), (x - mean) / std])
    w = np.zeros(z.shape[1])
    reg = np.full(z.shape[1], penalty)
    reg[0] = 0.0
    for _ in range(100):
        p = 1 / (1 + np.exp(-z @ w))
        grad = z.T @ (p - y) + reg * w
        hess = (z * (p * (1 - p))[:, None]).T @ z + np.diag(reg) + 1e-9 * np.eye(len(w))
        step = np.linalg.solve(hess, grad)
        w -= step
        if np.max(np.abs(step)) < 1e-10:
            break
    return dict(mean=mean.tolist(), std=std.tolist(), intercept=float(w[0]), coef=w[1:].tolist())


def predict(model: dict, x: np.ndarray) -> np.ndarray:
    """Probability of the library-using group."""
    z = (x - np.array(model["mean"])) / np.array(model["std"])
    return 1 / (1 + np.exp(-(model["intercept"] + z @ np.array(model["coef"]))))


def shape_rule(train_shapes: list[str], train_groups: list[str]) -> dict:
    """Each shape group goes to the by-use group most of its training tasks are in (a tie, or a
    shape with no training task, goes to the majority over all training tasks; a tie there goes
    to library-using)."""
    overall = "free" if train_groups.count("free") > train_groups.count("uses") else "uses"
    rule = {}
    for s in ("larger", "same", "smaller"):
        g = [u for t, u in zip(train_shapes, train_groups, strict=True) if t == s]
        n_uses, n_free = g.count("uses"), g.count("free")
        rule[s] = "uses" if n_uses > n_free else "free" if n_free > n_uses else overall
    return rule


def run() -> None:
    """Fit the router per fold and record every held-out task's predictions."""
    data, made = Data(), control_tasks("positive", load_tasks(DATA / "training"), N_CONTROL, 1)
    tasks = {t.name: t for t, _ in made}
    fold_of = folds_of(list(tasks.values()))
    out = []
    for fold, (programs, _, use) in training(data).items():
        names = sorted(programs)
        x = np.array([features(tasks[n]) for n in names])
        y = np.array([use[n] == "uses" for n in names], dtype=float)
        model = fit(x, y)
        rule = shape_rule([shape(tasks[n]) for n in names], [use[n] for n in names])
        out.append(
            dict(kind="model", fold=fold, features=list(FEATURES), penalty=PENALTY, rule=rule)
            | model
            | dict(n_train=len(names), n_train_uses=int(y.sum()))
        )
        for name in sorted(n for n in tasks if fold_of[n] == fold):
            p = float(predict(model, features(tasks[name])[None, :])[0])
            truth = "uses" if data.uses_library("positive", name) else "free"
            rec = dict(kind="prediction", task=name, fold=fold, group=truth, p_uses=p)
            rec |= dict(router="uses" if p >= 0.5 else "free", always="uses")
            out.append(rec | dict(by_shape=rule[shape(tasks[name])]))
    with open(PATH, "w") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in out)


def routed_cost(right: np.ndarray, swapped: np.ndarray, correct: np.ndarray) -> np.ndarray:
    """A task's cost under a router: the right group's cost if routed correctly, else the
    wrong group's."""
    return np.where(correct, right, swapped)


Z975 = 1.959963984540054


def wilson(k: int, n: int) -> tuple[float, float]:
    """Wilson score 95% interval for k successes in n."""
    p, d = k / n, 1 + Z975**2 / n
    centre = (p + Z975**2 / (2 * n)) / d
    half = Z975 * math.sqrt(p * (1 - p) / n + Z975**2 / (4 * n * n)) / d
    return centre - half, centre + half


def exact(k: int, n: int) -> tuple[float, float]:
    """Clopper-Pearson (exact binomial) 95% interval for k successes in n, by bisection."""

    def cdf(x: int, q: float) -> float:
        return sum(math.comb(n, i) * q**i * (1 - q) ** (n - i) for i in range(x + 1))

    def bisect(above) -> float:
        lo, hi = 0.0, 1.0
        for _ in range(100):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if above(mid) else (mid, hi)
        return (lo + hi) / 2

    lower = 0.0 if k == 0 else bisect(lambda q: 1 - cdf(k - 1, q) >= 0.025)
    upper = 1.0 if k == n else bisect(lambda q: cdf(k, q) <= 0.025)
    return lower, upper


def rule(lo: float, hi: float, bound: float, below: bool) -> str:
    """Confirmed if the interval lies on the predicted side of the bound, refuted if it lies
    on the other side, inconclusive otherwise."""
    if (hi < bound) if below else (lo > bound):
        return "confirmed"
    if (lo > bound) if below else (hi < bound):
        return "refuted"
    return "inconclusive"


def share(usage: np.ndarray, routed: np.ndarray, right: np.ndarray) -> float:
    """Share of the perfect router's saving over usage weights that a router obtains."""
    return float((usage.mean() - routed.mean()) / (usage.mean() - right.mean()))


def _both(stat, folds: np.ndarray, *arrays: np.ndarray) -> dict:
    return dict(tasks=boot(stat, *arrays), folds=boot_clusters(stat, folds, *arrays))


def summary(data: Data) -> dict:
    tasks, costs, _ = library_costs(data)
    pred = {r["task"]: r for r in jsonl(PATH) if r["kind"] == "prediction"}
    models = [r for r in jsonl(PATH) if r["kind"] == "model"]
    truth = np.array([pred[t]["group"] for t in tasks])
    folds = np.array([pred[t]["fold"] for t in tasks])
    right, usage, swapped = costs["right"], costs["usage"], costs["swapped"]
    out: dict = dict(n=len(tasks), n_uses=int((truth == "uses").sum()), routers={})
    out["perfect_saving"] = _both(np.mean, folds, usage - right)
    for name in ("router", "always", "by_shape"):
        guess = np.array([pred[t][name] for t in tasks])
        wrong = (guess != truth).astype(float)
        c = routed_cost(right, swapped, guess == truth)
        out["routers"][name] = dict(
            misrouted=_both(np.mean, folds, wrong),
            uses_sent_free=int(((truth == "uses") & (guess == "free")).sum()),
            free_sent_uses=int(((truth == "free") & (guess == "uses")).sum()),
            cost=_both(np.mean, folds, c),
            saving=_both(np.mean, folds, usage - c),
            share_of_perfect=_both(share, folds, usage, c, right),
        )
    t = out["routers"]["router"]
    k = round(t["misrouted"]["tasks"]["est"] * len(tasks))
    t["misrouted_count"] = dict(
        k=k, n=len(tasks), upper_tasks=round(t["misrouted"]["tasks"]["hi"] * len(tasks))
    )
    t["misrouted_count"] |= dict(wilson=wilson(k, len(tasks)), exact=exact(k, len(tasks)))
    out["verdicts"] = dict(
        T1=rule(t["misrouted"]["tasks"]["lo"], t["misrouted"]["tasks"]["hi"], 0.15, below=True),
        T2=rule(t["saving"]["tasks"]["lo"], t["saving"]["tasks"]["hi"], 0.0, below=False),
    )
    out["models"] = [
        dict(
            fold=m["fold"],
            intercept=m["intercept"],
            coef=dict(zip(FEATURES, m["coef"], strict=True)),
        )
        | dict(rule=m["rule"], n_train=m["n_train"], n_train_uses=m["n_train_uses"])
        for m in models
    ]
    return out


def render(b: dict, digits: int = 2) -> str:
    """Estimate with its intervals over tasks and over folds."""
    a, f = b["tasks"], b["folds"]
    return (
        f"{a['est']:.{digits}f} [{a['lo']:.{digits}f}, {a['hi']:.{digits}f}], "
        f"folds [{f['lo']:.{digits}f}, {f['hi']:.{digits}f}]"
    )


def t1_note(tasks: dict, count: dict) -> str:
    """Why T1's interval does or does not lie below the bar, with binomial intervals beside."""
    w, e, side = count["wilson"], count["exact"], "lies" if tasks["hi"] < 0.15 else "does not lie"
    return (
        f"T1: the upper end over tasks is {tasks['hi']:.3f}, {count['upper_tasks']} of "
        f"{count['n']} tasks, so the interval {side} below 0.15. For {count['k']} of "
        f"{count['n']} misrouted, the Wilson interval is [{w[0]:.3f}, {w[1]:.3f}] and the exact "
        f"binomial interval [{e[0]:.3f}, {e[1]:.3f}]."
    )


def section(s: dict) -> str:
    """The fourth addendum's results for results/report.md."""

    def show(b: dict, digits: int = 2) -> str:
        return render(b, digits)

    out = ["", "## A learned router for the by-use weights (fourth addendum)", ""]
    out += ["Positive control, registered in PREDICTIONS.md before the router was fit. A held-out "]
    out[-1] += "task costs the by-use arm's five-order average if routed to its own group and the "
    out[-1] += "swapped arm's if not; no new search. 95% intervals over tasks, then folds. "
    out[-1] += f"{s['n']} tasks, {s['n_uses']} library-using. Perfect routing saves "
    out[-1] += f"{show(s['perfect_saving'])} bits per task over usage weights."
    out += ["", "| router | misrouted | library-using sent free | library-free sent to library "]
    out[-1] += "group | mean cost | saving over usage weights | share of the perfect saving |"
    out += ["|---|---|---|---|---|---|---|"]
    names = {"router": "logistic", "always": "always library-using", "by_shape": "by shape"}
    for k, label in names.items():
        r = s["routers"][k]
        out += [
            f"| {label} | {show(r['misrouted'], 3)} | {r['uses_sent_free']} | "
            f"{r['free_sent_uses']} | {show(r['cost'])} | {show(r['saving'])} | "
            f"{show(r['share_of_perfect'])} |"
        ]
    t, v = s["routers"]["router"], s["verdicts"]
    out += ["", "| | prediction | observed | verdict |", "|---|---|---|---|"]
    out += [f"| T1 | router misroutes under 0.15 | {show(t['misrouted'], 3)} | {v['T1']} |"]
    out += [f"| T2 | routed search cheaper than usage weights | {show(t['saving'])} | {v['T2']} |"]
    out += ["", t1_note(t["misrouted"]["tasks"], t["misrouted_count"])]
    out += ["", "Coefficients per fold (standardised features; positive favours library-using):"]
    for m in s["models"]:
        coef = ", ".join(f"{k} {x:+.2f}" for k, x in m["coef"].items())
        out += [f"- fold {m['fold']} ({m['n_train_uses']} of {m['n_train']} training tasks "]
        out[-1] += (
            f"library-using; shape rule {m['rule']}): intercept {m['intercept']:+.2f}; {coef}"
        )
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    run()
