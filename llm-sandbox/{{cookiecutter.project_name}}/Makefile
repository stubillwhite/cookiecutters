{% set agents = cookiecutter.agents.split(',') | map('trim') | select | list %}
# Constants
# ==============================================================================

COLOR_BLUE=\033[0;34m
COLOR_NONE=\033[0m

PROJECT_NAME={{cookiecutter.project_name}}
MACHINE={{cookiecutter.project_name}}-sandbox
PODMAN=podman --connection $(MACHINE)

INTERNAL_NETWORK=$(PROJECT_NAME)-internal
INTERNAL_SUBNET=10.250.0.0/24
PROXY_IP=10.250.0.2
EGRESS_NETWORK=podman
DEV=$(PROJECT_NAME)-dev
PROXY=$(PROJECT_NAME)-proxy
DEV_IMAGE=localhost/$(DEV):latest
PROXY_IMAGE=localhost/$(PROXY):latest
PROXY_PORT=8888
SECRET=$(PROJECT_NAME)-github-token

REPO_URL={{cookiecutter.repo_url}}
REPO_BRANCH={{cookiecutter.repo_branch}}
GIT_USER_NAME={{cookiecutter.git_user_name}}
GIT_USER_EMAIL={{cookiecutter.git_user_email}}

{% if cookiecutter.include_zscaler == 'yes' %}
# Proxy certificates
SSL_CERT_FILE ?= /etc/ssl/cert.pem

{% endif %}
# Targets
# ==============================================================================

# Help
# ======================================

help:
	@grep -E '^[0-9a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| sort \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "$(COLOR_BLUE)%s|$(COLOR_NONE)%s\n", $$1, $$2}' \
		| column -t -s '|'

# Sandbox
# ======================================

.PHONY: machine-up
machine-up: ## Create (if needed) and start the dedicated VM, which has no host mounts
	@podman machine list --format '{% raw %}{{.Name}}{% endraw %}' | grep -qx '$(MACHINE)' \
		|| podman machine init $(MACHINE) --volume "" \
			--cpus {{cookiecutter.cpus}} --memory {{cookiecutter.memory_mb}} --disk-size {{cookiecutter.disk_gb}}
	@test "$$(podman machine inspect --format '{% raw %}{{.State}}{% endraw %}' $(MACHINE))" = running \
		|| podman machine start $(MACHINE)
{% if cookiecutter.include_zscaler == 'yes' %}
	@podman machine ssh $(MACHINE) 'sudo tee /etc/pki/ca-trust/source/anchors/extra-ca.crt >/dev/null && sudo update-ca-trust' \
		< "$(SSL_CERT_FILE)"
{% endif %}

.PHONY: require-token
require-token:
	@test -n "$$GITHUB_TOKEN" || { \
		echo 'GITHUB_TOKEN must be set to a fine-grained token scoped to the one repository' >&2; exit 1; }

{% if cookiecutter.include_zscaler == 'yes' %}
.PHONY: certs
certs:
	@mkdir -p certs
	@cp "$(SSL_CERT_FILE)" certs/ca-bundle.pem

{% endif %}
.PHONY: up
up: require-token machine-up{% if cookiecutter.include_zscaler == 'yes' %} certs{% endif %} ## Create the VM if needed, build the images and start the proxy and dev containers
	@echo 'Building images'
	@$(PODMAN) build -t $(PROXY_IMAGE) -f proxy/Containerfile .
	@$(PODMAN) build -t $(DEV_IMAGE) -f Containerfile .
	@echo 'Starting containers'
	@$(PODMAN) network ls --format '{% raw %}{{.Name}}{% endraw %}' | grep -qx '$(INTERNAL_NETWORK)' \
		|| $(PODMAN) network create --internal --disable-dns --subnet $(INTERNAL_SUBNET) $(INTERNAL_NETWORK)
	@printf '%s' "$$GITHUB_TOKEN" | $(PODMAN) secret create --replace $(SECRET) -
	@$(PODMAN) rm -f --ignore $(DEV) $(PROXY)
	@$(PODMAN) run -d --name $(PROXY) \
		--network $(INTERNAL_NETWORK):ip=$(PROXY_IP) --network $(EGRESS_NETWORK) \
		--cap-drop=ALL --security-opt no-new-privileges \
		--pids-limit 256 --memory 256m \
		$(PROXY_IMAGE)
	@$(PODMAN) run -d --name $(DEV) \
		--network $(INTERNAL_NETWORK) --add-host $(PROXY):$(PROXY_IP) \
		--cap-drop=ALL --security-opt no-new-privileges \
		--pids-limit 1024 --memory {{ (cookiecutter.memory_mb | int * 3 // 4) }}m \
		--secret $(SECRET),type=env,target=GITHUB_TOKEN \
		-v $(PROJECT_NAME)-home:/home/dev:U \
		-e 'REPO_URL=$(REPO_URL)' -e 'REPO_BRANCH=$(REPO_BRANCH)' \
		-e 'GIT_AUTHOR_NAME=$(GIT_USER_NAME)' -e 'GIT_COMMITTER_NAME=$(GIT_USER_NAME)' \
		-e 'GIT_AUTHOR_EMAIL=$(GIT_USER_EMAIL)' -e 'GIT_COMMITTER_EMAIL=$(GIT_USER_EMAIL)' \
		-e 'HTTP_PROXY=http://$(PROXY):$(PROXY_PORT)' -e 'HTTPS_PROXY=http://$(PROXY):$(PROXY_PORT)' \
		-e 'http_proxy=http://$(PROXY):$(PROXY_PORT)' -e 'https_proxy=http://$(PROXY):$(PROXY_PORT)' \
		-e 'NO_PROXY=localhost,127.0.0.1,::1' -e 'no_proxy=localhost,127.0.0.1,::1' \
		$(DEV_IMAGE)

.PHONY: shell
shell: up ## Open a shell in the dev container
	@$(PODMAN) exec -it $(DEV) bash

{% if 'claude-code' in agents %}
.PHONY: claude
claude: up ## Run Claude Code in the dev container with permission prompts skipped (the sandbox is the boundary)
	@$(PODMAN) exec -it -w /home/dev/work/repo $(DEV) claude --dangerously-skip-permissions

{% endif %}
.PHONY: status
status: ## Show the VM and the containers inside it
	@podman machine list
	@$(PODMAN) ps --all --filter name=$(PROJECT_NAME)-

.PHONY: proxy-log
proxy-log: ## Show hosts the proxy has blocked (add legitimate ones to allowed_hosts)
	@$(PODMAN) logs $(PROXY) 2>&1 | grep -i 'filtered domain' || true

.PHONY: nuke
nuke: ## Destroy the VM and everything in it
	@echo 'Destroying $(MACHINE)'
	@podman machine rm -f $(MACHINE)
