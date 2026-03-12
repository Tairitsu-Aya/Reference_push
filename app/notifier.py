from __future__ import annotations

from typing import Any

import requests


class FeishuNotifier:
    def __init__(self, webhook_url: str, timeout_seconds: int = 20) -> None:
        self.webhook_url = webhook_url
        self.timeout_seconds = timeout_seconds

    def send_text(self, text: str) -> None:
        self._post({"msg_type": "text", "content": {"text": text}})

    def send_card(self, card: dict[str, Any]) -> None:
        self._post({"msg_type": "interactive", "card": card})

    def _post(self, payload: dict[str, Any]) -> None:
        resp = requests.post(
            self.webhook_url,
            json=payload,
            timeout=self.timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("code", 0) != 0:
            raise RuntimeError(f"Feishu webhook error: {data}")
