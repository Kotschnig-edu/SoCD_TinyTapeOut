"""Per-player hole automaton (gaps in the trail).

Two states, counted in *newly entered cells* (not frames)::

    RUN : the entered cell is drawn.  cnt -= 1; at 0 -> HOLE, cnt = HOLE_LEN
    HOLE: the entered cell is a gap.  cnt -= 1; at 0 -> RUN,  cnt = interval

    interval = HOLE_INTERVAL_MIN + ((lfsr >> (HOLE_RAND_SHIFT * p)) & HOLE_INTERVAL_MASK)

After reset (spawn) the automaton is in RUN with a fresh interval, so the
first HOLE_INTERVAL_MIN cells of a round are always drawn. Each drawn stretch
is between ``MIN`` and ``MIN + MASK`` cells long and each hole exactly
``HOLE_LEN`` cells.

Registers per player: ``mode`` 1 bit, ``cnt`` ``hole_cnt_bits`` bits
(7 bits for the defaults: maximum value 64 + 63 = 127).
"""

from dataclasses import dataclass
from enum import IntEnum

from achtung import params
from achtung.fixedpoint import fits_unsigned
from achtung.params import DEFAULT_CONFIG, GameConfig


class HoleMode(IntEnum):
    """State of the hole automaton (1 bit)."""

    RUN = 0
    HOLE = 1


@dataclass
class HoleState:
    """Registers of one hole automaton."""

    mode: HoleMode = HoleMode.RUN
    cnt: int = 0


def hole_bits(cfg: GameConfig = DEFAULT_CONFIG) -> dict[str, int]:
    """Flip-flops of one hole automaton, per register."""
    return {"hole_mode": 1, "hole_cnt": cfg.hole_cnt_bits}


def interval(lfsr: int, player: int, cfg: GameConfig = DEFAULT_CONFIG) -> int:
    """Length of the next drawn stretch in cells, from the shared LFSR."""
    rnd = (lfsr >> (params.HOLE_RAND_SHIFT * player)) & cfg.hole_interval_mask
    return cfg.hole_interval_min + rnd


def hole_reset(lfsr: int, player: int, cfg: GameConfig = DEFAULT_CONFIG) -> HoleState:
    """Automaton state at the start of a round."""
    return HoleState(HoleMode.RUN, interval(lfsr, player, cfg))


def hole_on_new_cell(
    state: HoleState, lfsr: int, player: int, cfg: GameConfig = DEFAULT_CONFIG
) -> bool:
    """Advance the automaton for one newly entered cell.

    Returns ``True`` if this cell lies inside a hole (must not be drawn).
    ``state`` is updated in place.
    """
    in_hole = state.mode is HoleMode.HOLE
    cnt = state.cnt - 1
    if cnt <= 0:
        if in_hole:
            state.mode, cnt = HoleMode.RUN, interval(lfsr, player, cfg)
        else:
            state.mode, cnt = HoleMode.HOLE, cfg.hole_len
    state.cnt = cnt
    assert fits_unsigned(state.cnt, cfg.hole_cnt_bits), "hole counter overflow"
    return in_hole
