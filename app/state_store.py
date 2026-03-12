from __future__ import annotations

import json
from pathlib import Path
from typing import TypedDict


class State(TypedDict):
    seen_ids: list[str]


def load_state(path: str) -> State:
    p = Path(path)
    if not p.exists():
        return {"seen_ids": []}
    data = json.loads(p.read_text(encoding="utf-8"))
    seen_ids = data.get("seen_ids", [])
    if not isinstance(seen_ids, list):
        seen_ids = []
    return {"seen_ids": [str(x) for x in seen_ids]}


def save_state(path: str, state: State) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def merge_seen_ids(old_ids: list[str], new_ids: list[str], limit: int = 5000) -> list[str]:
    merged = []
    seen = set()
    for pid in [*new_ids, *old_ids]:
        if pid in seen:
            continue
        seen.add(pid)
        merged.append(pid)
        if len(merged) >= limit:
            break
    return merged

