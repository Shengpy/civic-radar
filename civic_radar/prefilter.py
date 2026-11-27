"""Lọc sơ bộ bằng từ khóa: rẻ, nhanh, chạy trước khi gửi tin cho Claude."""
from __future__ import annotations

import re
import unicodedata

from .models import Item, Topic


def fold(text: str) -> str:
    """Chuẩn hóa để so khớp: chữ thường, bỏ dấu tiếng Việt (đ -> d)."""
    text = text.lower().replace("đ", "d")
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", text)


def _contains(haystack: str, needle: str) -> bool:
    # khớp theo ranh giới từ để "thầu" không khớp nhầm giữa từ khác
    return re.search(rf"(?<!\w){re.escape(needle)}(?!\w)", haystack) is not None


def score_item(item: Item, topics: list[Topic]) -> Item:
    title = fold(item.title)
    body = fold(item.summary)
    hits: dict[str, list[str]] = {}
    total = 0.0
    for topic in topics:
        matched = []
        topic_score = 0.0
        for kw in topic.keywords:
            k = fold(kw)
            if _contains(title, k):
                matched.append(kw)
                topic_score += 2.0  # từ khóa ở tiêu đề quan trọng hơn
            elif _contains(body, k):
                matched.append(kw)
                topic_score += 1.0
        if matched:
            hits[topic.id] = matched
            total += topic_score * topic.weight
    item.topic_hits = hits
    item.relevance = round(total, 2)
    return item


def prefilter(items: list[Item], topics: list[Topic], min_relevance: float = 1.0,
              limit: int | None = None) -> list[Item]:
    scored = [score_item(i, topics) for i in items]
    kept = [i for i in scored if i.relevance >= min_relevance]
    kept.sort(key=lambda i: i.relevance, reverse=True)
    return kept[:limit] if limit else kept
