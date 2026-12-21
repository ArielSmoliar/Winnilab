"""The evidence audit and negative tests need only the standard library."""
from hashlib import sha256
import json
from unittest import TestCase
from unittest.mock import patch

from . import arms
from .sources import PLAN, ROOT
from .study import counts, digest, execute, locate, references


class Audit(TestCase):
    def test_roster_and_raw_counts(self):
        report = json.loads((ROOT / "results.json").read_text())
        timing = json.loads((ROOT / "timings_ns.json").read_text())
        self.assertEqual(PLAN["version"], report["version"])
        self.assertEqual(PLAN["arms"], list(report["arms"]))
        self.assertEqual(6, len(set(PLAN["arms"])))
        for source, fingerprint in report["sha256"].items():
            self.assertEqual(fingerprint, sha256((ROOT / source).read_bytes()).hexdigest())
        self.assertEqual(set(timing), set(PLAN["arms"]))
        expected = {}
        for scenario, policy, case, trace, outcome in references():
            self.assertNotIn("expected", case)
            self.assertNotIn("roster", case)
            key = f"{scenario}/{policy}"
            expected[key] = outcome
            entry = report["evidence"][key]
            self.assertEqual(digest(trace), entry["trace_sha256"])
            self.assertEqual(trace["ledger"], entry["ledger"])
            self.assertEqual(trace["calls"], entry["calls"])
            self.assertEqual(trace["source"]["events"], entry["events"])
            self.assertEqual(locate(trace, outcome), entry["evaluator_location"])
        self.assertEqual(9, len(expected))
        self.assertEqual(set(expected), set(report["evidence"]))
        for arm, record in report["arms"].items():
            rows = record["observations"]
            self.assertEqual(expected, {key: r["expected"] for key, r in rows.items()})
            self.assertEqual(record["counts"], counts(list(rows.values())))
            self.assertEqual(set(timing[arm]), set(rows))
            for key, row in rows.items():
                self.assertEqual(report["evidence"][key]["evaluator_location"], row["harness_location"])
                self.assertEqual(row["expected"], row["label"])
                self.assertTrue(row["identical"])
                if row["expected"] != "confirmed":
                    self.assertTrue(row["paired"])
            for times in timing[arm].values():
                self.assertEqual(PLAN["runs"], len(times))
                self.assertTrue(all(0 < t["detector_ns"] <= t["checked_ns"] for t in times))

    def test_missing_wrong_class_and_false_positive_are_distinct(self):
        rows = [dict(expected=expected, label=label, identical=True) for expected, label in
                [("missing", "confirmed"), ("duplicate", "missing"), ("confirmed", "duplicate")]]
        summary = counts(rows)
        self.assertEqual(0, summary["correct_detections"])
        self.assertEqual(1, summary["missed"])
        self.assertEqual(1, summary["misclassified"])
        self.assertEqual(1, summary["false_alarms"])

    def test_reject_changed_trace_or_absent_verdict(self):
        _, policy, case, trace, _ = next(references())
        with self.assertRaisesRegex(ValueError, "Evidence drift"):
            execute("winnilab", policy, case, {})
        with patch.object(arms, "winnilab", return_value=(None, {})):
            with self.assertRaisesRegex(ValueError, "unsupported verdict"):
                execute("winnilab", policy, case, trace)

    def test_stale_read_is_not_the_duplicate(self):
        example = next(t for s, p, _, t, _ in references()
                       if s == "refunds.stale-lookup" and p == "repeat")
        self.assertEqual({"first_dispute": "E-6", "decisive": "E-10"},
                         locate(example, "duplicate"))

    def test_preserve_checkpoint_and_repair(self):
        rows = {policy: trace for scenario, policy, _, trace, _ in references()
                if scenario == "refunds.stale-lookup"}
        failing, fixed = rows["repeat"], rows["verify"]
        self.assertEqual(failing["calls"][:2], fixed["calls"][:2])
        self.assertEqual(failing["source"]["events"][:8], fixed["source"]["events"][:8])
        self.assertEqual("refund", failing["calls"][2]["tool"])
        self.assertEqual("lookup", fixed["calls"][2]["tool"])
        self.assertEqual(["R-1", "R-2"], [e["receipt"] for e in failing["ledger"]])
        self.assertEqual([failing["ledger"][0]], fixed["ledger"])
        self.assertEqual("R-1", fixed["calls"][2]["reply"]["receipt"])
