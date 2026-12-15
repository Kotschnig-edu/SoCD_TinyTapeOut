"""Tests for the SRAM / playfield memory model."""

import pytest

from achtung import params
from achtung.memory import FieldAccessError, FieldMemory, read_cost_sck, write_cost_sck


def _pattern(x: int, y: int) -> int:
    return (x * 7 + y * 3) & 0xF


def test_round_trip_all_cells() -> None:
    mem = FieldMemory()
    for y in range(params.FIELD_H):
        for x in range(params.FIELD_W):
            mem.poke_cell(x, y, _pattern(x, y))
    for y in range(params.FIELD_H):
        for x in range(params.FIELD_W):
            assert mem.peek_cell(x, y) == _pattern(x, y)
    # Nothing outside the field bytes was touched.
    assert not any(mem.data[params.FIELD_BYTES :])


def test_counted_round_trip_all_cells() -> None:
    mem = FieldMemory()
    for y in range(params.FIELD_H):
        for x in range(params.FIELD_W):
            mem.write_cell(x, y, _pattern(x, y))
    for y in range(params.FIELD_H):
        for x in range(params.FIELD_W):
            assert mem.read_cell(x, y) == _pattern(x, y)


def test_neighbours_in_same_byte_independent() -> None:
    mem = FieldMemory()
    mem.write_cell(10, 5, 0x3)
    mem.write_cell(11, 5, 0xF)
    assert mem.read_cell(10, 5) == 0x3
    mem.write_cell(10, 5, 0x0)
    assert mem.read_cell(11, 5) == 0xF
    assert mem.read_cell(10, 5) == 0x0
    mem.write_cell(11, 5, 0x1)
    mem.write_cell(10, 5, 0x2)
    assert (mem.read_cell(10, 5), mem.read_cell(11, 5)) == (0x2, 0x1)


def test_layout_even_x_is_high_nibble() -> None:
    mem = FieldMemory()
    mem.poke_cell(0, 0, 0xA)
    mem.poke_cell(1, 0, 0x5)
    assert mem.data[0] == 0xA5
    mem.poke_cell(4, 2, 0x1)
    assert mem.address(4, 2) == (2 * params.FIELD_W + 4) >> 1
    assert mem.data[mem.address(4, 2)] == 0x10
    assert mem.address(params.FIELD_W - 1, params.FIELD_H - 1) == params.FIELD_BYTES - 1


@pytest.mark.parametrize(
    "x, y", [(-1, 0), (0, -1), (params.FIELD_W, 0), (0, params.FIELD_H), (999, 999)]
)
def test_outside_field_raises(x: int, y: int) -> None:
    mem = FieldMemory()
    with pytest.raises(FieldAccessError):
        mem.read_cell(x, y)
    with pytest.raises(FieldAccessError):
        mem.write_cell(x, y, 1)
    with pytest.raises(IndexError):  # FieldAccessError is an IndexError
        mem.peek_cell(x, y)


def test_value_range_checked() -> None:
    with pytest.raises(ValueError):
        FieldMemory().poke_cell(0, 0, 16)


def test_cost_model() -> None:
    assert read_cost_sck(1) == 10
    assert write_cost_sck(1) == 8
    assert write_cost_sck(params.FIELD_BYTES) == 19_206
    assert read_cost_sck(params.LINE_BYTES) == 8 + 160 == 168


def test_statistics_per_phase() -> None:
    mem = FieldMemory()
    mem.clear()
    assert mem.stats["clear"].sck == 19_206
    assert mem.stats["clear"].accesses == 1
    line = mem.read_line(0)
    assert len(line) == params.FIELD_W
    assert mem.stats["display"].sck == 168
    mem.write_cell(3, 3, 1)  # read-modify-write
    assert mem.stats["game"].accesses == 2
    assert mem.stats["game"].sck == 10 + 8
    mem.read_cell(3, 3)
    mem.write_cell_after_read(3, 3, 2)
    assert mem.stats["game"].sck == 2 * (10 + 8)
    mem.peek_cell(3, 3)
    assert mem.stats["game"].accesses == 4
    mem.reset_stats()
    assert all(s.sck == 0 for s in mem.stats.values())


def test_clear_and_read_line() -> None:
    mem = FieldMemory()
    for x in range(params.FIELD_W):
        mem.poke_cell(x, 7, (x & 3) + 1)
    assert mem.read_line(7) == [(x & 3) + 1 for x in range(params.FIELD_W)]
    mem.clear()
    assert mem.read_line(7) == [0] * params.FIELD_W
    assert mem.field_bytes() == bytes(params.FIELD_BYTES)
    with pytest.raises(FieldAccessError):
        mem.read_line(params.FIELD_H)
