from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

TEMPLATE_DIR = Path(__file__).resolve().parents[1]
SENTINEL_TOKEN = "ghp_SENTINELTOKEN0000000000000000000000"

SHIM_BODY = """
import json, os, sys

with open(os.environ["PODMAN_SHIM_LOG"], "a") as log:
    log.write(json.dumps({"argv": sys.argv[1:], "stdin": sys.stdin.read()}) + "\\n")
"""


def flag_values(argv: Iterable[str], *flags: str) -> tuple[str, ...]:
    argv = tuple(argv)
    spaced = tuple(value for flag, value in zip(argv, argv[1:]) if flag in flags)
    joined = tuple(arg.split("=", 1)[1] for arg in argv if any(arg.startswith(f"{flag}=") for flag in flags))
    return spaced + joined


def without_flag(argv: tuple[str, ...], flag: str) -> tuple[str, ...]:
    kept: list[str] = []
    skip_next = False
    for arg in argv:
        if skip_next:
            skip_next = False
        elif arg == flag:
            skip_next = True
        elif not arg.startswith(f"{flag}="):
            kept.append(arg)
    return tuple(kept)


@dataclass(frozen=True)
class Call:
    argv: tuple[str, ...]
    stdin: str

    @property
    def connection(self) -> str | None:
        return next(iter(flag_values(self.argv, "--connection")), None)

    @property
    def args(self) -> tuple[str, ...]:
        return without_flag(self.argv, "--connection")

    @property
    def is_machine(self) -> bool:
        return self.args[:1] == ("machine",)

    def values(self, *flags: str) -> tuple[str, ...]:
        return flag_values(self.args, *flags)

    @property
    def env(self) -> dict[str, str]:
        return dict(pair.split("=", 1) for pair in self.values("-e", "--env") if "=" in pair)


@dataclass(frozen=True)
class MakeResult:
    returncode: int
    stdout: str
    stderr: str
    calls: tuple[Call, ...]


@dataclass(frozen=True)
class Stack:
    name: str
    calls: tuple[Call, ...]
    dev: Call
    proxy: Call

    @property
    def machine(self) -> str:
        return machine_name(self.name)

    @property
    def internal_network(self) -> str:
        return f"{self.name}-internal"


def machine_name(project_name: str) -> str:
    return f"{project_name}-sandbox"


def install_podman_shim(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    shim = directory / "podman"
    shim.write_text(f"#!{sys.executable}\n{SHIM_BODY}")
    shim.chmod(0o755)
    return directory


def read_calls(log: Path) -> tuple[Call, ...]:
    if not log.exists():
        return ()
    records = map(json.loads, log.read_text().splitlines())
    return tuple(Call(argv=tuple(r["argv"]), stdin=r["stdin"]) for r in records)


def run_make(
    project: Path,
    target: str,
    *,
    shim_dir: Path,
    log: Path,
    token: str | None = SENTINEL_TOKEN,
    extra_env: Mapping[str, str] | None = None,
) -> MakeResult:
    inherited = {k: v for k, v in os.environ.items() if k not in {"GITHUB_TOKEN", "GH_TOKEN"}}
    env = {
        **inherited,
        "PATH": f"{shim_dir}{os.pathsep}{inherited['PATH']}",
        "PODMAN_SHIM_LOG": str(log),
        **({"GITHUB_TOKEN": token} if token else {}),
        **(extra_env or {}),
    }
    done = subprocess.run(
        ["make", "-C", str(project), target],
        env=env,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
    )
    return MakeResult(done.returncode, done.stdout, done.stderr, read_calls(log))


def calls_with(calls: Iterable[Call], *verb: str) -> tuple[Call, ...]:
    return tuple(c for c in calls if c.args[: len(verb)] == verb)


def single_run_named(calls: Iterable[Call], name: str) -> Call:
    matches = tuple(c for c in calls_with(calls, "run") if name in c.values("--name"))
    assert len(matches) == 1, f"expected exactly one `podman run --name {name}`, found {len(matches)}"
    return matches[0]


def text_files(root: Path) -> dict[Path, str]:
    return {p: p.read_text(errors="ignore") for p in root.rglob("*") if p.is_file()}


def filter_patterns(project: Path) -> tuple[str, ...]:
    lines = (project / "proxy" / "filter").read_text().splitlines()
    return tuple(line.strip() for line in lines if line.strip() and not line.strip().startswith("#"))


def host_allowed(host: str, patterns: Iterable[str]) -> bool:
    return any(re.search(pattern, host) for pattern in patterns)
