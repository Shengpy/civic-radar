"""Lưu trạng thái giữa các lượt chạy: tin đã xử lý và lịch sử phân tích.

Lưu bằng file JSON trong thư mục `data/` để commit được vào git: không cần
database, lịch sử nằm ngay trong repo.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from .models import Analysis, Item

SEEN_RETENTION_DAYS = 60


class Store:
    def __init__(self, data_dir: Path | str):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.seen_path = self.dir / "seen.json"
        self.history_path = self.dir / "history.jsonl"
        self.seen: dict[str, str] = {}
        if self.seen_path.exists():
            self.seen = json.loads(self.seen_path.read_text(encoding="utf-8"))

    def filter_new(self, items: list[Item]) -> list[Item]:
        return [i for i in items if i.id not in self.seen]

    def mark_seen(self, items: list[Item], today: date) -> None:
        for i in items:
            self.seen.setdefault(i.id, today.isoformat())
        cutoff = (today - timedelta(days=SEEN_RETENTION_DAYS)).isoformat()
        self.seen = {k: v for k, v in self.seen.items() if v >= cutoff}
        self.seen_path.write_text(
            json.dumps(self.seen, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8"
        )

    def append_history(self, items: list[Item], analyses: dict[str, Analysis], today: date) -> None:
        with self.history_path.open("a", encoding="utf-8") as f:
            for it in items:
                a = analyses.get(it.id)
                if not a:
                    continue
                row = {
                    "date": today.isoformat(),
                    "title": it.title,
                    "link": it.link,
                    "source": it.source,
                    **a.to_dict(),
                }
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def history(self, since: date) -> list[dict]:
        if not self.history_path.exists():
            return []
        rows = []
        for line in self.history_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("date", "") >= since.isoformat():
                rows.append(row)
        return rows

    def topic_trend(self, today: date, days: int = 30) -> dict[str, Counter]:
        """Số tin theo chủ đề và kết luận trong N ngày gần nhất."""
        trend: dict[str, Counter] = {}
        for row in self.history(today - timedelta(days=days)):
            trend.setdefault(row["topic"], Counter())[row["verdict"]] += 1
        return trend
