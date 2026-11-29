"""Kiểm thử làm sạch nâng cao G5, G6 (đề cương mục 6): HTML, ký tự lặp, viết tắt, emoji, cờ chất lượng, tách câu, gần trùng."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL_DIR / "transform"))
sys.path.insert(0, str(ETL_DIR / "load"))
sys.path.insert(0, str(ETL_DIR))

import cleaning  # noqa: E402
import text_quality as tq  # noqa: E402


def test_strip_html_tags_breaks_and_entities():
    assert tq.strip_html("App <b>rất</b> hay<br/>nhưng &amp; giá cao &#39;quá&#39;") == "App  rất  hay\nnhưng & giá cao 'quá'"
    assert tq.strip_html("không có thẻ") == "không có thẻ"


def test_clean_text_now_removes_html_before_masking():
    assert cleaning.clean_text("<p>Gọi 0912 345 678</p>") == "Gọi [SDT]"


def test_squeeze_repeats_keeps_two():
    assert tq.squeeze_repeats("hayyyyy quááá!!!!") == "hayy quáá!!"


def test_normalize_for_model_expands_teencode_and_emoji():
    out = tq.normalize_for_model("App ko dc 😡, cskh trả lời chậm wa")
    assert out == "ứng dụng không được tức_giận , chăm sóc khách hàng trả lời chậm quá"


def test_normalize_keeps_unknown_words_and_partial_matches():
    # "kon" không phải viết tắt; "ko" bên trong "kotlin" không bị thay
    assert tq.normalize_for_model("kon kotlin") == "kon kotlin"


@pytest.mark.parametrize(
    ("text", "flag"),
    [
        ("Ứng dụng học rất hay", "ok"),
        ("Con ko thích học", "ok"),
        ("hay", "qua_ngan"),
        ("tốttt", "qua_ngan"),
        ("", "qua_ngan"),
        ("hahahaha", "ky_tu_lap"),
        ("😍😍😍", "chi_emoji"),
    ],
)
def test_quality_flag(text, flag):
    assert tq.quality_flag(text) == flag


def test_split_sentences_and_contrast_clauses():
    parts = tq.split_sentences("Bài giảng hay, nhưng app hay bị lỗi. Giá thì hơi cao!")
    assert parts == ["Bài giảng hay", "nhưng app hay bị lỗi.", "Giá thì hơi cao!"]


def test_simhash_close_for_small_edits_far_for_different_text():
    a = tq.simhash64("Tôi thấy app này học rất tốt cho trẻ em")
    b = tq.simhash64("Tôi thấy ap này học rất tốt cho trẻ em!!!")
    c = tq.simhash64("Giá gói năm quá đắt so với nội dung được cung cấp")
    assert tq.hamming(a, b) <= 3
    assert tq.hamming(a, c) > 10


def test_find_near_duplicates_points_to_earliest_and_ignores_short_texts():
    items = [
        (1, "Ứng dụng miễn phí và rất tuyệt vời cho người mới học"),
        (2, "rất hay"),
        (3, "Ứng dụng miễn phí và rất tuyệt vời cho người mới học."),
        (4, "rất hay"),
        (5, "ứng dụng miễn phí và rất tuyệt vời cho người mới học 👍👍"),
        (6, "Lỗi đăng nhập liên tục sau bản cập nhật mới nhất của tháng này"),
    ]
    assert tq.find_near_duplicates(items) == {3: 1, 5: 1}


def test_emoji_spam_does_not_make_texts_near_duplicates():
    items = [
        (1, "👍👍👍👍👍👍👍👍👍👍. Học monkey Junior rất dễ nhớ tiếng anh"),
        (2, "học rất là hữu ích cho học sinh 10 điểm 👍👍👍👍👍👍👍👍👍👍"),
    ]
    assert tq.find_near_duplicates(items) == {}


def test_enrich_quality_on_database_if_available():
    from common import connect
    from load_clean import enrich_quality

    try:
        conn = connect(connect_timeout=3)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Không kết nối được PostgreSQL: {type(exc).__name__}")
    try:
        has = conn.execute(
            "SELECT 1 FROM information_schema.columns WHERE table_schema='clean' AND table_name='review_text' "
            "AND column_name='quality_flag'"
        ).fetchone()
        if not has:
            pytest.skip("Chưa chạy migration 0008")
        conn.execute("UPDATE clean.review_text SET quality_flag = NULL WHERE review_key IN "
                     "(SELECT review_key FROM clean.review_text ORDER BY review_key DESC LIMIT 50)")
        stats = enrich_quality(conn)
        assert stats["enriched"] == 50
        assert enrich_quality(conn)["enriched"] == 0  # chạy lại không làm gì
    finally:
        conn.rollback()
        conn.close()
