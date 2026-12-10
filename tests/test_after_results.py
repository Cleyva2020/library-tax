import math
from collections import Counter

import numpy as np

from conftest import random_grid, task_from
from library_tax.after_results import (
    _orders,
    boot_clusters,
    contains_body,
    counting_ops,
    hidden_in,
    search_ops,
    zeroed,
)
from library_tax.analysis import Data, tax_refund
from library_tax.grids import UNARY
from library_tax.programs import parse
from library_tax.search import make_grammar, search

LIB = {"f1": parse("hcat(a, flip_lr(a))"), "f2": parse("vcat(a, flip_ud(a))")}


def _task(program: str, seed: int = 3):
    rng = np.random.default_rng(seed)
    return task_from(parse(program), [random_grid(rng, 2, 5) for _ in range(4)])


def test_a_search_without_abstractions_costs_one_op_per_evaluation():
    task = _task("crop(flip_ud(transpose(x)))")
    r, ops = search_ops(task, make_grammar({}), 2**14)
    assert r.program is not None and ops == r.evals


def test_an_abstraction_candidate_costs_the_ops_of_its_body():
    task = _task("vcat(transpose(x), flip_ud(transpose(x)))")
    r, ops = search_ops(task, make_grammar(LIB), 2**14)
    assert r == search(task, make_grammar(LIB), 2**14)  # counting changes nothing
    assert r.lib_evals > 0 and r.evals < ops <= r.evals + r.lib_evals


def test_the_op_tables_are_restored_after_counting():
    before = dict(UNARY)
    with counting_ops() as calls:
        UNARY["crop"](np.ones((2, 2), dtype=np.uint8))
    assert calls == [1] and before == UNARY


def test_zeroed_weights_give_each_abstraction_one_over_total_plus_alphabet():
    g = zeroed(LIB, Counter({"x": 10, "f1": 50, "hcat": 5}))
    assert g.cost["f1"] == g.cost["f2"] == math.ceil(8 * math.log2(15 + 15))
    assert g.cost["x"] == math.ceil(8 * -math.log2(11 / 30) - 1e-9)


def test_cluster_bootstrap_resamples_whole_groups():
    groups, x = np.array([0, 0, 1, 1]), np.array([1.0, 1.0, 3.0, 3.0])
    b = boot_clusters(np.mean, groups, x, n=2000)
    assert b["est"] == 2.0 and b["n"] == 2 and (b["lo"], b["hi"]) == (1.0, 3.0)
    assert boot_clusters(np.mean, groups, np.full(4, 2.0), n=50)["hi"] == 2.0


def test_body_matching_binds_every_hole_occurrence_to_the_same_subtree():
    assert contains_body("crop(hcat(x, flip_lr(x)))", ["hcat(a, flip_lr(a))"])
    assert not contains_body("hcat(x, flip_lr(crop(x)))", ["hcat(a, flip_lr(a))"])
    assert hidden_in("rot180(mirror_h(rot180(crop(x))))") == {"rot180", "mirror_h"}


def test_order_zero_of_the_five_order_analysis_repeats_the_registered_refund():
    o = _orders(Data())
    registered = tax_refund(Data(), "positive")["refund"]["est"]
    assert o["n"] == 32 and math.isclose(o["usage"]["by_order"][0], registered)
