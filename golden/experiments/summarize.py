"""Aggregate ``out/sweep.csv`` into Markdown tables for ``docs/playability.md``.

Every number printed here is a sum or ratio of columns of ``sweep.csv``
(integer arithmetic, one decimal via tenths).

Usage::

    python experiments/summarize.py [out/sweep.csv]
"""

import csv
import sys
from collections.abc import Callable, Iterable
from pathlib import Path

GOLDEN_DIR = Path(__file__).resolve().parent.parent

Row = dict[str, str]


def load(path: Path) -> list[Row]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def tenths(num: int, den: int) -> str:
    """``num / den`` with one decimal, integers only."""
    if den == 0:
        return "-"
    v = (num * 10 + (den >> 1)) // den
    return f"{v // 10}.{v % 10}"


def per_mille(num: int, den: int) -> str:
    """``1000 * num / den`` with one decimal."""
    return tenths(num * 1000, den)


def isum(rows: Iterable[Row], col: str) -> int:
    return sum(int(r[col]) for r in rows)


def group(rows: list[Row], keys: tuple[str, ...]) -> dict[tuple[str, ...], list[Row]]:
    out: dict[tuple[str, ...], list[Row]] = {}
    for r in rows:
        out.setdefault(tuple(r[k] for k in keys), []).append(r)
    return out


def round_frames(rows: list[Row]) -> tuple[int, int]:
    """Total frames and rounds (mean_round_frames_x10 * rounds / 10 per row)."""
    frames = sum(int(r["mean_round_frames_x10"]) * int(r["rounds"]) for r in rows) // 10
    return frames, isum(rows, "rounds")


def table(
    title: str,
    rows: list[Row],
    keys: tuple[str, ...],
    columns: list[tuple[str, Callable[[list[Row]], str]]],
) -> str:
    head = [*keys, *(c[0] for c in columns)]
    lines = [f"### {title}", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for key, rs in sorted(group(rows, keys).items(), key=lambda kv: kv[0]):
        cells = [*key, *(fn(rs) for _, fn in columns)]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def mean_len(rs: list[Row]) -> str:
    frames, rounds = round_frames(rs)
    return tenths(frames, rounds)


def deaths_share(cause: str) -> Callable[[list[Row]], str]:
    def fn(rs: list[Row]) -> str:
        total = isum(rs, "deaths_wall") + isum(rs, "deaths_self") + isum(rs, "deaths_other")
        return tenths(100 * isum(rs, f"deaths_{cause}"), total) + " %"

    return fn


def tunnels_rate(rs: list[Row]) -> str:
    frames, _ = round_frames(rs)
    return per_mille(isum(rs, "tunnels"), frames)


def unfair(rs: list[Row]) -> str:
    return f"{isum(rs, 'unfair_self')} / {isum(rs, 'deaths_self')}"


def first(col: str) -> Callable[[list[Row]], str]:
    return lambda rs: rs[0][col]


def radius(rs: list[Row]) -> str:
    v = int(rs[0]["radius_x10"])
    return f"{v // 10}.{v % 10}"


def summarize(rows: list[Row]) -> str:
    avoid = [r for r in rows if r["bot"] == "avoid"]
    rnd = [r for r in rows if r["bot"] == "random"]
    parts = [
        table(
            "A: Rundendauer und Todesursachen je Bot",
            rows,
            ("bot",),
            [
                ("Runden", lambda rs: str(isum(rs, "rounds"))),
                ("gekappt", lambda rs: str(isum(rs, "capped"))),
                ("Ø Frames/Runde", mean_len),
                ("Wand", deaths_share("wall")),
                ("Selbst", deaths_share("self")),
                ("Fremd", deaths_share("other")),
            ],
        ),
        table(
            "B: Durchrutschen (avoid-Bot) je Feld und Konnektivität",
            avoid,
            ("field", "connectivity"),
            [
                ("Frames", lambda rs: str(round_frames(rs)[0])),
                ("Tunnel", lambda rs: str(isum(rs, "tunnels"))),
                ("Tunnel/1000 Frames", tunnels_rate),
                ("Ø Frames/Runde", mean_len),
            ],
        ),
        table(
            "C: Kurvenradius und unfaire Selbstkollisionen (beide Bots)",
            rows,
            ("field", "angle_bits", "turn_step", "speed_px"),
            [
                ("Frames/Kreis", first("circle_frames")),
                ("Radius [Zellen]", radius),
                ("unfair/Selbst", unfair),
                ("Ø Frames/Runde", mean_len),
            ],
        ),
        table(
            "D: Winkelauflösung (avoid-Bot, Kreis in 64 Frames)",
            [r for r in avoid if r["circle_frames"] == "64"],
            ("field", "angle_bits", "turn_step"),
            [
                ("Ø Frames/Runde", mean_len),
                ("Selbst", deaths_share("self")),
                ("Tunnel/1000 Frames", tunnels_rate),
            ],
        ),
        table(
            "E: Geschwindigkeit (random-Bot)",
            rnd,
            ("field", "speed_px"),
            [
                ("Ø Frames/Runde", mean_len),
                ("Wand", deaths_share("wall")),
                ("Selbst", deaths_share("self")),
            ],
        ),
    ]
    return "\n".join(parts)


def main(argv: list[str]) -> int:
    path = Path(argv[1]) if len(argv) > 1 else GOLDEN_DIR / "out" / "sweep.csv"
    print(summarize(load(path)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
