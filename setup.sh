#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
command -v docker >/dev/null || { echo "Install Docker Engine and Compose v2 first."; exit 1; }
docker compose version
umask 077
if [ ! -f .env ]; then
  cp .env.example .env
  python3 -c 'from pathlib import Path; import secrets; p=Path(".env"); p.write_text(p.read_text().replace("API_KEY=\n", "API_KEY="+secrets.token_urlsafe(48)+"\n"))'
  chmod 600 .env
  echo "Created .env. Edit all required values before deployment."
fi
mkdir -p data
echo "Set ownership of ./data to container UID 10001: sudo chown -R 10001:10001 data"
echo "Then run docker compose up -d --build"
