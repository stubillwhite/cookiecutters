from __future__ import annotations

import re

import pytest

from tests.support import filter_patterns
from tests.support import host_allowed

DEFAULT_HOSTS = ["github.com", "api.github.com", "pypi.org", "files.pythonhosted.org", "registry.npmjs.org"]
LOOKALIKES = [
    "github.com.evil.io",
    "evilgithub.com",
    "githubXcom",
    "github.com@evil.io",
    "xapi.github.com",
    "example.org",
]


def conf(project) -> str:
    return (project / "proxy" / "tinyproxy.conf").read_text()


def test_proxy_denies_by_default_and_only_tunnels_https(project):
    text = conf(project)

    assert re.search(r"^FilterDefaultDeny\s+Yes\s*$", text, re.MULTILINE)
    assert re.search(r"^FilterType\s+ere\s*$", text, re.MULTILINE)
    assert re.search(r"^Filter\s+\S+", text, re.MULTILINE)
    assert re.findall(r"^ConnectPort\s+(\d+)", text, re.MULTILINE) == ["443"]


@pytest.mark.parametrize("host", DEFAULT_HOSTS)
def test_default_hosts_are_allowed(project, host):
    assert host_allowed(host, filter_patterns(project))


@pytest.mark.parametrize("host", LOOKALIKES)
def test_lookalike_hosts_are_not_allowed_because_unescaped_or_unanchored_patterns_leak(project, host):
    assert not host_allowed(host, filter_patterns(project))


def test_allowed_hosts_variable_replaces_the_allowlist_and_tolerates_whitespace(bake):
    project = bake(allowed_hosts=" api.example.org , other.io ")
    patterns = filter_patterns(project)

    assert host_allowed("api.example.org", patterns)
    assert host_allowed("other.io", patterns)
    assert not host_allowed("github.com", patterns)
    assert not host_allowed("apiXexample.org", patterns)


def test_empty_allowlist_denies_everything(bake):
    project = bake(allowed_hosts="", agents="")

    assert filter_patterns(project) == ()
    assert re.search(r"^FilterDefaultDeny\s+Yes\s*$", conf(project), re.MULTILINE)
