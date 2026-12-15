"""Player movement without collision (no field access).

Screen orientation: x grows to the right, y grows downwards. Angle 0 points
east, growing angles turn **counter-clockwise on screen** (east -> north ->
west -> south). ``left`` therefore adds ``TURN_STEP``, ``right`` subtracts it;
both or neither button: no turn.

Per frame (turn first, then move with the new heading)::

    angle' = angle +- TURN_STEP                       (ANGLE_BITS, wraps)
    vx     = +round(|cos| * SPEED_Q / 2**LUT_SHIFT)   with sign of cos
    vy     = -round(|sin| * SPEED_Q / 2**LUT_SHIFT)   with sign of sin, y down
    x'     = x_fp + vx,  y' = y_fp + vy               (one bit wider, signed)

Velocities are rounded on the *magnitude* (round half up) and the sign is
applied afterwards. This keeps ``v(a + N/2) = -v(a)`` bit exact, so a full
turn closes the circle exactly. Velocity width: ``SPEED_Q.bit_length() + 1``
bits signed (7 bits for the defaults, range -32..32).

Positions are never wrapped: a next position below 0 or at/after the field
edge is reported as *outside* and not stored.
"""

from dataclasses import dataclass

from achtung import params
from achtung.fixedpoint import fits_signed, wrap_add, wrap_sub
from achtung.lut import cos_parts, sin_parts
from achtung.params import DEFAULT_CONFIG, GameConfig
from achtung.state import PlayerState


@dataclass(frozen=True)
class MoveResult:
    """Outcome of one kinematic step (nothing is stored yet)."""

    angle: int
    x_next: int
    y_next: int
    outside: bool
    new_cell: bool
    old_cell: tuple[int, int]
    cell: tuple[int, int]


def velocity_bits(cfg: GameConfig = DEFAULT_CONFIG) -> int:
    """Signed width of one velocity component."""
    return cfg.speed_q.bit_length() + 1


def _component(parts: tuple[bool, int], speed_q: int) -> int:
    negative, magnitude = parts
    rounded = (magnitude * speed_q + (1 << (params.LUT_SHIFT - 1))) >> params.LUT_SHIFT
    return -rounded if negative else rounded


def velocity(angle: int, cfg: GameConfig = DEFAULT_CONFIG) -> tuple[int, int]:
    """Velocity ``(vx, vy)`` in fixed point per frame, screen orientation (y down)."""
    vx = _component(cos_parts(angle, cfg.angle_bits), cfg.speed_q)
    vy = -_component(sin_parts(angle, cfg.angle_bits), cfg.speed_q)
    assert fits_signed(vx, velocity_bits(cfg)) and fits_signed(vy, velocity_bits(cfg))
    return vx, vy


def turn(angle: int, left: bool, right: bool, cfg: GameConfig = DEFAULT_CONFIG) -> int:
    """New heading after the turn buttons of this frame."""
    if left and not right:
        return wrap_add(angle, cfg.turn_step, cfg.angle_bits)
    if right and not left:
        return wrap_sub(angle, cfg.turn_step, cfg.angle_bits)
    return angle


def move(
    player: PlayerState, left: bool, right: bool, cfg: GameConfig = DEFAULT_CONFIG
) -> MoveResult:
    """Compute one frame of movement for ``player`` (pure, nothing is changed)."""
    angle = turn(player.angle, left, right, cfg)
    vx, vy = velocity(angle, cfg)
    x_next = player.x_fp + vx
    y_next = player.y_fp + vy
    # The adders are one bit wider than the registers and signed.
    assert fits_signed(x_next, cfg.x_fp_bits + 1)
    assert fits_signed(y_next, cfg.y_fp_bits + 1)
    old_cell = player.cell(cfg)
    cx, cy = x_next >> cfg.frac_bits, y_next >> cfg.frac_bits
    outside = x_next < 0 or y_next < 0 or cx >= cfg.field_w or cy >= cfg.field_h
    return MoveResult(
        angle=angle,
        x_next=x_next,
        y_next=y_next,
        outside=outside,
        new_cell=(cx, cy) != old_cell,
        old_cell=old_cell,
        cell=(cx, cy),
    )


def apply_move(player: PlayerState, result: MoveResult) -> None:
    """Store a move in the registers; positions only if still inside the field."""
    player.angle = result.angle
    if not result.outside:
        player.x_fp = result.x_next
        player.y_fp = result.y_next
