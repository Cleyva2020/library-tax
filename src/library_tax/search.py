"""Grammars and cost-ordered bottom-up enumeration with observational equivalence.

A grammar gives every symbol a code length. Costs are integers in units of 1/8 bit, rounded
up, so the quantised code still satisfies Kraft's inequality and the counting bound
"at most 2^c programs cost c bits or less" holds for exactly the order the search uses.
"""

from __future__ import annotations

import math
import zlib
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass

import numpy as np

from library_tax.grids import BINARY, UNARY, Grid, Task, colour_feasible
from library_tax.programs import Library, Tree, nodes, run

UNITS_PER_BIT = 8
BASE = ("x", *UNARY, *BINARY)  # 13 symbols


@dataclass(frozen=True)
class Grammar:
    """A symbol set with an integer cost per symbol (units of 1/8 bit)."""

    library: Mapping[str, Tree]
    cost: Mapping[str, int]

    def bits(self, program: Tree) -> float:
        return sum(self.cost[n[0]] for n in nodes(program)) / UNITS_PER_BIT


def make_grammar(library: Mapping[str, Tree], counts: Counter | None = None) -> Grammar:
    """Uniform weights if `counts` is None, else add-one unigram frequencies of the counts."""
    symbols = (*BASE, *library)
    total = sum(counts[s] for s in symbols) if counts is not None else 0
    cost = {}
    for s in symbols:
        p = 1 / len(symbols) if counts is None else (counts[s] + 1) / (total + len(symbols))
        cost[s] = math.ceil(-math.log2(p) * UNITS_PER_BIT - 1e-9)
    return Grammar(dict(library), cost)


def arity(symbol: str) -> int:
    return 0 if symbol == "x" else 2 if symbol in BINARY else 1


def log2_trees_upto(grammar: Grammar, max_cost: int) -> np.ndarray:
    """log2 of the number of trees costing at most c, for c = 0..max_cost (exact count)."""
    count = np.zeros(max_cost + 1)
    for c in range(max_cost + 1):
        total = 1.0 if c == grammar.cost["x"] else 0.0
        for s, q in grammar.cost.items():
            rest = c - q
            if rest < 0 or s == "x":
                continue
            total += count[rest] if arity(s) == 1 else count[: rest + 1] @ count[rest::-1]
        count[c] = total
    with np.errstate(divide="ignore"):
        return np.log2(np.cumsum(count))


@dataclass(frozen=True)
class Result:
    """Outcome of one search. `before` and `level_size` describe the solution's cost level."""

    evals: int
    program: Tree | None = None
    bits: float | None = None
    before: int = 0
    level_size: int = 0
    lib_evals: int = 0  # evaluated candidates that contain an abstraction


def _key(values: tuple[Grid, ...]) -> bytes:
    return b"".join(bytes(v.shape) + v.tobytes() for v in values)


_M1, _M2 = np.uint64(0xBF58476D1CE4E5B9), np.uint64(0x94D049BB133111EB)
_K1, _K2 = np.uint64(0x9E3779B97F4A7C15), np.uint64(0xC2B2AE3D27D4EB4F)


def _mix(z: np.ndarray) -> np.ndarray:
    """splitmix64 finaliser: turns structured integers into well-spread ones."""
    z = (z ^ (z >> np.uint64(30))) * _M1
    z = (z ^ (z >> np.uint64(27))) * _M2
    return z ^ (z >> np.uint64(31))


def _salt(symbol: str, library: Library, tiebreak: int = 0) -> np.uint64:
    text = symbol if symbol not in library else repr(library[symbol])
    text = f"{tiebreak}:{text}" if tiebreak else text
    return np.uint64(zlib.crc32(text.encode()))


def _lift(symbol: str, library: Library) -> Callable[..., tuple[Grid, ...] | None]:
    """Apply a symbol to tuples of child values (one grid per training input)."""
    if symbol in BINARY:
        f2 = BINARY[symbol]

        def apply2(a: tuple, b: tuple) -> tuple | None:
            out = tuple(f2(u, v) for u, v in zip(a, b, strict=True))
            return None if any(o is None for o in out) else out

        return apply2
    if symbol in UNARY:
        f1 = UNARY[symbol]
    else:
        body = library[symbol]

        def f1(g: Grid) -> Grid | None:
            return run(body, g, library)

    def apply1(a: tuple) -> tuple | None:
        out = tuple(f1(u) for u in a)
        return None if any(o is None for o in out) else out

    return apply1


def search(task: Task, grammar: Grammar, budget: int, tiebreak: int = 0) -> Result:
    """Enumerate programs by increasing cost, keeping one program per distinct output tuple.

    Every candidate executed counts as one evaluation, including failures and duplicates.
    Ties within a cost level are broken by a hash of the candidate's syntax tree: a fixed
    pseudo-random order that favours no symbol; `tiebreak` selects another such order.
    """
    if not colour_feasible(task):
        return Result(budget)  # no program can fit: identical to exhausting the budget
    inputs = tuple(i for i, _ in task.train)
    target = _key(tuple(o for _, o in task.train))
    lib, cost = grammar.library, grammar.cost
    apply = {s: _lift(s, lib) for s in cost if s != "x"}
    salt = {s: _salt(s, lib, tiebreak) for s in cost}
    unary = [(s, q) for s, q in cost.items() if arity(s) == 1]
    binary = [(s, q) for s, q in cost.items() if arity(s) == 2]

    values: list[tuple[Grid, ...]] = []
    recipe: list[tuple] = []  # (symbol, child ids...)
    hashes = np.zeros(budget + 1, dtype=np.uint64)
    levels: dict[int, np.ndarray] = {}  # cost -> ids of kept programs at that cost
    seen: set[bytes] = set()
    has_lib: list[bool] = []  # per kept program: does it contain an abstraction?
    evals, lib_evals, c, top = 0, 0, 0, max(cost.values())
    while evals < budget and c <= 2 * max(levels, default=0) + top:
        blocks: list[tuple[str, np.ndarray | None, np.ndarray | None]] = []
        if c == cost["x"]:
            blocks.append(("x", None, None))
        for s, q in unary:
            if c - q in levels:
                blocks.append((s, levels[c - q], None))
        for s, q in binary:
            for c1, ids1 in levels.items():
                if c - q - c1 in levels:
                    blocks.append((s, ids1, levels[c - q - c1]))
        if not blocks:
            c += 1
            continue
        parts = []
        with np.errstate(over="ignore"):
            for s, a, b in blocks:
                if a is None:
                    parts.append(_mix(np.array([salt[s]], dtype=np.uint64)))
                elif b is None:
                    parts.append(_mix(salt[s] + hashes[a] * _K1))
                else:
                    pair = hashes[a][:, None] * _K1 + hashes[b][None, :] * _K2
                    parts.append(_mix(salt[s] + pair).ravel())
        h = np.concatenate(parts)
        starts = np.cumsum([0] + [len(p) for p in parts])
        order = np.argsort(h, kind="stable")[: budget - evals]
        which = np.searchsorted(starts, order, side="right") - 1
        before, kept = evals, []
        offsets = (order - starts[which]).tolist()
        for cand, blk, off in zip(order.tolist(), which.tolist(), offsets, strict=True):
            s, a, b = blocks[blk]
            if a is None:
                out, kids = inputs, ()
            elif b is None:
                out, kids = apply[s](values[a[off]]), (int(a[off]),)
            else:
                i, j = divmod(off, len(b))
                out, kids = apply[s](values[a[i]], values[b[j]]), (int(a[i]), int(b[j]))
            evals += 1
            uses = s in lib or any(has_lib[kid] for kid in kids)
            lib_evals += uses
            if out is None:
                continue
            k = _key(out)
            if k in seen:
                continue
            seen.add(k)
            hashes[len(values)] = h[cand]
            kept.append(len(values))
            has_lib.append(uses)
            values.append(out)
            recipe.append((s, *kids))
            if k == target:
                program = _rebuild(recipe, len(values) - 1)
                return Result(evals, program, c / UNITS_PER_BIT, before, len(h), lib_evals)
        if kept:
            levels[c] = np.array(kept)
        c += 1
    return Result(evals, lib_evals=lib_evals)


def _rebuild(recipe: list[tuple], i: int) -> Tree:
    s, *kids = recipe[i]
    return (s, *(_rebuild(recipe, k) for k in kids))
