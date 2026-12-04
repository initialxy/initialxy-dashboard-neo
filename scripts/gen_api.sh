#!/usr/bin/env bash
# Regenerate the typed API contract artifacts (TODO 5.3, ARCH §5.1):
# FastAPI schema → openapi-typescript → frontend/src/api/schema.d.ts.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

mkdir -p data
.venv/bin/python scripts/dump_openapi.py > data/openapi.json
(cd frontend && ./node_modules/.bin/openapi-typescript ../data/openapi.json -o src/api/schema.d.ts)
echo "contract regenerated: frontend/src/api/schema.d.ts"