"""Shared helpers: random grids and tasks generated from known programs."""

from __future__ import annotations

import numpy as np

from library_tax.grids import Grid, Task
from library_tax.programs import Library, Tree, run


def random_grid(rng: np.random.Generator, lo: int = 2, hi: int = 8) -> Grid:
    h, w = rng.integers(lo, hi + 1, size=2)
    g = rng.integers(1, 10, size=(h, w)).astype(np.uint8)
    g[rng.random((h, w)) < 0.5] = 0
    return g


def task_from(program: Tree, inputs: list[Grid], library: Library | None = None) -> Task | None:
    """A task whose outputs are the program's outputs, or None if the program fails."""
    outs = [run(program, g, library or {}) for g in inputs]
    if any(o is None for o in outs):
        return None
    pairs = tuple(zip(inputs, outs, strict=True))
    return Task("t", pairs[:-1], pairs[-1:])
