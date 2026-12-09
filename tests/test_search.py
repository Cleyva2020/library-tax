import itertools
import math
from collections import Counter

import numpy as np
import pytest

from conftest import random_grid, task_from
from library_tax.controls import random_tree
from library_tax.grids import Task
from library_tax.programs import X, parse, run, same_grid
from library_tax.search import (
    BASE,
    UNITS_PER_BIT,
    arity,
    log2_trees_upto,
    make_grammar,
    search,
)

LIB = {"f1": parse("hcat(a, flip_lr(a))"), "f2": parse("vcat(a, flip_ud(a))")}
GRAMMARS = [
    make_grammar({}),
    make_grammar(LIB),
    make_grammar({}, Counter({"x": 40, "crop": 9, "hcat": 5, "flip_lr": 7})),
    make_grammar(LIB, Counter({"x": 30, "f1": 12, "f2": 6, "transpose": 2})),
]


@pytest.mark.parametrize("grammar", GRAMMARS)
def test_quantised_code_lengths_satisfy_kraft(grammar):
    assert sum(2 ** (-q / UNITS_PER_BIT) for q in grammar.cost.values()) <= 1 + 1e-9


@pytest.mark.parametrize("grammar", GRAMMARS)
def test_at_most_two_to_the_c_trees_cost_c_bits_or_less(grammar):
    log2_count = log2_trees_upto(grammar, 40 * UNITS_PER_BIT)
    c_bits = np.arange(len(log2_count)) / UNITS_PER_BIT
    assert np.all(log2_count <= c_bits + 1e-9)


def test_tree_count_matches_a_hand_count():
    grammar = make_grammar({})  # 13 symbols at 3.75 bits each
    q = grammar.cost["x"]
    log2_count = log2_trees_upto(grammar, 3 * q)
    # sizes 1, 2, 3: 1 tree, 9 unary trees, 9*9 + 3 = 84 trees
    assert 2 ** log2_count[3 * q] == pytest.approx(1 + 9 + 84)


def _random_tasks(seed: int, n: int, max_nodes: int):
    rng = np.random.default_rng(seed)
    out = []
    while len(out) < n:
        program = random_tree(int(rng.integers(1, max_nodes + 1)), rng)
        task = task_from(program, [random_grid(rng) for _ in range(4)])
        if task is not None:
            out.append((program, task))
    return out


@pytest.mark.parametrize("grammar", GRAMMARS)
def test_search_finds_a_fitting_program_no_costlier_than_the_generator(grammar):
    for program, task in _random_tasks(3, 25, 5):
        r = search(task, grammar, 2**15)
        if r.program is None:  # budget too small for this program under this grammar
            assert r.evals == 2**15
            continue
        lib = grammar.library
        assert all(same_grid(run(r.program, i, lib), o) for i, o in task.train)
        assert r.bits <= grammar.bits(program) + 1e-9


@pytest.mark.parametrize("grammar", GRAMMARS)
def test_evaluations_never_exceed_the_counting_bound(grammar):
    log2_count = log2_trees_upto(grammar, 60 * UNITS_PER_BIT)
    for _, task in _random_tasks(4, 25, 6):
        r = search(task, grammar, 2**15)
        if r.program is not None:
            assert math.log2(r.evals) <= r.bits
            assert math.log2(r.evals) <= log2_count[round(r.bits * UNITS_PER_BIT)] + 1e-9
            assert r.before < r.evals <= r.before + r.level_size


def test_search_cost_equals_the_cheapest_fitting_program_by_brute_force():
    """Exhaustive enumeration without observational equivalence agrees with the search."""
    grammar = make_grammar({}, Counter({"x": 9, "flip_lr": 4, "hcat": 3, "crop": 2}))
    trees = {1: [X]}
    for n in (2, 3):
        trees[n] = [(s, t) for s in BASE if arity(s) == 1 for t in trees[n - 1]]
        trees[n] += [
            (s, a, b)
            for s in BASE
            if arity(s) == 2
            for i in range(1, n - 1)
            for a, b in itertools.product(trees[i], trees[n - 1 - i])
        ]
    every = [t for n in trees for t in trees[n]]
    for _, task in _random_tasks(5, 30, 3):
        fitting = [
            grammar.bits(t)
            for t in every
            if all(same_grid(run(t, i, {}), o) for i, o in task.train)
        ]
        assert search(task, grammar, 2**15).bits == pytest.approx(min(fitting))


def test_search_is_deterministic():
    _, task = _random_tasks(6, 1, 5)[0]
    assert search(task, GRAMMARS[1], 2**14) == search(task, GRAMMARS[1], 2**14)


def test_colour_infeasible_tasks_exhaust_the_budget_without_a_program():
    g = np.array([[1, 2]], dtype=np.uint8)
    r = search(Task("t", ((g, g + 3),), ()), GRAMMARS[0], 1000)
    assert r.evals == 1000 and r.program is None


def test_a_library_turns_a_deep_program_into_a_shallow_one():
    rng = np.random.default_rng(7)
    deep = parse("vcat(hcat(x, flip_lr(x)), flip_ud(hcat(x, flip_lr(x))))")
    task = task_from(deep, [random_grid(rng, 2, 5) for _ in range(4)])
    assert search(task, GRAMMARS[0], 2**14).program is None
    r = search(task, GRAMMARS[1], 2**14)
    assert r.program == parse("f2(f1(x))") and r.evals < 200


@pytest.mark.parametrize("grammar", GRAMMARS)
def test_another_tie_break_reorders_only_the_solution_cost_level(grammar):
    for _, task in _random_tasks(8, 15, 5):
        a, b = search(task, grammar, 2**15), search(task, grammar, 2**15, tiebreak=3)
        if a.program is not None and b.program is not None:
            assert (a.bits, a.before, a.level_size) == (b.bits, b.before, b.level_size)


def test_evaluations_of_abstractions_are_counted_only_with_a_library():
    tasks = [t for _, t in _random_tasks(9, 10, 4)]
    assert all(search(t, GRAMMARS[0], 2**12).lib_evals == 0 for t in tasks)
    found = [search(t, GRAMMARS[1], 2**12) for t in tasks]
    assert all(r.lib_evals < r.evals for r in found) and sum(r.lib_evals for r in found) > 0
