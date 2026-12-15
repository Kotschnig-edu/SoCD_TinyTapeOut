"""Per-player register set and its flip-flop count.

========  ===================  ==========================================
Register  Width (defaults)     Meaning
========  ===================  ==========================================
x_fp      X_FP_BITS = 14       x position, unsigned, FRAC_BITS fraction
y_fp      Y_FP_BITS = 13       y position, unsigned, FRAC_BITS fraction
angle     ANGLE_BITS = 6       heading, 0 = east, grows counter-clockwise
alive     1                    player still in the round
hole      1 + HOLE_CNT_BITS    hole automaton (see hole.py)
========  ===================  ==========================================

The *last cell* of a player is not a separate register: it is
``(x_fp >> FRAC_BITS, y_fp >> FRAC_BITS)`` of the position *before* the update,
which the hardware still holds in the position registers while it computes
the next position.
"""

from dataclasses import dataclass, field

from achtung.fixedpoint import fits_unsigned
from achtung.hole import HoleState, hole_bits
from achtung.params import DEFAULT_CONFIG, GameConfig


@dataclass
class PlayerState:
    """Registers of one player."""

    x_fp: int = 0
    y_fp: int = 0
    angle: int = 0
    alive: bool = False
    hole: HoleState = field(default_factory=HoleState)

    def cell(self, cfg: GameConfig = DEFAULT_CONFIG) -> tuple[int, int]:
        """Integer cell the player is currently in."""
        return self.x_fp >> cfg.frac_bits, self.y_fp >> cfg.frac_bits


def player_bits(cfg: GameConfig = DEFAULT_CONFIG) -> dict[str, int]:
    """Flip-flops of one player, per register."""
    return {
        "x_fp": cfg.x_fp_bits,
        "y_fp": cfg.y_fp_bits,
        "angle": cfg.angle_bits,
        "alive": 1,
        **hole_bits(cfg),
    }


def bits(cfg: GameConfig = DEFAULT_CONFIG) -> int:
    """Total flip-flops of one player register set."""
    return sum(player_bits(cfg).values())


def fits_registers(player: PlayerState, cfg: GameConfig = DEFAULT_CONFIG) -> bool:
    """True if every field of ``player`` fits its documented register width."""
    widths = player_bits(cfg)
    return (
        fits_unsigned(player.x_fp, widths["x_fp"])
        and fits_unsigned(player.y_fp, widths["y_fp"])
        and fits_unsigned(player.angle, widths["angle"])
        and fits_unsigned(int(player.hole.mode), widths["hole_mode"])
        and fits_unsigned(player.hole.cnt, widths["hole_cnt"])
    )
