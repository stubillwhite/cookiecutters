# {{cookiecutter.project_name}} sandbox

A disposable environment for letting an LLM work on `{{cookiecutter.repo_url}}` without being able to harm the host.

## How it is isolated

| Layer | What it prevents |
|---|---|
| Dedicated podman machine (`<project>-sandbox`) created with no host volume mounts | Your home directory is not visible to the VM, so `rm -rf /*` can only destroy the VM |
| Rootless, non-root container with all capabilities dropped and resource limits | Privilege escalation and runaway processes |
| Dev container on an `--internal` network | No direct route to the internet |
| Proxy container with a deny-by-default host allowlist | Traffic is limited to the hosts in `proxy/filter` |
| Repo cloned inside the container; token supplied as a podman secret | Nothing from the host is mounted and the token never lands in an image or file |

## Usage

Create a fine-grained GitHub token scoped to the single repository, with contents and pull request write access.

```
export GITHUB_TOKEN=...
make machine-up   # create and start the VM (first run downloads an image)
make shell        # build, start and open a shell in the dev container
make status
make nuke         # destroy the VM and everything in it
```

Work leaves the sandbox with `git push` to a branch from inside the container.

## Agents
{% set agents = cookiecutter.agents.split(',') | map('trim') | select | list %}
{% if agents %}

Installed at pinned versions: {{ agents | join(', ') }}. Each agent's API and login hosts are added to the allowlist automatically.

Log in once from inside the container. The login is kept in a named volume, so it survives `make up` and is destroyed by `make nuke`.

| Agent | Log in with |
|---|---|
| `claude-code` | `claude`, then open the printed URL in your host browser and paste the code back |
| `copilot` | `copilot`, then `/login` |
| `codex` | `codex login --device-auth` |
{% if 'claude-code' in agents %}

`make claude` starts Claude Code with permission prompts skipped. That is safe only because the sandbox is the boundary, so do not run the same flag on your own machine.
{% endif %}

If an agent cannot connect or log in, run `make proxy-log` to see which hosts were blocked, and add legitimate ones to `allowed_hosts`.
{% else %}

No agents were selected. Install your own from `make shell`, or regenerate with `agents=claude-code,copilot,codex`.
{% endif %}

## Changing the allowlist

Add your LLM provider's API host to `allowed_hosts` when generating the project, or edit `proxy/filter` (one anchored, dot-escaped regex per line) and run `make up`.

The allowlist limits where traffic can go. It cannot stop an agent sending data to a host you allow, so keep the token's scope minimal.
{% if cookiecutter.include_zscaler == 'yes' %}

## Zscaler

`make up` copies `$(SSL_CERT_FILE)` (default `/etc/ssl/cert.pem`) into `certs/` and installs it in both images.
{% endif %}
