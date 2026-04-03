"""Invokes Claude Code CLI as a subprocess.

The harness calls `claude` in non-interactive (--print) mode, piping the user
prompt via stdin so that arbitrarily long prompts (with embedded JSON specs,
prior feedback, etc.) are not constrained by OS argument-length limits.
"""

from __future__ import annotations

import json
import logging
import subprocess
from typing import Any

from harness.config import HarnessConfig

logger = logging.getLogger(__name__)


class CLIError(Exception):
    """Raised when the Claude CLI returns a non-zero exit code."""

    def __init__(self, returncode: int, stderr: str) -> None:
        self.returncode = returncode
        self.stderr = stderr
        super().__init__(f"CLI exited with code {returncode}: {stderr[:500]}")


def invoke_claude(
    config: HarnessConfig,
    system_prompt: str,
    user_prompt: str,
    *,
    model: str | None = None,
) -> dict[str, Any]:
    """Run the Claude CLI with the given prompts and return parsed JSON output.

    The user prompt is piped via stdin (``--print`` reads from stdin when no
    positional prompt argument is supplied).  The system prompt is passed with
    ``--system-prompt``.

    Args:
        config: Harness configuration.
        system_prompt: System-level instruction for the agent role.
        user_prompt: The task-specific prompt.
        model: Override model from config if set.

    Returns:
        Parsed JSON from Claude's response.
    """
    cmd = [
        config.cli_command,
        *config.cli_flags,
        "--model", model or config.model,
        "--system-prompt", system_prompt,
    ]
    if config.max_budget_usd is not None:
        cmd.extend(["--max-budget-usd", str(config.max_budget_usd)])

    logger.info("Invoking CLI: %s", " ".join(cmd[:6]) + " ...")
    logger.debug("Prompt length: %d chars", len(user_prompt))
    result = subprocess.run(
        cmd,
        input=user_prompt,
        capture_output=True,
        text=True,
        timeout=config.cli_timeout,
    )

    if result.returncode != 0:
        logger.error("CLI stderr: %s", result.stderr[:1000])
        raise CLIError(result.returncode, result.stderr)

    return _parse_response(result.stdout)


def _parse_response(stdout: str) -> dict[str, Any]:
    """Extract JSON from CLI output.

    The --output-format json flag wraps the response in a JSON envelope.
    We extract the model's text content and parse it as JSON.
    """
    try:
        envelope = json.loads(stdout)
    except json.JSONDecodeError:
        logger.warning("CLI output is not valid JSON envelope, attempting raw parse")
        return _extract_json_block(stdout)

    # Claude CLI JSON format: look for the result text
    if isinstance(envelope, dict):
        # --print --output-format json returns {"type": "result", "result": "..."}
        text = envelope.get("result", "")
        if not text and "content" in envelope:
            text = envelope["content"]
        if isinstance(text, str):
            return _extract_json_block(text)

    if isinstance(envelope, list):
        for item in envelope:
            if isinstance(item, dict) and item.get("type") == "text":
                return _extract_json_block(item.get("text", ""))

    return envelope if isinstance(envelope, dict) else {"raw": stdout}


def _extract_json_block(text: str) -> dict[str, Any]:
    """Extract a JSON object from text that may contain markdown fences."""
    # Try direct parse first
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try extracting from ```json ... ``` fences
    if "```json" in text:
        start = text.index("```json") + 7
        end = text.index("```", start)
        return json.loads(text[start:end].strip())

    # Try finding first { ... last }
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace != -1:
        return json.loads(text[first_brace : last_brace + 1])

    raise ValueError(f"Could not extract JSON from response: {text[:200]}...")
