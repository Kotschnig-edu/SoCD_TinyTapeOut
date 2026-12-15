"""Complete game logic: one update per frame in the vertical blanking interval.

Frame update (``step_frame``), in this order:

1. The shared LFSR advances by one step.
2. Depending on the round state:

   * ``CLEARING``: in the first clearing frame the field is zeroed (one write
     burst, phase ``clear``). Every clearing frame draws **one** start
     candidate for the next unplaced player from the LFSR (see *Spawn*). The
     state is left when at least ``clear_frames`` frames have passed and all
     players are placed; then all players become alive (``RUNNING``).
   * ``RUNNING``: players are processed **in index order**. For each living
     player: turn and move (``kinematics.move``). Outside the field: death
     (wall). Entering a new cell: the hole automaton advances; unless the
     cell lies in a hole (and ``hole_collides`` is off) the cell is read
     (phase ``game``); a non-zero value kills the player (self or other),
     otherwise the player id is written (not inside a hole). After all
     players: if at most one player is alive (zero for a single-player
     game), the round is over.
   * ``ROUND_OVER``: the picture stays for ``round_over_frames`` frames, then
     ``CLEARING`` starts again.

Connectivity 4: on a diagonal cell change, the orthogonal neighbour
``(new_x, old_y)`` (x neighbour first, fixed rule) is checked and written
before the new cell, with the same hole state. Connectivity 8 checks only
the new cell, so two diagonal trails can cross without touching.

Two heads entering the same empty cell in the same frame: the player with
the smaller index writes first, the second one reads a non-zero value and
dies. This follows directly from sequential processing.

Spawn (one candidate per clearing frame, LFSR value ``s`` of this frame)::

    sx = span_bits(field_w), sy = span_bits(field_h)
    x  = margin + s[sx-1:0]           reject if x  >= field_w - margin
    y  = margin + s[sx+sy-1:sx]       reject if y  >= field_h - margin
    a  = s[15 : 16-angle_bits]        (overlaps the y bits; documented)
    reject if the Chebyshev distance to a placed player is < min_start_dist

Accepted players start in the centre of their cell. Their start cell is not
written; the trail begins with the first cell they enter.

Scores (model only, not on the chip): when a player dies, every other player
that is still alive gets +1.
"""

from dataclasses import dataclass, field
from enum import IntEnum, StrEnum

from achtung import lfsr as lfsr_mod
from achtung import params
from achtung.fixedpoint import wrap_add
from achtung.hole import hole_on_new_cell, hole_reset
from achtung.kinematics import MoveResult, apply_move, move
from achtung.memory import FieldMemory
from achtung.params import DEFAULT_CONFIG, GameConfig
from achtung.state import PlayerState


class RoundState(IntEnum):
    """Round state machine (2 bits)."""

    CLEARING = 0
    RUNNING = 1
    ROUND_OVER = 2


class EventKind(StrEnum):
    """Kinds of events reported by :func:`step_frame`."""

    SPAWN = "spawn"
    ROUND_START = "round_start"
    DEATH = "death"
    ROUND_OVER = "round_over"


class DeathCause(StrEnum):
    """Why a player died."""

    WALL = "wall"
    SELF = "self"
    OTHER = "other"


@dataclass(frozen=True)
class Event:
    """Something that happened during one frame update."""

    frame: int
    kind: EventKind
    player: int | None = None
    cause: DeathCause | None = None
    x: int | None = None
    y: int | None = None
    other: int | None = None


@dataclass
class GameState:
    """Complete model state: on-chip registers plus the external field."""

    cfg: GameConfig
    n_players: int
    lfsr: int
    mem: FieldMemory
    players: list[PlayerState]
    round_state: RoundState = RoundState.CLEARING
    timer: int = 0
    spawn_idx: int = 0
    frame: int = 0
    scores: list[int] = field(default_factory=list)

    def alive_count(self) -> int:
        """Number of living players."""
        return sum(1 for p in self.players if p.alive)


def global_bits(
    cfg: GameConfig = DEFAULT_CONFIG, n_players: int = params.MAX_PLAYERS
) -> dict[str, int]:
    """Flip-flops of the game controller outside the player register sets."""
    return {
        "lfsr": params.LFSR_BITS,
        "round_state": 2,
        "timer": cfg.timer_bits,
        "spawn_idx": n_players.bit_length(),
    }


def new_game(
    n_players: int,
    seed: int = params.LFSR_DEFAULT_SEED,
    cfg: GameConfig = DEFAULT_CONFIG,
) -> GameState:
    """State after reset: CLEARING, all players dead and unplaced."""
    if not 1 <= n_players <= params.MAX_PLAYERS:
        raise ValueError(f"n_players must be in 1..{params.MAX_PLAYERS}, got {n_players}")
    return GameState(
        cfg=cfg,
        n_players=n_players,
        lfsr=lfsr_mod.check_seed(seed),
        mem=FieldMemory(cfg),
        players=[PlayerState() for _ in range(n_players)],
        timer=cfg.clear_frames,
        scores=[0] * n_players,
    )


def buttons_of(ui_in: int, player: int) -> tuple[bool, bool]:
    """``(left, right)`` of ``player`` from the 8 bit ``ui_in`` value (active high)."""
    return bool((ui_in >> (2 * player)) & 1), bool((ui_in >> (2 * player + 1)) & 1)


# ---------------------------------------------------------------------------
# CLEARING
# ---------------------------------------------------------------------------


def spawn_candidate(lfsr: int, cfg: GameConfig = DEFAULT_CONFIG) -> tuple[int, int, int] | None:
    """Start cell and heading drawn from ``lfsr``, or ``None`` if outside the start area."""
    sx, sy = cfg.span_bits(cfg.field_w), cfg.span_bits(cfg.field_h)
    x = cfg.margin + (lfsr & ((1 << sx) - 1))
    y = cfg.margin + ((lfsr >> sx) & ((1 << sy) - 1))
    angle = lfsr >> (params.LFSR_BITS - cfg.angle_bits)
    if x >= cfg.field_w - cfg.margin or y >= cfg.field_h - cfg.margin:
        return None
    return x, y, angle


def _far_enough(state: GameState, x: int, y: int) -> bool:
    for other in state.players[: state.spawn_idx]:
        ox, oy = other.cell(state.cfg)
        if max(abs(ox - x), abs(oy - y)) < state.cfg.min_start_dist:
            return False
    return True


def _step_clearing(state: GameState, events: list[Event]) -> None:
    cfg = state.cfg
    if state.timer == cfg.clear_frames:
        state.mem.clear()
    if state.spawn_idx < state.n_players:
        cand = spawn_candidate(state.lfsr, cfg)
        if cand is not None and _far_enough(state, cand[0], cand[1]):
            x, y, angle = cand
            p = state.spawn_idx
            half = 1 << (cfg.frac_bits - 1)
            state.players[p] = PlayerState(
                x_fp=(x << cfg.frac_bits) | half,
                y_fp=(y << cfg.frac_bits) | half,
                angle=angle,
                alive=False,
                hole=hole_reset(state.lfsr, p, cfg),
            )
            state.spawn_idx += 1
            events.append(Event(state.frame, EventKind.SPAWN, player=p, x=x, y=y))
    if state.timer > 0:
        state.timer -= 1
    if state.timer == 0 and state.spawn_idx == state.n_players:
        for pl in state.players:
            pl.alive = True
        state.round_state = RoundState.RUNNING
        events.append(Event(state.frame, EventKind.ROUND_START))


# ---------------------------------------------------------------------------
# RUNNING
# ---------------------------------------------------------------------------


def _kill(
    state: GameState,
    p: int,
    cause: DeathCause,
    events: list[Event],
    cell: tuple[int, int],
    other: int | None = None,
) -> None:
    state.players[p].alive = False
    for q, pl in enumerate(state.players):
        if pl.alive:
            state.scores[q] = wrap_add(state.scores[q], 1, params.SCORE_BITS)
    events.append(
        Event(
            state.frame, EventKind.DEATH, player=p, cause=cause, x=cell[0], y=cell[1], other=other
        )
    )


def _cells_to_visit(result: MoveResult, cfg: GameConfig) -> list[tuple[int, int]]:
    (ox, oy), (nx, ny) = result.old_cell, result.cell
    if cfg.connectivity == 4 and ox != nx and oy != ny:
        return [(nx, oy), (nx, ny)]
    return [(nx, ny)]


def _enter_cells(state: GameState, p: int, result: MoveResult, events: list[Event]) -> None:
    cfg = state.cfg
    player = state.players[p]
    in_hole = hole_on_new_cell(player.hole, state.lfsr, p, cfg)
    if in_hole and not cfg.hole_collides:
        return  # invisible: no SRAM access at all
    for cx, cy in _cells_to_visit(result, cfg):
        value = state.mem.read_cell(cx, cy, "game")
        if value != 0:
            if value == p + 1:
                _kill(state, p, DeathCause.SELF, events, (cx, cy), other=p)
            else:
                owner = value - 1 if 1 <= value <= params.MAX_PLAYERS else None
                _kill(state, p, DeathCause.OTHER, events, (cx, cy), other=owner)
            return
        if not in_hole:
            state.mem.write_cell_after_read(cx, cy, p + 1, "game")


def _step_running(state: GameState, ui_in: int, events: list[Event]) -> None:
    for p, player in enumerate(state.players):
        if not player.alive:
            continue
        left, right = buttons_of(ui_in, p)
        result = move(player, left, right, state.cfg)
        apply_move(player, result)
        if result.outside:
            _kill(state, p, DeathCause.WALL, events, result.cell)
        elif result.new_cell:
            _enter_cells(state, p, result, events)
    alive = state.alive_count()
    if alive <= (1 if state.n_players > 1 else 0):
        winner = next((i for i, pl in enumerate(state.players) if pl.alive), None)
        state.round_state = RoundState.ROUND_OVER
        state.timer = state.cfg.round_over_frames
        events.append(Event(state.frame, EventKind.ROUND_OVER, player=winner))


# ---------------------------------------------------------------------------
# ROUND_OVER
# ---------------------------------------------------------------------------


def _step_round_over(state: GameState) -> None:
    state.timer -= 1
    if state.timer == 0:
        state.round_state = RoundState.CLEARING
        state.timer = state.cfg.clear_frames
        state.spawn_idx = 0
        for pl in state.players:
            pl.alive = False


# ---------------------------------------------------------------------------
# Frame update
# ---------------------------------------------------------------------------


def step_frame(state: GameState, ui_in: int) -> list[Event]:
    """Advance the game by one frame with the button byte ``ui_in``.

    Changes only ``state`` (including its field memory) and returns the events
    of this frame.
    """
    if not 0 <= ui_in <= 0xFF:
        raise ValueError(f"ui_in must be an 8 bit value, got {ui_in}")
    events: list[Event] = []
    state.lfsr = lfsr_mod.step(state.lfsr)
    if state.round_state is RoundState.CLEARING:
        _step_clearing(state, events)
    elif state.round_state is RoundState.RUNNING:
        _step_running(state, ui_in, events)
    else:
        _step_round_over(state)
    state.frame += 1
    return events
