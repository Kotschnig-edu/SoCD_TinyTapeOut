"""Frame trace (JSON Lines) and simulation runner.

One line per frame update, written *after* ``step_frame`` of that frame::

    {"frame":0,"lfsr":22128,"round_state":0,
     "players":[{"x_fp":..,"y_fp":..,"angle":..,"alive":0,"hole_state":0,"hole_cnt":..}, ...],
     "field_crc32":123456789}

* ``frame``: index of the update, starting at 0 after reset
* ``lfsr``: LFSR value after this frame's step
* ``round_state``: 0 CLEARING, 1 RUNNING, 2 ROUND_OVER
* ``players``: register values of every player (``alive`` and ``hole_state``
  as 0/1 integers), in player index order
* ``field_crc32``: ``zlib.crc32`` over the ``FIELD_BYTES`` playfield bytes
  (byte address 0 upwards, layout from AGENTS.md)

Keys appear in exactly this order, separators without spaces, so equal
states give byte-identical lines.
"""

import json
import zlib
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from achtung import params
from achtung.game import Event, GameState, new_game, step_frame
from achtung.params import DEFAULT_CONFIG, GameConfig

TRACE_KEYS = ("frame", "lfsr", "round_state", "players", "field_crc32")
PLAYER_KEYS = ("x_fp", "y_fp", "angle", "alive", "hole_state", "hole_cnt")


def frame_record(state: GameState) -> dict[str, Any]:
    """Trace record of the state after the most recent ``step_frame``."""
    return {
        "frame": state.frame - 1,
        "lfsr": state.lfsr,
        "round_state": int(state.round_state),
        "players": [
            {
                "x_fp": p.x_fp,
                "y_fp": p.y_fp,
                "angle": p.angle,
                "alive": int(p.alive),
                "hole_state": int(p.hole.mode),
                "hole_cnt": p.hole.cnt,
            }
            for p in state.players
        ],
        "field_crc32": zlib.crc32(state.mem.field_bytes()),
    }


def record_line(state: GameState) -> str:
    """One JSON line (without newline) for the current state."""
    return json.dumps(frame_record(state), separators=(",", ":"))


FrameHook = Callable[[GameState, list[Event]], None]


def simulate(
    n_players: int,
    inputs: Sequence[int],
    seed: int = params.LFSR_DEFAULT_SEED,
    cfg: GameConfig = DEFAULT_CONFIG,
    hook: FrameHook | None = None,
) -> list[str]:
    """Run one ``step_frame`` per input value and return the trace lines."""
    state = new_game(n_players, seed, cfg)
    lines: list[str] = []
    for ui_in in inputs:
        events = step_frame(state, ui_in)
        lines.append(record_line(state))
        if hook is not None:
            hook(state, events)
    return lines


def trace_text(lines: Sequence[str]) -> str:
    """Trace file content (LF line endings, trailing newline)."""
    return "".join(line + "\n" for line in lines)


def write_trace(path: Path, lines: Sequence[str]) -> None:
    """Write a JSON Lines trace file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(trace_text(lines), encoding="utf-8", newline="\n")


def read_trace(path: Path) -> list[dict[str, Any]]:
    """Parse a trace file into records."""
    text = path.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def png_hook(directory: Path, every: int, stem: str = "frame") -> FrameHook:
    """Hook that saves a PNG every ``every`` frames (needs Pillow)."""
    from achtung.render import save_png

    countdown = [every]

    def hook(state: GameState, events: list[Event]) -> None:
        if every <= 0:
            return
        countdown[0] -= 1
        if countdown[0] == 0:
            countdown[0] = every
            save_png(state.mem, directory.joinpath(f"{stem}_{state.frame:05d}.png"))

    return hook
