"""Phân tích tin bằng Claude: tóm tắt, chấm điểm, kết luận lên tiếng / dự án.

Không có ANTHROPIC_API_KEY thì dùng chế độ heuristic (chỉ dựa trên từ khóa)
để tool vẫn chạy được và tạo báo cáo sơ bộ.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Iterable

from .models import VERDICT_SKIP, VERDICT_WATCH, VERDICTS, Analysis, Item, Topic

log = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-opus-5-5"
BATCH_SIZE = 12

ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "analyses": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "topic": {"type": "string"},
                    "summary": {"type": "string"},
                    "why_it_matters": {"type": "string"},
                    "public_interest": {"type": "integer"},
                    "evidence": {"type": "integer"},
                    "actionability": {"type": "integer"},
                    "verdict": {"type": "string", "enum": list(VERDICTS)},
                    "content_angle": {"type": "string"},
                    "project_idea": {"type": "string"},
                    "questions": {"type": "array", "items": {"type": "string"}},
                },
                "required": [
                    "id", "topic", "summary", "why_it_matters", "public_interest",
                    "evidence", "actionability", "verdict", "content_angle",
                    "project_idea", "questions",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["analyses"],
    "additionalProperties": False,
}


def build_system_prompt(topics: list[Topic], profile: str) -> str:
    topic_lines = "\n".join(f"- `{t.id}` ({t.name}): {t.description}" for t in topics)
    return f"""Bạn là biên tập viên phân tích cho một người làm nội dung và dự án vì lợi ích công.
Nhiệm vụ: đọc các tin tức, chính sách, dữ liệu công khai và chọn ra những vấn đề đáng lên tiếng hoặc đáng làm thành dự án, để nội dung của họ có chiều sâu và nhất quán quanh các chủ đề họ theo đuổi.

Về người dùng:
{profile.strip() or "Người làm nội dung độc lập quan tâm tới lạm quyền, minh bạch và cơ hội phát triển."}

Các chủ đề theo dõi (dùng đúng id khi gán `topic`; tin không thuộc chủ đề nào thì dùng `khac`):
{topic_lines}

Với mỗi tin, trả về:
- `summary`: tóm tắt 2-3 câu bằng tiếng Việt, chỉ gồm điều nguồn tin nói.
- `why_it_matters`: 1-2 câu vì sao việc này ảnh hưởng tới người dân hoặc lợi ích công.
- `public_interest` (1-5): mức ảnh hưởng tới lợi ích công (số người, số tiền, quyền cơ bản, tính hệ thống).
- `evidence` (1-5): mức dữ kiện có thể kiểm chứng (văn bản chính thức, số liệu, kết luận thanh tra/tòa án = cao; tin đồn, một nguồn = thấp).
- `actionability` (1-5): người dùng có thể làm gì cụ thể (giải thích, so sánh dữ liệu, đặt câu hỏi, góp ý dự thảo, xây công cụ).
- `verdict`:
  - `len_tieng`: có góc nhìn rõ, đủ dữ kiện để viết/làm video/bình luận ngay.
  - `du_an`: cần thu thập dữ liệu, theo dõi dài hạn, xây công cụ hay chiến dịch — giá trị lớn hơn một bài viết.
  - `theo_doi`: liên quan nhưng chưa đủ dữ kiện hoặc còn đang diễn biến.
  - `bo_qua`: không liên quan hoặc không có giá trị với các chủ đề trên.
- `content_angle`: một góc tiếp cận nội dung cụ thể (rỗng nếu bỏ qua).
- `project_idea`: ý tưởng dự án cụ thể nếu có (rỗng nếu không).
- `questions`: 1-3 câu hỏi cần kiểm chứng hoặc đặt ra cho cơ quan liên quan.

Nguyên tắc:
- Chỉ dựa trên nội dung được cung cấp. Không bịa tên, số liệu hay chi tiết.
- Phân biệt cáo buộc, điều tra, khởi tố với kết luận hay bản án. Không quy kết cá nhân vượt quá điều nguồn tin nói.
- Ưu tiên vấn đề mang tính hệ thống hơn vụ việc đơn lẻ, giật gân.
- Chấm điểm khắt khe: phần lớn tin nên là `theo_doi` hoặc `bo_qua`; chỉ những tin thực sự nổi bật mới là `len_tieng` hay `du_an`.
- Trả về đúng một phần tử cho mỗi tin, giữ nguyên `id`."""


def _format_items(items: Iterable[Item]) -> str:
    blocks = []
    for it in items:
        hits = ", ".join(f"{k}: {', '.join(v)}" for k, v in it.topic_hits.items()) or "không"
        blocks.append(
            f"<item id=\"{it.id}\">\n"
            f"Nguồn: {it.source}\nNgày: {it.published or 'không rõ'}\n"
            f"Tiêu đề: {it.title}\nMô tả: {it.summary or '(không có)'}\n"
            f"Từ khóa khớp: {hits}\n</item>"
        )
    return "\n\n".join(blocks)


def _clamp(v, lo: int = 1, hi: int = 5) -> int:
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return lo


def heuristic_analysis(item: Item) -> Analysis:
    """Phân tích sơ bộ không cần LLM: dựa vào số từ khóa khớp."""
    topic = max(item.topic_hits, key=lambda k: len(item.topic_hits[k])) if item.topic_hits else "khac"
    level = _clamp(1 + item.relevance // 2)
    verdict = VERDICT_WATCH if item.relevance >= 2 else VERDICT_SKIP
    matched = ", ".join(sorted({kw for kws in item.topic_hits.values() for kw in kws}))
    return Analysis(
        item_id=item.id,
        topic=topic,
        summary=item.summary or item.title,
        why_it_matters=f"Khớp từ khóa: {matched}." if matched else "",
        public_interest=level,
        evidence=2,
        actionability=2,
        verdict=verdict,
        method="heuristic",
    )


class Analyzer:
    def __init__(self, topics: list[Topic], profile: str = "", model: str | None = None,
                 effort: str | None = None, client=None):
        self.topics = topics
        self.topic_ids = {t.id for t in topics} | {"khac"}
        self.system = build_system_prompt(topics, profile)
        self.model = model or os.environ.get("CIVIC_RADAR_MODEL", DEFAULT_MODEL)
        self.effort = effort or os.environ.get("CIVIC_RADAR_EFFORT", "medium")
        self._client = client

    @property
    def client(self):
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic()
        return self._client

    def _call(self, batch: list[Item]) -> list[dict]:
        with self.client.beta.messages.stream(
            model=self.model,
            max_tokens=32000,
            system=self.system,
            messages=[{
                "role": "user",
                "content": f"Phân tích {len(batch)} tin sau:\n\n{_format_items(batch)}",
            }],
            output_config={
                "effort": self.effort,
                "format": {"type": "json_schema", "schema": ANALYSIS_SCHEMA},
            },
            # Nếu bộ lọc an toàn từ chối, API tự chạy lại trên model dự phòng phù hợp.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        ) as stream:
            response = stream.get_final_message()

        if response.stop_reason == "refusal":
            raise RuntimeError("Claude từ chối phân tích lô tin này")
        if response.stop_reason == "max_tokens":
            raise RuntimeError("Phản hồi bị cắt do vượt max_tokens")
        text = next(b.text for b in response.content if b.type == "text")
        return json.loads(text)["analyses"]

    def _to_analysis(self, raw: dict) -> Analysis:
        verdict = raw.get("verdict") if raw.get("verdict") in VERDICTS else VERDICT_WATCH
        topic = raw.get("topic") if raw.get("topic") in self.topic_ids else "khac"
        return Analysis(
            item_id=str(raw["id"]),
            topic=topic,
            summary=str(raw.get("summary", "")),
            why_it_matters=str(raw.get("why_it_matters", "")),
            public_interest=_clamp(raw.get("public_interest")),
            evidence=_clamp(raw.get("evidence")),
            actionability=_clamp(raw.get("actionability")),
            verdict=verdict,
            content_angle=str(raw.get("content_angle", "")),
            project_idea=str(raw.get("project_idea", "")),
            questions=[str(q) for q in raw.get("questions", [])][:3],
        )

    def analyze(self, items: list[Item], batch_size: int = BATCH_SIZE) -> dict[str, Analysis]:
        import anthropic

        results: dict[str, Analysis] = {}
        for start in range(0, len(items), batch_size):
            batch = items[start:start + batch_size]
            try:
                for raw in self._call(batch):
                    a = self._to_analysis(raw)
                    results[a.item_id] = a
            except (anthropic.AuthenticationError, anthropic.PermissionDeniedError):
                raise  # sai khóa API: dừng ngay, không lặp lại lỗi cho từng lô
            except (anthropic.APIError, RuntimeError, json.JSONDecodeError, KeyError,
                    StopIteration) as exc:
                log.warning("Lô %d lỗi (%s), dùng heuristic cho lô này", start // batch_size, exc)
            # Tin nào Claude bỏ sót thì dùng heuristic để không mất dữ liệu
            for it in batch:
                results.setdefault(it.id, heuristic_analysis(it))
        return results


def analyze_items(items: list[Item], topics: list[Topic], profile: str = "",
                  use_llm: bool | None = None) -> dict[str, Analysis]:
    if use_llm is None:
        use_llm = bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))
    if not use_llm:
        log.info("Không có khóa API Claude: dùng chế độ heuristic")
        return {it.id: heuristic_analysis(it) for it in items}
    return Analyzer(topics, profile).analyze(items)

