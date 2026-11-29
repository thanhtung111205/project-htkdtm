"""Kiểm thử hàm nối M1 cho cảm xúc báo chí (TA4). Phần quy đổi không cần mô hình; phần chấm thật bỏ qua nếu thiếu."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import news_scorer as ns  # noqa: E402


def test_to_prediction_follows_ta4_contract():
    pred = ns.to_prediction([0.1, 0.2, 0.7])  # tieu_cuc, trung_tinh, tich_cuc
    assert pred == {"sentiment_score": 0.6, "sentiment_label": "tich_cuc", "confidence": 0.7}


def test_to_prediction_negative_and_neutral():
    assert ns.to_prediction([0.8, 0.15, 0.05])["sentiment_label"] == "tieu_cuc"
    neutral = ns.to_prediction([0.2, 0.6, 0.2])
    assert neutral["sentiment_label"] == "trung_tinh" and neutral["sentiment_score"] == 0.0


def test_bad_backend_is_rejected(monkeypatch):
    monkeypatch.setenv("TA4_M1_BACKEND", "khong_co")
    ns._predict_proba.cache_clear()
    with pytest.raises(ValueError):
        ns.score_title("ELSA Speak ra mắt tính năng mới")
    ns._predict_proba.cache_clear()


@pytest.mark.parametrize("backend", ["tfidf", "phobert"])
def test_real_model_output_is_valid(monkeypatch, backend):
    needed = ns.TFIDF_PATH.is_file() if backend == "tfidf" else ns.PHOBERT_DIR.is_dir()
    if not needed:
        pytest.skip(f"Máy không có mô hình {backend}")
    if backend == "phobert":
        pytest.importorskip("torch")
    monkeypatch.setenv("TA4_M1_BACKEND", backend)
    ns._predict_proba.cache_clear()
    try:
        pred = ns.score_title("Ứng dụng học tiếng Anh bị lỗi, người dùng phàn nàn")
    finally:
        ns._predict_proba.cache_clear()
    assert -1 <= pred["sentiment_score"] <= 1 and 0 <= pred["confidence"] <= 1
    assert pred["sentiment_label"] in ns.LABELS
