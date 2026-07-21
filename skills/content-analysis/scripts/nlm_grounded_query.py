#!/usr/bin/env python3
"""Run an nlm query and emit only a non-empty, source-grounded JSON response."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time


DEFAULT_ATTEMPTS = 3
DEFAULT_RETRY_DELAY_SECONDS = 1.0
DEFAULT_TIMEOUT_SECONDS = 120


def positive_number(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number") from exc
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")
    return value


def validate_payload(stdout: str) -> tuple[dict[str, object] | None, str]:
    if not stdout.strip():
        return None, "NotebookLM returned an empty response"

    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError:
        return None, "NotebookLM returned invalid JSON"

    if not isinstance(payload, dict):
        return None, "NotebookLM returned a non-object JSON response"

    if payload.get("status") == "error" or payload.get("error"):
        detail = str(payload.get("error") or "unknown NotebookLM error").strip()
        return None, detail

    answer = payload.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        return None, "NotebookLM returned no answer"

    sources_used = payload.get("sources_used")
    if not isinstance(sources_used, list) or not sources_used:
        return None, "NotebookLM returned an answer without source grounding"

    return payload, ""


def query(notebook_id: str, question: str) -> int:
    try:
        attempts = int(positive_number("MENO_NLM_QUERY_ATTEMPTS", DEFAULT_ATTEMPTS))
        delay = positive_number("MENO_NLM_RETRY_DELAY_SECONDS", DEFAULT_RETRY_DELAY_SECONDS)
        timeout = positive_number("MENO_NLM_QUERY_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS)
    except ValueError as exc:
        print(f"Meno query configuration error: {exc}", file=sys.stderr)
        return 2

    command = [
        "nlm",
        "notebook",
        "query",
        notebook_id,
        question,
        "--json",
        "--timeout",
        str(timeout),
    ]
    final_reason = "NotebookLM query failed"

    for attempt in range(1, attempts + 1):
        try:
            result = subprocess.run(command, check=False, text=True, capture_output=True)
        except OSError as exc:
            final_reason = f"could not execute nlm: {exc}"
        else:
            if result.returncode != 0:
                detail = result.stderr.strip() or result.stdout.strip()
                final_reason = detail or f"nlm exited with status {result.returncode}"
            else:
                payload, final_reason = validate_payload(result.stdout)
                if payload is not None:
                    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
                    sys.stdout.write("\n")
                    return 0

        print(
            f"NotebookLM grounded query attempt {attempt}/{attempts} rejected: {final_reason}",
            file=sys.stderr,
        )
        if attempt < attempts:
            time.sleep(delay * (2 ** (attempt - 1)))

    print(
        "NotebookLM did not return a usable source-grounded answer; "
        "content analysis has stopped without using the response.",
        file=sys.stderr,
    )
    return 1


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] in {"-h", "--help"}:
        print("Usage: nlm_grounded_query.py <notebook-id> <focused-question>")
        return 0 if len(sys.argv) == 2 else 2
    return query(sys.argv[1], sys.argv[2])


if __name__ == "__main__":
    raise SystemExit(main())
