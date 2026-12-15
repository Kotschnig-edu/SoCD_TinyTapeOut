"""Command line interface of the golden model.

Subcommands:

* ``params``: print the central parameter set
* ``budget``: SRAM schedule per frame and flip-flop budget
* ``run``: simulate with given or random inputs, write a trace and PNGs
* ``export``: write test vectors for the RTL into ``vectors/``
"""

import argparse
import hashlib
from collections.abc import Sequence
from pathlib import Path

from achtung import __version__, params

GOLDEN_DIR = Path(__file__).resolve().parents[2]

# Names printed by the ``params`` subcommand, in display order.
_PARAM_NAMES: tuple[str, ...] = (
    "FIELD_W",
    "FIELD_H",
    "CELL_PX",
    "CELL_BITS",
    "FRAC_BITS",
    "ANGLE_BITS",
    "MAX_PLAYERS",
    "CLK_HZ",
    "SCK_DIV",
    "SCK_HZ",
    "SRAM_BYTES",
    "SPEED_Q",
    "TURN_STEP",
    "HOLE_INTERVAL_MIN",
    "HOLE_INTERVAL_MASK",
    "HOLE_LEN",
    "HOLE_COLLIDES",
    "CONNECTIVITY",
    "MARGIN",
    "MIN_START_DIST",
    "CLEAR_FRAMES",
    "ROUND_OVER_FRAMES",
    "X_INT_BITS",
    "Y_INT_BITS",
    "X_FP_BITS",
    "Y_FP_BITS",
    "HOLE_CNT_BITS",
    "ANGLE_STEPS",
    "FIELD_CELLS",
    "FIELD_BYTES",
    "LINE_BYTES",
    "SRAM_ADDR_BITS",
)


def _int_auto(text: str) -> int:
    """Integer argument that accepts decimal and 0x-prefixed hex."""
    return int(text, 0)


def build_parser() -> argparse.ArgumentParser:
    """Create the top-level argument parser."""
    parser = argparse.ArgumentParser(
        prog="achtung",
        description="Golden model of 'Achtung, die Kurve!' for Tiny Tapeout.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.add_parser("params", help="print the central parameter set")

    p_budget = sub.add_parser("budget", help="print the SRAM schedule and flip-flop budget")
    p_budget.add_argument(
        "--players", type=int, default=params.MAX_PLAYERS, help="number of players"
    )

    p_run = sub.add_parser("run", help="simulate and write a trace")
    p_run.add_argument("--players", type=int, default=2, help="number of players (1..4)")
    p_run.add_argument(
        "--frames", type=int, default=None, help="frames to simulate (default: 600 or file length)"
    )
    p_run.add_argument(
        "--seed", type=_int_auto, default=params.LFSR_DEFAULT_SEED, help="LFSR seed (non-zero)"
    )
    p_run.add_argument(
        "--inputs", default="random", help="'random', 'none' or a stimulus file (hex per line)"
    )
    p_run.add_argument(
        "--trace", type=Path, default=Path("out/trace.jsonl"), help="trace output file"
    )
    p_run.add_argument(
        "--png-every", type=int, default=0, help="save a PNG every K frames (0 = never)"
    )
    p_run.add_argument("--stimulus-out", type=Path, default=None, help="save the used stimulus")

    p_play = sub.add_parser("play", help="play in a pygame window (extra 'viewer')")
    p_play.add_argument("--players", type=int, default=2, help="number of players (1..4)")
    p_play.add_argument(
        "--seed", type=_int_auto, default=params.LFSR_DEFAULT_SEED, help="LFSR seed (non-zero)"
    )
    p_play.add_argument("--scale", type=int, default=2, help="window zoom 1..4 (2 = 1280x960)")

    p_export = sub.add_parser("export", help="write test vectors for the RTL")
    p_export.add_argument(
        "--out", type=Path, default=GOLDEN_DIR.joinpath("vectors"), help="output folder"
    )
    p_export.add_argument("--no-png", action="store_true", help="skip PNG pictures")
    return parser


def format_params() -> str:
    """Return the parameter set as aligned ``NAME = value`` lines."""
    width = max(len(name) for name in _PARAM_NAMES)
    lines = [f"{name.ljust(width)} = {getattr(params, name)!r}" for name in _PARAM_NAMES]
    return "\n".join(lines)


def _cmd_run(args: argparse.Namespace) -> int:
    from achtung.game import Event, EventKind, GameState
    from achtung.stimulus import constant_inputs, random_inputs, read_hex, write_hex
    from achtung.trace import FrameHook, png_hook, simulate, trace_text, write_trace

    if args.inputs == "random":
        inputs = random_inputs(args.frames or 600, args.players, args.seed)
    elif args.inputs == "none":
        inputs = constant_inputs(args.frames or 600)
    else:
        inputs = read_hex(Path(args.inputs))
        if args.frames is not None:
            if args.frames > len(inputs):
                print(f"error: {args.inputs} has only {len(inputs)} frames")
                return 2
            inputs = inputs[: args.frames]

    counts = {kind: 0 for kind in EventKind}
    png: FrameHook | None = (
        png_hook(args.trace.parent, args.png_every) if args.png_every > 0 else None
    )

    def hook(state: GameState, events: list[Event]) -> None:
        for e in events:
            counts[e.kind] += 1
        if png is not None:
            png(state, events)

    lines = simulate(args.players, inputs, args.seed, hook=hook)
    write_trace(args.trace, lines)
    if args.stimulus_out is not None:
        write_hex(args.stimulus_out, inputs)
    digest = hashlib.sha256(trace_text(lines).encode("utf-8")).hexdigest()
    print(
        f"frames: {len(lines)}  rounds: {counts[EventKind.ROUND_START]}  "
        f"deaths: {counts[EventKind.DEATH]}"
    )
    print(f"trace:  {args.trace}  sha256 {digest}")
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    from achtung.export import export_all

    png = not args.no_png
    if png:
        try:
            import PIL  # noqa: F401
        except ImportError:
            print("Pillow not installed: exporting without PNGs")
            png = False
    written = export_all(args.out, png=png)
    print(f"wrote {len(written)} files to {args.out}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "params":
        print(format_params())
        return 0
    if args.command == "budget":
        from achtung.budget import format_budget

        print(format_budget(n_players=args.players), end="")
        return 0
    if args.command == "run":
        return _cmd_run(args)
    if args.command == "export":
        return _cmd_export(args)
    if args.command == "play":
        from achtung.play import run

        try:
            run(n_players=args.players, seed=args.seed, scale=args.scale)
        except ModuleNotFoundError:
            print('pygame missing: pip install -e ".[viewer]"')
            return 2
        return 0
    parser.print_help()
    return 0
