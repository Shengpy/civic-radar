from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .analyze import analyze_items
from .config import ROOT, load_profile, load_sources, load_topics
from .fetch import FetchResult, dedupe, fetch_all, parse_feed
from .prefilter import prefilter
from .report import render_report
from .store import Store

TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="civic-radar", description="Radar theo dõi vấn đề công.")
    sub = p.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Quét nguồn, phân tích và xuất bản tin")
    run.add_argument("--sources", default=str(ROOT / "sources.yaml"))
    run.add_argument("--topics", default=str(ROOT / "topics.yaml"))
    run.add_argument("--data-dir", default=str(ROOT / "data"))
    run.add_argument("--reports-dir", default=str(ROOT / "reports"))
    run.add_argument("--since-days", type=int, default=2, help="Chỉ lấy tin trong N ngày gần nhất")
    run.add_argument("--max-items", type=int, default=40,
                     help="Số tin tối đa gửi cho Claude mỗi lượt (kiểm soát chi phí)")
    run.add_argument("--min-relevance", type=float, default=1.0)
    run.add_argument("--no-llm", action="store_true", help="Không gọi Claude, chỉ chấm theo từ khóa")
    run.add_argument("--include-seen", action="store_true", help="Phân tích cả tin đã xử lý trước đó")
    run.add_argument("--from-file", action="append", default=[],
                     help="Đọc RSS từ file thay vì mạng (dùng để thử)")
    run.add_argument("--dry-run", action="store_true",
                     help="In báo cáo ra màn hình, không ghi file nào")

    sub.add_parser("sources", help="Liệt kê nguồn đang bật")
    return p


def cmd_run(args) -> int:
    log = logging.getLogger("civic_radar")
    today = datetime.now(TZ).date()
    topics = load_topics(args.topics)
    profile = load_profile(args.topics)

    if args.from_file:
        result = FetchResult()
        for path in args.from_file:
            result.items.extend(parse_feed(Path(path).read_bytes(), Path(path).stem))
        result.items = dedupe(result.items)
    else:
        result = fetch_all(load_sources(args.sources), since_days=args.since_days)

    store = Store(args.data_dir)
    items = result.items if args.include_seen else store.filter_new(result.items)
    relevant = prefilter(items, topics, min_relevance=args.min_relevance, limit=args.max_items)
    log.info("Tin mới: %d · Liên quan: %d", len(items), len(relevant))

    analyses = analyze_items(relevant, topics, profile, use_llm=False if args.no_llm else None)

    if args.dry_run:
        trend = None
    else:
        store.append_history(relevant, analyses, today)
        store.mark_seen(items, today)
        trend = store.topic_trend(today)

    report = render_report(
        today, relevant, analyses, topics, trend=trend, fetch_errors=result.errors,
        stats={"fetched": len(result.items), "relevant": len(relevant)},
    )
    if args.dry_run:
        print(report)
        return 0

    reports_dir = Path(args.reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    out = reports_dir / f"{today.isoformat()}.md"
    out.write_text(report, encoding="utf-8")
    (reports_dir / "latest.md").write_text(report, encoding="utf-8")
    log.info("Đã ghi %s", out)
    return 0


def cmd_sources(args) -> int:
    for s in load_sources():
        print(f"- {s.name}: {s.url}")
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = build_parser().parse_args(argv)
    if args.command == "run":
        return cmd_run(args)
    if args.command == "sources":
        return cmd_sources(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
