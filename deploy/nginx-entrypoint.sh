#!/bin/sh
# Copy a Let's Encrypt certificate over the image's bootstrap cert when one exists.
# Nginx redirects port 80 to HTTPS. Certbot fills /etc/letsencrypt on the shared volume.
set -eu

domain="${TLS_DOMAIN:-localhost}"
live="/etc/letsencrypt/live/${domain}"
if [ -f "${live}/fullchain.pem" ] && [ -f "${live}/privkey.pem" ]; then
  cp "${live}/fullchain.pem" /etc/nginx/certs/fullchain.pem
  cp "${live}/privkey.pem" /etc/nginx/certs/privkey.pem
fi

(
  while true; do
    sleep 6h
    if [ -f "${live}/fullchain.pem" ] && [ -f "${live}/privkey.pem" ]; then
      cp "${live}/fullchain.pem" /etc/nginx/certs/fullchain.pem
      cp "${live}/privkey.pem" /etc/nginx/certs/privkey.pem
      nginx -s reload || true
    fi
  done
) &
