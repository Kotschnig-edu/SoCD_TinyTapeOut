"""Playability sweep: is the game playable at this resolution?

Runs two bots over a parameter grid and writes ``out/sweep.csv``.

Grid (48 configurations):

* field: 160x120 cells of 4 px (MARGIN 16, MIN_START_DIST 24) and
  80x60 cells of 8 px (MARGIN 8, MIN_START_DIST 12)
* ANGLE_BITS 5 / 6 / 7
* TURN_STEP 1 / 2
* speed 2 / 3 px per frame (SPEED_Q = px * 2**FRAC_BITS / CELL_PX)
* CONNECTIVITY 4 / 8

Bots (2 players, both driven by the same bot type):

* ``random``: holds left/right/nothing, changes with probability 1/16 per frame
* ``avoid``: like ``random``, but looks ahead ``LOOKAHEAD_PX`` pixels for each
  of straight/left/right and avoids walls and trails

Metrics per configuration and bot (all integers; ``_x10`` = tenths):

* ``mean_round_frames_x10``: round length in frames (until ROUND_OVER or cap)
* ``deaths_wall/self/other``: death causes
* ``tunnels``: diagonal steps between two occupied orthogonal neighbours that a
  gap-free (4-connected) reference line would have blocked
* ``radius_x10``: measured radius of a full circle (half the bounding box) in
  cells, compared with the line width of 1 cell
* ``unfair_self``: self deaths on a cell written at most half a circle earlier
  (artefact of coarse cells/angles, not a real loop)

Only integer arithmetic (project rule: floats only in tools/gen_lut.py).
Deterministic: fixed seeds, no ``random`` module.

Usage::

    python experiments/sweep.py               # full grid -> out/sweep.csv
    python experiments/sweep.py --rounds 2    # quicker
"""

import argparse
import csv
import io
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from pathlib import Path

from achtung import params
from achtung.game import (
    DeathCause,
    Event,
    EventKind,
    GameState,
    RoundState,
    new_game,
    step_frame,
)
from achtung.kinematics import apply_move, move
from achtung.params import GameConfig
from achtung.state import PlayerState
from achtung.stimulus import xorshift32

GOLDEN_DIR = Path(__file__).resolve().parent.parent
N_PLAYERS = 2
ROUND_CAP = 2400
"""Frames after which a round is cut off (40 s)."""
LOOKAHEAD_PX = 48
"""Look-ahead distance of the avoiding bot in pixels (12 cells at 4 px)."""
CHANGE_MASK = 15
FIELDS = ((160, 120, 4, 16, 24), (80, 60, 8, 8, 12))
ANGLE_BITS = (5, 6, 7)
TURN_STEPS = (1, 2)
SPEEDS_PX = (2, 3)
CONNECTIVITIES = (4, 8)
BOTS = ("random", "avoid")

ACTION_NONE, ACTION_LEFT, ACTION_RIGHT = 0, 1, 2
_BUTTONS = {ACTION_NONE: (False, False), ACTION_LEFT: (True, False), ACTION_RIGHT: (False, True)}


def make_config(
    field_wh: tuple[int, int, int, int, int],
    angle_bits: int,
    turn_step: int,
    speed_px: int,
    connectivity: int,
) -> GameConfig:
    """GameConfig of one grid point."""
    w, h, cell_px, margin, dist = field_wh
    frac = params.FRAC_BITS
    speed_q = (speed_px << frac) >> (cell_px.bit_length() - 1)
    return replace(
        params.DEFAULT_CONFIG,
        field_w=w,
        field_h=h,
        cell_px=cell_px,
        angle_bits=angle_bits,
        turn_step=turn_step,
        speed_q=speed_q,
        connectivity=connectivity,
        margin=margin,
        min_start_dist=dist,
    )


def grid() -> Iterator[tuple[GameConfig, int]]:
    """All grid points as (config, speed in px/frame)."""
    for f in FIELDS:
        for ab in ANGLE_BITS:
            for ts in TURN_STEPS:
                for sp in SPEEDS_PX:
                    for conn in CONNECTIVITIES:
                        yield make_config(f, ab, ts, sp, conn), sp


# ---------------------------------------------------------------------------
# Bots
# ---------------------------------------------------------------------------


@dataclass
class Bot:
    """State of the bots of one game (one random generator, held actions)."""

    kind: str
    rng: int
    actions: list[int] = field(default_factory=lambda: [ACTION_NONE] * N_PLAYERS)

    def _next(self) -> int:
        self.rng = xorshift32(self.rng)
        return self.rng

    def _random_action(self, p: int) -> int:
        r = self._next()
        if r & CHANGE_MASK == 0:
            a = (r >> 8) & 3
            self.actions[p] = ACTION_NONE if a == 3 else a
        return self.actions[p]

    def buttons(self, state: GameState) -> int:
        """``ui_in`` for this frame."""
        ui = 0
        for p, pl in enumerate(state.players):
            action = self._random_action(p)
            if self.kind == "avoid" and pl.alive and state.round_state is RoundState.RUNNING:
                action = self._avoid(state, pl, action)
            left, right = _BUTTONS[action]
            ui |= (int(left) << (2 * p)) | (int(right) << (2 * p + 1))
        return ui

    def _avoid(self, state: GameState, pl: PlayerState, wanted: int) -> int:
        cfg = state.cfg
        horizon = _horizon_frames(cfg)
        free_wanted = free_frames(state, pl, wanted, horizon)
        if free_wanted >= horizon:
            return wanted
        best, best_free = wanted, free_wanted
        for a in (ACTION_NONE, ACTION_LEFT, ACTION_RIGHT):
            if a == wanted:
                continue
            f = free_frames(state, pl, a, horizon)
            if f > best_free:
                best, best_free = a, f
        return best


def _horizon_frames(cfg: GameConfig) -> int:
    speed_px_q = cfg.speed_q * cfg.cell_px  # px per frame, scaled by 2**frac
    return max(1, ((LOOKAHEAD_PX << cfg.frac_bits) + speed_px_q - 1) // speed_px_q)


def free_frames(state: GameState, pl: PlayerState, action: int, horizon: int) -> int:
    """Frames a ghost copy survives holding ``action`` (ignores other heads)."""
    cfg = state.cfg
    ghost = PlayerState(x_fp=pl.x_fp, y_fp=pl.y_fp, angle=pl.angle, alive=True)
    left, right = _BUTTONS[action]
    for f in range(horizon):
        r = move(ghost, left, right, cfg)
        if r.outside:
            return f
        if r.new_cell and state.mem.peek_cell(*r.cell) != 0:
            return f
        apply_move(ghost, r)
    return horizon


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------


@dataclass
class Metrics:
    """Accumulated results of one configuration and bot."""

    rounds: int = 0
    frames: int = 0
    capped: int = 0
    deaths: dict[DeathCause, int] = field(default_factory=lambda: dict.fromkeys(DeathCause, 0))
    unfair_self: int = 0
    tunnels: int = 0


def circle_radius_x10(cfg: GameConfig) -> int:
    """Measured radius of a full left circle in tenths of a cell."""
    one = 1 << cfg.frac_bits
    pl = PlayerState(
        x_fp=(cfg.field_w >> 1) * one, y_fp=(cfg.field_h >> 1) * one, angle=0, alive=True
    )
    xs, ys = [pl.x_fp], [pl.y_fp]
    for _ in range(cfg.angle_steps // cfg.turn_step):
        apply_move(pl, move(pl, True, False, cfg))
        xs.append(pl.x_fp)
        ys.append(pl.y_fp)
    span = (max(xs) - min(xs) + max(ys) - min(ys)) >> 1  # mean diameter
    return (span * 10 + one) // (2 * one)


def _cell_of(snapshot: bytes, cfg: GameConfig, x: int, y: int) -> int:
    if not (0 <= x < cfg.field_w and 0 <= y < cfg.field_h):
        return 0
    byte = snapshot[(y * cfg.field_w + x) >> 1]
    return byte & 0xF if x & 1 else byte >> 4


def play_round(cfg: GameConfig, bot_kind: str, seed: int, m: Metrics) -> None:
    """Play one round (until ROUND_OVER or the cap) and accumulate metrics."""
    state = new_game(N_PLAYERS, seed=seed, cfg=cfg)
    bot = Bot(bot_kind, rng=(seed * 0x9E3779B1 + 7) & 0xFFFFFFFF or 1)
    written: dict[tuple[int, int], int] = {}
    half_circle = (cfg.angle_steps // cfg.turn_step) >> 1
    running = 0
    while True:
        ui = bot.buttons(state)
        before = [(p.cell(cfg), p.alive) for p in state.players]
        snapshot = state.mem.field_bytes() if state.round_state is RoundState.RUNNING else b""
        events = step_frame(state, ui)
        if state.round_state is RoundState.RUNNING or any(
            e.kind is EventKind.ROUND_OVER for e in events
        ):
            running += 1
            _account_frame(state, before, snapshot, events, written, half_circle, m)
        if any(e.kind is EventKind.ROUND_OVER for e in events):
            break
        if running >= ROUND_CAP:
            m.capped += 1
            break
    m.rounds += 1
    m.frames += running


def _account_frame(
    state: GameState,
    before: list[tuple[tuple[int, int], bool]],
    snapshot: bytes,
    events: list[Event],
    written: dict[tuple[int, int], int],
    half_circle: int,
    m: Metrics,
) -> None:
    cfg = state.cfg
    for e in events:
        if e.kind is not EventKind.DEATH or e.cause is None:
            continue
        m.deaths[e.cause] += 1
        if e.cause is DeathCause.SELF and e.x is not None and e.y is not None:
            age = state.frame - written.get((e.x, e.y), -(1 << 30))
            if age <= half_circle:
                m.unfair_self += 1
    for p, pl in enumerate(state.players):
        (ox, oy), was_alive = before[p]
        if not was_alive:
            continue
        nx, ny = pl.cell(cfg)
        for cx, cy in ((nx, oy), (nx, ny)):
            if (
                0 <= cx < cfg.field_w
                and 0 <= cy < cfg.field_h
                and state.mem.peek_cell(cx, cy) == p + 1
                and (cx, cy) not in written
            ):
                written[(cx, cy)] = state.frame
        if pl.alive and ox != nx and oy != ny and snapshot:
            a = _cell_of(snapshot, cfg, nx, oy)
            b = _cell_of(snapshot, cfg, ox, ny)
            if a != 0 and b != 0:
                m.tunnels += 1


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

CSV_COLUMNS = (
    "field",
    "cell_px",
    "angle_bits",
    "turn_step",
    "speed_px",
    "speed_q",
    "connectivity",
    "bot",
    "rounds",
    "capped",
    "mean_round_frames_x10",
    "deaths_wall",
    "deaths_self",
    "deaths_other",
    "unfair_self",
    "tunnels",
    "tunnels_per_1000_frames_x10",
    "circle_frames",
    "radius_x10",
)


def run_point(cfg: GameConfig, speed_px: int, bot: str, rounds: int) -> dict[str, int | str]:
    """Metrics of one grid point and bot as a CSV row."""
    m = Metrics()
    for r in range(rounds):
        play_round(cfg, bot, seed=0x1000 + 0x111 * r, m=m)
    frames = max(1, m.frames)
    return {
        "field": f"{cfg.field_w}x{cfg.field_h}",
        "cell_px": cfg.cell_px,
        "angle_bits": cfg.angle_bits,
        "turn_step": cfg.turn_step,
        "speed_px": speed_px,
        "speed_q": cfg.speed_q,
        "connectivity": cfg.connectivity,
        "bot": bot,
        "rounds": m.rounds,
        "capped": m.capped,
        "mean_round_frames_x10": (m.frames * 10 + (m.rounds >> 1)) // max(1, m.rounds),
        "deaths_wall": m.deaths[DeathCause.WALL],
        "deaths_self": m.deaths[DeathCause.SELF],
        "deaths_other": m.deaths[DeathCause.OTHER],
        "unfair_self": m.unfair_self,
        "tunnels": m.tunnels,
        "tunnels_per_1000_frames_x10": (m.tunnels * 10_000 + (frames >> 1)) // frames,
        "circle_frames": cfg.angle_steps // cfg.turn_step,
        "radius_x10": circle_radius_x10(cfg),
    }


def run_sweep(rounds: int, points: list[tuple[GameConfig, int]] | None = None) -> str:
    """Run the grid and return the CSV text."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for cfg, speed_px in points if points is not None else list(grid()):
        for bot in BOTS:
            writer.writerow(run_point(cfg, speed_px, bot, rounds))
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Playability sweep")
    parser.add_argument("--rounds", type=int, default=16, help="rounds per grid point and bot")
    parser.add_argument("--out", type=Path, default=GOLDEN_DIR / "out" / "sweep.csv")
    args = parser.parse_args(argv)
    text = run_sweep(args.rounds)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
