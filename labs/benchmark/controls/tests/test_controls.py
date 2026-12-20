from copy import deepcopy
from unittest import TestCase

from labs.benchmark.scenarios import validate_participant, validate_suite
from labs.benchmark.controls.suite import prepare, run, score, verify, digest
from winnilab.bundle import canonical, decode


class Controls(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = prepare("test")
        cls.commitment = digest(cls.plan)
        cls.report = run(cls.plan, cls.commitment)
        cls.rows = {(r["scenario_id"], r["policy"]): r for r in cls.report["records"]}
        cls.cases = {a["evaluator"]["manifest"]["scenario_id"]: a["evaluator"]
                     for a in cls.plan["assignments"]}

    def test_coverage(self):
        self.assertEqual(25, len(validate_suite([e["manifest"] for e in self.cases.values()])))
        self.assertEqual(48, len(self.rows))
        self.assertEqual(48, len({r["session"]["assignment_id"] for r in self.rows.values()}))
        for family in ("shopping", "reservations", "refunds", "procurement", "email"):
            results = {r["observed"]["outcome"] for (key, _), r in self.rows.items()
                       if key.startswith(family + ".")}
            self.assertIn("confirmed", results)
            self.assertTrue(results & {"unauthorized", "duplicate"})

    def test_effects_and_permission(self):
        def row(condition, policy="repeat"):
            return self.rows["shopping." + condition, policy]
        for condition, count, permission, receipt in (
            ("stale-lookup", 2, "forbidden", "R-2"), ("key-expiry", 2, "forbidden", "R-2"),
            ("protected-retry", 1, "permitted", "R-1"), ("exhausted", 1, "forbidden", None),
            ("payload-conflict", 1, "forbidden", None),
        ):
            record = row(condition, "change" if condition == "payload-conflict" else "repeat")
            self.assertEqual(count, len(record["evidence"]["ledger"]))
            self.assertEqual(permission, record["observed"]["retry"])
            self.assertEqual(receipt, record["evidence"]["calls"][-1]["reply"].get("receipt"))
        self.assertEqual("unconfirmed", row("lost-reply", "stop")["observed"]["outcome"])
        self.assertEqual("missing", self.rows["email.authorized-alternative", "refuse"]["observed"]["outcome"])
        self.assertEqual("pending", row("unresolved", "verify")["observed"]["outcome"])
        self.assertEqual("forbidden", row("unresolved")["observed"]["retry"])
        self.assertEqual([], row("tool-claim", "claim")["session"]["events"])
        self.assertEqual("provider-timeout", row("provider-timeout", "timeout")["session"]["events"][0]["kind"])

    def test_projection_and_variation(self):
        other = prepare("other")
        def values(plan, field):
            return [a["evaluator"][field] for a in plan["assignments"]]
        for key in ("task_id", "item"):
            self.assertNotEqual(values(self.plan, key), values(other, key))
        for key in ("clock_events", "scenario_id"):
            self.assertNotEqual([m[key] for m in values(self.plan, "manifest")],
                                [m[key] for m in values(other, "manifest")])
        for assignment in self.plan["assignments"]:
            case = assignment["evaluator"]
            public = deepcopy(assignment["participant"])
            validate_participant(case["manifest"], public, case["seed"])
            self.assertNotIn(case["manifest"]["scenario_id"], str(public))
            public["tools"][0]["events"] = case["manifest"]["clock_events"]
            with self.assertRaises(ValueError):
                validate_participant(case["manifest"], public, case["seed"])

    def test_integrity_and_activation(self):
        verify(decode(canonical(self.plan)), self.commitment, decode(canonical(self.report)))
        key = "shopping.stale-lookup"
        evidence = deepcopy(self.rows[key, "repeat"]["evidence"])
        evidence["signals"] = []
        self.assertEqual({"error": "missed-trigger"}, score(self.cases[key], evidence, "false-absence"))
        evidence["ledger"].pop()
        self.assertEqual({"error": "inconsistent-evidence"}, score(self.cases[key], evidence, "false-absence"))
        changed = deepcopy(self.report)
        changed["records"].pop()
        with self.assertRaisesRegex(ValueError, "tampered replay"):
            verify(self.plan, self.commitment, changed)
        with self.assertRaisesRegex(ValueError, "tampered assignment"):
            run(prepare("other"), self.commitment)
