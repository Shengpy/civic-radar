from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Iterable

import feedparser

from .models import Item, Source

log = logging.getLogger(__name__)

USER_AGENT = "civic-radar/0.1 (+https://github.com/Shengpy/civic-radar)"
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def clean_text(text: str, limit: int = 600) -> str:
    text = html.unescape(_TAG_RE.sub(" ", text or ""))
    text = _WS_RE.sub(" ", text).strip()
    return text[:limit]


def _published(entry) -> str:
    for key in ("published_parsed", "updated_parsed"):
        st = entry.get(key)
        if st:
            return datetime(*st[:6], tzinfo=timezone.utc).isoformat()
    return ""


@dataclass
class FetchResult:
    items: list[Item] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)  # tên nguồn -> lỗi


def _entries_to_items(feed, source_name: str) -> list[Item]:
    items = []
    for e in feed.entries:
        title = clean_text(e.get("title", ""), 300)
        link = e.get("link", "")
        if not title or not link:
            continue
        items.append(
            Item(
                title=title,
                link=link,
                source=source_name,
                summary=clean_text(e.get("summary", "") or e.get("description", "")),
                published=_published(e),
            )
        )
    return items


def parse_feed(content: bytes | str, source_name: str) -> list[Item]:
    return _entries_to_items(feedparser.parse(content), source_name)


def fetch_source(source: Source) -> list[Item]:
    feed = feedparser.parse(source.url, agent=USER_AGENT)
    status = getattr(feed, "status", 200)
    if feed.get("bozo") and not feed.entries:
        raise RuntimeError(f"Không đọc được feed: {feed.get('bozo_exception')}")
    if status >= 400:
        raise RuntimeError(f"HTTP {status}")
    return _entries_to_items(feed, source.name)


def within_days(item: Item, days: int, now: datetime | None = None) -> bool:
    """Tin không có ngày đăng vẫn được giữ (để không bỏ sót)."""
    if not item.published or days <= 0:
        return True
    now = now or datetime.now(timezone.utc)
    try:
        published = datetime.fromisoformat(item.published)
    except ValueError:
        return True
    return published >= now - timedelta(days=days)


def dedupe(items: Iterable[Item]) -> list[Item]:
    seen_ids: set[str] = set()
    seen_titles: set[str] = set()
    out = []
    for it in items:
        tkey = _WS_RE.sub(" ", it.title.lower()).strip()
        if it.id in seen_ids or tkey in seen_titles:
            continue
        seen_ids.add(it.id)
        seen_titles.add(tkey)
        out.append(it)
    return out


def fetch_all(sources: list[Source], since_days: int = 2) -> FetchResult:
    result = FetchResult()
    for src in sources:
        try:
            items = fetch_source(src)
        except Exception as exc:  # một nguồn hỏng không được làm dừng cả lượt chạy
            log.warning("Bỏ qua nguồn %s: %s", src.name, exc)
            result.errors[src.name] = str(exc)
            continue
        log.info("%s: %d tin", src.name, len(items))
        result.items.extend(i for i in items if within_days(i, since_days))
    result.items = dedupe(result.items)
    return result
