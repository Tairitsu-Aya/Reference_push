from __future__ import annotations

from dataclasses import dataclass
import logging
import time
from typing import Any

from .arxiv_client import Paper, fetch_papers
from .config import AppConfig
from .llm_client import LLMClient
from .notifier import FeishuNotifier
from .state_store import load_state, merge_seen_ids, save_state


@dataclass
class PaperDigest:
    paper: Paper
    matched_terms: list[str]
    summary_zh: str
    highlights: list[str]


class ReferencePushService:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.llm_client = LLMClient(config.llm)
        self.notifier = FeishuNotifier(
            webhook_url=config.feishu.webhook_url,
            timeout_seconds=config.feishu.timeout_seconds,
        )
        self.logger = logging.getLogger(self.__class__.__name__)

    def run_once(self) -> None:
        self.logger.info("Fetching papers from arXiv...")
        papers = fetch_papers(self.config.arxiv)
        if not papers:
            self.logger.info("No paper fetched for current query.")
            return

        state = load_state(self.config.runtime.state_file)
        seen = set(state["seen_ids"])
        selected = self._select_new_papers(papers, seen)
        if not selected:
            self.logger.info("No new paper needs push.")
            return

        self.logger.info("Selected %d papers to process.", len(selected))
        digests = [self._digest_one(p) for p in selected]

        # Do not update state if push fails, so we avoid missing any paper.
        for idx, digest in enumerate(digests, start=1):
            card = self._format_feishu_card(idx, len(digests), digest)
            self.notifier.send_card(card)
            time.sleep(0.3)

        new_ids = [p.paper_id for p in selected]
        state["seen_ids"] = merge_seen_ids(state["seen_ids"], new_ids)
        save_state(self.config.runtime.state_file, state)
        self.logger.info("Push complete. State file updated with %d ids.", len(new_ids))

    def run_forever(self) -> None:
        interval_seconds = max(1, int(self.config.runtime.interval_hours * 3600))
        self.logger.info("Service started. interval_hours=%s", self.config.runtime.interval_hours)
        while True:
            start = time.time()
            try:
                self.run_once()
            except Exception:
                self.logger.exception("Run failed")
            elapsed = int(time.time() - start)
            sleep_seconds = max(0, interval_seconds - elapsed)
            self.logger.info("Next run after %d seconds.", sleep_seconds)
            time.sleep(sleep_seconds)

    def _select_new_papers(self, papers: list[Paper], seen: set[str]) -> list[Paper]:
        if not seen:
            return papers[: self.config.runtime.startup_push_count]

        selected: list[Paper] = []
        for paper in papers:
            if paper.paper_id in seen:
                break
            selected.append(paper)
        return selected

    def _digest_one(self, paper: Paper) -> PaperDigest:
        matched = self._match_terms(paper)
        result = self.llm_client.summarize(paper)
        return PaperDigest(
            paper=paper,
            matched_terms=matched,
            summary_zh=result.summary_zh,
            highlights=result.highlights,
        )

    def _match_terms(self, paper: Paper) -> list[str]:
        matched: list[str] = []
        title_abs = (paper.title + " " + paper.summary).lower()
        for kw in self.config.arxiv.keywords:
            if kw.strip() and kw.lower() in title_abs:
                matched.append(kw.strip())

        paper_cats = {x.lower() for x in paper.categories}
        for tag in self.config.arxiv.tags:
            if tag.strip().lower() in paper_cats:
                matched.append(tag.strip())

        paper_authors = " ".join(paper.authors).lower()
        for author in self.config.arxiv.authors:
            if author.strip() and author.lower() in paper_authors:
                matched.append(author.strip())

        deduped: list[str] = []
        seen = set()
        for item in matched + paper.categories:
            if item not in seen:
                seen.add(item)
                deduped.append(item)
        return deduped

    def _format_feishu_card(self, idx: int, total: int, digest: PaperDigest) -> dict[str, Any]:
        authors = ", ".join(digest.paper.authors) if digest.paper.authors else "未知"
        keywords = ", ".join(digest.matched_terms) if digest.matched_terms else "无"
        doi = digest.paper.doi if digest.paper.doi else "无"
        highlights = "\n".join(
            [f"{i}. {item}" for i, item in enumerate(digest.highlights, start=1)]
        ) or "无"
        published = digest.paper.published.strftime("%Y-%m-%d %H:%M UTC")

        return {
            "config": {"wide_screen_mode": True, "enable_forward": True},
            "header": {
                "template": "blue",
                "title": {
                    "tag": "plain_text",
                    "content": f"arXiv 新文献 {idx}/{total}",
                },
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": (
                            f"**标题**：{digest.paper.title}\n"
                            f"**作者**：{authors}\n"
                            f"**DOI**：{doi}\n"
                            f"**关键词**：{keywords}\n"
                            f"**发布时间**：{published}"
                        ),
                    },
                },
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"**总结**\n{digest.summary_zh}",
                    },
                },
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"**亮点**\n{highlights}",
                    },
                },
                {
                    "tag": "action",
                    "actions": [
                        {
                            "tag": "button",
                            "type": "primary",
                            "text": {"tag": "plain_text", "content": "查看论文"},
                            "url": digest.paper.link,
                        }
                    ],
                },
            ],
        }
