#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
docker compose run --detach --rm --no-deps --name clausework-complaint-rehearsal \
  --publish 127.0.0.1:8081:8000 --volume "$PWD/demo/complaint-rule:/fixture:ro" \
  --env AZURE_OPENAI_API_KEY= --env AZURE_OPENAI_EMBEDDING_DEPLOYMENT= --env LANGWATCH_API_KEY= \
  --env PYTHONPATH=/app app uvicorn rehearsal:app --app-dir /fixture --host 0.0.0.0 --port 8000
