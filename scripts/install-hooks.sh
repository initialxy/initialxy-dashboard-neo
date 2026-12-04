#!/usr/bin/env bash
# One-time per clone: point git at the versioned hooks in .githooks/.
# The pre-commit hook auto-formats, lints and typechecks staged code (NFR-8).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
git config core.hooksPath .githooks
echo "core.hooksPath set to .githooks — pre-commit will format, lint & typecheck."