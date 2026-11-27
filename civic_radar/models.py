from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from typing import Any

# Kết luận Radar gán cho mỗi tin.
VERDICT_SPEAK_UP = "len_tieng"   # đáng lên tiếng: viết bài, video, bình luận
VERDICT_PROJECT = "du_an"        # đáng làm thành dự án: thu thập dữ liệu, công cụ, chiến dịch
VERDICT_WATCH = "theo_doi"       # chưa đủ dữ kiện, theo dõi tiếp
VERDICT_SKIP = "bo_qua"          # không liên quan hoặc không có giá trị

VERDICTS = (VERDICT_SPEAK_UP, VERDICT_PROJECT, VERDICT_WATCH, VERDICT_SKIP)

VERDICT_LABELS = {
    VERDICT_SPEAK_UP: "Đáng lên tiếng",
    VERDICT_PROJECT: "Đáng làm dự án",
    VERDICT_WATCH: "Theo dõi tiếp",
    VERDICT_SKIP: "Bỏ qua",
}


@dataclass
class Topic:
    id: str
    name: str
    description: str = ""
    keywords: list[str] = field(default_factory=list)
    weight: float = 1.0


@dataclass
class Source:
    name: str
    url: str
    type: str = "rss"
    enabled: bool = True


@dataclass
class Item:
    title: str
    link: str
    source: str
    summary: str = ""
    published: str = ""  # ISO 8601, UTC
    id: str = ""
    # Điền ở bước lọc sơ bộ
    topic_hits: dict[str, list[str]] = field(default_factory=dict)
    relevance: float = 0.0

    def __post_init__(self) -> None:
        if not self.id:
            key = (self.link or self.title).strip().lower()
            self.id = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Analysis:
    item_id: str
    topic: str
    summary: str
    why_it_matters: str
    public_interest: int   # 1-5: mức ảnh hưởng tới lợi ích công
    evidence: int          # 1-5: mức dữ kiện, nguồn kiểm chứng được
    actionability: int     # 1-5: mức bạn có thể làm được gì với nó
    verdict: str
    content_angle: str = ""
    project_idea: str = ""
    questions: list[str] = field(default_factory=list)
    method: str = "llm"    # "llm" hoặc "heuristic"

    @property
    def score(self) -> float:
        """Điểm tổng 0-100 để xếp hạng."""
        raw = 0.45 * self.public_interest + 0.25 * self.evidence + 0.30 * self.actionability
        return round((raw - 1) / 4 * 100, 1)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["score"] = self.score
        return d
