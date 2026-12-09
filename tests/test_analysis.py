import math

import numpy as np

from library_tax.analysis import boot, is_mirror_or_stack, ratio, sign_test, t_interval, unigram


def test_bootstrap_of_a_constant_has_no_width():
    assert boot(np.mean, np.full(7, 2.5)) == dict(est=2.5, lo=2.5, hi=2.5, n=7)


def test_t_interval_matches_a_hand_computation():
    t = t_interval(np.array([1.0, 2.0, 3.0, 4.0]))  # mean 2.5, sd 1.29099, t(0.975, 3) = 3.182
    assert t["est"] == 2.5
    assert math.isclose(t["hi"] - t["est"], 3.182 * 1.2909944 / 2, rel_tol=1e-6)
    assert t_interval(np.arange(12.0))["lo"] is None  # large samples use the bootstrap


def test_sign_test_is_exact():
    assert sign_test(4, 0) == 0.125
    assert sign_test(3, 3) == 1.0
    assert math.isclose(sign_test(9, 1), 2 * 11 / 1024)


def test_refund_is_the_share_of_the_uniform_tax_removed():
    assert ratio(np.array([1.0, 1.0]), np.array([0.25, 0.25])) == 0.75
    assert math.isnan(ratio(np.zeros(2), np.ones(2)))


def test_unigram_weights_are_add_one():
    assert unigram({"a": 3}, ("a", "b")) == {"a": 0.8, "b": 0.2}


def test_mirror_or_stack():
    assert is_mirror_or_stack("hcat(a, flip_lr(a))") and is_mirror_or_stack("vcat(a, a)")
    assert not is_mirror_or_stack("hcat(a, transpose(a))")
    assert not is_mirror_or_stack("flip_lr(flip_ud(a))")
