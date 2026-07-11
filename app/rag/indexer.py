"""离线索引构建：遍历语料 → 分块 → 本地 embedding → 持久化。"""
from __future__ import annotations

from app import config
from app.rag import embeddings
from app.rag.chunker import chunk_markdown, course_of, iter_corpus_files
from app.rag.store import VectorStore


def build_index(batch_size: int = 64, strict: bool = False) -> VectorStore:
    """strict=True 时若真模型加载失败直接报错，不静默降级为哈希（首次正式建库用）。"""
    embedder = embeddings.get_embedder(allow_fallback=not strict)
    print(f"[indexer] embedder = {embedder.name} (dim={embedder.dim})")

    all_chunks = []
    n_files = 0
    for path in iter_corpus_files():
        try:
            md = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        course = course_of(path)
        rel = str(path.relative_to(config.DATA_REPO))
        all_chunks.extend(chunk_markdown(md, course=course, file=rel))
        n_files += 1

    print(f"[indexer] {n_files} 个文件 → {len(all_chunks)} 个 chunk，开始编码…")
    if not all_chunks:
        raise SystemExit(
            f"未找到语料。请确认 DATA_REPO 路径正确：{config.DATA_REPO}"
        )

    store = VectorStore(dim=embedder.dim, embedder_name=embedder.name)
    for i in range(0, len(all_chunks), batch_size):
        batch = all_chunks[i : i + batch_size]
        vecs = embedder.encode([c.text for c in batch])
        store.add(vecs, batch)
        print(f"\r[indexer] 编码 {min(i + batch_size, len(all_chunks))}/{len(all_chunks)}",
              end="", flush=True)
    print()

    store.save()
    print(f"[indexer] 已保存 → {config.VECTORS_PATH}")
    print(f"[indexer] 课程分布：{store.courses()}")
    return store


if __name__ == "__main__":
    import sys

    build_index(strict="--strict" in sys.argv)
