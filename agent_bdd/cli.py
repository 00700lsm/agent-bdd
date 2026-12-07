"""Command-line interface for the BDD harness."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

from . import __version__
from .context import load_context_trie
from .core import ContractError, evaluate_contract_state, load_yaml, validate_contract
from .ledger import append_record

TEMPLATES = {
    ".harness/00_INVARIANTS.md": """# Invariants

- 사용자 승인 없이 파괴적이거나 외부에 영향을 주는 작업을 실행하지 않습니다.
- 검증하지 않은 결과를 성공으로 보고하지 않습니다.
- 이 파일의 규칙은 작업별 BDD 계약보다 우선합니다.
""",
    ".harness/01_CONTEXT_TRIE/README.md": """# Context Trie

경로 범위별 예외 규칙을 YAML로 기록합니다.

```yaml
scope: src/legacy
risk_level: guarded
constraints:
  - "공개 인터페이스를 임의로 변경하지 않는다."
```
""",
    ".harness/02_BEHAVIORS/example.bdd.yaml": """spec_version: 1
id: EXAMPLE-001
feature: Example behavior contract
given:
  state:
    - field: workspace.clean
      op: eq
      value: true
when:
  action: "modify a project file"
then:
  assertions:
    - field: checks.tests_passed
      op: eq
      value: true
  on_violation: block
""",
    "AGENTS.md": """# Harness instructions

Inspect `.harness/00_INVARIANTS.md` and the relevant BDD contract before changing files.
Load only path-matching rules from `.harness/01_CONTEXT_TRIE/`.
BDD contracts define expected behavior, not execution permission.
Never execute expressions embedded in YAML. Record verification outcomes in `.harness/03_LEDGER/`.
""",
}


def init_project(root: Path) -> list[Path]:
    root = root.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    created = []
    for relative, content in TEMPLATES.items():
        target = root / relative
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        created.append(target)
    (root / ".harness/03_LEDGER").mkdir(parents=True, exist_ok=True)
    return created


def capture_incident(root: Path, incident: str, contract_id: str | None = None) -> Path:
    root = root.expanduser().resolve()
    folder = root / ".harness/02_BEHAVIORS"
    folder.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", (contract_id or incident).strip()).strip("-").lower()[:48] or "incident"
    identifier = contract_id or f"INCIDENT-{slug}"
    target = folder / f"{slug}.bdd.yaml"
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite existing contract: {target}")
    draft = {
        "spec_version": 1, "id": identifier, "feature": "Incident-derived behavior (draft)",
        "description": incident, "draft": True, "given": {"state": []},
        "when": {"action": "DEFINE_THE_EXPECTED_ACTION"},
        "then": {"assertions": [], "on_violation": "block"},
    }
    target.write_text(yaml.safe_dump(draft, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return target


def verify_project(root: Path, state_path: Path | None = None) -> tuple[list[str], int]:
    root = root.expanduser().resolve()
    folder = root / ".harness/02_BEHAVIORS"
    errors: list[str] = []
    contracts: list[tuple[Path, dict]] = []
    seen: set[str] = set()

    if not folder.is_dir():
        errors.append(f"Missing behavior directory: {folder}")
        paths: list[Path] = []
    else:
        paths = sorted(folder.rglob("*.bdd.yaml")) + sorted(folder.rglob("*.bdd.yml"))
        if not paths:
            errors.append(f"No BDD contracts found in: {folder}")

    for path in paths:
        try:
            contract = load_yaml(path)
        except ContractError as exc:
            errors.append(str(exc))
            continue
        problems = validate_contract(contract, str(path.relative_to(root)))
        errors.extend(problems)
        if not problems and isinstance(contract, dict):
            if contract["id"] in seen:
                errors.append(f"{path}: duplicate contract id {contract['id']!r}")
            seen.add(contract["id"])
            contracts.append((path, contract))

    state = None
    state_loaded = False
    if state_path is not None:
        resolved_state_path = state_path.expanduser().resolve()
        try:
            state = json.loads(resolved_state_path.read_text(encoding="utf-8"))
            if not isinstance(state, dict):
                errors.append(f"State JSON root must be an object: {resolved_state_path}")
            else:
                state_loaded = True
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            errors.append(f"Cannot read state JSON {resolved_state_path}: {exc}")

    if state_loaded:
        for path, contract in contracts:
            errors.extend(
                f"{path.relative_to(root)}: {failure}"
                for failure in evaluate_contract_state(contract, state)
            )

    try:
        load_context_trie(root)
    except ContractError as exc:
        errors.append(str(exc))

    append_record(root, {
        "command": "verify",
        "contracts_checked": len(contracts),
        "state_supplied": state_path is not None,
        "state_loaded": state_loaded,
        "status": "failed" if errors else "passed",
        "errors": errors,
    })
    return errors, len(contracts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="harness", description="Project-mounted BDD harness")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="initialize .harness/ in a project")
    init.add_argument("path", nargs="?", default=".")
    capture = commands.add_parser("capture", help="create a draft contract from an incident")
    capture.add_argument("--from-incident", required=True)
    capture.add_argument("--id")
    capture.add_argument("--path", default=".")
    verify = commands.add_parser("verify", help="validate BDD contracts")
    verify.add_argument("path", nargs="?", default=".")
    verify.add_argument("--state", type=Path)
    context = commands.add_parser("context", help="resolve context rules for a target path")
    context.add_argument("target")
    context.add_argument("--path", default=".")
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            created = init_project(Path(args.path))
            print(f"Initialized harness in {Path(args.path).resolve()}")
            for path in created:
                print(f"  created {path}")
            if not created:
                print("  no files created; existing files were preserved")
            return 0
        if args.command == "capture":
            target = capture_incident(Path(args.path), args.from_incident, args.id)
            print(f"Draft contract created: {target}")
            print("Review and complete Given/When/Then before relying on this draft.")
            return 0
        if args.command == "verify":
            errors, count = verify_project(Path(args.path), args.state)
            if errors:
                print(f"Verification failed ({len(errors)} issue(s), {count} contract(s))", file=sys.stderr)
                print("\n".join(f"- {e}" for e in errors), file=sys.stderr)
                return 1
            print(f"Verification passed: {count} contract(s).")
            if args.state is None:
                print("Structural validation only; runtime predicates were not evaluated.")
            return 0
        trie = load_context_trie(Path(args.path).resolve())
        print(json.dumps(trie.resolve(args.target), ensure_ascii=False, indent=2))
        return 0
    except (ContractError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
