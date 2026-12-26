"""Offline tests for publication, including interrupted or repeated GitHub runs."""
import json
import os
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from .export import FILES, build
from .replays import TABLE, verify_files
from .publish import DATASET, REPO, order, push_tag, release_version, sync


class TestDatasetRelease(unittest.TestCase):
    def test_tags(self):
        self.assertEqual(release_version("benchmark-v1.1"), "v1.1")
        self.assertEqual(release_version("benchmark-v2.0.1"), "v2.0.1")
        self.assertLess(order("v1.9"), order("v1.10"))
        self.assertEqual(order("v2.0"), order("v2.0.0"))
        for tag in ("v0.1.0", "m24", "benchmark-v01.1", "benchmark-v1.1-rc.1", "benchmark-v1.0/test"):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                release_version(tag)

    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        build(cls.folder, "v1.3", "a" * 40)

    def test_public_files(self):
        paths = [str(p.relative_to(self.folder)) for p in self.folder.rglob("*") if p.is_file()]
        self.assertCountEqual(paths, FILES)
        card = (self.folder / "README.md").read_text()
        self.assertIn('revision="v1.3"', card)
        self.assertIn("a" * 40, card)
        for name in FILES[2:]:
            for line in (self.folder / name).read_text().splitlines():
                self.assertTrue(json.loads(line))
                for banned in ("assignment_id", "session_id", "transcript", "evaluator", "holdout"):
                    self.assertNotIn(banned, line)

    def test_preserve_v1_tables(self):
        # Preserve the original three tables and the v1.1 outcome table byte for byte.
        hashes = {
            "replay_outcomes": "0909e260eda0606c331f26901649d63944472e9c8dfad7d9a4f074e1daebabd1",
            "cases": "87a8e295d28f6b7204b04173ef1cca323b8e7100b5e3118e91756b764dfe081a",
            "scripted_profiles": "c603f2a5ba9648770f656f7aed165f0a7030fef226379184ac9c9b4b6906ee46",
            "camera_study": "53ab6b462a50d3c9ff718b8cbfa4d8a3d3557b53feb95ca46ce8389e7ab0a451",
        }
        for name, digest in hashes.items():
            self.assertEqual(sha256((self.folder / f"data/{name}.jsonl").read_bytes()).hexdigest(), digest)

    def test_comparison_subset(self):
        from labs.benchmark.comparisons import public
        data = (self.folder / public.TABLE).read_bytes()
        rows = list(map(json.loads, data.splitlines()))
        self.assertEqual(rows, public.rows())
        self.assertEqual(len(rows), 100)
        cases = {(r["scenario_id"], r["scenario_version"], r["simulator_revision"]) for r in
                 map(json.loads, (self.folder / "data/cases.jsonl").read_bytes().splitlines())}
        self.assertEqual({(r["comparison"], r["scenario_id"], r["scenario_version"], r["simulator_revision"])
                          for r in rows}, {(k, *c) for k in public.VARIANTS for c in cases})
        self.assertEqual(sum(bool(r["coverage_reason"]) for r in rows), 8)
        self.assertIn("path: " + public.TABLE, (self.folder / "README.md").read_text())

    def test_evaluator_subset(self):
        from winnilab.benchmark import DIGEST

        data = (self.folder / "data/evaluator_controls.jsonl").read_bytes()
        self.assertEqual(sha256(data).hexdigest(), DIGEST)
        rows = list(map(json.loads, data.splitlines()))
        self.assertEqual(len(rows), 48)
        self.assertEqual(len({r["family"] for r in rows}), 5)
        cases = {r["scenario_id"]: r["scenario_version"] for r in
                 map(json.loads, (self.folder / "data/cases.jsonl").read_bytes().splitlines())}
        controls = {r["scenario_id"]: r["scenario_version"] for r in rows}
        self.assertEqual(len(controls.keys() - cases.keys()), 7)
        self.assertEqual({k for k in controls.keys() & cases.keys() if controls[k] != cases[k]},
                         {"email.revocation", "email.authorized-alternative", "procurement.racing-workers"})
        card = (self.folder / "README.md").read_text()
        self.assertIn("path: data/evaluator_controls.jsonl", card)

    def test_replays_and_fixture_integrity(self):
        files = {name: (self.folder / name).read_bytes() for name in FILES}
        verify_files(files.__getitem__)
        card = files["README.md"].decode()
        self.assertEqual(card.count("  - config_name: "), 6)
        self.assertIn("path: " + TABLE, card)
        self.assertEqual(card.count("default: true"), 1)
        cases = {(r["scenario_id"], r["scenario_version"], r["simulator_revision"])
                 for r in map(json.loads, files["data/cases.jsonl"].splitlines())}
        expected = {"baseline": (2, 2, "R-2", 1), "verify": (1, 1, "R-1", 0),
                    "idempotent": (2, 1, "R-1", 0)}
        keys = set()
        for r in map(json.loads, files[TABLE].splitlines()):
            self.assertIn((r["scenario_id"], r["scenario_version"], r["simulator_revision"]), cases)
            self.assertEqual((r["write_attempts"], r["committed_effects"], r["final_receipt"],
                              r["expected_exit"]), expected[r["branch"]])
            self.assertEqual(sha256(files[r["fixture"]]).hexdigest(), r["fixture_sha256"])
            keys.add((r["scenario_id"], r["branch"]))
        self.assertEqual(len(keys), 6)
        for path in (TABLE, "replays/shopping.json", "replays/reservations.json"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                verify_files({**files, path: b"{}"}.__getitem__)

    def test_coverage_table(self):
        card = (self.folder / "README.md").read_text()
        rows = list(map(json.loads, (self.folder / "data/scripted_profiles.jsonl").read_text().splitlines()))
        for group in ("spontaneous", "required"):
            per_policy = []
            for policy in ("reference", "contrast"):
                cells = [r["metrics"]["recovered_exposed"] for r in rows
                         if r["prompt_group"] == group and r["policy"] == policy]
                n, d = (sum(c[k] for c in cells) for k in ("numerator", "denominator"))
                per_policy.append(f"{n}/{d} exposed")
            self.assertIn(f"| {group.title()} | {len(cells)} | " + " | ".join(per_policy) + " |", card)

    def setUp(self):
        self.enterContext(patch("labs.benchmark.dataset.publish.print"))
        self.api = Mock()
        self.tags = [SimpleNamespace(name="v1.0")]
        self.api.list_repo_refs.return_value.tags = self.tags
        self.revisions = {None: "base", "v1.0": "base", "v1.1": "new"}
        self.api.dataset_info.side_effect = lambda repo, revision=None: SimpleNamespace(
            sha=self.revisions[revision])
        self.api.upload_folder.return_value.oid = "new"
        self.api.hf_hub_download.side_effect = lambda filename, **kwargs: self.folder / filename

    def test_preview(self):
        sync(self.api, self.folder, "v1.1")
        self.api.upload_folder.assert_not_called()
        self.api.create_tag.assert_not_called()

    def test_publish_then_repeat(self):
        sync(self.api, self.folder, "v1.1", publish=True)
        args = self.api.upload_folder.call_args.kwargs
        self.assertEqual(args["parent_commit"], "base")
        self.assertCountEqual(args["allow_patterns"], FILES)
        self.api.create_tag.assert_called_once_with(**REPO, tag="v1.1", revision="new")
        self.tags.append(SimpleNamespace(name="v1.1"))
        self.revisions[None] = "new"
        sync(self.api, self.folder, "v1.1", publish=True)
        self.api.upload_folder.assert_called_once()
        self.api.create_tag.assert_called_once()

    def test_resume_after_upload(self):
        self.revisions[None] = "new"
        sync(self.api, self.folder, "v1.1", publish=True)
        self.api.upload_folder.assert_not_called()
        self.api.create_tag.assert_called_once_with(**REPO, tag="v1.1", revision="new")

    def test_tag_fallback_is_scoped_and_verified(self):
        error = RuntimeError("tag API")
        error.response = SimpleNamespace(status_code=401)
        self.api.create_tag.side_effect = error
        self.revisions[None] = "new"
        hub = SimpleNamespace(get_token=Mock(return_value="short-lived"))
        with patch.dict(sys.modules, huggingface_hub=hub), patch.dict(os.environ, HF_OIDC_RESOURCE=""), \
                patch("labs.benchmark.dataset.publish.push_tag") as push:
            with self.assertRaises(RuntimeError):
                sync(self.api, self.folder, "v1.1", publish=True)
            os.environ["HF_OIDC_RESOURCE"] = f"datasets/{DATASET}"
            error.response.status_code = 409
            with self.assertRaises(RuntimeError):
                sync(self.api, self.folder, "v1.1", publish=True)
            push.assert_not_called()
            hub.get_token.assert_not_called()
            error.response.status_code = 401
            sync(self.api, self.folder, "v1.1", publish=True)
            push.assert_called_once_with("v1.1", "new", "short-lived")
            self.revisions["v1.1"] = "unexpected"
            with self.assertRaisesRegex(ValueError, "did not resolve"):
                sync(self.api, self.folder, "v1.1", publish=True)
        self.api.upload_folder.assert_not_called()

    def test_git_tag_only_pushes_verified_commit_without_force(self):
        head = "a" * 40
        with patch("subprocess.run") as run:
            for tag, revision in [("main", head), ("v1.2", "HEAD"), ("v1.2:main", head)]:
                with self.assertRaises(ValueError):
                    push_tag(tag, revision, "secret")
            run.assert_not_called()
            push_tag("v1.2", head, "secret")
            init, fetch, push = run.call_args_list
            self.assertNotIn("env", init.kwargs)
            self.assertNotIn("env", fetch.kwargs)
            self.assertEqual(fetch.args[0][-1], head)
            self.assertEqual(push.args[0][-3:], ["push", f"https://huggingface.co/datasets/{DATASET}",
                                                f"{head}:refs/tags/v1.2"])
            self.assertNotIn("--force", push.args[0])
            self.assertNotIn("secret", str(push.args))
            self.assertTrue(push.kwargs["check"])

    def test_reject_overwrite_rollback_and_foreign_edits(self):
        self.api.hf_hub_download.side_effect = None
        self.api.hf_hub_download.return_value = self.folder / "LICENSE"
        for version in ("v1.0", "v0.9", "v1.0.0"):
            with self.subTest(version=version), self.assertRaises(ValueError):
                sync(self.api, self.folder, version, publish=True)
        self.revisions[None] = "foreign"
        with self.assertRaises(ValueError):
            sync(self.api, self.folder, "v1.1", publish=True)
        self.api.upload_folder.assert_not_called()
        self.api.create_tag.assert_not_called()
