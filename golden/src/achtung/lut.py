"""Sine/cosine lookup exactly as the hardware will compute it.

Only the quarter wave (``N/4 + 1`` entries, ``N = 2**angle_bits``) is stored.
An angle register of ``angle_bits`` bits is split into

* ``quadrant = angle[angle_bits-1 : angle_bits-2]`` (top two bits),
* ``index    = angle[angle_bits-3 : 0]``.

Quadrants 1 and 3 mirror the index (``N/4 - index``), quadrants 2 and 3
negate the result. ``cos(a) = sin(a + N/4)`` with wrap-around in the angle
register. Angle 0 points east (+x); the screen orientation of growing angles
is defined in ``kinematics.py``.

Values are signed ``LUT_BITS`` wide (two's complement), range ``+-LUT_AMP``.
"""

from achtung import params
from achtung.fixedpoint import mask, wrap_add
from achtung.lut_data import SIN_QUARTER


def _table(angle_bits: int) -> tuple[int, ...]:
    try:
        return SIN_QUARTER[angle_bits]
    except KeyError:
        raise ValueError(f"no LUT generated for angle_bits={angle_bits}") from None


def sin_parts(angle: int, angle_bits: int = params.ANGLE_BITS) -> tuple[bool, int]:
    """Return ``(negative, magnitude)`` of ``sin(angle)``.

    This is the natural hardware form: the magnitude comes straight from the
    quarter-wave ROM, the sign from the top angle bit.
    """
    table = _table(angle_bits)
    a = mask(angle, angle_bits)
    idx_bits = angle_bits - 2
    quadrant = a >> idx_bits
    idx = mask(a, idx_bits)
    if quadrant & 1:
        idx = (1 << idx_bits) - idx
    return bool(quadrant >> 1), table[idx]


def cos_parts(angle: int, angle_bits: int = params.ANGLE_BITS) -> tuple[bool, int]:
    """Return ``(negative, magnitude)`` of ``cos(angle) = sin(angle + N/4)``."""
    quarter = 1 << (angle_bits - 2)
    return sin_parts(wrap_add(angle, quarter, angle_bits), angle_bits)


def _signed(parts: tuple[bool, int]) -> int:
    negative, magnitude = parts
    return -magnitude if negative else magnitude


def sin_q(angle: int, angle_bits: int = params.ANGLE_BITS) -> int:
    """Signed sine of ``angle`` scaled to ``+-LUT_AMP``."""
    return _signed(sin_parts(angle, angle_bits))


def cos_q(angle: int, angle_bits: int = params.ANGLE_BITS) -> int:
    """Signed cosine of ``angle`` scaled to ``+-LUT_AMP``."""
    return _signed(cos_parts(angle, angle_bits))


def rom_words(angle_bits: int = params.ANGLE_BITS) -> int:
    """Number of words of the quarter-wave ROM (``N/4 + 1``)."""
    return len(_table(angle_bits))


def rom_hex(angle_bits: int = params.ANGLE_BITS) -> str:
    """Quarter-wave ROM in ``$readmemh`` format (identical to tools/gen_lut.py output)."""
    table = _table(angle_bits)
    header = (
        f"// sin quarter wave, ANGLE_BITS={angle_bits}, {len(table)} entries, "
        f"amplitude {params.LUT_AMP}, {params.LUT_BITS} bit two's complement"
    )
    width = (params.LUT_BITS + 3) >> 2
    body = [format(mask(v, params.LUT_BITS), f"0{width}x") for v in table]
    return "\n".join([header, *body]) + "\n"
