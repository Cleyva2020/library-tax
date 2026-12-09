"""The whole pipeline on synthetic tasks where the right answer is known.

Planted reuse (the positive control) must be recovered and must speed up held-out search;
random programs (the negative control) must not produce a library. With fewer than about a
hundred training tasks the learner has too little reuse to pay for definitions, so the test
uses 120.
"""

import numpy as np
import pytest

from conftest import random_grid
from library_tax import experiment
from library_tax.controls import control_tasks, probe_grids, recovered
from library_tax.experiment import Run, heldout, wake_sleep
from library_tax.grids import Task
from library_tax.library import mdl_stop
from library_tax.search import make_grammar, search

BUDGET = 2**12


@pytest.fixture
def small(monkeypatch):
    """Three wakes as in the experiment; the sweep stops at 7 abstractions to save time."""
    monkeypatch.setattr(experiment, "SWEEP_MAX", 7)


def _pipeline(kind: str, seed: int):
    rng = np.random.default_rng(seed)
    sources = []
    for i in range(40):
        grids = [random_grid(rng, 2, 6) for _ in range(4)]
        sources.append(Task(f"s{i}", tuple((g, g) for g in grids[:3]), ((grids[3], grids[3]),)))
    tasks = [t for t, _ in control_tasks(kind, sources, 150, seed)]
    run = Run(kind, 0, tasks[:120], tasks[120:])
    base = {(kind, t.name): search(t, make_grammar({}), BUDGET) for t in tasks}
    records: list[dict] = []
    wake_sleep([run], base, BUDGET, None, records)
    heldout([run], base, BUDGET, None, records)
    return run, [r for r in records if r["stage"] == "heldout"]


def _fit(held, k, weighting):
    return sum(r["fit"] for r in held if r["k"] == k and r["weighting"] == weighting)


def test_planted_library_is_recovered_and_speeds_up_held_out_search(small):
    run, held = _pipeline("positive", 0)
    k = mdl_stop(run.steps)
    assert len(recovered(run.steps[k].library, probe_grids())) >= 4
    assert _fit(held, k, "learned") >= _fit(held, 0, "uniform") + 9  # +30% of 30 tasks


def test_random_programs_yield_no_library(small):
    run, held = _pipeline("negative", 1)
    k = mdl_stop(run.steps)
    assert k <= 1
    assert abs(_fit(held, k, "uniform") - _fit(held, 0, "uniform")) <= 2
