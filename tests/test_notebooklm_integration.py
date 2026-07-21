"""Opt-in, read-only smoke test against a learner-provided NotebookLM notebook."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK_ID = os.environ.get("MENO_TEST_NOTEBOOK_ID", "").strip()


def run(*command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=ROOT, check=True, text=True, capture_output=True)


def source_items(payload: object) -> list:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("sources", "items", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
    raise AssertionError("NotebookLM source-list JSON did not contain a source array")


def main() -> None:
    if not NOTEBOOK_ID:
        print("SKIP: set MENO_TEST_NOTEBOOK_ID to run the read-only NotebookLM integration test")
        return

    run("nlm", "login", "--check")
    listed = run("nlm", "source", "list", NOTEBOOK_ID, "--json")
    sources = source_items(json.loads(listed.stdout))
    assert sources, "the integration-test notebook contains no sources"

    queried = run(
        "bash",
        "skills/content-analysis/scripts/nlm_query.sh",
        NOTEBOOK_ID,
        "State the number of available sources and name one supported topic in one sentence.",
    )
    response = json.loads(queried.stdout)
    assert response.get("answer", "").strip(), "NotebookLM returned an empty answer"
    assert response.get("sources_used"), "NotebookLM returned no grounding sources"
    print(f"PASS: NotebookLM read-only smoke test completed with {len(sources)} source(s)")


if __name__ == "__main__":
    main()
