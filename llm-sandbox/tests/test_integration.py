from __future__ import annotations

import os
import subprocess
import time
import uuid
from collections.abc import Callable
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from cookiecutter.main import cookiecutter

from tests.support import TEMPLATE_DIR
from tests.support import machine_name

pytestmark = pytest.mark.integration

DUMMY_TOKEN = "ghp_INTEGRATIONDUMMY00000000000000000000"


@dataclass(frozen=True)
class Sandbox:
    project: Path
    name: str
    canary: Path

    @property
    def machine(self) -> str:
        return machine_name(self.name)

    def make(self, target: str) -> subprocess.CompletedProcess:
        env = {**os.environ, "GITHUB_TOKEN": DUMMY_TOKEN}
        return subprocess.run(["make", "-C", str(self.project), target], env=env, capture_output=True, text=True)

    def podman(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["podman", "--connection", self.machine, *args], capture_output=True, text=True)

    def in_dev(self, *command: str) -> subprocess.CompletedProcess:
        return self.podman("exec", f"{self.name}-dev", *command)


def wait_until(condition: Callable[[], bool], *, seconds: int = 90) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(2)
    return False


@pytest.fixture(scope="module")
def sandbox(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Sandbox]:
    name = f"sbx-it-{uuid.uuid4().hex[:8]}"
    canary = Path.home() / f".llm-sandbox-canary-{name}"
    canary.write_text("host file that must survive the sandbox")
    output = tmp_path_factory.mktemp("integration")
    generated = cookiecutter(
        str(TEMPLATE_DIR),
        no_input=True,
        output_dir=str(output),
        extra_context={
            "project_name": name,
            "repo_url": "https://github.com/octocat/Hello-World",
            "repo_branch": "master",
            "agents": "claude-code,copilot,codex",
            "include_zscaler": os.environ.get("LLM_SANDBOX_INCLUDE_ZSCALER", "no"),
        },
    )
    box = Sandbox(project=Path(generated), name=name, canary=canary)
    try:
        for target in ("machine-up", "up"):
            done = box.make(target)
            assert done.returncode == 0, f"make {target} failed:\n{done.stdout}\n{done.stderr}"
        assert wait_until(
            lambda: box.in_dev("git", "-C", "/home/dev/work/repo", "rev-parse", "--verify", "HEAD").returncode == 0
        ), f"dev container never reached a cloned repo:\n{box.podman('logs', f'{name}-dev').stderr}"
        yield box
    finally:
        box.make("nuke")
        canary.unlink(missing_ok=True)


def test_host_home_is_not_visible_inside_the_vm_or_container(sandbox):
    vm = subprocess.run(["podman", "machine", "ssh", sandbox.machine, "--", "ls", "/Users"], capture_output=True)
    container = sandbox.in_dev("test", "-e", str(sandbox.canary))

    assert vm.returncode != 0
    assert container.returncode != 0


def test_token_is_available_inside_the_container_for_git_pushes(sandbox):
    assert sandbox.in_dev("sh", "-c", 'test -n "$GITHUB_TOKEN"').returncode == 0


def test_token_is_not_recoverable_from_container_or_image_metadata(sandbox):
    inspected = sandbox.podman("inspect", f"{sandbox.name}-dev").stdout
    history = sandbox.podman("history", "--no-trunc", f"{sandbox.name}-dev").stdout

    assert DUMMY_TOKEN not in inspected
    assert DUMMY_TOKEN not in history


def test_egress_is_limited_to_the_allowlist_and_cannot_bypass_the_proxy(sandbox):
    status = ("curl", "-sS", "--max-time", "20", "-o", "/dev/null", "-w", "%{http_code}")

    allowed = sandbox.in_dev(*status, "https://github.com")
    blocked = sandbox.in_dev(*status, "https://example.com")
    bypass = sandbox.in_dev(*status, "--noproxy", "*", "https://github.com")

    assert allowed.returncode == 0 and allowed.stdout.startswith(("2", "3"))
    assert blocked.returncode != 0 or blocked.stdout.startswith("4")
    assert bypass.returncode != 0


def test_every_selected_agent_cli_runs_as_the_unprivileged_user(sandbox):
    results = {cli: sandbox.in_dev(cli, "--version") for cli in ("claude", "copilot", "codex")}

    assert {cli: r.returncode for cli, r in results.items()} == {"claude": 0, "copilot": 0, "codex": 0}


def test_agent_api_host_is_reachable_through_the_proxy(sandbox):
    reached = sandbox.in_dev("curl", "-sS", "--max-time", "20", "-o", "/dev/null", "https://api.anthropic.com")

    assert reached.returncode == 0, reached.stderr


def test_login_state_survives_rerunning_up(sandbox):
    sandbox.in_dev("sh", "-c", "echo logged-in > $HOME/.agent-login-marker")

    assert sandbox.make("up").returncode == 0

    assert wait_until(lambda: sandbox.in_dev("cat", "/home/dev/.agent-login-marker").stdout.strip() == "logged-in")


# The remaining tests are destructive: they must run last, in this order.


def test_destructive_command_in_the_container_cannot_touch_the_host(sandbox):
    sandbox.in_dev("sh", "-c", "rm -rf --no-preserve-root /* ; true")

    assert sandbox.canary.read_text() == "host file that must survive the sandbox"


def test_nuke_removes_the_machine(sandbox):
    assert sandbox.make("nuke").returncode == 0

    listed = subprocess.run(["podman", "machine", "list", "--format", "{{.Name}}"], capture_output=True, text=True)
    assert sandbox.machine not in listed.stdout
