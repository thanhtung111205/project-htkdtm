"""Aspect sentiment API using the local PhoBERT M2 checkpoint when available."""

import os
import sys
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter

from app.schemas.aspects import AspectTextIn, AspectsOut
from app.services.aspects_baseline import predict_aspects as predict_keyword_baseline

# Chạy từ repo: .../nhom03-65httt/src/backend/app/api/aspects.py, gốc dự án là parents[4].
# Trong Docker tệp nằm ở /app/app/api/aspects.py (không đủ 4 cấp) và thư mục models gắn ở /app/models,
# nên không được truy cập parents[4] trực tiếp; đường dẫn mô hình đặt bằng biến M2_MODEL_DIR như M1_MODEL_DIR.
_PARENTS = Path(__file__).resolve().parents
_ROOT = _PARENTS[4] if len(_PARENTS) > 4 else _PARENTS[-1]
_SRC_ROOT = _ROOT / "src"
_M2_MODEL_DIR = Path(os.environ.get("M2_MODEL_DIR") or _ROOT / "models" / "m2_absa")
if _SRC_ROOT.is_dir() and str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

PHOBERT_MODEL_NAME = "M2_phobert_absa"
BASELINE_MODEL_NAME = "keyword_baseline"
router = APIRouter(prefix="/api/v1/predict", tags=["M2 - cảm xúc theo khía cạnh"])


@lru_cache(maxsize=1)
def _load_phobert_scorer():
    """Load the ignored local model once; clean installs keep the explicit baseline fallback."""
    if not (_M2_MODEL_DIR / "m2_info.json").is_file():
        return None
    try:
        from ml.aspects.m2_phobert_model import Scorer

        return Scorer(_M2_MODEL_DIR)
    except ModuleNotFoundError as exc:
        # Ảnh Docker chỉ chép thư mục app, không có gói ml (src/ml) nên cũng lùi về baseline thay vì lỗi 500.
        if exc.name and exc.name.split(".")[0] in {"torch", "transformers", "numpy", "ml", "phobert_model"}:
            return None
        raise


@router.post("/aspects", response_model=AspectsOut, summary="Dự đoán cảm xúc theo khía cạnh")
def predict_aspects_endpoint(payload: AspectTextIn) -> AspectsOut:
    """Use PhoBERT M2 when its checkpoint and runtime are installed; otherwise label the baseline clearly."""
    scorer = _load_phobert_scorer()
    if scorer is not None:
        return AspectsOut(model=PHOBERT_MODEL_NAME, aspects=scorer.predict([payload.text])[0])
    return AspectsOut(model=BASELINE_MODEL_NAME, aspects=predict_keyword_baseline(payload.text))
