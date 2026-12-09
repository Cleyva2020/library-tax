import numpy as np

from conftest import random_grid
from library_tax.controls import random_tree
from library_tax.grids import (
    bottom_half,
    colour_feasible,
    crop,
    hcat,
    left_half,
    overlay,
    right_half,
    top_half,
    upscale2,
)
from library_tax.programs import run


def test_halves_drop_the_middle_line_of_an_odd_length():
    g = np.arange(7 * 5, dtype=np.uint8).reshape(7, 5)
    assert top_half(g).tolist() == g[:3].tolist()
    assert bottom_half(g).tolist() == g[4:].tolist()
    assert left_half(g).tolist() == g[:, :2].tolist()
    assert right_half(g).tolist() == g[:, 3:].tolist()
    assert top_half(g[:1]) is None and left_half(g[:, :1]) is None


def test_crop_finds_the_bounding_box_and_fails_on_empty_grids():
    g = np.zeros((5, 6), dtype=np.uint8)
    assert crop(g) is None
    g[1, 2], g[3, 4] = 7, 3
    assert crop(g).tolist() == [[7, 0, 0], [0, 0, 0], [0, 0, 3]]


def test_ops_fail_instead_of_exceeding_thirty_cells_or_mismatching():
    big = np.ones((16, 16), dtype=np.uint8)
    assert upscale2(big) is None and upscale2(big[:15, :15]).shape == (30, 30)
    assert hcat(big, big) is None and hcat(big[:3], big[:4]) is None
    assert overlay(big, big[:3]) is None


def test_overlay_keeps_foreground_of_the_first_argument():
    a = np.array([[0, 2], [3, 0]], dtype=np.uint8)
    b = np.array([[5, 5], [5, 5]], dtype=np.uint8)
    assert overlay(a, b).tolist() == [[5, 2], [3, 5]]


def test_no_program_creates_a_colour():
    """The invariant behind skipping colour-infeasible tasks without searching."""
    rng = np.random.default_rng(0)
    for _ in range(300):
        g = random_grid(rng)
        out = run(random_tree(int(rng.integers(1, 8)), rng), g, {})
        if out is not None:
            assert np.isin(out, g).all()


def test_colour_feasibility_detects_new_colours():
    from library_tax.grids import Task

    g = np.array([[1, 0]], dtype=np.uint8)
    assert colour_feasible(Task("a", ((g, g[:, ::-1]),), ()))
    assert not colour_feasible(Task("b", ((g, g + 1),), ()))
