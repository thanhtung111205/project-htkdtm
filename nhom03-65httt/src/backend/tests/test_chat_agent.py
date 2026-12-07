"""Kiểm thử chatbot tầng 2 (D7): chuỗi LLM dự phòng, vòng gọi công cụ, kiểm tra số, lùi về tầng 1.

Không gọi mạng và không cần CSDL: LLM giả bằng hàm transport, kho giả bằng FakeStore.
"""

from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api import chat as chat_api
from app.core.config import get_settings
from app.core.security import require_user
from app.main import app
from app.schemas.auth import UserOut
from app.services import chat_agent as ca
from app.services.llm import LLMChain, LLMError, LLMUnavailable, Provider, providers_from_settings

TODAY = date(2026, 12, 1)
ROW_ELSA = {"platform_name": "ELSA Speak", "platform_group": "trong_nuoc", "new_review_count": 412,
            "sentiment_index": 41.26, "negative_rate": 0.1832, "avg_rating": 4.21, "bhi": 72.4}
ROW_DUO = {"platform_name": "DUOLINGO", "platform_group": "quoc_te", "new_review_count": 950,
           "sentiment_index": 55.0, "negative_rate": 0.12, "avg_rating": 4.5, "bhi": 80.1}
ROW_FEW = {"platform_name": "Memrise", "platform_group": "quoc_te", "new_review_count": 12,
           "sentiment_index": 90.0, "negative_rate": 0.0, "avg_rating": 5.0, "bhi": 95.0}


class FakeStore:
    def __init__(self):
        self.calls = []

    def platform_names(self):
        return ["DUOLINGO", "ELSA Speak", "Memrise"]

    def month_bounds(self, today):
        return date(2026, 11, 1), date(2026, 12, 1)

    def aggregate(self, period, platforms=None, grp=None):
        self.calls.append(("aggregate", period.start, period.end, platforms, grp))
        rows = [ROW_ELSA, ROW_DUO, ROW_FEW]
        if platforms:
            rows = [r for r in rows if r["platform_name"] in platforms]
        if grp:
            rows = [r for r in rows if r["platform_group"] == grp]
        return [dict(r) for r in rows]

    def monthly(self, platform, months, until):
        return [{"month_start": date(2026, 10, 1), "new_review_count": 300, "sentiment_index": 38.0},
                {"month_start": date(2026, 11, 1), "new_review_count": 412, "sentiment_index": 41.26}]

    def forecast(self, platform):
        return []

    def alerts(self, platform):
        return []

    def alert_count(self, platform):
        return 0

    def events(self, platform, period, kind=None):
        return []

    def news(self, platform, grp):
        return []

    def totals(self):
        return {"reviews": 42425, "first": date(2019, 1, 2), "last": date(2026, 11, 30)}

    def topic_samples(self):
        return [{"cluster_id": 6, "ord": 1, "platform_name": "DUOLINGO", "month": date(2026, 3, 1),
                 "text": "Đang xem tự nhiên xuất hiện quảng cáo, bị lỗi không tắt được 2 lần"}]


def provider(name="gemini:m"):
    return Provider(name, "https://llm.test", "khoa-gia", "m")


def tool_call(name, args, call_id="c1"):
    return {"role": "assistant", "content": None,
            "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


def scripted(*replies, fail=None):
    """Transport trả lần lượt các message; fail = {tên provider (base_url): LLMError} để giả lỗi."""
    queue = list(replies)
    sent = []

    def transport(url, headers, body, timeout):
        sent.append({"url": url, "body": body})
        if fail and url in fail:
            raise fail[url]
        return {"choices": [{"message": queue.pop(0)}]}

    transport.sent = sent
    return transport


@pytest.fixture(autouse=True)
def _reset_cooldown():
    LLMChain.reset_cooldown()
    yield
    LLMChain.reset_cooldown()


# ------------------------------------------------------------------------------------------- chuỗi nhà cung cấp
def test_chuyen_ben_ke_tiep_khi_429_va_cho_nghi():
    t = scripted({"role": "assistant", "content": "xin chào"},
                 fail={"https://a.test/chat/completions": LLMError("HTTP 429", retryable=True)})
    chain = LLMChain([Provider("gemini:a", "https://a.test", "k", "a"), Provider("groq:b", "https://b.test", "k", "b")],
                     transport=t, clock=lambda: 1000.0)
    message, used = chain.chat([{"role": "user", "content": "hi"}])
    assert used == "groq:b" and message["content"] == "xin chào"
    # lần sau bên a đang nghỉ nên không bị gọi nữa
    t2 = scripted({"role": "assistant", "content": "lần 2"})
    chain2 = LLMChain(chain.providers, transport=t2, clock=lambda: 1010.0)
    assert chain2.chat([{"role": "user", "content": "hi"}])[1] == "groq:b"
    assert all("a.test" not in s["url"] for s in t2.sent)


def test_het_ben_thi_bao_khong_kha_dung():
    t = scripted(fail={"https://a.test/chat/completions": LLMError("HTTP 503", retryable=True)})
    chain = LLMChain([Provider("gemini:a", "https://a.test", "k", "a")], transport=t)
    with pytest.raises(LLMUnavailable):
        chain.chat([{"role": "user", "content": "hi"}])


def test_dung_cau_hinh_khong_khoa_thi_bo_qua_va_openrouter_chi_nhan_free():
    s = SimpleNamespace(llm_providers="gemini,groq,openrouter", gemini_api_key="g", gemini_model="m1",
                        gemini_fallback_model="m1", fallback_ai_api_key="", fallback_ai_base_url="u",
                        fallback_ai_model="x", openrouter_api_key="o", openrouter_model="tra-phi/model")
    names = [p.name for p in providers_from_settings(s)]
    assert names == ["gemini:m1"]  # trùng tên mô hình gộp một; groq thiếu khóa; openrouter không phải :free
    s.openrouter_model = "meta/llama:free"
    assert [p.name for p in providers_from_settings(s)][-1] == "openrouter:meta/llama:free"


# ------------------------------------------------------------------------------------------- vòng agent
def test_agent_goi_cong_cu_roi_tra_loi_bang_so_cua_cong_cu():
    t = scripted(tool_call("platform_metrics", {"platforms": ["elsa speak"], "start_month": "2026-11"}),
                 {"role": "assistant", "content": "**ELSA Speak** tháng 11/2026 có 412 đánh giá, Sentiment Index 41,3, "
                                                  "tỷ lệ tiêu cực 18,3%, BHI 72,4."})
    store = FakeStore()
    result = ca.ChatAgent(store, LLMChain([provider()], transport=t), today=TODAY).answer("ELSA tháng 11 thế nào?")
    assert result.mode == "agent_llm" and result.model == "gemini:m"
    assert result.tools_used == ["platform_metrics"]
    assert ("aggregate", date(2026, 11, 1), date(2026, 11, 1), ["ELSA Speak"], None) in store.calls
    # lượt 2 gửi kết quả công cụ cho LLM, có trường phần trăm đã tính sẵn
    tool_msg = t.sent[1]["body"]["messages"][-1]
    assert tool_msg["role"] == "tool" and '"negative_rate_pct": 18.3' in tool_msg["content"]


def test_so_khong_co_nguon_thi_lui_ve_tang_1():
    t = scripted(tool_call("platform_metrics", {"platforms": ["ELSA Speak"]}),
                 {"role": "assistant", "content": "ELSA Speak có Sentiment Index 63,9 và BHI 88,8."})
    result = ca.ChatAgent(FakeStore(), LLMChain([provider()], transport=t), today=TODAY).answer("Tình hình ELSA Speak")
    assert result.mode == "truy_van_tham_so"
    assert "63,9" in result.fallback_reason
    assert "ELSA Speak" in result.answer  # câu trả lời tầng 1 vẫn có


def test_khong_co_khoa_thi_dung_tang_1():
    result = ca.ChatAgent(FakeStore(), LLMChain([]), today=TODAY).answer("Tình hình ELSA Speak")
    assert result.mode == "truy_van_tham_so" and result.fallback_reason == "chưa cấu hình khóa LLM"


def test_llm_loi_het_thi_dung_tang_1():
    t = scripted(fail={"https://llm.test/chat/completions": LLMError("HTTP 429", retryable=True)})
    result = ca.ChatAgent(FakeStore(), LLMChain([provider()], transport=t), today=TODAY).answer("Tình hình ELSA Speak")
    assert result.mode == "truy_van_tham_so" and "LLM không khả dụng" in result.fallback_reason


def test_toi_da_4_buoc_cong_cu_roi_buoc_tra_loi():
    calls = [tool_call("data_coverage", {}, f"c{i}") for i in range(4)]
    t = scripted(*calls, {"role": "assistant", "content": "Kho có 42.425 đánh giá."})
    result = ca.ChatAgent(FakeStore(), LLMChain([provider()], transport=t), today=TODAY).answer("có bao nhiêu đánh giá")
    assert result.mode == "agent_llm" and len(result.tools_used) == 4
    assert "tools" not in t.sent[-1]["body"]  # lượt cuối không cho gọi công cụ nữa


def test_xep_hang_bo_nen_tang_it_mau_va_nen_tang_la_bao_loi():
    box = ca.ToolBox(FakeStore(), date(2026, 11, 1), date(2026, 12, 1))
    ranked = box.run("rank_platforms", {"metric": "sentiment_index"})
    assert [r["platform_name"] for r in ranked["xep_hang"]] == ["DUOLINGO", "ELSA Speak"]
    assert ranked["khong_xep_hang_vi_it_mau"] == ["Memrise"]
    assert "loi" in box.run("platform_metrics", {"platforms": ["Coursera"]})
    assert "loi" in box.run("xoa_du_lieu", {})


@pytest.mark.parametrize("answer,ok", [
    ("SI 41,3, tiêu cực 18,3%, 412 đánh giá", True),
    ("Duolingo hơn ELSA 13,7 điểm SI", True),            # hiệu hai số trong kết quả
    ("Tháng 11/2026, xếp hạng 2", True),                  # ngày tháng, số nhỏ
    ("SI 41.3 (kiểu viết Anh), thang −100 đến 100", True),
    ("DUOLINGO có 950 đánh giá, ELSA 412", True),
    ("SI đạt 77,7", False),
    ("SI 77.7", False),
    ("SI của DUOLINGO giảm – 13,7 điểm so với ELSA", True),
    ("tỷ lệ tiêu cực 0,183", True),
    ("Có 1.234 đánh giá", False),
])
def test_kiem_tra_so(answer, ok):
    outputs = [{"ket_qua": ca._clean_rows([ROW_ELSA, ROW_DUO])}]
    assert (ca.verify_numbers(answer, outputs) == []) is ok


# ------------------------------------------------------------------------------------------- API
def test_api_tra_ve_che_do_va_cong_cu(monkeypatch):
    app.dependency_overrides[require_user] = lambda: UserOut(username="kiem_thu", role="viewer")
    try:
        monkeypatch.setattr(get_settings(), "database_url", "postgresql://gia")

        class FakeConn:
            read_only = False

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        monkeypatch.setattr(chat_api.psycopg, "connect", lambda *a, **k: FakeConn())
        monkeypatch.setattr(chat_api, "Store", lambda conn: FakeStore())
        fake = ca.AgentResult(answer="ok", mode="agent_llm", model="groq:x", tools_used=["rank_platforms"])
        monkeypatch.setattr(chat_api.ChatAgent, "answer", lambda self, q: fake)
        body = TestClient(app).post("/api/v1/chat", json={"question": "xếp hạng"}).json()
        assert body["mode"] == "agent_llm" and body["model"] == "groq:x" and body["tools_used"] == ["rank_platforms"]
    finally:
        app.dependency_overrides.pop(require_user, None)


@pytest.mark.parametrize("raw,clean", [
    ("Busuu 19,8 % (19,8 % = negative_rate_pct) và 515 đánh giá.", "Busuu 19,8 % và 515 đánh giá."),
    ("Tỷ lệ 19,8% (negative_rate_pct).", "Tỷ lệ 19,8%."),
    ("Theo `sentiment_index` thì tốt.", "Theo  thì tốt."),
    ("Nhóm trong nước (4 nền tảng) tốt hơn.", "Nhóm trong nước (4 nền tảng) tốt hơn."),
])
def test_bo_ten_truong_ky_thuat(raw, clean):
    assert ca.strip_field_names(raw) == clean


def test_aspect_tool_computes_rate_and_states_limitation():
    store = FakeStore()
    store.aspects = lambda platform, period: [{"aspect_name": "Pricing", "luot_nhac": 704, "luot_tieu_cuc": 586, "luot_tich_cuc": 90}]
    box = ca.ToolBox(store, date(2026, 11, 1), date(2026, 12, 1))
    out = box.run("aspect_sentiment", {"platform": "ELSA Speak"})
    assert out["ket_qua"][0]["ty_le_tieu_cuc_pct"] == 83.2 and out["ky"] == "12/2025 đến 11/2026"
    assert "Academic" in out["han_che"]
    assert box.run("aspect_sentiment", {"platform": "Khong Co"})["loi"]


def test_negative_topics_tool_returns_share_keywords_and_limitation():
    store = FakeStore()
    store.topics_m4 = lambda: [
        {"cluster_id": 6, "topic_name": "Tiêu cực chung", "review_count": 300, "keywords": ["không", "bị_lỗi"],
         "silhouette_score": 0.0556},
        {"cluster_id": 1, "topic_name": None, "review_count": 100, "keywords": [], "silhouette_score": 0.0556}]
    out = ca.ToolBox(store, date(2026, 11, 1), date(2026, 12, 1)).run("negative_topics", {})
    assert out["tong_danh_gia_duoc_gom"] == 400 and out["silhouette"] == 0.056
    assert out["chu_de"][0] == {"ten": "Tiêu cực chung", "so_danh_gia": 300, "ty_le_pct": 75.0,
                                "tu_khoa": ["không", "bị lỗi"], "danh_gia_mau": [{
                                    "noi_dung": "Đang xem tự nhiên xuất hiện quảng cáo, bị lỗi không tắt được 2 lần",
                                    "nen_tang": "DUOLINGO", "thang": "03/2026"}]}
    assert out["chu_de"][1]["ten"] == "Cụm 1" and "gợi ý" in out["han_che"]
    store.topics_m4 = lambda: []
    assert "loi" in ca.ToolBox(store, date(2026, 11, 1), date(2026, 12, 1)).run("negative_topics", {})


def test_tool_list_has_m4_topics():
    assert "negative_topics" in [t["function"]["name"] for t in ca.TOOLS]


def test_thang_chua_ket_thuc_doi_sang_thang_tron():
    store = FakeStore()
    box = ca.ToolBox(store, date(2026, 11, 1), date(2026, 12, 1))
    out = box.run("rank_platforms", {"metric": "sentiment_index", "start_month": "2026-12", "end_month": "2026-12"})
    assert out["ky"] == "11/2026" and "12/2026 chưa kết thúc" in out["ghi_chu_ky"]
    assert store.calls[-1][1:3] == (date(2026, 11, 1), date(2026, 11, 1))
    # khoảng nhiều tháng: chỉ cắt đầu cuối
    out = box.run("platform_metrics", {"platforms": ["ELSA Speak"], "start_month": "2026-06", "end_month": "2026-12"})
    assert out["ky"] == "06/2026 đến 11/2026"
    # lượt gọi sau không mang ghi chú cũ
    assert "ghi_chu_ky" not in box.run("platform_metrics", {"platforms": ["ELSA Speak"], "start_month": "2026-10"})
    assert "ghi_chu_ky" in box.run("monthly_trend", {"platform": "ELSA Speak", "until_month": "2026-12"})


def test_hoi_ro_thang_nay_thi_giu_thang_dang_dien_ra():
    store = FakeStore()
    box = ca.ToolBox(store, date(2026, 11, 1), date(2026, 12, 1), allow_current=True)
    out = box.run("rank_platforms", {"metric": "sentiment_index", "start_month": "2026-12", "end_month": "2026-12"})
    assert out["ky"] == "12/2026" and "ghi_chu_ky" not in out


@pytest.mark.parametrize("question,expected_end", [
    ("Nền tảng nào có Sentiment Index cao nhất?", date(2026, 11, 1)),
    ("Tháng này nền tảng nào có Sentiment Index cao nhất?", date(2026, 12, 1)),
    ("Nền tảng nào có Sentiment Index cao nhất tháng 12/2026?", date(2026, 12, 1)),
])
def test_agent_chi_dung_thang_dang_dien_ra_khi_duoc_hoi_ro(question, expected_end):
    t = scripted(tool_call("rank_platforms", {"metric": "sentiment_index", "start_month": "2026-12",
                                              "end_month": "2026-12"}),
                 {"role": "assistant", "content": "**DUOLINGO** dẫn đầu."})
    store = FakeStore()
    result = ca.ChatAgent(store, LLMChain([provider()], transport=t), today=TODAY).answer(question)
    assert result.mode == "agent_llm"
    assert store.calls[-1][2] == expected_end
    system = t.sent[0]["body"]["messages"][0]["content"]
    assert ("hỏi tháng đang diễn ra" in system) == question.startswith("Tháng này")


def test_negative_topics_tool_includes_clean_sample_reviews():
    store = FakeStore()
    store.topics_m4 = lambda: [{"cluster_id": 6, "topic_name": "Quảng cáo", "review_count": 30, "keywords": [],
                                "silhouette_score": 0.05}]
    out = ca.ToolBox(store, date(2026, 11, 1), date(2026, 12, 1)).run("negative_topics", {})
    assert out["chu_de"][0]["danh_gia_mau"] == [{
        "noi_dung": "Đang xem tự nhiên xuất hiện quảng cáo, bị lỗi không tắt được 2 lần",
        "nen_tang": "DUOLINGO", "thang": "03/2026"}]
    # số trong câu trích ("2 lần") có trong kết quả công cụ nên không bị coi là số bịa
    assert ca.verify_numbers("Ví dụ: “bị lỗi không tắt được 2 lần” (DUOLINGO)", [out]) == []


def test_chart_from_rank_trend_topics_and_groups():
    box = ca.ToolBox(FakeStore(), date(2026, 11, 1), date(2026, 12, 1))
    rank = box.run("rank_platforms", {"metric": "negative_rate"})
    chart = ca.chart_from_tool("rank_platforms", rank)
    assert chart["kind"] == "bar" and chart["unit"] == "%" and chart["title"].startswith("Tỷ lệ tiêu cực · ")
    assert [p["label"] for p in chart["points"]] == [r["platform_name"] for r in rank["xep_hang"]]
    trend = ca.chart_from_tool("monthly_trend", box.run("monthly_trend", {"platform": "ELSA Speak"}))
    assert trend["kind"] == "line" and [p["label"] for p in trend["points"]] == ["10/2026", "11/2026"]
    assert ca.chart_from_tool("open_alerts", {"so_canh_bao_dang_mo": 0}) is None
    assert ca.chart_from_tool("rank_platforms", {"loi": "x"}) is None
    # công cụ gọi sau cùng vẽ được thì dùng công cụ đó
    assert ca.chart_from_tools(["rank_platforms", "monthly_trend", "explain_metric"],
                               [rank, box.run("monthly_trend", {"platform": "ELSA Speak"}), {"x": 1}])["kind"] == "line"


def test_agent_answer_carries_chart_and_tier1_fallback_too():
    t = scripted(tool_call("rank_platforms", {"metric": "sentiment_index"}),
                 {"role": "assistant", "content": "**ELSA Speak** dẫn đầu."})
    result = ca.ChatAgent(FakeStore(), LLMChain([provider()], transport=t), today=TODAY).answer(
        "Nền tảng nào có Sentiment Index cao nhất?")
    assert result.mode == "agent_llm" and result.chart["kind"] == "bar"
    fallback = ca.ChatAgent(FakeStore(), LLMChain([]), today=TODAY).answer("Nền tảng nào có Sentiment Index cao nhất?")
    assert fallback.mode == "truy_van_tham_so" and fallback.chart and fallback.chart["kind"] == "bar"
