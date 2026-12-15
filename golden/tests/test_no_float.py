"""Static check: the model core uses integer arithmetic only.

Scans every module in ``src/achtung`` and rejects

* float or complex literals,
* the true division operator ``/`` (also ``/=``),
* calls to ``float(...)``,
* imports of ``random``, ``time``, ``datetime`` (determinism),
* floor division ``//`` and modulo ``%`` outside of analysis-only modules.
"""

import ast
from pathlib import Path

import pytest

SRC_DIR = Path(__file__).resolve().parent.parent / "src" / "achtung"
SOURCES = sorted(SRC_DIR.glob("*.py"))

# Modules that only report figures for humans and never model a hardware datapath.
# They may use // and % (e.g. for ceil division and percentages), never floats.
ANALYSIS_MODULES = frozenset({"budget.py"})

FORBIDDEN_IMPORTS = frozenset({"random", "time", "datetime"})


def _violations(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    allow_intdiv = path.name in ANALYSIS_MODULES
    found: list[str] = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.Constant) and isinstance(node.value, float | complex):
            found.append(f"{path.name}:{line}: float literal {node.value!r}")
        elif isinstance(node, ast.BinOp | ast.AugAssign):
            if isinstance(node.op, ast.Div):
                found.append(f"{path.name}:{line}: true division '/'")
            elif isinstance(node.op, ast.FloorDiv | ast.Mod) and not allow_intdiv:
                found.append(f"{path.name}:{line}: '//' or '%' outside analysis modules")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "float":
                found.append(f"{path.name}:{line}: float() call")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in FORBIDDEN_IMPORTS:
                    found.append(f"{path.name}:{line}: import {alias.name}")
        elif (
            isinstance(node, ast.ImportFrom)
            and node.module
            and node.module.split(".")[0] in FORBIDDEN_IMPORTS
        ):
            found.append(f"{path.name}:{line}: from {node.module} import")
    return found


def test_sources_found() -> None:
    assert any(p.name == "params.py" for p in SOURCES)


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: p.name)
def test_core_is_integer_only(path: Path) -> None:
    assert _violations(path) == []


def test_checker_detects_violations(tmp_path: Path) -> None:
    bad = tmp_path / "bad.py"
    bad.write_text("import random\nx = 1.5\ny = 3 / 2\nz = float(2)\nw = 7 // 2\n")
    assert len(_violations(bad)) == 5
