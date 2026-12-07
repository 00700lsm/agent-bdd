"""Append-only JSON Lines execution ledger."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def append_record(project_root: Path, record: dict[str, Any]) -> Path:
    ledger_dir = project_root / ".harness" / "03_LEDGER"
    ledger_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = ledger_dir / "executions.jsonl"
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(), **record}
    with ledger_path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return ledger_path
