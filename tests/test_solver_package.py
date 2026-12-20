"""Find the solver program of the installed femorax package."""

from pathlib import Path
import sys
import types

import pytest

from femora.io.run_model import _executable
from femora.runtime import RuntimeSetupError


def _package(monkeypatch, executable):
    """Install a stand-in femorax package whose executable() is the given function."""
    package = types.ModuleType("femorax")
    package.executable = executable
    monkeypatch.setitem(sys.modules, "femorax", package)


def _program(folder: Path, name: str = "femorax") -> Path:
    program = folder / name
    program.write_text("#!/bin/sh\n")
    program.chmod(0o755)
    return program


@pytest.mark.skipif(sys.platform == "win32", reason="no femorax package for Windows")
def test_the_installed_package_provides_the_program(monkeypatch, tmp_path):
    program = _program(tmp_path)
    _package(monkeypatch, lambda: str(program))
    monkeypatch.delenv("FEMORA_FEMORAX", raising=False)
    assert _executable() == program


@pytest.mark.skipif(sys.platform == "win32", reason="no femorax package for Windows")
def test_the_override_comes_before_the_package(monkeypatch, tmp_path):
    (tmp_path / "package").mkdir()
    (tmp_path / "override").mkdir()
    program = _program(tmp_path / "package")
    override = _program(tmp_path / "override")
    _package(monkeypatch, lambda: str(program))
    monkeypatch.setenv("FEMORA_FEMORAX", str(override))
    assert _executable() == override.resolve()


@pytest.mark.skipif(sys.platform == "win32", reason="no femorax package for Windows")
def test_a_package_without_its_program_is_passed_over(monkeypatch, tmp_path):
    def missing():
        raise FileNotFoundError(tmp_path / "femorax")

    _package(monkeypatch, missing)
    monkeypatch.delenv("FEMORA_FEMORAX", raising=False)
    try:
        found = _executable()
    except RuntimeSetupError:
        return
    assert tmp_path not in found.parents
