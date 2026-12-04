#!/bin/sh
# Named volumes are root-owned. Fix that, then run the server as the app user.
set -eu

if [ "$(id -u)" = "0" ]; then
  chown -R 10001:10001 /opt/assorti/uploads /opt/assorti/database /opt/assorti/models
  exec setpriv --reuid=10001 --regid=10001 --init-groups -- "$@"
fi

exec "$@"
