"""End-to-end contract test for the clone-and-learn Meno workspace."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
STATE_TOOL = ROOT / "tools" / "learner_state.py"
CATALOG_TOOL = ROOT / "tools" / "course_catalog.py"
CONTENT_TOOL = ROOT / "tools" / "content_package.py"
PRODUCT_CODE_SUFFIXES = {".py", ".sh", ".js", ".ts"}
TEXT_SUFFIXES = {".md", ".py", ".sh", ".json", ".yaml", ".yml", ".txt"}
CJK_PATTERN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


def run_state(state_root: Path, *args: str) -> dict:
    command = [
        sys.executable, str(STATE_TOOL),
        "--state-root", str(state_root),
        "--learner", "test-learner",
        *args,
    ]
    result = subprocess.run(command, cwd=ROOT, check=True, text=True, capture_output=True)
    return json.loads(result.stdout)


def run_catalog(catalog: Path, *args: str) -> dict:
    result = subprocess.run(
        [sys.executable, str(CATALOG_TOOL), "--catalog", str(catalog), *args],
        cwd=ROOT, check=True, text=True, capture_output=True,
    )
    return json.loads(result.stdout)


def check_english_only() -> None:
    """Keep every maintained Meno text asset free of Chinese-language content."""
    failures = []
    for path in ROOT.rglob("*"):
        relative = path.relative_to(ROOT)
        if (
            not path.is_file()
            or ".git" in path.parts
            or "__pycache__" in path.parts
            or relative.parts[:1] in {("state",), ("Content Analysis",)}
            or relative.name == "courses.local.json"
        ):
            continue
        if path.suffix not in TEXT_SUFFIXES and path.name not in {".gitignore"}:
            continue
        text = path.read_text(encoding="utf-8")
        if CJK_PATTERN.search(text):
            failures.append(str(path.relative_to(ROOT)))
    assert not failures, f"Chinese-language text remains in: {failures}"


def check_setup_preflight() -> None:
    setup = ROOT / "scripts" / "check_setup.sh"
    with tempfile.TemporaryDirectory() as temp:
        env = {**os.environ, "PATH": "/usr/bin:/bin"}
        missing = subprocess.run(
            ["/bin/bash", str(setup)], cwd=ROOT, env=env,
            check=False, text=True, capture_output=True,
        )
        assert missing.returncode != 0
        assert "NotebookLM mode requires the `nlm` CLI" in missing.stderr
        assert 'notebooklm-mcp-cli==0.8.3' in missing.stderr

        fake_nlm = Path(temp) / "nlm"
        fake_nlm.write_text(
            "#!/bin/sh\n"
            "if [ \"$1\" = \"--version\" ]; then echo 'nlm version 0.8.3'; exit 0; fi\n"
            "if [ \"$1\" = \"login\" ] && [ \"$2\" = \"--check\" ]; then exit 0; fi\n"
            "exit 1\n",
            encoding="utf-8",
        )
        fake_nlm.chmod(0o755)
        env["PATH"] = f"{temp}:/usr/bin:/bin"
        ready = subprocess.run(
            ["/bin/bash", str(setup)], cwd=ROOT, env=env,
            check=False, text=True, capture_output=True,
        )
        assert ready.returncode == 0, ready.stderr
        assert "Meno setup check passed." in ready.stdout

    integration = subprocess.run(
        [sys.executable, str(ROOT / "tests" / "test_notebooklm_integration.py")],
        cwd=ROOT,
        env={key: value for key, value in os.environ.items() if key != "MENO_TEST_NOTEBOOK_ID"},
        check=False,
        text=True,
        capture_output=True,
    )
    assert integration.returncode == 0
    assert "SKIP: set MENO_TEST_NOTEBOOK_ID" in integration.stdout


def check_grounded_query_guard() -> None:
    wrapper = ROOT / "skills" / "content-analysis" / "scripts" / "nlm_query.sh"
    with tempfile.TemporaryDirectory() as temp:
        temp_path = Path(temp)
        fake_nlm = temp_path / "nlm"
        counter = temp_path / "count"
        fake_nlm.write_text(
            "#!/bin/sh\n"
            "count=0\n"
            "if [ -f \"$FAKE_NLM_COUNT\" ]; then count=$(sed -n '1p' \"$FAKE_NLM_COUNT\"); fi\n"
            "count=$((count + 1))\n"
            "echo \"$count\" > \"$FAKE_NLM_COUNT\"\n"
            "case \"$FAKE_NLM_MODE\" in\n"
            "  empty_then_success)\n"
            "    if [ \"$count\" -eq 1 ]; then exit 0; fi;;\n"
            "  ungrounded_then_success)\n"
            "    if [ \"$count\" -eq 1 ]; then\n"
            "      echo '{\"answer\":\"plausible but unsupported\",\"sources_used\":[]}'\n"
            "      exit 0\n"
            "    fi;;\n"
            "  always_ungrounded)\n"
            "    echo '{\"answer\":\"plausible but unsupported\",\"sources_used\":[]}'\n"
            "    exit 0;;\n"
            "  error_json)\n"
            "    echo '{\"status\":\"error\",\"error\":\"simulated failure\"}'\n"
            "    exit 0;;\n"
            "esac\n"
            "echo '{\"answer\":\"grounded answer\",\"sources_used\":[\"source-1\"]}'\n",
            encoding="utf-8",
        )
        fake_nlm.chmod(0o755)

        def query(mode: str, attempts: int = 3) -> subprocess.CompletedProcess[str]:
            counter.unlink(missing_ok=True)
            env = {
                **os.environ,
                "PATH": f"{temp_path}:/usr/bin:/bin",
                "FAKE_NLM_MODE": mode,
                "FAKE_NLM_COUNT": str(counter),
                "MENO_NLM_QUERY_ATTEMPTS": str(attempts),
                "MENO_NLM_RETRY_DELAY_SECONDS": "0.001",
            }
            return subprocess.run(
                ["/bin/bash", str(wrapper), "notebook-test", "focused question"],
                cwd=ROOT, env=env, check=False, text=True, capture_output=True,
            )

        empty_retry = query("empty_then_success")
        assert empty_retry.returncode == 0, empty_retry.stderr
        assert json.loads(empty_retry.stdout)["sources_used"] == ["source-1"]
        assert counter.read_text(encoding="utf-8").strip() == "2"

        grounding_retry = query("ungrounded_then_success")
        assert grounding_retry.returncode == 0, grounding_retry.stderr
        assert json.loads(grounding_retry.stdout)["answer"] == "grounded answer"
        assert "without source grounding" in grounding_retry.stderr

        for mode in ("always_ungrounded", "error_json"):
            rejected = query(mode, attempts=2)
            assert rejected.returncode != 0
            assert not rejected.stdout
            assert "content analysis has stopped" in rejected.stderr


def check_workspace() -> None:
    catalog = json.loads((ROOT / "courses.json").read_text(encoding="utf-8"))
    assert catalog == {"default_course": "", "courses": {}}
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "The learner first imports the material they want to study into NotebookLM" in readme
    assert "Meno does not fetch, download, convert, transcribe, or upload" in readme
    canonical = {path.parent.name for path in (ROOT / "skills").glob("*/SKILL.md")}
    claude = {path.name for path in (ROOT / ".claude" / "skills").iterdir() if path.is_dir()}
    codex = {path.name for path in (ROOT / ".codex" / "skills").iterdir() if path.is_dir()}
    assert canonical == claude == codex
    for host in (".claude", ".codex"):
        for skill in canonical:
            bridge = ROOT / host / "skills" / skill / "SKILL.md"
            assert f"../../../skills/{skill}/SKILL.md" in bridge.read_text(encoding="utf-8")
            assert "Generated by tools/sync_agent_skills.py" in bridge.read_text(encoding="utf-8")
            twin_host = ".codex" if host == ".claude" else ".claude"
            twin = ROOT / twin_host / "skills" / skill / "SKILL.md"
            assert bridge.read_bytes() == twin.read_bytes()
    assert canonical == {"content-analysis", "teach-mastery-loop", "review-mastery"}
    assert not (ROOT / "skills" / "prepare-course").exists()
    assert not (ROOT / "examples").exists()
    forbidden_supply_artifacts = {
        "prepare-course", "raw_sources", "import_sources.sh",
        "normalize_to_markdown.py", "split_course_export.py",
        "build_index.py", "build_supply_package.py",
        "test_supply_pipeline.py", "test_meno_agent.py",
    }
    assert not [
        path for path in ROOT.rglob("*")
        if path.name in forbidden_supply_artifacts
    ]
    notebook_contract = "\n".join(
        (ROOT / path).read_text(encoding="utf-8")
        for path in ("AGENTS.md", "skills/content-analysis/SKILL.md")
    )
    for command in ("nlm notebook list --json", "nlm source list", "scripts/nlm_query.sh"):
        assert command in notebook_contract
    assert "Meno must never" in notebook_contract
    assert "fetch, scrape, download, normalize, split, transcribe, or upload" in notebook_contract
    setup = ROOT / "scripts" / "check_setup.sh"
    assert setup.exists()
    setup_text = setup.read_text(encoding="utf-8")
    assert 'uv tool install "notebooklm-mcp-cli==0.8.3"' in setup_text
    assert "nlm login --check" in setup_text
    assert "NotebookLM CLI is a required dependency" in readme
    assert "after **every learner response**" in re.sub(r"\s+", " ", readme)
    agent_contract = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "NotebookLM CLI is a required dependency" in agent_contract
    assert "immediately after every learner response" in agent_contract
    assert "Never claim an answer was saved unless the state command succeeded" in agent_contract
    assert "Teaching is multilingual" in agent_contract
    assert CONTENT_TOOL.exists()
    assert (ROOT / "tests" / "test_notebooklm_integration.py").exists()
    query_wrapper = (
        ROOT / "skills" / "content-analysis" / "scripts" / "nlm_query.sh"
    ).read_text(encoding="utf-8")
    assert 'nlm_grounded_query.py" "$1" "$2"' in query_wrapper
    query_guard = (
        ROOT / "skills" / "content-analysis" / "scripts" / "nlm_grounded_query.py"
    ).read_text(encoding="utf-8")
    assert 'payload.get("sources_used")' in query_guard
    assert "content analysis has stopped" in query_guard

    prohibited_pipeline_markers = (
        "yt-dlp", "faster.whisper", "course.getLessonVideoSubtitle",
        "onDemandCourses", "source add", "notebook create",
    )
    product_code = [
        path for path in ROOT.rglob("*")
        if path.is_file()
        and path.suffix in PRODUCT_CODE_SUFFIXES
        and ".git" not in path.parts
        and "tests" not in path.parts
    ]
    for path in product_code:
        body = path.read_text(encoding="utf-8")
        assert not any(marker in body for marker in prohibited_pipeline_markers), path
    for reference in (
        "book-b-series.md", "video-v-series.md", "full-series.md",
    ):
        text = (ROOT / "skills" / "content-analysis" / "references" / reference).read_text(encoding="utf-8")
        assert "Mxx" in text
        assert all(criterion in text for criterion in (
            "Accuracy", "Variation", "Feynman", "Transfer", "Communication",
        ))
    video_reference = (
        ROOT / "skills" / "content-analysis" / "references" / "video-v-series.md"
    ).read_text(encoding="utf-8")
    assert "timestamps unavailable" in video_reference
    assert "Never invent timecodes" in video_reference


def check_mastery_gate() -> None:
    with tempfile.TemporaryDirectory() as temp:
        state_root = Path(temp) / "state"
        run_state(state_root, "init")
        criteria = ("accuracy", "variation", "feynman", "transfer", "communication")
        source = "tests/fixtures/course/M01.md"
        started = run_state(
            state_root, "start", "--module", "M01", "--course", "test-course",
            "--source", source, "--date", "2026-07-20",
        )
        assert started["source"] == source
        assert run_state(state_root, "status")["resume"]["module"] == "M01"
        for criterion in criteria[:4]:
            result = run_state(
                state_root, "record", "--module", "M01", "--course", "test-course",
                "--source", source,
                "--criterion", criterion, "--pass", "--note", f"Observed {criterion}",
                "--phase", criterion, "--score", "95", "--date", "2026-07-21",
            )
            persisted = run_state(
                state_root, "status", "--course", "test-course", "--module", "M01"
            )["state"]
            assert persisted["criteria"][criterion] is True
            assert persisted["evidence"][-1]["note"] == f"Observed {criterion}"
            assert not list((state_root / "test-learner").glob("tmp*"))
        assert result["passed_criteria"] == 4
        assert result["level"] == "B"
        assert result["mastered"] is False

        result = run_state(
            state_root, "record", "--module", "M01", "--course", "test-course",
            "--source", source,
            "--criterion", "communication", "--pass",
            "--note", "Explained the mechanism in three jargon-free sentences",
            "--phase", "broadcast", "--score", "95", "--date", "2026-07-21",
        )
        assert result["passed_criteria"] == 5
        assert result["level"] == "A"
        assert result["mastered"] is True

        learner = state_root / "test-learner"
        schedule = json.loads((learner / "review_schedule.json").read_text(encoding="utf-8"))
        memory = json.loads((learner / "memory.json").read_text(encoding="utf-8"))
        assert memory["schema_version"] == 3
        assert memory["modules"]["test-course::M01"]["source"] == source
        assert schedule["modules"]["test-course::M01"]["next_review"] == "2026-07-22"
        assert "A / 95" in (learner / "Progress.md").read_text(encoding="utf-8")
        assert "5/5" in (learner / "Progress.md").read_text(encoding="utf-8")
        due = run_state(state_root, "status", "--date", "2026-07-22")
        assert due["due_reviews"][0]["key"] == "test-course::M01"

        review = run_state(
            state_root, "review", "--course", "test-course", "--module", "M01", "--pass",
            "--note", "Retrieved and transferred the idea", "--date", "2026-07-22",
        )
        assert review["next_review"] == "2026-07-25"

        review = run_state(
            state_root, "review", "--course", "test-course", "--module", "M01", "--fail",
            "--note", "Could not explain the changed case", "--date", "2026-07-25",
        )
        assert review["phase"] == "remediation"
        assert review["next_review"] == ""
        state = run_state(
            state_root, "status", "--course", "test-course", "--module", "M01"
        )
        assert state["state"]["criteria"]["accuracy"] is False

        result = run_state(
            state_root, "record", "--module", "M01", "--course", "test-course",
            "--source", source,
            "--criterion", "accuracy", "--pass",
            "--note", "Recovered the failed retrieval with a correct explanation",
            "--phase", "remediation", "--score", "95", "--date", "2026-07-25",
        )
        assert result["mastered"] is True
        state = run_state(
            state_root, "status", "--course", "test-course", "--module", "M01"
        )
        assert state["review"]["next_review"] == "2026-07-26"

        run_state(
            state_root, "start", "--module", "M02", "--course", "test-course",
            "--source", source, "--date", "2026-07-25",
        )
        resume = run_state(state_root, "status", "--date", "2026-07-25")["resume"]
        assert resume["module"] == "M02"
        assert resume["source"] == source


def check_flexible_response_evidence() -> None:
    with tempfile.TemporaryDirectory() as temp:
        state_root = Path(temp) / "state"
        source = "tests/fixtures/course/M01.md"
        run_state(
            state_root, "start", "--course", "test-course", "--module", "M01",
            "--source", source, "--date", "2026-07-21",
        )
        diagnostic = run_state(
            state_root, "record", "--course", "test-course", "--module", "M01",
            "--source", source, "--note", "Asked what the goal means", "--phase", "probe",
            "--next-action", "Clarify the goal", "--date", "2026-07-21",
        )
        assert diagnostic["observed_criteria"] == 0
        assert diagnostic["passed_criteria"] == 0

        multiple = run_state(
            state_root, "record", "--course", "test-course", "--module", "M01",
            "--source", source, "--evidence", "accuracy=pass",
            "--evidence", "transfer=fail", "--note", "Correct mechanism, weak application",
            "--phase", "pressure-test", "--score", "82", "--date", "2026-07-21",
        )
        assert multiple["observed_criteria"] == 2
        state = run_state(
            state_root, "status", "--course", "test-course", "--module", "M01"
        )["state"]
        assert state["criteria"]["accuracy"] is True
        assert state["criteria"]["transfer"] is False
        assert len(state["responses"]) == 2
        assert state["responses"][0]["evidence"] == []
        assert len(state["responses"][1]["evidence"]) == 2
        progress = (state_root / "test-learner" / "Progress.md").read_text(encoding="utf-8")
        assert "diagnostic only: Asked what the goal means" in progress
        assert "accuracy=pass, transfer=needs work" in progress


def check_concurrent_state_writes() -> None:
    with tempfile.TemporaryDirectory() as temp:
        state_root = Path(temp) / "state"
        source = "tests/fixtures/course/M01.md"
        run_state(
            state_root, "start", "--course", "concurrent-course", "--module", "M01",
            "--source", source, "--date", "2026-07-21",
        )
        processes = []
        for criterion in ("accuracy", "variation", "feynman", "transfer", "communication"):
            command = [
                sys.executable, str(STATE_TOOL), "--state-root", str(state_root),
                "--learner", "test-learner", "record", "--course", "concurrent-course",
                "--module", "M01", "--source", source, "--evidence", f"{criterion}=pass",
                "--note", f"Concurrent {criterion}", "--phase", criterion,
                "--score", "95", "--date", "2026-07-21",
            ]
            processes.append(subprocess.Popen(command, cwd=ROOT, text=True, stdout=subprocess.PIPE,
                                              stderr=subprocess.PIPE))
        for process in processes:
            stdout, stderr = process.communicate(timeout=20)
            assert process.returncode == 0, stderr or stdout

        state = run_state(
            state_root, "status", "--course", "concurrent-course", "--module", "M01"
        )["state"]
        assert all(state["criteria"].values())
        assert state["mastered"] is True
        assert len(state["responses"]) == 5
        assert state["activity_seq"] == 6


def check_transaction_recovery() -> None:
    with tempfile.TemporaryDirectory() as temp:
        state_root = Path(temp) / "state"
        run_state(
            state_root, "start", "--course", "recovery-course", "--module", "M01",
            "--source", "tests/fixtures/course/M01.md", "--date", "2026-07-21",
        )
        learner = state_root / "test-learner"
        memory = json.loads((learner / "memory.json").read_text(encoding="utf-8"))
        review = json.loads((learner / "review_schedule.json").read_text(encoding="utf-8"))
        memory["modules"]["recovery-course::M01"]["next_action"] = "Recovered transaction"
        transaction = state_root / ".transactions" / "test-learner.json"
        transaction.parent.mkdir(parents=True, exist_ok=True)
        transaction.write_text(json.dumps({
            "memory": memory,
            "review_schedule": review,
            "progress": "# Recovered transaction\n",
        }), encoding="utf-8")

        recovered = run_state(
            state_root, "status", "--course", "recovery-course", "--module", "M01"
        )["state"]
        assert recovered["next_action"] == "Recovered transaction"
        assert (learner / "Progress.md").read_text(encoding="utf-8") == "# Recovered transaction\n"
        assert not transaction.exists()


def check_two_course_isolation() -> None:
    with tempfile.TemporaryDirectory() as temp:
        state_root = Path(temp) / "state"
        source = "tests/fixtures/course/M01.md"
        criteria = ("accuracy", "variation", "feynman", "transfer", "communication")
        for course in ("course-a", "course-b"):
            run_state(
                state_root, "start", "--course", course, "--module", "M01",
                "--source", source, "--date", "2026-07-21",
            )
            for criterion in criteria:
                result = run_state(
                    state_root, "record", "--course", course, "--module", "M01",
                    "--source", source, "--criterion", criterion, "--pass",
                    "--note", f"{course} {criterion}", "--phase", criterion,
                    "--score", "95", "--date", "2026-07-21",
                )
            assert result["mastered"] is True

        status = run_state(state_root, "status", "--date", "2026-07-22")
        assert {item["key"] for item in status["due_reviews"]} == {
            "course-a::M01", "course-b::M01",
        }
        run_state(
            state_root, "review", "--course", "course-a", "--module", "M01", "--fail",
            "--note", "course A retrieval failed", "--date", "2026-07-22",
        )
        course_a = run_state(
            state_root, "status", "--course", "course-a", "--module", "M01"
        )["state"]
        course_b = run_state(
            state_root, "status", "--course", "course-b", "--module", "M01"
        )["state"]
        assert course_a["mastered"] is False
        assert course_b["mastered"] is True
        assert course_b["criteria"]["accuracy"] is True


def check_v1_state_migration() -> None:
    with tempfile.TemporaryDirectory() as temp:
        learner = Path(temp) / "state" / "test-learner"
        learner.mkdir(parents=True)
        module = {
            "course": "Old Course", "source": "old.md", "phase": "transfer",
            "score": 80, "level": "B", "mastered": False, "activity_seq": 1,
            "updated_at": "2026-07-20", "criteria": {criterion: False for criterion in (
                "accuracy", "variation", "feynman", "transfer", "communication",
            )}, "misconceptions": [], "effective_strategies": [], "evidence": [],
            "next_action": "Continue",
        }
        (learner / "memory.json").write_text(json.dumps({
            "learner_id": "test-learner", "updated": "2026-07-20", "modules": {"M01": module},
        }), encoding="utf-8")
        (learner / "review_schedule.json").write_text(json.dumps({
            "learner_id": "test-learner", "modules": {},
        }), encoding="utf-8")
        (learner / "Progress.md").write_text("# old\n", encoding="utf-8")
        status = run_state(Path(temp) / "state", "status")
        assert status["resume"]["key"] == "old-course::M01"
        migrated = json.loads((learner / "memory.json").read_text(encoding="utf-8"))
        assert migrated["schema_version"] == 3
        assert "old-course::M01" in migrated["modules"]


def check_catalog_registration() -> None:
    with tempfile.TemporaryDirectory() as temp:
        catalog = Path(temp) / "courses.json"
        source = "tests/fixtures/course/M01.md"
        checklist = "tests/fixtures/course/mastery_checklist.md"
        registered = run_catalog(
            catalog, "register", "--course-id", "new-course", "--title", "New Course",
            "--alias", "new-class", "--module", "M01", "--module-title", "First Module",
            "--source", source, "--mastery-checklist", checklist,
            "--notebook-id", "notebook-test-123", "--grounding-mode", "notebooklm",
        )
        assert registered["course_id"] == "new-course"
        assert registered["notebook_id"] == "notebook-test-123"
        assert registered["grounding_mode"] == "notebooklm"
        assert run_catalog(catalog, "resolve")["module_id"] == "M01"
        resolved = run_catalog(catalog, "resolve", "new-class")
        assert resolved["source"] == source
        assert resolved["notebook_id"] == "notebook-test-123"
        assert resolved["grounding_mode"] == "notebooklm"

        missing_notebook = subprocess.run(
            [
                sys.executable, str(CATALOG_TOOL), "--catalog", str(catalog), "register",
                "--course-id", "missing-notebook", "--title", "Missing Notebook",
                "--module", "M01", "--module-title", "Module", "--source", source,
                "--mastery-checklist", checklist, "--grounding-mode", "notebooklm",
            ],
            cwd=ROOT, check=False, text=True, capture_output=True,
        )
        assert missing_notebook.returncode != 0
        assert "notebook_id" in missing_notebook.stderr

        missing_checklist = subprocess.run(
            [
                sys.executable, str(CATALOG_TOOL), "--catalog", str(catalog), "register",
                "--course-id", "missing-checklist", "--title", "Missing Checklist",
                "--module", "M01", "--module-title", "Module", "--source", source,
                "--grounding-mode", "notebooklm", "--notebook-id", "notebook-test-456",
            ],
            cwd=ROOT, check=False, text=True, capture_output=True,
        )
        assert missing_checklist.returncode != 0

        changed_notebook = subprocess.run(
            [
                sys.executable, str(CATALOG_TOOL), "--catalog", str(catalog), "register",
                "--course-id", "new-course", "--title", "New Course", "--module", "M02",
                "--module-title", "Second", "--source", source,
                "--mastery-checklist", checklist, "--grounding-mode", "notebooklm",
                "--notebook-id", "different-notebook",
            ],
            cwd=ROOT, check=False, text=True, capture_output=True,
        )
        assert changed_notebook.returncode != 0
        assert "already uses notebook_id" in changed_notebook.stderr


def check_content_package_validation() -> None:
    source = ROOT / "tests" / "fixtures" / "course" / "M01.md"
    checklist = ROOT / "tests" / "fixtures" / "course" / "mastery_checklist.md"
    valid = subprocess.run(
        [
            sys.executable, str(CONTENT_TOOL), "validate", "--source", str(source),
            "--mastery-checklist", str(checklist), "--notebook-id", "notebook-test-123",
            "--module", "M01",
        ],
        cwd=ROOT, check=True, text=True, capture_output=True,
    )
    result = json.loads(valid.stdout)
    assert result["valid"] is True
    assert len(result["criteria"]) == 5
    assert len(result["module_sections"]) == 6

    invalid = subprocess.run(
        [
            sys.executable, str(CONTENT_TOOL), "validate", "--source", str(source),
            "--mastery-checklist", str(checklist), "--notebook-id", "wrong-notebook",
            "--module", "M01",
        ],
        cwd=ROOT, check=False, text=True, capture_output=True,
    )
    assert invalid.returncode != 0
    assert "frontmatter requires notebook_id: wrong-notebook" in invalid.stderr

    with tempfile.TemporaryDirectory() as temp:
        malformed_checklist = Path(temp) / "mastery_checklist.md"
        malformed_checklist.write_text(
            checklist.read_text(encoding="utf-8").replace("### Communication", "### Missing"),
            encoding="utf-8",
        )
        malformed = subprocess.run(
            [
                sys.executable, str(CONTENT_TOOL), "validate", "--source", str(source),
                "--mastery-checklist", str(malformed_checklist),
                "--notebook-id", "notebook-test-123", "--module", "M01",
            ],
            cwd=ROOT, check=False, text=True, capture_output=True,
        )
        assert malformed.returncode != 0
        assert "Communication" in malformed.stderr

        catalog = Path(temp) / "courses.json"
        rejected = subprocess.run(
            [
                sys.executable, str(CATALOG_TOOL), "--catalog", str(catalog), "register",
                "--course-id", "invalid-package", "--title", "Invalid Package",
                "--module", "M01", "--module-title", "Module", "--source", str(source),
                "--mastery-checklist", str(checklist), "--grounding-mode", "notebooklm",
                "--notebook-id", "wrong-notebook",
            ],
            cwd=ROOT, check=False, text=True, capture_output=True,
        )
        assert rejected.returncode != 0
        assert "frontmatter requires notebook_id: wrong-notebook" in rejected.stderr
        assert not catalog.exists()


if __name__ == "__main__":
    check_english_only()
    check_setup_preflight()
    check_grounded_query_guard()
    check_workspace()
    check_content_package_validation()
    check_catalog_registration()
    check_mastery_gate()
    check_flexible_response_evidence()
    check_concurrent_state_writes()
    check_transaction_recovery()
    check_two_course_isolation()
    check_v1_state_migration()
    print(
        "✓ agent workspace: package validation, concurrent persistence, flexible evidence, "
        "catalog isolation, mastery, migration, and review"
    )
