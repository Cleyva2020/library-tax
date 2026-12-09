"""Run the experiments and write raw results to results/; analysis.py makes figures from them.

`main` runs wake-sleep, the held-out 2x2 and the library-size sweep on the real training
tasks and both controls. `transfer` runs ARC-AGI-1 evaluation once, after everything else.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from concurrent.futures import Executor, ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from library_tax.controls import control_tasks, expand, probe_grids, recovered
from library_tax.grids import Task, load_tasks
from library_tax.library import Step, compress, mdl_stop, symbol_counts
from library_tax.programs import Tree, inline, nodes, parse, run, same_grid, show
from library_tax.search import (
    UNITS_PER_BIT,
    Grammar,
    Result,
    log2_trees_upto,
    make_grammar,
    search,
)

BUDGET = 2**17
FOLDS, WAKES, SWEEP_MAX, WORKERS, N_CONTROL = 5, 3, 16, 8, 200
DATA, RESULTS = Path("data/arc-agi-1/data"), Path("results")


def _search(job: tuple) -> Result:
    return search(*job)


def _compress(job: tuple[list[Tree], int, bool]) -> list[Step]:
    return compress(*job)


def parallel(fn, jobs: list, pool: Executor | None) -> list:
    """Map in worker processes when a pool is given; order is preserved."""
    return list(pool.map(fn, jobs, chunksize=1) if pool else map(fn, jobs))


def record(
    source: str,
    fold: int,
    stage: str,
    k: int,
    weighting: str,
    task: Task,
    grammar: Grammar,
    r: Result,
    log2_trees: dict,
) -> dict:
    """One search outcome: fit, solved on test, evaluations, bits and the bound's terms."""
    fit = r.program is not None
    lib = grammar.library
    solved = fit and all(same_grid(run(r.program, i, lib), o) for i, o in task.test)
    trees = log2_trees.get(round(r.bits * UNITS_PER_BIT)) if fit else None
    return dict(
        source=source,
        fold=fold,
        stage=stage,
        k=k,
        weighting=weighting,
        task=task.name,
        fit=fit,
        solved=solved,
        evals=r.evals,
        bits=r.bits,
        before=r.before,
        level_size=r.level_size,
        log2_trees=trees,
        program=show(r.program) if fit else None,
        uses_library=fit and any(n[0] in lib for n in nodes(r.program)),
    )


def tree_counts(grammar: Grammar, results: list[Result]) -> dict[int, float]:
    """log2 #trees(cost <= c) for the costs of the programs found with this grammar."""
    costs = {round(r.bits * UNITS_PER_BIT) for r in results if r.program is not None}
    if not costs:
        return {}
    table = log2_trees_upto(grammar, max(costs))
    return {c: float(table[c]) for c in costs}


@dataclass
class Run:
    """One wake-sleep run: learn on `train`, evaluate on `test` (empty for the full run)."""

    source: str
    fold: int
    train: list[Task]
    test: list[Task]
    grammar: Grammar = field(default_factory=lambda: make_grammar({}))
    corpus: dict[str, Tree] = field(default_factory=dict)
    history: list[dict] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)


def wake_sleep(runs: list[Run], base: dict, budget: int, pool, records: list) -> None:
    """Search, compress, refit, search again: all runs advance in lockstep."""
    for wake in range(WAKES):
        jobs = [(t, r.grammar, budget) for r in runs for t in r.train]
        flat = iter(
            [base[r.source, t.name] for r in runs for t in r.train]
            if wake == 0
            else parallel(_search, jobs, pool)
        )
        for r in runs:
            found = [next(flat) for _ in r.train]
            counts = tree_counts(r.grammar, found)
            weighting = "uniform" if wake == 0 else "learned"
            for t, res in zip(r.train, found, strict=True):
                k = len(r.grammar.library)
                records.append(
                    record(r.source, r.fold, f"wake{wake}", k, weighting, t, r.grammar, res, counts)
                )
                if res.program is not None:
                    r.corpus[t.name] = inline(res.program, r.grammar.library)
        last = wake == WAKES - 1
        corpora = [[r.corpus[n] for n in sorted(r.corpus)] for r in runs]
        for r, steps in zip(
            runs, parallel(_compress, [(c, SWEEP_MAX, last) for c in corpora], pool), strict=True
        ):
            k = mdl_stop(steps)
            r.grammar = make_grammar(steps[k].library, symbol_counts(steps[k].corpus))
            r.steps = steps
            names = sorted(r.corpus)
            uses = {
                f: [
                    n
                    for n, p in zip(names, steps[k].corpus, strict=True)
                    if any(m[0] == f for m in nodes(p))
                ]
                for f in steps[k].library
            }
            r.history.append(
                dict(
                    wake=wake,
                    k_mdl=k,
                    library={f: show(b) for f, b in steps[k].library.items()},
                    uses=uses,
                )
            )


def heldout(runs: list[Run], base: dict, budget: int, pool, records: list) -> None:
    """The library-size sweep on held-out tasks; k = 0 and k = k_MDL give the 2x2."""
    jobs, meta = [], []
    for r in runs:
        for k, step in enumerate(r.steps):
            for weighting in ("uniform", "learned"):
                counts = None if weighting == "uniform" else symbol_counts(step.corpus)
                grammar = make_grammar(step.library, counts)
                tasks = [] if (k, weighting) == (0, "uniform") else r.test
                jobs += [(t, grammar, budget) for t in tasks]
                meta.append((r, k, weighting, grammar, len(tasks)))
    flat = iter(parallel(_search, jobs, pool))
    for r, k, weighting, grammar, n in meta:
        found = [next(flat) for _ in range(n)] or [base[r.source, t.name] for t in r.test]
        counts = tree_counts(grammar, found)
        for t, res in zip(r.test, found, strict=True):
            records.append(
                record(r.source, r.fold, "heldout", k, weighting, t, grammar, res, counts)
            )


def summarise(r: Run, probes) -> dict:
    """What analysis needs about a run's library sequence."""
    k = mdl_stop(r.steps)
    return dict(
        source=r.source,
        fold=r.fold,
        k_mdl=k,
        history=r.history,
        k_uniform=int(np.argmin([s.dl_uniform for s in r.steps])),
        dl=[s.dl for s in r.steps],
        dl_uniform=[s.dl_uniform for s in r.steps],
        library=[show(b) for b in r.steps[-1].library.values()],
        counts=[dict(symbol_counts(s.corpus)) for s in r.steps],
        recovered=recovered(r.steps[k].library, probes) if r.source == "positive" else None,
    )


def folds_of(tasks: list[Task]) -> dict[str, int]:
    order = np.random.default_rng(0).permutation(sorted(t.name for t in tasks))
    return {name: i % FOLDS for i, name in enumerate(order)}


def main(budget: int = BUDGET) -> None:
    real = load_tasks(DATA / "training")
    controls = {
        kind: control_tasks(kind, real, N_CONTROL, seed)
        for kind, seed in (("positive", 1), ("negative", 2))
    }
    sources = {"real": real, **{k: [t for t, _ in v] for k, v in controls.items()}}
    runs = [Run("real", -1, real, [])]
    for source, tasks in sources.items():
        fold = folds_of(tasks)
        for f in range(FOLDS):
            train = [t for t in tasks if fold[t.name] != f]
            runs.append(Run(source, f, train, [t for t in tasks if fold[t.name] == f]))
    records: list[dict] = []
    with ProcessPoolExecutor(WORKERS) as pool:
        everything = [(s, t) for s, tasks in sources.items() for t in tasks]
        found = parallel(_search, [(t, make_grammar({}), budget) for _, t in everything], pool)
        base = {(s, t.name): r for (s, t), r in zip(everything, found, strict=True)}
        wake_sleep(runs, base, budget, pool, records)
        heldout(runs[1:], base, budget, pool, records)
    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / "searches.jsonl", "w") as f:
        f.writelines(json.dumps(x) + "\n" for x in records)
    probes = probe_grids()
    (RESULTS / "runs.json").write_text(json.dumps([summarise(r, probes) for r in runs]))
    with open(RESULTS / "control_tasks.jsonl", "w") as f:
        for kind, items in controls.items():
            for task, program in items:
                f.write(
                    json.dumps(
                        dict(
                            task=task.name,
                            kind=kind,
                            program=show(program),
                            base_program=show(expand(program)),
                        )
                    )
                    + "\n"
                )


def transfer(budget: int = BUDGET) -> None:
    """The library learned on all training tasks, on ARC-AGI-1 evaluation. Run once."""
    full = next(r for r in json.loads((RESULTS / "runs.json").read_text()) if r["fold"] == -1)
    k = full["k_mdl"]
    library = {f"f{i + 1}": parse(b) for i, b in enumerate(full["library"][:k])}
    grammars = {
        (0, "uniform"): make_grammar({}),
        (0, "learned"): make_grammar({}, Counter(full["counts"][0])),
        (k, "uniform"): make_grammar(library),
        (k, "learned"): make_grammar(library, Counter(full["counts"][k])),
    }
    tasks = load_tasks(DATA / "evaluation")
    records = []
    with ProcessPoolExecutor(WORKERS) as pool:
        for (kk, weighting), grammar in grammars.items():
            found = parallel(_search, [(t, grammar, budget) for t in tasks], pool)
            counts = tree_counts(grammar, found)
            records += [
                record("evaluation", -1, "transfer", kk, weighting, t, grammar, r, counts)
                for t, r in zip(tasks, found, strict=True)
            ]
    with open(RESULTS / "transfer.jsonl", "w") as f:
        f.writelines(json.dumps(x) + "\n" for x in records)


def tiebreaks(budget: int = BUDGET, orders: int = 5) -> None:
    """The positive control's held-out 2x2 again under other tie-break orders.

    Libraries and weights are those in runs.json, so only the order within cost levels changes.
    Order 0 is the original order and must reproduce results/searches.jsonl exactly.
    """
    runs = {(r["source"], r["fold"]): r for r in json.loads((RESULTS / "runs.json").read_text())}
    tasks = [t for t, _ in control_tasks("positive", load_tasks(DATA / "training"), N_CONTROL, 1)]
    fold = folds_of(tasks)
    jobs, meta = [], []
    for f in range(FOLDS):
        run, test = runs["positive", f], [t for t in tasks if fold[t.name] == f]
        k = run["k_mdl"]
        library = {f"f{i + 1}": parse(b) for i, b in enumerate(run["library"][:k])}
        grammars = {
            (0, "uniform"): make_grammar({}),
            (0, "learned"): make_grammar({}, Counter(run["counts"][0])),
            (k, "uniform"): make_grammar(library),
            (k, "learned"): make_grammar(library, Counter(run["counts"][k])),
        }
        for order in range(orders):
            for (kk, weighting), grammar in grammars.items():
                jobs += [(t, grammar, budget, order) for t in test]
                meta += [(f, kk, weighting, grammar, t, order) for t in test]
    with ProcessPoolExecutor(WORKERS) as pool:
        found = parallel(_search, jobs, pool)
    with open(RESULTS / "tiebreaks.jsonl", "w") as out:
        for (f, kk, weighting, grammar, t, order), r in zip(meta, found, strict=True):
            rec = record("positive", f, "tiebreak", kk, weighting, t, grammar, r, {})
            out.write(json.dumps(rec | dict(tiebreak=order, lib_evals=r.lib_evals)) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["main", "transfer", "tiebreaks"])
    stage = parser.parse_args().stage
    dict(main=main, transfer=transfer, tiebreaks=tiebreaks)[stage]()
