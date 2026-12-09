import itertools
import math
from collections import Counter

import numpy as np
import pytest

from library_tax.controls import random_tree
from library_tax.library import (
    candidates,
    compress,
    description_length,
    match,
    mdl_stop,
    rewrite,
    symbol_counts,
)
from library_tax.programs import parse

MIRROR = parse("hcat(a, flip_lr(a))")


def test_match_binds_the_hole_consistently():
    assert match(MIRROR, parse("hcat(crop(x), flip_lr(crop(x)))")) == parse("crop(x)")
    assert match(MIRROR, parse("hcat(crop(x), flip_lr(x))")) is None
    assert match(MIRROR, parse("vcat(x, flip_lr(x))")) is None


def test_rewrite_uses_the_abstraction_outermost_first_and_inside_its_argument():
    t = parse("hcat(hcat(x, flip_lr(x)), flip_lr(hcat(x, flip_lr(x))))")
    assert rewrite(t, "f1", MIRROR) == ("f1", ("f1", ("x",)))


def test_candidates_include_the_abstraction_shared_by_two_programs():
    corpus = [parse("hcat(crop(x), flip_lr(crop(x)))"), parse("vcat(hcat(x, flip_lr(x)), x)")]
    sites = candidates(corpus)
    assert sites[MIRROR] == 2
    assert all("x" not in str(body) or "flip" in str(body) for body in sites)  # closed bodies
    assert parse("flip_lr(a)") not in sites  # a lone op is not an abstraction


def test_adaptive_code_length_equals_sequential_add_one_coding():
    """The closed form is the cost of coding symbols one by one with add-one counts."""
    rng = np.random.default_rng(0)
    corpus = [random_tree(int(rng.integers(1, 8)), rng) for _ in range(20)]
    symbols = [s for s, n in symbol_counts(corpus).items() for _ in range(n)]
    rng.shuffle(symbols)
    seen: Counter = Counter()
    bits = 0.0
    for i, s in enumerate(symbols):
        bits -= math.log2((seen[s] + 1) / (i + 13))
        seen[s] += 1
    assert description_length(corpus, []) == pytest.approx(bits)


def test_compression_recovers_a_planted_abstraction_first():
    rng = np.random.default_rng(1)
    args = [random_tree(int(rng.integers(1, 4)), rng) for _ in range(12)]
    planted = [("hcat", e, ("flip_lr", e)) for e in args]
    noise = [random_tree(int(rng.integers(2, 6)), rng) for _ in range(30)]
    steps = compress(planted + noise, max_size=5)
    assert steps[1].library["f1"] == MIRROR
    assert mdl_stop(steps) >= 1


def test_mdl_declines_to_build_a_library_from_random_programs():
    rng = np.random.default_rng(2)
    corpus = [random_tree(int(rng.integers(3, 7)), rng) for _ in range(150)]
    steps = compress(corpus, max_size=4, past_mdl=True)
    assert mdl_stop(steps) == 0
    assert len(steps) == 5  # past_mdl keeps going for the sweep
    assert all(b.dl > a.dl for a, b in itertools.pairwise(steps))
