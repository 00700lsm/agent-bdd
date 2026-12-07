import unittest

from agent_bdd.core import evaluate_predicate, validate_contract
from agent_bdd.context import ContextTrie


class PredicateTests(unittest.TestCase):
    def test_typed_predicate(self):
        self.assertTrue(evaluate_predicate({"db": {"connections": 12}}, {
            "field": "db.connections", "op": "lt", "value": 50
        }))

    def test_missing_field_fails_comparison(self):
        self.assertFalse(evaluate_predicate({}, {"field": "x", "op": "eq", "value": 1}))

    def test_unhashable_operator_is_reported_not_crashed(self):
        errors = validate_contract({
            "spec_version": 1, "id": "SAFE-002", "feature": "safe",
            "given": {"state": [{"field": "x", "op": [], "value": 1}]},
            "when": {"action": "noop"},
            "then": {"assertions": [], "on_violation": "block"},
        })
        self.assertTrue(any("unsupported operator" in error for error in errors))

    def test_expression_like_input_is_not_a_valid_predicate(self):
        errors = validate_contract({
            "spec_version": 1, "id": "SAFE-001", "feature": "safe",
            "given": {"state": [{"check": "__import__('os').system('x')"}]},
            "when": {"action": "noop"},
            "then": {"assertions": [], "on_violation": "block"},
        })
        self.assertTrue(any("field" in error for error in errors))


class ContextTrieTests(unittest.TestCase):
    def test_matching_prefix_rules_are_returned(self):
        trie = ContextTrie()
        trie.insert("src", {"name": "root"})
        trie.insert("src/legacy", {"name": "legacy"})
        trie.insert("docs", {"name": "docs"})
        self.assertEqual([x["name"] for x in trie.resolve("src/legacy/file.py")], ["root", "legacy"])
        self.assertEqual(trie.resolve("tests"), [])


if __name__ == "__main__":
    unittest.main()


class HardeningTests(unittest.TestCase):
    def test_boolean_is_not_equal_to_integer(self):
        self.assertFalse(evaluate_predicate({"x": True}, {"field": "x", "op": "eq", "value": 1}))

    def test_incompatible_types_do_not_compare(self):
        self.assertFalse(evaluate_predicate({"x": "10"}, {"field": "x", "op": "lt", "value": 20}))

    def test_scalar_does_not_support_contains(self):
        self.assertFalse(evaluate_predicate({"x": 10}, {"field": "x", "op": "contains", "value": 1}))

    def test_context_trie_rejects_parent_traversal(self):
        trie = ContextTrie()
        with self.assertRaises(ValueError):
            trie.insert("../outside", {"name": "unsafe"})
        with self.assertRaises(ValueError):
            trie.resolve("../outside/file.py")

    def test_context_trie_rejects_absolute_path(self):
        with self.assertRaises(ValueError):
            ContextTrie().resolve("/etc/passwd")
