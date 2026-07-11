#!/usr/bin/env python3
"""构建/重建 RAG 索引。

用法：
    python scripts/build_index.py
环境变量：
    DATA_REPO   语料库路径（默认 ../deep-learning-data）
    EMBED_MODEL 本地 embedding 模型（默认 BAAI/bge-m3）
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.rag.indexer import build_index  # noqa: E402

if __name__ == "__main__":
    build_index()
