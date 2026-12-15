"""Central parameter set of the golden model: the single source of truth.

Every constant carries its unit and a short rationale. Values marked
``tunable`` are starting points that will be explored in step 9 (playability
experiments) and may change; each change must be logged in ``docs/decisions.md``.

Only integer arithmetic is used here (no floats, no true division), so that
every value maps directly onto a Verilog ``localparam``.
"""

from dataclasses import dataclass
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

VGA_H_FRONT: Final = 16
"""Horizontal front porch (pixel clocks)."""

VGA_H_SYNC: Final = 96
"""Horizontal sync pulse (pixel clocks)."""

VGA_H_BACK: Final = 48
"""Horizontal back porch (pixel clocks)."""

VGA_V_FRONT: Final = 10
"""Vertical front porch (lines)."""

VGA_V_SYNC: Final = 2
"""Vertical sync pulse (lines)."""

VGA_V_BACK: Final = 33
"""Vertical back porch (lines)."""

VGA_SYNC_ACTIVE_LOW: Final = True
"""Both sync pulses have negative polarity for 640x480 @ 60 Hz."""

VGA_H_TOTAL: Final = VGA_H_ACTIVE + VGA_H_FRONT + VGA_H_SYNC + VGA_H_BACK
"""Pixel clocks per line including blanking (800)."""

VGA_V_TOTAL: Final = VGA_V_ACTIVE + VGA_V_FRONT + VGA_V_SYNC + VGA_V_BACK
"""Lines per frame including blanking (525)."""

# ---------------------------------------------------------------------------
# Number formats
# ---------------------------------------------------------------------------

FRAC_BITS: Final = 6
"""Fractional bits of the player position (fixed point, 1 cell = 2**FRAC_BITS). tunable

Was 4 in step 0; with 4 bits only 48 of 64 headings give distinct velocity
vectors (see docs/decisions.md, step 4)."""

ANGLE_BITS: Final = 6
"""Width of the heading register; 2**ANGLE_BITS directions on the full circle. tunable"""

LUT_BITS: Final = 8
"""Width of a signed sine/cosine value from the quarter-wave LUT (bits, two's complement)."""

LUT_AMP: Final = 127
"""Amplitude of the sine LUT: sin = +-1 maps to +-LUT_AMP (largest signed 8 bit value)."""

LUT_SHIFT: Final = 7
"""Right shift that rescales a LUT product to 1.0 (2**LUT_SHIFT = 128 ~ LUT_AMP)."""

LUT_ANGLE_BITS_MIN: Final = 5
"""Smallest ANGLE_BITS for which tools/gen_lut.py generates a table (32 headings)."""

LUT_ANGLE_BITS_MAX: Final = 7
"""Largest ANGLE_BITS for which tools/gen_lut.py generates a table (128 headings)."""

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

# Quad-SPI (SQI) transaction framing, in SCK cycles (4 bits per SCK edge pair).
# UNVERIFIED: opcodes, 16 bit address and the dummy byte on reads are only known
# from the sister device 23LC1024; check against the 23LC512 datasheet.

SRAM_OPCODE_READ: Final = 0x03
"""SQI read opcode. UNVERIFIED (23LC1024 value)."""

SRAM_OPCODE_WRITE: Final = 0x02
"""SQI write opcode. UNVERIFIED (23LC1024 value)."""

SQI_CMD_SCK: Final = 2
"""SCK cycles for the 8 bit opcode in quad mode (2 nibbles)."""

SQI_ADDR_SCK: Final = 4
"""SCK cycles for the 16 bit address in quad mode (4 nibbles). UNVERIFIED: 16 bit address."""

SQI_DUMMY_SCK: Final = 2
"""SCK cycles of the dummy byte before read data (2 nibbles). UNVERIFIED."""

SQI_SCK_PER_BYTE: Final = 2
"""SCK cycles per data byte in quad mode (2 nibbles)."""

# ---------------------------------------------------------------------------
# Area budget
# ---------------------------------------------------------------------------

TT_FF_PER_TILE: Final = 320
"""Rule of thumb of the Tiny Tapeout docs: flip-flops per tile. UNVERIFIED estimate."""

TT_TILES: Final = 2
"""Number of tiles the design aims at."""

SRAM_CTRL_FF_ESTIMATE: Final = 40
"""Flip-flops of the SQI controller (address 16, data 8, state/bit counter 8,
SCK divider 2, misc 6). UNVERIFIED: rough estimate until the RTL exists."""

# ---------------------------------------------------------------------------
# Game parameters (all tunable, explored in step 9)
# ---------------------------------------------------------------------------

# SPEED_Q, TURN_STEP and CONNECTIVITY (with ANGLE_BITS) were measured in the step 9
# sweep (docs/playability.md). UNVERIFIED: the hole and start parameters are still
# playability guesses; nobody has played the game with real buttons yet.

SPEED_Q: Final = 32
"""Distance travelled per frame in fixed point (32 / 2**FRAC_BITS = half a cell). tunable"""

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

CONNECTIVITY: Final = 4
"""Trail connectivity: 4 = extra orthogonal cell on diagonal steps, 8 = none. tunable

Was 8 until step 9: the sweep measured 5.4 slip-throughs per 1000 frames with 8
(docs/playability.md)."""

MARGIN: Final = 16
"""Minimum distance of a start position from the field border (cells). tunable"""

MIN_START_DIST: Final = 24
"""Minimum Chebyshev distance between two start positions (cells). tunable"""

# ---------------------------------------------------------------------------
# Round state machine
# ---------------------------------------------------------------------------

CLEAR_FRAMES: Final = 3
"""Minimum frames in CLEARING: blanking intervals needed to zero the field (frames).

Derived in step 7 (budget.py): 19206 SCK / 9000 SCK per blanking at clk/4 -> 3."""

ROUND_OVER_FRAMES: Final = 64
"""Frames the final picture stays visible before the next round (about 1 s). tunable"""

SCORE_BITS: Final = 8
"""Width of a score counter (model only, not shown on the chip, wraps)."""

# ---------------------------------------------------------------------------
# Random source
# ---------------------------------------------------------------------------

LFSR_BITS: Final = 16
"""Width of the single shared Fibonacci LFSR (taps 16, 14, 13, 11; period 65535)."""

LFSR_DEFAULT_SEED: Final = 0xACE1
"""Seed used when none is given (any non-zero 16 bit value is valid)."""

HOLE_RAND_SHIFT: Final = 2
"""Player p takes its hole interval bits from LFSR >> (HOLE_RAND_SHIFT * p) (bits)."""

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

X_FP_BITS: Final = X_INT_BITS + FRAC_BITS
"""Width of the fixed-point x position register (unsigned)."""

Y_FP_BITS: Final = Y_INT_BITS + FRAC_BITS
"""Width of the fixed-point y position register (unsigned)."""

HOLE_CNT_BITS: Final = max(HOLE_INTERVAL_MIN + HOLE_INTERVAL_MASK, HOLE_LEN).bit_length()
"""Width of the per-player hole counter (counts cells down to zero)."""

# ---------------------------------------------------------------------------
# Consistency checks (evaluated at import time)
# ---------------------------------------------------------------------------


def _is_pow2(v: int) -> bool:
    return v > 0 and (v & (v - 1)) == 0


assert FIELD_W * CELL_PX == VGA_H_ACTIVE, "field width must fill the visible line"
assert FIELD_H * CELL_PX == VGA_V_ACTIVE, "field height must fill the visible frame"
assert CELLS_PER_BYTE * CELL_BITS == 8, "memory layout assumes one nibble per cell"
assert FIELD_W & 1 == 0, "two cells per byte require an even field width"
assert FIELD_BYTES <= SRAM_BYTES, "playfield does not fit into the SRAM"
assert _is_pow2(SCK_DIV), "SCK_DIV must be a power of two"
assert SCK_HZ <= SRAM_MAX_SCK_HZ, "SCK exceeds the SRAM limit"
assert _is_pow2(HOLE_INTERVAL_MASK + 1), "HOLE_INTERVAL_MASK must be 2**k - 1"
assert CONNECTIVITY in (4, 8), "CONNECTIVITY must be 4 or 8"
assert 1 <= MAX_PLAYERS <= 4, "cell values 1..4 encode at most four players"
assert 0 < SPEED_Q < (1 << FRAC_BITS), "speed must stay below one cell per frame"
assert 0 < TURN_STEP < ANGLE_STEPS, "turn step must be a proper fraction of the circle"
assert 2 * MARGIN < FIELD_H, "start margin leaves no room for start positions"
assert LUT_AMP < (1 << (LUT_BITS - 1)), "LUT amplitude must fit the signed LUT width"
assert (1 << LUT_SHIFT) >= LUT_AMP, "LUT_SHIFT must rescale LUT_AMP to at most 1.0"
assert LUT_ANGLE_BITS_MIN <= ANGLE_BITS <= LUT_ANGLE_BITS_MAX, "no LUT for ANGLE_BITS"
assert 0 < LFSR_DEFAULT_SEED < (1 << LFSR_BITS), "LFSR seed must be non-zero"
assert HOLE_RAND_SHIFT * (MAX_PLAYERS - 1) + HOLE_INTERVAL_MASK.bit_length() <= LFSR_BITS, (
    "hole interval bits of the last player exceed the LFSR"
)


# ---------------------------------------------------------------------------
# Run-time configuration (for experiments; defaults = the constants above)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GameConfig:
    """Game parameters that the playability sweep (step 9) varies.

    The model always reads parameters through a ``GameConfig``. The default
    instance :data:`DEFAULT_CONFIG` equals the module constants above, which
    remain the single source of truth for the chip.
    """

    field_w: int = FIELD_W
    field_h: int = FIELD_H
    cell_px: int = CELL_PX
    frac_bits: int = FRAC_BITS
    angle_bits: int = ANGLE_BITS
    speed_q: int = SPEED_Q
    turn_step: int = TURN_STEP
    hole_interval_min: int = HOLE_INTERVAL_MIN
    hole_interval_mask: int = HOLE_INTERVAL_MASK
    hole_len: int = HOLE_LEN
    hole_collides: bool = HOLE_COLLIDES
    connectivity: int = CONNECTIVITY
    margin: int = MARGIN
    min_start_dist: int = MIN_START_DIST
    clear_frames: int = CLEAR_FRAMES
    round_over_frames: int = ROUND_OVER_FRAMES

    def __post_init__(self) -> None:
        checks = (
            (self.field_w & 1 == 0, "field_w must be even"),
            (_is_pow2(self.cell_px), "cell_px must be a power of two"),
            ((self.field_w * self.field_h) >> 1 <= SRAM_BYTES, "field does not fit the SRAM"),
            (0 < self.speed_q < (1 << self.frac_bits), "speed must be below 1 cell/frame"),
            (0 < self.turn_step < (1 << self.angle_bits), "turn_step out of range"),
            (LUT_ANGLE_BITS_MIN <= self.angle_bits <= LUT_ANGLE_BITS_MAX, "no LUT"),
            (_is_pow2(self.hole_interval_mask + 1), "hole mask must be 2**k - 1"),
            (self.hole_interval_min > 0 and self.hole_len > 0, "hole lengths must be > 0"),
            (self.connectivity in (4, 8), "connectivity must be 4 or 8"),
            (2 * self.margin < min(self.field_w, self.field_h), "margin too large"),
            (self.clear_frames > 0 and self.round_over_frames > 0, "timers must be > 0"),
            (
                self.span_bits(self.field_w) + self.span_bits(self.field_h) <= LFSR_BITS,
                "start position bits exceed the LFSR",
            ),
        )
        for ok, message in checks:
            if not ok:
                raise ValueError(f"invalid GameConfig: {message}")

    def span_bits(self, size: int) -> int:
        """LFSR bits drawn for a start coordinate along an axis of ``size`` cells."""
        return (size - 2 * self.margin - 1).bit_length()

    @property
    def timer_bits(self) -> int:
        """Width of the shared round timer."""
        return max(self.clear_frames, self.round_over_frames).bit_length()

    @property
    def x_int_bits(self) -> int:
        """Bits of an integer cell x coordinate."""
        return (self.field_w - 1).bit_length()

    @property
    def y_int_bits(self) -> int:
        """Bits of an integer cell y coordinate."""
        return (self.field_h - 1).bit_length()

    @property
    def x_fp_bits(self) -> int:
        """Width of the fixed-point x position register."""
        return self.x_int_bits + self.frac_bits

    @property
    def y_fp_bits(self) -> int:
        """Width of the fixed-point y position register."""
        return self.y_int_bits + self.frac_bits

    @property
    def angle_steps(self) -> int:
        """Number of headings on the full circle."""
        return 1 << self.angle_bits

    @property
    def hole_cnt_bits(self) -> int:
        """Width of the per-player hole counter."""
        return max(self.hole_interval_min + self.hole_interval_mask, self.hole_len).bit_length()

    @property
    def line_bytes(self) -> int:
        """SRAM bytes per cell row."""
        return self.field_w >> 1

    @property
    def field_bytes(self) -> int:
        """SRAM bytes of the whole playfield."""
        return (self.field_w * self.field_h) >> 1


DEFAULT_CONFIG: Final = GameConfig()
"""Configuration equal to the module constants (the chip configuration)."""
