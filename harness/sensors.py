"""Feedback sensors: linter and type-checker invocation."""

from __future__ import annotations

import json
import logging
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness.config import HarnessConfig, SensorConfig

logger = logging.getLogger(__name__)


@dataclass
class SensorResult:
    name: str
    passed: bool
    issues: list[dict[str, Any]]
    raw_output: str


def run_sensors(config: HarnessConfig, target_path: Path) -> list[SensorResult]:
    """Run all enabled sensors against the target path."""
    results: list[SensorResult] = []
    for name, sensor_cfg in config.sensors.items():
        if not sensor_cfg.enabled:
            continue
        result = _run_sensor(name, sensor_cfg, target_path)
        results.append(result)
    return results


def _run_sensor(name: str, cfg: SensorConfig, target: Path) -> SensorResult:
    cmd = [*cfg.cmd, str(target)]
    logger.info("Running sensor %s: %s", name, " ".join(cmd))

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except FileNotFoundError:
        logger.warning("Sensor %s not found — skipping", name)
        return SensorResult(name=name, passed=True, issues=[], raw_output=f"{name} not installed")
    except subprocess.TimeoutExpired:
        logger.warning("Sensor %s timed out", name)
        return SensorResult(name=name, passed=False, issues=[{"error": "timeout"}], raw_output="timeout")

    passed = proc.returncode == 0
    issues = _parse_sensor_output(name, proc.stdout)

    return SensorResult(
        name=name,
        passed=passed,
        issues=issues,
        raw_output=proc.stdout[:5000],
    )


def _parse_sensor_output(name: str, stdout: str) -> list[dict[str, Any]]:
    """Best-effort parse of sensor JSON output."""
    if not stdout.strip():
        return []
    try:
        data = json.loads(stdout)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            # ruff returns a list at top level; pyright nests under "diagnostics"
            return data.get("generalDiagnostics", data.get("diagnostics", [data]))
        return [data]
    except json.JSONDecodeError:
        return [{"raw": line} for line in stdout.strip().splitlines()[:20]]
