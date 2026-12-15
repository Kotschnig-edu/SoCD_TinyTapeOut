"""Tests for the quarter-wave sine/cosine LUT."""

import importlib.util
import math
from pathlib import Path
from types import ModuleType

import pytest

from achtung import params
from achtung.lut import cos_q, rom_words, sin_parts, sin_q
from achtung.lut_data import SIN_QUARTER

GOLDEN_DIR = Path(__file__).resolve().parent.parent
ALL_BITS = range(params.LUT_ANGLE_BITS_MIN, params.LUT_ANGLE_BITS_MAX + 1)


def _load_gen_lut() -> ModuleType:
    spec = importlib.util.spec_from_file_location("gen_lut", GOLDEN_DIR / "tools" / "gen_lut.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("bits", ALL_BITS)
def test_zeros_and_maxima(bits: int) -> None:
    n = 1 << bits
    q = n >> 2
    assert sin_q(0, bits) == 0
    assert sin_q(2 * q, bits) == 0
    assert sin_q(q, bits) == params.LUT_AMP
    assert sin_q(3 * q, bits) == -params.LUT_AMP
    assert cos_q(0, bits) == params.LUT_AMP
    assert cos_q(2 * q, bits) == -params.LUT_AMP
    assert cos_q(q, bits) == 0
    assert cos_q(3 * q, bits) == 0


@pytest.mark.parametrize("bits", ALL_BITS)
def test_symmetry(bits: int) -> None:
    n = 1 << bits
    for a in range(n):
        assert sin_q(-a, bits) == -sin_q(a, bits)  # odd function (angle wraps)
        assert sin_q(n // 2 - a, bits) == sin_q(a, bits)  # mirror around 90 degrees
        assert sin_q(a + n // 2, bits) == -sin_q(a, bits)  # half-wave negation
        assert cos_q(-a, bits) == cos_q(a, bits)  # even function


@pytest.mark.parametrize("bits", ALL_BITS)
def test_cos_is_shifted_sin(bits: int) -> None:
    n = 1 << bits
    for a in range(n):
        assert cos_q(a, bits) == sin_q(a + n // 4, bits)


@pytest.mark.parametrize("bits", ALL_BITS)
def test_error_against_float_at_most_one_lsb(bits: int) -> None:
    n = 1 << bits
    for a in range(n):
        ref_sin = params.LUT_AMP * math.sin(2 * math.pi * a / n)
        ref_cos = params.LUT_AMP * math.cos(2 * math.pi * a / n)
        assert abs(sin_q(a, bits) - ref_sin) <= 1.0
        assert abs(cos_q(a, bits) - ref_cos) <= 1.0


@pytest.mark.parametrize("bits", ALL_BITS)
def test_values_fit_lut_width(bits: int) -> None:
    half = 1 << (params.LUT_BITS - 1)
    for a in range(1 << bits):
        assert -half <= sin_q(a, bits) < half
        negative, magnitude = sin_parts(a, bits)
        assert 0 <= magnitude <= params.LUT_AMP
        assert isinstance(negative, bool)
    assert rom_words(bits) == (1 << bits) // 4 + 1


def test_angle_wraps_in_register() -> None:
    n = params.ANGLE_STEPS
    for a in range(n):
        assert sin_q(a + n) == sin_q(a)
        assert sin_q(a - n) == sin_q(a)


def test_unknown_angle_bits_rejected() -> None:
    with pytest.raises(ValueError):
        sin_q(0, 4)


def test_regeneration_is_identical() -> None:
    gen = _load_gen_lut()
    current = (GOLDEN_DIR / "src" / "achtung" / "lut_data.py").read_text(encoding="utf-8")
    assert gen.render_lut_module() == current
    for bits in ALL_BITS:
        assert gen.quarter_table(bits) == SIN_QUARTER[bits]


def test_hex_file_format() -> None:
    gen = _load_gen_lut()
    text: str = gen.render_hex(params.ANGLE_BITS)
    lines = text.splitlines()
    assert lines[0].startswith("//")
    values = [int(line, 16) for line in lines[1:]]
    assert values == list(SIN_QUARTER[params.ANGLE_BITS])
    assert all(len(line) == 2 for line in lines[1:])
