#!/usr/bin/env bash
# Installs and starts Redis inside WSL2 Ubuntu. Safe to re-run.
# PostgreSQL is NOT installed here: the native Windows PostgreSQL service already owns port 5432.
# Run from Windows:  wsl -e bash infra/wsl-setup.sh
set -euo pipefail

echo "==> Installing redis-server (asks for your WSL sudo password)"
sudo apt-get update -qq
sudo apt-get install -y -qq redis-server

echo "==> Starting Redis"
sudo service redis-server start

echo "==> Verifying"
redis-cli ping
redis-server --version
echo "==> Done. Windows reaches it at localhost:6379"
