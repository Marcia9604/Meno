"""在线检索：加载索引 + 用同一 embedder 编码 query + top-k。

单例缓存，避免每次请求重复加载索引与模型。
"""
from __future__ import annotations

from functools import lru_cache

from app import config
from app.rag import embeddings
from app.rag.store import Hit, VectorStore


class Retriever:
    def __init__(self):
        if not VectorStore.exists():
            raise FileNotFoundError(
                "索引不存在，请先运行：python scripts/build_index.py"
            )
        self.store = VectorStore.load()
        self.embedder = embeddings.get_embedder()
        if self.embedder.dim != self.store.dim:
            print(
                f"[retriever] 警告：当前 embedder 维度 {self.embedder.dim} "
                f"≠ 索引维度 {self.store.dim}（索引由 {self.store.embedder_name} 构建）。"
                "请用同一模型重建索引。"
            )

    def search(self, query: str, k: int = config.DEFAULT_TOP_K,
               course: str | None = None) -> list[Hit]:
        qvec = self.embedder.encode([query])[0]
        return self.store.search(qvec, k=k, course=course)


@lru_cache(maxsize=1)
def get_retriever() -> Retriever:
    return Retriever()
