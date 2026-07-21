"""Deterministic course discovery for the agent-native Meno workspace."""
from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
from pathlib import Path

from content_package import validate_module_package


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CATALOG = ROOT / "courses.json"
LOCAL_CATALOG = ROOT / "courses.local.json"
SAFE_ID = re.compile(r"^[A-Za-z0-9._-]+$")


def _load(path: Path) -> dict:
    if not path.exists():
        return {"default_course": "", "courses": {}}
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("default_course", "")
    data.setdefault("courses", {})
    return data


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temp_path = Path(handle.name)
    os.replace(temp_path, path)


def _merged_catalog() -> dict:
    base = _load(DEFAULT_CATALOG)
    local = _load(LOCAL_CATALOG)
    base.setdefault("courses", {}).update(local.get("courses", {}))
    if local.get("default_course"):
        base["default_course"] = local["default_course"]
    return base


def _safe_id(value: str, label: str) -> str:
    if not value or value in {".", ".."} or not SAFE_ID.fullmatch(value):
        raise ValueError(f"{label} must contain only letters, numbers, dot, underscore, or hyphen")
    return value


def _relative_source(value: str) -> str:
    source = Path(value).expanduser()
    absolute = source.resolve() if source.is_absolute() else (ROOT / source).resolve()
    try:
        relative = absolute.relative_to(ROOT)
    except ValueError as exc:
        raise ValueError("course sources must be inside the repository") from exc
    if not absolute.is_file():
        raise ValueError(f"course source does not exist: {relative}")
    return relative.as_posix()


def register(catalog_path: Path, course_id: str, title: str, module_id: str,
             module_title: str, source: str, aliases: list[str],
             mastery_checklist: str = "", make_default: bool = False,
             notebook_id: str = "", grounding_mode: str = "") -> dict:
    course_id = _safe_id(course_id, "course_id")
    module_id = _safe_id(module_id, "module_id")
    if grounding_mode != "notebooklm":
        raise ValueError("grounding_mode is required and must be notebooklm")
    if not mastery_checklist:
        raise ValueError("mastery_checklist is required for every teaching module")
    notebook_id = _safe_id(notebook_id, "notebook_id")
    data = _load(catalog_path)
    courses = data.setdefault("courses", {})
    existing = courses.get(course_id)
    if existing:
        existing_mode = existing.get("grounding_mode", "")
        if existing_mode and existing_mode != grounding_mode:
            raise ValueError(
                f"course {course_id} already uses grounding_mode={existing_mode}"
            )
        existing_notebook = existing.get("notebook_id", "")
        if existing_notebook and existing_notebook != notebook_id:
            raise ValueError(
                f"course {course_id} already uses notebook_id={existing_notebook}"
            )
    course = courses.setdefault(course_id, {
        "title": title,
        "aliases": [],
        "default_module": module_id,
        "modules": {},
    })
    course["title"] = title or course.get("title", course_id)
    course["aliases"] = sorted(set(course.get("aliases", [])) | {a for a in aliases if a})
    course["notebook_id"] = notebook_id
    course["grounding_mode"] = grounding_mode
    course.setdefault("default_module", module_id)
    relative_source = _relative_source(source)
    relative_checklist = _relative_source(mastery_checklist)
    validate_module_package(
        ROOT / relative_source,
        ROOT / relative_checklist,
        notebook_id,
        module_id,
    )
    module = {
        "title": module_title or module_id,
        "source": relative_source,
        "mastery_checklist": relative_checklist,
    }
    course.setdefault("modules", {})[module_id] = module
    if make_default or (catalog_path.resolve() != LOCAL_CATALOG.resolve() and not data.get("default_course")):
        data["default_course"] = course_id
    _write(catalog_path, data)
    return {"course_id": course_id, "module_id": module_id,
            "notebook_id": course.get("notebook_id", ""),
            "grounding_mode": course.get("grounding_mode", ""), **module}


def _result(course_id: str, course: dict, module_id: str) -> dict:
    module = course["modules"][module_id]
    return {
        "course_id": course_id,
        "course_title": course.get("title", course_id),
        "notebook_id": course.get("notebook_id", ""),
        "grounding_mode": course.get("grounding_mode", ""),
        "module_id": module_id,
        **module,
    }


def resolve(catalog_path: Path | None, query: str = "") -> dict:
    data = _load(catalog_path) if catalog_path else _merged_catalog()
    courses = data.get("courses", {})
    if not query.strip():
        course_id = data.get("default_course", "")
        if course_id not in courses:
            raise ValueError("catalog has no valid default course")
        course = courses[course_id]
        return _result(course_id, course, course["default_module"])

    needle = query.casefold().strip()
    for course_id, course in courses.items():
        course_names = [course_id, course.get("title", ""), *course.get("aliases", [])]
        if any(needle == str(name).casefold() for name in course_names):
            return _result(course_id, course, course["default_module"])

    matches: list[tuple[str, dict, str]] = []
    for course_id, course in courses.items():
        for module_id, module in course.get("modules", {}).items():
            module_names = [module_id, module.get("title", "")]
            if any(needle == str(name).casefold() for name in module_names):
                matches.append((course_id, course, module_id))
    if not matches:
        raise ValueError(f"no catalog match for: {query}")
    unique = {(course_id, module_id): (course, module_id) for course_id, course, module_id in matches}
    if len(unique) != 1:
        choices = ", ".join(f"{course_id}/{module_id}" for course_id, module_id in sorted(unique))
        raise ValueError(f"ambiguous catalog match: {choices}")
    (course_id, module_id), (course, _) = next(iter(unique.items()))
    return _result(course_id, course, module_id)


def main() -> None:
    parser = argparse.ArgumentParser(description="Register and resolve Meno courses")
    parser.add_argument("--catalog", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    resolve_parser = commands.add_parser("resolve")
    resolve_parser.add_argument("query", nargs="?", default="")
    commands.add_parser("list")
    register_parser = commands.add_parser("register")
    register_parser.add_argument("--course-id", required=True)
    register_parser.add_argument("--title", required=True)
    register_parser.add_argument("--alias", action="append", default=[])
    register_parser.add_argument("--module", required=True)
    register_parser.add_argument("--module-title", required=True)
    register_parser.add_argument("--source", required=True)
    register_parser.add_argument("--mastery-checklist", required=True)
    register_parser.add_argument("--notebook-id", default="")
    register_parser.add_argument(
        "--grounding-mode", choices=("notebooklm",), required=True,
    )
    register_parser.add_argument("--default", action="store_true")
    args = parser.parse_args()

    if args.command == "resolve":
        result = resolve(args.catalog, args.query)
    elif args.command == "list":
        result = _load(args.catalog) if args.catalog else _merged_catalog()
    else:
        result = register(
            args.catalog or LOCAL_CATALOG, args.course_id, args.title, args.module, args.module_title,
            args.source, args.alias, args.mastery_checklist, args.default, args.notebook_id,
            args.grounding_mode,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
