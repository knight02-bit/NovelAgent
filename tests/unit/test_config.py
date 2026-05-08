"""配置系统单元测试。"""

import json
import pytest
from pathlib import Path

from backend.core.config import LLMConfig, ConfigError, DEFAULTS


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    """创建测试用配置文件。"""
    config = {
        "providers": {
            "test_provider": {
                "api_key": "sk-test",
                "base_url": "https://api.test.com",
            },
            "local": {
                "api_key": None,
                "base_url": "http://localhost:11434",
            },
        },
        "models": {
            "test-model": {
                "provider": "test_provider",
                "model": "test-model-v1",
                "parameters": {"temperature": 0.5, "max_tokens": 1024},
            },
            "local-model": {
                "provider": "local",
                "model": "llama3:8b",
                "parameters": {"temperature": 0.9},
            },
        },
        "scene_routing": {
            "narrative": {"model": "test-model", "tier": "high"},
            "brainstorm": {
                "model": "local-model",
                "tier": "low",
                "parameters": {"temperature": 1.2},
            },
        },
    }
    path = tmp_path / "llm.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


class TestLLMConfig:
    def test_load_success(self, config_path: Path) -> None:
        cfg = LLMConfig(config_path)
        assert len(cfg.providers) == 2
        assert len(cfg.models) == 2
        assert len(cfg.scene_routing) == 2

    def test_file_not_found(self, tmp_path: Path) -> None:
        with pytest.raises(ConfigError, match="不存在"):
            LLMConfig(tmp_path / "nonexistent.json")

    def test_missing_provider_reference(self, tmp_path: Path) -> None:
        config = {
            "providers": {"p1": {"api_key": "k", "base_url": "https://x.com"}},
            "models": {
                "m1": {"provider": "nonexistent", "model": "x"},
            },
            "scene_routing": {"narrative": {"model": "m1"}},
        }
        path = tmp_path / "bad.json"
        path.write_text(json.dumps(config))
        with pytest.raises(ConfigError, match="provider.*nonexistent"):
            LLMConfig(path)

    def test_missing_model_reference(self, tmp_path: Path) -> None:
        config = {
            "providers": {"p1": {"api_key": "k", "base_url": "https://x.com"}},
            "models": {
                "m1": {"provider": "p1", "model": "x"},
            },
            "scene_routing": {"narrative": {"model": "nonexistent"}},
        }
        path = tmp_path / "bad.json"
        path.write_text(json.dumps(config))
        with pytest.raises(ConfigError, match="model.*nonexistent"):
            LLMConfig(path)

    def test_resolve_narrative(self, config_path: Path) -> None:
        cfg = LLMConfig(config_path)
        result = cfg.resolve("narrative")
        assert result.provider.name == "test_provider"
        assert result.model_name == "test-model-v1"
        assert result.tier == "high"
        # model 参数覆盖默认值
        assert result.parameters["temperature"] == 0.5
        assert result.parameters["max_tokens"] == 1024

    def test_resolve_with_scene_override(self, config_path: Path) -> None:
        cfg = LLMConfig(config_path)
        result = cfg.resolve("brainstorm")
        assert result.model_name == "llama3:8b"
        # scene 覆盖 model 的 temperature
        assert result.parameters["temperature"] == 1.2
        # model 定义了 temperature 但没定义 max_tokens，使用默认值
        assert result.parameters["max_tokens"] == DEFAULTS["max_tokens"]

    def test_resolve_unknown_scene_fallback(self, config_path: Path) -> None:
        cfg = LLMConfig(config_path)
        result = cfg.resolve("unknown_scene")
        # 回退到 narrative
        assert result.model_name == "test-model-v1"

    def test_null_api_key(self, config_path: Path) -> None:
        cfg = LLMConfig(config_path)
        local = cfg.providers["local"]
        assert local.api_key is None

    def test_parameter_merge_chain(self, config_path: Path) -> None:
        """验证合并链：默认值 < model 定义 < scene 覆盖。"""
        cfg = LLMConfig(config_path)
        result = cfg.resolve("brainstorm")
        # DEFAULTS.temperature=0.7, model.temperature=0.9, scene.temperature=1.2
        assert result.parameters["temperature"] == 1.2
        # DEFAULTS.max_tokens=2048, model 未定义, scene 未定义
        assert result.parameters["max_tokens"] == DEFAULTS["max_tokens"]
