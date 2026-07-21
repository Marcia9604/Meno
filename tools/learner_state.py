"""Deterministic state manager for the agent-native MasteryLoop.

The agent supplies observed evidence; this tool owns schemas, atomic writes, the five-part
mastery gate, Progress.md rendering, and 1/3/7/14/30-day review scheduling.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import tempfile
import unicodedata
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATE_ROOT = ROOT / "state"
TEMPLATES = ROOT / "templates" / "learner-state"
CRITERIA = ("accuracy", "variation", "feynman", "transfer", "communication")
INTERVALS = (1, 3, 7, 14, 30)
SCHEMA_VERSION = 3
SAFE_ID = re.compile(r"^[A-Za-z0-9._-]+$")


def _safe_id(value: str, label: str) -> str:
    if not value or value in {".", ".."} or not SAFE_ID.fullmatch(value):
        raise ValueError(f"{label} must contain only letters, numbers, dot, underscore, or hyphen")
    return value


def _legacy_course_id(value: str) -> str:
    raw = value.strip() or "legacy"
    ascii_value = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", ascii_value).strip("-.").lower()
    return slug or f"course-{hashlib.sha256(raw.encode()).hexdigest()[:8]}"


def _module_key(course: str, module_id: str) -> str:
    return f"{_safe_id(course, 'course_id')}::{_safe_id(module_id, 'module_id')}"


def _today(value: str | None = None) -> date:
    return date.fromisoformat(value) if value else date.today()


def _paths(state_root: Path, learner_id: str) -> tuple[Path, Path, Path, Path]:
    learner = Path(state_root) / _safe_id(learner_id, "learner_id")
    return learner, learner / "memory.json", learner / "Progress.md", learner / "review_schedule.json"


def _atomic_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
        temp_path = Path(handle.name)
    os.replace(temp_path, path)


def _atomic_json(path: Path, data: dict) -> None:
    _atomic_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


@contextmanager
def _learner_lock(state_root: Path, learner_id: str):
    safe_learner = _safe_id(learner_id, "learner_id")
    lock_dir = Path(state_root) / ".locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock_path = lock_dir / f"{safe_learner}.lock"
    with lock_path.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _transaction_path(memory_path: Path) -> Path:
    return memory_path.parent.parent / ".transactions" / f"{memory_path.parent.name}.json"


def _recover_transaction(memory_path: Path, progress_path: Path, review_path: Path) -> None:
    journal_path = _transaction_path(memory_path)
    if not journal_path.exists():
        return
    journal = json.loads(journal_path.read_text(encoding="utf-8"))
    if set(journal) != {"memory", "review_schedule", "progress"}:
        raise ValueError(f"invalid learner-state transaction journal: {journal_path}")
    _atomic_json(memory_path, journal["memory"])
    _atomic_json(review_path, journal["review_schedule"])
    _atomic_text(progress_path, journal["progress"])
    journal_path.unlink()


def _commit_state(memory_path: Path, progress_path: Path, review_path: Path,
                  memory: dict, review: dict) -> None:
    progress = _render_progress(memory)
    journal_path = _transaction_path(memory_path)
    _atomic_json(journal_path, {
        "memory": memory,
        "review_schedule": review,
        "progress": progress,
    })
    _atomic_json(memory_path, memory)
    _atomic_json(review_path, review)
    _atomic_text(progress_path, progress)
    journal_path.unlink()


def init_state(state_root: Path, learner_id: str) -> dict:
    learner, memory_path, progress_path, review_path = _paths(state_root, learner_id)
    learner.mkdir(parents=True, exist_ok=True)
    _recover_transaction(memory_path, progress_path, review_path)
    missing = not (memory_path.exists() and progress_path.exists() and review_path.exists())
    if memory_path.exists():
        memory = json.loads(memory_path.read_text(encoding="utf-8"))
    else:
        memory = json.loads((TEMPLATES / "memory.json").read_text(encoding="utf-8"))
        memory["learner_id"] = learner_id
    if review_path.exists():
        review = json.loads(review_path.read_text(encoding="utf-8"))
    else:
        review = json.loads((TEMPLATES / "review_schedule.json").read_text(encoding="utf-8"))
        review["learner_id"] = learner_id
    if missing:
        _commit_state(memory_path, progress_path, review_path, memory, review)
    return {"learner_id": learner_id, "state_dir": str(learner)}


def _migrate_state(memory: dict, review: dict) -> bool:
    changed = False
    legacy_map: dict[str, tuple[str, str]] = {}
    if int(memory.get("schema_version", 1)) < SCHEMA_VERSION:
        migrated_modules = {}
        for old_key, module in memory.get("modules", {}).items():
            if "::" in old_key:
                course, module_id = old_key.split("::", 1)
            else:
                course = _legacy_course_id(str(module.get("course", "legacy")))
                module_id = old_key
            key = _module_key(course, module_id)
            module["course"] = course
            module["module_id"] = module_id
            module.setdefault("responses", [])
            migrated_modules[key] = module
            legacy_map[old_key] = (course, module_id)
        memory["modules"] = migrated_modules
        memory["schema_version"] = SCHEMA_VERSION
        changed = True
    if int(review.get("schema_version", 1)) < SCHEMA_VERSION:
        migrated_reviews = {}
        for old_key, entry in review.get("modules", {}).items():
            fallback_course, fallback_module = legacy_map.get(old_key, ("legacy", old_key))
            course = _legacy_course_id(str(entry.get("course", fallback_course)))
            module_id = str(entry.get("module_id", fallback_module))
            key = _module_key(course, module_id)
            entry["course"] = course
            entry["module_id"] = module_id
            migrated_reviews[key] = entry
        review["modules"] = migrated_reviews
        review["schema_version"] = SCHEMA_VERSION
        changed = True
    return changed


def _load(state_root: Path, learner_id: str) -> tuple[dict, dict, Path, Path, Path]:
    init_state(state_root, learner_id)
    _, memory_path, progress_path, review_path = _paths(state_root, learner_id)
    memory = json.loads(memory_path.read_text(encoding="utf-8"))
    review = json.loads(review_path.read_text(encoding="utf-8"))
    if _migrate_state(memory, review):
        _commit_state(memory_path, progress_path, review_path, memory, review)
    return memory, review, memory_path, progress_path, review_path


def _module(memory: dict, course: str, module_id: str, source: str = "") -> tuple[str, dict]:
    key = _module_key(course, module_id)
    modules = memory.setdefault("modules", {})
    module = modules.setdefault(key, {
        "course": course,
        "module_id": module_id,
        "source": source,
        "updated_at": "",
        "activity_seq": 0,
        "phase": "probe",
        "score": 0,
        "level": "C",
        "mastered": False,
        "criteria": {criterion: False for criterion in CRITERIA},
        "misconceptions": [],
        "effective_strategies": [],
        "evidence": [],
        "responses": [],
        "next_action": "Run a diagnostic probe",
    })
    if source:
        module["source"] = source
    module.setdefault("evidence", [])
    module.setdefault("responses", [])
    for criterion in CRITERIA:
        module.setdefault("criteria", {}).setdefault(criterion, False)
    return key, module


def _touch(memory: dict, module: dict, when: date) -> None:
    sequence = int(memory.get("activity_seq", 0)) + 1
    memory["activity_seq"] = sequence
    memory["updated"] = when.isoformat()
    module["updated_at"] = when.isoformat()
    module["activity_seq"] = sequence


def start_module(state_root: Path, learner_id: str, module_id: str, course: str,
                 source: str, when: date) -> dict:
    memory, review, memory_path, progress_path, review_path = _load(state_root, learner_id)
    key, module = _module(memory, course, module_id, source)
    _touch(memory, module, when)
    _commit_state(memory_path, progress_path, review_path, memory, review)
    return {
        "module": module_id,
        "key": key,
        "course": module.get("course", ""),
        "source": module.get("source", ""),
        "phase": module.get("phase", "probe"),
        "next_action": module.get("next_action", "Run a diagnostic probe"),
    }


def _level(module: dict) -> str:
    all_passed = all(module["criteria"].get(criterion, False) for criterion in CRITERIA)
    if module.get("score", 0) >= 90 and all_passed:
        return "A"
    if module.get("score", 0) >= 70:
        return "B"
    return "C"


def _render_progress(memory: dict) -> str:
    lines = [
        "# MasteryLoop Progress",
        "",
        "| Course | Module | Current phase | Latest level / score | Evidence gate | Next action |",
        "|---|---|---|---|---|---|",
    ]
    for _, module in sorted(memory.get("modules", {}).items()):
        passed = sum(bool(module["criteria"].get(c)) for c in CRITERIA)
        action = str(module.get("next_action", "")).replace("|", "/")
        lines.append(
            f"| {module.get('course', '')} | {module.get('module_id', '')} | "
            f"{module.get('phase', '')} | "
            f"{module.get('level', 'C')} / {module.get('score', 0)} | "
            f"{passed}/5 | {action} |"
        )
    lines += ["", "## Attempt log", ""]
    for _, module in sorted(memory.get("modules", {}).items()):
        responses = module.get("responses", [])
        if responses:
            for response in responses:
                observations = response.get("evidence", [])
                evidence = ", ".join(
                    f"{item['criterion']}={'pass' if item['passed'] else 'needs work'}"
                    for item in observations
                ) or "diagnostic only"
                lines.append(
                    f"- {response.get('date', '')} | "
                    f"{module.get('course', '')}/{module.get('module_id', '')} | "
                    f"{evidence}: {response.get('note', '')}"
                )
        else:
            for event in module.get("evidence", []):
                result = "pass" if event.get("passed") else "needs work"
                lines.append(
                    f"- {event.get('date', '')} | "
                    f"{module.get('course', '')}/{module.get('module_id', '')} | "
                    f"{event.get('criterion', '')} | {result}: {event.get('note', '')}"
                )
    return "\n".join(lines).rstrip() + "\n"


def record_response(state_root: Path, learner_id: str, module_id: str, course: str, source: str,
                    observations: list[tuple[str, bool]], note: str, phase: str,
                    score: int | None, next_action: str, when: date,
                    misconception: str = "", strategy: str = "") -> dict:
    observed_names = [criterion for criterion, _ in observations]
    if any(criterion not in CRITERIA for criterion in observed_names):
        raise ValueError(f"criterion must be one of: {', '.join(CRITERIA)}")
    if len(set(observed_names)) != len(observed_names):
        raise ValueError("a response cannot update the same criterion more than once")
    if score is not None and not 0 <= score <= 100:
        raise ValueError("score must be between 0 and 100")
    memory, review, memory_path, progress_path, review_path = _load(state_root, learner_id)
    key, module = _module(memory, course, module_id, source)
    _touch(memory, module, when)
    module["phase"] = phase
    if score is not None:
        module["score"] = score
    evidence_items = []
    for criterion, passed in observations:
        module["criteria"][criterion] = passed
        item = {"criterion": criterion, "passed": passed}
        evidence_items.append(item)
        module["evidence"].append({
            "date": when.isoformat(), "criterion": criterion, "passed": passed, "note": note,
        })
    module.setdefault("responses", []).append({
        "date": when.isoformat(),
        "phase": phase,
        "note": note,
        "evidence": evidence_items,
        "misconception": misconception,
        "strategy": strategy,
    })
    if misconception and misconception not in module["misconceptions"]:
        module["misconceptions"].append(misconception)
    if strategy and strategy not in module["effective_strategies"]:
        module["effective_strategies"].append(strategy)
    module["level"] = _level(module)
    module["mastered"] = module["level"] == "A"
    module["next_action"] = next_action

    if module["mastered"]:
        module["phase"] = "review"
        module["next_action"] = "Complete the first retrieval review"
        reviews = review.setdefault("modules", {})
        entry = reviews.get(key)
        if entry is None:
            reviews[key] = {
                "course": module.get("course", ""),
                "module_id": module_id,
                "source": module.get("source", ""),
                "review_count": 0,
                "next_review": (when + timedelta(days=INTERVALS[0])).isoformat(),
                "history": [],
            }
        elif not entry.get("next_review"):
            entry["review_count"] = 0
            entry["next_review"] = (when + timedelta(days=INTERVALS[0])).isoformat()

    _commit_state(memory_path, progress_path, review_path, memory, review)
    return {
        "module": module_id,
        "course": course,
        "key": key,
        "level": module["level"],
        "score": module["score"],
        "passed_criteria": sum(bool(module["criteria"][c]) for c in CRITERIA),
        "observed_criteria": len(observations),
        "mastered": module["mastered"],
        "next_action": module["next_action"],
    }


def record_review(state_root: Path, learner_id: str, course: str, module_id: str, passed: bool,
                  note: str, when: date) -> dict:
    memory, review, memory_path, progress_path, review_path = _load(state_root, learner_id)
    key, module = _module(memory, course, module_id)
    _touch(memory, module, when)
    entry = review.setdefault("modules", {}).get(key)
    if entry is None:
        raise ValueError(f"module {key} has no scheduled review")
    entry.setdefault("history", []).append({
        "date": when.isoformat(), "passed": passed, "note": note,
    })
    if passed:
        count = min(int(entry.get("review_count", 0)) + 1, len(INTERVALS) - 1)
        entry["review_count"] = count
        entry["next_review"] = (when + timedelta(days=INTERVALS[count])).isoformat()
        module["phase"] = "review"
        module["next_action"] = f"Retrieval review due {entry['next_review']}"
    else:
        entry["next_review"] = ""
        module["criteria"]["accuracy"] = False
        module["phase"] = "remediation"
        module["level"] = "B"
        module["mastered"] = False
        module["next_action"] = "Remediate the failed retrieval before rescheduling"
    _commit_state(memory_path, progress_path, review_path, memory, review)
    return {"module": module_id, "course": course, "key": key,
            "passed": passed, "next_review": entry["next_review"],
            "phase": module["phase"]}


def status(state_root: Path, learner_id: str, course: str | None = None,
           module_id: str | None = None,
           when: date | None = None) -> dict:
    memory, review, _, _, _ = _load(state_root, learner_id)
    if module_id:
        if not course:
            raise ValueError("course_id is required when requesting one module")
        key = _module_key(course, module_id)
        module = memory.get("modules", {}).get(key)
        return {"learner_id": learner_id, "course": course, "module": module_id,
                "key": key, "state": module, "review": review.get("modules", {}).get(key)}
    today = when or date.today()
    due = []
    for candidate, entry in review.get("modules", {}).items():
        next_review = entry.get("next_review")
        if next_review and date.fromisoformat(next_review) <= today:
            due.append({
                "key": candidate,
                "course": entry.get("course", ""),
                "module": entry.get("module_id", ""),
                "source": entry.get("source", ""),
                "next_review": next_review,
            })
    modules = memory.get("modules", {})
    resume = None
    if modules:
        resume_id, resume_module = max(
            modules.items(),
            key=lambda item: (int(item[1].get("activity_seq", 0)),
                              item[1].get("updated_at", ""), item[0]),
        )
        resume = {
            "key": resume_id,
            "course": resume_module.get("course", ""),
            "module": resume_module.get("module_id", ""),
            "source": resume_module.get("source", ""),
            "phase": resume_module.get("phase", "probe"),
            "next_action": resume_module.get("next_action", ""),
        }
    return {"memory": memory, "review_schedule": review,
            "due_reviews": sorted(due, key=lambda item: item["key"]),
            "resume": resume}


def _parse_observations(args: argparse.Namespace, parser: argparse.ArgumentParser) -> list[tuple[str, bool]]:
    if args.evidence:
        if args.criterion or args.passed is not None:
            parser.error("use either --evidence or legacy --criterion with --pass/--fail, not both")
        observations = []
        for raw in args.evidence:
            if "=" not in raw:
                parser.error("--evidence must use CRITERION=pass or CRITERION=fail")
            criterion, outcome = raw.split("=", 1)
            criterion = criterion.casefold().strip()
            outcome = outcome.casefold().strip()
            if criterion not in CRITERIA or outcome not in {"pass", "fail"}:
                parser.error("--evidence must use CRITERION=pass or CRITERION=fail")
            observations.append((criterion, outcome == "pass"))
        return observations
    if args.criterion:
        if args.passed is None:
            parser.error("--criterion requires --pass or --fail")
        return [(args.criterion, args.passed)]
    if args.passed is not None:
        parser.error("--pass or --fail requires --criterion")
    return []


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage Meno learner state deterministically")
    parser.add_argument("--state-root", type=Path, default=DEFAULT_STATE_ROOT)
    parser.add_argument("--learner", default="default")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")

    start = commands.add_parser("start")
    start.add_argument("--module", required=True)
    start.add_argument("--course", required=True)
    start.add_argument("--source", default="")
    start.add_argument("--date")

    record = commands.add_parser("record")
    record.add_argument("--module", required=True)
    record.add_argument("--course", required=True)
    record.add_argument("--source", default="")
    record.add_argument("--criterion", choices=CRITERIA)
    record.add_argument(
        "--evidence", action="append", default=[], metavar="CRITERION=pass|fail",
        help="repeat to record multiple evidence outcomes; omit for a diagnostic-only response",
    )
    result = record.add_mutually_exclusive_group()
    result.add_argument("--pass", dest="passed", action="store_true")
    result.add_argument("--fail", dest="passed", action="store_false")
    record.set_defaults(passed=None)
    record.add_argument("--note", required=True)
    record.add_argument("--phase", required=True)
    record.add_argument("--score", type=int)
    record.add_argument("--next-action", default="Continue the MasteryLoop")
    record.add_argument("--misconception", default="")
    record.add_argument("--strategy", default="")
    record.add_argument("--date")

    review = commands.add_parser("review")
    review.add_argument("--course", required=True)
    review.add_argument("--module", required=True)
    review_result = review.add_mutually_exclusive_group(required=True)
    review_result.add_argument("--pass", dest="passed", action="store_true")
    review_result.add_argument("--fail", dest="passed", action="store_false")
    review.add_argument("--note", required=True)
    review.add_argument("--date")

    show = commands.add_parser("status")
    show.add_argument("--course")
    show.add_argument("--module")
    show.add_argument("--date")
    args = parser.parse_args()

    with _learner_lock(args.state_root, args.learner):
        if args.command == "init":
            result_data = init_state(args.state_root, args.learner)
        elif args.command == "start":
            result_data = start_module(
                args.state_root, args.learner, args.module, args.course, args.source, _today(args.date),
            )
        elif args.command == "record":
            result_data = record_response(
                args.state_root, args.learner, args.module, args.course, args.source,
                _parse_observations(args, parser), args.note, args.phase, args.score,
                args.next_action, _today(args.date), args.misconception, args.strategy,
            )
        elif args.command == "review":
            result_data = record_review(
                args.state_root, args.learner, args.course, args.module,
                args.passed, args.note, _today(args.date),
            )
        else:
            result_data = status(
                args.state_root, args.learner, args.course, args.module, _today(args.date)
            )
    print(json.dumps(result_data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
