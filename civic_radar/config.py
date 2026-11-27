from __future__ import annotations

from pathlib import Path
from urllib.parse import quote_plus

import yaml

from .models import Source, Topic

ROOT = Path(__file__).resolve().parent.parent


def load_topics(path: Path | str = ROOT / "topics.yaml") -> list[Topic]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    topics = []
    for t in data.get("topics", []):
        topics.append(
            Topic(
                id=str(t["id"]),
                name=str(t.get("name", t["id"])),
                description=str(t.get("description", "")),
                keywords=[str(k) for k in t.get("keywords", [])],
                weight=float(t.get("weight", 1.0)),
            )
        )
    if not topics:
        raise ValueError(f"Không có chủ đề nào trong {path}")
    return topics


def google_news_url(query: str, lang: str = "vi", country: str = "VN") -> str:
    return (
        f"https://news.google.com/rss/search?q={quote_plus(query)}"
        f"&hl={lang}&gl={country}&ceid={country}:{lang}"
    )


def load_sources(path: Path | str = ROOT / "sources.yaml") -> list[Source]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    sources = []
    for s in data.get("sources", []):
        stype = str(s.get("type", "rss"))
        if stype == "google_news":
            url = google_news_url(str(s["query"]))
        else:
            url = str(s["url"])
        sources.append(
            Source(name=str(s["name"]), url=url, type=stype, enabled=bool(s.get("enabled", True)))
        )
    return [s for s in sources if s.enabled]


def load_profile(path: Path | str = ROOT / "topics.yaml") -> str:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return str(data.get("profile", "") or "")
