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


class HardeningCliTests(unittest.TestCase):
    def test_null_state_is_not_silently_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_project(root)
            state = root / "state.json"
            state.write_text("null", encoding="utf-8")
            errors, _ = verify_project(root, state)
            self.assertTrue(any("root must be an object" in error for error in errors))

    def test_empty_contract_directory_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_project(root)
            (root / ".harness/02_BEHAVIORS/example.bdd.yaml").unlink()
            errors, count = verify_project(root)
            self.assertEqual(count, 0)
            self.assertTrue(any("No BDD contracts found" in error for error in errors))

    def test_missing_behavior_directory_is_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            errors, count = verify_project(root)
            self.assertEqual(count, 0)
            self.assertTrue(errors)
            self.assertTrue((root / ".harness/03_LEDGER/executions.jsonl").exists())


class InvalidContextCliTests(unittest.TestCase):
    def test_invalid_context_path_is_reported_and_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_project(root)
            rule = root / ".harness/01_CONTEXT_TRIE/unsafe.yaml"
            rule.write_text("scope: ../outside\nconstraints: []\n", encoding="utf-8")
            errors, _ = verify_project(root)
            self.assertTrue(any(".." in error for error in errors))
            ledger = root / ".harness/03_LEDGER/executions.jsonl"
            self.assertTrue(ledger.exists())
