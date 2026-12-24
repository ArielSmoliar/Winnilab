"""Fictional, offline study permissions and evidence custody."""
from datetime import datetime, timezone
import json
import unittest

from labs.deployment.workspace import Denied, Study
from labs.deployment.workspace.__main__ import drill


MEMBERS = {"actor-1": "admin", "actor-2": "operator", "actor-3": "reviewer",
           "actor-4": "viewer", "actor-5": "viewer"}
ADMIN, OP, REVIEWER, VIEWER, OTHER = MEMBERS
SUMMARY = {"assigned": 10, "unknown": 0, "status": "within-margins"}
CHECKS = {"zero_writes": True, "rollback": True, "reconciled": True}
EXPIRY = "2099-01-01"
REV = "a" * 64
SECRET = b"credential-TEMP contact customer-1973 about ticket-text"


class WorkspaceAccess(unittest.TestCase):
    def setUp(self):
        self.now = 1800000000
        self.study, self.sessions = self.fixture()

    def fixture(self, workspace="lab-a", evaluate=None, freeze=None):
        study = Study(workspace, REV, expires_at=EXPIRY, members=MEMBERS,
                      clock=lambda: self.now,
                      freeze=freeze or (lambda _: (workspace, REV, EXPIRY)),
                      evaluate=evaluate or (lambda data: (data, SUMMARY)))
        return study, study.provision()

    def request(self, alias, action, payload=None):
        return self.study.request(self.sessions[alias], "lab-a", action, payload)

    def denied(self, *args):
        with self.assertRaises(Denied):
            self.request(*args)

    def run_study(self):
        self.request(OP, "import", SECRET)
        self.request(OP, "run")

    def release(self):
        self.run_study()
        self.assertEqual(self.request(REVIEWER, "evidence"), SECRET)
        self.request(REVIEWER, "review", CHECKS)
        return self.request(OP, "export", VIEWER)

    def test_permissions_and_independent_review(self):
        self.run_study()
        self.denied(OP, "export", VIEWER)
        self.denied(OP, "review", CHECKS)
        self.denied(REVIEWER, "review", CHECKS)
        self.denied(ADMIN, "evidence")
        self.denied(VIEWER, "audit")
        self.denied(OP, "delete")
        self.request(REVIEWER, "evidence")
        for key in CHECKS:
            self.denied(REVIEWER, "review", {**CHECKS, key: False})
        self.denied(REVIEWER, "review", {**CHECKS, "zero_writes": 1})
        self.denied(OP, "export", VIEWER)
        self.request(REVIEWER, "review", CHECKS)
        self.denied(REVIEWER, "export", VIEWER)
        self.denied(OP, "export", REVIEWER)
        link = self.request(OP, "export", VIEWER)
        self.denied(OTHER, "view", link)
        self.denied(VIEWER, "evidence")
        result = self.request(VIEWER, "view", link)
        self.assertEqual(result, SUMMARY)
        self.denied(VIEWER, "view", link)
        result.clear()
        self.assertEqual(self.request(VIEWER, "view", self.request(OP, "export", VIEWER)), SUMMARY)

    def test_two_queues_and_expired_link(self):
        link = self.release()
        b, sb = self.fixture("lab-b")
        b.request(sb[OP], "lab-b", "import", b"other")
        b.request(sb[OP], "lab-b", "run")
        self.assertEqual(b.request(sb[REVIEWER], "lab-b", "evidence"), b"other")
        b.request(sb[REVIEWER], "lab-b", "review", CHECKS)
        with self.assertRaises(Denied):
            b.request(sb[VIEWER], "lab-b", "view", link)
        with self.assertRaises(Denied):
            b.request(self.sessions[OP], "lab-b", "evidence")
        with self.assertRaises(Denied):
            self.study.request(self.sessions[OP], "lab-b", "evidence")
        with self.assertRaises(Denied):
            self.study.provision()
        self.now += 300
        self.denied(VIEWER, "view", link)

    def test_storage_checks_even_without_service_preflight(self):
        link = self.release()
        store = self.study._store
        for action in ("import", "run", "review", "evidence", "delete", "export"):
            with self.assertRaises(Denied):
                store.apply(self.sessions[VIEWER], "lab-a", action, None)
        with self.assertRaises(Denied):
            store.apply(self.sessions[VIEWER], "lab-b", "view", link)
        self.request(ADMIN, "revoke", VIEWER)
        with self.assertRaises(Denied):
            store.apply(self.sessions[VIEWER], "lab-a", "view", link)

    def test_import_must_match_workspace_revision_and_expiry(self):
        for binding in (("lab-b", REV, EXPIRY), ("lab-a", "b"*64, EXPIRY),
                        ("lab-a", REV, "2099-01-02")):
            self.study, self.sessions = self.fixture(freeze=lambda data: binding)
            self.denied(OP, "import", SECRET)
            self.assertIsNone(self.study._store.data)
        self.study, self.sessions = self.fixture()
        self.request(OP, "import", SECRET)
        self.denied(OP, "import", b"changed")
        self.study._store.data = b"changed"
        self.denied(OP, "run")

    def test_revoke_stop_or_delete_before_commit(self):
        for action in ("revoke", "stop", "delete"):
            def interrupt(data):
                self.request(ADMIN, action, OP)
                return data, SUMMARY

            self.study, self.sessions = self.fixture(evaluate=interrupt)
            self.request(OP, "import", SECRET)
            self.denied(OP, "run")
            self.denied(OP, "run")
            self.assertIsNone(self.study._store.report)
            self.assertIsNone(self.study._store.summary)
            rows = self.request(ADMIN, "audit")
            self.assertEqual([r["result"] for r in rows], ["allow", "allow", "deny", "deny"])

    def test_tampering_or_truncation_blocks_release_and_old_links(self):
        for damage in ("missing", "altered", "truncated", "owner", "summary", "report", "review"):
            self.study, self.sessions = self.fixture()
            link = self.release()
            store = self.study._store
            if damage == "missing":
                del store.audit.events[1]
            elif damage == "truncated":
                store.audit.events.pop()
            elif damage == "altered":
                store.audit.events[1]["result"] = "deny"
            elif damage == "owner":
                store.owners["run"] = ADMIN
            elif damage == "summary":
                store.summary["assigned"] = 42
            else:
                setattr(store, damage, None)
            self.denied(OP, "export", VIEWER)
            self.denied(VIEWER, "view", link)
            self.request(ADMIN, "stop")
            self.request(ADMIN, "delete")

    def test_expiry_and_deletion_purge_derived_data(self):
        for action in ("expire", "delete"):
            self.setUp()
            link = self.release()
            if action == "delete":
                self.request(ADMIN, action)
            else:
                self.now = int(datetime(2099, 1, 1, tzinfo=timezone.utc).timestamp())
                self.study.expire()
            self.denied(VIEWER, "view", link)
            self.denied(REVIEWER, "evidence")
            store = self.study._store
            self.assertFalse(any((store.links, store.data, store.owners, store.review,
                                  store.report, store.summary, store.input_digest, store.seal)))
            self.assertIn(action, [row["action"] for row in self.request(ADMIN, "audit")])

    def test_stop_and_revocation_invalidate_existing_approval(self):
        for action in ("stop", "revoke"):
            self.study, self.sessions = self.fixture()
            link = self.release()
            self.request(ADMIN, action, REVIEWER)
            self.denied(OP, "export", VIEWER)
            self.denied(VIEWER, "view", link)
            if action == "revoke":
                self.denied(REVIEWER, "audit")
            else:
                self.request(REVIEWER, "audit")

    def test_unknown_counts_can_be_released_only_as_withheld(self):
        withheld = dict(SUMMARY, status="withhold", unknown=3)
        self.study, self.sessions = self.fixture(evaluate=lambda data: (data, withheld))
        link = self.release()
        self.assertEqual(self.request(VIEWER, "view", link), withheld)

    def test_unsafe_aggregates_never_reach_review(self):
        for summary in ({**SUMMARY, "message": SECRET.decode()}, {**SUMMARY, "unknown": 1},
                        {**SUMMARY, "status": SECRET.decode()}, {**SUMMARY, "assigned": True}):
            self.study, self.sessions = self.fixture(evaluate=lambda _: (SECRET, summary))
            self.request(OP, "import", SECRET)
            self.denied(OP, "run")
            self.denied(REVIEWER, "evidence")

    def test_audit_and_failures_never_reflect_caller_data(self):
        def fail(_):
            raise RuntimeError(SECRET.decode())

        self.study, self.sessions = self.fixture(evaluate=fail)
        self.request(OP, "import", SECRET)
        with self.assertRaises(Denied) as caught:
            self.request(OP, "run")
        with self.assertRaises(Denied):
            self.study.request(SECRET.decode(), SECRET.decode(), SECRET.decode(), SECRET)
        self.assertIsNone(caught.exception.__context__)
        audit = self.request(ADMIN, "audit")
        self.assertEqual(audit[-1]["actor"], "unknown")
        self.assertEqual(audit[-1]["action"], "unknown")
        for needle in (*SECRET.decode().split(), *self.sessions.values()):
            self.assertNotIn(needle, json.dumps(audit) + str(caught.exception))
        audit[-1].clear()
        self.assertEqual(self.request(ADMIN, "audit")[2]["result"], "deny")

    def test_reproducible_drill(self):
        result = drill()
        self.assertEqual(result, drill())
        self.assertEqual(result["aggregate"], SUMMARY)
        self.assertEqual([(r["action"], r["result"]) for r in result["lab-b"]][-5:],
                         [("revoke", "allow"), ("run", "deny"), ("evidence", "deny"),
                          ("stop", "allow"), ("delete", "allow")])
