#!/usr/bin/env bash
#
# Run the E2E suite against the docker-compose stack with one command.
#
# Brings up Postgres + Redis + SeaweedFS + api + worker + web (if not
# already up) with ``RATE_LIMIT_DISABLED=true`` so the suite doesn't
# trip the per-IP cap, waits for ``/health``, then runs
# ``pnpm test:e2e``. Leaves the stack running on success for fast
# subsequent iterations; pass ``--down`` to tear it down at the end.
#
# Usage:
#   scripts/e2e-stack.sh
#   scripts/e2e-stack.sh --down            # bring stack down after tests
#   scripts/e2e-stack.sh tests/e2e/auth    # forward args to playwright
#
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WEB_DIR="$REPO_ROOT/apps/web"

# macOS Docker Desktop doesn't put its credential helper on the shell
# PATH by default — without this prefix the build fails with
# ``docker-credential-desktop: executable file not found``.
export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"

DOWN_AFTER=0
PLAYWRIGHT_ARGS=()
for arg in "$@"; do
  case "$arg" in
    --down) DOWN_AFTER=1 ;;
    *)      PLAYWRIGHT_ARGS+=("$arg") ;;
  esac
done

cd "$REPO_ROOT"

echo "[e2e] starting stack with RATE_LIMIT_DISABLED=true"
RATE_LIMIT_DISABLED=true docker compose up -d --quiet-pull

echo "[e2e] waiting for /health"
for i in {1..60}; do
  if curl -sf http://localhost:8000/health >/dev/null 2>&1; then
    echo "[e2e] api healthy"
    break
  fi
  if [ "$i" = "60" ]; then
    echo "[e2e] api never became healthy — last logs:" >&2
    docker compose logs --tail 40 api >&2 || true
    exit 1
  fi
  sleep 1
done

cd "$WEB_DIR"
echo "[e2e] running playwright"
# PLAYWRIGHT_SKIP_WEBSERVER reuses the running ``next dev`` from the web
# container instead of booting our own. Faster and matches what a
# developer sees during day-to-day work.
# ``${arr[@]+"${arr[@]}"}`` expands to nothing when the array is unset —
# bare ``"${PLAYWRIGHT_ARGS[@]}"`` would trip ``set -u`` when the user
# runs the script with no extra args.
PLAYWRIGHT_SKIP_WEBSERVER=1 RATE_LIMIT_DISABLED=true \
  pnpm test:e2e ${PLAYWRIGHT_ARGS[@]+"${PLAYWRIGHT_ARGS[@]}"}
status=$?

if [ "$DOWN_AFTER" = "1" ]; then
  echo "[e2e] tearing down stack (--down was passed)"
  cd "$REPO_ROOT"
  docker compose down
fi

exit "$status"
