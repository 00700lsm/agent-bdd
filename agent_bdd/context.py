"""Path-scoped context lookup using a deterministic prefix trie."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .core import ContractError, load_yaml


@dataclass
class TrieNode:
    children: dict[str, "TrieNode"] = field(default_factory=dict)
    rules: list[dict[str, Any]] = field(default_factory=list)


class ContextTrie:
    def __init__(self) -> None:
        self.root = TrieNode()

    def insert(self, scope: str, rule: dict[str, Any]) -> None:
        node = self.root
        for segment in _segments(scope):
            node = node.children.setdefault(segment, TrieNode())
        node.rules.append(rule)

    def resolve(self, target: str) -> list[dict[str, Any]]:
        node = self.root
        matches = list(node.rules)
        for segment in _segments(target):
            node = node.children.get(segment)
            if node is None:
                break
            matches.extend(node.rules)
        return matches


def _segments(value: str) -> list[str]:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("target path must be a non-empty relative path")
    normalized = value.replace("\\", "/")
    if normalized.startswith("/") or (len(normalized) > 1 and normalized[1] == ":"):
        raise ValueError(f"absolute paths are not allowed: {value!r}")
    parts = normalized.strip("/").split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError(f"path must not contain empty, '.' or '..' segments: {value!r}")
    return parts


def load_context_trie(project_root: Path) -> ContextTrie:
    trie = ContextTrie()
    context_dir = project_root / ".harness" / "01_CONTEXT_TRIE"
    if not context_dir.exists():
        return trie
    paths = sorted(context_dir.rglob("*.yaml")) + sorted(context_dir.rglob("*.yml"))
    for path in paths:
        data = load_yaml(path)
        if not isinstance(data, dict):
            raise ContractError(f"{path}: context rule must be a mapping")
        scope = data.get("scope")
        if not isinstance(scope, str) or not scope.strip():
            raise ContractError(f"{path}: scope must be a non-empty path prefix")
        try:
            trie.insert(scope, data)
        except ValueError as exc:
            raise ContractError(f"{path}: {exc}") from exc
    return trie
