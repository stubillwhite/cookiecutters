from __future__ import annotations

import json
import re

import pytest

from tests.support import TEMPLATE_DIR
from tests.support import calls_with
from tests.support import filter_patterns
from tests.support import host_allowed

DEFAULTS = json.loads((TEMPLATE_DIR / "cookiecutter.json").read_text())
AGENTS = DEFAULTS["_agents"]
SEMVER = re.compile(r"\d+\.\d+\.\d+")


def pinned(agent: str) -> str:
    return DEFAULTS[AGENTS[agent]["version_var"]]


def containerfile(project) -> str:
    return (project / "Containerfile").read_text()


def test_registry_is_a_closed_vocabulary_of_pinned_agents():
    assert set(AGENTS) == {"claude-code", "copilot", "codex"}
    for name, entry in AGENTS.items():
        assert {"package", "version_var", "hosts"} <= set(entry), name
        assert SEMVER.fullmatch(pinned(name)), f"{name} must be pinned to an exact version"


@pytest.mark.parametrize("agent", sorted(AGENTS))
def test_agent_is_installed_at_its_pinned_version_and_others_are_not(bake, agent):
    text = containerfile(bake(agents=agent))

    assert f"{AGENTS[agent]['package']}@{pinned(agent)}" in text
    assert [a for a in AGENTS if a != agent and AGENTS[a]["package"] in text] == []


@pytest.mark.parametrize("agent", sorted(AGENTS))
def test_agent_hosts_are_allowed_only_when_the_agent_is_selected(bake, agent):
    patterns = filter_patterns(bake(agents=agent))
    own = set(AGENTS[agent]["hosts"])
    others = (
        {h for a in AGENTS if a != agent for h in AGENTS[a]["hosts"]} - own - set(DEFAULTS["allowed_hosts"].split(","))
    )

    assert all(host_allowed(h, patterns) for h in own)
    assert not any(host_allowed(h, patterns) for h in others)


def test_agent_version_can_be_overridden_per_project(bake):
    text = containerfile(bake(agents="claude-code", claude_code_version="9.9.9"))

    assert f"{AGENTS['claude-code']['package']}@9.9.9" in text


def test_allowlist_merges_custom_and_agent_hosts_without_duplicates(bake):
    project = bake(allowed_hosts="github.com,example.org", agents="claude-code,copilot")
    patterns = filter_patterns(project)

    assert host_allowed("example.org", patterns)
    assert host_allowed("api.anthropic.com", patterns)
    assert len(patterns) == len(set(patterns))


def test_no_agents_means_no_node_no_agent_hosts_and_no_launch_target(bake):
    project = bake(agents="")
    text = containerfile(project)

    assert "npm" not in text and "node" not in text.lower()
    assert not host_allowed("api.anthropic.com", filter_patterns(project))
    assert not re.search(r"^claude:", (project / "Makefile").read_text(), re.MULTILINE)


def test_agents_get_node_22_and_node_http_is_routed_through_the_proxy_because_fetch_ignores_proxy_env(bake):
    text = containerfile(bake(agents="codex"))

    assert "node:22" in text
    assert "NODE_USE_ENV_PROXY=1" in text


def test_claude_code_is_told_not_to_phone_home_to_hosts_outside_the_allowlist(bake):
    assert "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1" in containerfile(bake(agents="claude-code"))


def test_claude_target_runs_claude_with_permission_prompts_skipped_inside_the_dev_container(bake, make):
    project = bake(agents="claude-code")

    result = make(project, "claude")

    execs = calls_with(result.calls, "exec")
    assert result.returncode == 0, result.stderr
    assert len(execs) == 1
    assert {"-it", "claude", "--dangerously-skip-permissions", f"{project.name}-dev"} <= set(execs[0].args)


def test_claude_target_is_not_generated_when_claude_code_is_not_selected(bake):
    project = bake(agents="copilot,codex")

    assert not re.search(r"^claude:", (project / "Makefile").read_text(), re.MULTILINE)


def test_login_state_and_repo_survive_up_because_home_is_a_named_volume_owned_by_the_container_user(stack):
    mounts = [v.split(":") for v in stack.dev.values("-v", "--volume")]

    home = [m for m in mounts if m[:2] == [f"{stack.name}-home", "/home/dev"]]
    assert len(home) == 1
    assert "U" in "".join(home[0][2:]).split(",")


def test_proxy_log_target_reads_the_proxy_container_logs_to_find_blocked_hosts(project, make):
    result = make(project, "proxy-log")

    logs = calls_with(result.calls, "logs")
    assert result.returncode == 0, result.stderr
    assert len(logs) == 1 and f"{project.name}-proxy" in logs[0].args


def test_image_creates_no_directories_under_the_home_volume_because_copy_up_makes_them_root_owned(project):
    workdirs = re.findall(r"^WORKDIR\s+(\S+)", containerfile(project), re.MULTILINE)

    assert workdirs and workdirs[-1] == "/home/dev"
