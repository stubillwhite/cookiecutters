from __future__ import annotations

import itertools
from collections.abc import Callable
from pathlib import Path

import pytest
from cookiecutter.main import cookiecutter

from tests.support import SENTINEL_TOKEN
from tests.support import TEMPLATE_DIR
from tests.support import MakeResult
from tests.support import Stack
from tests.support import install_podman_shim
from tests.support import run_make
from tests.support import single_run_named


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--run-integration", action="store_true", help="run tests that create a real podman machine")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--run-integration"):
        return
    skip = pytest.mark.skip(reason="INTEGRATION TESTS NOT RUN: pass --run-integration (creates a real podman machine)")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def bake(tmp_path: Path) -> Callable[..., Path]:
    counter = itertools.count()

    def _bake(**context: str) -> Path:
        output = tmp_path / f"bake-{next(counter)}"
        generated = cookiecutter(str(TEMPLATE_DIR), no_input=True, extra_context=context, output_dir=str(output))
        return Path(generated)

    return _bake


@pytest.fixture
def project(bake: Callable[..., Path]) -> Path:
    return bake()


@pytest.fixture
def make(tmp_path: Path) -> Callable[..., MakeResult]:
    shim_dir = install_podman_shim(tmp_path / "shim")
    counter = itertools.count()

    def _make(
        project: Path, target: str, *, token: str | None = SENTINEL_TOKEN, extra_env: dict[str, str] | None = None
    ) -> MakeResult:
        log = tmp_path / f"podman-{next(counter)}.jsonl"
        return run_make(project, target, shim_dir=shim_dir, log=log, token=token, extra_env=extra_env)

    return _make


@pytest.fixture
def stack(project: Path, make: Callable[..., MakeResult]) -> Stack:
    result = make(project, "up")
    assert result.returncode == 0, result.stderr
    return Stack(
        name=project.name,
        calls=result.calls,
        dev=single_run_named(result.calls, f"{project.name}-dev"),
        proxy=single_run_named(result.calls, f"{project.name}-proxy"),
    )
