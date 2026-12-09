"""ARC tasks and the grid algebra: one leaf `x`, nine unary ops and three binary ops.

An op returns None when it does not apply. No op creates a colour, which gives an exact
early exit for tasks whose outputs contain a colour their inputs lack.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

Grid = np.ndarray  # 2-D uint8 array of colours 0-9
MAX_SIDE = 30


@dataclass(frozen=True)
class Task:
    """Training pairs define the task; test pairs check that a fitting program generalises."""

    name: str
    train: tuple[tuple[Grid, Grid], ...]
    test: tuple[tuple[Grid, Grid], ...]


def as_grid(rows: list[list[int]]) -> Grid:
    return np.array(rows, dtype=np.uint8)


def load_tasks(folder: str | Path) -> list[Task]:
    """Read every ARC task (one JSON file each) in a folder, sorted by name."""
    tasks = []
    for path in sorted(Path(folder).glob("*.json")):
        raw = json.loads(path.read_text())
        pairs = {
            split: tuple((as_grid(p["input"]), as_grid(p["output"])) for p in raw[split])
            for split in ("train", "test")
        }
        tasks.append(Task(path.stem, pairs["train"], pairs["test"]))
    return tasks


def colour_feasible(task: Task) -> bool:
    """False if some training output uses a colour its input lacks: then no program fits."""
    return all(np.isin(out, inp).all() for inp, out in task.train)


def _bounded(g: Grid) -> Grid | None:
    return g if g.shape[0] <= MAX_SIDE and g.shape[1] <= MAX_SIDE else None


def crop(g: Grid) -> Grid | None:
    """Bounding box of the non-zero (non-background) cells."""
    rows, cols = np.flatnonzero(g.any(axis=1)), np.flatnonzero(g.any(axis=0))
    if rows.size == 0:
        return None
    return g[rows[0] : rows[-1] + 1, cols[0] : cols[-1] + 1]


# For an odd length the middle line is dropped, so the halves match in size and a one-cell
# separator between two panels (common in ARC) is excluded.
def top_half(g: Grid) -> Grid | None:
    h = g.shape[0] // 2
    return g[:h] if h else None


def bottom_half(g: Grid) -> Grid | None:
    h = g.shape[0] // 2
    return g[g.shape[0] - h :] if h else None


def left_half(g: Grid) -> Grid | None:
    w = g.shape[1] // 2
    return g[:, :w] if w else None


def right_half(g: Grid) -> Grid | None:
    w = g.shape[1] // 2
    return g[:, g.shape[1] - w :] if w else None


def upscale2(g: Grid) -> Grid | None:
    return _bounded(g.repeat(2, axis=0).repeat(2, axis=1))


def hcat(a: Grid, b: Grid) -> Grid | None:
    return _bounded(np.hstack((a, b))) if a.shape[0] == b.shape[0] else None


def vcat(a: Grid, b: Grid) -> Grid | None:
    return _bounded(np.vstack((a, b))) if a.shape[1] == b.shape[1] else None


def overlay(a: Grid, b: Grid) -> Grid | None:
    """Cells of `a` where non-zero, else cells of `b`."""
    return np.where(a != 0, a, b) if a.shape == b.shape else None


UNARY = {
    "flip_lr": np.fliplr,
    "flip_ud": np.flipud,
    "transpose": np.transpose,
    "crop": crop,
    "top_half": top_half,
    "bottom_half": bottom_half,
    "left_half": left_half,
    "right_half": right_half,
    "upscale2": upscale2,
}
BINARY = {"hcat": hcat, "vcat": vcat, "overlay": overlay}
