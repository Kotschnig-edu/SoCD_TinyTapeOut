"""Tests for the complete game logic (collision, trail, round)."""

from dataclasses import replace

import pytest

from achtung import params
from achtung.game import (
    DeathCause,
    Event,
    EventKind,
    GameState,
    RoundState,
    new_game,
    spawn_candidate,
    step_frame,
)
from achtung.hole import HoleMode, HoleState
from achtung.params import DEFAULT_CONFIG, GameConfig
from achtung.state import PlayerState

CFG = DEFAULT_CONFIG
ONE = 1 << CFG.frac_bits
HALF = ONE >> 1
N = CFG.angle_steps
EAST, NORTH, WEST, SOUTH = 0, N >> 2, N >> 1, 3 * (N >> 2)
NORTH_EAST = N >> 3
LEFT0 = 0b01  # player 0 turns left


def _running(
    starts: list[tuple[int, int, int]], cfg: GameConfig = CFG, n_players: int | None = None
) -> GameState:
    """Game in RUNNING with players at given cell centres (cx, cy, angle)."""
    state = new_game(n_players or len(starts), cfg=cfg)
    state.mem.clear()
    state.mem.reset_stats()
    for i, (cx, cy, angle) in enumerate(starts):
        state.players[i] = PlayerState(
            x_fp=cx * ONE + HALF,
            y_fp=cy * ONE + HALF,
            angle=angle,
            alive=True,
            hole=HoleState(HoleMode.RUN, cfg.hole_interval_min),
        )
    state.round_state = RoundState.RUNNING
    state.spawn_idx = len(starts)
    state.timer = 0
    return state


def _run_until_death(state: GameState, ui_in: int = 0, limit: int = 1000) -> list[Event]:
    for _ in range(limit):
        deaths = [e for e in step_frame(state, ui_in) if e.kind is EventKind.DEATH]
        if deaths:
            return deaths
    raise AssertionError("nobody died")


def test_wall_death() -> None:
    state = _running([(150, 60, EAST)])
    deaths = _run_until_death(state)
    assert deaths[0].cause is DeathCause.WALL
    assert deaths[0].x == params.FIELD_W
    assert not state.players[0].alive
    # 9 cells drawn (151..159), the start cell is not written.
    assert [state.mem.peek_cell(x, 60) for x in range(150, 160)] == [0] + [1] * 9


def test_trail_written_with_player_id() -> None:
    state = _running([(20, 20, EAST), (20, 80, WEST)], n_players=2)
    for _ in range(20):
        step_frame(state, 0)
    assert all(state.mem.peek_cell(x, 20) == 1 for x in range(21, 30))
    assert all(state.mem.peek_cell(x, 80) == 2 for x in range(11, 20))
    # Each new cell costs one read (10 SCK) plus one write (8 SCK).
    game = state.mem.stats["game"]
    assert game.sck == 18 * (game.accesses >> 1)


def test_self_collision_in_tight_curve() -> None:
    state = _running([(80, 60, EAST)])
    deaths = _run_until_death(state, ui_in=LEFT0, limit=2 * N)
    assert deaths[0].cause is DeathCause.SELF
    assert deaths[0].other == 0


def test_foreign_collision() -> None:
    # Player 0 flies east along row 60 and passes x=70 after ~60 frames; player 1
    # starts 40 cells below and reaches row 60 after ~80 frames.
    state = _running([(40, 60, EAST), (70, 100, NORTH)])
    deaths = _run_until_death(state)
    assert deaths[0].player == 1
    assert deaths[0].cause is DeathCause.OTHER
    assert deaths[0].other == 0
    assert (deaths[0].x, deaths[0].y) == (70, 60)
    assert state.scores == [1, 0]


def _cross_trail_in_hole(cfg: GameConfig) -> GameState:
    """Player 0 heads north through a horizontal trail of player 2 while in a hole."""
    state = _running([(80, 70, NORTH)], cfg=cfg)
    for x in range(params.FIELD_W):
        state.mem.poke_cell(x, 65, 2)
    # Rows 69..65 are entered in the next frames; put the hole around row 65.
    state.players[0].hole = HoleState(HoleMode.RUN, 3)  # cells 69, 68, 67 drawn
    return state


def test_hole_passage_without_collision() -> None:
    state = _cross_trail_in_hole(CFG)
    assert not CFG.hole_collides
    for _ in range(20):
        events = step_frame(state, 0)
        assert not any(e.kind is EventKind.DEATH for e in events)
    assert state.players[0].alive
    column = [state.mem.peek_cell(80, y) for y in range(60, 70)]
    # rows 69..67 drawn, 66..64 hole (65 keeps player 2's trail), 63.. drawn again
    assert column == [1, 1, 1, 1, 0, 2, 0, 1, 1, 1]


def test_hole_collides_option() -> None:
    state = _cross_trail_in_hole(replace(CFG, hole_collides=True))
    deaths = _run_until_death(state, limit=20)
    assert deaths[0].cause is DeathCause.OTHER
    assert (deaths[0].x, deaths[0].y) == (80, 65)


def test_simultaneous_entry_lower_index_wins() -> None:
    state = _running([(10, 20, EAST), (12, 20, WEST)])
    state.players[1].x_fp = 12 * ONE  # left edge of cell 12: enters 11 in frame 1
    events = step_frame(state, 0)
    deaths = [e for e in events if e.kind is EventKind.DEATH]
    assert len(deaths) == 1
    assert deaths[0].player == 1
    assert deaths[0].cause is DeathCause.OTHER
    assert state.mem.peek_cell(11, 20) == 1


def _tunnel_scenario(connectivity: int) -> list[Event]:
    """Head flies north-east across a south-east diagonal trail with odd offset."""
    cfg = replace(CFG, connectivity=connectivity)
    state = _running([(40, 61, NORTH_EAST)], cfg=cfg)
    for j in range(30, 90):
        state.mem.poke_cell(j, j, 2)
    events: list[Event] = []
    for _ in range(40):
        events += step_frame(state, 0)
    return [e for e in events if e.kind is EventKind.DEATH]


def test_tunneling_connectivity_8_slips_through() -> None:
    assert _tunnel_scenario(8) == []


def test_tunneling_connectivity_4_is_caught() -> None:
    deaths = _tunnel_scenario(4)
    assert len(deaths) == 1
    assert deaths[0].cause is DeathCause.OTHER
    assert (deaths[0].x, deaths[0].y) == (51, 51)


def test_round_over_and_restart() -> None:
    state = new_game(2, seed=0x1234)
    kinds: list[tuple[int, EventKind]] = []
    for _ in range(2000):
        kinds += [(e.frame, e.kind) for e in step_frame(state, 0)]
    starts = [f for f, k in kinds if k is EventKind.ROUND_START]
    overs = [f for f, k in kinds if k is EventKind.ROUND_OVER]
    assert len(starts) >= 2 and len(overs) >= 2
    assert starts[0] >= CFG.clear_frames - 1
    # After ROUND_OVER the next round starts after the pause plus clearing.
    assert starts[1] - overs[0] >= CFG.round_over_frames + CFG.clear_frames
    # The field is cleared once per round.
    assert state.mem.stats["clear"].accesses == len(starts) + (
        1 if state.round_state is RoundState.CLEARING else 0
    )


def test_single_player_round_ends_at_zero() -> None:
    state = _running([(150, 60, EAST)], n_players=1)
    events: list[Event] = []
    while not any(e.kind is EventKind.ROUND_OVER for e in events):
        events = step_frame(state, 0)
    assert state.round_state is RoundState.ROUND_OVER
    assert state.alive_count() == 0


def test_round_over_with_last_survivor() -> None:
    state = _running([(150, 30, EAST), (20, 90, EAST)])
    over: list[Event] = []
    while not over:
        over = [e for e in step_frame(state, 0) if e.kind is EventKind.ROUND_OVER]
        assert state.frame < 100
    assert over[0].player == 1
    assert state.players[1].alive
    assert state.round_state is RoundState.ROUND_OVER


def test_spawn_constraints_over_many_rounds() -> None:
    for seed in range(1, 60):
        state = new_game(params.MAX_PLAYERS, seed=seed)
        while state.round_state is not RoundState.RUNNING:
            step_frame(state, 0)
            assert state.frame < 200
        cells = [p.cell() for p in state.players]
        for i, (x, y) in enumerate(cells):
            assert CFG.margin <= x < CFG.field_w - CFG.margin
            assert CFG.margin <= y < CFG.field_h - CFG.margin
            for ox, oy in cells[:i]:
                assert max(abs(ox - x), abs(oy - y)) >= CFG.min_start_dist
        assert all(p.alive for p in state.players)


def test_spawn_candidate_rejects_outside_start_area() -> None:
    # y offset bits all ones -> 127 >= 88 -> rejected.
    assert spawn_candidate(0x7F << 7) is None
    cand = spawn_candidate(0x0005)
    assert cand == (CFG.margin + 5, CFG.margin, 0)


def _play(seed: int, frames: int) -> tuple[list[tuple[int, int, int, bool]], bytes, int]:
    state = new_game(4, seed=seed)
    ui = 0
    for f in range(frames):
        ui = (ui * 5 + f) & 0xFF  # arbitrary deterministic stimulus
        step_frame(state, ui)
    regs = [(p.x_fp, p.y_fp, p.angle, p.alive) for p in state.players]
    return regs, state.mem.field_bytes(), state.lfsr


def test_determinism() -> None:
    assert _play(0xBEEF, 500) == _play(0xBEEF, 500)
    assert _play(0xBEEF, 500) != _play(0xBEEE, 500)


def test_invalid_arguments() -> None:
    with pytest.raises(ValueError):
        new_game(0)
    with pytest.raises(ValueError):
        new_game(5)
    with pytest.raises(ValueError):
        new_game(2, seed=0)
    with pytest.raises(ValueError):
        step_frame(new_game(2), 0x100)
