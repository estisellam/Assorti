#!/usr/bin/env bash
# Optional wrapper around `expo start`. Prefer `npm start` (direct Expo CLI).
# Does not probe the network or wait on Watchman.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

for prefix in /opt/homebrew/opt/node@26/bin /usr/local/opt/node@26/bin /opt/homebrew/opt/node@24/bin /usr/local/opt/node@24/bin /opt/homebrew/opt/node@22/bin /usr/local/opt/node@22/bin; do
  if [ -x "$prefix/node" ]; then
    export PATH="$prefix:$PATH"
    break
  fi
done
node "$SCRIPT_DIR/check-node.js"

export EXPO_NO_TELEMETRY=1
export EXPO_NO_TELEMETRY_DETACH=1
export EXPO_NO_METRO_WORKSPACE_ROOT=1
export EXPO_NO_DEPENDENCY_VALIDATION=false

cd "${PROJECT_ROOT}"

exec npx --no-install expo start --port 8081 "$@"
