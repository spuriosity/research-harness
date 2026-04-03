"""Progress tracking across sessions via JSON ledger."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ProgressLedger:
    """Append-only ledger of completed and failed runs.

    Provides a session startup summary: what's been done, what's pending.
    """

    def __init__(self, state_dir: Path) -> None:
        self._path = state_dir / "progress.json"
        self._entries: list[dict[str, Any]] = []
        if self._path.exists():
            self._entries = json.loads(self._path.read_text())

    def record(self, run_id: str, spec_id: str, status: str, iterations: int, scores: dict[str, Any] | None = None) -> None:
        self._entries.append({
            "run_id": run_id,
            "spec_id": spec_id,
            "status": status,
            "iterations": iterations,
            "final_scores": scores,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        self._save()

    def summary(self) -> dict[str, Any]:
        completed = [e for e in self._entries if e["status"] == "complete"]
        failed = [e for e in self._entries if e["status"] == "failed"]
        return {
            "total_runs": len(self._entries),
            "completed": len(completed),
            "failed": len(failed),
            "last_run": self._entries[-1] if self._entries else None,
            "specs_completed": list({e["spec_id"] for e in completed}),
        }

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._entries, indent=2) + "\n")
