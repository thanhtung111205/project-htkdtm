"""Kiểm tra chất lượng dữ liệu trên raw, clean, dw và ghi kết quả vào dw.data_quality_log.

Sáu loại kiểm tra gốc: trung_khoa, thieu_van_ban, sao_ngoai_mien, ngay_ngoai_mien, mo_coi_khoa_ngoai, trung_noi_dung.
Mỗi loại ghi một dòng cho mỗi lớp được kiểm (details bắt đầu bằng [raw], [clean] hoặc [dw]).

Bốn loại thêm ở D25 (cần migration 0012; DB chưa áp thì bỏ qua, không lỗi):
- ty_le_tieng_viet: theo từng nguồn; rows_checked là số đánh giá, rows_failed là số đánh giá tiếng Việt (phép đo, không phải lỗi).
- thieu_truong: thiếu ngày đăng, thiếu số sao (chỉ nguồn kho ứng dụng), thiếu nền tảng trong raw.review_raw.
- nguon_tra_0: theo từng nguồn, số tệp CSV của collector có 0 dòng trong vòng chạy (cần csv_rows do run_pipeline truyền vào).
- phan_bo_sao: theo từng nguồn, phân bố số sao của kỳ mới nhất so với kỳ trước; lệch (khoảng cách biến thiên tổng) quá
  RATING_SHIFT_THRESHOLD thì ghi lỗi.
Mỗi lần chạy ghi một đợt dòng mới (cùng run_id) nên chạy lại được. --dry-run: tính rồi hoàn tác, không ghi.

Cách chạy (từ thư mục nhom03-65httt, mật khẩu lấy từ .env hoặc biến môi trường):
    python src/etl/quality/check_quality.py [--dry-run] [--source TEN_NGUON] [--run-id MA]
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

import psycopg

_ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ETL_DIR))

from common import canonical_source, connect  # noqa: E402

MIN_DATE = "2011-01-01"  # trước ngày này là ngoài miền (dữ liệu thật bắt đầu 10/2011)
TODAY_VN = "(now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date"
# %(src)s rỗng = kiểm toàn bộ nguồn; có giá trị = chỉ kiểm nguồn đó.
RAW_SRC = "(%(src)s::text IS NULL OR r.source = %(src)s)"
CLEAN_SRC = "(%(src)s::text IS NULL OR c.source = %(src)s)"
DW_SRC = "(%(src)s::text IS NULL OR s.source_name = %(src)s)"

# Ngưỡng phan_bo_sao là lựa chọn của nhóm (chưa có trong đề cương): phân bố sao của kỳ mới nhất lệch khỏi kỳ trước quá 0,15
# (khoảng cách biến thiên tổng, nghĩa là cần chuyển hơn 15 phần trăm số đánh giá sang mức sao khác để hai kỳ giống nhau)
# thì ghi lỗi. Mỗi kỳ cần ít nhất RATING_SHIFT_MIN_REVIEWS đánh giá có sao (cùng ngưỡng 30 đánh giá của M3 và đề cương).
RATING_SHIFT_THRESHOLD = 0.15
RATING_SHIFT_MIN_REVIEWS = 30
# Loại chỉ để đo, rows_failed không phải số lỗi: không đưa vào tổng "dòng lỗi" của vòng chạy.
INFO_CHECK_TYPES = frozenset({"ty_le_tieng_viet"})
EXTRA_CHECK_TYPES = ("ty_le_tieng_viet", "thieu_truong", "nguon_tra_0", "phan_bo_sao")
# Tiền tố tên tệp CSV của collector và nguồn tương ứng trong dw.dim_source
CSV_SOURCE_PREFIXES = {"google_play": "google_play", "app_store": "app_store_vn", "youtube": "youtube"}

# fact_review nối nguồn và văn bản (LEFT JOIN để thấy cả dòng mồ côi)
DW_FROM = """
    FROM dw.fact_review f
    JOIN dw.dim_source s ON s.source_key = f.source_key
    JOIN dw.dim_time t ON t.time_key = f.time_key
"""


@dataclass(frozen=True)
class Check:
    check_type: str
    layer: str
    description: str
    total_sql: str   # đếm số dòng được kiểm
    failed_sql: str  # đếm số dòng lỗi


CHECKS: list[Check] = [
    Check(
        "trung_khoa", "raw", "dòng thô trùng khóa (source, review_id); đếm số dòng thừa ngoài dòng đầu",
        f"SELECT count(*) FROM raw.review_raw r WHERE r.source IS NOT NULL AND r.review_id IS NOT NULL AND {RAW_SRC}",
        f"""SELECT coalesce(sum(n - 1), 0) FROM (
                SELECT count(*) AS n FROM raw.review_raw r
                WHERE r.source IS NOT NULL AND r.review_id IS NOT NULL AND {RAW_SRC}
                GROUP BY r.source, r.review_id HAVING count(*) > 1) d""",
    ),
    Check(
        "thieu_van_ban", "raw", "đánh giá thô không có văn bản (rỗng hoặc chỉ khoảng trắng)",
        f"SELECT count(*) FROM raw.review_raw r WHERE {RAW_SRC}",
        f"SELECT count(*) FROM raw.review_raw r WHERE {RAW_SRC} AND (r.text IS NULL OR btrim(r.text) = '')",
    ),
    Check(
        "thieu_van_ban", "clean", "văn bản đã làm sạch bị rỗng",
        f"SELECT count(*) FROM clean.review_text c WHERE {CLEAN_SRC}",
        f"SELECT count(*) FROM clean.review_text c WHERE {CLEAN_SRC} AND (c.text IS NULL OR btrim(c.text) = '')",
    ),
    Check(
        "sao_ngoai_mien", "raw", "số sao thô ngoài 1 đến 5 (rỗng không tính là lỗi)",
        f"SELECT count(*) FROM raw.review_raw r WHERE r.rating IS NOT NULL AND {RAW_SRC}",
        f"SELECT count(*) FROM raw.review_raw r WHERE r.rating IS NOT NULL AND r.rating NOT BETWEEN 1 AND 5 AND {RAW_SRC}",
    ),
    Check(
        "sao_ngoai_mien", "dw", "số sao trong fact_review ngoài 1 đến 5",
        f"SELECT count(*) {DW_FROM} WHERE f.rating IS NOT NULL AND {DW_SRC}",
        f"SELECT count(*) {DW_FROM} WHERE f.rating IS NOT NULL AND f.rating NOT BETWEEN 1 AND 5 AND {DW_SRC}",
    ),
    Check(
        "ngay_ngoai_mien", "raw", f"ngày đăng thô sau hôm nay hoặc trước {MIN_DATE}",
        f"SELECT count(*) FROM raw.review_raw r WHERE r.created_at IS NOT NULL AND {RAW_SRC}",
        f"""SELECT count(*) FROM raw.review_raw r
            WHERE r.created_at IS NOT NULL AND {RAW_SRC}
              AND ((r.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date > {TODAY_VN}
                   OR (r.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date < DATE '{MIN_DATE}')""",
    ),
    Check(
        "ngay_ngoai_mien", "dw", f"ngày của fact_review sau hôm nay hoặc trước {MIN_DATE}",
        f"SELECT count(*) {DW_FROM} WHERE {DW_SRC}",
        f"""SELECT count(*) {DW_FROM}
            WHERE {DW_SRC} AND (t.full_date > {TODAY_VN} OR t.full_date < DATE '{MIN_DATE}')""",
    ),
    Check(
        "mo_coi_khoa_ngoai", "dw", "fact_review trỏ tới clean.review_text không còn",
        f"SELECT count(*) FROM dw.fact_review f JOIN dw.dim_source s ON s.source_key = f.source_key WHERE {DW_SRC}",
        f"""SELECT count(*) FROM dw.fact_review f
            JOIN dw.dim_source s ON s.source_key = f.source_key
            LEFT JOIN clean.review_text c ON c.review_key = f.review_key
            WHERE c.review_key IS NULL AND {DW_SRC}""",
    ),
    Check(
        "trung_noi_dung", "dw", "đánh giá trùng nội dung (cùng text_hash) trong cùng nền tảng; đếm số dòng thừa",
        f"""SELECT count(*) FROM dw.fact_review f
            JOIN dw.dim_source s ON s.source_key = f.source_key
            JOIN clean.review_text c ON c.review_key = f.review_key
            WHERE c.text_hash IS NOT NULL AND {DW_SRC}""",
        f"""SELECT coalesce(sum(n - 1), 0) FROM (
                SELECT count(*) AS n FROM dw.fact_review f
                JOIN dw.dim_source s ON s.source_key = f.source_key
                JOIN clean.review_text c ON c.review_key = f.review_key
                WHERE c.text_hash IS NOT NULL AND {DW_SRC}
                GROUP BY f.platform_key, c.text_hash HAVING count(*) > 1) d""",
    ),
]


# Ba kiểm tra thiếu trường (thieu_truong) trên dữ liệu thô; chạy cùng bốn loại mới sau khi có migration 0012.
EXTRA_CHECKS: list[Check] = [
    Check(
        "thieu_truong", "raw", "đánh giá thô thiếu ngày đăng (created_at rỗng)",
        f"SELECT count(*) FROM raw.review_raw r WHERE {RAW_SRC}",
        f"SELECT count(*) FROM raw.review_raw r WHERE {RAW_SRC} AND r.created_at IS NULL",
    ),
    Check(
        "thieu_truong", "raw", "đánh giá thô thiếu số sao ở nguồn kho ứng dụng (YouTube vốn không có sao nên không tính)",
        f"""SELECT count(*) FROM raw.review_raw r JOIN dw.dim_source s ON s.source_name = r.source
            WHERE s.source_type = 'kho_ung_dung' AND {RAW_SRC}""",
        f"""SELECT count(*) FROM raw.review_raw r JOIN dw.dim_source s ON s.source_name = r.source
            WHERE s.source_type = 'kho_ung_dung' AND r.rating IS NULL AND {RAW_SRC}""",
    ),
    Check(
        "thieu_truong", "raw", "đánh giá thô thiếu nền tảng (product rỗng)",
        f"SELECT count(*) FROM raw.review_raw r WHERE {RAW_SRC}",
        f"SELECT count(*) FROM raw.review_raw r WHERE {RAW_SRC} AND (r.product IS NULL OR btrim(r.product) = '')",
    ),
]


def rating_shift_entries(
    rows: list[tuple[str, date, int, int]],
    threshold: float = RATING_SHIFT_THRESHOLD,
    min_reviews: int = RATING_SHIFT_MIN_REVIEWS,
) -> list[dict]:
    """phan_bo_sao: rows là (nguồn, tháng, số sao, số đánh giá). Với mỗi nguồn lấy hai tháng mới nhất có từ min_reviews
    đánh giá có sao, tính khoảng cách biến thiên tổng giữa hai phân bố sao (0 đến 1). rows_checked là số đánh giá của
    tháng mới nhất; rows_failed là số đánh giá phải chuyển mức sao để hai phân bố giống nhau (làm tròn) nếu vượt ngưỡng, ngược lại 0.
    Hàm thuần, không cần CSDL. Nguồn không đủ hai tháng thì không có dòng."""
    by_source: dict[str, dict[date, dict[int, int]]] = defaultdict(lambda: defaultdict(dict))
    for source, month, stars, n in rows:
        by_source[source][month][stars] = n
    out = []
    for source in sorted(by_source):
        months = sorted(m for m, dist in by_source[source].items() if sum(dist.values()) >= min_reviews)
        if len(months) < 2:
            continue
        prev, cur = months[-2], months[-1]
        n_prev, n_cur = sum(by_source[source][prev].values()), sum(by_source[source][cur].values())
        # làm tròn 9 chữ số để sai số số thực không làm khoảng cách đúng bằng ngưỡng bị coi là vượt
        tvd = round(0.5 * sum(abs(by_source[source][cur].get(k, 0) / n_cur - by_source[source][prev].get(k, 0) / n_prev)
                              for k in range(1, 6)), 9)
        over = tvd > threshold
        out.append({
            "source_name": source, "layer": "dw", "rows_checked": n_cur, "rows_failed": round(tvd * n_cur) if over else 0,
            "details": (f"[dw] phân bố số sao tháng {cur:%Y-%m} so với tháng {prev:%Y-%m}: khoảng cách biến thiên tổng "
                        f"{tvd:.3f}, ngưỡng {threshold:g} ({'vượt' if over else 'không vượt'})"),
        })
    return out


def zero_source_entries(csv_rows: dict[str, int] | None, source: str | None = None) -> list[dict]:
    """nguon_tra_0: csv_rows là {tên tệp CSV: số dòng} của vòng chạy (run_pipeline). Mỗi nguồn một dòng: rows_checked là
    số tệp của nguồn đó, rows_failed là số tệp có 0 dòng (collector thoát bình thường nhưng nguồn trả rỗng). Hàm thuần."""
    if not csv_rows:
        return []
    files: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for name, n in csv_rows.items():
        for prefix, source_name in CSV_SOURCE_PREFIXES.items():
            if name.startswith(prefix + "_"):
                files[canonical_source(source_name)].append((name, n))
                break
    out = []
    for source_name in sorted(files):
        if source is not None and source_name != source:
            continue
        empty = sorted(name for name, n in files[source_name] if n == 0)
        out.append({
            "source_name": source_name, "layer": "collect", "rows_checked": len(files[source_name]), "rows_failed": len(empty),
            "details": "[collect] tệp CSV của collector có 0 dòng trong vòng chạy: " + (", ".join(empty) or "không có"),
        })
    return out


def supports_extra_types(cur: psycopg.Cursor) -> bool:
    """CSDL đã áp migration 0012 (ràng buộc check_type cho phép bốn loại mới) chưa."""
    cur.execute(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conrelid = 'dw.data_quality_log'::regclass AND conname = 'data_quality_log_check_type_check'"
    )
    row = cur.fetchone()
    return bool(row) and "phan_bo_sao" in row[0]


def _extra_entries(cur: psycopg.Cursor, params: dict, csv_rows: dict[str, int] | None) -> list[dict]:
    """Các dòng của bốn loại mới (chưa ghi), tính bằng SQL chỉ đọc."""
    entries: list[dict] = []
    for check in EXTRA_CHECKS:
        cur.execute(check.total_sql, params)
        checked = int(cur.fetchone()[0])
        cur.execute(check.failed_sql, params)
        entries.append({"check_type": check.check_type, "source_name": params["src"] or "all", "layer": check.layer,
                        "rows_checked": checked, "rows_failed": int(cur.fetchone()[0]),
                        "details": f"[{check.layer}] {check.description}"})
    cur.execute(
        f"""SELECT c.source, count(*), count(*) FILTER (WHERE c.lang_guess = 'vi')
            FROM clean.review_text c WHERE {CLEAN_SRC} GROUP BY c.source ORDER BY c.source""", params)
    for name, total, vi in cur.fetchall():
        entries.append({"check_type": "ty_le_tieng_viet", "source_name": name, "layer": "clean",
                        "rows_checked": int(total), "rows_failed": int(vi),
                        "details": "[clean] tỷ lệ tiếng Việt (lang_guess = vi): rows_failed là số đánh giá tiếng Việt, "
                                   "rows_checked là tổng đánh giá của nguồn"})
    entries += [dict(e, check_type="nguon_tra_0") for e in zero_source_entries(csv_rows, params["src"])]
    cur.execute(
        f"""SELECT s.source_name, date_trunc('month', t.full_date)::date, f.rating, count(*)
            {DW_FROM} WHERE f.rating IS NOT NULL AND {DW_SRC} GROUP BY 1, 2, 3""", params)
    entries += [dict(e, check_type="phan_bo_sao") for e in rating_shift_entries(cur.fetchall())]
    return entries


def run_checks(
    conn: psycopg.Connection,
    source: str | None = None,
    run_id: str | None = None,
    dry_run: bool = False,
    csv_rows: dict[str, int] | None = None,
) -> list[dict]:
    """Chạy toàn bộ kiểm tra, ghi vào dw.data_quality_log và trả về kết quả. Hàm không commit.

    dry_run: vẫn tính và ghi trong một giao dịch con rồi hoàn tác giao dịch con đó.
    csv_rows: {tên tệp CSV: số dòng} của vòng chạy, để ghi nguon_tra_0; không truyền thì bỏ loại này.
    Bốn loại mới chỉ chạy khi CSDL đã áp migration 0012.
    """
    run_id = run_id or "quality-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    source_name = source or "all"
    params = {"src": source}
    results: list[dict] = []
    with conn.transaction(force_rollback=dry_run):
        with conn.cursor() as cur:
            entries: list[dict] = []
            for check in CHECKS:
                cur.execute(check.total_sql, params)
                checked = int(cur.fetchone()[0])
                cur.execute(check.failed_sql, params)
                entries.append({"check_type": check.check_type, "source_name": source_name, "layer": check.layer,
                                "rows_checked": checked, "rows_failed": int(cur.fetchone()[0]),
                                "details": f"[{check.layer}] {check.description}"})
            if supports_extra_types(cur):
                entries += _extra_entries(cur, params, csv_rows)
            for e in entries:
                cur.execute(
                    """
                    INSERT INTO dw.data_quality_log
                        (run_id, source_name, check_type, rows_checked, rows_failed, details)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (run_id, e["source_name"], e["check_type"], e["rows_checked"], e["rows_failed"], e["details"]),
                )
                results.append({"run_id": run_id, **e})
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kiểm tra chất lượng dữ liệu và ghi dw.data_quality_log")
    parser.add_argument("--dry-run", action="store_true", help="tính và in kết quả rồi hoàn tác, không ghi")
    parser.add_argument("--source", help="chỉ kiểm một nguồn (ví dụ google_play); mặc định kiểm tất cả")
    parser.add_argument("--run-id", help="mã đợt kiểm tra; mặc định quality-<thời điểm UTC>")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định không in được tiếng Việt

    with connect() as conn:
        results = run_checks(conn, source=args.source, run_id=args.run_id, dry_run=args.dry_run)
        if args.dry_run:
            conn.rollback()
        else:
            conn.commit()

    print(f"run_id={results[0]['run_id']} nguồn={results[0]['source_name']} {'(dry-run, đã hoàn tác)' if args.dry_run else '(đã ghi)'}")
    for r in results:
        print(f"  {r['check_type']:<18} [{r['layer']:<7}] {r['source_name']:<13} kiểm={r['rows_checked']:>8} "
              f"{'số đo' if r['check_type'] in INFO_CHECK_TYPES else 'lỗi'}={r['rows_failed']:>8}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
