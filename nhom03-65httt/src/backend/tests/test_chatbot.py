"""Kiểm thử chatbot T6 (POST /api/v1/chat, app/services/chatbot.py).

Phần phân tích câu hỏi không cần CSDL. Phần trả lời đọc kho thật ở chế độ chỉ đọc, tự bỏ qua khi chưa có DATABASE_URL.
"""

from __future__ import annotations

from datetime import date

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import require_user
from app.main import app
from app.schemas.auth import UserOut
from app.services import chatbot as cb

NAMES = ["Busuu", "DUOLINGO", "ELSA Speak", "HOCMAI", "Khan Academy", "MONKEY", "Memrise", "Quizlet", "VUIHOC"]
DONE, LAST = date(2026, 10, 1), date(2026, 11, 1)
client = TestClient(app)


def parse(text: str) -> cb.Query:
    return cb.parse_question(text, NAMES, DONE, LAST)


# ------------------------------------------------------------------------------------------- phân tích câu hỏi
@pytest.mark.parametrize("text,intent", [
    ("Tình hình ELSA Speak tháng trước thế nào?", "overview"),
    ("Tình hình các nền tảng ra sao", "overview"),          # "nền tảng" không được hiểu là "tăng"
    ("Nền tảng nào có Sentiment Index cao nhất?", "compare"),
    ("Xu hướng của DUOLINGO 6 tháng gần đây", "trend"),
    ("Dự báo tháng tới của ELSA Speak", "forecast"),
    ("So sánh nền tảng trong nước và quốc tế", "compare_group"),
    ("So sánh ELSA và Busuu", "compare_platforms"),
    ("Có cảnh báo nào cần xử lý không?", "alert"),
    ("Báo chí nói gì về Duolingo?", "news"),
    ("Có bao nhiêu đánh giá?", "overview"),                 # "bao nhiêu" không phải báo chí
    ("Sentiment Index được tính như thế nào?", "explain"),
    ("Sự kiện khuyến mãi của HOCMAI", "event"),
    ("hôm nay trời đẹp", "unknown"),
    ("Người học phàn nàn về chủ đề gì nhiều nhất?", "topics"),
    ("Người dùng hay phàn nàn về vấn đề gì?", "topics"),
    ("Nền tảng nào bị phàn nàn nhiều nhất về giá?", "compare"),   # khía cạnh giá: xếp hạng, không phải M4
    ("M4 là gì?", "explain"),
])
def test_detect_intent(text, intent):
    assert parse(text).intent == intent


def test_platform_aliases_and_order():
    assert parse("so sánh vui hoc với hoc mai và elsa").platforms == ["VUIHOC", "HOCMAI", "ELSA Speak"]
    assert parse("khan academy thế nào").platforms == ["Khan Academy"]
    assert parse("tình hình chung").platforms == []


@pytest.mark.parametrize("text,start,end", [
    ("ELSA tháng 10/2026", date(2026, 10, 1), date(2026, 10, 1)),
    ("ELSA 7/2025", date(2025, 7, 1), date(2025, 7, 1)),
    ("ELSA quý 3/2026", date(2026, 7, 1), date(2026, 9, 1)),
    ("ELSA năm 2025", date(2025, 1, 1), date(2025, 12, 1)),
    ("ELSA tháng trước", DONE, DONE),
    ("ELSA tháng này", LAST, LAST),
    ("ELSA tháng 12", date(2025, 12, 1), date(2025, 12, 1)),  # tháng 12 chưa tới thì lấy năm trước
])
def test_parse_period(text, start, end):
    period = parse(text).period
    assert (period.start, period.end) == (start, end)


def test_recent_months_and_ranking_direction():
    assert parse("xu hướng ELSA 12 tháng gần đây").months == 12
    assert parse("nền tảng nào có SI cao nhất").descending is True
    assert parse("nền tảng nào có SI thấp nhất").descending is False
    q = parse("nền tảng nào có tỷ lệ tiêu cực tệ nhất")
    assert q.metric == "negative_rate" and q.descending is True   # tệ nhất = tiêu cực CAO nhất
    assert parse("app nào tốt nhất về tỷ lệ tiêu cực").descending is False


def test_number_format():
    assert cb.num(1234.56) == "1.234,6" and cb.num(29061, 0) == "29.061" and cb.pct(0.2872) == "28,7%"


# ------------------------------------------------------------------------------------------- API
def test_chat_requires_login():
    assert client.post("/api/v1/chat", json={"question": "xin chào"}).status_code == 401


@pytest.fixture()
def logged_in():
    app.dependency_overrides[require_user] = lambda: UserOut(username="kiem_thu", role="viewer")
    yield
    app.dependency_overrides.pop(require_user, None)


def test_blank_question_422_and_no_database_503(logged_in, monkeypatch):
    assert client.post("/api/v1/chat", json={"question": "   "}).status_code == 422
    assert client.post("/api/v1/chat", json={"question": ""}).status_code == 422
    monkeypatch.setattr(get_settings(), "database_url", "")
    assert client.post("/api/v1/chat", json={"question": "ELSA thế nào"}).status_code == 503


@pytest.fixture()
def db(logged_in):
    url = get_settings().database_url
    if not url:
        pytest.skip("Chưa cấu hình DATABASE_URL")
    try:
        with psycopg.connect(url, connect_timeout=3) as conn, conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM dw.v_platform_month")
            if cur.fetchone()[0] == 0:
                pytest.skip("dw.fact_platform_period còn trống")
    except psycopg.Error:
        pytest.skip("Không kết nối được CSDL cục bộ")
    return url


def ask(question: str) -> dict:
    response = client.post("/api/v1/chat", json={"question": question})
    assert response.status_code == 200, response.text
    return response.json()


def test_overview_numbers_match_warehouse(db):
    body = ask("Tình hình ELSA Speak tháng 10/2026")
    assert body["intent"] == "overview" and body["platforms"] == ["ELSA Speak"]
    with psycopg.connect(db) as conn, conn.cursor() as cur:
        cur.execute("SELECT new_review_count FROM dw.v_platform_month WHERE platform_name = 'ELSA Speak' "
                    "AND month_start = '2026-10-01'")
        row = cur.fetchone()
    if row:
        assert body["data"][0]["new_review_count"] == row[0]
        assert f"{row[0]} đánh giá" in body["answer"].replace(".", "")


def test_ranking_excludes_small_samples(db):
    body = ask("Nền tảng nào có Sentiment Index cao nhất năm 2025?")
    assert body["intent"] == "compare"
    assert all(r["new_review_count"] >= cb.MIN_SAMPLE for r in body["data"])
    values = [r["sentiment_index"] for r in body["data"]]
    assert values == sorted(values, reverse=True)


@pytest.mark.parametrize("question,intent", [
    ("Xu hướng của DUOLINGO 6 tháng gần đây", "trend"),
    ("Dự báo tháng tới của ELSA Speak", "forecast"),
    ("So sánh nền tảng trong nước và quốc tế", "compare_group"),
    ("Có cảnh báo nào cần xử lý không?", "alert"),
    ("Báo chí nói gì về các nền tảng?", "news"),
    ("Sự kiện khuyến mãi của HOCMAI", "event"),
    ("BHI là gì", "explain"),
    ("Có bao nhiêu đánh giá?", "overview"),
    ("hôm nay trời đẹp", "unknown"),
    ("Người học phàn nàn về chủ đề gì nhiều nhất?", "topics"),
])
def test_every_intent_answers(db, question, intent):
    body = ask(question)
    assert body["intent"] == intent and body["answer"] and body["mode"] == "truy_van_tham_so"
    assert body["suggestions"]


def test_injection_attempt_is_just_text(db):
    body = ask("ELSA'; DROP TABLE dw.fact_review; --")
    assert body["intent"] == "overview"
    with psycopg.connect(db) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM dw.fact_review")
        assert cur.fetchone()[0] > 0


def test_trend_handles_none_sentiment_index():
    """Kiểm tra Responder._trend xử lý an toàn khi tháng đầu hoặc tháng cuối có sentiment_index = None."""
    class MockStore:
        latest_complete = date(2026, 10, 1)
        latest_data = date(2026, 11, 1)

        def month_bounds(self, today):
            return self.latest_complete, self.latest_data

        def platform_names(self):
            return ["ELSA Speak"]

        def monthly(self, name, months, until):
            # Tháng đầu có None, tháng giữa có số, tháng cuối có None
            return [
                {"month_start": date(2026, 5, 1), "sentiment_index": None, "new_review_count": 10},
                {"month_start": date(2026, 6, 1), "sentiment_index": 20.5, "new_review_count": 40},
                {"month_start": date(2026, 7, 1), "sentiment_index": None, "new_review_count": 50},
            ]

    responder = cb.Responder(MockStore())
    result = responder.answer("Xu hướng của ELSA Speak 6 tháng gần đây")
    assert result.intent == "trend"
    assert "biến động chưa xác định" in result.answer
    assert "Cao nhất 06/2026 (20,5)" in result.answer

    class MockStoreAllNone:
        latest_complete = date(2026, 10, 1)
        latest_data = date(2026, 11, 1)

        def month_bounds(self, today):
            return self.latest_complete, self.latest_data

        def platform_names(self):
            return ["ELSA Speak"]

        def monthly(self, name, months, until):
            return [
                {"month_start": date(2026, 5, 1), "sentiment_index": None, "new_review_count": 10},
                {"month_start": date(2026, 6, 1), "sentiment_index": None, "new_review_count": 20},
            ]

    res_all_none = cb.Responder(MockStoreAllNone()).answer("Xu hướng của ELSA Speak 6 tháng gần đây")
    assert res_all_none.intent == "trend"
    assert "biến động chưa xác định" in res_all_none.answer



TOPIC_ROWS = [
    {"cluster_id": 6, "topic_name": "Tiêu cực chung", "review_count": 300, "keywords": ["không", "tệ"],
     "silhouette_score": 0.0556, "selected_k": 3, "generated_at": None},
    {"cluster_id": 5, "topic_name": "Tự động trừ tiền, gia hạn gói", "review_count": 100,
     "keywords": ["trừ_tiền", "gia_hạn"], "silhouette_score": 0.0556, "selected_k": 3, "generated_at": None},
    {"cluster_id": 0, "topic_name": None, "review_count": 100, "keywords": [], "silhouette_score": 0.0556,
     "selected_k": 3, "generated_at": None},
]


TOPIC_SAMPLES = [
    {"cluster_id": 5, "ord": 1, "platform_name": "Busuu", "month": date(2025, 5, 1), "text": "pre pre cái ccc bắt đki lắm nha"},
    {"cluster_id": 5, "ord": 2, "platform_name": "Quizlet", "month": date(2024, 11, 1),
     "text": "Tự nhiên trừ tiền của mình mà không thông báo gì, yêu cầu app hoàn tiền"},
    {"cluster_id": 6, "ord": 1, "platform_name": "ELSA Speak", "month": date(2024, 2, 1), "text": "tệ"},
]


class TopicStore:
    def __init__(self, rows):
        self._rows = rows

    def platform_names(self):
        return NAMES

    def month_bounds(self, today):
        return DONE, LAST

    def topics_m4(self):
        return [dict(r) for r in self._rows]

    def topic_samples(self):
        return [dict(r) for r in TOPIC_SAMPLES] if self._rows else []


def test_topics_answer_lists_m4_clusters_with_share_and_caveat():
    res = cb.Responder(TopicStore(TOPIC_ROWS)).answer("Người học phàn nàn về chủ đề gì nhiều nhất?")
    assert res.intent == "topics"
    assert "**Tiêu cực chung**: 300 đánh giá (60,0%)" in res.answer
    assert "trừ tiền, gia hạn" in res.answer           # từ ghép hiện bằng dấu cách
    assert "**Cụm 0**" in res.answer                   # cụm chưa đặt tên
    assert "500 đánh giá" in res.answer and "chỉ mang tính gợi ý" in res.answer


def test_topics_for_platform_says_result_is_not_per_platform():
    res = cb.Responder(TopicStore(TOPIC_ROWS)).answer("Người dùng ELSA Speak phàn nàn về vấn đề gì?")
    assert "không riêng ELSA Speak" in res.answer


def test_topics_without_m4_results_explains_how_to_create_them():
    res = cb.Responder(TopicStore([])).answer("Người học phàn nàn về chủ đề gì?")
    assert res.intent == "topics" and "run_m4.py" in res.answer and not res.data


def test_topics_m4_reads_latest_run_from_warehouse(db):
    with psycopg.connect(db) as conn:
        rows = cb.Store(conn).topics_m4()
    if not rows:
        pytest.skip("Kho chưa có kết quả M4")
    assert len({r["selected_k"] for r in rows}) == 1
    assert rows == sorted(rows, key=lambda r: (-r["review_count"], r["cluster_id"]))


def test_clean_quote_filters_rude_short_text_and_truncates():
    assert cb.clean_quote("app tệ") is None                                   # quá ngắn
    assert cb.clean_quote("Học 2 ngày là bắt trả tiền 🖕🖕 không chịu nổi") is None
    assert cb.clean_quote("nguuuuu thật sự, app gì mà toàn lỗi vậy trời") is None
    assert cb.clean_quote("app vui quá, học xong muốn nhảy từ tầng 5 xuống") is None
    long = "Ứng dụng tự động gia hạn gói năm " + "và trừ tiền không báo trước " * 10
    quote = cb.clean_quote(long)
    assert len(quote) <= cb.QUOTE_MAX_CHARS + 1 and quote.endswith("…") and "  " not in quote
    assert cb.clean_quote("  Không   đăng nhập được   từ hôm qua, mất hết tiến độ học  ") == \
        "Không đăng nhập được từ hôm qua, mất hết tiến độ học"


def test_topics_answer_quotes_clean_sample_reviews_and_has_chart():
    res = cb.Responder(TopicStore(TOPIC_ROWS)).answer("Người học phàn nàn về chủ đề gì nhiều nhất?")
    assert "↳ Ví dụ: “Tự nhiên trừ tiền của mình mà không thông báo gì, yêu cầu app hoàn tiền” (Quizlet, 11/2024)" in res.answer
    assert "ccc" not in res.answer                       # câu tục bị bỏ, lấy câu kế tiếp của cùng cụm
    assert res.answer.count("↳") == 1                    # cụm 6 chỉ có câu quá ngắn, cụm 0 không có mẫu
    assert res.chart == {"kind": "bar", "title": "Số đánh giá tiêu cực theo chủ đề (M4)", "unit": "",
                         "points": [{"label": "Tiêu cực chung", "value": 300.0},
                                    {"label": "Tự động trừ tiền, gia hạn gói", "value": 100.0},
                                    {"label": "Cụm 0", "value": 100.0}]}


def test_make_chart_needs_two_points_and_skips_missing_values():
    assert cb.make_chart("bar", "x", [("A", 1)]) is None
    assert cb.make_chart("bar", "x", [("A", 1), ("B", None)]) is None
    chart = cb.make_chart("line", "SI", [("10/2026", 38), ("11/2026", 41.256)])
    assert chart["points"] == [{"label": "10/2026", "value": 38.0}, {"label": "11/2026", "value": 41.26}]
    points, unit = cb.metric_points([{"platform_name": "A", "negative_rate": 0.25}], "platform_name", "negative_rate")
    assert points == [("A", 25.0)] and unit == "%"


def test_topic_samples_come_from_latest_m4_run(db):
    with psycopg.connect(db) as conn:
        store = cb.Store(conn)
        rows, samples = store.topics_m4(), store.topic_samples()
    if not rows:
        pytest.skip("Kho chưa có kết quả M4")
    assert {s["cluster_id"] for s in samples} <= {r["cluster_id"] for r in rows}
    assert all(s["text"] and s["platform_name"] for s in samples)
