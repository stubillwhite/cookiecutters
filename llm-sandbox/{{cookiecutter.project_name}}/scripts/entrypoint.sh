#!/bin/sh
set -eu

repo_dir="$HOME/work/repo"

if [ ! -d "$repo_dir/.git" ]; then
    git clone --branch "$REPO_BRANCH" -- "$REPO_URL" "$repo_dir"
fi

exec sleep infinity
