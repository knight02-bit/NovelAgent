"""配置系统：加载 config/llm.json，三层引用校验，参数合并。"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULTS: dict[str, Any] = {
    "temperature": 0.7,
    "max_tokens": 2048,
}


class ConfigError(Exception):
    """配置加载或校验错误。"""


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    api_key: str | None
    base_url: str


@dataclass(frozen=True)
class ModelConfig:
    name: str
    provider: str
    model: str
    parameters: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SceneRoute:
    scene: str
    model: str
    tier: str | None = None
    parameters: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ResolvedRoute:
    """经过三层合并后的最终路由结果。"""
    provider: ProviderConfig
    model_name: str
    parameters: dict[str, Any]
    tier: str | None


class LLMConfig:
    """LLM 配置管理器。

    三层结构：providers（连接）→ models（模型定义）→ scene_routing（场景路由）
    参数合并链：系统默认值 < model 定义 < scene 覆盖
    """

    def __init__(self, config_path: str | Path = "config/llm.json"):
        self._path = Path(config_path)
        self._raw: dict[str, Any] = {}
        self._providers: dict[str, ProviderConfig] = {}
        self._models: dict[str, ModelConfig] = {}
        self._scene_routing: dict[str, SceneRoute] = {}
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            raise ConfigError(f"配置文件不存在: {self._path}")

        with open(self._path, encoding="utf-8") as f:
            self._raw = json.load(f)

        self._parse_providers()
        self._parse_models()
        self._parse_scene_routing()
        self._validate_references()

    def _parse_providers(self) -> None:
        for name, cfg in self._raw.get("providers", {}).items():
            if "base_url" not in cfg:
                raise ConfigError(f"providers.{name} 缺少 base_url")
            self._providers[name] = ProviderConfig(
                name=name,
                api_key=cfg.get("api_key"),
                base_url=cfg["base_url"],
            )

    def _parse_models(self) -> None:
        for name, cfg in self._raw.get("models", {}).items():
            if "provider" not in cfg:
                raise ConfigError(f"models.{name} 缺少 provider")
            if "model" not in cfg:
                raise ConfigError(f"models.{name} 缺少 model")
            self._models[name] = ModelConfig(
                name=name,
                provider=cfg["provider"],
                model=cfg["model"],
                parameters=cfg.get("parameters", {}),
            )

    def _parse_scene_routing(self) -> None:
        for scene, cfg in self._raw.get("scene_routing", {}).items():
            if "model" not in cfg:
                raise ConfigError(f"scene_routing.{scene} 缺少 model")
            self._scene_routing[scene] = SceneRoute(
                scene=scene,
                model=cfg["model"],
                tier=cfg.get("tier"),
                parameters=cfg.get("parameters", {}),
            )

    def _validate_references(self) -> None:
        for model_cfg in self._models.values():
            if model_cfg.provider not in self._providers:
                raise ConfigError(
                    f"models.{model_cfg.name} 引用的 provider '{model_cfg.provider}' 不存在于 providers 中"
                )
        for scene_cfg in self._scene_routing.values():
            if scene_cfg.model not in self._models:
                raise ConfigError(
                    f"scene_routing.{scene_cfg.scene} 引用的 model '{scene_cfg.model}' 不存在于 models 中"
                )

    def resolve(self, scene: str) -> ResolvedRoute:
        """解析场景 → 最终路由结果（含合并后参数）。"""
        route = self._scene_routing.get(scene)
        if route is None:
            route = self._scene_routing.get("narrative")
            if route is None:
                raise ConfigError(f"场景 '{scene}' 未配置，且无默认 'narrative' 场景")

        model_cfg = self._models[route.model]
        provider_cfg = self._providers[model_cfg.provider]

        params = {**DEFAULTS, **model_cfg.parameters, **route.parameters}

        return ResolvedRoute(
            provider=provider_cfg,
            model_name=model_cfg.model,
            parameters=params,
            tier=route.tier,
        )

    @property
    def providers(self) -> dict[str, ProviderConfig]:
        return dict(self._providers)

    @property
    def models(self) -> dict[str, ModelConfig]:
        return dict(self._models)

    @property
    def scene_routing(self) -> dict[str, SceneRoute]:
        return dict(self._scene_routing)
