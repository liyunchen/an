"""LLM client abstraction.

One protocol, three backends:
- DeepSeekClient   : production default (cheap, Chinese-strong, easy 备案)
- AnthropicClient  : highest quality, for A/B and offline eval
- MockClient       : deterministic, zero-cost; lets us validate planner logic
                     without burning tokens or needing a network.

Callers depend only on `LLMClient.complete_json()`.
"""
from __future__ import annotations

import json
import os
import re
from abc import ABC, abstractmethod
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential


class LLMError(RuntimeError):
    pass


def _extract_json(text: str) -> dict[str, Any]:
    """Pull the first JSON object out of an LLM response.

    Tolerates ```json fences and leading prose, which both DeepSeek and
    Claude occasionally emit despite instructions.
    """
    text = text.strip()
    # Strip code fences if present.
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    # Fast path.
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Fallback: find the outermost {...}.
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        snippet = text[start : end + 1]
        try:
            return json.loads(snippet)
        except json.JSONDecodeError as e:
            raise LLMError(f"Could not parse JSON from LLM output: {e}\n---\n{text[:500]}")
    raise LLMError(f"No JSON object found in LLM output:\n{text[:500]}")


class LLMClient(ABC):
    """Minimal interface the planner depends on."""

    name: str = "base"

    @abstractmethod
    async def complete_json(
        self, system: str, user: str, *, temperature: float = 0.4, max_tokens: int = 4096
    ) -> dict[str, Any]:
        """Return a parsed JSON object from the model."""
        ...

    @abstractmethod
    async def complete_text(
        self, system: str, user: str, *, temperature: float = 0.6, max_tokens: int = 1024
    ) -> str:
        ...


# ---------------------------------------------------------------- DeepSeek


class DeepSeekClient(LLMClient):
    name = "deepseek"
    BASE_URL = "https://api.deepseek.com/v1/chat/completions"

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY")
        if not self.api_key:
            raise LLMError("DEEPSEEK_API_KEY not set")
        self.model = model or os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=20))
    async def _call(self, system: str, user: str, temperature: float, max_tokens: int,
                    json_mode: bool) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        async with httpx.AsyncClient(timeout=90) as client:
            resp = await client.post(
                self.BASE_URL,
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
        return data["choices"][0]["message"]["content"]

    async def complete_json(self, system, user, *, temperature=0.4, max_tokens=4096):
        raw = await self._call(system, user, temperature, max_tokens, json_mode=True)
        return _extract_json(raw)

    async def complete_text(self, system, user, *, temperature=0.6, max_tokens=1024):
        return await self._call(system, user, temperature, max_tokens, json_mode=False)


# ---------------------------------------------------------------- Anthropic


class AnthropicClient(LLMClient):
    name = "anthropic"
    BASE_URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise LLMError("ANTHROPIC_API_KEY not set")
        self.model = model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=20))
    async def _call(self, system: str, user: str, temperature: float, max_tokens: int) -> str:
        async with httpx.AsyncClient(timeout=90) as client:
            resp = await client.post(
                self.BASE_URL,
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": self.model,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                    "system": system,
                    "messages": [{"role": "user", "content": user}],
                },
            )
            resp.raise_for_status()
            data = resp.json()
        return data["content"][0]["text"]

    async def complete_json(self, system, user, *, temperature=0.4, max_tokens=4096):
        # Nudge Claude toward bare JSON.
        sys2 = system + "\n\nReturn ONLY a valid JSON object. No prose, no markdown fences."
        raw = await self._call(sys2, user, temperature, max_tokens)
        return _extract_json(raw)

    async def complete_text(self, system, user, *, temperature=0.6, max_tokens=1024):
        return await self._call(system, user, temperature, max_tokens)


# ---------------------------------------------------------------- Mock


class MockClient(LLMClient):
    """Deterministic stub. Echoes a structured plan-shaped response so the
    rule engine + assembly path can be validated with zero network/cost.

    The planner is designed so the *structure* (which KPs, what order, time
    packing) comes from the rule engine; the LLM only adds titles/rationale/
    summary. So the mock can return believable copy and the plan stays valid.
    """
    name = "mock"

    async def complete_json(self, system, user, *, temperature=0.4, max_tokens=4096):
        # The planner calls the LLM only for per-lesson copy enrichment and
        # asks for a specific shape. We detect intent by a marker in `user`.
        if "ENRICH_LESSONS" in user:
            # Parse the lesson ids the planner passed and echo copy for each.
            ids = re.findall(r'"lesson_id"\s*:\s*"([^"]+)"', user)
            return {
                "lessons": [
                    {
                        "lesson_id": lid,
                        "title": f"闯关·{lid.split('::')[-1][:8]}",
                        "rationale": "根据你的薄弱项与今日时段精选，5 分钟拿下一个高频考点。",
                    }
                    for lid in ids
                ]
            }
        return {"summary": "（mock）这是一份为在职考生定制的 7 天冲刺规划。"}

    async def complete_text(self, system, user, *, temperature=0.6, max_tokens=1024):
        return (
            "未来一周，我们先用通勤和午休时间稳住言语和资料这两个提分最快的模块，"
            "晚上集中啃判断推理里的逻辑硬骨头。每天 3-5 关，错题自动进复习关，"
            "考前坚持就是胜利。"
        )


# ---------------------------------------------------------------- Factory


def get_client(provider: str | None = None) -> LLMClient:
    provider = (provider or os.getenv("LLM_PROVIDER", "mock")).lower()
    if provider == "deepseek":
        return DeepSeekClient()
    if provider == "anthropic":
        return AnthropicClient()
    if provider == "mock":
        return MockClient()
    raise LLMError(f"Unknown LLM_PROVIDER: {provider}")
