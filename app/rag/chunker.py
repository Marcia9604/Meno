"""Markdown 标题感知分块。

按标题层级切块，每块保留 (course, file, heading_path) 元数据，
使检索结果能精确回指"哪门课 / 哪个文件 / 哪一节"。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

from app import config

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


@dataclass
class Chunk:
    text: str
    course: str
    file: str            # 相对 DATA_REPO 的路径
    heading_path: list[str] = field(default_factory=list)
    chunk_id: str = ""

    @property
    def heading(self) -> str:
        return " › ".join(self.heading_path) if self.heading_path else "(文首)"

    def to_dict(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "text": self.text,
            "course": self.course,
            "file": self.file,
            "heading_path": self.heading_path,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Chunk":
        return cls(
            text=d["text"],
            course=d["course"],
            file=d["file"],
            heading_path=d.get("heading_path", []),
            chunk_id=d.get("chunk_id", ""),
        )


def _flush(buf: list[str], heading_stack: list[str], course: str,
           file: str, idx: int) -> Chunk | None:
    text = "\n".join(buf).strip()
    if len(text) < config.CHUNK_MIN_CHARS:
        return None
    return Chunk(
        text=text,
        course=course,
        file=file,
        heading_path=list(heading_stack),
        chunk_id=f"{file}#{idx}",
    )


def chunk_markdown(md: str, course: str, file: str) -> list[Chunk]:
    """把一个 markdown 文档切成若干 Chunk。

    策略：以标题为自然边界。同一节内若超过 CHUNK_MAX_CHARS，则按段落续切，
    但沿用当前标题路径，保证上下文可追溯。
    """
    chunks: list[Chunk] = []
    heading_stack: list[str] = []
    buf: list[str] = []
    idx = 0

    def commit():
        nonlocal buf, idx
        c = _flush(buf, heading_stack, course, file, idx)
        if c:
            chunks.append(c)
            idx += 1
        buf = []

    for line in md.splitlines():
        m = _HEADING.match(line)
        if m:
            # 遇到新标题：先结算上一节
            commit()
            level = len(m.group(1))
            title = m.group(2).strip()
            # 维护标题栈：截断到 level-1 深度再压入
            heading_stack = heading_stack[: level - 1]
            while len(heading_stack) < level - 1:
                heading_stack.append("")
            heading_stack.append(title)
            continue

        buf.append(line)
        # 超长则在段落空行处切分
        if sum(len(x) for x in buf) >= config.CHUNK_MAX_CHARS and line.strip() == "":
            commit()

    commit()
    return chunks


def iter_corpus_files() -> Iterator[Path]:
    """遍历语料库中所有 markdown 文件。"""
    for sub in config.CORPUS_DIRS:
        base = config.DATA_REPO / sub
        if not base.exists():
            continue
        for p in base.rglob("*.md"):
            yield p


def course_of(path: Path) -> str:
    """从文件路径推断课程名：语料子目录下的第一层目录名。"""
    for sub in config.CORPUS_DIRS:
        base = config.DATA_REPO / sub
        try:
            rel = path.relative_to(base)
        except ValueError:
            continue
        parts = rel.parts
        return parts[0] if len(parts) > 1 else sub
    return "misc"
