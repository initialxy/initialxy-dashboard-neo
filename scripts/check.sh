#!/usr/bin/env bash
# Full Python static gate (NFR-8): ruff format check + ruff lint + mypy --strict.
# CI-able as a single command; the pre-commit hook runs the auto-fix half.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

if [ -x .venv/bin/ruff ]; then
  PATH=".venv/bin:$PATH"
fi

ruff format --check .
ruff check .
mypy --strict
echo "check.sh: all Python gates green."