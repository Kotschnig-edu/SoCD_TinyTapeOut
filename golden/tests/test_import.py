"""Import smoke tests."""

import importlib


def test_package_imports() -> None:
    pkg = importlib.import_module("achtung")
    assert isinstance(pkg.__version__, str)
    assert pkg.__version__.count(".") == 2


def test_core_modules_import() -> None:
    for name in ("achtung.params", "achtung.cli"):
        importlib.import_module(name)
