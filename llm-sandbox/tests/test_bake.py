from __future__ import annotations

import pytest
from cookiecutter.exceptions import FailedHookException

from tests.support import text_files

UNSAFE_INPUTS = [
    ("project_name", "My Project"),
    ("project_name", "UPPER"),
    ("project_name", "a;rm -rf ~"),
    ("project_name", "$(id)"),
    ("project_name", "-leading-dash"),
    ("repo_url", "http://github.com/o/r"),
    ("repo_url", "https://evil.com/o/r"),
    ("repo_url", "https://github.com/o/r; rm -rf ~"),
    ("repo_url", "git@github.com:o/r.git"),
    ("repo_branch", "main; id"),
    ("repo_branch", "--upload-pack=x"),
    ("allowed_hosts", "good.com,bad host"),
    ("allowed_hosts", "a.com;b.org"),
    ("allowed_hosts", "*.example.com"),
    ("git_user_name", "x$(id)"),
    ("git_user_name", "it's"),
    ("git_user_email", "a b@c.io"),
    ("cpus", "four"),
    ("memory_mb", "8g; id"),
    ("include_zscaler", "maybe"),
    ("agents", "not-an-agent"),
    ("agents", "claude-code,rm -rf ~"),
    ("claude_code_version", "latest"),
    ("copilot_version", "1.0"),
    ("codex_version", "$(id)"),
]


@pytest.mark.parametrize("include_zscaler", ["no", "yes"])
def test_template_bakes_with_no_unrendered_jinja(bake, include_zscaler):
    project = bake(include_zscaler=include_zscaler)

    unrendered = [p.name for p, text in text_files(project).items() if "{%" in text or "cookiecutter." in text]

    assert unrendered == []


@pytest.mark.parametrize(("variable", "value"), UNSAFE_INPUTS)
def test_unsafe_input_is_rejected_because_it_reaches_shell_commands_and_the_machine_name(bake, capfd, variable, value):
    with pytest.raises(FailedHookException):
        bake(**{variable: value})

    assert f"Invalid value for: {variable}" in capfd.readouterr().err


def test_ordinary_github_inputs_are_accepted(bake):
    project = bake(repo_url="https://github.com/some-org/some.repo.git", repo_branch="feature/x-1.2")

    assert project.is_dir()
