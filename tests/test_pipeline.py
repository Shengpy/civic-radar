import json
from collections import Counter
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from civic_radar.analyze import Analyzer, heuristic_analysis
from civic_radar.cli import main
from civic_radar.config import ROOT, google_news_url, load_profile, load_sources, load_topics
from civic_radar.fetch import dedupe, parse_feed
from civic_radar.models import Analysis
from civic_radar.prefilter import fold, prefilter
from civic_radar.report import render_report
from civic_radar.store import Store

FIXTURE = Path(__file__).parent / "fixtures" / "sample.rss"


def items():
    return dedupe(parse_feed(FIXTURE.read_bytes(), "Mẫu"))


def test_fold_removes_vietnamese_accents():
    assert fold("Đấu Thầu  Minh Bạch") == "dau thau minh bach"


def test_parse_and_dedupe():
    its = items()
    assert len(its) == 4  # tin trùng tiêu đề bị loại
    assert its[0].summary.startswith("Cơ quan điều tra")  # đã bỏ thẻ HTML
    assert its[0].published.startswith("2026-11-26T01:00:00")


def test_prefilter_ranks_and_drops_irrelevant():
    kept = prefilter(items(), load_topics())
    titles = [i.title for i in kept]
    assert not any("bóng đá" in t for t in titles)
    assert "lam-quyen" in kept[0].topic_hits
    assert len(kept) == 3


def test_accentless_keyword_matches():
    its = parse_feed(b"""<rss><channel><item><title>Tham nhung o du an</title>
        <link>https://e.org/x</link></item></channel></rss>""", "x")
    assert prefilter(its, load_topics())[0].topic_hits["lam-quyen"] == ["tham nhũng"]


def test_config_files_load():
    assert len(load_topics()) >= 4
    assert load_profile().strip()
    srcs = load_sources()
    assert srcs and all(s.url.startswith("https://") for s in srcs)
    assert "news.google.com" in google_news_url("minh bạch")


class FakeStream:
    def __init__(self, response):
        self.response = response

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.response


class FakeClient:
    """Giả lập client Anthropic: trả về phân tích cho mọi tin được gửi lên."""

    def __init__(self):
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self.stream))

    def stream(self, **kwargs):
        self.calls.append(kwargs)
        content = kwargs["messages"][0]["content"]
        ids = [part.split('"')[0] for part in content.split('<item id="')[1:]]
        analyses = [{
            "id": i, "topic": "minh-bach", "summary": "Tóm tắt", "why_it_matters": "Quan trọng",
            "public_interest": 9, "evidence": 4, "actionability": 4, "verdict": "du_an",
            "content_angle": "Góc", "project_idea": "Dự án", "questions": ["Hỏi?"],
        } for i in ids[:-1]]  # cố tình bỏ sót tin cuối
        text = SimpleNamespace(type="text", text=json.dumps({"analyses": analyses}))
        return FakeStream(SimpleNamespace(stop_reason="end_turn", content=[text]))


def test_analyzer_with_fake_client_and_fallback_for_missing():
    kept = prefilter(items(), load_topics())
    client = FakeClient()
    result = Analyzer(load_topics(), "hồ sơ", client=client).analyze(kept)
    assert set(result) == {i.id for i in kept}
    first = result[kept[0].id]
    assert first.method == "llm" and first.public_interest == 5  # đã kẹp về 1-5
    assert result[kept[-1].id].method == "heuristic"
    call = client.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["output_config"]["format"]["type"] == "json_schema"


def test_report_and_store(tmp_path):
    topics = load_topics()
    kept = prefilter(items(), topics)
    analyses = {i.id: heuristic_analysis(i) for i in kept}
    analyses[kept[0].id] = Analysis(
        item_id=kept[0].id, topic="lam-quyen", summary="S", why_it_matters="W",
        public_interest=5, evidence=4, actionability=4, verdict="len_tieng",
        content_angle="Giải thích quy trình chỉ định thầu",
    )
    store = Store(tmp_path)
    today = date(2026, 11, 27)
    store.append_history(kept, analyses, today)
    store.mark_seen(kept, today)
    assert store.filter_new(kept) == []
    trend = store.topic_trend(today)
    assert trend["lam-quyen"]["len_tieng"] == 1

    md = render_report(today, kept, analyses, topics, trend=trend, fetch_errors={"X": "HTTP 404"})
    assert "# Civic Radar · 27/11/2026" in md
    assert "Giải thích quy trình chỉ định thầu" in md
    assert "heuristic" in md and "HTTP 404" in md


def test_cli_end_to_end_no_llm(tmp_path):
    rc = main(["run", "--no-llm", "--from-file", str(FIXTURE),
               "--data-dir", str(tmp_path / "data"), "--reports-dir", str(tmp_path / "reports")])
    assert rc == 0
    latest = (tmp_path / "reports" / "latest.md").read_text(encoding="utf-8")
    assert "Civic Radar" in latest
    assert (tmp_path / "data" / "seen.json").exists()


def test_root_points_to_repo():
    assert (ROOT / "topics.yaml").exists()
