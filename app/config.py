"""集中配置。所有路径/模型/端口从环境变量读取，带合理默认值。"""
from __future__ import annotations

import os
from pathlib import Path

# 本 repo 根目录
REPO_ROOT = Path(__file__).resolve().parent.parent

# 语料库：deep-learning-data repo。默认假设与本 repo 同级克隆。
DATA_REPO = Path(os.environ.get("DATA_REPO", REPO_ROOT.parent / "deep-learning-data"))

# 语料中要索引的子目录（相对 DATA_REPO）
CORPUS_DIRS = [
    "Content Analysis",   # 拆解引擎产物（主语料）
    "learning_path",      # 苏格拉底教学文档
]

# 索引持久化位置
INDEX_DIR = Path(os.environ.get("INDEX_DIR", REPO_ROOT / "data" / "index"))
VECTORS_PATH = INDEX_DIR / "index.npz"
CHUNKS_PATH = INDEX_DIR / "chunks.jsonl"

# 本地 embedding 模型（sentence-transformers 名称）。多语言、中文效果好。
EMBED_MODEL = os.environ.get("EMBED_MODEL", "BAAI/bge-m3")

# 生成模型（Claude）。无 ANTHROPIC_API_KEY 时自动降级为 stub。
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# 分块参数
CHUNK_MAX_CHARS = int(os.environ.get("CHUNK_MAX_CHARS", "1200"))
CHUNK_MIN_CHARS = int(os.environ.get("CHUNK_MIN_CHARS", "80"))

# 检索默认 top-k
DEFAULT_TOP_K = int(os.environ.get("TOP_K", "6"))

# 服务端口
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))
