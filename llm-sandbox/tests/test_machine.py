from __future__ import annotations

import pytest

from tests.support import calls_with
from tests.support import machine_name
from tests.support import text_files

ALL_TARGETS = ["machine-up", "up", "shell", "claude", "status", "proxy-log", "nuke"]
MACHINE_VERBS_NAMING_A_MACHINE = {"init", "start", "stop", "rm", "ssh", "inspect"}


def test_machine_is_created_with_no_host_mounts_so_home_is_invisible_to_the_vm(bake, make):
    project = bake(cpus="2", memory_mb="4096", disk_gb="20")

    init = calls_with(make(project, "machine-up").calls, "machine", "init")

    assert len(init) == 1
    assert init[0].values("--volume", "-v") == ("",)


def test_machine_is_not_rootful(project, make):
    init = calls_with(make(project, "machine-up").calls, "machine", "init")[0]

    assert "--rootful" not in init.args


def test_machine_resources_come_from_the_cookiecutter_variables(bake, make):
    project = bake(cpus="2", memory_mb="4096", disk_gb="20")

    init = calls_with(make(project, "machine-up").calls, "machine", "init")[0]

    assert (init.values("--cpus"), init.values("-m", "--memory"), init.values("--disk-size")) == (
        ("2",),
        ("4096",),
        ("20",),
    )


def test_machine_is_named_after_the_project_never_the_default(project, make):
    init = calls_with(make(project, "machine-up").calls, "machine", "init")[0]

    assert machine_name(project.name) in init.args
    assert "podman-machine-default" not in init.args


@pytest.mark.parametrize("target", ALL_TARGETS)
def test_every_podman_call_is_aimed_at_the_dedicated_machine_not_the_users_default(project, make, target):
    result = make(project, target)
    machine = machine_name(project.name)

    assert result.returncode == 0, result.stderr
    assert result.calls, f"`make {target}` made no podman calls"
    stray = [
        c.argv
        for c in result.calls
        if (c.is_machine and c.args[1] in MACHINE_VERBS_NAMING_A_MACHINE and machine not in c.args[2:])
        or (not c.is_machine and c.connection != machine)
    ]
    assert stray == []


def test_nuke_touches_only_the_dedicated_machine_so_it_cannot_delete_the_users_other_machines(project, make):
    result = make(project, "nuke")
    machine = machine_name(project.name)

    assert result.returncode == 0, result.stderr
    assert all(c.is_machine and c.args[1] in {"stop", "rm"} and machine in c.args for c in result.calls)
    removals = calls_with(result.calls, "machine", "rm")
    assert len(removals) == 1
    assert {"-f", "--force"} & set(removals[0].args)


def test_machine_name_has_one_home_in_the_generated_project(project):
    literal = machine_name(project.name)

    occurrences = sum(text.count(literal) for text in text_files(project).values())

    assert occurrences == 1


@pytest.mark.parametrize("target", ["up", "shell", "claude"])
def test_targets_that_need_the_vm_create_and_start_it_first_so_a_fresh_checkout_just_works(project, make, target):
    calls = make(project, target).calls
    machine = machine_name(project.name)

    first_container_call = next(i for i, c in enumerate(calls) if not c.is_machine)
    init = [i for i, c in enumerate(calls) if c.args[:2] == ("machine", "init") and machine in c.args]
    start = [i for i, c in enumerate(calls) if c.args[:2] == ("machine", "start") and machine in c.args]
    assert init and start
    assert max(init[0], start[0]) < first_container_call


def test_without_a_token_nothing_is_created_not_even_the_vm(project, make):
    result = make(project, "up", token=None)

    assert result.returncode != 0
    assert result.calls == ()
