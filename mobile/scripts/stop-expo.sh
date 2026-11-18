#!/usr/bin/env bash
# Free Expo / Metro ports on macOS (lsof does not accept ":8081 :8082" in one call).
set -euo pipefail

for port in 8081 8082 8083; do
  pids=$(lsof -ti ":${port}" 2>/dev/null || true)
  if [ -n "${pids}" ]; then
    echo "Stopping process(es) on port ${port}: ${pids}"
    kill -9 ${pids} 2>/dev/null || true
  fi
done

echo "Ports 8081–8083 are free."
