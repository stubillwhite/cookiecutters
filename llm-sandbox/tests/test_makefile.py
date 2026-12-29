from __future__ import annotations

import re

EXPECTED_TARGETS = ["machine-up", "up", "shell", "claude", "status", "proxy-log", "nuke"]


def test_help_lists_every_expected_target(project, make):
    result = make(project, "help")

    assert result.returncode == 0, result.stderr
    assert [t for t in EXPECTED_TARGETS if t not in result.stdout] == []


def test_every_documented_target_appears_in_help(project, make):
    documented = re.findall(r"^([0-9a-zA-Z_-]+):.*?## ", (project / "Makefile").read_text(), re.MULTILINE)

    output = make(project, "help").stdout

    assert documented and [t for t in documented if t not in output] == []
