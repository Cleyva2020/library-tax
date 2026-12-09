import numpy as np

from conftest import random_grid
from library_tax.controls import HIDDEN, expand, positive_program, random_tree
from library_tax.programs import HOLE, X, inline, parse, run, same_grid, show, size, substitute


def test_show_and_parse_are_inverse():
    rng = np.random.default_rng(1)
    for _ in range(200):
        t = random_tree(int(rng.integers(1, 9)), rng)
        assert parse(show(t)) == t
    body = parse("hcat(a, flip_lr(a))")
    assert body == ("hcat", HOLE, ("flip_lr", HOLE)) and show(body) == "hcat(a, flip_lr(a))"


def test_substitute_replaces_every_occurrence():
    t = parse("hcat(crop(x), flip_lr(crop(x)))")
    assert substitute(t, parse("crop(x)"), HOLE) == parse("hcat(a, flip_lr(a))")
    assert size(t) == 6


def test_inlining_preserves_meaning():
    rng = np.random.default_rng(2)
    for _ in range(100):
        program = positive_program(rng)
        g = random_grid(rng, 1, 6)
        assert same_grid(run(program, g, HIDDEN), run(expand(program), g, {}))
        assert all(n[0] not in HIDDEN for n in [expand(program)])
    assert inline(("rot180", X), HIDDEN) == parse("flip_ud(flip_lr(x))")
