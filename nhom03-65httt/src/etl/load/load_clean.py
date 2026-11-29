"""Bước 2: làm sạch văn bản từ raw.review_raw sang clean.review_text.

- Chuẩn hóa Unicode, gộp khoảng trắng, che email và số điện thoại (docs/dao_duc_phap_ly.md mục 3).
- Dòng không còn nội dung sau khi làm sạch bị loại (chỉ đếm, không lưu).
- Loại trùng theo (source, review_id); chạy lại không sinh dòng mới nếu không có dữ liệu thô mới.
- Làm sạch nâng cao (G5, G6, cần migration 0008): bỏ thẻ HTML; ghi bản chuẩn hóa cho mô hình (viết tắt, emoji),
  cờ chất lượng (quá ngắn, ký tự lặp, chỉ emoji), số câu, simhash và khóa bản gốc nếu gần trùng (enrich_quality).
Hàm không commit.
"""

from __future__ import annotations

import sys
from pathlib import Path

import psycopg

_ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ETL_DIR / "transform"))

from cleaning import clean_text, text_hash  # noqa: E402
from text_quality import (  # noqa: E402
    hamming,
    normalize_for_model,
    quality_flag,
    simhash64,
    split_sentences,
    word_count,
)

MIN_WORDS_NEAR_DUP = 6
MAX_HAMMING = 3


def _signed(value: int) -> int:
    return value - (1 << 64) if value >= 1 << 63 else value


def _unsigned(value: int) -> int:
    return value + (1 << 64) if value < 0 else value


def enrich_quality(conn: psycopg.Connection, batch: int = 5000) -> dict[str, int]:
    """Điền text_norm, quality_flag, sentence_count, simhash, near_dup_of cho dòng chưa có quality_flag.

    Lần đầu chạy là bù cho toàn bộ dữ liệu cũ; các vòng sau chỉ xử lý đánh giá mới. Bỏ qua nếu chưa có migration 0008.
    """
    stats = {"enriched": 0, "near_duplicates": 0, "low_quality": 0}
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM information_schema.columns WHERE table_schema = 'clean' "
            "AND table_name = 'review_text' AND column_name = 'quality_flag'"
        )
        if cur.fetchone() is None:
            return stats
        cur.execute("SELECT review_key, simhash FROM clean.review_text WHERE simhash IS NOT NULL ORDER BY review_key")
        buckets: dict[tuple[int, int], list[tuple[int, int]]] = {}
        root: dict[int, int] = {}

        def add(key: int, fp: int) -> None:
            for band in range(4):
                buckets.setdefault((band, fp >> (16 * band) & 0xFFFF), []).append((key, fp))

        for key, fp in cur.fetchall():
            add(key, _unsigned(fp))
        cur.execute("SELECT review_key, near_dup_of FROM clean.review_text WHERE near_dup_of IS NOT NULL")
        root.update(dict(cur.fetchall()))

        cur.execute("SELECT review_key, text FROM clean.review_text WHERE quality_flag IS NULL ORDER BY review_key")
        pending = cur.fetchall()
        updates = []
        for key, text in pending:
            flag = quality_flag(text)
            fp = None
            dup_of = None
            if word_count(text) >= MIN_WORDS_NEAR_DUP:
                fp = simhash64(text)
                candidates = {other for band in range(4)
                              for other, other_fp in buckets.get((band, fp >> (16 * band) & 0xFFFF), [])
                              if other != key and hamming(fp, other_fp) <= MAX_HAMMING}
                earlier = [c for c in candidates if c < key]
                if earlier:
                    first = min(earlier)
                    dup_of = root.get(first, first)
                    root[key] = dup_of
                add(key, fp)
            stats["near_duplicates"] += dup_of is not None
            stats["low_quality"] += flag != "ok"
            updates.append((normalize_for_model(text), flag, min(len(split_sentences(text)), 32767),
                            None if fp is None else _signed(fp), dup_of, key))
        for start in range(0, len(updates), batch):
            cur.executemany(
                "UPDATE clean.review_text SET text_norm = %s, quality_flag = %s, sentence_count = %s, simhash = %s, "
                "near_dup_of = %s WHERE review_key = %s",
                updates[start:start + batch],
            )
        stats["enriched"] = len(updates)
    return stats


def load_clean(conn: psycopg.Connection) -> dict[str, int]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT r.source, r.review_id, r.text, r.lang_guess
            FROM raw.review_raw r
            LEFT JOIN clean.review_text c ON c.source = r.source AND c.review_id = r.review_id
            WHERE c.review_key IS NULL AND r.source IS NOT NULL AND r.review_id IS NOT NULL
            """
        )
        pending = cur.fetchall()

        to_insert = []
        dropped_empty = 0
        for source, review_id, text, lang_guess in pending:
            cleaned = clean_text(text)
            if not cleaned:
                dropped_empty += 1
                continue
            to_insert.append((review_id, source, cleaned, lang_guess, text_hash(cleaned)))

        if to_insert:
            cur.executemany(
                """
                INSERT INTO clean.review_text (review_id, source, text, lang_guess, text_hash)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (source, review_id) DO NOTHING
                """,
                to_insert,
            )
    quality = enrich_quality(conn)
    return {"pending": len(pending), "inserted": len(to_insert), "dropped_empty": dropped_empty, **quality}
