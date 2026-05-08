"""LLM Provider 单元测试。"""

import json
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from backend.core.config import LLMConfig
from backend.agent.llm_provider import LLMProvider, LLMResponse, OpenAICompatibleBackend


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    config = {
        "providers": {
            "test": {"api_key": "sk-test", "base_url": "https://api.test.com"},
            "local": {"api_key": None, "base_url": "http://localhost:11434"},
        },
        "models": {
            "m1": {"provider": "test", "model": "model-v1", "parameters": {"temperature": 0.5}},
            "m2": {"provider": "local", "model": "llama3", "parameters": {"temperature": 0.9}},
        },
        "scene_routing": {
            "narrative": {"model": "m1", "tier": "high"},
            "brainstorm": {"model": "m2", "tier": "low", "parameters": {"temperature": 1.2}},
        },
    }
    path = tmp_path / "llm.json"
    path.write_text(json.dumps(config))
    return path


@pytest.fixture
def provider(config_path: Path) -> LLMProvider:
    cfg = LLMConfig(config_path)
    return LLMProvider(cfg)


class TestLLMProvider:
    async def test_generate_mock(self, provider: LLMProvider) -> None:
        """无 httpx 时使用 mock 响应。"""
        response = await provider.generate("测试 prompt", scene="narrative")
        assert isinstance(response, LLMResponse)
        assert "[MOCK]" in response.content
        assert response.model == "model-v1"

    async def test_generate_batch(self, provider: LLMProvider) -> None:
        """批量调用返回多个响应。"""
        responses = await provider.generate_batch("测试", scene="brainstorm", count=3)
        assert len(responses) == 3
        for r in responses:
            assert isinstance(r, LLMResponse)

    async def test_scene_routing(self, provider: LLMProvider) -> None:
        """不同场景路由到不同模型。"""
        r1 = await provider.generate("test", scene="narrative")
        r2 = await provider.generate("test", scene="brainstorm")
        assert r1.model == "model-v1"
        assert r2.model == "llama3"

    async def test_unknown_scene_fallback(self, provider: LLMProvider) -> None:
        """未知场景回退到 narrative。"""
        response = await provider.generate("test", scene="nonexistent")
        assert response.model == "model-v1"
