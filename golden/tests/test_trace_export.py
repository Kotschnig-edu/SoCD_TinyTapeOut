"""Tests for trace, stimulus, replay and the vector export."""

import hashlib
import importlib.util
import itertools
import json
from pathlib import Path

import pytest

from achtung import params
from achtung.cli import main
from achtung.export import SCENARIOS, export_all, params_json, params_vh, scenario_by_name
from achtung.lut import rom_hex
from achtung.stimulus import (
    format_hex,
    parse_hex,
    random_inputs,
    read_hex,
    weave_inputs,
)
from achtung.trace import PLAYER_KEYS, TRACE_KEYS, read_trace, simulate, trace_text

GOLDEN_DIR = Path(__file__).resolve().parent.parent
VECTORS = GOLDEN_DIR / "vectors"
HAVE_PIL = importlib.util.find_spec("PIL") is not None


def _sha(lines: list[str]) -> str:
    return hashlib.sha256(trace_text(lines).encode()).hexdigest()


def test_same_seed_same_trace_hash() -> None:
    inputs = random_inputs(400, 3, seed=7)
    a = simulate(3, inputs, seed=0x4242)
    b = simulate(3, inputs, seed=0x4242)
    c = simulate(3, inputs, seed=0x4243)
    assert _sha(a) == _sha(b)
    assert _sha(a) != _sha(c)


def test_trace_line_format() -> None:
    lines = simulate(2, [0] * 10)
    rec = json.loads(lines[0])
    assert tuple(rec) == TRACE_KEYS
    assert tuple(rec["players"][0]) == PLAYER_KEYS
    assert rec["frame"] == 0
    assert " " not in lines[0]
    assert json.loads(lines[-1])["frame"] == 9


def test_stimulus_round_trip() -> None:
    values = random_inputs(200, 4, seed=1)
    assert parse_hex(format_hex(values)) == values
    assert parse_hex("// comment\n# other\n\n0a\nFF\n") == [0x0A, 0xFF]
    with pytest.raises(ValueError):
        format_hex([256])
    assert random_inputs(50, 2, 9) == random_inputs(50, 2, 9)
    assert any(random_inputs(500, 4, 9))
    assert all(v < 16 for v in random_inputs(500, 2, 9))  # only bits of players 0 and 1
    assert all(v & ~0b11 == 0 for v in weave_inputs(300, 1))


def test_params_files() -> None:
    data = json.loads(params_json())
    assert data["FIELD_W"] == params.FIELD_W
    assert data["HOLE_COLLIDES"] is params.HOLE_COLLIDES
    assert "DEFAULT_CONFIG" not in data
    vh = params_vh()
    assert "localparam FIELD_W = 160;" in vh
    assert f"localparam FRAC_BITS = {params.FRAC_BITS};" in vh
    assert "localparam HOLE_COLLIDES = 0;" in vh


def test_rom_hex_matches_generator() -> None:
    spec = importlib.util.spec_from_file_location("gen_lut", GOLDEN_DIR / "tools" / "gen_lut.py")
    assert spec is not None and spec.loader is not None
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    assert gen.render_hex(params.ANGLE_BITS) == rom_hex()


def _tree(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_export_is_reproducible(tmp_path: Path) -> None:
    export_all(tmp_path / "a", png=HAVE_PIL)
    export_all(tmp_path / "b", png=HAVE_PIL)
    a, b = _tree(tmp_path / "a"), _tree(tmp_path / "b")
    assert a == b
    assert "params.vh" in a
    for sc in SCENARIOS:
        assert f"{sc.name}/trace.jsonl" in a
        assert f"{sc.name}/stimulus.hex" in a


@pytest.mark.parametrize("name", [sc.name for sc in SCENARIOS])
def test_committed_vectors_replay(name: str) -> None:
    """Load an exported trace and replay it from its stimulus."""
    folder = VECTORS / name
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    inputs = read_hex(folder / meta["stimulus"])
    assert len(inputs) == meta["frames"]
    replay = simulate(meta["players"], inputs, meta["seed"])
    recorded = (folder / meta["trace"]).read_text(encoding="utf-8")
    assert trace_text(replay) == recorded, "vectors are stale: run python -m achtung export"
    assert scenario_by_name(name).inputs() == inputs


def test_committed_shared_files_current() -> None:
    assert (VECTORS / "params.json").read_text(encoding="utf-8") == params_json()
    assert (VECTORS / "params.vh").read_text(encoding="utf-8") == params_vh()
    assert (VECTORS / "sincos.hex").read_text(encoding="utf-8") == rom_hex()


def test_scenarios_show_their_feature() -> None:
    crash = read_trace(VECTORS / "straight_crash" / "trace.jsonl")
    assert any(
        a["players"][i]["alive"] and not b["players"][i]["alive"]
        for a, b in itertools.pairwise(crash)
        for i in range(2)
    )
    holes = read_trace(VECTORS / "holes" / "trace.jsonl")
    starts = sum(
        1
        for a, b in itertools.pairwise(holes)
        if b["players"][0]["hole_state"] and not a["players"][0]["hole_state"]
    )
    assert starts >= 3


def test_readme_describes_every_field() -> None:
    text = (VECTORS / "README.md").read_text(encoding="utf-8")
    for key in (*TRACE_KEYS, *PLAYER_KEYS):
        assert f"`{key}`" in text or f"`players[].{key}`" in text, key
    meta = json.loads((VECTORS / "holes" / "meta.json").read_text(encoding="utf-8"))
    for key in meta:
        assert f"`{key}`" in text, key
    for sc in SCENARIOS:
        assert f"`{sc.name}`" in text


def test_cli_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    trace = tmp_path / "t.jsonl"
    stim = tmp_path / "s.hex"
    assert main(["run", "--players", "2", "--frames", "120", "--seed", "0x99",
                 "--trace", str(trace), "--stimulus-out", str(stim)]) == 0  # fmt: skip
    first = trace.read_bytes()
    assert len(read_trace(trace)) == 120
    # Replaying the saved stimulus from a file gives the same trace.
    trace2 = tmp_path / "t2.jsonl"
    assert main(["run", "--players", "2", "--seed", "0x99", "--inputs", str(stim),
                 "--trace", str(trace2)]) == 0  # fmt: skip
    assert trace2.read_bytes() == first
    assert "sha256" in capsys.readouterr().out
