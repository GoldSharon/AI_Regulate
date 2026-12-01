#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -e .env ]; then
  (set -C; umask 077; for key in DB_PASSWORD OFFICER_PASSWORD OPS_PASSWORD SECURITY_PASSWORD; do printf '%s=%s\n' "$key" "$(openssl rand -hex 16)"; done > .env)
fi
for key in RBI_OFFICER_PASSWORD SEBI_OFFICER_PASSWORD IRDAI_OFFICER_PASSWORD; do
  if ! grep -q "^${key}=" .env; then printf '%s=%s\n' "$key" "$(openssl rand -hex 16)" >> .env; fi
done
docker compose up -d --build
printf 'Compliance workspace: http://localhost:%s | Mailpit: http://localhost:%s\n' "${APP_PORT:-8080}" "${MAIL_UI_PORT:-8025}"
printf 'Select a person if local demo sign-in is enabled; otherwise use the corresponding generated password in .env.\n'
