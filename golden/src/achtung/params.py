"""Central parameter set of the golden model: the single source of truth.

Every constant carries its unit and a short rationale. Values marked
``tunable`` are starting points that will be explored in step 9 (playability
experiments) and may change; each change must be logged in ``docs/decisions.md``.

Only integer arithmetic is used here (no floats, no true division), so that
every value maps directly onto a Verilog ``localparam``.
"""

from typing import Final

# ---------------------------------------------------------------------------
# Playfield and video geometry
# ---------------------------------------------------------------------------

FIELD_W: Final = 160
"""Playfield width in cells. 160 * CELL_PX = 640 visible pixels."""

FIELD_H: Final = 120
"""Playfield height in cells. 120 * CELL_PX = 480 visible lines."""

CELL_PX: Final = 4
"""Edge length of one cell in VGA pixels (cells are CELL_PX x CELL_PX)."""

CELL_BITS: Final = 4
"""Bits per cell in SRAM: 0 empty, 1..4 player id, 0xF reserved."""

VGA_H_ACTIVE: Final = 640
"""Visible pixels per line for 640x480 @ 60 Hz (pixels)."""

VGA_V_ACTIVE: Final = 480
"""Visible lines per frame for 640x480 @ 60 Hz (lines)."""

# ---------------------------------------------------------------------------
# Number formats
# ---------------------------------------------------------------------------

FRAC_BITS: Final = 4
"""Fractional bits of the player position (fixed point, 1 cell = 2**FRAC_BITS). tunable"""

ANGLE_BITS: Final = 6
"""Width of the heading register; 2**ANGLE_BITS directions on the full circle. tunable"""

# ---------------------------------------------------------------------------
# Players
# ---------------------------------------------------------------------------

MAX_PLAYERS: Final = 4
"""Maximum number of players supported by the model (minimum target on chip: 2)."""

# ---------------------------------------------------------------------------
# Clocking and external SRAM (23LC512)
# ---------------------------------------------------------------------------

CLK_HZ: Final = 25_175_000
"""System clock = VGA pixel clock for 640x480 @ 60 Hz (Hz)."""

SCK_DIV: Final = 4
"""SPI clock divider: SCK = clk / SCK_DIV. Must be a power of two (no divider logic)."""

SRAM_BYTES: Final = 65536
"""Capacity of the 23LC512 (bytes, 512 kbit)."""

SRAM_MAX_SCK_HZ: Final = 20_000_000
"""Maximum SCK frequency of the 23LC512 according to its datasheet (Hz)."""

# ---------------------------------------------------------------------------
# Game parameters (all tunable, explored in step 9)
# ---------------------------------------------------------------------------

# UNVERIFIED: all values in this block are playability guesses, not measured.

SPEED_Q: Final = 8
"""Distance travelled per frame in fixed point (8 / 2**FRAC_BITS = half a cell). tunable"""

TURN_STEP: Final = 1
"""Heading change per frame while a turn button is held (angle LSBs). tunable"""

HOLE_INTERVAL_MIN: Final = 64
"""Minimum number of newly entered cells between two holes (cells). tunable"""

HOLE_INTERVAL_MASK: Final = 63
"""LFSR bits added to HOLE_INTERVAL_MIN; mask must be 2**k - 1 (cells). tunable"""

HOLE_LEN: Final = 3
"""Length of one hole in the trail (cells). tunable"""

HOLE_COLLIDES: Final = False
"""If True, a head inside a hole still dies on occupied cells. tunable"""

CONNECTIVITY: Final = 8
"""Trail connectivity: 8 = diagonal steps allowed, 4 = extra orthogonal cell. tunable"""

MARGIN: Final = 16
"""Minimum distance of a start position from the field border (cells). tunable"""

MIN_START_DIST: Final = 24
"""Minimum Chebyshev distance between two start positions (cells). tunable"""

# ---------------------------------------------------------------------------
# Derived quantities (integer arithmetic only)
# ---------------------------------------------------------------------------

X_INT_BITS: Final = (FIELD_W - 1).bit_length()
"""Bits needed for an integer cell x coordinate 0..FIELD_W-1."""

Y_INT_BITS: Final = (FIELD_H - 1).bit_length()
"""Bits needed for an integer cell y coordinate 0..FIELD_H-1."""

PLAYER_ID_BITS: Final = (MAX_PLAYERS - 1).bit_length()
"""Bits needed for a player index 0..MAX_PLAYERS-1."""

ANGLE_STEPS: Final = 1 << ANGLE_BITS
"""Number of distinct headings on the full circle."""

FIELD_CELLS: Final = FIELD_W * FIELD_H
"""Total number of cells in the playfield."""

CELLS_PER_BYTE: Final = 2
"""Cells packed into one SRAM byte (two nibbles, see memory layout in AGENTS.md)."""

FIELD_BYTES: Final = FIELD_CELLS >> 1
"""SRAM bytes occupied by the playfield (two cells per byte)."""

LINE_BYTES: Final = FIELD_W >> 1
"""SRAM bytes per cell row (one display burst)."""

SRAM_ADDR_BITS: Final = (SRAM_BYTES - 1).bit_length()
"""Width of an SRAM byte address."""

SCK_DIV_LOG2: Final = SCK_DIV.bit_length() - 1
"""log2(SCK_DIV); SCK_DIV is a power of two."""

SCK_HZ: Final = CLK_HZ >> SCK_DIV_LOG2
"""Resulting SPI clock frequency (Hz, rounded down)."""

# ---------------------------------------------------------------------------
# Consistency checks (evaluated at import time)
# ---------------------------------------------------------------------------


def _is_pow2(v: int) -> bool:
    return v > 0 and (v & (v - 1)) == 0


assert FIELD_W * CELL_PX == VGA_H_ACTIVE, "field width must fill the visible line"
assert FIELD_H * CELL_PX == VGA_V_ACTIVE, "field height must fill the visible frame"
assert CELLS_PER_BYTE * CELL_BITS == 8, "memory layout assumes one nibble per cell"
assert FIELD_W % 2 == 0, "two cells per byte require an even field width"
assert FIELD_BYTES <= SRAM_BYTES, "playfield does not fit into the SRAM"
assert _is_pow2(SCK_DIV), "SCK_DIV must be a power of two"
assert SCK_HZ <= SRAM_MAX_SCK_HZ, "SCK exceeds the SRAM limit"
assert _is_pow2(HOLE_INTERVAL_MASK + 1), "HOLE_INTERVAL_MASK must be 2**k - 1"
assert CONNECTIVITY in (4, 8), "CONNECTIVITY must be 4 or 8"
assert 1 <= MAX_PLAYERS <= 4, "cell values 1..4 encode at most four players"
assert 0 < SPEED_Q < (1 << FRAC_BITS), "speed must stay below one cell per frame"
assert 0 < TURN_STEP < ANGLE_STEPS, "turn step must be a proper fraction of the circle"
assert 2 * MARGIN < FIELD_H, "start margin leaves no room for start positions"
