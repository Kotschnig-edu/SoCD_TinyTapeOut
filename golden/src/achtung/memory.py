"""Model of the external 23LC512 SRAM holding the playfield.

Layout (AGENTS.md, section 2): byte address ``(y * FIELD_W + x) >> 1``, even
``x`` in the high nibble (it is shifted out first in quad mode), odd ``x`` in
the low nibble. Cell values: 0 empty, 1..4 player, 0xF reserved. There are no
border cells; any access outside the field raises :class:`FieldAccessError`.

Every counted access is charged in SCK cycles of a quad-mode (SQI)
transaction and booked on a *phase* (``display``, ``game``, ``clear``):

* read of n bytes:  CMD 2 + ADDR 4 + DUMMY 2 + 2n SCK
* write of n bytes: CMD 2 + ADDR 4 + 2n SCK

Writing a single cell is a read-modify-write of its byte (two transactions).
``peek_cell``/``poke_cell`` bypass the cost model; they exist for tests,
rendering and trace checksums only.
"""

from dataclasses import dataclass
from typing import Literal

from achtung import params
from achtung.params import DEFAULT_CONFIG, GameConfig

Phase = Literal["display", "game", "clear"]
PHASES: tuple[Phase, ...] = ("display", "game", "clear")

NIBBLE_MASK = (1 << params.CELL_BITS) - 1


class FieldAccessError(IndexError):
    """Access to a cell outside of the playfield."""


def read_cost_sck(n_bytes: int) -> int:
    """SCK cycles of one SQI read burst of ``n_bytes`` bytes."""
    # UNVERIFIED: dummy byte and address width (23LC1024 values).
    return (
        params.SQI_CMD_SCK
        + params.SQI_ADDR_SCK
        + params.SQI_DUMMY_SCK
        + params.SQI_SCK_PER_BYTE * n_bytes
    )


def write_cost_sck(n_bytes: int) -> int:
    """SCK cycles of one SQI write burst of ``n_bytes`` bytes."""
    # UNVERIFIED: address width (23LC1024 value).
    return params.SQI_CMD_SCK + params.SQI_ADDR_SCK + params.SQI_SCK_PER_BYTE * n_bytes


@dataclass
class PhaseStats:
    """Access statistics of one phase."""

    accesses: int = 0
    sck: int = 0
    bytes: int = 0


class FieldMemory:
    """Byte-accurate playfield in a 64 KB SRAM image with an access cost model."""

    def __init__(self, cfg: GameConfig = DEFAULT_CONFIG) -> None:
        self.cfg = cfg
        self.data = bytearray(params.SRAM_BYTES)
        self.stats: dict[Phase, PhaseStats] = {p: PhaseStats() for p in PHASES}

    # -- addressing ---------------------------------------------------------

    def in_field(self, x: int, y: int) -> bool:
        """True if ``(x, y)`` is a cell of the playfield."""
        return 0 <= x < self.cfg.field_w and 0 <= y < self.cfg.field_h

    def address(self, x: int, y: int) -> int:
        """Byte address of cell ``(x, y)``."""
        if not self.in_field(x, y):
            raise FieldAccessError(f"cell ({x}, {y}) is outside the field")
        return (y * self.cfg.field_w + x) >> 1

    def _get(self, x: int, y: int) -> int:
        byte = self.data[self.address(x, y)]
        return byte & NIBBLE_MASK if x & 1 else byte >> params.CELL_BITS

    def _set(self, x: int, y: int, value: int) -> None:
        if not 0 <= value <= NIBBLE_MASK:
            raise ValueError(f"cell value must fit {params.CELL_BITS} bits, got {value}")
        addr = self.address(x, y)
        byte = self.data[addr]
        if x & 1:
            byte = (byte & (NIBBLE_MASK << params.CELL_BITS)) | value
        else:
            byte = (byte & NIBBLE_MASK) | (value << params.CELL_BITS)
        self.data[addr] = byte

    def _book(self, phase: Phase, sck: int, n_bytes: int) -> None:
        st = self.stats[phase]
        st.accesses += 1
        st.sck += sck
        st.bytes += n_bytes

    # -- uncounted debug port -----------------------------------------------

    def peek_cell(self, x: int, y: int) -> int:
        """Read a cell without charging any cost (tests, rendering)."""
        return self._get(x, y)

    def poke_cell(self, x: int, y: int, value: int) -> None:
        """Write a cell without charging any cost (test setup only)."""
        self._set(x, y, value)

    # -- counted accesses ---------------------------------------------------

    def read_cell(self, x: int, y: int, phase: Phase = "game") -> int:
        """Read one cell (one 1 byte read burst)."""
        value = self._get(x, y)
        self._book(phase, read_cost_sck(1), 1)
        return value

    def write_cell(self, x: int, y: int, value: int, phase: Phase = "game") -> None:
        """Write one cell as read-modify-write of its byte (two bursts)."""
        self._book(phase, read_cost_sck(1), 1)
        self.write_cell_after_read(x, y, value, phase)

    def write_cell_after_read(self, x: int, y: int, value: int, phase: Phase = "game") -> None:
        """Write half of a read-modify-write whose read was a preceding ``read_cell``.

        The game logic reads a cell for the collision check anyway; the
        byte from that read is reused, so only the write burst is charged.
        """
        self._set(x, y, value)
        self._book(phase, write_cost_sck(1), 1)

    def read_line(self, y: int, phase: Phase = "display") -> list[int]:
        """Read one cell row as a single burst of ``FIELD_W / 2`` bytes."""
        if not 0 <= y < self.cfg.field_h:
            raise FieldAccessError(f"row {y} is outside the field")
        line = [self._get(x, y) for x in range(self.cfg.field_w)]
        self._book(phase, read_cost_sck(self.cfg.line_bytes), self.cfg.line_bytes)
        return line

    def clear(self, phase: Phase = "clear") -> None:
        """Zero the whole playfield with one sequential write burst."""
        n = self.cfg.field_bytes
        self.data[0:n] = bytes(n)
        self._book(phase, write_cost_sck(n), n)

    # -- helpers ------------------------------------------------------------

    def field_bytes(self) -> bytes:
        """Copy of the bytes that hold the playfield (for checksums)."""
        return bytes(self.data[0 : self.cfg.field_bytes])

    def reset_stats(self) -> None:
        """Zero all access statistics."""
        for p in PHASES:
            self.stats[p] = PhaseStats()
