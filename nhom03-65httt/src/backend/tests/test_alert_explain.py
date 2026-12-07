"""Giải thích nguyên nhân cảnh báo: đoạn văn theo quy tắc, LLM chỉ được dùng số có nguồn, API cần đăng nhập."""
from __future__ import annotations

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import require_user
from app.main import app
from app.schemas.auth import UserOut
from app.services import alert_explain as ae
from app.services.llm import LLMChain, LLMError, Provider

FACTS = {
    "canh_bao": {"nen_tang": "ELSA Speak", "loai": "dự báo Sentiment Index giảm mạnh", "phien_ban": None,
                 "khia_canh": None, "gia_tri": "19,7 điểm", "nguong": "15,0 điểm", "vuot_nguong_pct": 31.6, "ngay_phat_hien": "01/12/2026",
                 "hanh_dong_de_xuat": "Rà soát giá"},
    "ky_hien_tai": {"tu": "02/11/2026", "den": "01/12/2026", "so_danh_gia": 412, "sentiment_index": 12.5,
                    "ty_le_1_2_sao_pct": 31.4},
    "ky_truoc": {"tu": "04/08/2026", "den": "01/11/2026", "so_danh_gia": 1100, "sentiment_index": 30.2,
                 "ty_le_1_2_sao_pct": 18.9},
    "so_ngay": {"ky_hien_tai": 30, "ky_truoc": 90},
    "khia_canh": [{"khia_canh": "giá, gói cước", "luot_nhac_ky_hien_tai": 85, "ty_le_tieu_cuc_hien_tai_pct": 62.4,
                   "ty_le_tieu_cuc_ky_truoc_pct": 40.1, "thay_doi_diem_pct": 22.3}],
    "danh_gia_mau": ["App tự gia hạn gói năm và trừ tiền mà không hề báo trước"],
}


def chain_replying(text=None, error=None):
    def transport(url, headers, body, timeout):
        if error:
            raise error
        transport.body = body
        return {"choices": [{"message": {"role": "assistant", "content": text}}]}
    LLMChain.reset_cooldown()
    return LLMChain([Provider("gemini:m", "https://llm.test", "khoa-gia", "m")], transport=transport), transport


def test_rule_text_names_top_aspect_compares_windows_and_quotes():
    text = ae.rule_text(FACTS)
    assert "**ELSA Speak** ngày 01/12/2026" in text
    assert "giá trị 19,7 điểm so với ngưỡng 15,0 điểm" in text
    assert "Sentiment Index 12,5 (90 ngày trước đó: 30,2)" in text
    assert "tỷ lệ 1 đến 2 sao 31,4% (trước đó 18,9%)" in text
    assert "**giá, gói cước**, tỷ lệ tiêu cực 40,1% → 62,4% (85 lượt nhắc)" in text
    assert "“App tự gia hạn gói năm" in text and "chưa khẳng định nhân quả" in text


def test_rule_text_without_reviews_or_rising_aspect():
    facts = {**FACTS, "ky_hien_tai": {"tu": "x", "den": "y"}, "danh_gia_mau": [],
             "khia_canh": [{**FACTS["khia_canh"][0], "thay_doi_diem_pct": -3.0}]}
    text = ae.rule_text(facts)
    assert "không có đánh giá nào" in text and "Không khía cạnh nào tăng tiêu cực rõ" in text


def test_llm_answer_used_only_when_numbers_have_a_source(monkeypatch):
    monkeypatch.setattr(ae, "gather_facts", lambda conn, key: FACTS)
    good = "SI giảm từ 30,2 xuống 12,5; tiêu cực về **giá** tăng từ 40,1% lên 62,4%."
    chain, transport = chain_replying(good)
    result = ae.explain_alert(None, chain, 7)
    assert result.mode == "llm" and result.text == good and result.model == "gemini:m"
    assert '"ELSA Speak"' in transport.body["messages"][1]["content"]       # LLM nhận đúng số liệu đã gom
    chain, _ = chain_replying("SI giảm 87,6 điểm vì đối thủ giảm giá.")       # 87,6 không có trong dữ liệu
    result = ae.explain_alert(None, chain, 7)
    assert result.mode == "quy_tac" and "87,6" in result.fallback_reason and "ELSA Speak" in result.text


def test_falls_back_to_rules_without_llm_or_when_llm_fails(monkeypatch):
    monkeypatch.setattr(ae, "gather_facts", lambda conn, key: FACTS)
    assert ae.explain_alert(None, LLMChain([]), 7).mode == "quy_tac"
    chain, _ = chain_replying(error=LLMError("HTTP 503", retryable=True))
    result = ae.explain_alert(None, chain, 7)
    assert result.mode == "quy_tac" and "không khả dụng" in result.fallback_reason
    monkeypatch.setattr(ae, "gather_facts", lambda conn, key: None)
    assert ae.explain_alert(None, LLMChain([]), 999) is None


client = TestClient(app)


def test_explain_endpoint_requires_login():
    assert client.get("/api/v1/alerts/1/explain").status_code == 401


@pytest.fixture()
def db_url():
    url = get_settings().database_url
    if not url:
        pytest.skip("Chưa cấu hình DATABASE_URL")
    try:
        with psycopg.connect(url, connect_timeout=3) as conn:
            row = conn.execute("SELECT max(alert_key) FROM dw.fact_alert").fetchone()
    except psycopg.Error:
        pytest.skip("Không kết nối được CSDL cục bộ")
    if not row or row[0] is None:
        pytest.skip("Kho chưa có cảnh báo")
    app.dependency_overrides[require_user] = lambda: UserOut(username="viewer", role="viewer")
    monkey = pytest.MonkeyPatch()
    monkey.setattr(get_settings(), "chat_agent", "off")      # không gọi LLM thật khi chạy test
    yield url, int(row[0])
    monkey.undo()
    app.dependency_overrides.clear()


def test_explain_endpoint_on_real_alert(db_url):
    _, key = db_url
    response = client.get(f"/api/v1/alerts/{key}/explain")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "quy_tac" and body["explanation"] and body["facts"]["canh_bao"]["nen_tang"]
    for item in body["facts"]["khia_canh"]:
        assert item["luot_nhac_ky_hien_tai"] >= ae.MIN_MENTIONS
    assert client.get("/api/v1/alerts/987654321/explain").status_code == 404


def test_slow_llm_is_cut_by_hard_limit(monkeypatch):
    import threading
    monkeypatch.setattr(ae, "gather_facts", lambda conn, key: FACTS)
    release = threading.Event()

    def slow_transport(url, headers, body, timeout):
        release.wait(5)          # giả nhà cung cấp trả nhỏ giọt, vượt timeout của urllib
        return {"choices": [{"message": {"role": "assistant", "content": "muộn"}}]}

    LLMChain.reset_cooldown()
    chain = LLMChain([Provider("openrouter:m", "https://llm.test", "khoa-gia", "m")], transport=slow_transport)
    result = ae.explain_alert(None, chain, 7, hard_limit=0.2)
    release.set()
    assert result.mode == "quy_tac" and "quá" in result.fallback_reason and "ELSA Speak" in result.text
