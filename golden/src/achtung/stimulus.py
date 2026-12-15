"""Button stimulus: one ``ui_in`` byte per frame.

File format (``stimulus.hex``): one line per frame with the 8 bit ``ui_in``
value as two lowercase hex digits (``$readmemh`` compatible). Empty lines
and lines starting with ``//`` or ``#`` are ignored when reading.

The random generator is **not** part of the chip; it only produces test
input. It uses its own xorshift32 so that the model's LFSR sequence is not
disturbed and no ``random`` module is needed.
"""

from collections.abc import Iterable
from pathlib import Path

from achtung import params
from achtung.fixedpoint import mask

_XS_BITS = 32
_ACTION_NONE, _ACTION_LEFT, _ACTION_RIGHT = 0, 1, 2
CHANGE_MASK = 15
"""A player picks a new action when ``rng & CHANGE_MASK == 0`` (1 in 16 frames)."""


def xorshift32(x: int) -> int:
    """One step of Marsaglia's xorshift32 (state must be non-zero)."""
    x = mask(x ^ (x << 13), _XS_BITS)
    x ^= x >> 17
    return mask(x ^ (x << 5), _XS_BITS)


def random_inputs(frames: int, n_players: int, seed: int) -> list[int]:
    """Deterministic random button presses that are held for several frames."""
    state = mask(seed * 0x9E3779B1 + 1, _XS_BITS) or 1
    actions = [_ACTION_NONE] * n_players
    out: list[int] = []
    for _ in range(frames):
        ui = 0
        for p in range(n_players):
            state = xorshift32(state)
            if state & CHANGE_MASK == 0:
                actions[p] = (state >> 8) & 3
                if actions[p] == 3:
                    actions[p] = _ACTION_NONE
            if actions[p] == _ACTION_LEFT:
                ui |= 1 << (2 * p)
            elif actions[p] == _ACTION_RIGHT:
                ui |= 1 << (2 * p + 1)
        out.append(ui)
    return out


def constant_inputs(frames: int, ui_in: int = 0) -> list[int]:
    """The same ``ui_in`` value in every frame."""
    return [ui_in] * frames


def weave_inputs(frames: int, n_players: int, turn: int = 16, straight: int = 48) -> list[int]:
    """Gentle S-curves: each player turns left, flies straight, turns right, ..."""
    period = 2 * (turn + straight)
    out: list[int] = []
    for f in range(frames):
        ui = 0
        for p in range(n_players):
            phase = f + p * (period >> 2)
            while phase >= period:
                phase -= period
            if phase < turn:
                ui |= 1 << (2 * p)
            elif turn + straight <= phase < 2 * turn + straight:
                ui |= 1 << (2 * p + 1)
        out.append(ui)
    return out


def format_hex(values: Iterable[int]) -> str:
    """Stimulus file text."""
    lines = []
    for v in values:
        if not 0 <= v < (1 << 8):
            raise ValueError(f"ui_in value out of range: {v}")
        lines.append(format(v, "02x"))
    return "\n".join(lines) + "\n"


def parse_hex(text: str) -> list[int]:
    """Read stimulus file text."""
    values: list[int] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("//", "#")):
            continue
        v = int(line, 16)
        if not 0 <= v < (1 << 8):
            raise ValueError(f"ui_in value out of range: {line}")
        values.append(v)
    return values


def write_hex(path: Path, values: Iterable[int]) -> None:
    """Write a stimulus file (LF line endings)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(format_hex(values), encoding="ascii", newline="\n")


def read_hex(path: Path) -> list[int]:
    """Read a stimulus file."""
    return parse_hex(path.read_text(encoding="ascii"))


assert params.MAX_PLAYERS * 2 <= 8, "buttons of all players must fit into ui_in"
