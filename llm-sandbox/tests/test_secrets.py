from __future__ import annotations

import re

from tests.support import SENTINEL_TOKEN
from tests.support import calls_with
from tests.support import text_files

TOKEN_SHAPES = re.compile(r"ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|gho_[A-Za-z0-9]{20,}")


def test_token_is_handed_to_podman_as_a_secret_and_never_appears_in_any_argv(project, make):
    result = make(project, "up")

    assert result.returncode == 0, result.stderr
    assert calls_with(result.calls, "secret", "create")
    leaked = [c.argv for c in result.calls if any(SENTINEL_TOKEN in arg for arg in c.argv)]
    assert leaked == []


def test_dev_container_receives_the_token_through_a_secret_flag(project, make):
    result = make(project, "up")

    runs = [c for c in calls_with(result.calls, "run") if f"{project.name}-dev" in c.values("--name")]
    assert len(runs) == 1 and runs[0].values("--secret")


def test_running_make_writes_the_token_to_no_file_in_the_project(project, make):
    make(project, "up")

    assert [p for p, text in text_files(project).items() if SENTINEL_TOKEN in text] == []


def test_generated_project_contains_nothing_shaped_like_a_token(project):
    assert [p for p, text in text_files(project).items() if TOKEN_SHAPES.search(text)] == []


def test_up_fails_loudly_without_a_token_and_starts_nothing(project, make):
    result = make(project, "up", token=None)

    assert result.returncode != 0
    assert "GITHUB_TOKEN" in result.stderr + result.stdout
    assert calls_with(result.calls, "run") == ()
