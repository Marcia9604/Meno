"""本地向量库：numpy 余弦检索 + jsonl 元数据。

接口刻意保持最小（add / save / load / search），
规模变大时可整体平替为 LanceDB / Chroma 而不动上层。
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app import config
from app.rag.chunker import Chunk


@dataclass
class Hit:
    chunk: Chunk
    score: float


class VectorStore:
    def __init__(self, dim: int, embedder_name: str = ""):
        self.dim = dim
        self.embedder_name = embedder_name
        self.vectors = np.zeros((0, dim), dtype=np.float32)
        self.chunks: list[Chunk] = []

    def add(self, vectors: np.ndarray, chunks: list[Chunk]) -> None:
        assert vectors.shape[0] == len(chunks)
        self.vectors = np.vstack([self.vectors, vectors.astype(np.float32)])
        self.chunks.extend(chunks)

    def save(self, vectors_path: Path = config.VECTORS_PATH,
             chunks_path: Path = config.CHUNKS_PATH) -> None:
        vectors_path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            vectors_path, vectors=self.vectors,
            dim=self.dim, embedder=self.embedder_name,
        )
        with chunks_path.open("w", encoding="utf-8") as f:
            for c in self.chunks:
                f.write(json.dumps(c.to_dict(), ensure_ascii=False) + "\n")

    @classmethod
    def load(cls, vectors_path: Path = config.VECTORS_PATH,
             chunks_path: Path = config.CHUNKS_PATH) -> "VectorStore":
        data = np.load(vectors_path, allow_pickle=True)
        store = cls(dim=int(data["dim"]), embedder_name=str(data["embedder"]))
        store.vectors = data["vectors"].astype(np.float32)
        with chunks_path.open(encoding="utf-8") as f:
            store.chunks = [Chunk.from_dict(json.loads(line)) for line in f]
        return store

    @staticmethod
    def exists() -> bool:
        return config.VECTORS_PATH.exists() and config.CHUNKS_PATH.exists()

    def search(self, query_vec: np.ndarray, k: int = config.DEFAULT_TOP_K,
               course: str | None = None) -> list[Hit]:
        """向量已 L2 归一化，点积即余弦相似度。可按课程过滤。"""
        if self.vectors.shape[0] == 0:
            return []
        q = query_vec.reshape(-1).astype(np.float32)
        sims = self.vectors @ q  # (n,)

        idx = np.argsort(-sims)
        hits: list[Hit] = []
        for i in idx:
            c = self.chunks[i]
            if course and c.course != course:
                continue
            hits.append(Hit(chunk=c, score=float(sims[i])))
            if len(hits) >= k:
                break
        return hits

    def courses(self) -> dict[str, int]:
        """课程 → chunk 数。"""
        out: dict[str, int] = {}
        for c in self.chunks:
            out[c.course] = out.get(c.course, 0) + 1
        return dict(sorted(out.items(), key=lambda kv: -kv[1]))
