# Research: Virtual Card Lifecycle

## R-1 PAN handling
- **Decision**: Vault/issuer processor generates and stores PAN/CVV; service stores `pan_token` + `last4`.
  Reveal = processor-issued single-use token (TTL 60 s) consumed by client SDK directly.
- **Rationale**: keeps the service out of PCI DSS CDE scope (reduces SAQ burden).
- **Alternatives**: encrypting PAN in our DB (in scope for PCI, rejected).

## R-2 Idempotency
- **Decision**: `Idempotency-Key` (UUID) + SHA-256 of canonical body, stored 24 h in Postgres
  in the same TX as the effect.
- **Rationale**: Stripe-style semantics are an industry norm; same-TX storage prevents
  "effect without record".
- **Alternatives**: Redis-only keys (can be lost on failover, rejected).

## R-3 Concurrency
- **Decision**: optimistic locking via `version`; spend counters updated with atomic
  `UPDATE … WHERE spent + amt <= limit`.
- **Alternatives**: pessimistic row locks across processor calls (latency, deadlocks, rejected).

## R-4 Audit integrity
- **Decision**: append-only table (no UPDATE/DELETE grants), `hash = SHA-256(prev_hash || canonical_event)`,
  daily anchor hash exported to WORM object storage.
- **Alternatives**: separate audit service via async queue (risk of loss before ack, rejected
  for source of truth; used only for downstream SIEM).

## R-5 Freeze propagation
- **Decision**: state change commits → outbox → cache invalidation within 1 s; auth-check reads
  cache with 5 s max TTL and falls back to DB; if both unavailable → decline (fail closed).
- **Rationale**: bounded staleness of 5 s satisfies SC-002.

## R-6 Performance target rationale (assumed)
- Card networks give issuers roughly 1–2 s total authorization time; our share ≤ 50 ms p99
  leaves margin for processor and network hops.
- 200 ms p95 reads are what feels instant in mobile banking apps.
- 500 TPS sustained = 20 M tx/month with 10× peak factor headroom.

## R-7 Single-use card closure
- **Decision**: close on first *approved* authorization; a decline does not consume the card.

## R-8 Pagination
- **Decision**: opaque cursor on `(created_at, id)`, default 50, max 100; no offset paging.
