"""Tests for player kinematics (no collision)."""

import math
import random

import pytest

from achtung import params
from achtung.kinematics import apply_move, move, turn, velocity
from achtung.params import DEFAULT_CONFIG
from achtung.state import PlayerState, bits, fits_registers, player_bits

CFG = DEFAULT_CONFIG
ONE = 1 << CFG.frac_bits
HALF = ONE >> 1

# Documented tolerance: |v| deviates at most 3 % from SPEED_Q for every heading
# (measured maximum 1.9 % with FRAC_BITS=6, SPEED_Q=32).
SPEED_TOLERANCE = 0.03


def _centre_player(angle: int = 0) -> PlayerState:
    return PlayerState(
        x_fp=(CFG.field_w >> 1) * ONE + HALF,
        y_fp=(CFG.field_h >> 1) * ONE + HALF,
        angle=angle,
        alive=True,
    )


def test_angle_zero_is_east_and_quarter_is_north() -> None:
    vx, vy = velocity(0)
    assert vx == CFG.speed_q and vy == 0
    vx, vy = velocity(CFG.angle_steps >> 2)
    assert vx == 0 and vy == -CFG.speed_q  # north = up = negative y
    vx, vy = velocity(CFG.angle_steps >> 1)
    assert vx == -CFG.speed_q and vy == 0


@pytest.mark.parametrize("angle", range(params.ANGLE_STEPS))
def test_speed_within_tolerance(angle: int) -> None:
    vx, vy = velocity(angle)
    speed = math.hypot(vx, vy)
    assert abs(speed - CFG.speed_q) <= SPEED_TOLERANCE * CFG.speed_q


def test_all_headings_distinct() -> None:
    assert len({velocity(a) for a in range(CFG.angle_steps)}) == CFG.angle_steps


def test_velocity_is_point_symmetric() -> None:
    n = CFG.angle_steps
    for a in range(n):
        vx, vy = velocity(a)
        assert velocity(a + n // 2) == (-vx, -vy)


@pytest.mark.parametrize("angle", [0, 5, 8, 16, 23, 40, 63])
def test_straight_flight_speed(angle: int) -> None:
    player = _centre_player(angle)
    x0, y0 = player.x_fp, player.y_fp
    frames = 40
    for _ in range(frames):
        result = move(player, False, False)
        assert not result.outside
        apply_move(player, result)
    dist = math.hypot(player.x_fp - x0, player.y_fp - y0)
    expected = frames * CFG.speed_q
    assert abs(dist - expected) <= SPEED_TOLERANCE * expected
    assert player.angle == angle


def test_turning_buttons() -> None:
    assert turn(0, True, False) == CFG.turn_step
    assert turn(0, False, True) == CFG.angle_steps - CFG.turn_step
    assert turn(5, True, True) == 5
    assert turn(5, False, False) == 5


def test_full_left_turn_closes_circle() -> None:
    """Holding left for N / TURN_STEP frames returns exactly to the start.

    Documented radius for the defaults: 64 frames * 0.5 cells / (2 pi) = 5.09 cells;
    the measured radius (half the bounding box) must lie within 0.5 cells of it.
    """
    player = _centre_player(0)
    start = (player.x_fp, player.y_fp)
    frames = CFG.angle_steps // CFG.turn_step
    xs, ys = [player.x_fp], [player.y_fp]
    for _ in range(frames):
        apply_move(player, move(player, True, False))
        xs.append(player.x_fp)
        ys.append(player.y_fp)
    assert (player.x_fp, player.y_fp) == start
    assert player.angle == 0
    radius_x = (max(xs) - min(xs)) / 2 / ONE
    radius_y = (max(ys) - min(ys)) / 2 / ONE
    expected = frames * CFG.speed_q / ONE / (2 * math.pi)
    assert abs(radius_x - expected) <= 0.5
    assert abs(radius_y - expected) <= 0.5
    # Counter-clockwise on screen: the first part of the circle goes north (y decreases).
    assert ys[frames // 4] < ys[0]


@pytest.mark.parametrize(
    "angle, start_cell",
    [
        (0, (params.FIELD_W - 1, 60)),  # east edge
        (params.ANGLE_STEPS >> 1, (0, 60)),  # west edge
        (params.ANGLE_STEPS >> 2, (80, 0)),  # north edge
        (3 * (params.ANGLE_STEPS >> 2), (80, params.FIELD_H - 1)),  # south edge
    ],
)
def test_outside_detection_on_all_edges(angle: int, start_cell: tuple[int, int]) -> None:
    player = PlayerState(
        x_fp=start_cell[0] * ONE + HALF, y_fp=start_cell[1] * ONE + HALF, angle=angle, alive=True
    )
    frames = 0
    while True:
        result = move(player, False, False)
        frames += 1
        if result.outside:
            break
        apply_move(player, result)
        assert frames < 4
    stored = (player.x_fp, player.y_fp)
    apply_move(player, result)
    assert (player.x_fp, player.y_fp) == stored  # outside positions are not stored
    # Half a cell from the centre to the edge: going east/south the head lands
    # exactly on the first cell beyond the field (frame 1); going west/north
    # position 0 is still inside, so it leaves in frame 2.
    assert frames == (1 if angle in (0, 3 * (params.ANGLE_STEPS >> 2)) else 2)


def test_new_cell_flag() -> None:
    player = _centre_player(0)
    flags = []
    for _ in range(6):
        result = move(player, False, False)
        flags.append(result.new_cell)
        apply_move(player, result)
    # Starting in the cell centre at 0.5 cells/frame: a new cell every second frame.
    assert flags == [True, False, True, False, True, False]


def test_no_register_overflow_property() -> None:
    rng = random.Random(1234)
    player = _centre_player(0)
    for _ in range(10_000):
        left, right = rng.random() < 0.4, rng.random() < 0.4
        result = move(player, left, right)
        if result.outside:  # respawn in the centre with the current heading
            player = _centre_player(result.angle)
        else:
            apply_move(player, result)
        assert fits_registers(player)
        assert 0 <= player.x_fp >> CFG.frac_bits < CFG.field_w
        assert 0 <= player.y_fp >> CFG.frac_bits < CFG.field_h


def test_player_bit_budget() -> None:
    widths = player_bits()
    assert widths["x_fp"] == params.X_INT_BITS + params.FRAC_BITS == params.X_FP_BITS == 14
    assert widths["y_fp"] == params.Y_INT_BITS + params.FRAC_BITS == params.Y_FP_BITS == 13
    assert bits() == 14 + 13 + 6 + 1 + 1 + 7
