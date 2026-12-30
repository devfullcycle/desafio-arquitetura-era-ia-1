#!/bin/sh
# Roda a suíte de caracterização contra a aplicação no compose, pela borda.
# Pré-requisito: docker compose up -d --build --wait
# Argumentos extras vão para o pytest, ex.: ./tests/characterization/run.sh -k extraction
set -eu

dir=$(cd "$(dirname "$0")" && pwd)

exec docker run --rm \
  --add-host host.docker.internal:host-gateway \
  -e HELPDESK_URL="${HELPDESK_URL:-http://host.docker.internal:8000}" \
  -e FAKE_URL="${FAKE_URL:-http://host.docker.internal:8090}" \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$dir:/suite:ro" -w /suite \
  python:3.12-slim \
  sh -c 'pip install -q --disable-pip-version-check --root-user-action=ignore -r requirements.txt && exec pytest -v -p no:cacheprovider "$@"' pytest "$@"
