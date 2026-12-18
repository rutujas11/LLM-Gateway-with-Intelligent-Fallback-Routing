# NEXUS — Architecture & System Design (Phase 0)

Status legend: ✅ Implemented · 🎭 Simulated (mock-driven, labeled in UI) · 🗺️ Planned

## 1. Overview

Clients call one OpenAI-compatible endpoint (`POST /v1/chat/completions`). NEXUS authenticates the
caller, applies per-team rate limits and budgets, routes to a provider with retry / fallback /
circuit breaking, records usage, and returns one normalized response format.

## 2. Components and where state lives

| State                      | Store            | Reason                                              |
|----------------------------|------------------|-----------------------------------------------------|
| Rate-limit token buckets   | Redis            | Hot, atomic (Lua), safe to lose                     |
| Circuit-breaker state      | Redis            | Shared across serverless instances, TTL-based       |
| Teams, key hashes, budgets | PostgreSQL       | Durable, transactional                              |
| Request logs, usage        | PostgreSQL       | Analytics queries                                   |
| Provider API keys          | Env vars only    | Never in DB, never in frontend                      |

Serverless rule: function memory is ephemeral and many instances run concurrently, so all shared
state lives in Redis or PostgreSQL.

## 3. Request lifecycle (approved order: cheapest check first)

| # | Step                                   | Store    | Failure response                  |
|---|----------------------------------------|----------|-----------------------------------|
| 0 | Assign request ID, start trace         | —        | `X-Request-ID` always returned    |
| 1 | Validate body (Pydantic)               | —        | 422 `invalid_request`             |
| 2 | Authenticate (key, or demo identity)   | Postgres | 401 `invalid_api_key`             |
| 3 | Resolve team + provider chain          | Postgres | 403 `provider_not_allowed`        |
| 4 | Rate limit (requests + tokens, demo IP/session) | Redis | 429 `rate_limited` + `Retry-After` |
| 5 | Reserve budget atomically              | Postgres | 402 `budget_exceeded`             |
| 6 | Route: retry → breaker → fallback      | Redis    | —                                 |
| 7 | All providers failed                   | —        | 503 `all_providers_failed`        |
| 8 | Settle cost, write logs/usage          | Postgres | best effort, logged               |
| 9 | Return normalized response             | —        | 200 + rate-limit headers          |

A request that carries an invalid key is rejected (401) and never silently downgraded to demo.

Error body: `{"error": {"type", "code", "message", "request_id"}}`.

## 4. Routing

- **Retry** = same provider again (transient failure). **Fallback** = next provider in chain.
- Max 1 retry per provider, exponential backoff with jitter (base ≈ 200 ms).
- Global request deadline; each attempt timeout = `min(provider_timeout, remaining)`.

| Error                         | Retry | Fallback          |
|-------------------------------|-------|-------------------|
| Gateway validation / auth     | no    | no (never routed) |
| Provider timeout / connection | 1×    | yes               |
| Provider 5xx                  | 1×    | yes               |
| Provider 429                  | no    | yes               |
| Provider 401/403              | no    | yes + open breaker|
| Provider 400                  | no    | no                |

Circuit breaker: CLOSED → (N failures in window) → OPEN → (cooldown) → HALF-OPEN → one probe
(`SET NX`) → CLOSED or OPEN. Demo-simulated failures use a session-scoped breaker key
(`cb:demo:{session}:{provider}`) and never touch global health.

## 5. Rate limiting

Token bucket per team, two buckets: requests (e.g. Engineering 30/min) and LLM tokens
(e.g. 10,000/min). Token bucket reserves `estimated_input + max_tokens`, refunds the unused part.
Implemented as one atomic Redis Lua script. 429s are counted in Redis/metrics, not written as DB rows.

## 6. Budgets

Atomic conditional `UPDATE ... WHERE spent + reserved + estimate <= limit RETURNING`. Reserve
worst case (max_tokens × most expensive model in chain) → call provider → settle actual.
Daily and monthly rows locked in fixed order. No DB transaction is held open during provider calls.
Estimated cost ≠ provider invoice (price changes, tokenizer differences, caching discounts).
Known limitation: a function killed between reserve and settle leaks the reservation until the
period resets (fails safe). Cleanup job is 🗺️ planned.

## 7. Authentication

Key format `nx_live_<prefix>_<secret>`; store `key_prefix` + `HMAC-SHA256(pepper, key)`;
constant-time compare; `revoked_at` checked every request. Roles: `member`, `admin`. Admin API can
be disabled (`ADMIN_API_ENABLED=false`). Demo mode maps keyless requests to the mock-only Demo team
with strict caps.

## 8. Database schema

```
teams 1───* api_keys
  │ 1
  ├───* team_budgets
  ├───* team_provider_routes *───1 provider_configs 1───* provider_models
  │                                        │ 1
  └───* request_logs 1───* usage_records *─┤
                                           1───1 provider_health
```

Tables: `teams`, `api_keys`, `provider_configs`, `provider_models`, `team_provider_routes`,
`team_budgets`, `request_logs` (one row per gateway request), `usage_records` (one row per provider
attempt), `provider_health` (durable snapshot; live breaker state is in Redis).

Money columns use `NUMERIC`. Public IDs are UUIDs. Prompts/responses are not stored.

Indexes: `request_logs(team_id, created_at DESC)`, `request_logs(created_at)`,
`usage_records(request_id)`, `usage_records(provider_id, created_at)`, unique `api_keys(key_prefix)`,
unique `team_budgets(team_id, period, period_start)`, unique `team_provider_routes(team_id, priority)`.

Transactions: TXN1 reserve → commit → provider calls (no txn) → TXN2 settle + logs → commit.

## 9. Observability

| Concern | Local                          | Vercel                                  |
|---------|--------------------------------|-----------------------------------------|
| Logs    | JSON stdout + request_id       | Vercel runtime logs                     |
| Traces  | OpenTelemetry → local exporter | Console/no-op (external backend opt-in) |
| Metrics | `/metrics` → Prometheus/Grafana| `/v1/metrics/summary` from Postgres/Redis|

Prometheus labels limited to bounded sets: provider, model, status, error_type, team_slug.

## 10. Environments

**Local (this machine):** no container runtime. PostgreSQL 15 runs as a native Windows service;
Redis runs inside WSL2 Ubuntu. Both are reachable on `localhost`. `docker-compose.yml` is provided for CI and other
contributors but is not verified on the author's machine.

**Production:** two Vercel projects from one repo (`frontend/`, `backend/`), Neon (pooled URL at
runtime, direct URL for migrations, `NullPool`), Upstash (`rediss://`), Vercel Cron for daily
maintenance. Mock providers only in the public demo; no paid provider keys configured.

## 11. Approved decisions

| Decision                        | Choice                                   |
|---------------------------------|------------------------------------------|
| Check order                     | Rate limit before budget                 |
| Python tooling                  | uv, Python 3.12                          |
| Container runtime               | None — Windows PostgreSQL 15 + Redis in WSL2 |
| Repo location                   | Stays in OneDrive                        |
| Early smoke deploy              | Yes, end of Phase 2                      |
| Budget exceeded status          | 402                                      |
| Real providers                  | Mock only; real adapters built but unconfigured |
