"""Phương án nhập dữ liệu dự phòng bằng tệp CSV hoặc Excel (G10, đề cương mục 2).

Dùng khi nguồn tự động bị chặn hoặc lỗi: người phụ trách tự tải/chép đánh giá vào một tệp theo mẫu
docs/mau_nhap_du_lieu.csv rồi chạy:

    python src/etl/import_manual.py duong_dan/tep.xlsx              # kiểm tra, KHÔNG ghi CSDL (mặc định)
    python src/etl/import_manual.py duong_dan/tep.csv --load        # kiểm tra rồi nạp raw -> clean -> dw và chạy các bước sau ETL

Tệp đầu vào (tên cột tiếng Việt hoặc tiếng Anh đều được, không phân biệt hoa thường):
  bắt buộc : nen_tang (product), noi_dung (text), ngay (created_at: 2026-11-20 hoặc 20/11/2026)
  tùy chọn : so_sao (rating 1-5), nguon (google_play | app_store_vn | youtube | nhap_tay, mặc định nhap_tay),
             phien_ban (app_version), luot_huu_ich (thumbs_up), ma_danh_gia (review_id), tac_gia (chỉ lưu bản băm)
Dòng lỗi không làm hỏng cả tệp: ghi vào <tệp>_loi.csv kèm lý do. Dòng hợp lệ được chuẩn hóa về đúng định dạng CSV của
collector rồi đặt vào data/raw/incoming/nhap_tay_<thời điểm>/, nên đi qua cùng một đường ETL, loại trùng như dữ liệu tự động.
Mã đánh giá không có thì tự sinh từ nền tảng, ngày, nội dung (nhập lại cùng tệp không sinh trùng).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import subprocess
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ETL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ETL_DIR))
sys.path.insert(0, str(ETL_DIR / "load"))

from common import load_platforms, project_root  # noqa: E402
from load_raw import REQUIRED_COLUMNS  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
ALLOWED_SOURCES = {"google_play", "app_store_vn", "app_store", "youtube", "nhap_tay"}
VIETNAMESE = set("ăâđêôơưáàảãạắằẳẵặấầẩẫậéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ")
MAX_TEXT = 5000

# tên cột chấp nhận -> tên chuẩn
ALIASES = {
    "product": "product", "nen_tang": "product", "nền_tảng": "product", "platform": "product", "ung_dung": "product",
    "text": "text", "noi_dung": "text", "nội_dung": "text", "content": "text", "danh_gia": "text", "đánh_giá": "text",
    "created_at": "created_at", "ngay": "created_at", "ngày": "created_at", "date": "created_at",
    "ngay_danh_gia": "created_at", "ngày_đánh_giá": "created_at",
    "rating": "rating", "so_sao": "rating", "số_sao": "rating", "sao": "rating", "score": "rating",
    "source": "source", "nguon": "source", "nguồn": "source",
    "app_version": "app_version", "phien_ban": "app_version", "phiên_bản": "app_version", "version": "app_version",
    "thumbs_up": "thumbs_up", "luot_huu_ich": "thumbs_up", "lượt_hữu_ích": "thumbs_up", "likes": "thumbs_up",
    "review_id": "review_id", "ma_danh_gia": "review_id", "mã_đánh_giá": "review_id", "id": "review_id",
    "author": "author", "tac_gia": "author", "tác_giả": "author", "nguoi_viet": "author",
}
REQUIRED = ("product", "text", "created_at")


class ImportFileError(ValueError):
    """Tệp không đọc được hoặc thiếu cột bắt buộc."""


def _key(header: str) -> str:
    name = unicodedata.normalize("NFC", str(header or "")).strip().casefold().replace(" ", "_").replace("-", "_")
    return ALIASES.get(name, name)


def read_table(path: Path) -> list[dict[str, str]]:
    """Đọc CSV (UTF-8, có hoặc không BOM; dấu phẩy hoặc chấm phẩy) hoặc Excel (.xlsx, trang đầu)."""
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xlsm"}:
        from openpyxl import load_workbook

        sheet = load_workbook(path, read_only=True, data_only=True).worksheets[0]
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            return []
        headers = [_key(h) for h in rows[0]]
        out = []
        for values in rows[1:]:
            if values is None or all(v is None or str(v).strip() == "" for v in values):
                continue
            out.append({h: ("" if v is None else v) for h, v in zip(headers, values)})
        return out
    if suffix == ".csv":
        text = path.read_text(encoding="utf-8-sig")
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t") if text.strip() else csv.excel
        reader = csv.DictReader(text.splitlines(), dialect=dialect)
        return [{_key(k): v for k, v in row.items() if k is not None} for row in reader]
    raise ImportFileError("Chỉ nhận tệp .csv hoặc .xlsx")


def parse_date(value) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=VN_TZ)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, 12, tzinfo=VN_TZ)
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed.replace(tzinfo=VN_TZ, hour=parsed.hour or 12) if "%H" not in fmt else parsed.replace(tzinfo=VN_TZ)
        except ValueError:
            continue
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=VN_TZ)


def guess_lang(text: str) -> str:
    return "vi" if sum(ch in VIETNAMESE for ch in text.casefold()) >= 2 else "other"


def platform_lookup() -> dict[str, dict]:
    lookup = {}
    for platform in load_platforms():
        lookup[platform["id"].casefold()] = platform
        lookup[platform["id"].casefold().replace(" ", "")] = platform
    return lookup


def normalize_rows(rows: list[dict], today: date | None = None) -> tuple[list[dict], list[dict]]:
    """Trả (dòng hợp lệ theo định dạng collector, dòng lỗi kèm cột ly_do). Hàm thuần."""
    if rows:
        missing = [c for c in REQUIRED if c not in rows[0]]
        if missing:
            raise ImportFileError("Thiếu cột bắt buộc: " + ", ".join(missing)
                                  + " (xem docs/mau_nhap_du_lieu.csv)")
    today = today or datetime.now(VN_TZ).date()
    platforms = platform_lookup()
    crawled = datetime.now(timezone.utc).isoformat(timespec="seconds")
    good, bad = [], []
    for index, row in enumerate(rows, start=2):  # dòng 1 là tiêu đề
        reasons = []
        product_raw = str(row.get("product") or "").strip()
        platform = platforms.get(product_raw.casefold()) or platforms.get(product_raw.casefold().replace(" ", ""))
        if platform is None:
            reasons.append(f"nền tảng '{product_raw}' không có trong config/platforms.yml")
        text = unicodedata.normalize("NFC", str(row.get("text") or "")).strip()
        if not text:
            reasons.append("nội dung trống")
        elif len(text) > MAX_TEXT:
            reasons.append(f"nội dung dài hơn {MAX_TEXT} ký tự")
        created = parse_date(row.get("created_at"))
        if created is None:
            reasons.append("ngày không đọc được (dùng 2026-11-20 hoặc 20/11/2026)")
        elif created.date() > today:
            reasons.append("ngày ở tương lai")
        rating_raw = str(row.get("rating") or "").strip()
        rating = ""
        if rating_raw:
            try:
                value = float(rating_raw.replace(",", "."))
                if value != int(value) or not 1 <= value <= 5:
                    raise ValueError
                rating = str(int(value))
            except ValueError:
                reasons.append(f"số sao '{rating_raw}' phải là số nguyên 1 đến 5")
        source = str(row.get("source") or "nhap_tay").strip().casefold() or "nhap_tay"
        if source not in ALLOWED_SOURCES:
            reasons.append(f"nguồn '{source}' không hợp lệ ({', '.join(sorted(ALLOWED_SOURCES))})")
        thumbs = str(row.get("thumbs_up") or "0").strip() or "0"
        if not thumbs.isdigit():
            reasons.append(f"lượt hữu ích '{thumbs}' phải là số nguyên không âm")
        if reasons:
            bad.append({"dong": index, **{k: row.get(k, "") for k in ("product", "text", "created_at", "rating")},
                        "ly_do": "; ".join(reasons)})
            continue
        review_id = str(row.get("review_id") or "").strip()
        if not review_id:
            digest = hashlib.sha256(f"{platform['id']}|{created.date()}|{text}".encode("utf-8")).hexdigest()[:20]
            review_id = f"manual-{digest}"
        author = str(row.get("author") or "").strip()
        good.append({
            "source": "app_store_vn" if source == "app_store" else source,
            "product": platform["id"],
            "review_id": review_id,
            "author_hash": hashlib.sha256(author.encode("utf-8")).hexdigest()[:12] if author else "",
            "rating": rating,
            "text": text,
            "lang_guess": guess_lang(text),
            "created_at": created.astimezone(timezone.utc).isoformat(timespec="seconds"),
            "app_version": str(row.get("app_version") or "").strip(),
            "thumbs_up": thumbs,
            "reply_text": "",
            "crawled_at": crawled,
        })
    return good, bad


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G10: nhập đánh giá từ tệp CSV/Excel khi nguồn tự động lỗi")
    parser.add_argument("file", type=Path)
    parser.add_argument("--load", action="store_true", help="nạp vào CSDL và chạy các bước sau ETL (mặc định chỉ kiểm tra)")
    parser.add_argument("--incoming", type=Path, default=project_root() / "data" / "raw" / "incoming")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    if not args.file.is_file():
        print(f"Không tìm thấy tệp {args.file}", file=sys.stderr)
        return 2
    try:
        good, bad = normalize_rows(read_table(args.file))
    except ImportFileError as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 2
    print(f"Đọc {len(good) + len(bad)} dòng: {len(good)} hợp lệ, {len(bad)} lỗi")
    if bad:
        error_path = args.file.with_name(args.file.stem + "_loi.csv")
        write_csv(error_path, bad, ["dong", "product", "text", "created_at", "rating", "ly_do"])
        print(f"Chi tiết dòng lỗi: {error_path}")
    if not good:
        return 1
    stamp = datetime.now(VN_TZ).strftime("%Y%m%d_%H%M%S")
    out_dir = args.incoming / f"nhap_tay_{stamp}"
    out_file = out_dir / f"nhap_tay_{args.file.stem}.csv"
    write_csv(out_file, good, list(REQUIRED_COLUMNS))
    print(f"Đã chuẩn hóa: {out_file}")
    if not args.load:
        print("Chưa nạp vào CSDL (chạy lại với --load để nạp).")
        return 0
    # Dùng đúng đường ETL của vòng tự động cho riêng thư mục này: raw -> clean -> dw, chấm M1, tổng hợp, cảnh báo.
    command = [sys.executable, str(ETL_DIR / "run_pipeline.py"), "--skip-collect", "--incoming", str(out_dir)]
    return subprocess.call(command)


if __name__ == "__main__":
    raise SystemExit(main())
