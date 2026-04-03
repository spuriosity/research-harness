#!/usr/bin/env python3
"""Entry point for the research harness.

Usage:
    python run.py specs/sample_task.json
    python run.py specs/sample_task.json --max-iterations 3
    python run.py --status
    python run.py --list-specs
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from harness.config import HarnessConfig
from harness.progress import ProgressLedger
from harness.session import run_session


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Research harness: generator-evaluator loop via Claude Code CLI",
    )
    parser.add_argument("spec", nargs="?", type=Path, help="Path to a spec JSON file")
    parser.add_argument("--config", type=Path, default=Path("config.json"), help="Config file path")
    parser.add_argument("--max-iterations", type=int, help="Override max iterations from config")
    parser.add_argument("--pass-threshold", type=int, help="Override pass threshold from config")
    parser.add_argument("--model", help="Override model from config")
    parser.add_argument("--status", action="store_true", help="Show progress summary and exit")
    parser.add_argument("--list-specs", action="store_true", help="List available specs and exit")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable DEBUG logging")
    args = parser.parse_args()

    config = HarnessConfig.load(args.config.resolve())

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else getattr(logging, config.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    # Apply CLI overrides
    if args.max_iterations is not None:
        config.max_iterations = args.max_iterations
    if args.pass_threshold is not None:
        config.pass_threshold = args.pass_threshold
    if args.model:
        config.model = args.model

    if args.status:
        return _show_status(config)

    if args.list_specs:
        return _list_specs(config)

    if not args.spec:
        parser.error("Provide a spec file path, or use --status / --list-specs")

    if not args.spec.exists():
        print(f"Error: spec file not found: {args.spec}", file=sys.stderr)
        return 1

    state = run_session(config, args.spec.resolve())

    # Record in progress ledger
    ledger = ProgressLedger(config.state_dir)
    final_scores = None
    if state._data["iterations"]:
        final_scores = state._data["iterations"][-1].get("scores")
    ledger.record(
        run_id=state.run_id,
        spec_id=state.spec_id,
        status=state.status,
        iterations=state.iteration_count,
        scores=final_scores,
    )

    print(f"\nRun {state.run_id}: {state.status} after {state.iteration_count} iterations")
    if state.status == "complete":
        print(f"Final output: {state._data['final_result']}")
    return 0 if state.status == "complete" else 1


def _show_status(config: HarnessConfig) -> int:
    ledger = ProgressLedger(config.state_dir)
    summary = ledger.summary()
    print(json.dumps(summary, indent=2))
    return 0


def _list_specs(config: HarnessConfig) -> int:
    if not config.specs_dir.exists():
        print("No specs directory found.")
        return 1
    for spec_file in sorted(config.specs_dir.glob("*.json")):
        spec = json.loads(spec_file.read_text())
        features = len(spec.get("features", []))
        print(f"  {spec_file.name}: {spec['title']} ({features} features)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
