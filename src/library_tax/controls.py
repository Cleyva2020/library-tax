"""Control tasks on real ARC input grids, where the right answer about reuse is known.

Positive control: programs are chains of a hidden library (mirrors, rotations, tiles), so
reuse is planted and library learning should find it. Negative control: uniformly random
programs of the base algebra, so there is no reuse beyond chance.
"""

from __future__ import annotations

from functools import cache

import numpy as np

from library_tax.grids import BINARY, UNARY, Grid, Task
from library_tax.programs import Library, Tree, X, inline, parse, run, same_grid

HIDDEN: dict[str, Tree] = {
    name: parse(text)
    for name, text in {
        "mirror_h": "hcat(a, flip_lr(a))",
        "mirror_v": "vcat(a, flip_ud(a))",
        "rot90": "transpose(flip_ud(a))",
        "rot180": "flip_ud(flip_lr(a))",
        "tile_h": "hcat(a, a)",
        "tile_v": "vcat(a, a)",
    }.items()
}
_UNARY, _BINARY = list(UNARY), list(BINARY)


def positive_program(rng: np.random.Generator) -> Tree:
    """A chain of 1-3 hidden abstractions, half the time on top of one base unary op."""
    program = X if rng.random() < 0.5 else (_UNARY[rng.integers(len(_UNARY))], X)
    names = list(HIDDEN)
    for _ in range(rng.integers(1, 4)):
        program = (names[rng.integers(len(names))], program)
    return program


@cache
def _n_trees(n: int) -> int:
    """Number of base-algebra trees with n nodes."""
    if n == 1:
        return 1
    pairs = sum(_n_trees(i) * _n_trees(n - 1 - i) for i in range(1, n - 1))
    return len(_UNARY) * _n_trees(n - 1) + len(_BINARY) * pairs


def random_tree(n: int, rng: np.random.Generator) -> Tree:
    """A tree drawn uniformly from all base-algebra trees with exactly n nodes."""
    if n == 1:
        return X
    r = rng.random() * _n_trees(n) - len(_UNARY) * _n_trees(n - 1)
    if r < 0:
        return (_UNARY[rng.integers(len(_UNARY))], random_tree(n - 1, rng))
    for i in range(1, n - 1):
        r -= len(_BINARY) * _n_trees(i) * _n_trees(n - 1 - i)
        if r < 0 or i == n - 2:
            op = _BINARY[rng.integers(len(_BINARY))]
            return (op, random_tree(i, rng), random_tree(n - 1 - i, rng))
    raise AssertionError("unreachable")


def make_task(name: str, program: Tree, source: Task, library: Library) -> Task | None:
    """Apply a program to a real task's inputs; None if it fails or changes nothing."""
    pairs = []
    for split in (source.train, source.test):
        outs = [run(program, g, library) for g, _ in split]
        if any(o is None for o in outs):
            return None
        outs = [np.ascontiguousarray(o) for o in outs]
        pairs.append(tuple((g, o) for (g, _), o in zip(split, outs, strict=True)))
    if all(same_grid(g, o) for g, o in pairs[0]):
        return None
    return Task(name, pairs[0], pairs[1])


def control_tasks(kind: str, sources: list[Task], n: int, seed: int) -> list[tuple[Task, Tree]]:
    """`n` tasks of the given kind ("positive" or "negative") with their generating programs."""
    rng = np.random.default_rng(seed)
    out: list[tuple[Task, Tree]] = []
    while len(out) < n:
        if kind == "positive":
            program = positive_program(rng)
        else:
            program = random_tree(int(rng.integers(3, 7)), rng)
        source = sources[rng.integers(len(sources))]
        task = make_task(f"{kind[:3]}{len(out):03d}", program, source, HIDDEN)
        if task is not None:
            out.append((task, program))
    return out


def probe_grids(n: int = 64, seed: int = 0) -> list[Grid]:
    """Random grids (sides 1-10, half background) for testing two functions for equality."""
    rng = np.random.default_rng(seed)
    grids = []
    for _ in range(n):
        h, w = rng.integers(1, 11, size=2)
        g = rng.integers(1, 10, size=(h, w)).astype(np.uint8)
        g[rng.random((h, w)) < 0.5] = 0
        grids.append(g)
    return grids


def recovered(library: Library, probes: list[Grid]) -> list[str]:
    """Hidden abstractions that some learned abstraction computes exactly on every probe."""
    found = []
    for name, hidden in HIDDEN.items():
        for body in library.values():
            if all(same_grid(run(body, g, library), run(hidden, g, {})) for g in probes):
                found.append(name)
                break
    return found


def expand(program: Tree) -> Tree:
    """A positive-control program written in the base algebra."""
    return inline(program, HIDDEN)
