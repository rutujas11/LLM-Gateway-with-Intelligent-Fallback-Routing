"""Verify that PostgreSQL and Redis are reachable with the configured URLs.

Usage (from backend/):
    uv run --env-file .env python -m scripts.check_services

Exit code 0 = both services OK, 1 = at least one failed.
"""

import asyncio
import os
import sys

import asyncpg
import redis.asyncio as aioredis


async def check_postgres(url: str) -> str:
    conn = await asyncpg.connect(url, timeout=5)
    try:
        version: str = await conn.fetchval("SHOW server_version")
        return f"PostgreSQL {version}"
    finally:
        await conn.close()


async def check_redis(url: str) -> str:
    client = aioredis.from_url(url, socket_timeout=5)
    try:
        await client.ping()
        info = await client.info("server")
        return f"Redis {info['redis_version']}"
    finally:
        await client.aclose()


async def main() -> int:
    checks = {
        "postgres": (check_postgres, os.environ.get("DATABASE_URL")),
        "redis": (check_redis, os.environ.get("REDIS_URL")),
    }
    ok = True
    for name, (check, url) in checks.items():
        if not url:
            print(f"[FAIL] {name}: environment variable not set")
            ok = False
            continue
        try:
            print(f"[ OK ] {name}: {await check(url)}")
        except Exception as exc:  # report any failure, don't crash
            print(f"[FAIL] {name}: {type(exc).__name__}: {exc}")
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
