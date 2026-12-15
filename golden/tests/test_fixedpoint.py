"""Tests for the fixed-width integer helpers."""

import pytest

from achtung.fixedpoint import (
    fits_signed,
    fits_unsigned,
    mask,
    sar,
    to_signed,
    to_unsigned,
    wrap_add,
    wrap_add_signed,
    wrap_sub,
)


def test_mask_truncates() -> None:
    assert mask(0x1FF, 8) == 0xFF
    assert mask(-1, 4) == 0xF
    assert mask(16, 4) == 0


def test_to_signed_range() -> None:
    assert to_signed(0x7F, 8) == 127
    assert to_signed(0x80, 8) == -128
    assert to_signed(0xFF, 8) == -1
    assert to_signed(-1, 8) == -1
    for bits in (1, 4, 8, 13):
        for v in range(1 << bits):
            s = to_signed(v, bits)
            assert fits_signed(s, bits)
            assert to_unsigned(s, bits) == v


def test_wrap_add_sub() -> None:
    assert wrap_add(0xFF, 1, 8) == 0
    assert wrap_sub(0, 1, 8) == 0xFF
    assert wrap_add(63, 1, 6) == 0
    assert wrap_add_signed(127, 1, 8) == -128
    assert wrap_add_signed(-128, -1, 8) == 127


def test_sar_rounds_to_minus_infinity() -> None:
    assert sar(-1, 1, 8) == -1
    assert sar(-3, 1, 8) == -2
    assert sar(3, 1, 8) == 1
    assert sar(0x80, 7, 8) == -1  # 0x80 is -128 in 8 bit
    assert sar(-128, 0, 8) == -128


def test_fits() -> None:
    assert fits_unsigned(255, 8)
    assert not fits_unsigned(256, 8)
    assert not fits_unsigned(-1, 8)
    assert fits_signed(-128, 8)
    assert not fits_signed(128, 8)


def test_invalid_arguments() -> None:
    with pytest.raises(ValueError):
        mask(1, 0)
    with pytest.raises(ValueError):
        sar(1, -1, 8)
