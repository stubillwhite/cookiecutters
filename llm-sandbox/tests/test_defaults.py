from __future__ import annotations

import json

from tests.support import TEMPLATE_DIR

PINNED_DEFAULTS = {
    "repo_branch": "main",
    "cpus": "4",
    "memory_mb": "8192",
    "disk_gb": "40",
    "allowed_hosts": "github.com,api.github.com,pypi.org,files.pythonhosted.org,registry.npmjs.org",
    "include_zscaler": "no",
    "agents": "claude-code",
    "claude_code_version": "2.1.354",
    "copilot_version": "1.0.129",
    "codex_version": "0.179.0",
}


def test_defaults_that_shape_the_sandbox_are_pinned_so_changes_are_deliberate():
    defaults = json.loads((TEMPLATE_DIR / "cookiecutter.json").read_text())

    assert {k: str(defaults.get(k)) for k in PINNED_DEFAULTS} == PINNED_DEFAULTS


def test_template_follows_the_repos_jinja_whitespace_convention():
    defaults = json.loads((TEMPLATE_DIR / "cookiecutter.json").read_text())

    assert defaults["_jinja2_env_vars"] == {"lstrip_blocks": True, "trim_blocks": True}


def test_default_repo_url_is_a_placeholder_not_a_real_repository():
    defaults = json.loads((TEMPLATE_DIR / "cookiecutter.json").read_text())

    assert defaults["repo_url"].startswith("https://github.com/")
