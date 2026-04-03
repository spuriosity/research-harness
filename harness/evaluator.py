"""Evaluator agent: scores research output against criteria."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from harness.cli_runner import invoke_claude
from harness.config import HarnessConfig

logger = logging.getLogger(__name__)


def run_evaluator(
    config: HarnessConfig,
    spec: dict[str, Any],
    generator_output: dict[str, Any],
    iteration: int,
) -> dict[str, Any]:
    """Invoke the evaluator agent and return its scoring.

    Args:
        config: Harness configuration.
        spec: The feature spec JSON (for cross-referencing coverage).
        generator_output: The generator's research output to evaluate.
        iteration: Current iteration number.

    Returns:
        Parsed evaluation result with scores and feedback.
    """
    system_prompt = (config.prompts_dir / "evaluator_system.md").read_text()
    user_prompt = _build_eval_prompt(config, spec, generator_output, iteration)

    logger.info("Evaluator scoring iteration %d for spec %s", iteration, spec["id"])
    return invoke_claude(config, system_prompt, user_prompt)


def _build_eval_prompt(
    config: HarnessConfig,
    spec: dict[str, Any],
    output: dict[str, Any],
    iteration: int,
) -> str:
    has_impl_recs = bool(output.get("implementation_recommendations"))
    active_criteria = list(config.evaluation.core_criteria)
    if has_impl_recs:
        active_criteria.extend(config.evaluation.conditional_criteria)

    parts: list[str] = []

    parts.append(f"## Evaluation Pass (Iteration {iteration})\n")
    parts.append(f"**Pass threshold**: {config.pass_threshold}/{config.evaluation.scale_max}\n")
    parts.append(f"**Active criteria**: {', '.join(active_criteria)}\n")

    if has_impl_recs:
        parts.append("Implementation recommendations are present — score production_readiness and security.\n")
    else:
        parts.append("No implementation recommendations — skip production_readiness and security (set score to null).\n")

    parts.append("## Feature Specification\n```json")
    parts.append(json.dumps(spec["features"], indent=2))
    parts.append("```\n")

    parts.append("## Generator Output to Evaluate\n```json")
    parts.append(json.dumps(output, indent=2))
    parts.append("```\n")

    parts.append("Score the output and produce your evaluation as a single valid JSON object.")
    return "\n".join(parts)


def check_pass(
    config: HarnessConfig,
    eval_result: dict[str, Any],
) -> bool:
    """Determine whether the evaluation meets the pass threshold."""
    scores = eval_result.get("scores", {})
    for criterion in config.evaluation.core_criteria:
        entry = scores.get(criterion, {})
        score = entry.get("score")
        if score is None or score < config.pass_threshold:
            return False

    # Conditional criteria only checked if scored (not null)
    for criterion in config.evaluation.conditional_criteria:
        entry = scores.get(criterion, {})
        score = entry.get("score")
        if score is not None and score < config.pass_threshold:
            return False

    return True
