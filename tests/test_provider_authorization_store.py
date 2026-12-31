import multiprocessing
import sqlite3
from contextlib import closing
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from scripts.gemini_host_adapter import GeminiHostAdapter
from scripts.provider_authorization_store import (
    InMemoryProviderAuthorizationStore,
    SQLiteProviderAuthorizationStore,
)


class FakeClient:
    def __init__(self):
        self.models = SimpleNamespace(calls=[])


def _consume_in_process(database_path, barrier, result_queue, session_id):
    store = SQLiteProviderAuthorizationStore(database_path)
    barrier.wait(timeout=10)
    result_queue.put(store.consume_disclosure(
        reference="process-race-reference",
        scope="deployment-process-test",
        model="gemini-process-test",
        session_id=session_id,
    ))



class TestInMemoryProviderAuthorizationStore(unittest.TestCase):
    def test_single_use_and_session_binding(self):
        store = InMemoryProviderAuthorizationStore()
        store.issue_disclosure(reference="ref-1", scope="tenant-a", model="model-a")

        self.assertTrue(store.consume_disclosure(
            reference="ref-1", scope="tenant-a", model="model-a", session_id="run-1"
        ))
        self.assertTrue(store.is_authorized(
            reference="ref-1", scope="tenant-a", model="model-a", session_id="run-1"
        ))
        self.assertFalse(store.consume_disclosure(
            reference="ref-1", scope="tenant-a", model="model-a", session_id="run-2"
        ))
        self.assertFalse(store.is_authorized(
            reference="ref-1", scope="tenant-a", model="model-a", session_id="run-2"
        ))

    def test_one_runtime_session_cannot_consume_multiple_disclosures(self):
        store = InMemoryProviderAuthorizationStore()
        store.issue_disclosure(reference="session-ref-1", scope="tenant-a", model="model-a")
        self.assertTrue(store.consume_disclosure(
            reference="session-ref-1", scope="tenant-a", model="model-a", session_id="run-1"
        ))
        store.issue_disclosure(reference="session-ref-2", scope="tenant-a", model="model-a")
        self.assertFalse(store.consume_disclosure(
            reference="session-ref-2", scope="tenant-a", model="model-a", session_id="run-1"
        ))

    def test_latest_disclosure_revokes_previous_unconsumed_notice(self):
        store = InMemoryProviderAuthorizationStore()
        store.issue_disclosure(reference="ref-old", scope="tenant-a", model="model-a")
        store.issue_disclosure(reference="ref-new", scope="tenant-a", model="model-a")

        self.assertFalse(store.consume_disclosure(
            reference="ref-old", scope="tenant-a", model="model-a", session_id="run-old"
        ))
        self.assertTrue(store.consume_disclosure(
            reference="ref-new", scope="tenant-a", model="model-a", session_id="run-new"
        ))


class TestSQLiteProviderAuthorizationStore(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "provider-auth.sqlite3"

    def tearDown(self):
        self.temp_dir.cleanup()

    def make_store(self, **kwargs):
        return SQLiteProviderAuthorizationStore(self.database, **kwargs)

    def test_durable_consumption_shared_across_store_instances(self):
        issuer = self.make_store()
        consumer = self.make_store()
        issuer.issue_disclosure(
            reference="opaque-reference-1", scope="deployment-1/tenant-1", model="gemini-test"
        )

        self.assertTrue(consumer.consume_disclosure(
            reference="opaque-reference-1", scope="deployment-1/tenant-1",
            model="gemini-test", session_id="runtime-1",
        ))
        self.assertTrue(issuer.is_authorized(
            reference="opaque-reference-1", scope="deployment-1/tenant-1",
            model="gemini-test", session_id="runtime-1",
        ))
        self.assertFalse(issuer.consume_disclosure(
            reference="opaque-reference-1", scope="deployment-1/tenant-1",
            model="gemini-test", session_id="runtime-2",
        ))

    def test_only_one_concurrent_consumer_can_claim_nonce(self):
        issuer = self.make_store()
        store_a = self.make_store()
        store_b = self.make_store()
        issuer.issue_disclosure(
            reference="race-reference", scope="deployment-1", model="gemini-test"
        )

        def consume(store, session):
            return store.consume_disclosure(
                reference="race-reference", scope="deployment-1",
                model="gemini-test", session_id=session,
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(
                lambda args: consume(*args),
                [(store_a, "run-a"), (store_b, "run-b")],
            ))

        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 1)

    def test_only_one_separate_process_can_consume_nonce(self):
        issuer = self.make_store()
        issuer.issue_disclosure(
            reference="process-race-reference",
            scope="deployment-process-test",
            model="gemini-process-test",
        )
        context = multiprocessing.get_context("spawn")
        barrier = context.Barrier(2)
        result_queue = context.Queue()
        processes = [
            context.Process(
                target=_consume_in_process,
                args=(str(self.database), barrier, result_queue, f"process-{index}"),
            )
            for index in range(2)
        ]
        for process in processes:
            process.start()
        for process in processes:
            process.join(timeout=15)
        try:
            self.assertTrue(all(not process.is_alive() for process in processes))
            self.assertEqual([process.exitcode for process in processes], [0, 0])
            results = [result_queue.get(timeout=2) for _ in processes]
            self.assertEqual(results.count(True), 1)
            self.assertEqual(results.count(False), 1)
        finally:
            for process in processes:
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=2)
            result_queue.close()
            result_queue.join_thread()

    def test_sqlite_store_rejects_second_nonce_for_same_active_runtime_session(self):
        store = self.make_store()
        store.issue_disclosure(reference="sqlite-session-1", scope="deployment-1", model="gemini-test")
        self.assertTrue(store.consume_disclosure(
            reference="sqlite-session-1", scope="deployment-1",
            model="gemini-test", session_id="runtime-once",
        ))
        store.issue_disclosure(reference="sqlite-session-2", scope="deployment-1", model="gemini-test")
        self.assertFalse(store.consume_disclosure(
            reference="sqlite-session-2", scope="deployment-1",
            model="gemini-test", session_id="runtime-once",
        ))

    def test_new_disclosure_invalidates_previous_across_instances(self):
        store_a = self.make_store()
        store_b = self.make_store()
        store_a.issue_disclosure(
            reference="first-reference", scope="deployment-1", model="gemini-test"
        )
        store_b.issue_disclosure(
            reference="second-reference", scope="deployment-1", model="gemini-test"
        )

        self.assertFalse(store_a.consume_disclosure(
            reference="first-reference", scope="deployment-1",
            model="gemini-test", session_id="run-a",
        ))
        self.assertTrue(store_a.consume_disclosure(
            reference="second-reference", scope="deployment-1",
            model="gemini-test", session_id="run-b",
        ))

    def test_scope_model_and_session_are_bound(self):
        store = self.make_store()
        store.issue_disclosure(
            reference="bound-reference", scope="tenant-a", model="gemini-a"
        )
        self.assertFalse(store.consume_disclosure(
            reference="bound-reference", scope="tenant-b", model="gemini-a", session_id="run"
        ))
        self.assertFalse(store.consume_disclosure(
            reference="bound-reference", scope="tenant-a", model="gemini-b", session_id="run"
        ))
        self.assertTrue(store.consume_disclosure(
            reference="bound-reference", scope="tenant-a", model="gemini-a", session_id="run"
        ))
        self.assertFalse(store.is_authorized(
            reference="bound-reference", scope="tenant-a", model="gemini-a", session_id="other-run"
        ))

    def test_revoke_session_blocks_subsequent_authorization(self):
        store = self.make_store()
        store.issue_disclosure(
            reference="revoke-reference", scope="deployment-1", model="gemini-test"
        )
        self.assertTrue(store.consume_disclosure(
            reference="revoke-reference", scope="deployment-1",
            model="gemini-test", session_id="runtime-1",
        ))
        store.revoke_session(scope="deployment-1", session_id="runtime-1")
        self.assertFalse(store.is_authorized(
            reference="revoke-reference", scope="deployment-1",
            model="gemini-test", session_id="runtime-1",
        ))
        self.assertFalse(store.consume_disclosure(
            reference="revoke-reference", scope="deployment-1",
            model="gemini-test", session_id="runtime-2",
        ))

    def test_disclosure_and_authorization_expiry(self):
        now = [1000.0]
        store = self.make_store(
            disclosure_ttl_seconds=10,
            authorization_ttl_seconds=20,
            clock=lambda: now[0],
        )
        store.issue_disclosure(
            reference="expiry-reference", scope="deployment-1", model="gemini-test"
        )
        now[0] = 1011.0
        self.assertFalse(store.consume_disclosure(
            reference="expiry-reference", scope="deployment-1",
            model="gemini-test", session_id="runtime-expired",
        ))

        store.issue_disclosure(
            reference="auth-expiry-reference", scope="deployment-1", model="gemini-test"
        )
        self.assertTrue(store.consume_disclosure(
            reference="auth-expiry-reference", scope="deployment-1",
            model="gemini-test", session_id="runtime-auth-expiry",
        ))
        now[0] = 1032.0
        self.assertFalse(store.is_authorized(
            reference="auth-expiry-reference", scope="deployment-1",
            model="gemini-test", session_id="runtime-auth-expiry",
        ))

    def test_only_reference_digest_is_persisted(self):
        store = self.make_store()
        raw_reference = "super-secret-one-time-disclosure-reference"
        store.issue_disclosure(
            reference=raw_reference, scope="deployment-1", model="gemini-test"
        )
        with closing(sqlite3.connect(self.database)) as connection:
            stored = connection.execute(
                "SELECT reference_hash FROM provider_authorization_nonces"
            ).fetchone()[0]
        self.assertNotEqual(stored, raw_reference)
        self.assertEqual(len(stored), 64)

    def test_memory_database_is_rejected_for_durable_backend(self):
        with self.assertRaisesRegex(ValueError, "durable SQLite file path"):
            SQLiteProviderAuthorizationStore(":memory:")

    def test_adapter_instances_share_durable_authorization_scope(self):
        store_a = self.make_store()
        store_b = self.make_store()
        issuer = GeminiHostAdapter(
            client=FakeClient(), model="gemini-test",
            authorization_store=store_a, authorization_scope="deployment-1/tenant-1",
        )
        consumer = GeminiHostAdapter(
            client=FakeClient(), model="gemini-test",
            authorization_store=store_b, authorization_scope="deployment-1/tenant-1",
        )
        disclosure = issuer.get_provider_disclosure()

        self.assertTrue(consumer.begin_provider_runtime_authorization(
            disclosure["reference"], "runtime-shared"
        ))
        self.assertTrue(consumer.is_provider_runtime_authorized(
            disclosure["reference"], "runtime-shared"
        ))
        consumer.end_provider_runtime_authorization("runtime-shared")
        self.assertFalse(consumer.is_provider_runtime_authorized(
            disclosure["reference"], "runtime-shared"
        ))

    def test_injected_store_requires_explicit_scope(self):
        with self.assertRaisesRegex(ValueError, "authorization_scope is required"):
            GeminiHostAdapter(
                client=FakeClient(), model="gemini-test",
                authorization_store=self.make_store(),
            )


if __name__ == "__main__":
    unittest.main()
