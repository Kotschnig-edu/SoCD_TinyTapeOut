"""Fixed-width integer helpers that mirror hardware register behaviour.

Python integers are unbounded; every arithmetic result in the model is passed
through one of these helpers so that it never exceeds the width of the
register that will hold it in Verilog.
"""


def _check_bits(bits: int) -> None:
    if bits <= 0:
        raise ValueError(f"bit width must be positive, got {bits}")


def mask(v: int, bits: int) -> int:
    """Return the low ``bits`` bits of ``v`` as an unsigned value (truncation)."""
    _check_bits(bits)
    return v & ((1 << bits) - 1)


def to_signed(v: int, bits: int) -> int:
    """Interpret the low ``bits`` bits of ``v`` as a two's complement number."""
    u = mask(v, bits)
    if u >> (bits - 1):
        return u - (1 << bits)
    return u


def to_unsigned(v: int, bits: int) -> int:
    """Two's complement bit pattern of ``v`` in ``bits`` bits (alias of :func:`mask`)."""
    return mask(v, bits)


def wrap_add(a: int, b: int, bits: int) -> int:
    """Unsigned addition modulo ``2**bits`` (carry out is dropped)."""
    return mask(a + b, bits)


def wrap_sub(a: int, b: int, bits: int) -> int:
    """Unsigned subtraction modulo ``2**bits`` (borrow is dropped)."""
    return mask(a - b, bits)


def wrap_add_signed(a: int, b: int, bits: int) -> int:
    """Signed addition in a ``bits`` wide two's complement register."""
    return to_signed(a + b, bits)


def sar(v: int, n: int, bits: int) -> int:
    """Arithmetic shift right of the signed ``bits`` wide value ``v`` by ``n``.

    Rounds towards minus infinity, exactly like Verilog ``>>>`` on a signed wire.
    """
    if n < 0:
        raise ValueError(f"shift amount must be non-negative, got {n}")
    return to_signed(to_signed(v, bits) >> n, bits)


def fits_unsigned(v: int, bits: int) -> bool:
    """True if ``v`` is representable as an unsigned ``bits`` wide value."""
    _check_bits(bits)
    return 0 <= v < (1 << bits)


def fits_signed(v: int, bits: int) -> bool:
    """True if ``v`` is representable as a signed ``bits`` wide value."""
    _check_bits(bits)
    return -(1 << (bits - 1)) <= v < (1 << (bits - 1))
