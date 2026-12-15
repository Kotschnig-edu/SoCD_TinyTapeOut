"""Tests for the per-frame SRAM schedule and the flip-flop budget."""

from dataclasses import replace

import pytest

from achtung import params
from achtung.budget import ceil_div, compute, ff_budget, fixed, format_budget
from achtung.cli import main
from achtung.params import DEFAULT_CONFIG


def test_display_line() -> None:
    b = compute()
    assert b.line_burst_sck == 168
    assert b.line_burst_clk == 672
    assert b.line_fits and b.line_burst_clk <= 800
    assert b.header_sck == 8 and b.header_clk == 32
    assert b.header_fits
    assert b.data_matches_line


def test_vertical_blanking_and_game() -> None:
    b = compute()
    assert b.vblank_sck == 9000
    assert b.game_sck_per_player == 18
    assert b.game_sck == 72
    assert b.game_fits
    worst4 = compute(replace(DEFAULT_CONFIG, connectivity=4))
    assert worst4.game_sck_worst == 144


def test_clear_field() -> None:
    b = compute()
    assert b.clear_sck == 19_206
    assert fixed(b.clear_sck, b.vblank_sck) == "2.13"
    assert b.clear_frames == 3
    assert b.clear_frames_fast == 2  # clk/2 = 12.59 MHz, still below 20 MHz
    assert params.CLK_HZ // b.fast_div <= params.SRAM_MAX_SCK_HZ


def test_clear_frames_parameter_is_derived() -> None:
    assert compute().clear_frames == params.CLEAR_FRAMES


def test_ff_budget_fits_two_tiles() -> None:
    ffs = ff_budget()
    assert ffs["players (4 x 42)"] == 168
    assert ffs["vga timing (hcount, vcount)"] == 20
    assert sum(ffs.values()) <= params.TT_FF_PER_TILE * params.TT_TILES


def test_helpers() -> None:
    assert ceil_div(19206, 9000) == 3
    assert ceil_div(9000, 9000) == 1
    assert fixed(1, 3) == "0.33"
    assert fixed(2, 3, 1) == "0.7"


def test_readable_table(capsys: pytest.CaptureFixture[str]) -> None:
    text = format_budget()
    assert "FAIL" not in text
    assert "9000 SCK" in text
    assert "2.13 blankings" in text
    assert main(["budget"]) == 0
    assert capsys.readouterr().out == text
