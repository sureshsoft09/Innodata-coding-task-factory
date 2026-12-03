#!/usr/bin/env bash
# Baseline check for pallets/click at a release tag, inside a clean Python container (run on the VM).
# Usage: bash baseline_click.sh [tag]   (default 8.5.1)
set -uo pipefail
TAG="${1:-8.5.1}"
docker run --rm python:3.12-slim bash -c "
  set -e
  apt-get update -qq >/dev/null && apt-get install -y -qq git >/dev/null
  git clone -q https://github.com/pallets/click /click && cd /click && git -c advice.detachedHead=false checkout -q $TAG
  echo COMMIT=\$(git rev-parse HEAD)
  echo LICENSE=\$(head -1 LICENSE* 2>/dev/null)
  pip install -q -e . pytest 2>&1 | tail -1
  if [ -f requirements/tests.txt ]; then pip install -q -r requirements/tests.txt 2>&1 | tail -1; fi
  python -c 'import sys, click; print(\"PYTHON=\", sys.version.split()[0], \"CLICK=\", click.__version__ if hasattr(click, \"__version__\") else \"?\")'
  echo '== test layout'; ls tests | head -40; echo TEST_FILES=\$(ls tests/test_*.py | wc -l)
  echo '== pytest'
  python -m pytest -q -p no:cacheprovider 2>&1 | tail -6
"
