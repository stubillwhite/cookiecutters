from __future__ import annotations

import re

import pytest

from tests.support import calls_with

FORBIDDEN_FLAGS = ["--privileged", "--cap-add", "--device", "--pid", "--ipc", "--uts", "--userns"]
FORBIDDEN_SECURITY_OPTS = ["unconfined", "label=disable", "label:disable"]
LOOPBACK = {"localhost", "127.0.0.1", "::1"}
SECRETISH = re.compile(r"token|secret|password|credential|api_?key", re.IGNORECASE)


def containers(stack):
    return {"dev": stack.dev, "proxy": stack.proxy}


def last_user(containerfile: str) -> str | None:
    users = re.findall(r"^USER\s+(\S+)", containerfile, re.MULTILINE)
    return users[-1] if users else None


@pytest.mark.parametrize("which", ["dev", "proxy"])
def test_containers_drop_all_capabilities_and_cannot_regain_privileges(stack, which):
    call = containers(stack)[which]

    assert [v.upper() for v in call.values("--cap-drop")] == ["ALL"]
    assert any(v.startswith("no-new-privileges") for v in call.values("--security-opt"))


@pytest.mark.parametrize("which", ["dev", "proxy"])
def test_containers_have_no_escape_hatches_to_the_vm_or_host(stack, which):
    call = containers(stack)[which]

    assert [f for f in FORBIDDEN_FLAGS if any(a == f or a.startswith(f"{f}=") for a in call.args)] == []
    assert [o for o in call.values("--security-opt") if o in FORBIDDEN_SECURITY_OPTS] == []
    assert "host" not in call.values("--network", "--net")


def test_dev_container_is_resource_limited_so_a_fork_bomb_cannot_starve_the_vm(stack):
    dev = stack.dev

    assert dev.values("--pids-limit") and int(dev.values("--pids-limit")[0]) > 0
    assert dev.values("-m", "--memory")


def test_no_container_or_build_uses_a_host_bind_mount(stack):
    mounting = calls_with(stack.calls, "run") + calls_with(stack.calls, "create")
    builds = calls_with(stack.calls, "build")

    def bind_sources(call):
        volumes = [v.split(":", 1)[0] for v in call.values("-v", "--volume")]
        mounts = [m for m in call.values("--mount") if re.search(r"(^|,)(type=)?bind(,|$)", m)]
        return [v for v in volumes if v == "" or v[0] in "/.~"] + mounts

    assert mounting and [c.argv for c in mounting + builds if bind_sources(c)] == []


def test_dev_container_is_attached_only_to_the_internal_network_so_it_has_no_route_out(stack):
    assert stack.dev.values("--network", "--net") == (stack.internal_network,)


def test_internal_network_is_created_with_the_internal_flag(stack):
    creations = calls_with(stack.calls, "network", "create")

    internal = [c for c in creations if stack.internal_network in c.args]
    assert len(internal) == 1
    assert "--internal" in internal[0].args


def test_proxy_bridges_the_internal_network_and_an_outside_network(stack):
    networks = [n.split(":", 1)[0] for n in stack.proxy.values("--network", "--net")]

    assert stack.internal_network in networks
    assert len(set(networks)) >= 2


def test_dev_container_finds_the_proxy_by_static_address_because_the_internal_network_has_no_dns(stack):
    proxy_ip = next(
        n.split("ip=", 1)[1] for n in stack.proxy.values("--network", "--net") if n.startswith(stack.internal_network)
    )

    assert f"{stack.name}-proxy:{proxy_ip}" in stack.dev.values("--add-host")


def test_internal_network_has_dns_disabled_so_it_cannot_be_used_to_resolve_or_tunnel_names(stack):
    creation = next(c for c in calls_with(stack.calls, "network", "create") if stack.internal_network in c.args)

    assert "--disable-dns" in creation.args


def test_dev_container_sends_http_traffic_through_the_proxy(project, stack):
    port = re.search(r"^Port\s+(\d+)", (project / "proxy" / "tinyproxy.conf").read_text(), re.MULTILINE).group(1)
    env = {k.upper(): v for k, v in stack.dev.env.items()}

    assert env["HTTPS_PROXY"] == env["HTTP_PROXY"] == f"http://{stack.name}-proxy:{port}"


def test_no_proxy_is_not_widened_beyond_loopback(stack):
    env = {k.upper(): v for k, v in stack.dev.env.items()}

    assert set(filter(None, env.get("NO_PROXY", "").split(","))) <= LOOPBACK


def test_repo_and_git_identity_reach_the_container_from_the_cookiecutter_variables(bake, make):
    project = bake(
        repo_url="https://github.com/acme/widgets",
        repo_branch="develop",
        git_user_name="Ada Lovelace",
        git_user_email="ada@example.org",
    )
    dev = next(c for c in calls_with(make(project, "up").calls, "run") if f"{project.name}-dev" in c.values("--name"))

    assert dev.env["REPO_URL"] == "https://github.com/acme/widgets"
    assert dev.env["REPO_BRANCH"] == "develop"
    assert "Ada Lovelace" in dev.env.values()
    assert "ada@example.org" in dev.env.values()


def test_dev_image_runs_as_non_root_and_has_no_sudo(project):
    containerfile = (project / "Containerfile").read_text()

    assert last_user(containerfile) not in {None, "root", "0"}
    assert not re.search(r"\bsudo\b|NOPASSWD", containerfile, re.IGNORECASE)


@pytest.mark.parametrize("path", ["Containerfile", "proxy/Containerfile"])
def test_images_never_bake_secrets_via_env_or_arg(project, path):
    lines = (project / path).read_text().splitlines()

    assert [line for line in lines if re.match(r"\s*(ENV|ARG)\b", line) and SECRETISH.search(line)] == []
