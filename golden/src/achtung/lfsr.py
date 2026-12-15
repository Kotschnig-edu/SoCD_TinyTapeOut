"""The single 16 bit Fibonacci LFSR of the chip.

Polynomial ``x^16 + x^14 + x^13 + x^11 + 1`` (taps 16, 14, 13, 11), maximum
length: period 65535, the all-zero state is forbidden. Right-shifting form::

    fb    = s[0] ^ s[2] ^ s[3] ^ s[5]
    s_new = {fb, s[15:1]}

Tap ``t`` of the polynomial corresponds to register bit ``16 - t``.

There is exactly one LFSR for all players. It advances once per frame, at the
beginning of the game update in the vertical blanking interval. Consumers read
the current value; nobody steps it a second time in the same frame.

Bit usage (``s`` = value after this frame's step):

* Hole interval of player ``p``: ``(s >> (HOLE_RAND_SHIFT * p)) & HOLE_INTERVAL_MASK``,
  i.e. bits ``[2p+5 : 2p]`` for the default parameters. Overlapping windows
  are fine: two players only share an interval if they reload in the same frame.
* Start positions and headings (one candidate per CLEARING frame, see
  ``game.py``): x offset ``s[6:0]``, y offset ``s[13:7]``, heading
  ``s[15:10]`` for the default field and ANGLE_BITS=6.
"""

from achtung import params
from achtung.fixedpoint import fits_unsigned

_TAP_SHIFTS: tuple[int, ...] = (0, 2, 3, 5)
"""Register bits feeding the XOR (taps 16, 14, 13, 11 as 16 - tap)."""


def check_seed(seed: int) -> int:
    """Return ``seed`` if it is a valid LFSR state, else raise ``ValueError``."""
    if not fits_unsigned(seed, params.LFSR_BITS) or seed == 0:
        raise ValueError(f"LFSR seed must be in 1..0xFFFF, got {seed!r}")
    return seed


def step(state: int) -> int:
    """Advance the LFSR by one clock and return the new 16 bit state."""
    check_seed(state)
    fb = 0
    for shift in _TAP_SHIFTS:
        fb ^= (state >> shift) & 1
    return (state >> 1) | (fb << (params.LFSR_BITS - 1))
