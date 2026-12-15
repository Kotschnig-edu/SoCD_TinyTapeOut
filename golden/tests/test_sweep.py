"""Smoke test for the playability sweep (experiments/sweep.py)."""

import csv
import importlib.util
import io
from pathlib import Path
from types import ModuleType

GOLDEN_DIR = Path(__file__).resolve().parent.parent


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, GOLDEN_DIR / "experiments" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_grid_size_and_configs() -> None:
    sweep = _load("sweep")
    points = list(sweep.grid())
    assert len(points) == 2 * 3 * 2 * 2 * 2
    cfg, speed_px = points[0]
    assert cfg.field_w == 160 and cfg.cell_px == 4
    # 2 px per frame at 4 px cells = half a cell = 32 / 64
    assert speed_px == 2 and cfg.speed_q == 32
    small = [c for c, _ in points if c.field_w == 80]
    assert all(c.cell_px == 8 for c in small)


def test_sweep_is_deterministic() -> None:
    sweep = _load("sweep")
    points = list(sweep.grid())
    subset = [points[0], points[-1]]
    a = sweep.run_sweep(1, subset)
    b = sweep.run_sweep(1, subset)
    assert a == b
    rows = list(csv.DictReader(io.StringIO(a)))
    assert len(rows) == 2 * len(sweep.BOTS)
    assert tuple(rows[0]) == sweep.CSV_COLUMNS
    summary = _load("summarize").summarize(rows)
    assert "### A:" in summary


def test_circle_radius_matches_theory() -> None:
    sweep = _load("sweep")
    cfg, _ = next(iter(sweep.grid()))  # 32 frames per circle at 0.5 cells/frame
    # theory: 32 * 0.5 / (2 pi) = 2.55 cells
    assert abs(sweep.circle_radius_x10(cfg) - 25) <= 3
