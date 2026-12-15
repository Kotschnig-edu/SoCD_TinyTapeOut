"""The frozen specification (docs/golden_model_spec.md) must match params.py."""

import re
from pathlib import Path

from achtung import params
from achtung.budget import ff_budget
from achtung.lut_data import SIN_QUARTER

REPO = Path(__file__).resolve().parents[2]
SPEC = REPO / "docs" / "golden_model_spec.md"
ROW = re.compile(r"^\| `([A-Z][A-Z0-9_]*)` \| ([^|]+?) \|")


def _section(text: str, heading: str) -> str:
    start = text.index(heading)
    end = text.find("\n## ", start + 1)
    return text[start : end if end >= 0 else len(text)]


def _spec_params() -> dict[str, str]:
    section = _section(SPEC.read_text(encoding="utf-8"), "## 1. Finale Parameter")
    return {m.group(1): m.group(2) for line in section.splitlines() if (m := ROW.match(line))}


def test_spec_parameters_match_params_py() -> None:
    table = _spec_params()
    assert len(table) >= 30
    for name, value in table.items():
        assert hasattr(params, name), f"{name} is not in params.py"
        assert value == str(getattr(params, name)), (
            f"{name}: spec {value} != {getattr(params, name)}"
        )


def test_spec_lists_all_tunables() -> None:
    table = _spec_params()
    for field in params.GameConfig.__dataclass_fields__:
        name = field.upper()
        assert name in table, f"tunable {name} missing in the spec"


def test_spec_budget_and_lut() -> None:
    text = SPEC.read_text(encoding="utf-8")
    assert f"**{sum(ff_budget().values())}**" in text
    rom = ",".join(str(v) for v in SIN_QUARTER[params.ANGLE_BITS])
    assert rom in text


def test_spec_lists_unverified_items() -> None:
    open_questions = _section(SPEC.read_text(encoding="utf-8"), "## 8.")
    for name in ("SRAM_OPCODE_", "SQI_ADDR_SCK", "SQI_DUMMY_SCK", "TT_FF_PER_TILE"):
        assert name in open_questions
    assert "SRAM_CTRL_FF_ESTIMATE" in open_questions
