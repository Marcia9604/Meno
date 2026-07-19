"""可插拔 embedding：本地 bge-m3 为主，离线哈希伪 embedding 为降级。

降级实现让整条链路在**没有安装模型**时也能跑通，便于验证架构；
一旦装好 sentence-transformers + 模型，自动切换到真实向量。
"""
from __future__ import annotations

import hashlib
import re
from typing import Protocol

import numpy as np

from app import config


class Embedder(Protocol):
    dim: int
    name: str

    def encode(self, texts: list[str]) -> np.ndarray:  # (n, dim) L2 归一化
        ...


class LocalEmbedder:
    """sentence-transformers 本地模型（bge-m3 等）。"""

    def __init__(self, model_name: str = config.EMBED_MODEL):
        from sentence_transformers import SentenceTransformer  # 延迟导入

        self.model = SentenceTransformer(model_name)
        self.name = model_name
        self.dim = self.model.get_sentence_embedding_dimension()

    def encode(self, texts: list[str]) -> np.ndarray:
        vecs = self.model.encode(
            texts, normalize_embeddings=True, show_progress_bar=False
        )
        return np.asarray(vecs, dtype=np.float32)


class HashEmbedder:
    """离线降级：确定性哈希伪 embedding。

    非语义，仅用于在无模型环境下把索引/检索/生成链路跑通与做冒烟测试。
    检索质量远低于真实模型——生产务必用 LocalEmbedder。
    """

    _CJK = re.compile(r"[一-鿿]")
    _WORD = re.compile(r"[a-z0-9]+")

    def __init__(self, dim: int = 512):
        self.dim = dim
        self.name = f"hash-fallback-{dim}d"

    def _tokens(self, text: str) -> list[str]:
        """英文按词、中文按「单字 + 相邻双字」切——中文无空格，靠字/双字才有重合度。"""
        text = text.lower()
        toks = self._WORD.findall(text)
        chars = self._CJK.findall(text)
        toks.extend(chars)
        toks.extend(chars[i] + chars[i + 1] for i in range(len(chars) - 1))
        return toks

    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, t in enumerate(texts):
            for tok in self._tokens(t):
                h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
                out[i, h % self.dim] += 1.0
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return out / norms


class OpenAIEmbedder:
    """OpenAI embedding（text-embedding-3-*）。需要 OPENAI_API_KEY。"""

    def __init__(self, model_name: str = config.OPENAI_EMBED_MODEL):
        from openai import OpenAI

        self._client = OpenAI(api_key=config.OPENAI_API_KEY, base_url=config.OPENAI_BASE_URL or None)
        self.name = f"openai:{model_name}"
        self.model_name = model_name
        self.dim = 1536  # text-embedding-3-small

    def encode(self, texts: list[str]) -> np.ndarray:
        resp = self._client.embeddings.create(model=self.model_name, input=texts)
        vecs = np.array([d.embedding for d in resp.data], dtype=np.float32)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return vecs / norms


def get_embedder(allow_fallback: bool = True) -> Embedder:
    """检索后端优先级：OpenAI（有 key）→ 本地 bge-m3 → 哈希降级。

    配 OPENAI_API_KEY 时用 OpenAI embedding；否则用本地 sentence-transformers
    （EMBED_MODEL 可为 HuggingFace 名称或本地路径，国内可设 HF_ENDPOINT 走镜像）。
    首次构建索引若想强制用真模型（不静默降级），设 allow_fallback=False。
    注意：换 embedder 后维度不同，需重建索引（python scripts/build_index.py）。
    """
    if config.OPENAI_API_KEY:
        try:
            return OpenAIEmbedder()
        except Exception as e:
            print(f"[embeddings] OpenAI embedding 不可用（{e.__class__.__name__}），尝试本地模型。")
    try:
        return LocalEmbedder()
    except Exception as e:  # 未安装 / 未下载模型 / 网络被拦
        hint = (
            "本地 embedding 模型不可用。可能原因与对策：\n"
            "  · 未安装：pip install sentence-transformers\n"
            "  · 网络被拦（如 huggingface.co 403）：换到不受限网络首次下载，"
            "或设 HF_ENDPOINT=https://hf-mirror.com 走镜像，\n"
            "    或先手动下载模型再把 EMBED_MODEL 指向本地目录\n"
            f"  · 原始错误：{e.__class__.__name__}: {e}"
        )
        if not allow_fallback:
            raise RuntimeError(hint) from e
        print(f"[embeddings] {hint}\n[embeddings] 暂降级为哈希伪 embedding（检索质量低，仅供跑通）。")
        return HashEmbedder()
