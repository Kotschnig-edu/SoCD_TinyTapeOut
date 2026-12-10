"""Tests for the command line skeleton."""

import subprocess
import sys

import pytest

from achtung import __version__
from achtung.cli import main


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "achtung", *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_version_via_module() -> None:
    result = _run("--version")
    assert result.returncode == 0
    assert result.stdout.strip() == f"achtung {__version__}"


def test_help_via_module() -> None:
    result = _run("--help")
    assert result.returncode == 0
    assert "usage: achtung" in result.stdout


def test_no_arguments_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "usage: achtung" in capsys.readouterr().out


def test_params_subcommand(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["params"]) == 0
    out = capsys.readouterr().out
    assert "FIELD_W" in out
    assert "= 160" in out


def test_unknown_option_fails() -> None:
    result = _run("--does-not-exist")
    assert result.returncode != 0
