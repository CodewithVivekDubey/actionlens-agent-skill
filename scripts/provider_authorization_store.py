"""Atomic provider-disclosure nonce storage for ActionLens.

The in-memory backend is intended for tests and single-process development.
The SQLite backend provides durable, atomic single-use consumption across
processes that share one persistent database file. Multi-host deployments
should inject a host implementation of ProviderAuthorizationStore backed by
a shared transactional datastore.
"""

from __future__ import annotations

from collections.abc import Callable
from hashlib import sha256
import math
from pathlib import Path
import os
import sqlite3
from contextlib import closing
import threading
import time
from typing import Protocol, runtime_checkable


@runtime_checkable
class ProviderAuthorizationStore(Protocol):
    """Storage contract required by GeminiHostAdapter."""

    is_durable: bool

    def issue_disclosure(
        self, *, reference: str, scope: str, model: str
    ) -> None: ...

    def consume_disclosure(
        self, *, reference: str, scope: str, model: str, session_id: str
    ) -> bool: ...

    def is_authorized(
        self, *, reference: str, scope: str, model: str, session_id: str
    ) -> bool: ...

    def revoke_session(
        self, *, scope: str, session_id: str
    ) -> None: ...


class _StoreValidation:
    @staticmethod
    def _validate_identity(
        *, reference: str, scope: str, model: str, session_id: str | None = None
    ) -> None:
        values = {"reference": reference, "scope": scope, "model": model}
        if session_id is not None:
            values["session_id"] = session_id
        for field, value in values.items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field} must be a non-empty string.")

    @staticmethod
    def _digest(reference: str) -> str:
        return sha256(reference.encode("utf-8")).hexdigest()

    @staticmethod
    def _validate_scope_session(scope: str, session_id: str) -> None:
        for field, value in (("scope", scope), ("session_id", session_id)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field} must be a non-empty string.")


class InMemoryProviderAuthorizationStore(_StoreValidation):
    """Thread-safe process-local store for tests and single-process hosts."""

    is_durable = False

    def __init__(
        self,
        *,
        disclosure_ttl_seconds: float = 600.0,
        authorization_ttl_seconds: float = 3600.0,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._validate_ttls(disclosure_ttl_seconds, authorization_ttl_seconds)
        self.disclosure_ttl_seconds = float(disclosure_ttl_seconds)
        self.authorization_ttl_seconds = float(authorization_ttl_seconds)
        if not callable(clock):
            raise TypeError("clock must be callable.")
        self._clock = clock
        self._lock = threading.RLock()
        self._records: dict[str, dict[str, object]] = {}

    @staticmethod
    def _validate_ttls(disclosure_ttl: float, authorization_ttl: float) -> None:
        for name, value in (
            ("disclosure_ttl_seconds", disclosure_ttl),
            ("authorization_ttl_seconds", authorization_ttl),
        ):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value <= 0
            ):
                raise ValueError(f"{name} must be a positive finite number.")

    def issue_disclosure(self, *, reference: str, scope: str, model: str) -> None:
        self._validate_identity(reference=reference, scope=scope, model=model)
        now = float(self._clock())
        digest = self._digest(reference)
        with self._lock:
            for record in self._records.values():
                if record["scope"] == scope and record["status"] == "issued":
                    record["status"] = "revoked"
            if digest in self._records:
                raise ValueError("Disclosure reference has already been issued.")
            self._records[digest] = {
                "scope": scope,
                "model": model,
                "status": "issued",
                "disclosure_expires_at": now + self.disclosure_ttl_seconds,
                "authorization_expires_at": None,
                "session_id": None,
            }

    def consume_disclosure(
        self, *, reference: str, scope: str, model: str, session_id: str
    ) -> bool:
        self._validate_identity(
            reference=reference, scope=scope, model=model, session_id=session_id
        )
        now = float(self._clock())
        with self._lock:
            if any(
                item["scope"] == scope
                and item["session_id"] == session_id
                and item["status"] == "consumed"
                and isinstance(item["authorization_expires_at"], (int, float))
                and now < item["authorization_expires_at"]
                for item in self._records.values()
            ):
                return False
            record = self._records.get(self._digest(reference))
            if not record or not (
                record["scope"] == scope
                and record["model"] == model
                and record["status"] == "issued"
                and now < record["disclosure_expires_at"]
            ):
                return False
            record["status"] = "consumed"
            record["session_id"] = session_id
            record["authorization_expires_at"] = (
                now + self.authorization_ttl_seconds
            )
            return True

    def is_authorized(
        self, *, reference: str, scope: str, model: str, session_id: str
    ) -> bool:
        self._validate_identity(
            reference=reference, scope=scope, model=model, session_id=session_id
        )
        now = float(self._clock())
        with self._lock:
            record = self._records.get(self._digest(reference))
            return bool(record and (
                record["scope"] == scope
                and record["model"] == model
                and record["status"] == "consumed"
                and record["session_id"] == session_id
                and isinstance(record["authorization_expires_at"], (int, float))
                and now < record["authorization_expires_at"]
            ))

    def revoke_session(self, *, scope: str, session_id: str) -> None:
        self._validate_scope_session(scope, session_id)
        with self._lock:
            for record in self._records.values():
                if (
                    record["scope"] == scope
                    and record["session_id"] == session_id
                    and record["status"] == "consumed"
                ):
                    record["status"] = "revoked"


class SQLiteProviderAuthorizationStore(_StoreValidation):
    """Durable atomic store for workers sharing one persistent SQLite file.

    Each operation opens its own connection and uses BEGIN IMMEDIATE for
    state transitions. Only a SHA-256 digest of the bearer disclosure
    reference is persisted; the raw reference remains with the host/runtime.
    """

    is_durable = True

    def __init__(
        self,
        database_path: str | Path,
        *,
        disclosure_ttl_seconds: float = 600.0,
        authorization_ttl_seconds: float = 3600.0,
        connection_timeout: float = 10.0,
        clock: Callable[[], float] = time.time,
    ) -> None:
        InMemoryProviderAuthorizationStore._validate_ttls(
            disclosure_ttl_seconds, authorization_ttl_seconds
        )
        if (
            isinstance(connection_timeout, bool)
            or not isinstance(connection_timeout, (int, float))
            or not math.isfinite(connection_timeout)
            or connection_timeout <= 0
        ):
            raise ValueError("connection_timeout must be a positive finite number.")
        if not callable(clock):
            raise TypeError("clock must be callable.")
        raw_path = str(database_path)
        if not raw_path.strip() or raw_path == ":memory:":
            raise ValueError("A durable SQLite file path is required; :memory: is not durable.")
        self.database_path = Path(raw_path).expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.disclosure_ttl_seconds = float(disclosure_ttl_seconds)
        self.authorization_ttl_seconds = float(authorization_ttl_seconds)
        self.connection_timeout = float(connection_timeout)
        self._clock = clock
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path,
            timeout=self.connection_timeout,
            isolation_level=None,
        )
        connection.row_factory = sqlite3.Row
        connection.execute(
            f"PRAGMA busy_timeout = {int(self.connection_timeout * 1000)}"
        )
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = FULL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS provider_authorization_nonces (
                    reference_hash TEXT PRIMARY KEY,
                    scope TEXT NOT NULL,
                    model TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (
                        status IN ('issued', 'consumed', 'revoked')
                    ),
                    issued_at REAL NOT NULL,
                    disclosure_expires_at REAL NOT NULL,
                    authorization_expires_at REAL,
                    session_id TEXT,
                    consumed_at REAL,
                    revoked_at REAL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_provider_auth_scope_status "
                "ON provider_authorization_nonces(scope, status)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_provider_auth_session "
                "ON provider_authorization_nonces(scope, session_id, status)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_provider_auth_one_active_session "
                "ON provider_authorization_nonces(scope, session_id) "
                "WHERE status='consumed'"
            )
        try:
            os.chmod(self.database_path, 0o600)
        except OSError:
            # Windows filesystems may not support POSIX mode bits.
            pass

    def issue_disclosure(self, *, reference: str, scope: str, model: str) -> None:
        self._validate_identity(reference=reference, scope=scope, model=model)
        now = float(self._clock())
        digest = self._digest(reference)
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute(
                    "UPDATE provider_authorization_nonces "
                    "SET status='revoked', revoked_at=? "
                    "WHERE scope=? AND status='issued'",
                    (now, scope),
                )
                connection.execute(
                    """
                    INSERT INTO provider_authorization_nonces (
                        reference_hash, scope, model, status, issued_at,
                        disclosure_expires_at
                    ) VALUES (?, ?, ?, 'issued', ?, ?)
                    """,
                    (digest, scope, model, now, now + self.disclosure_ttl_seconds),
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise

    def consume_disclosure(
        self, *, reference: str, scope: str, model: str, session_id: str
    ) -> bool:
        self._validate_identity(
            reference=reference, scope=scope, model=model, session_id=session_id
        )
        now = float(self._clock())
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = connection.execute(
                    """
                    UPDATE provider_authorization_nonces
                    SET status='consumed', session_id=?, consumed_at=?,
                        authorization_expires_at=?
                    WHERE reference_hash=? AND scope=? AND model=?
                      AND status='issued' AND disclosure_expires_at > ?
                    """,
                    (
                        session_id, now, now + self.authorization_ttl_seconds,
                        self._digest(reference), scope, model, now,
                    ),
                )
                connection.commit()
                return cursor.rowcount == 1
            except sqlite3.IntegrityError:
                connection.rollback()
                return False
            except Exception:
                connection.rollback()
                raise

    def is_authorized(
        self, *, reference: str, scope: str, model: str, session_id: str
    ) -> bool:
        self._validate_identity(
            reference=reference, scope=scope, model=model, session_id=session_id
        )
        now = float(self._clock())
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT 1 FROM provider_authorization_nonces
                WHERE reference_hash=? AND scope=? AND model=?
                  AND status='consumed' AND session_id=?
                  AND authorization_expires_at > ?
                """,
                (self._digest(reference), scope, model, session_id, now),
            ).fetchone()
            return row is not None

    def revoke_session(self, *, scope: str, session_id: str) -> None:
        self._validate_scope_session(scope, session_id)
        now = float(self._clock())
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute(
                    """
                    UPDATE provider_authorization_nonces
                    SET status='revoked', revoked_at=?
                    WHERE scope=? AND session_id=? AND status='consumed'
                    """,
                    (now, scope, session_id),
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise

    def purge_expired(self) -> int:
        """Delete expired rows; returns count. Use only under host retention policy."""
        now = float(self._clock())
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = connection.execute(
                    """
                    DELETE FROM provider_authorization_nonces
                    WHERE (status='issued' AND disclosure_expires_at <= ?)
                       OR (status IN ('consumed', 'revoked')
                           AND authorization_expires_at IS NOT NULL
                           AND authorization_expires_at <= ?)
                    """,
                    (now, now),
                )
                count = cursor.rowcount
                connection.commit()
                return count
            except Exception:
                connection.rollback()
                raise
