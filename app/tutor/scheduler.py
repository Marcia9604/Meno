"""艾宾浩斯复习调度。

对应 CLAUDE.md §A1：模块达 A（≥90）后写入 review_schedule.json，按间隔表排下次复习。
间隔（review_count → 天数）：0→1, 1→3, 2→7, 3→14, 4+→30。

调度文件默认落到本 repo 的 data/review_schedule.json；也可通过 SCHEDULE_PATH 指到
deep-learning-data 的同名文件，与既有教学系统共用一份。
"""
from __future__ import annotations

import json
import os
from datetime import date, timedelta
from pathlib import Path

from app import config

SCHEDULE_PATH = Path(
    os.environ.get("SCHEDULE_PATH", Path(config.REPO_ROOT) / "data" / "review_schedule.json")
)

# review_count → 下次间隔（天）
INTERVALS = {0: 1, 1: 3, 2: 7, 3: 14}
INTERVAL_MAX = 30


def _load() -> dict:
    if SCHEDULE_PATH.exists():
        return json.loads(SCHEDULE_PATH.read_text(encoding="utf-8"))
    return {"last_updated": "", "modules": {}}


def _save(data: dict) -> None:
    SCHEDULE_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEDULE_PATH.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _interval(review_count: int) -> int:
    return INTERVALS.get(review_count, INTERVAL_MAX)


def _key(course: str, module_id: str) -> str:
    return f"{course}::{module_id}"


def record_completion(course: str, module_id: str, title: str, mastery: str,
                      today: date | None = None) -> dict:
    """模块达 A 后调用：新建/更新调度记录，排下一次复习。返回该条记录。"""
    today = today or date.today()
    data = _load()
    key = _key(course, module_id)
    entry = data["modules"].get(key)

    if entry is None:
        entry = {
            "course": course,
            "title": title,
            "completed_date": today.isoformat(),
            "mastery": mastery,
            "review_history": [],
            "review_count": 0,
            "next_review": (today + timedelta(days=_interval(0))).isoformat(),
        }
    else:
        # 一次复习完成 → count+1，按新间隔排期
        entry["review_history"].append(today.isoformat())
        entry["review_count"] += 1
        entry["mastery"] = mastery
        entry["next_review"] = (
            today + timedelta(days=_interval(entry["review_count"]))
        ).isoformat()

    data["modules"][key] = entry
    data["last_updated"] = today.isoformat()
    _save(data)
    return entry


def due_modules(today: date | None = None) -> list[dict]:
    """返回 next_review ≤ 今日的模块（含逾期天数）。"""
    today = today or date.today()
    data = _load()
    out = []
    for key, e in data["modules"].items():
        nr = date.fromisoformat(e["next_review"])
        if nr <= today:
            out.append({**e, "key": key, "overdue_days": (today - nr).days})
    return sorted(out, key=lambda x: -x["overdue_days"])
