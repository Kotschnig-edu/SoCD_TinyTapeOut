"""Cycle-accurate timing model of 640x480 @ 60 Hz VGA.

One pixel clock per ``clk`` (25.175 MHz). Counters:

* ``hcount`` 0..799: 640 active, 16 front porch, 96 sync, 48 back porch
* ``vcount`` 0..524: 480 active, 10 front porch, 2 sync, 33 back porch

Both syncs have negative polarity: the output level is 0 during the pulse.
``active`` is the visible area; ``de`` (data enable) equals ``active`` in this
zero-latency model. Registers: ``hcount`` and ``vcount`` with
``(H_TOTAL - 1).bit_length()`` and ``(V_TOTAL - 1).bit_length()`` bits.
"""

from collections.abc import Iterator
from dataclasses import dataclass

from achtung import params
from achtung.params import DEFAULT_CONFIG, GameConfig

H_SYNC_START = params.VGA_H_ACTIVE + params.VGA_H_FRONT
H_SYNC_END = H_SYNC_START + params.VGA_H_SYNC
V_SYNC_START = params.VGA_V_ACTIVE + params.VGA_V_FRONT
V_SYNC_END = V_SYNC_START + params.VGA_V_SYNC
CLOCKS_PER_FRAME = params.VGA_H_TOTAL * params.VGA_V_TOTAL
VBLANK_LINES = params.VGA_V_TOTAL - params.VGA_V_ACTIVE
HBLANK_CLOCKS = params.VGA_H_TOTAL - params.VGA_H_ACTIVE


@dataclass(frozen=True)
class VgaSignals:
    """Timing outputs during one pixel clock."""

    hcount: int
    vcount: int
    active: bool
    de: bool
    hsync: int
    vsync: int


@dataclass(frozen=True)
class LineCellInfo:
    """Which part of the SRAM a visible pixel line shows."""

    row: int
    first_addr: int
    last_addr: int
    n_bytes: int


def vga_bits() -> dict[str, int]:
    """Flip-flops of the timing generator."""
    return {
        "hcount": (params.VGA_H_TOTAL - 1).bit_length(),
        "vcount": (params.VGA_V_TOTAL - 1).bit_length(),
    }


def _sync_level(in_pulse: bool) -> int:
    pulse_level = 0 if params.VGA_SYNC_ACTIVE_LOW else 1
    return pulse_level if in_pulse else 1 - pulse_level


def signals_at(hcount: int, vcount: int) -> VgaSignals:
    """Outputs for the counter values ``(hcount, vcount)``."""
    if not (0 <= hcount < params.VGA_H_TOTAL and 0 <= vcount < params.VGA_V_TOTAL):
        raise ValueError(f"counter out of range: ({hcount}, {vcount})")
    active = hcount < params.VGA_H_ACTIVE and vcount < params.VGA_V_ACTIVE
    return VgaSignals(
        hcount=hcount,
        vcount=vcount,
        active=active,
        de=active,
        hsync=_sync_level(H_SYNC_START <= hcount < H_SYNC_END),
        vsync=_sync_level(V_SYNC_START <= vcount < V_SYNC_END),
    )


def frame_signals() -> Iterator[VgaSignals]:
    """All pixel clocks of one frame, starting at ``(0, 0)``."""
    for v in range(params.VGA_V_TOTAL):
        for h in range(params.VGA_H_TOTAL):
            yield signals_at(h, v)


def line_cell_info(y: int, cfg: GameConfig = DEFAULT_CONFIG) -> LineCellInfo:
    """Cell row and byte address range shown on visible pixel line ``y``."""
    rows_px = cfg.field_h * cfg.cell_px
    if not 0 <= y < rows_px:
        raise ValueError(f"line {y} is not a visible field line")
    row = y >> (cfg.cell_px.bit_length() - 1)  # cell_px is a power of two
    first = row * cfg.line_bytes
    return LineCellInfo(
        row=row, first_addr=first, last_addr=first + cfg.line_bytes - 1, n_bytes=cfg.line_bytes
    )
