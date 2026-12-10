import math

import numpy as np

from library_tax.programs import parse
from library_tax.swapped import boot_measures, group_grammar, measures, verdicts

LIB = {"f1": parse("hcat(a, flip_lr(a))")}


def _programs(uses: int, free: int) -> tuple[dict, dict]:
    """Training tasks: (base program, program at the MDL stop) and their true group."""
    programs, groups = {}, {}
    for i in range(uses):
        programs[f"u{i}"] = (parse("hcat(x, flip_lr(x))"), parse("f1(x)"))
        groups[f"u{i}"] = "uses"
    for i in range(free):
        programs[f"r{i}"] = (parse("flip_ud(flip_lr(x))"), parse("flip_ud(flip_lr(x))"))
        groups[f"r{i}"] = "free"
    return programs, groups


def test_group_weights_count_only_the_groups_programs_at_the_mdl_stop():
    programs, groups = _programs(6, 5)
    free = group_grammar(programs, LIB, groups, "free")
    uses = group_grammar(programs, LIB, groups, "uses")
    # free group: x, flip_ud, flip_lr 5 times each, f1 never; 15 symbols, alphabet 14
    assert free.cost["f1"] == math.ceil(8 * math.log2(15 + 14))
    assert uses.cost["f1"] == math.ceil(8 * -math.log2(7 / (12 + 14)) - 1e-9)
    assert uses.cost["f1"] < free.cost["f1"]


def test_a_group_below_the_minimum_falls_back_to_all_training_tasks():
    programs, groups = _programs(6, 4)
    small = group_grammar(programs, LIB, groups, "free")
    pooled = {n: "all" for n in programs}
    assert small.cost == group_grammar(programs, LIB, pooled, "all").cost


def test_measures_on_a_hand_computed_example():
    uses = np.array([True, True, True, False])
    right = np.array([2.0, 2.0, 2.0, 4.0])
    usage = np.array([3.0, 3.0, 3.0, 5.0])
    swapped = np.array([6.0, 6.0, 6.0, 7.0])
    m = measures(right, usage, swapped, uses)
    assert m["G"] == 1.0 and m["L"] == 4.0 and m["L_minus_G"] == 3.0
    assert m["free_loss"] == 2.0 and m["uses_gain"] == 1.0
    # means: right 2.5, usage 3.5, swapped 6.25 -> q* = 1 / 3.75
    assert math.isclose(m["q_star"], 1 / 3.75)
    # only library-using tasks misrouted: 4 * 1.0 = q * 12 -> q = 1/3
    assert math.isclose(m["q_star_uses"], 1 / 3)


def test_at_q_star_a_misrouting_recogniser_costs_what_usage_weights_cost():
    rng = np.random.default_rng(1)
    uses = rng.random(50) < 0.8
    right = rng.normal(5, 1, 50)
    usage, swapped = right + rng.normal(0.4, 0.2, 50), right + rng.normal(2.0, 0.5, 50)
    m = measures(right, usage, swapped, uses)
    q = m["q_star"]
    assert math.isclose(((1 - q) * right + q * swapped).mean(), usage.mean())
    qu = m["q_star_uses"]
    mixed = np.where(uses, (1 - qu) * right + qu * swapped, right)
    assert math.isclose(mixed.mean(), usage.mean())


def test_intervals_over_tasks_and_folds_and_the_verdict_rules():
    uses = np.array([True] * 24 + [False] * 6)
    right = np.full(30, 2.0)
    usage, swapped = right + 0.5, right + 3.0
    b = boot_measures((right, usage, swapped, uses), np.arange(30) % 5, n=200)
    assert b["tasks"]["L"] == dict(est=3.0, lo=3.0, hi=3.0, n=30)
    assert b["folds"]["L"]["n"] == 5
    assert verdicts(b["tasks"]) == {"R1": "confirmed", "R2": "confirmed"}  # q* = 0.5 / 3
    assert verdicts({"L_minus_G": dict(lo=-1, hi=1), "q_star": dict(lo=0.25, hi=0.3)}) == {
        "R1": "inconclusive",
        "R2": "refuted",
    }


def test_the_right_group_weights_repeat_the_registered_by_use_arm():
    """No search: the stored by-use programs cost the stored bits under the rebuilt weights."""
    from library_tax.analysis import RESULTS, Data, jsonl
    from library_tax.task_weights import training

    data, checked = Data(), 0
    folds = training(data)
    for r in jsonl(RESULTS / "task_weights.jsonl"):
        if r["weighting"] != "by use" or r["k"] == 0 or r["tiebreak"] or not r["fit"]:
            continue
        programs, library, use = folds[r["fold"]]
        grammar = group_grammar(programs, library, use, r["group"])
        assert grammar.bits(parse(r["program"])) == r["bits"]
        checked += 1
    assert checked == 200
