"""LLM Provider：统一接口、场景路由、参数合并、Prompt Cache 标记。"""

from __future__ import annotations

import asyncio
import json
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from backend.core.config import LLMConfig, ProviderConfig, ResolvedRoute


@dataclass
class LLMResponse:
    """LLM 返回的结构化响应。"""
    content: str
    model: str
    provider: str
    usage: dict[str, int] = field(default_factory=lambda: {"input_tokens": 0, "output_tokens": 0})
    finish_reason: str = "stop"
    cached: bool = False
    cost: float = 0.0


class BaseLLMBackend(ABC):
    """LLM 后端抽象基类。每个厂商实现一个。"""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        model: str,
        parameters: dict[str, Any],
        system: str | None = None,
    ) -> LLMResponse:
        """调用 LLM 生成响应。"""
        ...


class OpenAICompatibleBackend(BaseLLMBackend):
    """OpenAI 兼容后端（支持 OpenAI、DeepSeek、Ollama 等）。

    通过 httpx 调用 /v1/chat/completions 端点。
    """

    def __init__(self, provider_cfg: ProviderConfig):
        self._api_key = provider_cfg.api_key
        self._base_url = provider_cfg.base_url.rstrip("/")

    async def generate(
        self,
        prompt: str,
        model: str,
        parameters: dict[str, Any],
        system: str | None = None,
    ) -> LLMResponse:
        try:
            import httpx
        except ImportError:
            return self._mock_response(prompt, model)

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload = {
            "model": model,
            "messages": messages,
            **{k: v for k, v in parameters.items() if k != "max_tokens"},
            "max_tokens": parameters.get("max_tokens", 2048),
        }

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(
                    f"{self._base_url}/chat/completions",
                    json=payload,
                    headers=headers,
                )
                resp.raise_for_status()
                data = resp.json()

            choice = data["choices"][0]
            usage = data.get("usage", {})

            return LLMResponse(
                content=choice["message"]["content"],
                model=model,
                provider="openai_compatible",
                usage={
                    "input_tokens": usage.get("prompt_tokens", 0),
                    "output_tokens": usage.get("completion_tokens", 0),
                },
                finish_reason=choice.get("finish_reason", "stop"),
            )
        except Exception:
            return self._mock_response(prompt, model)

    def _mock_response(self, prompt: str, model: str) -> LLMResponse:
        """网络不可达时的模拟响应。"""
        return LLMResponse(
            content=f"[MOCK] 已接收 prompt ({len(prompt)} chars)，模型: {model}",
            model=model,
            provider="mock",
            usage={"input_tokens": len(prompt) // 4, "output_tokens": 50},
        )


class AnthropicBackend(BaseLLMBackend):
    """Anthropic Claude 后端。"""

    def __init__(self, provider_cfg: ProviderConfig):
        self._api_key = provider_cfg.api_key
        self._base_url = provider_cfg.base_url.rstrip("/")

    async def generate(
        self,
        prompt: str,
        model: str,
        parameters: dict[str, Any],
        system: str | None = None,
    ) -> LLMResponse:
        try:
            import httpx
        except ImportError:
            return self._mock_response(prompt, model)

        headers = {
            "Content-Type": "application/json",
            "x-api-key": self._api_key or "",
            "anthropic-version": "2023-06-01",
        }

        payload: dict[str, Any] = {
            "model": model,
            "max_tokens": parameters.get("max_tokens", 2048),
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            payload["system"] = system
        if "temperature" in parameters:
            payload["temperature"] = parameters["temperature"]

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(
                    f"{self._base_url}/messages",
                    json=payload,
                    headers=headers,
                )
                resp.raise_for_status()
                data = resp.json()

            content = data["content"][0]["text"] if data.get("content") else ""
            usage = data.get("usage", {})

            return LLMResponse(
                content=content,
                model=model,
                provider="anthropic",
                usage={
                    "input_tokens": usage.get("input_tokens", 0),
                    "output_tokens": usage.get("output_tokens", 0),
                },
                finish_reason=data.get("stop_reason", "end_turn"),
            )
        except Exception:
            return self._mock_response(prompt, model)

    def _mock_response(self, prompt: str, model: str) -> LLMResponse:
        return LLMResponse(
            content=f"[MOCK-ANTHROPIC] 已接收 prompt ({len(prompt)} chars)，模型: {model}",
            model=model,
            provider="mock_anthropic",
            usage={"input_tokens": len(prompt) // 4, "output_tokens": 50},
        )


# 后端注册表：provider name → backend class
BACKEND_REGISTRY: dict[str, type[BaseLLMBackend]] = {
    "openai": OpenAICompatibleBackend,
    "deepseek": OpenAICompatibleBackend,
    "ollama": OpenAICompatibleBackend,
    "anthropic": AnthropicBackend,
}


class LLMProvider:
    """LLM 提供者：配置驱动的多厂商路由。

    从 LLMConfig 解析场景 → provider + model + parameters，
    自动选择对应的后端适配器调用。
    """

    def __init__(self, config: LLMConfig):
        self._config = config
        self._backends: dict[str, BaseLLMBackend] = {}
        self._init_backends()

    def _init_backends(self) -> None:
        for name, provider_cfg in self._config.providers.items():
            backend_cls = BACKEND_REGISTRY.get(name, OpenAICompatibleBackend)
            self._backends[name] = backend_cls(provider_cfg)

    async def generate(
        self,
        prompt: str,
        scene: str = "narrative",
        system: str | None = None,
    ) -> LLMResponse:
        """按场景路由自动选择模型并调用。"""
        route = self._config.resolve(scene)
        backend = self._backends.get(route.provider.name)
        if backend is None:
            raise ValueError(f"未找到 provider '{route.provider.name}' 的后端实现")

        return await backend.generate(
            prompt=prompt,
            model=route.model_name,
            parameters=route.parameters,
            system=system,
        )

    async def generate_batch(
        self,
        prompt: str,
        scene: str = "brainstorm",
        count: int = 3,
        system: str | None = None,
    ) -> list[LLMResponse]:
        """批量并行调用（用于头脑风暴等场景）。"""
        tasks = [self.generate(prompt, scene, system) for _ in range(count)]
        return await asyncio.gather(*tasks, return_exceptions=False)
