#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
# shellcheck disable=SC1091
source "${ROOT}/load_env.sh"
load_dotenv_preserve .env
if [[ -d .venv ]]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi
CMD="${1:-}"
shift || true
case "$CMD" in
  request)
    exec dyson-mcp login request "$@"
    ;;
  verify)
    exec dyson-mcp login verify
    ;;
  *)
    echo "Usage: login.sh request <email> | login.sh verify" >&2
    exit 1
    ;;
esac