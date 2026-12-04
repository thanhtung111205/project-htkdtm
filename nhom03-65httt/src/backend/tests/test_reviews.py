"""Kiểm thử API tìm kiếm, lọc và phân trang đánh giá (HA2, Nhóm 03).

Quy tắc:
- Không dùng dữ liệu bịa trong mã nguồn để làm test qua.
- Các bài kiểm thử CSDL chạy trên PostgreSQL thật trong giao dịch rollback, tự bỏ qua (pytest.skip) nếu không kết nối được CSDL cục bộ.
- Kiểm tra rõ ràng các mã lỗi HTTP 503, 422, 404 và cơ chế bảo mật che thông tin cá nhân.
"""

from __future__ import annotations

import os
from typing import Generator
import pytest
from fastapi.testclient import TestClient
import psycopg

from app.core.config import get_settings
from app.main import app

client = TestClient(app)


# ============================================================================
# Nhóm 1: Kiểm thử không phụ thuộc CSDL (Xác thực đầu vào & xử lý lỗi 503, 422)
# ============================================================================


def test_missing_database_url_returns_503(monkeypatch):
    """B1: DATABASE_URL rỗng trả về HTTP 503 rõ ràng, chứng minh không có nhánh dữ liệu bịa."""
    monkeypatch.setattr(get_settings(), "database_url", "")
    res = client.get("/api/v1/reviews")
    assert res.status_code == 503
    assert "chưa cấu hình cơ sở dữ liệu" in res.json()["detail"].lower()


def test_invalid_database_url_returns_503(monkeypatch):
    """B1: DATABASE_URL sai thông tin kết nối trả về HTTP 503."""
    bad_url = "postgresql://eduvision:sai_mat_khau@127.0.0.1:5432/eduvision_invalid"
    monkeypatch.setattr(get_settings(), "database_url", bad_url)
    res = client.get("/api/v1/reviews")
    assert res.status_code == 503
    assert "không kết nối được cơ sở dữ liệu" in res.json()["detail"].lower()


def test_get_single_review_missing_database_url_returns_503(monkeypatch):
    """B1: GET /reviews/{id} khi thiếu DATABASE_URL trả về 503, không tra trong mẫu bịa."""
    monkeypatch.setattr(get_settings(), "database_url", "")
    res = client.get("/api/v1/reviews/1")
    assert res.status_code == 503


def test_invalid_date_format_returns_422():
    """HA2.5: Ngày sai định dạng trả về 422 Unprocessable Entity."""
    res = client.get("/api/v1/reviews?start_date=ngay-sai-dinh-dang")
    assert res.status_code == 422


def test_invalid_rating_range_returns_422():
    """Số sao ngoài phạm vi 1-5 trả về 422."""
    res = client.get("/api/v1/reviews?rating=6")
    assert res.status_code == 422


def test_invalid_page_returns_422():
    """Số trang < 1 trả về 422."""
    res = client.get("/api/v1/reviews?page=0")
    assert res.status_code == 422


# ============================================================================
# Nhóm 2: Kiểm thử với CSDL PostgreSQL thật (Giao dịch hoàn tác - Rollback)
# ============================================================================


def _get_test_db_url() -> str:
    """Lấy URL kết nối CSDL phục vụ test, ưu tiên os.environ['DATABASE_URL'] để tránh bị che mật khẩu."""
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    settings = get_settings()
    if settings.database_url:
        return settings.database_url
    user = os.getenv("POSTGRES_USER", "eduvision")
    pwd = os.getenv("POSTGRES_PASSWORD", "eduvision_secret_2026")
    host = os.getenv("POSTGRES_HOST", "127.0.0.1")
    port = os.getenv("POSTGRES_PORT", "5432")
    db = os.getenv("POSTGRES_DB", "eduvision")
    return f"postgresql://{user}:{pwd}@{host}:{port}/{db}"


@pytest.fixture()
def db_conn() -> Generator[psycopg.Connection, None, None]:
    """Kết nối PostgreSQL phục vụ kiểm thử, hoàn tác toàn bộ thay đổi sau mỗi bài."""
    db_url = _get_test_db_url()

    try:
        conn = psycopg.connect(db_url, connect_timeout=2)
    except Exception as exc:
        pytest.skip(f"Không kết nối được PostgreSQL cục bộ: {type(exc).__name__}")

    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


def test_normalize_sentiment_trung_lap():
    """Đảm bảo các biến thể 'Trung lập', 'trung lap', 'trung tính' đều ánh xạ về 'trung_tinh'."""
    from app.api.reviews import _normalize_sentiment

    assert _normalize_sentiment("Trung lập") == "trung_tinh"
    assert _normalize_sentiment("trung lap") == "trung_tinh"
    assert _normalize_sentiment("Trung tính") == "trung_tinh"
    assert _normalize_sentiment("Tích cực") == "tich_cuc"
    assert _normalize_sentiment("Tiêu cực") == "tieu_cuc"


def test_sentiment_filter_without_sentiment_table_returns_422(db_conn, monkeypatch):
    """B4: Khi bảng dw.fact_review_sentiment chưa tồn tại, lọc cảm xúc hoặc lệch pha trả 422."""
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", _get_test_db_url())

    with db_conn.cursor() as cur:
        cur.execute("SELECT to_regclass('dw.fact_review_sentiment') IS NOT NULL")
        has_table = cur.fetchone()[0]

    if not has_table:
        res = client.get("/api/v1/reviews?sentiment=Tích cực")
        assert res.status_code == 422
        assert "chưa có nhãn cảm xúc từ mô hình" in res.json()["detail"].lower()

        res_mis = client.get("/api/v1/reviews?misaligned_only=true")
        assert res_mis.status_code == 422
        assert "chưa có nhãn cảm xúc từ mô hình" in res_mis.json()["detail"].lower()
    else:
        pytest.skip("Bảng dw.fact_review_sentiment đã tồn tại trên CSDL này")


def test_sentiment_filter_trung_lap_on_real_db(db_conn, monkeypatch):
    """Kiểm tra bộ lọc cảm xúc 'Trung lập' (frontend gửi) được ánh xạ đúng và không gây lỗi SQL."""
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", _get_test_db_url())

    with db_conn.cursor() as cur:
        cur.execute("SELECT to_regclass('dw.fact_review_sentiment') IS NOT NULL")
        has_table = cur.fetchone()[0]

    if not has_table:
        pytest.skip("Bảng dw.fact_review_sentiment chưa tồn tại để test lọc cảm xúc")

    res = client.get("/api/v1/reviews?sentiment=Trung+lập&page=1&page_size=10")
    assert res.status_code == 200
    data = res.json()
    assert "total" in data
    assert "items" in data
    assert isinstance(data["items"], list)
    for item in data["items"]:
        if item.get("sentiment"):
            assert item["sentiment"] == "Trung lập"


def test_list_reviews_real_db_default_and_privacy(db_conn, monkeypatch):
    """HA2.4 & HA2.6: Lấy danh sách thật từ CSDL và đảm bảo không lộ thông tin cá nhân."""
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", _get_test_db_url())

    res = client.get("/api/v1/reviews?page=1&page_size=10")
    assert res.status_code == 200
    data = res.json()
    assert "total" in data
    assert "items" in data
    assert data["page"] == 1
    assert data["page_size"] == 10

    for item in data["items"]:
        # HA2.6: Che dữ liệu cá nhân
        assert "author" not in item
        assert "author_name" not in item
        assert "email" not in item
        assert "avatar" not in item
        assert "profile" not in item


def test_keyword_escape_wildcards(db_conn, monkeypatch):
    """B3: Kiểm tra cơ chế thoát ký tự đại diện % và _ trong từ khóa."""
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", _get_test_db_url())

    # Tìm kiếm với ký tự % (ví dụ 100%) không được biến thành wildcard so khớp toàn bộ
    res_pct = client.get("/api/v1/reviews?keyword=100%")
    assert res_pct.status_code == 200
    data_pct = res_pct.json()
    for item in data_pct["items"]:
        if item["text"]:
            assert "100%" in item["text"]

    # Tìm kiếm với ký tự _ không được coi là một ký tự bất kỳ của LIKE
    res_underscore = client.get("/api/v1/reviews?keyword=_")
    assert res_underscore.status_code == 200
    data_und = res_underscore.json()
    for item in data_und["items"]:
        if item["text"]:
            assert "_" in item["text"]


def test_list_reviews_page_out_of_range_returns_empty(db_conn, monkeypatch):
    """HA2.5: Trang vượt quá tổng số trang trả về danh sách rỗng, không sập 500."""
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", _get_test_db_url())

    res = client.get("/api/v1/reviews?page=999999")
    assert res.status_code == 200
    data = res.json()
    assert data["items"] == []
    assert data["page"] == 999999


def test_get_single_review_not_found(db_conn, monkeypatch):
    """Đánh giá không tồn tại trả về 404."""
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", _get_test_db_url())

    res = client.get("/api/v1/reviews/999999999")
    assert res.status_code == 404
    assert "không tìm thấy" in res.json()["detail"].lower()


# ============================================================================
# Nhóm 3: bộ lọc ngôn ngữ, phiên bản và danh sách khía cạnh (D11, D17)
# Mỗi con số của API được đối chiếu với một câu SQL độc lập trên cùng kho dữ liệu.
# ============================================================================


def _has_filter_view(conn: psycopg.Connection) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('dw.v_review_filter') IS NOT NULL")
        return bool(cur.fetchone()[0])


def test_aspects_list_missing_database_url_returns_503(monkeypatch):
    """D17: /aspects/list khi thiếu DATABASE_URL trả 503, không trả danh sách bịa."""
    monkeypatch.setattr(get_settings(), "database_url", "")
    res = client.get("/api/v1/aspects/list")
    assert res.status_code == 503


def test_aspects_list_matches_sql(db_conn, monkeypatch):
    """D17: danh sách khía cạnh API trùng danh sách DISTINCT trong dw.fact_review_aspect."""
    monkeypatch.setattr(get_settings(), "database_url", _get_test_db_url())
    with db_conn.cursor() as cur:
        cur.execute("SELECT to_regclass('dw.fact_review_aspect') IS NOT NULL")
        if not cur.fetchone()[0]:
            expected: list[str] = []
        else:
            cur.execute(
                "SELECT DISTINCT da.aspect_name FROM dw.fact_review_aspect a "
                "JOIN dw.dim_aspect da ON da.aspect_key = a.aspect_key ORDER BY 1"
            )
            expected = [r[0] for r in cur.fetchall()]
    res = client.get("/api/v1/aspects/list")
    assert res.status_code == 200
    assert res.json()["aspects"] == expected


def test_lang_filter_matches_sql(db_conn, monkeypatch):
    """D17: ?lang=vi trả đúng số dòng của SQL độc lập và mọi dòng trả về có lang = vi."""
    if not _has_filter_view(db_conn):
        pytest.skip("Chưa có dw.v_review_filter (cần migration 0009)")
    monkeypatch.setattr(get_settings(), "database_url", _get_test_db_url())
    with db_conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM dw.v_review_filter WHERE lang = 'vi'")
        expected = cur.fetchone()[0]
    res = client.get("/api/v1/reviews?lang=vi&page_size=20")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == expected
    assert all(item["lang"] == "vi" for item in data["items"])


def test_version_filter_matches_sql(db_conn, monkeypatch):
    """D11: ?platform=&version= trả đúng số đánh giá của (nền tảng, phiên bản) theo SQL độc lập."""
    if not _has_filter_view(db_conn):
        pytest.skip("Chưa có dw.v_review_filter (cần migration 0009)")
    monkeypatch.setattr(get_settings(), "database_url", _get_test_db_url())
    with db_conn.cursor() as cur:
        cur.execute(
            "SELECT platform_name, app_version, count(*) FROM dw.v_review_filter "
            "WHERE app_version <> 'khong_ro' GROUP BY 1, 2 ORDER BY 3 DESC, 1, 2 LIMIT 1"
        )
        row = cur.fetchone()
    if row is None:
        pytest.skip("Kho chưa có đánh giá kèm phiên bản ứng dụng")
    platform_name, app_version, expected = row
    res = client.get("/api/v1/reviews", params={"platform": platform_name, "version": app_version, "page_size": 100})
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == expected
    assert data["items"], "phải có ít nhất một dòng để kiểm tra nhãn"
    assert all(item["app_version"] == app_version and item["platform"] == platform_name for item in data["items"])


def test_version_filter_unknown_version_returns_empty(db_conn, monkeypatch):
    """D11: phiên bản không tồn tại trả danh sách rỗng, tổng 0, không lỗi 500."""
    if not _has_filter_view(db_conn):
        pytest.skip("Chưa có dw.v_review_filter (cần migration 0009)")
    monkeypatch.setattr(get_settings(), "database_url", _get_test_db_url())
    res = client.get("/api/v1/reviews?version=phien-ban-khong-ton-tai-9.9.9")
    assert res.status_code == 200
    assert res.json()["total"] == 0
    assert res.json()["items"] == []


def test_all_languages_label_means_no_filter(db_conn, monkeypatch):
    """D17: 'Tất cả ngôn ngữ' (nhãn của ô chọn) không được coi là một ngôn ngữ cụ thể."""
    monkeypatch.setattr(get_settings(), "database_url", _get_test_db_url())
    with db_conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM dw.fact_review")
        expected = cur.fetchone()[0]
    res = client.get("/api/v1/reviews", params={"lang": "Tất cả ngôn ngữ"})
    assert res.status_code == 200
    assert res.json()["total"] == expected


def test_invalid_lang_returns_422():
    """D12: lang ngoài vi, other, 'Tất cả ngôn ngữ' trả 422 trước khi truy vấn CSDL (không cần kết nối)."""
    for bad in ("klingon", "en", "VN"):
        res = client.get("/api/v1/reviews", params={"lang": bad})
        assert res.status_code == 422, bad
        assert "lang" in res.json()["detail"]


def test_valid_lang_values_are_not_rejected(monkeypatch):
    """vi, other (không phân biệt hoa thường) và 'Tất cả ngôn ngữ' không bị chặn 422; thiếu CSDL thì 503."""
    monkeypatch.setattr(get_settings(), "database_url", "")
    for ok in ("vi", "OTHER", "Tất cả ngôn ngữ"):
        res = client.get("/api/v1/reviews", params={"lang": ok})
        assert res.status_code == 503, ok
