import pytest
from fastapi.testclient import TestClient

from app.api import aspects
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _khong_phu_thuoc_mo_hinh_tren_may(monkeypatch, tmp_path):
    """Các ca ở đây kiểm bộ từ khóa dự phòng: máy có sẵn models/m2_absa cũng không được làm đổi kết quả."""
    monkeypatch.setattr(aspects, "_M2_MODEL_DIR", tmp_path / "khong_co_m2")
    aspects._load_phobert_scorer.cache_clear()
    yield
    aspects._load_phobert_scorer.cache_clear()


def test_aspects_api_returns_opposing_sentiments_for_two_aspects():
    response = client.post(
        "/api/v1/predict/aspects",
        json={"text": "Giảng viên dạy hay nhưng ứng dụng lag"},
    )

    assert response.status_code == 200
    aspects = {item["aspect_name"]: item for item in response.json()["aspects"]}
    assert aspects["Academic"]["sentiment_label"] == "tich_cuc"
    assert aspects["Technical"]["sentiment_label"] == "tieu_cuc"


def test_aspects_api_returns_empty_list_when_no_aspect_is_mentioned():
    response = client.post("/api/v1/predict/aspects", json={"text": "Chào mọi người"})

    assert response.status_code == 200
    assert response.json() == {"model": "keyword_baseline", "aspects": []}


def test_aspects_api_rejects_blank_input():
    assert client.post("/api/v1/predict/aspects", json={"text": "   "}).status_code == 422


def test_aspects_api_uses_mock_phobert_when_checkpoint_is_available(monkeypatch, tmp_path):
    checkpoint = tmp_path / "m2_absa"
    checkpoint.mkdir()
    (checkpoint / "m2_info.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(aspects, "_M2_MODEL_DIR", checkpoint)

    class MockScorer:
        def __init__(self, model_dir):
            assert model_dir == checkpoint

        def predict(self, texts):
            assert texts == ["Bài học hữu ích"]
            return [[{
                "aspect_name": "Academic",
                "sentiment_label": "tich_cuc",
                "sentiment_score": 0.8,
                "confidence": 0.9,
            }]]

    monkeypatch.setattr("app.services.aspects_m2.Scorer", MockScorer)
    aspects._load_phobert_scorer.cache_clear()
    try:
        response = client.post("/api/v1/predict/aspects", json={"text": "Bài học hữu ích"})
    finally:
        aspects._load_phobert_scorer.cache_clear()

    assert response.status_code == 200
    assert response.json()["model"] == "M2_phobert_absa"


def test_aspects_api_falls_back_when_checkpoint_is_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(aspects, "_M2_MODEL_DIR", tmp_path / "missing-m2")
    aspects._load_phobert_scorer.cache_clear()
    try:
        response = client.post("/api/v1/predict/aspects", json={"text": "Ứng dụng bị lỗi"})
    finally:
        aspects._load_phobert_scorer.cache_clear()

    assert response.status_code == 200
    assert response.json()["model"] == "keyword_baseline"
