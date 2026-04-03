"""Session manager: orchestrates the generator-evaluator loop."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any
from uuid import uuid4

from harness.config import HarnessConfig
from harness.evaluator import check_pass, run_evaluator
from harness.generator import run_generator
from harness.sensors import run_sensors
from harness.state import RunState

logger = logging.getLogger(__name__)


def run_session(config: HarnessConfig, spec_path: Path) -> RunState:
    """Execute a full generator-evaluator loop for a spec.

    Returns the final RunState with all iteration history.
    """
    spec = json.loads(spec_path.read_text())
    run_id = f"{spec['id']}_{uuid4().hex[:8]}"

    config.output_dir.mkdir(parents=True, exist_ok=True)
    state = RunState(run_id=run_id, spec_id=spec["id"], state_dir=config.state_dir)

    logger.info("Starting session %s for spec %s", run_id, spec["id"])

    prior_feedback: dict[str, Any] | None = None

    for iteration in range(1, config.max_iterations + 1):
        logger.info("=== Iteration %d/%d ===", iteration, config.max_iterations)

        # --- Generator ---
        gen_output = run_generator(config, spec, iteration, prior_feedback)
        gen_path = config.output_dir / f"{run_id}_gen_iter{iteration}.json"
        gen_path.write_text(json.dumps(gen_output, indent=2) + "\n")

        # --- Sensors (run on any code artifacts if present) ---
        sensor_results = {}
        code_artifacts = _find_code_artifacts(gen_output, config.output_dir)
        if code_artifacts:
            for artifact in code_artifacts:
                results = run_sensors(config, artifact)
                sensor_results[str(artifact)] = [
                    {"name": r.name, "passed": r.passed, "issues": r.issues}
                    for r in results
                ]

        # --- Evaluator ---
        eval_output = run_evaluator(config, spec, gen_output, iteration)
        eval_path = config.output_dir / f"{run_id}_eval_iter{iteration}.json"
        eval_path.write_text(json.dumps(eval_output, indent=2) + "\n")

        passed = check_pass(config, eval_output)
        scores = eval_output.get("scores", {})

        state.record_iteration(
            iteration=iteration,
            generator_output_path=str(gen_path),
            evaluator_output_path=str(eval_path),
            scores=scores,
            passed=passed,
            sensor_results=sensor_results,
        )

        _log_scores(iteration, scores, passed)

        if passed:
            logger.info("Evaluation PASSED at iteration %d", iteration)
            final_path = config.output_dir / f"{run_id}_final.json"
            final_path.write_text(json.dumps(gen_output, indent=2) + "\n")
            state.mark_complete(str(final_path))
            return state

        # Feed evaluator output back to the generator
        prior_feedback = eval_output

    logger.warning("Max iterations (%d) reached without passing", config.max_iterations)
    state.mark_failed(f"Did not pass after {config.max_iterations} iterations")
    return state


def _find_code_artifacts(gen_output: dict[str, Any], output_dir: Path) -> list[Path]:
    """Extract paths to any code files the generator may have produced."""
    artifacts: list[Path] = []
    for rec in gen_output.get("implementation_recommendations", []):
        code_path = rec.get("code_artifact")
        if code_path:
            p = Path(code_path)
            if p.exists() and p.suffix in {".py", ".ts", ".js"}:
                artifacts.append(p)
    return artifacts


def _log_scores(iteration: int, scores: dict[str, Any], passed: bool) -> None:
    parts = []
    for name, entry in scores.items():
        score = entry.get("score")
        if score is not None:
            parts.append(f"{name}={score}")
    verdict = "PASS" if passed else "FAIL"
    logger.info("Iteration %d scores: %s [%s]", iteration, ", ".join(parts), verdict)
