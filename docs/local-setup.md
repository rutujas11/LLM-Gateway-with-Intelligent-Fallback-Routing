# Local Development Setup (Windows, no Docker)

| Service    | Runs as                                   | Address          |
|------------|-------------------------------------------|------------------|
| PostgreSQL | Native Windows service (PostgreSQL 15)    | `localhost:5432` |
| Redis      | `redis-server` inside WSL2 Ubuntu         | `localhost:6379` |

WSL2 forwards `localhost` ports, so Windows programs reach Redis in WSL at `localhost:6379`.

## 1. Install uv and Python 3.12
```bash
pip install --user uv
python -m uv python install 3.12
```
Optional: add `%APPDATA%\Python\Python313\Scripts` to PATH to type `uv` instead of `python -m uv`.

## 2. PostgreSQL: create the role and databases (once)
```bash
"/c/Program Files/PostgreSQL/15/bin/psql.exe" -U postgres -h localhost -f infra/postgres-init.sql
```
Enter the `postgres` superuser password you chose when installing PostgreSQL.

## 3. Redis: install and start in WSL
```bash
wsl -e bash infra/wsl-setup.sh
```
After a Windows reboot, restart Redis with:
```bash
wsl -e bash -c "sudo service redis-server start"
```

## 4. Backend environment
```bash
cd backend
cp .env.example .env
python -m uv sync
python -m uv run --env-file .env python -m scripts.check_services
```
Expected:
```
[ OK ] postgres: PostgreSQL 15.x
[ OK ] redis: Redis <version>
```

## 5. Quality checks (from backend/)
```bash
python -m uv run ruff check .
python -m uv run ruff format --check .
python -m uv run mypy
python -m uv run pytest
```

## Alternative: Docker
Contributors with a container runtime can run `docker compose up -d` instead of steps 2–3.
