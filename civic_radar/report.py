"""Xuất bản tin Markdown hằng ngày."""
from __future__ import annotations

from collections import Counter
from datetime import date

from .models import (
    VERDICT_LABELS,
    VERDICT_PROJECT,
    VERDICT_SKIP,
    VERDICT_SPEAK_UP,
    VERDICT_WATCH,
    Analysis,
    Item,
    Topic,
)


def _md_escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def _topic_name(topic_id: str, topics: dict[str, Topic]) -> str:
    return topics[topic_id].name if topic_id in topics else "Khác"


def _detail(it: Item, a: Analysis, topics: dict[str, Topic]) -> str:
    lines = [
        f"### [{_md_escape(it.title)}]({it.link})",
        f"*{it.source} · {_topic_name(a.topic, topics)} · Điểm {a.score:.0f}/100 "
        f"(lợi ích công {a.public_interest}/5, dữ kiện {a.evidence}/5, "
        f"khả năng hành động {a.actionability}/5)*",
        "",
        a.summary,
    ]
    if a.why_it_matters:
        lines += ["", f"**Vì sao quan trọng:** {a.why_it_matters}"]
    if a.content_angle:
        lines += ["", f"**Góc nội dung:** {a.content_angle}"]
    if a.project_idea:
        lines += ["", f"**Ý tưởng dự án:** {a.project_idea}"]
    if a.questions:
        lines += ["", "**Cần kiểm chứng / đặt câu hỏi:**"] + [f"- {q}" for q in a.questions]
    return "\n".join(lines)


def render_report(
    day: date,
    items: list[Item],
    analyses: dict[str, Analysis],
    topics: list[Topic],
    trend: dict[str, Counter] | None = None,
    fetch_errors: dict[str, str] | None = None,
    stats: dict[str, int] | None = None,
) -> str:
    tmap = {t.id: t for t in topics}
    pairs = [(it, analyses[it.id]) for it in items if it.id in analyses]
    pairs.sort(key=lambda p: p[1].score, reverse=True)
    by_verdict: dict[str, list[tuple[Item, Analysis]]] = {v: [] for v in VERDICT_LABELS}
    for it, a in pairs:
        by_verdict[a.verdict].append((it, a))

    heuristic = any(a.method == "heuristic" for _, a in pairs)
    stats = stats or {}

    out = [f"# Civic Radar · {day.strftime('%d/%m/%Y')}", ""]
    out.append(
        f"Quét **{stats.get('fetched', len(items))}** tin, **{stats.get('relevant', len(items))}** "
        f"tin liên quan được phân tích. "
        + " · ".join(f"{VERDICT_LABELS[v]}: **{len(by_verdict[v])}**" for v in VERDICT_LABELS)
    )
    if heuristic:
        out += ["", "> ⚠️ Một phần hoặc toàn bộ tin được chấm bằng từ khóa (heuristic), chưa qua "
                "Claude. Đặt `ANTHROPIC_API_KEY` để có tóm tắt và đánh giá đầy đủ."]

    sections = [
        (VERDICT_SPEAK_UP, "📣 Đáng lên tiếng"),
        (VERDICT_PROJECT, "🛠️ Đáng làm thành dự án"),
    ]
    for verdict, heading in sections:
        out += ["", f"## {heading}", ""]
        if not by_verdict[verdict]:
            out.append("_Hôm nay không có tin nào._")
            continue
        out.append("\n\n".join(_detail(it, a, tmap) for it, a in by_verdict[verdict]))

    out += ["", "## 👀 Theo dõi tiếp", ""]
    if by_verdict[VERDICT_WATCH]:
        out += ["| Tin | Chủ đề | Điểm |", "|---|---|---|"]
        for it, a in by_verdict[VERDICT_WATCH]:
            out.append(f"| [{_md_escape(it.title)}]({it.link}) | "
                       f"{_topic_name(a.topic, tmap)} | {a.score:.0f} |")
    else:
        out.append("_Không có._")

    if trend:
        out += ["", "## 🧭 Xu hướng chủ đề (30 ngày)", "",
                "Giúp bạn giữ nội dung nhất quán: chủ đề nào đang nóng, chủ đề nào có nhiều việc đáng làm.",
                "", "| Chủ đề | Tổng tin | Lên tiếng | Dự án | Theo dõi |", "|---|---|---|---|---|"]
        rows = sorted(trend.items(), key=lambda kv: sum(kv[1].values()) - kv[1][VERDICT_SKIP],
                      reverse=True)
        for topic_id, c in rows:
            total = sum(c.values()) - c[VERDICT_SKIP]
            if total == 0:
                continue
            out.append(f"| {_topic_name(topic_id, tmap)} | {total} | {c[VERDICT_SPEAK_UP]} | "
                       f"{c[VERDICT_PROJECT]} | {c[VERDICT_WATCH]} |")

    if fetch_errors:
        out += ["", "<details><summary>Nguồn lỗi trong lượt chạy này</summary>", ""]
        out += [f"- **{name}**: {_md_escape(err)[:200]}" for name, err in fetch_errors.items()]
        out += ["", "</details>"]

    out += ["", "---", "_Tạo tự động bởi [civic-radar](https://github.com/Shengpy/civic-radar). "
            "Tóm tắt do máy tạo có thể sai: luôn đọc nguồn gốc trước khi đăng._", ""]
    return "\n".join(out)
