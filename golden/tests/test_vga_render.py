"""Tests for the VGA timing model and the renderers."""

from pathlib import Path

import pytest

from achtung import params
from achtung.memory import FieldMemory
from achtung.render import palette, palette_rgb888, to_ascii
from achtung.vga import (
    CLOCKS_PER_FRAME,
    VBLANK_LINES,
    frame_signals,
    line_cell_info,
    signals_at,
    vga_bits,
)


def test_frame_counts() -> None:
    total = active = 0
    hsync_low_in_line0 = 0
    vsync_low_lines: set[int] = set()
    for s in frame_signals():
        total += 1
        active += s.active
        assert s.de == s.active
        if s.vcount == 0 and s.hsync == 0:
            hsync_low_in_line0 += 1
        if s.vsync == 0:
            vsync_low_lines.add(s.vcount)
    assert total == 800 * 525 == CLOCKS_PER_FRAME
    assert active == 640 * 480
    assert hsync_low_in_line0 == 96
    assert len(vsync_low_lines) == 2
    assert vsync_low_lines == {490, 491}


def test_sync_positions_and_polarity() -> None:
    assert signals_at(655, 0).hsync == 1
    assert signals_at(656, 0).hsync == 0  # 640 + 16
    assert signals_at(751, 0).hsync == 0
    assert signals_at(752, 0).hsync == 1  # 656 + 96
    assert signals_at(0, 489).vsync == 1
    assert signals_at(0, 490).vsync == 0
    assert signals_at(0, 492).vsync == 1
    assert not signals_at(640, 0).active
    assert not signals_at(0, 480).active
    assert signals_at(639, 479).active
    with pytest.raises(ValueError):
        signals_at(800, 0)


def test_frame_rate() -> None:
    rate = params.CLK_HZ / CLOCKS_PER_FRAME
    assert abs(rate - 59.94) <= 0.01
    assert VBLANK_LINES == 45


def test_counter_bits() -> None:
    assert vga_bits() == {"hcount": 10, "vcount": 10}


def test_line_cell_info() -> None:
    info = line_cell_info(0)
    assert (info.row, info.first_addr, info.last_addr, info.n_bytes) == (0, 0, 79, 80)
    assert line_cell_info(3).row == 0
    info = line_cell_info(4)
    assert (info.row, info.first_addr) == (1, 80)
    info = line_cell_info(479)
    assert (info.row, info.last_addr) == (119, params.FIELD_BYTES - 1)
    with pytest.raises(ValueError):
        line_cell_info(480)


def test_ascii_rendering() -> None:
    mem = FieldMemory()
    mem.poke_cell(0, 0, 1)
    mem.poke_cell(2, 0, 4)
    mem.poke_cell(params.FIELD_W - 1, params.FIELD_H - 1, 0xF)
    text = to_ascii(mem)
    lines = text.splitlines()
    assert len(lines) == params.FIELD_H
    assert all(len(line) == params.FIELD_W for line in lines)
    assert lines[0].startswith("1.4.")
    assert lines[-1].endswith(".#")
    assert set(lines[1]) == {"."}


def test_palettes() -> None:
    assert palette(1)[1] == (1, 0, 0)
    assert len(palette(2)) == 16
    assert palette_rgb888(1)[4] == (255, 255, 0)
    assert palette_rgb888(2)[0xF] == (255, 255, 255)
    assert all(0 <= c <= 255 for rgb in palette_rgb888(2) for c in rgb)
    with pytest.raises(ValueError):
        palette(3)


def test_png_size(tmp_path: Path) -> None:
    pil = pytest.importorskip("PIL.Image")
    from achtung.render import save_png, to_image

    mem = FieldMemory()
    mem.poke_cell(1, 1, 2)
    img = to_image(mem)
    assert img.size == (640, 480)
    assert img.getpixel((4, 4)) == (0, 255, 0)
    assert img.getpixel((7, 7)) == (0, 255, 0)
    assert img.getpixel((8, 8)) == (0, 0, 0)
    path = tmp_path / "frame.png"
    save_png(mem, path, bits_per_channel=2)
    with pil.open(path) as loaded:
        assert loaded.size == (640, 480)
