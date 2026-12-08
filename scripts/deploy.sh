#!/usr/bin/env sh
# Deploy or update the stack on the droplet. GitHub Actions runs this over SSH (.github/workflows/deploy.yml);
# you can also run it by hand from /opt/landchain on the server:
#   API_IMAGE=ghcr.io/<org>/landchain-backend:<tag> ./scripts/deploy.sh --pull   # image built by CI (normal path)
#   ./scripts/deploy.sh                                                           # build here (needs ≥ 2 GB RAM)
# Steps (Doc 2, CI/CD table): image → migrate + collectstatic → restart → health check.
set -eu
cd "$(dirname "$0")/.."

[ -f .env ] || { echo "No .env here. cp .env.production.example .env and fill it in." >&2; exit 1; }
# DEPLOY_COMPOSE in .env picks the stack: docker-compose.prod.yml (default, full Celery stack on Sepolia) or
# docker-compose.demo.yml (small droplet: Ganache, inline tasks, indexer loop).
stack=$(sed -n 's/^DEPLOY_COMPOSE=//p' .env | tail -1)
COMPOSE="docker compose -f ${stack:-docker-compose.prod.yml}"

if [ "${1:-}" = "--pull" ]; then
  # Remember which image is live, so a later manual `docker compose up` (or a reboot) uses the same one.
  if [ -n "${API_IMAGE:-}" ]; then
    if grep -q '^API_IMAGE=' .env; then sed -i "s|^API_IMAGE=.*|API_IMAGE=$API_IMAGE|" .env
    else printf '\nAPI_IMAGE=%s\n' "$API_IMAGE" >> .env; fi
  fi
  $COMPOSE pull --quiet migrate
  UP_FLAGS="--no-build"
else
  $COMPOSE build migrate
  UP_FLAGS=""
fi

# `up` runs the one-shot migrate service first; api, workers and Caddy wait for it to succeed.
# shellcheck disable=SC2086
$COMPOSE up -d --remove-orphans $UP_FLAGS

# Health check through Caddy on this machine, so it works before DNS / Cloudflare point here.
domain=$(sed -n 's/^API_DOMAIN=//p' .env | tail -1)
echo "Waiting for https://$domain/api/v1/health (via local Caddy) ..."
for _ in $(seq 1 45); do
  if body=$(curl -fsSk --resolve "$domain:443:127.0.0.1" "https://$domain/api/v1/health" 2>/dev/null); then
    echo "$body"
    docker image prune -f >/dev/null   # the disk is small: drop superseded images
    echo "Deployed."
    exit 0
  fi
  sleep 4
done
echo "Health check failed. Recent logs:" >&2
$COMPOSE ps -a >&2
$COMPOSE logs --tail 40 migrate api caddy >&2
exit 1
