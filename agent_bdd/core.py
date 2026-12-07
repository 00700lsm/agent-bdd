"""BDD contract loading and deterministic predicate validation."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

SUPPORTED_OPERATORS = {"eq", "ne", "lt", "lte", "gt", "gte", "contains", "not_contains", "exists", "not_exists"}
ALLOWED_VIOLATIONS = {"block", "request_human_gate"}


class ContractError(ValueError):
    """Raised when a BDD contract is malformed or unsafe."""


def load_yaml(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as stream:
            return yaml.safe_load(stream)
    except yaml.YAMLError as exc:
        raise ContractError(f"{path}: invalid YAML: {exc}") from exc


def _validate_predicate(predicate: Any, location: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(predicate, dict):
        return [f"{location}: predicate must be a mapping"]
    field = predicate.get("field")
    operator = predicate.get("op")
    if not isinstance(field, str) or not re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*", field):
        errors.append(f"{location}: 'field' must be a safe dotted path")
    if not isinstance(operator, str) or operator not in SUPPORTED_OPERATORS:
        errors.append(f"{location}: unsupported operator {operator!r}")
    if isinstance(operator, str) and operator in {"exists", "not_exists"} and "value" in predicate:
        errors.append(f"{location}: operator {operator!r} does not accept 'value'")
    elif isinstance(operator, str) and operator not in {"exists", "not_exists"} and "value" not in predicate:
        errors.append(f"{location}: operator {operator!r} requires 'value'")
    unknown = set(predicate) - {"field", "op", "value"}
    if unknown:
        errors.append(f"{location}: unknown predicate keys: {sorted(unknown)}")
    return errors


def validate_contract(contract: Any, source: str = "<memory>") -> list[str]:
    """Validate structure only; never evaluates arbitrary expressions."""
    if not isinstance(contract, dict):
        return [f"{source}: contract root must be a mapping"]
    errors: list[str] = []
    if contract.get("spec_version") != 1:
        errors.append(f"{source}: spec_version must be 1")
    contract_id = contract.get("id")
    if not isinstance(contract_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{1,79}", contract_id):
        errors.append(f"{source}: id must be 2-80 safe characters")
    if not isinstance(contract.get("feature"), str) or not contract["feature"].strip():
        errors.append(f"{source}: feature must be a non-empty string")
    unknown_root = set(contract) - {"spec_version", "id", "feature", "description", "draft", "given", "when", "then"}
    if unknown_root:
        errors.append(f"{source}: unknown contract keys: {sorted(unknown_root)}")
    given = contract.get("given")
    if not isinstance(given, dict):
        errors.append(f"{source}: given must be a mapping")
    else:
        predicates = given.get("state", [])
        if not isinstance(predicates, list):
            errors.append(f"{source}: given.state must be a list")
        else:
            for index, predicate in enumerate(predicates):
                errors.extend(_validate_predicate(predicate, f"{source}: given.state[{index}]"))
    when = contract.get("when")
    if not isinstance(when, dict):
        errors.append(f"{source}: when must be a mapping")
    elif not isinstance(when.get("action"), (str, dict)):
        errors.append(f"{source}: when.action must be a string or mapping")
    then = contract.get("then")
    if not isinstance(then, dict):
        errors.append(f"{source}: then must be a mapping")
    else:
        assertions = then.get("assertions", [])
        if not isinstance(assertions, list):
            errors.append(f"{source}: then.assertions must be a list")
        else:
            for index, predicate in enumerate(assertions):
                errors.extend(_validate_predicate(predicate, f"{source}: then.assertions[{index}]"))
        policy = then.get("on_violation", "block")
        if not isinstance(policy, str) or policy not in ALLOWED_VIOLATIONS:
            errors.append(f"{source}: on_violation must be one of {sorted(ALLOWED_VIOLATIONS)}")
    return errors


def _lookup(state: Any, dotted_path: str) -> tuple[bool, Any]:
    current = state
    for part in dotted_path.split("."):
        if not isinstance(current, dict) or part not in current:
            return False, None
        current = current[part]
    return True, current


def evaluate_predicate(state: Any, predicate: dict[str, Any]) -> bool:
    """Evaluate a typed predicate against JSON-like state; no eval or code execution."""
    exists, actual = _lookup(state, predicate["field"])
    op = predicate["op"]
    if op == "exists":
        return exists
    if op == "not_exists":
        return not exists
    if not exists:
        return False
    expected = predicate["value"]
    try:
        if op == "eq": return type(actual) is type(expected) and actual == expected
        if op == "ne": return not (type(actual) is type(expected) and actual == expected)
        if op == "lt": return actual < expected
        if op == "lte": return actual <= expected
        if op == "gt": return actual > expected
        if op == "gte": return actual >= expected
        if op == "contains": return expected in actual
        if op == "not_contains": return expected not in actual
    except (TypeError, ValueError):
        return False
    return False


def evaluate_contract_state(contract: dict[str, Any], state: Any) -> list[str]:
    failures: list[str] = []
    for predicate in contract.get("given", {}).get("state", []):
        if not evaluate_predicate(state, predicate):
            failures.append(f"given predicate failed: {predicate}")
    for predicate in contract.get("then", {}).get("assertions", []):
        if not evaluate_predicate(state, predicate):
            failures.append(f"then predicate failed: {predicate}")
    return failures
