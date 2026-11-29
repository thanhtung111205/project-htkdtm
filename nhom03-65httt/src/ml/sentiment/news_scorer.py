"""Nối M1 vào script chấm cảm xúc báo chí của TA4 (src/ml/news/score_news.py).

score_news.py nhận một hàm chấm qua TA4_SCORER="package.module:function"; hàm nhận MỘT tiêu đề và trả
{"sentiment_score": [-1, 1], "sentiment_label": tieu_cuc|trung_tinh|tich_cuc, "confidence": [0, 1]}.
Không có TA4_SCORER thì script dùng bộ từ khóa thay tạm; tệp này cho phép chấm bằng M1 thật.

Cách chạy (từ thư mục nhom03-65httt, sau khi nhánh TA4 đã merge):

    TA4_SCORER=ml.sentiment.news_scorer:score_title TA4_MODEL_NAME=M1_phobert python src/ml/news/score_news.py

Quy đổi:
  - sentiment_label: lớp có xác suất cao nhất (giống cách chấm dw.fact_review_sentiment trong score_all.py)
  - confidence: xác suất của lớp đó
  - sentiment_score = P(tich_cuc) - P(tieu_cuc), luôn nằm trong [-1, 1]

Chọn mô hình bằng TA4_M1_BACKEND: phobert (mặc định, models/m1_phobert_sentiment) hoặc tfidf
(models/m1_tfidf_lr/model.joblib). Thiếu mô hình thì báo lỗi rõ, KHÔNG tự lùi về loại khác,
để tên mô hình ghi vào dim_model (TA4_MODEL_NAME) luôn đúng với mô hình đã chấm.

Lưu ý: M1 học trên đánh giá ứng dụng, còn đây là tiêu đề báo (văn phong khác, phần lớn trung tính).
Kết quả chỉ dùng cho phân tích khám phá.
"""

from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path
from typing import Callable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sentiment_common import LABELS, ROOT  # noqa: E402

PHOBERT_DIR = ROOT / "models" / "m1_phobert_sentiment"
TFIDF_PATH = ROOT / "models" / "m1_tfidf_lr" / "model.joblib"


def to_prediction(probs: Sequence[float]) -> dict:
    """Xác suất ba lớp (theo thứ tự LABELS) -> dict đúng định dạng score_news.py yêu cầu."""
    p = [float(x) for x in probs]
    best = max(range(len(LABELS)), key=lambda i: p[i])
    score = p[LABELS.index("tich_cuc")] - p[LABELS.index("tieu_cuc")]
    return {"sentiment_score": round(max(-1.0, min(1.0, score)), 4),
            "sentiment_label": LABELS[best],
            "confidence": round(max(0.0, min(1.0, p[best])), 4)}


@lru_cache(maxsize=1)
def _predict_proba() -> Callable[[list[str]], list[list[float]]]:
    """Nạp mô hình một lần cho cả lượt chạy (khoảng 122 tiêu đề)."""
    backend = os.environ.get("TA4_M1_BACKEND", "phobert").strip().lower()
    if backend == "phobert":
        if not PHOBERT_DIR.is_dir():
            raise RuntimeError(f"Không thấy mô hình PhoBERT ở {PHOBERT_DIR}")
        from phobert_model import Scorer

        scorer = Scorer(PHOBERT_DIR, threads=int(os.environ.get("TA4_M1_THREADS", "4")))
        return lambda texts: scorer.predict_proba(texts).tolist()
    if backend == "tfidf":
        if not TFIDF_PATH.is_file():
            raise RuntimeError(f"Không thấy mô hình TF-IDF ở {TFIDF_PATH}")
        import joblib

        model = joblib.load(TFIDF_PATH)["model"]
        order = [list(model.classes_).index(i) for i in range(len(LABELS))]
        return lambda texts: [[float(row[j]) for j in order] for row in model.predict_proba(texts)]
    raise ValueError(f"TA4_M1_BACKEND không hợp lệ: {backend!r} (phobert hoặc tfidf)")


def score_title(title: str) -> dict:
    """Hàm truyền cho TA4_SCORER: chấm một tiêu đề bằng M1."""
    return to_prediction(_predict_proba()([title or ""])[0])
