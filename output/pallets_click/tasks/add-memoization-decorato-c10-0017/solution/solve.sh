#!/usr/bin/env bash
# Reference solution (oracle) for add-memoization-decorato-c10-0017: applies patch.diff to the base commit.
set -euo pipefail
REPO_DIR="${REPO_DIR:-/app}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cd "$REPO_DIR"
if [ -d "$REPO_DIR/.git" ] && [ -s "$SCRIPT_DIR/patch.diff" ]; then
  git apply --whitespace=nowarn "$SCRIPT_DIR/patch.diff"
elif [ -d "$SCRIPT_DIR/files" ]; then
  cp -r "$SCRIPT_DIR/files/." "$REPO_DIR/"
else
  echo "No solution patch or files found in $SCRIPT_DIR" >&2
  exit 1
fi
