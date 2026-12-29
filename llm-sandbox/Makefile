# Constants
# ==============================================================================

COLOR_BLUE=\033[0;34m
COLOR_NONE=\033[0m

# Set to yes when the network intercepts TLS (e.g. Zscaler), so the integration VM trusts the host CA bundle
LLM_SANDBOX_INCLUDE_ZSCALER ?= no
export LLM_SANDBOX_INCLUDE_ZSCALER

TEST_FILE=tests

# Targets
# ==============================================================================

# Help
# ======================================

help:
	@grep -E '^[0-9a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| sort \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "$(COLOR_BLUE)%s|$(COLOR_NONE)%s\n", $$1, $$2}' \
		| column -t -s '|'

# Clean
# ======================================

.PHONY: clean
clean: ## Remove test caches
	@echo 'Cleaning caches'
	@rm -rf .pytest_cache

.PHONY: clean-all
clean-all: clean ## Remove caches and the virtual environment
	@echo 'Cleaning dependencies'
	@rm -rf .venv

# Testing
# ======================================

test: ## Run the static tests (no podman needed)
	@echo 'Running static tests'
	@uv run pytest

test-single-file: ## Run one test file or selection (use TEST_FILE=tests/test_agents.py)
	@echo 'Running $(TEST_FILE)'
	@uv run pytest $(TEST_FILE)

test-integration: ## Run the real-VM tests (slow; creates and destroys a podman machine)
	@echo 'Running integration tests with LLM_SANDBOX_INCLUDE_ZSCALER=$(LLM_SANDBOX_INCLUDE_ZSCALER)'
	@uv run pytest tests/test_integration.py --run-integration

# Code quality
# ======================================

check: ## Check formatting
	@echo 'Checking formatting'
	@uv run isort --check tests hooks
	@uv run black --check tests hooks
	@echo

format: ## Format the code
	@echo 'Formatting code'
	@uv run isort tests hooks
	@uv run black tests hooks
	@echo

build: format test check ## Format, run the static tests and check the result
