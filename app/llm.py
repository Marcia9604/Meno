"""统一的 OpenAI LLM 客户端。

所有需要大模型的组件都通过它调用 OpenAI（生成 / 流式 / 函数调用）。
未配置 OPENAI_API_KEY 时 `available == False`，各组件自动降级为离线实现，
使整条链路无 key 也能跑通、可测试。
"""
from __future__ import annotations

import json
from typing import Iterator

from app import config


class LLMClient:
    def __init__(self):
        self._client = None
        if config.OPENAI_API_KEY:
            try:
                from openai import OpenAI

                self._client = OpenAI(api_key=config.OPENAI_API_KEY, base_url=config.OPENAI_BASE_URL or None)
            except Exception as e:  # 未安装 / 初始化失败
                print(f"[llm] OpenAI 初始化失败，降级为离线：{e}")
                self._client = None

    @property
    def available(self) -> bool:
        return self._client is not None

    def complete(self, system: str, user: str, max_tokens: int = 512) -> str:
        """一次性生成，返回纯文本。"""
        resp = self._client.chat.completions.create(
            model=config.OPENAI_MODEL, max_tokens=max_tokens,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return resp.choices[0].message.content or ""

    def stream(self, system: str, messages: list[dict]) -> Iterator[str]:
        """流式生成，逐段吐文本。messages 为 [{role, content}]。"""
        api_msgs = [{"role": "system", "content": system}] + \
                   [{"role": m["role"], "content": m["content"]} for m in messages]
        stream = self._client.chat.completions.create(
            model=config.OPENAI_MODEL, messages=api_msgs, max_tokens=1024, stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta

    def call_with_tools(self, system: str, user: str, tools: list[dict]) -> dict | None:
        """函数调用（agent 的核心）：把工具交给模型，返回它选择调用的 {name, args}；
        若模型没调工具则返回 None。tools 为 [{name, description, input_schema}]。"""
        oai_tools = [{"type": "function", "function": {
            "name": t["name"], "description": t["description"], "parameters": t["input_schema"],
        }} for t in tools]
        resp = self._client.chat.completions.create(
            model=config.OPENAI_MODEL, max_tokens=400,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            tools=oai_tools, tool_choice="auto",
        )
        calls = resp.choices[0].message.tool_calls
        if not calls:
            return None
        call = calls[0]
        try:
            args = json.loads(call.function.arguments or "{}")
        except json.JSONDecodeError:
            args = {}
        return {"name": call.function.name, "args": args}


_llm: LLMClient | None = None


def get_llm() -> LLMClient:
    global _llm
    if _llm is None:
        _llm = LLMClient()
    return _llm
