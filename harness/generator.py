"""Generator agent: produces research output from a spec."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from harness.cli_runner import invoke_claude
from harness.config import HarnessConfig

logger = logging.getLogger(__name__)


def run_generator(
    config: HarnessConfig,
    spec: dict[str, Any],
    iteration: int,
    prior_feedback: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Invoke the generator agent and return its research output.

    Args:
        config: Harness configuration.
        spec: The feature spec JSON.
        iteration: Current iteration number (1-indexed).
        prior_feedback: Evaluator feedback from the previous iteration, if any.

    Returns:
        Parsed research output from the generator.
    """
    system_prompt = (config.prompts_dir / "generator_system.md").read_text()

    user_prompt = _build_user_prompt(spec, iteration, prior_feedback)

    logger.info("Generator iteration %d for spec %s", iteration, spec["id"])
    return invoke_claude(config, system_prompt, user_prompt)


def _build_user_prompt(
    spec: dict[str, Any],
    iteration: int,
    prior_feedback: dict[str, Any] | None,
) -> str:
    parts: list[str] = []

    parts.append(f"## Research Task (Iteration {iteration})\n")
    parts.append(f"**Title**: {spec['title']}\n")
    parts.append(f"**Description**: {spec['description']}\n")

    parts.append("## Feature Specification\n")
    parts.append("```json")
    parts.append(json.dumps(spec["features"], indent=2))
    parts.append("```\n")

    if spec.get("constraints"):
        parts.append("## Constraints\n")
        for c in spec["constraints"]:
            parts.append(f"- {c}")
        parts.append("")

    if prior_feedback:
        parts.append("## Evaluator Feedback from Previous Iteration\n")
        parts.append("Address ALL blocking issues before anything else.\n")
        parts.append("```json")
        parts.append(json.dumps(prior_feedback, indent=2))
        parts.append("```\n")
        if prior_feedback.get("iteration_guidance"):
            parts.append(f"**Priority guidance**: {prior_feedback['iteration_guidance']}\n")

    parts.append("Produce your research output as a single valid JSON object.")
    return "\n".join(parts)
