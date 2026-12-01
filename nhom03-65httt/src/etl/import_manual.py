"""Phương án dự phòng (đề cương mục 2): nhập đánh giá từ tệp CSV hoặc Excel khi không thu thập tự động được.

Dùng khi nguồn chặn collector, mất mạng, hoặc có dữ liệu do doanh nghiệp, khảo sát cung cấp. Công cụ này KHÔNG ghi vào
kho: nó đọc tệp có tên cột tự do (tiếng Việt hoặc tiếng Anh), kiểm tra từng dòng, rồi ghi một CSV đúng 12 cột chuẩn của
collector vào thư mục incoming. Sau đó nạp bằng vòng chạy thường với --skip-collect, nên đi qua đủ bước làm sạch,
chấm M1, tổng hợp, cảnh báo và kiểm tra chất lượng như dữ liệu thu tự động.

    python src/etl/import_manual.py --tao-mau mau.csv            # tạo tệp mẫu để xem định dạng
    python src/etl/import_manual.py du_lieu.xlsx --source khao_sat
    python src/etl/import_manual.py du_lieu.csv --platform "ELSA Speak" --dry-run
    python src/etl/run_pipeline.py --skip-collect --incoming data/raw/incoming/manual_<thoi_diem>

Quy tắc:
- Bắt buộc có nội dung đánh giá và nền tảng (cột nền tảng, hoặc --platform cho cả tệp). Nền tảng phải có trong
  config/platforms.yml (không phân biệt hoa thường), nếu không ETL sẽ bỏ dòng ở bước nạp dw.
- Số sao 1 đến 5 hoặc để trống. Ngày nhận ISO (2026-11-30, 2026-11-30T08:00:00) hoặc dd/mm/yyyy.
- Tên người dùng chỉ lưu dạng băm 12 ký tự (như collector), không lưu tên thật.
- Thiếu mã đánh giá thì sinh mã ổn định từ nội dung, nên nhập lại cùng tệp không sinh dòng trùng.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

_ETL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_ETL_DIR))
sys.path.insert(0, str(_ETL_DIR / "collectors"))

from collector_utils import REVIEW_COLUMNS, author_hash, guess_lang  # noqa: E402
from common import load_platforms, project_root  # noqa: E402

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")

# Tên cột chấp nhận cho từng cột chuẩn (so sánh sau khi bỏ dấu, chữ thường, khoảng trắng thành "_").
ALIASES: dict[str, tuple[str, ...]] = {
    "product": ("product", "platform", "nen_tang", "ung_dung", "app", "san_pham"),
    "text": ("text", "noi_dung", "binh_luan", "danh_gia", "review", "content", "comment", "y_kien"),
    "rating": ("rating", "so_sao", "sao", "diem", "score", "stars"),
    "created_at": ("created_at", "ngay", "ngay_danh_gia", "thoi_gian", "date", "at", "time"),
    "review_id": ("review_id", "ma_danh_gia", "ma", "id"),
    "author": ("author", "nguoi_dung", "ten", "user", "username", "author_name"),
    "app_version": ("app_version", "phien_ban", "version"),
    "thumbs_up": ("thumbs_up", "luot_huu_ich", "huu_ich", "likes", "like"),
    "reply_text": ("reply_text", "phan_hoi", "tra_loi", "reply"),
}

# Tệp mẫu minh họa định dạng (nhãn [MẪU], không phải đánh giá thật). Tạo bằng --tao-mau, chỉ dùng chạy thử với --dry-run.
# Để trong mã thay vì tệp .csv vì thư mục nhóm không đưa CSV lên GitHub.
SAMPLE_CSV = """nen_tang,noi_dung,so_sao,ngay,nguoi_dung,phien_ban
ELSA Speak,"[MẪU] Câu mẫu minh họa định dạng, không phải đánh giá thật.",5,30/11/2026,nguoi_mau_1,7.2.1
Duolingo,"[MẪU] Dòng ví dụ có số sao và ngày dạng ISO.",3,2026-11-29,nguoi_mau_2,
HOCMAI,"[MẪU] Dòng ví dụ không ghi số sao (để trống là hợp lệ).",,2026-11-28T09:30:00,,
"""

DATE_FORMATS = ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d")


def normalize_header(name: object) -> str:
    text = unicodedata.normalize("NFD", str(name or "")).replace("đ", "d").replace("Đ", "D")
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn").strip().lower()
    return "_".join(text.replace("-", " ").split())


def map_columns(headers: list[str]) -> dict[str, str]:
    """Trả {cột chuẩn: tên cột trong tệp}. Cột không nhận ra thì bỏ qua."""
    normalized = {normalize_header(h): h for h in headers}
    mapping: dict[str, str] = {}
    for target, names in ALIASES.items():
        for name in names:
            if name in normalized:
                mapping[target] = normalized[name]
                break
    return mapping


def read_table(path: Path) -> list[dict[str, object]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))
    if suffix in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook

        sheet = load_workbook(path, read_only=True, data_only=True).worksheets[0]
        rows = sheet.iter_rows(values_only=True)
        headers = [str(h) if h is not None else "" for h in next(rows, ())]
        return [dict(zip(headers, row)) for row in rows if any(v not in (None, "") for v in row)]
    raise ValueError(f"Chỉ nhận .csv, .xlsx hoặc .xlsm, không nhận {path.suffix}")


def parse_date(value: object) -> str | None:
    """Trả ISO 8601 có múi giờ (giờ Việt Nam nếu tệp không ghi), hoặc None nếu không đọc được."""
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        moment = value
    else:
        text = str(value).strip()
        moment = None
        try:
            moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            for fmt in DATE_FORMATS:
                try:
                    moment = datetime.strptime(text, fmt)
                    break
                except ValueError:
                    continue
        if moment is None:
            return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=VN_TZ)
    return moment.isoformat(timespec="seconds")


def parse_rating(value: object) -> tuple[str, bool]:
    """Trả (giá trị chuỗi, hợp lệ). Trống là hợp lệ."""
    if value in (None, ""):
        return "", True
    try:
        number = float(str(value).strip().replace(",", "."))
    except ValueError:
        return "", False
    if number != int(number) or not 1 <= number <= 5:
        return "", False
    return str(int(number)), True


def stable_review_id(product: str, author: str, created_at: str, text: str) -> str:
    key = "\x1f".join((product, author, created_at, text)).encode("utf-8")
    return "manual-" + hashlib.sha256(key).hexdigest()[:16]


def convert_rows(rows: list[dict[str, object]], source: str, platform: str | None,
                 platform_names: list[str], crawled_at: str) -> tuple[list[dict[str, str]], list[str]]:
    """Chuẩn hóa từng dòng. Trả (dòng hợp lệ theo 12 cột chuẩn, danh sách lỗi 'dòng N: lý do')."""
    if not rows:
        return [], ["tệp không có dòng dữ liệu"]
    mapping = map_columns(list(rows[0].keys()))
    errors: list[str] = []
    if "text" not in mapping:
        return [], ["không tìm thấy cột nội dung (ví dụ: noi_dung, binh_luan, text)"]
    if "product" not in mapping and not platform:
        return [], ["không có cột nền tảng; thêm cột nen_tang hoặc dùng --platform"]

    canonical = {name.upper(): name for name in platform_names}
    out: list[dict[str, str]] = []
    seen: set[str] = set()

    def get(row: dict[str, object], key: str) -> str:
        column = mapping.get(key)
        value = row.get(column) if column else None
        if isinstance(value, float) and value.is_integer():  # Excel trả 3.0 cho ô số 3
            value = int(value)
        return "" if value is None else str(value).strip()

    for number, row in enumerate(rows, start=2):  # dòng 1 là tiêu đề
        text = get(row, "text")
        if not text:
            errors.append(f"dòng {number}: thiếu nội dung")
            continue
        product_raw = get(row, "product") or (platform or "")
        product = canonical.get(product_raw.upper())
        if not product:
            errors.append(f"dòng {number}: nền tảng '{product_raw}' không có trong config/platforms.yml")
            continue
        rating, rating_ok = parse_rating(row.get(mapping["rating"]) if "rating" in mapping else None)
        if not rating_ok:
            errors.append(f"dòng {number}: số sao '{get(row, 'rating')}' không thuộc 1 đến 5")
            continue
        created_raw = row.get(mapping["created_at"]) if "created_at" in mapping else None
        created_at = parse_date(created_raw)
        if created_raw not in (None, "") and created_at is None:
            errors.append(f"dòng {number}: ngày '{created_raw}' không đọc được")
            continue
        author = get(row, "author")
        review_id = get(row, "review_id") or stable_review_id(product, author, created_at or "", text)
        if review_id in seen:
            errors.append(f"dòng {number}: trùng mã đánh giá {review_id} trong tệp")
            continue
        seen.add(review_id)
        thumbs = get(row, "thumbs_up")
        out.append({
            "source": source,
            "product": product,
            "review_id": review_id,
            "author_hash": author_hash(author),
            "rating": rating,
            "text": text,
            "lang_guess": guess_lang(text),
            "created_at": created_at or "",
            "app_version": get(row, "app_version"),
            "thumbs_up": thumbs if thumbs.isdigit() else "",
            "reply_text": get(row, "reply_text"),
            "crawled_at": crawled_at,
        })
    return out, errors


def write_standard_csv(rows: list[dict[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=REVIEW_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Nhập đánh giá từ CSV hoặc Excel vào thư mục incoming (12 cột chuẩn)")
    parser.add_argument("files", nargs="*", type=Path, help="Tệp .csv, .xlsx hoặc .xlsm")
    parser.add_argument("--tao-mau", type=Path, metavar="DUONG_DAN",
                        help="Ghi tệp CSV mẫu (3 dòng [MẪU]) ra đường dẫn này rồi thoát")
    parser.add_argument("--source", default="nhap_tay",
                        help="Tên nguồn ghi vào cột source (mặc định nhap_tay; nguồn lạ được xếp loại 'khac' trong kho)")
    parser.add_argument("--platform", help="Nền tảng cho cả tệp khi tệp không có cột nền tảng")
    parser.add_argument("--out", type=Path, help="Thư mục ghi (mặc định data/raw/incoming/manual_<thời điểm>)")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ kiểm tra và báo lỗi, không ghi tệp")
    args = parser.parse_args(argv)
    if args.tao_mau:
        args.tao_mau.parent.mkdir(parents=True, exist_ok=True)
        args.tao_mau.write_text(SAMPLE_CSV, encoding="utf-8")
        print(f"Đã ghi tệp mẫu {args.tao_mau}")
        return 0
    if not args.files:
        parser.error("cần ít nhất một tệp, hoặc dùng --tao-mau")

    platform_names = [p["id"] for p in load_platforms()]
    stamp = datetime.now(VN_TZ).strftime("%Y%m%d_%H%M%S")
    out_dir = args.out or project_root() / "data" / "raw" / "incoming" / f"manual_{stamp}"
    crawled_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    total_ok = 0
    for path in args.files:
        try:
            rows = read_table(path)
        except (OSError, ValueError) as exc:
            print(f"[{path.name}] không đọc được: {exc}")
            continue
        good, errors = convert_rows(rows, args.source, args.platform, platform_names, crawled_at)
        print(f"[{path.name}] đọc {len(rows)} dòng, hợp lệ {len(good)}, bỏ {len(rows) - len(good)}")
        for message in errors[:20]:
            print(f"  - {message}")
        if len(errors) > 20:
            print(f"  ... và {len(errors) - 20} lỗi khác")
        if good and not args.dry_run:
            target = out_dir / f"{args.source}_{path.stem}.csv"
            write_standard_csv(good, target)
            print(f"  ghi {target}")
        total_ok += len(good)

    if total_ok == 0:
        print("Không có dòng hợp lệ nào.")
        return 2
    if not args.dry_run:
        print(f"Nạp vào kho: python src/etl/run_pipeline.py --skip-collect --incoming {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
