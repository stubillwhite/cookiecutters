import json
import re
import sys

CONTEXT = json.loads({{cookiecutter | tojson | tojson}})

HOST = r"[a-z0-9]([a-z0-9.-]*[a-z0-9])?"
SEMVER = r"\d+\.\d+\.\d+"

RULES = {
    "project_name": r"[a-z][a-z0-9-]{0,30}",
    "repo_url": r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",
    "repo_branch": r"[A-Za-z0-9_][A-Za-z0-9._/-]*",
    "git_user_name": r"[\w .,-]+",
    "git_user_email": r"[\w.+-]+@[\w.-]+",
    "cpus": r"[1-9][0-9]*",
    "memory_mb": r"[1-9][0-9]*",
    "disk_gb": r"[1-9][0-9]*",
    "include_zscaler": r"yes|no",
}


def invalid_fields(context: dict) -> list[str]:
    bad_scalars = [k for k, rule in RULES.items() if not re.fullmatch(rule, context[k])]
    hosts = [h.strip() for h in context["allowed_hosts"].split(",") if h.strip()]
    bad_hosts = ["allowed_hosts"] if not all(re.fullmatch(HOST, h) for h in hosts) else []
    agents = [a.strip() for a in context["agents"].split(",") if a.strip()]
    bad_agents = ["agents"] if not all(a in context["_agents"] for a in agents) else []
    version_vars = [entry["version_var"] for entry in context["_agents"].values()]
    bad_versions = [v for v in version_vars if not re.fullmatch(SEMVER, context[v])]
    return bad_scalars + bad_hosts + bad_agents + bad_versions


bad = invalid_fields(CONTEXT)
if bad:
    sys.stderr.write(f"Invalid value for: {', '.join(bad)} (these end up in shell commands, so they are restricted)\n")
    sys.exit(1)
