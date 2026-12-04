"""Score clean reviews by aspect and write results to ``dw.fact_review_aspect``."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import psycopg

_ROOT = Path(__file__).resolve().parents[3]
_ETL_DIR = _ROOT / "src" / "etl"
sys.path.insert(0, str(_ROOT / "src"))
sys.path.insert(0, str(_ROOT / "src" / "backend"))
sys.path.insert(0, str(_ETL_DIR))

from app.services.aspects_baseline import predict_aspects as keyword_baseline  # noqa: E402
from common import connect  # noqa: E402

Scorer = Callable[[str], list[dict[str, Any]]]
Progress = Callable[[int, int], None]
ASPECT_NAMES = {"technical", "academic", "customer service", "pricing", "other"}
SENTIMENT_LABELS = {"tich_cuc", "trung_tinh", "tieu_cuc"}


def load_scorer(spec: str | None) -> Scorer:
    if not spec:
        return keyword_baseline
    module_name, separator, function_name = spec.partition(":")
    if not separator or not module_name or not function_name:
        raise ValueError("Scorer phải có dạng package.module:function.")
    function = getattr(importlib.import_module(module_name), function_name)
    if not callable(function):
        raise TypeError(f"{spec} không trỏ tới một hàm có thể gọi.")
    return function


def _validate_predictions(predictions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    clean: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in predictions:
        try:
            name = str(item["aspect_name"])
            label = str(item["sentiment_label"])
            score = float(item["sentiment_score"])
            confidence = float(item["confidence"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Scorer cần trả aspect_name, sentiment_label, sentiment_score, confidence.") from exc
        normalized_name = name.casefold()
        if normalized_name not in ASPECT_NAMES:
            raise ValueError(f"aspect_name không hợp lệ: {name!r}")
        if normalized_name in seen:
            raise ValueError(f"Scorer trả lặp khía cạnh: {name!r}")
        if label not in SENTIMENT_LABELS:
            raise ValueError(f"sentiment_label không hợp lệ: {label!r}")
        if not -1 <= score <= 1 or not 0 <= confidence <= 1:
            raise ValueError("sentiment_score phải trong [-1, 1], confidence trong [0, 1].")
        seen.add(normalized_name)
        clean.append(
            {
                "aspect_name": name,
                "sentiment_label": label,
                "sentiment_score": score,
                "confidence": confidence,
            }
        )
    return clean


def _load_reviews(cur: Any, limit: int | None = None, after_key: int | None = None) -> list[tuple[Any, ...]]:
    if limit is not None and limit < 1:
        raise ValueError("limit phải lớn hơn 0.")
    params: list[int] = []
    newer = ""
    if after_key is not None:
        newer = " AND c.review_key > %s"
        params.append(after_key)
    query = f"""
        SELECT c.review_key, c.text, f.time_key, f.platform_key
        FROM clean.review_text c
        JOIN dw.fact_review f USING (review_key)
        WHERE c.text IS NOT NULL AND btrim(c.text) <> ''{newer}
        ORDER BY c.review_key
    """
    if limit is not None:
        query += " LIMIT %s"
        params.append(limit)
    if params:
        cur.execute(query, tuple(params))
    else:
        cur.execute(query)
    return cur.fetchall()


def _predict_batch(scorer: Scorer, texts: list[str], batch_size: int) -> list[list[dict[str, Any]]]:
    if batch_size < 1:
        raise ValueError("batch_size phải lớn hơn 0.")
    predict_many = getattr(scorer, "predict_many", None)
    if not callable(predict_many):
        return [scorer(text) for text in texts]

    predictions: list[list[dict[str, Any]]] = []
    for start in range(0, len(texts), batch_size):
        batch = predict_many(texts[start : start + batch_size])
        if len(batch) != min(batch_size, len(texts) - start):
            raise ValueError("Scorer theo lô phải trả đúng một kết quả cho mỗi đánh giá.")
        predictions.extend(batch)
    return predictions


def score_reviews(
    conn: psycopg.Connection,
    scorer: Scorer,
    *,
    model_name: str,
    model_version: str,
    trained_at: date | None = None,
    replace_existing: bool = False,
    limit: int | None = None,
    batch_size: int = 32,
    progress: Progress | None = None,
    after_key: int | None = None,
) -> dict[str, int]:
    if limit is not None and limit < 1:
        raise ValueError("limit phải lớn hơn 0.")
    if batch_size < 1:
        raise ValueError("batch_size phải lớn hơn 0.")
    stats = {"reviews_read": 0, "reviews_with_aspects": 0, "aspect_rows_written": 0}
    with conn.cursor() as cur:
        cur.execute("SELECT aspect_name, aspect_key FROM dw.dim_aspect")
        aspect_keys = {name.casefold(): key for name, key in cur.fetchall()}
        missing = {"technical", "academic", "customer service", "pricing"} - set(aspect_keys)
        if missing:
            raise RuntimeError("Thiếu khía cạnh trong dw.dim_aspect: " + ", ".join(sorted(missing)))

        cur.execute(
            """
            INSERT INTO dw.dim_model (model_name, model_version, trained_at)
            VALUES (%s, %s, %s)
            ON CONFLICT (model_name, model_version) DO UPDATE
                SET trained_at = coalesce(EXCLUDED.trained_at, dw.dim_model.trained_at)
            RETURNING model_key
            """,
            (model_name, model_version, trained_at),
        )
        model_key = cur.fetchone()[0]
        reviews = _load_reviews(cur, limit, after_key)
        stats["reviews_read"] = len(reviews)
        if reviews:
            stats["last_review_key"] = reviews[-1][0]

        for start in range(0, len(reviews), batch_size):
            review_batch = reviews[start : start + batch_size]
            predictions_by_review = _predict_batch(scorer, [row[1] for row in review_batch], batch_size)
            for (review_key, _, time_key, platform_key), predictions in zip(review_batch, predictions_by_review):
                predictions = _validate_predictions(predictions)
                if replace_existing:
                    cur.execute("DELETE FROM dw.fact_review_aspect WHERE review_key = %s", (review_key,))
                if predictions:
                    stats["reviews_with_aspects"] += 1
                for item in predictions:
                    aspect_key = aspect_keys[item["aspect_name"].casefold()]
                    cur.execute(
                        """
                        INSERT INTO dw.fact_review_aspect AS existing
                            (review_key, aspect_key, time_key, platform_key, model_key,
                             sentiment_label, sentiment_score, confidence)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (review_key, aspect_key) DO UPDATE SET
                            time_key = EXCLUDED.time_key,
                            platform_key = EXCLUDED.platform_key,
                            model_key = EXCLUDED.model_key,
                            sentiment_label = EXCLUDED.sentiment_label,
                            sentiment_score = EXCLUDED.sentiment_score,
                            confidence = EXCLUDED.confidence
                        WHERE existing.model_key = EXCLUDED.model_key
                        """,
                        (
                            review_key,
                            aspect_key,
                            time_key,
                            platform_key,
                            model_key,
                            item["sentiment_label"],
                            item["sentiment_score"],
                            item["confidence"],
                        ),
                    )
                    stats["aspect_rows_written"] += cur.rowcount
            if progress is not None:
                progress(start + len(review_batch), len(reviews))
    return stats


def read_watermark(path: Path, model: str) -> int:
    """review_key lớn nhất đã chấm xong theo tệp trạng thái; tệp thiếu hoặc hỏng thì coi như 0."""
    try:
        return int(json.loads(path.read_text(encoding="utf-8")).get(model, 0))
    except (OSError, ValueError, TypeError, AttributeError):
        return 0


def write_watermark(path: Path, model: str, review_key: int) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data[model] = review_key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def _scored_max_key(conn: psycopg.Connection, model_name: str, model_version: str) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT coalesce(max(a.review_key), 0)
            FROM dw.fact_review_aspect a JOIN dw.dim_model m USING (model_key)
            WHERE m.model_name = %s AND m.model_version = %s
            """,
            (model_name, model_version),
        )
        return int(cur.fetchone()[0])


def score_new_reviews(
    conn: psycopg.Connection,
    scorer: Scorer,
    *,
    model_name: str,
    model_version: str,
    state_path: Path,
    chunk_size: int = 2000,
    batch_size: int = 32,
    trained_at: date | None = None,
    progress: Progress | None = None,
) -> dict[str, int]:
    """Chỉ chấm đánh giá mới (D23). Gần nửa số đánh giá không nhắc khía cạnh nào nên không thể dựa vào việc
    "chưa có dòng khía cạnh"; mốc review_key đã chấm được lưu ở tệp trạng thái, thiếu tệp thì suy từ kho.
    Commit sau mỗi khối để lần chạy đầu (hàng chục nghìn đánh giá) bị ngắt vẫn giữ được phần đã làm."""
    if chunk_size < 1:
        raise ValueError("chunk_size phải lớn hơn 0.")
    key = f"{model_name}:{model_version}"
    watermark = max(read_watermark(state_path, key), _scored_max_key(conn, model_name, model_version))
    total = {"reviews_read": 0, "reviews_with_aspects": 0, "aspect_rows_written": 0}
    while True:
        stats = score_reviews(
            conn, scorer, model_name=model_name, model_version=model_version, trained_at=trained_at,
            limit=chunk_size, batch_size=batch_size, after_key=watermark,
        )
        if not stats["reviews_read"]:
            conn.commit()
            return total
        conn.commit()
        watermark = stats["last_review_key"]
        write_watermark(state_path, key, watermark)
        for name in total:
            total[name] += stats[name]
        if progress is not None:
            progress(total["reviews_read"], watermark)


def main() -> int:
    parser = argparse.ArgumentParser(description="Chấm cảm xúc theo khía cạnh vào dw.fact_review_aspect.")
    parser.add_argument("--scorer", help="Hàm M2 dạng package.module:function; mặc định dùng baseline từ khóa.")
    parser.add_argument("--model-name", default=None)
    parser.add_argument("--model-version", default="v1")
    parser.add_argument("--trained-at", type=date.fromisoformat, default=None)
    parser.add_argument("--limit", type=int, help="Chỉ chấm N đánh giá đầu tiên (dùng để chạy thử).")
    parser.add_argument("--batch-size", type=int, default=32, help="Số đánh giá mỗi lượt dự đoán M2.")
    parser.add_argument("--only-new", action="store_true",
                        help="Chỉ chấm đánh giá mới hơn mốc đã chấm, commit theo khối (dùng cho vòng chạy đêm).")
    parser.add_argument("--state-file", type=Path, default=_ROOT / "data" / "ml" / "m2_watermark.json")
    parser.add_argument(
        "--replace-existing",
        action="store_true",
        help="Xóa kết quả khía cạnh cũ của từng đánh giá trước khi ghi kết quả hiện tại.",
    )
    args = parser.parse_args()
    scorer = load_scorer(args.scorer)
    model_name = args.model_name or ("M2" if args.scorer else "TA3_keyword_baseline")

    def log_progress(done: int, total: int) -> None:
        print(f"Đã chấm và nạp {done}/{total} đánh giá.", flush=True)

    if args.only_new:
        if args.limit or args.replace_existing:
            parser.error("--only-new không dùng cùng --limit hoặc --replace-existing")
        with connect() as conn:
            stats = score_new_reviews(
                conn, scorer, model_name=model_name, model_version=args.model_version, trained_at=args.trained_at,
                state_path=args.state_file, batch_size=args.batch_size,
                progress=lambda done, key: print(f"Đã lưu {done} đánh giá mới (đến review_key {key}).", flush=True),
            )
        print(f"M2 mới: đọc {stats['reviews_read']} đánh giá, ghi {stats['aspect_rows_written']} dòng khía cạnh.")
        return 0

    with connect() as conn:
        stats = score_reviews(
            conn,
            scorer,
            model_name=model_name,
            model_version=args.model_version,
            trained_at=args.trained_at,
            replace_existing=args.replace_existing,
            limit=args.limit,
            batch_size=args.batch_size,
            progress=log_progress,
        )
    print(
        f"Đã đọc {stats['reviews_read']} đánh giá, có khía cạnh ở {stats['reviews_with_aspects']} đánh giá, "
        f"ghi {stats['aspect_rows_written']} dòng fact_review_aspect."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
