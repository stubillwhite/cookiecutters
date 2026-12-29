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

## Changing the allowlist

Add your LLM provider's API host to `allowed_hosts` when generating the project, or edit `proxy/filter` (one anchored, dot-escaped regex per line) and run `make up`.

The allowlist limits where traffic can go. It cannot stop an agent sending data to a host you allow, so keep the token's scope minimal.
{% if cookiecutter.include_zscaler == 'yes' %}

## Zscaler

`make up` copies `$(SSL_CERT_FILE)` (default `/etc/ssl/cert.pem`) into `certs/` and installs it in both images.
{% endif %}
