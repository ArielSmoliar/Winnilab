"""Offline tests for publication, including interrupted or repeated GitHub runs."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from .export import FILES, build
from .publish import REPO, order, release_version, sync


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
        build(cls.folder, "v1.1", "a" * 40)

    def test_public_files(self):
        paths = [str(p.relative_to(self.folder)) for p in self.folder.rglob("*") if p.is_file()]
        self.assertCountEqual(paths, FILES)
        card = (self.folder / "README.md").read_text()
        self.assertIn('revision="v1.1"', card)
        self.assertIn("a" * 40, card)
        for name in FILES[2:]:
            for line in (self.folder / name).read_text().splitlines():
                self.assertTrue(json.loads(line))
                for banned in ("assignment_id", "session_id", "transcript", "evaluator", "holdout"):
                    self.assertNotIn(banned, line)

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
