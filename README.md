# Research Harness

Generator-evaluator loop for AI-driven technical research, following [harness engineering best practices](best-practices.md).

## Architecture

```
┌──────────────┐     JSON spec      ┌──────────────┐
│   run.py     │ ──────────────────► │  Generator   │
│  (session    │                     │  (Claude CLI) │
│   manager)   │ ◄────────────────── │              │
│              │   research output   └──────────────┘
│              │                            │
│              │                            ▼
│              │                     ┌──────────────┐
│              │  scores + feedback  │  Evaluator   │
│              │ ◄────────────────── │  (Claude CLI) │
│              │                     └──────────────┘
│              │                            │
│              │         ┌──────────────────┘
│              │         ▼
│              │   ┌──────────┐
│              │   │ Sensors  │ ruff, pyright
│              │   └──────────┘
└──────────────┘
       │
       ▼
  .state/*.json   (run history, progress ledger)
```

## Quick Start

```bash
# List available specs
python run.py --list-specs

# Run a research task
python run.py specs/sample_task.json

# Run with overrides
python run.py specs/sample_task.json --max-iterations 3 --pass-threshold 8 -v

# Check progress across runs
python run.py --status
```

## Creating a Spec

Specs are JSON files in `specs/` with this structure:

```json
{
  "id": "unique-id",
  "title": "Research topic",
  "description": "What to investigate and why",
  "features": [
    {
      "id": "feat-001",
      "description": "Specific testable requirement",
      "acceptance": "Criteria for the evaluator to check",
      "status": "failing"
    }
  ],
  "constraints": ["Any hard constraints on the research"]
}
```

## Evaluation Criteria

**Core (always scored):**
- **Completeness** — all spec features covered with substantive analysis
- **Accuracy** — claims verifiable, sources cited, no hallucinations
- **Actionability** — recommendations specific enough to implement

**Conditional (scored when implementation recommendations present):**
- **Production-Readiness** — monitoring, error handling, rollback, scaling
- **Security** — auth, validation, data protection, threat vectors

Each criterion scored 1-10. Pass requires all scored criteria ≥ threshold (default: 7).

## Configuration

Edit `config.json` to adjust model, iteration limits, sensors, and evaluation criteria.

## File Layout

```
├── run.py                  # Entry point + CLI
├── config.json             # Harness configuration
├── harness/
│   ├── config.py           # Config loader
│   ├── cli_runner.py       # Claude CLI subprocess wrapper
│   ├── generator.py        # Generator agent
│   ├── evaluator.py        # Evaluator agent
│   ├── sensors.py          # ruff/pyright feedback sensors
│   ├── session.py          # Generator-evaluator loop orchestration
│   ├── state.py            # Per-run JSON state tracking
│   └── progress.py         # Cross-session progress ledger
├── prompts/
│   ├── generator_system.md # Generator system prompt
│   └── evaluator_system.md # Evaluator system prompt
├── specs/                  # Research task specifications
│   └── sample_task.json    # Example spec
├── output/                 # Generated artifacts (gitignored)
└── .state/                 # Run state + progress (gitignored)
```
