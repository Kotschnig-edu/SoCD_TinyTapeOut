"""Turn the playfield into pictures.

* :func:`to_ascii` needs only the standard library (one character per cell).
* :func:`to_image` / :func:`save_png` need Pillow (extra ``render``); Pillow is
  imported lazily so that the core stays dependency free.

Palettes, indexed by the cell value 0..15:

* 1 bit per channel (8 colours, what a minimal VGA DAC can show): background
  black, players 1..4 red, green, blue, yellow, reserved 0xF white.
* 2 bits per channel (64 colours, e.g. the Tiny Tapeout VGA PMOD).
"""

from pathlib import Path
from typing import TYPE_CHECKING

from achtung.memory import FieldMemory

if TYPE_CHECKING:
    from PIL import Image

RESERVED = 0xF
_UNUSED = (1, 0, 1)  # magenta-ish marker for values that should never appear

PALETTE_1BPC: tuple[tuple[int, int, int], ...] = (
    (0, 0, 0),  # 0 empty: black
    (1, 0, 0),  # 1 player 1: red
    (0, 1, 0),  # 2 player 2: green
    (0, 0, 1),  # 3 player 3: blue
    (1, 1, 0),  # 4 player 4: yellow
    *([_UNUSED] * 10),
    (1, 1, 1),  # 0xF reserved: white
)

PALETTE_2BPC: tuple[tuple[int, int, int], ...] = (
    (0, 0, 0),  # 0 empty: black
    (3, 1, 1),  # 1 player 1: red
    (1, 3, 1),  # 2 player 2: green
    (1, 2, 3),  # 3 player 3: blue
    (3, 3, 0),  # 4 player 4: yellow
    *([(2, 0, 2)] * 10),
    (3, 3, 3),  # 0xF reserved: white
)

ASCII_CHARS = ".1234" + "?" * 10 + "#"


def palette(bits_per_channel: int = 1) -> tuple[tuple[int, int, int], ...]:
    """Raw palette with ``bits_per_channel`` bits per channel."""
    if bits_per_channel == 1:
        return PALETTE_1BPC
    if bits_per_channel == 2:
        return PALETTE_2BPC
    raise ValueError(f"bits_per_channel must be 1 or 2, got {bits_per_channel}")


def palette_rgb888(bits_per_channel: int = 1) -> tuple[tuple[int, int, int], ...]:
    """Palette expanded to 8 bits per channel by bit replication."""
    raw = palette(bits_per_channel)
    # 1 bit: v * 0xFF, 2 bit: v * 0x55 (= bit replication 0b01 -> 0x55, 0b11 -> 0xFF)
    step = 0xFF if bits_per_channel == 1 else 0x55
    return tuple((r * step, g * step, b * step) for r, g, b in raw)


def to_ascii(mem: FieldMemory) -> str:
    """One line per cell row, one character per cell (``.`` empty, ``1``..``4``, ``#``)."""
    cfg = mem.cfg
    rows = [
        "".join(ASCII_CHARS[mem.peek_cell(x, y)] for x in range(cfg.field_w))
        for y in range(cfg.field_h)
    ]
    return "\n".join(rows) + "\n"


def to_image(mem: FieldMemory, bits_per_channel: int = 1) -> "Image.Image":
    """Full-resolution RGB image (field size times ``cell_px``)."""
    from PIL import Image

    cfg = mem.cfg
    colours = palette_rgb888(bits_per_channel)
    raw = bytearray()
    for y in range(cfg.field_h):
        for x in range(cfg.field_w):
            raw.extend(colours[mem.peek_cell(x, y)])
    small = Image.frombytes("RGB", (cfg.field_w, cfg.field_h), bytes(raw))
    size = (cfg.field_w * cfg.cell_px, cfg.field_h * cfg.cell_px)
    return small.resize(size, Image.Resampling.NEAREST)


def save_png(mem: FieldMemory, path: Path, bits_per_channel: int = 1) -> None:
    """Write the field as a PNG file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    to_image(mem, bits_per_channel).save(path, format="PNG", optimize=False)
