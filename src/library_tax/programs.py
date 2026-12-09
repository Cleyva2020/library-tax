"""Programs are expression trees written as nested tuples `(symbol, *children)`.

`("x",)` is the task input. `("_",)` is the hole inside an abstraction body. A library maps an
abstraction's name to its body; abstractions take one argument, so they behave like unary ops.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping

import numpy as np

from library_tax.grids import BINARY, UNARY, Grid

Tree = tuple
Library = Mapping[str, Tree]
X: Tree = ("x",)
HOLE: Tree = ("_",)


def nodes(t: Tree) -> Iterator[Tree]:
    """Every subtree occurrence, root first (prefix order)."""
    yield t
    for child in t[1:]:
        yield from nodes(child)


def size(t: Tree) -> int:
    return sum(1 for _ in nodes(t))


def substitute(t: Tree, old: Tree, new: Tree) -> Tree:
    """Replace every occurrence of the subtree `old` by `new`."""
    if t == old:
        return new
    return (t[0], *(substitute(c, old, new) for c in t[1:]))


def show(t: Tree) -> str:
    if len(t) == 1:
        return "a" if t == HOLE else t[0]
    return f"{t[0]}({', '.join(show(c) for c in t[1:])})"


def parse(text: str) -> Tree:
    """Inverse of `show`: parse("hcat(a, flip_lr(a))") gives a body with two holes."""
    tokens = re.findall(r"[A-Za-z_0-9]+|[(),]", text)
    pos = 0

    def expr() -> Tree:
        nonlocal pos
        name = tokens[pos]
        pos += 1
        if pos == len(tokens) or tokens[pos] != "(":
            return HOLE if name == "a" else (name,)
        children = []
        while tokens[pos] != ")":
            pos += 1  # skip "(" or ","
            children.append(expr())
        pos += 1
        return (name, *children)

    return expr()


def run(t: Tree, g: Grid, library: Library) -> Grid | None:
    """Evaluate on one grid. `x` and the hole both denote the argument; None means failure."""
    symbol = t[0]
    if symbol in ("x", "_"):
        return g
    args = [run(c, g, library) for c in t[1:]]
    if any(a is None for a in args):
        return None
    if symbol in UNARY:
        return UNARY[symbol](args[0])
    if symbol in BINARY:
        return BINARY[symbol](*args)
    return run(library[symbol], args[0], library)


def inline(t: Tree, library: Library) -> Tree:
    """Expand every abstraction, giving the equivalent program in the base algebra."""
    children = [inline(c, library) for c in t[1:]]
    if t[0] in library:
        return substitute(inline(library[t[0]], library), HOLE, children[0])
    return (t[0], *children)


def same_grid(a: Grid | None, b: Grid | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return a.shape == b.shape and bool(np.array_equal(a, b))
