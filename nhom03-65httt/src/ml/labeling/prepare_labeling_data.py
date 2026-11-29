"""Chuẩn bị dữ liệu cho bước gán nhãn bằng LLM (HA1): mẫu huấn luyện và văn bản tập vàng.

Tạo hai tệp CSV NGOÀI Git (mặc định data/raw/labeling/):
  1. training_sample_4000.csv: khoảng 4.000 đánh giá tiếng Việt, chọn PHÂN TẦNG theo số sao (đánh giá 5 sao áp đảo
     nếu lấy ngẫu nhiên nên thiếu ví dụ trung tính và tiêu cực), chia đều qua các nền tảng trong mỗi tầng, hạt ngẫu nhiên
     cố định nên chạy lại cho cùng kết quả. ĐÃ LOẠI mọi đánh giá thuộc tập vàng (kể cả văn bản trùng với tập vàng).
     Cột: item_id, source, review_id, platform, rating, text (văn bản lấy từ clean.review_text, đã che số điện thoại, email).
  2. gold_texts_1200.csv: văn bản của tập vàng để LLM gán nhãn CHỈ nhằm đo độ khớp với nhãn người (Cohen's kappa).
     Cột: item_id, text. Không có số sao, không có nhãn người. KHÔNG dùng để huấn luyện.

Ví dụ (chạy từ thư mục gốc nhom03-65httt, cần PostgreSQL đã nạp dữ liệu và `pip install openpyxl`):
    python src/ml/labeling/prepare_labeling_data.py --gold-xlsx "D:/Download_D/BoGanNhan_EduVision_1200_v2.xlsx"
    python src/ml/labeling/prepare_labeling_data.py --gold-xlsx <tep> --dry-run     # chỉ in kế hoạch, không ghi tệp

Tệp kết quả chứa nội dung đánh giá thật: chia sẻ qua kênh riêng của nhóm, KHÔNG đưa lên Git.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]          # thư mục nhom03-65httt
sys.path.insert(0, str(ROOT / "src" / "etl"))
sys.path.insert(0, str(ROOT / "src" / "etl" / "transform"))

from cleaning import text_hash  # noqa: E402
from common import canonical_source, connect  # noqa: E402

DEFAULT_OUT = ROOT / "data" / "raw" / "labeling"
DEFAULT_SEED = 20261125
MIN_WORDS = 3
# Số mẫu theo tầng số sao ("none" là bình luận YouTube không có sao). Tổng 4.000.
STRATA: dict[str, int] = {"1": 700, "2": 500, "3": 700, "4": 700, "5": 900, "none": 500}
MASTER_SHEET = "Khoa_Master"


# ------------------------------------------------------------------ tập vàng
def read_gold_master(xlsx_path: Path) -> list[dict[str, str]]:
    """Đọc sheet Khoa_Master của tệp gán nhãn: item_id, product, source, rating, review_id (mỗi mẫu vàng một dòng)."""
    from openpyxl import load_workbook

    workbook = load_workbook(xlsx_path, read_only=True, data_only=True)
    if MASTER_SHEET not in workbook.sheetnames:
        raise ValueError(f"Tệp {xlsx_path.name} không có sheet {MASTER_SHEET}")
    rows = workbook[MASTER_SHEET].iter_rows(values_only=True)
    header = [str(c).strip() if c is not None else "" for c in next(rows)]
    needed = ["item_id", "product", "source", "review_id"]
    missing = [c for c in needed if c not in header]
    if missing:
        raise ValueError(f"Sheet {MASTER_SHEET} thiếu cột: {', '.join(missing)}")
    index = {name: header.index(name) for name in needed}
    result = []
    for row in rows:
        if not row or row[index["item_id"]] in (None, ""):
            continue
        result.append({name: str(row[pos]).strip() for name, pos in index.items()})
    workbook.close()
    return result


# ------------------------------------------------------------------ chọn mẫu
def allocate(total: int, capacity: dict[str, int]) -> dict[str, int]:
    """Chia `total` mẫu đều cho các nhóm, không vượt sức chứa; phần thiếu ở nhóm nhỏ dồn sang nhóm còn chỗ."""
    share = {name: 0 for name in capacity}
    remaining = total
    open_groups = sorted(name for name, cap in capacity.items() if cap > 0)
    while remaining > 0 and open_groups:
        base, extra = divmod(remaining, len(open_groups))
        gave = 0
        still_open = []
        for position, name in enumerate(open_groups):
            want = base + (1 if position < extra else 0)
            take = min(want, capacity[name] - share[name])
            share[name] += take
            gave += take
            if share[name] < capacity[name]:
                still_open.append(name)
        if gave == 0:
            break
        remaining -= gave
        open_groups = still_open
    return share


def stratum_of(rating: Any) -> str:
    return "none" if rating in (None, "") else str(int(rating))


def prepare_candidates(rows: list[dict[str, Any]], gold_keys: set[tuple[str, str]],
                       gold_hashes: set[str]) -> list[dict[str, Any]]:
    """Giữ đánh giá đủ dài, không thuộc tập vàng, không trùng văn bản với tập vàng, mỗi văn bản chỉ một lần."""
    seen: set[str] = set()
    result = []
    for row in sorted(rows, key=lambda r: (r["source"], r["review_id"])):
        text = (row["text"] or "").strip()
        digest = text_hash(text)
        if len(text.split()) < MIN_WORDS:
            continue
        if (row["source"], row["review_id"]) in gold_keys or digest in gold_hashes or digest in seen:
            continue
        seen.add(digest)
        result.append({**row, "text": text, "text_hash": digest})
    return result


def stratified_sample(candidates: list[dict[str, Any]], strata: dict[str, int], seed: int) -> tuple[list[dict[str, Any]], dict[str, dict[str, int]]]:
    """Chọn theo tầng số sao, chia đều qua các nền tảng trong tầng. Trả về (mẫu, thiếu hụt theo tầng)."""
    rng = random.Random(seed)
    by_stratum: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for row in candidates:                                  # candidates đã sắp xếp cố định nên kết quả không phụ thuộc thứ tự CSDL
        by_stratum[stratum_of(row["rating"])][row["platform"]].append(row)

    chosen: list[dict[str, Any]] = []
    shortfall: dict[str, dict[str, int]] = {}
    for name, quota in strata.items():
        platforms = by_stratum.get(name, {})
        capacity = {p: len(items) for p, items in platforms.items()}
        share = allocate(quota, capacity)
        got = 0
        for platform in sorted(platforms):
            picked = rng.sample(platforms[platform], share[platform])
            chosen += picked
            got += len(picked)
        if got < quota:
            shortfall[name] = {"muc_tieu": quota, "lay_duoc": got}
    rng.shuffle(chosen)
    for number, row in enumerate(chosen, start=1):
        row["item_id"] = f"T{number:05d}"
    return chosen, shortfall


# ------------------------------------------------------------------ CSDL
def fetch_candidates(conn) -> list[dict[str, Any]]:
    """Đánh giá tiếng Việt trong kho (văn bản đã che thông tin cá nhân ở clean.review_text)."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.source, c.review_id, p.platform_name, f.rating, c.text
            FROM clean.review_text c
            JOIN dw.fact_review f USING (review_key)
            JOIN dw.dim_platform p USING (platform_key)
            WHERE c.lang_guess = 'vi' AND c.text IS NOT NULL
            """
        )
        return [{"source": s, "review_id": r, "platform": p, "rating": rt, "text": t} for s, r, p, rt, t in cur.fetchall()]


def fetch_gold_texts(conn, gold: list[dict[str, str]]) -> list[dict[str, str]]:
    keys = [(canonical_source(g["source"]), g["review_id"]) for g in gold]
    with conn.cursor() as cur:
        cur.execute("SELECT source, review_id, text FROM clean.review_text")
        texts = {(s, r): t for s, r, t in cur.fetchall()}
    missing = [g["item_id"] for g, key in zip(gold, keys) if key not in texts]
    if missing:
        raise ValueError(f"{len(missing)} mẫu vàng không có trong kho (ví dụ {missing[:3]}); nạp dữ liệu trước")
    return [{"item_id": g["item_id"], "text": texts[key]} for g, key in zip(gold, keys)]


def write_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chuẩn bị dữ liệu gán nhãn LLM (HA1)")
    parser.add_argument("--gold-xlsx", type=Path, required=True, help="Tệp BoGanNhan_EduVision_*.xlsx (sheet Khoa_Master)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help=f"Thư mục lưu CSV (mặc định {DEFAULT_OUT})")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Hạt ngẫu nhiên (cố định để tái tạo)")
    parser.add_argument("--env-file", type=Path, default=None, help="Tệp .env chứa POSTGRES_*")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ in kế hoạch, không ghi tệp")
    args = parser.parse_args(argv)

    gold = read_gold_master(args.gold_xlsx)
    gold_keys = {(canonical_source(g["source"]), g["review_id"]) for g in gold}
    with connect(args.env_file) as conn:
        gold_texts = fetch_gold_texts(conn, gold)
        candidates_raw = fetch_candidates(conn)
    gold_hashes = {text_hash(g["text"]) for g in gold_texts}
    candidates = prepare_candidates(candidates_raw, gold_keys, gold_hashes)
    sample, shortfall = stratified_sample(candidates, STRATA, args.seed)

    overlap = [r for r in sample if (r["source"], r["review_id"]) in gold_keys or r["text_hash"] in gold_hashes]
    assert not overlap, "Mẫu huấn luyện còn lẫn tập vàng"
    summary = {
        "tap_vang": len(gold_texts), "ung_vien_tieng_viet": len(candidates_raw), "ung_vien_hop_le": len(candidates),
        "mau_huan_luyen": len(sample), "thieu_hut_theo_tang": shortfall,
        "theo_so_sao": dict(sorted(Counter(stratum_of(r["rating"]) for r in sample).items())),
        "theo_nen_tang": dict(sorted(Counter(r["platform"] for r in sample).items())),
        "theo_nguon": dict(sorted(Counter(r["source"] for r in sample).items())),
        "lan_voi_tap_vang": 0, "hat_ngau_nhien": args.seed,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if args.dry_run:
        return 0
    write_csv(args.out / "training_sample_4000.csv", ["item_id", "source", "review_id", "platform", "rating", "text"], sample)
    write_csv(args.out / "gold_texts_1200.csv", ["item_id", "text"], gold_texts)
    print(f"Đã ghi {len(sample)} mẫu huấn luyện và {len(gold_texts)} văn bản tập vàng vào {args.out}")
    print("Tệp chứa nội dung đánh giá thật: chỉ chia sẻ qua kênh riêng của nhóm, không đưa lên Git.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
