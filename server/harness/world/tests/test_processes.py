from __future__ import annotations

import os
import stat
import tempfile

import pytest

from pathlib import Path
from typing_extensions import TYPE_CHECKING

from harness.world.processes import portal_environment_ensure

if TYPE_CHECKING:
    from collections.abc import Generator


PORTAL_LOCK_SOURCE = 'version = 1\n'

UV_FAKE_PYTHON_SOURCE = """mkdir -p "$UV_PROJECT_ENVIRONMENT/bin"
touch "$UV_PROJECT_ENVIRONMENT/bin/python"
"""

UV_FAKE_SOURCE = """#!/bin/sh
printf '%s\\n' "$UV_PROJECT_ENVIRONMENT" "$@" > "$0.arguments"
"""


@pytest.fixture
def directory() -> Generator[Path]:
    with tempfile.TemporaryDirectory() as name:
        yield Path(name)


@pytest.fixture
def portal_directory(directory: Path) -> Path:
    assert directory.is_dir()

    portal = directory / 'portal'

    portal.mkdir()
    (portal / 'uv.lock').write_text(PORTAL_LOCK_SOURCE)

    return portal


def _uv_fake_install(
    directory: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    python_left: bool,
) -> Path:
    assert directory.is_absolute()
    assert not directory.exists()

    program = directory / 'uv'
    source = UV_FAKE_SOURCE + UV_FAKE_PYTHON_SOURCE if python_left else UV_FAKE_SOURCE

    directory.mkdir()
    program.write_text(source)
    program.chmod(program.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv('PATH', f'{directory}{os.pathsep}{os.environ["PATH"]}')

    return directory / 'uv.arguments'


def test_portal_environment_ensure_refuses_an_environment_left_without_python(
    monkeypatch: pytest.MonkeyPatch,
    portal_directory: Path,
) -> None:
    assert (portal_directory / 'uv.lock').is_file()

    directory = portal_directory.parent
    arguments = _uv_fake_install(directory / 'bin', monkeypatch, python_left=False)

    with pytest.raises(RuntimeError, match='uv sync left no python'):
        portal_environment_ensure(
            environment_directory=directory / 'portal-venv',
            log_path=directory / 'uv.log',
            portal_directory=portal_directory,
        )

    assert arguments.is_file()


def test_portal_environment_ensure_synchronizes_an_environment_that_already_exists(
    monkeypatch: pytest.MonkeyPatch,
    portal_directory: Path,
) -> None:
    assert (portal_directory / 'uv.lock').is_file()

    directory = portal_directory.parent
    arguments = _uv_fake_install(directory / 'bin', monkeypatch, python_left=True)
    environment_directory = directory / 'portal-venv'
    python = environment_directory / 'bin' / 'python'

    python.parent.mkdir(parents=True)
    python.touch()

    found = portal_environment_ensure(
        environment_directory=environment_directory,
        log_path=directory / 'uv.log',
        portal_directory=portal_directory,
    )

    environment_named, subcommand, *options = arguments.read_text().splitlines()
    project = options[options.index('--project') + 1]

    assert found == python
    assert environment_named == str(environment_directory)
    assert subcommand == 'sync'
    assert project == str(portal_directory)
    assert '--frozen' in options
