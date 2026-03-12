from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests

from .arxiv_client import Paper
from .config import LLMConfig


@dataclass
class LLMResult:
    summary_zh: str
    highlights: list[str]


class LLMClient:
    def __init__(self, config: LLMConfig) -> None:
        self.config = config

    def summarize(self, paper: Paper) -> LLMResult:
        content = self._request_completion(paper)
        return self._parse_response(content)

    def _request_completion(self, paper: Paper) -> str:
        endpoint = self.config.endpoint.rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }
        prompt = (
            "请基于下面论文信息输出中文结果，严格使用此格式：\n"
            "总结：<2-3句话>\n"
            "亮点：\n"
            "1. <亮点1>\n"
            "2. <亮点2>\n"
            "3. <亮点3>\n\n"
            f"标题：{paper.title}\n"
            f"作者：{', '.join(paper.authors)}\n"
            f"分类：{', '.join(paper.categories)}\n"
            f"摘要：{paper.summary}\n"
        )
        payload: dict[str, Any] = {
            "model": self.config.model,
            "temperature": self.config.temperature,
            "messages": [
                {
                    "role": "system",
                    "content": "你是科研论文助手，擅长用中文提炼摘要并指出贡献亮点。",
                },
                {"role": "user", "content": prompt},
            ],
        }
        resp = requests.post(
            endpoint,
            headers=headers,
            json=payload,
            timeout=self.config.timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        return (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
            .strip()
        )

    def _parse_response(self, text: str) -> LLMResult:
        summary = ""
        highlights: list[str] = []
        in_highlights = False

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("总结："):
                summary = line.replace("总结：", "", 1).strip()
                in_highlights = False
                continue
            if line.startswith("亮点："):
                in_highlights = True
                continue
            if in_highlights:
                normalized = line
                if normalized[:2] in {"1.", "2.", "3.", "4.", "5."}:
                    normalized = normalized[2:].strip()
                highlights.append(normalized)
            elif not summary:
                summary = line

        if not summary:
            summary = text if text else "模型未返回有效总结。"
        if not highlights:
            highlights = ["模型未按指定格式返回亮点，请检查模型配置或提示词。"]
        return LLMResult(summary_zh=summary, highlights=highlights[:5])
