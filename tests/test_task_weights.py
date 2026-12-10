from collections import Counter

import numpy as np

from library_tax.analysis import Data
from library_tax.grids import Task
from library_tax.task_weights import info, shape, training


def task(*sizes: tuple) -> Task:
    """A task whose examples map a grid of the first size to one of the second."""
    grid = lambda h, w: np.zeros((h, w), dtype=np.uint8)  # noqa: E731
    return Task("t", tuple((grid(*a), grid(*b)) for a, b in sizes), ())


def test_shape_follows_the_majority_of_the_examples_and_a_tie_counts_as_same():
    assert shape(task(((2, 2), (2, 4)), ((3, 3), (3, 6)), ((2, 2), (1, 2)))) == "larger"
    assert shape(task(((4, 4), (2, 2)))) == "smaller"
    assert shape(task(((2, 3), (3, 2)))) == "same"  # equal areas
    assert shape(task(((2, 2), (1, 2)), ((2, 2), (2, 4)))) == "same"  # one smaller, one larger


def test_information_is_the_entropy_for_one_variable_and_zero_for_independent_ones():
    assert info(["a", "b"], ["a", "b"]) == 1.0
    assert info(["a", "a", "b", "b"], ["x", "y", "x", "y"]) == 0.0


def test_training_corpora_are_rebuilt_exactly_from_the_wake_records():
    programs, library, use = training(Data())[1]  # raises if a symbol count disagrees
    assert len(programs) == 160 and list(library) == ["f1", "f2", "f3", "f4", "f5"]
    assert Counter(use.values()) == {"uses": 121, "free": 39}
