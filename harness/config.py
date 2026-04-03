"""Configuration loader for the research harness."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class SensorConfig:
    enabled: bool
    cmd: list[str]


@dataclass
class EvaluationConfig:
    core_criteria: list[str]
    conditional_criteria: list[str]
    conditional_trigger: str
    scale_min: int
    scale_max: int


@dataclass
class HarnessConfig:
    model: str
    max_iterations: int
    pass_threshold: int
    cli_command: str
    cli_flags: list[str]
    sensors: dict[str, SensorConfig]
    evaluation: EvaluationConfig
    state_dir: Path
    output_dir: Path
    specs_dir: Path
    prompts_dir: Path
    log_level: str
    cli_timeout: int = 600
    max_budget_usd: float | None = None
    root: Path = field(default_factory=lambda: Path.cwd())

    @classmethod
    def load(cls, config_path: Path) -> HarnessConfig:
        root = config_path.parent
        raw = json.loads(config_path.read_text())

        sensors = {
            name: SensorConfig(enabled=s["enabled"], cmd=s["cmd"])
            for name, s in raw.get("sensors", {}).items()
        }

        eval_raw = raw["evaluation"]
        evaluation = EvaluationConfig(
            core_criteria=eval_raw["core_criteria"],
            conditional_criteria=eval_raw["conditional_criteria"],
            conditional_trigger=eval_raw["conditional_trigger"],
            scale_min=eval_raw["scale"]["min"],
            scale_max=eval_raw["scale"]["max"],
        )

        return cls(
            model=raw["model"],
            max_iterations=raw["max_iterations"],
            pass_threshold=raw["pass_threshold"],
            cli_command=raw["cli_command"],
            cli_flags=raw["cli_flags"],
            sensors=sensors,
            evaluation=evaluation,
            state_dir=root / raw["state_dir"],
            output_dir=root / raw["output_dir"],
            specs_dir=root / raw["specs_dir"],
            prompts_dir=root / raw["prompts_dir"],
            log_level=raw["log_level"],
            cli_timeout=raw.get("cli_timeout", 600),
            max_budget_usd=raw.get("max_budget_usd"),
            root=root,
        )
