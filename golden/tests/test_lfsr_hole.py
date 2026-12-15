"""Tests for the LFSR and the hole automaton."""

import pytest

from achtung import params
from achtung.hole import HoleMode, hole_bits, hole_on_new_cell, hole_reset, interval
from achtung.lfsr import check_seed, step
from achtung.params import DEFAULT_CONFIG, GameConfig


def test_period_is_65535() -> None:
    start = params.LFSR_DEFAULT_SEED
    s = step(start)
    seen = {start}
    n = 1
    while s != start:
        assert s not in seen
        assert 0 < s < (1 << 16)
        seen.add(s)
        s = step(s)
        n += 1
    assert n == 65535
    assert len(seen) == 65535


@pytest.mark.parametrize("bad", [0, -1, 1 << 16])
def test_invalid_seed_rejected(bad: int) -> None:
    with pytest.raises(ValueError):
        check_seed(bad)
    with pytest.raises(ValueError):
        step(bad)


def test_known_sequence() -> None:
    # Hand-computed: 0x0001 -> fb = bit0 = 1 -> 0x8000; 0x8000 -> fb = 0 -> 0x4000.
    assert step(0x0001) == 0x8000
    assert step(0x8000) == 0x4000
    assert step(0x0005) == 0x0002  # bits 0 and 2 cancel


def test_deterministic() -> None:
    def run(seed: int) -> list[int]:
        s, out = seed, []
        for _ in range(1000):
            s = step(s)
            out.append(s)
        return out

    assert run(0x1234) == run(0x1234)
    assert run(0x1234) != run(0x1235)


def _simulate_cells(cells: int, cfg: GameConfig, player: int = 0) -> list[bool]:
    lfsr = params.LFSR_DEFAULT_SEED
    state = hole_reset(lfsr, player, cfg)
    holes: list[bool] = []
    for _ in range(cells):
        lfsr = step(lfsr)  # one frame per cell: worst case for correlation
        holes.append(hole_on_new_cell(state, lfsr, player, cfg))
        assert state.cnt < (1 << cfg.hole_cnt_bits)
    return holes


def _runs(holes: list[bool]) -> list[tuple[bool, int]]:
    runs: list[tuple[bool, int]] = []
    for h in holes:
        if runs and runs[-1][0] == h:
            runs[-1] = (h, runs[-1][1] + 1)
        else:
            runs.append((h, 1))
    return runs


@pytest.mark.parametrize("player", range(params.MAX_PLAYERS))
def test_hole_statistics_10000_cells(player: int) -> None:
    cfg = DEFAULT_CONFIG
    holes = _simulate_cells(10_000, cfg, player)
    runs = _runs(holes)
    # Drop the last (possibly truncated) run.
    complete = runs[:-1]
    drawn = [n for h, n in complete if not h]
    gaps = [n for h, n in complete if h]
    assert len(gaps) > 50
    assert all(
        cfg.hole_interval_min <= n <= cfg.hole_interval_min + cfg.hole_interval_mask for n in drawn
    )
    assert all(n == cfg.hole_len for n in gaps)
    # The random part really varies.
    assert len(set(drawn)) > 10


def test_no_hole_in_first_min_cells() -> None:
    cfg = DEFAULT_CONFIG
    holes = _simulate_cells(cfg.hole_interval_min, cfg)
    assert not any(holes)


def test_interval_bounds_and_player_windows() -> None:
    cfg = DEFAULT_CONFIG
    for lfsr in (1, 0xFFFF, 0xACE1, 0x8000):
        for p in range(params.MAX_PLAYERS):
            v = interval(lfsr, p, cfg)
            assert cfg.hole_interval_min <= v <= cfg.hole_interval_min + cfg.hole_interval_mask
    # Different players use different bit windows.
    assert interval(0b11 << 0, 0, cfg) != interval(0b11 << 0, 1, cfg)


def test_reset_state_and_bits() -> None:
    state = hole_reset(params.LFSR_DEFAULT_SEED, 0)
    assert state.mode is HoleMode.RUN
    assert state.cnt >= params.HOLE_INTERVAL_MIN
    assert hole_bits() == {"hole_mode": 1, "hole_cnt": 7}
    assert params.HOLE_CNT_BITS == 7
