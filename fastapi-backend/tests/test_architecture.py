"""Runs the import-linter contracts from pyproject.toml, so `pytest` alone catches a broken boundary
(for example todos importing shopping). `uv run lint-imports` shows the details."""

from pathlib import Path

from importlinter.cli import EXIT_STATUS_SUCCESS, lint_imports

PYPROJECT = Path(__file__).parent.parent / "pyproject.toml"


def test_module_boundaries_hold() -> None:
    assert lint_imports(config_filename=str(PYPROJECT), no_cache=True) == EXIT_STATUS_SUCCESS
