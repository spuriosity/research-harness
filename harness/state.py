"""JSON-based state management for harness runs."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class RunState:
    """Tracks a single research run: iterations, scores, and artifacts."""

    def __init__(self, run_id: str, spec_id: str, state_dir: Path) -> None:
        self.run_id = run_id
        self.spec_id = spec_id
        self._path = state_dir / f"{run_id}.json"
        self._data: dict[str, Any] = {
            "run_id": run_id,
            "spec_id": spec_id,
            "status": "pending",
            "created_at": _now(),
            "updated_at": _now(),
            "iterations": [],
            "final_result": None,
        }
        state_dir.mkdir(parents=True, exist_ok=True)
        self._save()

    def record_iteration(
        self,
        iteration: int,
        generator_output_path: str,
        evaluator_output_path: str,
        scores: dict[str, Any],
        passed: bool,
        sensor_results: dict[str, Any] | None = None,
    ) -> None:
        self._data["iterations"].append({
            "iteration": iteration,
            "timestamp": _now(),
            "generator_output": generator_output_path,
            "evaluator_output": evaluator_output_path,
            "scores": scores,
            "passed": passed,
            "sensor_results": sensor_results or {},
        })
        self._data["status"] = "passed" if passed else "in_progress"
        self._data["updated_at"] = _now()
        self._save()

    def mark_complete(self, final_output_path: str) -> None:
        self._data["status"] = "complete"
        self._data["final_result"] = final_output_path
        self._data["updated_at"] = _now()
        self._save()

    def mark_failed(self, reason: str) -> None:
        self._data["status"] = "failed"
        self._data["failure_reason"] = reason
        self._data["updated_at"] = _now()
        self._save()

    @property
    def iteration_count(self) -> int:
        return len(self._data["iterations"])

    @property
    def status(self) -> str:
        return self._data["status"]

    @classmethod
    def load(cls, path: Path) -> RunState:
        data = json.loads(path.read_text())
        instance = object.__new__(cls)
        instance.run_id = data["run_id"]
        instance.spec_id = data["spec_id"]
        instance._path = path
        instance._data = data
        return instance

    def _save(self) -> None:
        self._path.write_text(json.dumps(self._data, indent=2) + "\n")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
