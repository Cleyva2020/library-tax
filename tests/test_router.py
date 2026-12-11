import math

import numpy as np

from library_tax.grids import Task
from library_tax.router import features, fit, predict, routed_cost, rule, shape_rule, share


def g(rows: list[list[int]]) -> np.ndarray:
    return np.array(rows, dtype=np.uint8)


def test_features_on_tiny_grids_average_over_training_examples_only():
    a = g([[1, 2], [3, 4]])
    mirrored = g([[1, 2, 2, 1], [3, 4, 4, 3]])  # left-right symmetric, twice as wide
    same = g([[1, 2], [3, 0]])  # same shape, 3 of 4 cells equal
    task = Task("t", ((a, mirrored), (a, same)), ((a, g([[9]])),))
    f = features(task)
    expected = [
        1.0,  # height ratio
        1.5,  # width ratio (2 and 1)
        1.5,  # area ratio
        4.0,  # colours in input
        4.0,  # colours in output, background 0 included: 4 and 4
        0.5,  # output left-right symmetric in one of two
        0.0,  # output up-down symmetric
        0.0,
        0.0,
        0.375,  # equal-cell share: 0 (different shape) and 0.75
    ]
    assert np.allclose(f, expected)


def test_a_separable_toy_set_is_fit_and_predicted_deterministically():
    rng = np.random.default_rng(0)
    x = np.vstack([rng.normal(-2, 0.3, (20, 3)), rng.normal(2, 0.3, (20, 3))])
    x[:, 2] = 1.0  # no spread: left at zero
    y = np.array([0.0] * 20 + [1.0] * 20)
    m = fit(x, y)
    assert m == fit(x, y)
    assert m["coef"][2] == 0.0 and all(math.isfinite(c) for c in m["coef"])
    p = predict(m, x)
    assert np.all((p >= 0.5) == (y == 1))
    assert predict(m, np.array([[2.0, 2.0, 1.0]]))[0] > 0.9


def test_the_penalty_shrinks_the_coefficients():
    x = np.array([[0.0], [1.0], [2.0], [3.0]])
    y = np.array([0.0, 1.0, 0.0, 1.0])
    assert abs(fit(x, y, penalty=10.0)["coef"][0]) < abs(fit(x, y, penalty=0.1)["coef"][0])


def test_cost_lookup_and_share_of_the_perfect_saving_on_a_hand_example():
    right = np.array([2.0, 3.0, 4.0, 5.0])
    swapped = np.array([5.0, 6.0, 7.0, 8.0])
    usage = np.array([2.5, 3.5, 4.5, 5.5])
    correct = np.array([True, True, False, True])
    c = routed_cost(right, swapped, correct)
    assert c.tolist() == [2.0, 3.0, 7.0, 5.0]
    # usage mean 4.0, routed 4.25, right 3.5: saving -0.25 of a possible 0.5
    assert math.isclose(share(usage, c, right), -0.5)


def test_shape_rule_takes_the_majority_and_breaks_ties_by_the_overall_majority():
    shapes = ["larger", "larger", "same", "same", "smaller"]
    groups = ["uses", "uses", "uses", "free", "free"]
    assert shape_rule(shapes, groups) == {"larger": "uses", "same": "uses", "smaller": "free"}
    assert shape_rule(["same"], ["free"]) == {"larger": "free", "same": "free", "smaller": "free"}


def test_verdict_rules():
    assert rule(0.05, 0.12, 0.15, below=True) == "confirmed"
    assert rule(0.16, 0.30, 0.15, below=True) == "refuted"
    assert rule(0.10, 0.20, 0.15, below=True) == "inconclusive"
    assert rule(0.01, 0.20, 0.0, below=False) == "confirmed"
    assert rule(-0.3, -0.1, 0.0, below=False) == "refuted"
    assert rule(-0.1, 0.1, 0.0, below=False) == "inconclusive"


def test_binomial_intervals_for_22_of_200():
    from library_tax.router import exact, wilson

    assert [round(x, 3) for x in wilson(22, 200)] == [0.074, 0.161]
    assert [round(x, 3) for x in exact(22, 200)] == [0.070, 0.162]
    assert exact(0, 10)[0] == 0.0 and exact(10, 10)[1] == 1.0


def test_the_misrouting_rate_renders_to_three_decimals_beside_t1():
    from library_tax.router import render, t1_note

    b = dict(tasks=dict(est=0.11, lo=0.07, hi=0.155), folds=dict(lo=0.05, hi=0.17))
    assert render(b, 3) == "0.110 [0.070, 0.155], folds [0.050, 0.170]"
    count = dict(k=22, n=200, upper_tasks=31, wilson=(0.0738, 0.1609), exact=(0.0702, 0.1618))
    assert t1_note(b["tasks"], count) == (
        "T1: the upper end over tasks is 0.155, 31 of 200 tasks, so the interval does not lie "
        "below 0.15. For 22 of 200 misrouted, the Wilson interval is [0.074, 0.161] and the "
        "exact binomial interval [0.070, 0.162]."
    )
