"""Tests for the interactive pygame window (helpers without pygame, run headless)."""

import os

import pytest

from achtung import params
from achtung.game import new_game, step_frame
from achtung.memory import FieldMemory
from achtung.play import buttons_to_ui, field_pixels, status_text
from achtung.trace import record_line


def test_buttons_to_ui_matches_pin_mapping() -> None:
    assert buttons_to_ui([(True, False)]) == 0b01
    assert buttons_to_ui([(False, True), (True, False)]) == 0b0110
    assert buttons_to_ui([(True, True)] * 4) == 0xFF
    assert buttons_to_ui([]) == 0


def test_field_pixels_expands_nibbles_in_layout_order() -> None:
    mem = FieldMemory()
    for x, y, v in ((0, 0, 1), (1, 0, 2), (5, 3, 4), (159, 119, 0xF)):
        mem.poke_cell(x, y, v)
    pixels = field_pixels(mem.field_bytes())
    assert len(pixels) == params.FIELD_CELLS
    for y in range(params.FIELD_H):
        for x in range(params.FIELD_W):
            assert pixels[y * params.FIELD_W + x] == mem.peek_cell(x, y)


def test_status_text() -> None:
    state = new_game(2)
    assert status_text(state, paused=True).endswith("PAUSE")
    assert "P1: 0" in status_text(state, paused=False)


def test_headless_window_runs_the_unchanged_model() -> None:
    pytest.importorskip("pygame")
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    from achtung.play import run

    script = [0b0001 if f & 32 else 0b0100 for f in range(150)]
    state = run(n_players=2, seed=0x1234, fps=0, scripted=script, max_frames=150)
    reference = new_game(2, seed=0x1234)
    for ui in script:
        step_frame(reference, ui)
    assert record_line(state) == record_line(reference)
