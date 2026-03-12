from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable
import xml.etree.ElementTree as ET

import requests

from .config import ArxivConfig


ARXIV_API_URL = "https://export.arxiv.org/api/query"
ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


@dataclass
class Paper:
    paper_id: str
    title: str
    authors: list[str]
    doi: str
    categories: list[str]
    link: str
    published: datetime
    summary: str


def _normalize_space(text: str) -> str:
    return " ".join((text or "").split())


def _as_utc_datetime(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def _escape_query(value: str) -> str:
    return value.replace('"', '\\"').strip()


def build_search_query(cfg: ArxivConfig) -> str:
    keyword_clauses = [f'all:"{_escape_query(v)}"' for v in cfg.keywords if v.strip()]
    tag_clauses = [f"cat:{v.strip()}" for v in cfg.tags if v.strip()]
    author_clauses = [f'au:"{_escape_query(v)}"' for v in cfg.authors if v.strip()]

    keyword_group = "(" + " OR ".join(keyword_clauses) + ")" if keyword_clauses else ""
    tag_group = "(" + " OR ".join(tag_clauses) + ")" if tag_clauses else ""
    author_group = "(" + " OR ".join(author_clauses) + ")" if author_clauses else ""

    # Boolean logic: (keywords AND tags) OR authors
    if keyword_group and tag_group:
        kw_tag_group = f"({keyword_group} AND {tag_group})"
    else:
        kw_tag_group = keyword_group or tag_group

    if kw_tag_group and author_group:
        return f"({kw_tag_group} OR {author_group})"
    if kw_tag_group:
        return kw_tag_group
    if author_group:
        return author_group

    if not (keyword_clauses or tag_clauses or author_clauses):
        raise ValueError("No valid arXiv query clause was generated from config.")
    raise ValueError("Unexpected empty query.")


def _first_text(entry: ET.Element, xpath: str, ns: dict[str, str]) -> str:
    node = entry.find(xpath, ns)
    return node.text.strip() if node is not None and node.text else ""


def _all_author_names(entry: ET.Element) -> list[str]:
    result: list[str] = []
    for author in entry.findall("atom:author", ATOM_NS):
        name = _first_text(author, "atom:name", ATOM_NS)
        if name:
            result.append(name)
    return result


def _all_categories(entry: ET.Element) -> list[str]:
    categories: list[str] = []
    for c in entry.findall("atom:category", ATOM_NS):
        term = (c.get("term") or "").strip()
        if term:
            categories.append(term)
    return categories


def _pick_link(entry: ET.Element, fallback: str) -> str:
    for link in entry.findall("atom:link", ATOM_NS):
        if (link.get("rel") or "") == "alternate":
            href = (link.get("href") or "").strip()
            if href:
                return href
    return fallback


def _parse_entries(root: ET.Element) -> Iterable[Paper]:
    for entry in root.findall("atom:entry", ATOM_NS):
        paper_id = _first_text(entry, "atom:id", ATOM_NS)
        title = _normalize_space(_first_text(entry, "atom:title", ATOM_NS))
        summary = _normalize_space(_first_text(entry, "atom:summary", ATOM_NS))
        doi = _first_text(entry, "arxiv:doi", ATOM_NS)
        published = _as_utc_datetime(_first_text(entry, "atom:published", ATOM_NS))
        link = _pick_link(entry, paper_id)
        yield Paper(
            paper_id=paper_id,
            title=title,
            authors=_all_author_names(entry),
            doi=doi,
            categories=_all_categories(entry),
            link=link,
            published=published,
            summary=summary,
        )


def fetch_papers(cfg: ArxivConfig, timeout_seconds: int = 30) -> list[Paper]:
    query = build_search_query(cfg)
    response = requests.get(
        ARXIV_API_URL,
        params={
            "search_query": query,
            "start": 0,
            "max_results": cfg.fetch_max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        },
        timeout=timeout_seconds,
    )
    response.raise_for_status()

    root = ET.fromstring(response.text)
    papers = list(_parse_entries(root))
    papers.sort(key=lambda x: x.published, reverse=True)
    return papers
