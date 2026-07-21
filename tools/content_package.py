"""Validate generated Meno teaching modules before they enter the course catalog."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


MODULE_SECTIONS = (
    "Learning objective",
    "Prerequisites",
    "Core mechanism",
    "Worked examples",
    "Limits and common mistakes",
    "Source grounding",
)
CRITERIA = ("Accuracy", "Variation", "Feynman", "Transfer", "Communication")
FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
HEADING = re.compile(r"^(#{2,3})\s+(.+?)\s*$", re.MULTILINE)


def _frontmatter(text: str, label: str) -> dict[str, str]:
    match = FRONTMATTER.match(text)
    if not match:
        raise ValueError(f"{label} must begin with YAML frontmatter")
    values: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise ValueError(f"invalid {label} frontmatter line: {line}")
        key, value = line.split(":", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def _section_bodies(text: str) -> dict[tuple[int, str], str]:
    matches = list(HEADING.finditer(text))
    sections: dict[tuple[int, str], str] = {}
    for index, match in enumerate(matches):
        level = len(match.group(1))
        title = match.group(2).strip().casefold()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        sections[(level, title)] = text[match.end():end].strip()
    return sections


def _check_identity(values: dict[str, str], notebook_id: str, module_id: str, label: str) -> None:
    expected = {
        "grounding_mode": "notebooklm",
        "notebook_id": notebook_id,
        "module_id": module_id,
    }
    for key, value in expected.items():
        if values.get(key) != value:
            raise ValueError(f"{label} frontmatter requires {key}: {value}")
    if not values.get("title"):
        raise ValueError(f"{label} frontmatter requires a non-empty title")


def validate_module_package(source: Path, checklist: Path, notebook_id: str,
                            module_id: str) -> dict:
    source_text = source.read_text(encoding="utf-8")
    checklist_text = checklist.read_text(encoding="utf-8")
    _check_identity(_frontmatter(source_text, "module"), notebook_id, module_id, "module")
    _check_identity(
        _frontmatter(checklist_text, "mastery checklist"),
        notebook_id,
        module_id,
        "mastery checklist",
    )

    module_sections = _section_bodies(source_text)
    for title in MODULE_SECTIONS:
        body = module_sections.get((2, title.casefold()), "")
        if not body:
            raise ValueError(f"module is missing a non-empty '## {title}' section")

    checklist_sections = _section_bodies(checklist_text)
    if (2, module_id.casefold()) not in checklist_sections:
        raise ValueError(f"mastery checklist is missing the '## {module_id}' module heading")
    for criterion in CRITERIA:
        body = checklist_sections.get((3, criterion.casefold()), "")
        if not body:
            raise ValueError(f"mastery checklist is missing a non-empty '### {criterion}' section")
        if not re.search(r"^Pass condition:\s*\S", body, re.IGNORECASE | re.MULTILINE):
            raise ValueError(f"{criterion} requires an explicit 'Pass condition:'")

    return {
        "valid": True,
        "module_id": module_id,
        "notebook_id": notebook_id,
        "source": str(source),
        "mastery_checklist": str(checklist),
        "module_sections": list(MODULE_SECTIONS),
        "criteria": list(CRITERIA),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate a Meno Content Analysis teaching package")
    parser.add_argument("validate", choices=("validate",))
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--mastery-checklist", type=Path, required=True)
    parser.add_argument("--notebook-id", required=True)
    parser.add_argument("--module", required=True)
    args = parser.parse_args()
    result = validate_module_package(
        args.source.resolve(), args.mastery_checklist.resolve(), args.notebook_id, args.module,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
