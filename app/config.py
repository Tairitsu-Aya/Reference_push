from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


DEFAULT_ENDPOINTS = {
    "qwen": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "kimi": "https://api.moonshot.cn/v1",
    "glm": "https://open.bigmodel.cn/api/paas/v4",
}


@dataclass
class ArxivConfig:
    keywords: list[str]
    tags: list[str]
    authors: list[str]
    fetch_max_results: int = 50


@dataclass
class LLMConfig:
    provider: str
    api_key: str
    model: str
    endpoint: str
    temperature: float = 0.2
    timeout_seconds: int = 60


@dataclass
class FeishuConfig:
    webhook_url: str
    timeout_seconds: int = 20


@dataclass
class RuntimeConfig:
    interval_hours: float
    state_file: str
    startup_push_count: int = 5


@dataclass
class AppConfig:
    arxiv: ArxivConfig
    llm: LLMConfig
    feishu: FeishuConfig
    runtime: RuntimeConfig


def _require(data: dict[str, Any], key: str) -> Any:
    if key not in data:
        raise ValueError(f"Missing required config field: {key}")
    return data[key]


def load_config(path: str | Path) -> AppConfig:
    cfg_path = Path(path)
    if not cfg_path.exists():
        raise FileNotFoundError(f"Config file not found: {cfg_path}")

    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    arxiv_raw = _require(raw, "arxiv")
    llm_raw = _require(raw, "llm")
    feishu_raw = _require(raw, "feishu")
    runtime_raw = _require(raw, "runtime")

    arxiv_cfg = ArxivConfig(
        keywords=list(arxiv_raw.get("keywords", [])),
        tags=list(arxiv_raw.get("tags", [])),
        authors=list(arxiv_raw.get("authors", [])),
        fetch_max_results=int(arxiv_raw.get("fetch_max_results", 50)),
    )
    if not (arxiv_cfg.keywords or arxiv_cfg.tags or arxiv_cfg.authors):
        raise ValueError("At least one of arxiv.keywords/tags/authors must be set.")
    if arxiv_cfg.fetch_max_results <= 0:
        raise ValueError("arxiv.fetch_max_results must be > 0")

    provider = str(_require(llm_raw, "provider")).strip().lower()
    if provider not in DEFAULT_ENDPOINTS:
        raise ValueError(f"Unsupported llm.provider: {provider}")
    endpoint = str(llm_raw.get("endpoint", "")).strip() or DEFAULT_ENDPOINTS[provider]
    llm_cfg = LLMConfig(
        provider=provider,
        api_key=str(_require(llm_raw, "api_key")).strip(),
        model=str(_require(llm_raw, "model")).strip(),
        endpoint=endpoint.rstrip("/"),
        temperature=float(llm_raw.get("temperature", 0.2)),
        timeout_seconds=int(llm_raw.get("timeout_seconds", 60)),
    )
    if not llm_cfg.api_key:
        raise ValueError("llm.api_key must not be empty")
    if not llm_cfg.model:
        raise ValueError("llm.model must not be empty")

    feishu_cfg = FeishuConfig(
        webhook_url=str(_require(feishu_raw, "webhook_url")).strip(),
        timeout_seconds=int(feishu_raw.get("timeout_seconds", 20)),
    )
    if not feishu_cfg.webhook_url:
        raise ValueError("feishu.webhook_url must not be empty")

    runtime_cfg = RuntimeConfig(
        interval_hours=float(_require(runtime_raw, "interval_hours")),
        state_file=str(runtime_raw.get("state_file", "data/seen_papers.json")),
        startup_push_count=int(runtime_raw.get("startup_push_count", 5)),
    )
    if runtime_cfg.interval_hours <= 0:
        raise ValueError("runtime.interval_hours must be > 0")
    if runtime_cfg.startup_push_count <= 0:
        raise ValueError("runtime.startup_push_count must be > 0")

    return AppConfig(
        arxiv=arxiv_cfg,
        llm=llm_cfg,
        feishu=feishu_cfg,
        runtime=runtime_cfg,
    )
