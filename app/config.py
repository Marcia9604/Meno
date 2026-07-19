"""集中配置。所有路径/模型/端口从环境变量读取，带合理默认值。"""
from __future__ import annotations

import os
from pathlib import Path

# 本 repo 根目录
REPO_ROOT = Path(__file__).resolve().parent.parent

# 语料库：默认用仓库自带的原创示例语料（AI / 金融 / 效率），clone 下来即可跑。
# 想用自己的语料：设 DATA_REPO 指向目录，并用 CORPUS_DIRS 指定其中的子目录（逗号分隔）。
DATA_REPO = Path(os.environ.get("DATA_REPO", REPO_ROOT / "data" / "sample_corpus"))

# 语料中要索引的子目录（相对 DATA_REPO，逗号分隔）。默认对应示例语料的三个主题目录。
CORPUS_DIRS = [d.strip() for d in os.environ.get("CORPUS_DIRS", "AI,Finance,Productivity").split(",") if d.strip()]

# 索引持久化位置
INDEX_DIR = Path(os.environ.get("INDEX_DIR", REPO_ROOT / "data" / "index"))
VECTORS_PATH = INDEX_DIR / "index.npz"
CHUNKS_PATH = INDEX_DIR / "chunks.jsonl"

# 本地 embedding 模型（sentence-transformers 名称）。无 OpenAI key 时的离线检索后端。
EMBED_MODEL = os.environ.get("EMBED_MODEL", "BAAI/bge-m3")

# ---- OpenAI（生成 + 函数调用 + 可选 embedding）----
# 无 OPENAI_API_KEY 时各组件自动降级为离线实现，链路仍可跑通。
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_EMBED_MODEL = os.environ.get("OPENAI_EMBED_MODEL", "text-embedding-3-small")
OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "")  # 兼容自建/代理端点，可留空

# 分块参数
CHUNK_MAX_CHARS = int(os.environ.get("CHUNK_MAX_CHARS", "1200"))
CHUNK_MIN_CHARS = int(os.environ.get("CHUNK_MIN_CHARS", "80"))

# 检索默认 top-k
DEFAULT_TOP_K = int(os.environ.get("TOP_K", "6"))

# 服务端口
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))
