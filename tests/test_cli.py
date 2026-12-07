import tempfile
import unittest
from pathlib import Path

from agent_bdd.cli import capture_incident, init_project, verify_project


class CliTests(unittest.TestCase):
    def test_init_is_non_destructive_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            existing = root / "AGENTS.md"
            existing.write_text("user content", encoding="utf-8")
            first = init_project(root)
            second = init_project(root)
            self.assertTrue(first)
            self.assertEqual(second, [])
            self.assertEqual(existing.read_text(encoding="utf-8"), "user content")

    def test_capture_creates_reviewable_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = capture_incident(Path(tmp), "A deployment was performed without approval")
            self.assertTrue(path.exists())
            self.assertIn("draft: true", path.read_text(encoding="utf-8"))

    def test_verify_example_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_project(root)
            errors, count = verify_project(root)
            self.assertEqual(errors, [])
            self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
