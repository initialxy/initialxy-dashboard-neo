#!/usr/bin/env bash
# Contract drift check (TODO 5.3, NFR-8): regenerate the typed client
# artifacts and fail if they differ from what is committed. Wire into CI.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

committed="$(mktemp)"
cp frontend/src/api/schema.d.ts "$committed"

bash scripts/gen_api.sh

if ! diff -u "$committed" frontend/src/api/schema.d.ts; then
  echo "contract drift: frontend/src/api/schema.d.ts is stale — run scripts/gen_api.sh and commit" >&2
  rm -f "$committed"
  exit 1
fi
rm -f "$committed"
echo "contract check: no drift."