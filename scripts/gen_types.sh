#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
backend/.venv/bin/python -c "import json, sys; sys.path.insert(0, 'backend'); from app.main import create_app; app = create_app(); print(json.dumps(app.openapi()))" > frontend/openapi.json
cd frontend
if [ -f openapi.json ]; then
  npx openapi-typescript openapi.json -o src/api/schema.d.ts;
  rm -f openapi.json;
fi
echo "Generated frontend/src/api/schema.d.ts"

