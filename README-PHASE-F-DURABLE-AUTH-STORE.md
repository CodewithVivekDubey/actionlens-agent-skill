# ActionLens Phase F — Durable Provider Authorization Store

## Purpose

This overlay replaces the adapter-only in-memory nonce registry with an injectable storage contract and a durable SQLite implementation. It is the next hardening step after the one-time consent/replay correction.

## Included files

- `scripts/provider_authorization_store.py` — `ProviderAuthorizationStore` protocol, process-local in-memory backend, and SQLite backend.
- `scripts/gemini_host_adapter.py` — injects the store and delegates disclosure issue, one-time consumption, active-session checks, and revocation to it.
- `tests/test_provider_authorization_store.py` — durability, expiry, digest-only persistence, scope/model/session binding, concurrent and separate-process single-consumer tests.
- `tests/test_gemini_host_adapter.py` — additional fail-closed test for an unavailable authorization store.
- `references/gemini-provider-authorization.md` — host integration and deployment guidance.

## Production single-host / multi-process configuration

```python
from scripts.gemini_host_adapter import GeminiHostAdapter
from scripts.provider_authorization_store import SQLiteProviderAuthorizationStore

store = SQLiteProviderAuthorizationStore(
    "/var/lib/actionlens/provider-authorizations.sqlite3",
    disclosure_ttl_seconds=600,
    authorization_ttl_seconds=3600,
)
adapter = GeminiHostAdapter(
    model="gemini-2.5-flash",
    authorization_store=store,
    # Stable across workers for one consent flow; generated and owned by the host.
    authorization_scope="app:opaque-tenant:opaque-consent-flow",
)
```

All workers handling that same consent flow must point to the same persistent SQLite database and use the same scope. Generate a distinct opaque scope per consent flow (and tenant boundary where applicable); do not use raw user data or request content as the scope. The database stores only a SHA-256 digest of the bearer disclosure reference, not the raw reference.

The SQLite backend uses WAL mode, `BEGIN IMMEDIATE` for state transitions, a unique active-session index, TTL checks, and atomic single-use consumption. The default in-memory backend remains for tests, local development, or a single long-lived process. It is not durable across restart and does not coordinate independent workers.

SQLite is not a distributed database. For workers on separate hosts or isolated ephemeral disks, implement `ProviderAuthorizationStore` with a shared transactional datastore (for example the host's existing database or Redis with an atomic script/transaction) and preserve all contract guarantees: atomic one-time consume, scope/model/session binding, expiry, and revocation. Do not assume a shared network filesystem is a supported SQLite deployment without validating its locking semantics.

The host still owns authenticated identity, the actual disclosure UI, and the proof that a user affirmatively accepted. The store provides durable nonce lifecycle control; it does not authenticate a host-supplied `actor="user"` claim.

## Validation in this preparation workspace

- Focused lifecycle, schema, Gemini adapter, runtime and new store tests: 67/67 passed.
- Compilation: passed.
- The reconstructed review snapshot did not include the complete workflow instruction directory, so a temporary minimal `workflows/general.md` fixture was used for the fake-Gemini pipeline test.
- This is not the user's canonical full-project regression. After applying the overlay in the repository's CPython 3.14.4 environment, rerun focused tests and the full test discovery suite before staging or committing.
