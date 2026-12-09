"""Chạy trọn một vòng pipeline: thu thập đánh giá mới, nạp ETL, ghi nhật ký (T8a).

Ví dụ (chạy từ thư mục gốc nhom03-65httt):
    python src/etl/run_pipeline.py                      # một vòng đầy đủ cho 9 nền tảng
    python src/etl/run_pipeline.py --only "ELSA Speak" --count 20
    python src/etl/run_pipeline.py --skip-collect       # chỉ nạp các tệp đã thu thập trong thư mục incoming
    python src/etl/run_pipeline.py --report             # xem bằng chứng "tự chạy N ngày liên tiếp"

Mỗi vòng:
  1. Gọi collector Google Play và App Store cho từng nền tảng trong config/platforms.yml
     (giãn cách tối thiểu 2 giây, không đổi IP, không proxy: theo docs/dao_duc_phap_ly.md).
  2. Nạp các CSV vừa thu thập qua raw -> clean -> dw (loại trùng theo (source, review_id), chạy lại không sinh trùng).
  3. Sau khi nạp (trừ --dry-run và --no-post): chấm cảm xúc M1 cho đánh giá mới (nếu có mô hình và thư viện torch),
     rồi tổng hợp dw.fact_platform_period (nền tảng x tháng), rồi sinh cảnh báo và khuyến nghị vào dw.fact_alert (T7). Bước lỗi không làm hỏng vòng, trạng thái là `partial`.
  4. Với --with-context: thu thêm bình luận YouTube (khi có YOUTUBE_API_KEY) cùng lúc với bước 1 để nạp chung vào kho,
     và sau ETL thu báo chí 45 ngày gần nhất (nạp clean.news_article). n8n bật cờ này cho vòng đêm.
     Cùng cờ này, vòng còn thu dữ liệu bối cảnh vào data/raw/context (tệp dùng chung với E3 và lần chạy tay):
       - thông tin ứng dụng (điểm công bố, số đánh giá, phiên bản) mỗi đêm một ảnh chụp, cập nhật dw.dim_platform;
       - Google Trends và lượt xem Wikipedia theo tháng, CHỈ khi tháng đã kết thúc gần nhất chưa có trong kho
         (thực tế mỗi tháng một lần; pytrends dễ bị chặn 429 nếu gọi hằng đêm). --refresh-context để ép lấy lại.
  5. Cuối vòng (trừ --dry-run và --no-post): kiểm tra chất lượng dữ liệu (src/etl/quality/check_quality.py), ghi
     dw.data_quality_log với run_id trùng run_id của vòng, để dashboard 6 nối được vòng chạy và kết quả kiểm tra.
  6. Ghi một bản ghi vào data/logs/pipeline_runs.jsonl (ngoài Git) và từng bước vào dw.etl_run_log (nếu bảng có).

Một collector lỗi không làm hỏng vòng: các nền tảng khác vẫn chạy, trạng thái vòng là `partial`.
Không sửa mã collector của người khác; chỉ gọi chúng qua dòng lệnh.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

ETL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ETL_DIR))
sys.path.insert(0, str(ETL_DIR / "load"))

from common import connect, load_platforms, project_root  # noqa: E402
from load_clean import load_clean  # noqa: E402
from load_dw import load_dw  # noqa: E402
from load_news import load_news  # noqa: E402
from load_platform_attributes import read_developers, update_platform_attributes  # noqa: E402
from load_platform_period import build_platform_period  # noqa: E402
from load_raw import load_raw  # noqa: E402
from load_run_log import CONTEXT_STEPS, write_steps  # noqa: E402
from load_trends import load_trends, read_trends  # noqa: E402
from load_wiki_pageviews import latest_month as latest_wiki_month  # noqa: E402
from load_wiki_pageviews import load_wiki_pageviews, read_wiki_pageviews  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
COLLECTORS = ("google_play_collector.py", "app_store_collector.py")
LOCK_STALE_SECONDS = 3 * 3600
SCORE_SCRIPT = ETL_DIR.parent / "ml" / "sentiment" / "score_all.py"
NEWS_SCORE_SCRIPT = ETL_DIR.parent / "ml" / "news" / "score_news.py"
# Chấm tiêu đề báo bằng M1 thật (không dùng bộ từ khóa thay tạm của score_news.py).
NEWS_SCORER_ENV = {"TA4_SCORER": "ml.sentiment.news_scorer:score_title", "TA4_MODEL_NAME": "M1_phobert"}
MODEL_DIR = project_root() / "models" / "m1_phobert_sentiment"
ASPECT_SCRIPT = ETL_DIR.parent / "ml" / "aspects" / "score_aspects.py"
ASPECT_MODEL_DIR = project_root() / "models" / "m2_absa"
ASPECT_ARGS = ("--scorer", "ml.aspects.m2_phobert_model:predict_aspects", "--model-name", "M2_phobert",
               "--model-version", "v1", "--only-new")
ASPECT_TIMEOUT = 2 * 3600  # lần chạy đầu chấm toàn kho mất khoảng một giờ trên CPU
FORECAST_SCRIPT = ETL_DIR.parent / "ml" / "forecast" / "m3_forecast.py"
KEYWORD_SCRIPT = ETL_DIR.parent / "ml" / "aspects" / "tu_khoa_tieu_cuc.py"
# Chạy theo thứ tự: yếu tố tác động (I5) trước, vì bộ sinh khuyến nghị (D10) đọc kết quả của nó.
RECOMMEND_SCRIPTS = (ETL_DIR.parent / "bi" / "analysis" / "yeu_to_tac_dong.py",
                     ETL_DIR.parent / "bi" / "recommend" / "generate_recommendations.py")


# ---------------------------------------------------------------- nhật ký và khóa chạy
def log_path() -> Path:
    override = os.environ.get("EDUVISION_LOG_DIR")  # dùng cho kiểm thử, tránh ghi vào nhật ký thật
    path = Path(override) if override else project_root() / "data" / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path / "pipeline_runs.jsonl"


def append_log(entry: dict) -> None:
    with log_path().open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")


def read_log() -> list[dict]:
    path = log_path()
    if not path.is_file():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return entries


def acquire_lock() -> Path | None:
    """Không cho hai vòng chạy chồng nhau. Khóa cũ hơn 3 giờ được coi là treo và bị bỏ qua."""
    lock = log_path().parent / "pipeline.lock"
    if lock.exists() and time.time() - lock.stat().st_mtime < LOCK_STALE_SECONDS:
        return None
    lock.write_text(f"{os.getpid()} {datetime.now(timezone.utc).isoformat()}", encoding="utf-8")
    return lock


# ---------------------------------------------------------------- báo cáo bằng chứng
def consecutive_days(entries: list[dict]) -> tuple[list[str], int]:
    """Các ngày (giờ Việt Nam) có ít nhất một vòng ETL thành công, và số ngày liên tiếp tính đến ngày gần nhất."""
    days = set()
    for entry in entries:
        if entry.get("status") in ("success", "partial") and not entry.get("dry_run"):
            started = datetime.fromisoformat(entry["started_at"]).astimezone(VN_TZ)
            days.add(started.date())
    ordered = sorted(days)
    if not ordered:
        return [], 0
    streak = 1
    for prev, cur in zip(reversed(ordered[:-1]), reversed(ordered[1:])):
        if (cur - prev).days == 1:
            streak += 1
        else:
            break
    return [d.isoformat() for d in ordered], streak


def print_report(min_days: int) -> int:
    entries = read_log()
    days, streak = consecutive_days(entries)
    print(f"Số vòng đã ghi: {len(entries)}")
    for entry in entries[-10:]:
        summary = entry.get("summary", {})
        print(
            f"  {entry['started_at'][:19]}  {entry['status']:<8} thu thập lỗi: "
            f"{summary.get('collectors_failed', '-')}/{summary.get('collectors_total', '-')}  "
            f"dòng mới ở raw: {summary.get('raw_inserted', '-')}"
        )
    print(f"Các ngày có vòng thành công: {', '.join(days) if days else '(chưa có)'}")
    print(f"Số ngày liên tiếp gần nhất: {streak} (yêu cầu tối thiểu {min_days})")
    print("ĐẠT" if streak >= min_days else "CHƯA ĐẠT: ghi số ngày thật vào báo cáo")
    return 0 if streak >= min_days else 3


def count_csv_rows(path: Path) -> int:
    """Số bản ghi (không tính dòng tiêu đề). Dùng bộ đọc CSV vì một đánh giá có thể xuống dòng trong ô văn bản."""
    csv.field_size_limit(10**9)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return max(sum(1 for _ in csv.reader(handle)) - 1, 0)


# ---------------------------------------------------------------- thu thập
def disabled_sources(env_file: Path | None = None) -> set[tuple[str, str]]:
    """(nền tảng, nguồn) bị Admin tắt trên trang Quản trị (app.source_setting, migration 0009). Lỗi hoặc chưa có bảng: rỗng."""
    try:
        with connect(env_file, connect_timeout=3) as conn:
            if not conn.execute("SELECT to_regclass('app.source_setting') IS NOT NULL").fetchone()[0]:
                return set()
            return {(p, s) for p, s in conn.execute(
                "SELECT platform_id, source FROM app.source_setting WHERE NOT enabled").fetchall()}
    except Exception:  # noqa: BLE001 - không đọc được cấu hình thì giữ hành vi cũ (thu thập đủ)
        return set()


def run_collectors(platform_ids: list[str], out_dir: Path, count: int, sleep: float, timeout: int,
                   disabled: set[tuple[str, str]] | None = None) -> list[dict]:
    results = []
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    disabled = disabled or set()
    for platform_id in platform_ids:
        for script in COLLECTORS:
            source = script.replace("_collector.py", "")
            if (platform_id, source) in disabled:
                print(f"  bỏ qua {source:<10} {platform_id:<14} (Admin đã tắt nguồn này)")
                continue
            started = time.monotonic()
            command = [
                sys.executable, str(ETL_DIR / "collectors" / script), "--only", platform_id,
                "--count", str(count), "--out", str(out_dir), "--sleep", str(sleep),
            ]
            item = {"collector": script.replace("_collector.py", ""), "platform": platform_id}
            try:
                done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                                      errors="replace", timeout=timeout, env=env)
                item["returncode"] = done.returncode
                if done.returncode != 0:
                    tail = (done.stderr or done.stdout or "").strip().splitlines()
                    item["error"] = tail[-1][:300] if tail else "không rõ lỗi"
            except subprocess.TimeoutExpired:
                item["returncode"] = -1
                item["error"] = f"quá {timeout} giây"
            item["seconds"] = round(time.monotonic() - started, 1)
            results.append(item)
            print(f"  thu thập {item['collector']:<10} {platform_id:<14} "
                  f"{'ok' if item['returncode'] == 0 else 'LỖI: ' + item.get('error', '')}")
            time.sleep(sleep)  # giãn cách giữa các lần gọi nguồn
    return results


# ---------------------------------------------------------------- bước sau ETL và dữ liệu bối cảnh (G21, G23)
def _step(steps: list[dict], name: str, status: str, started: datetime, **fields) -> None:
    steps.append({"step": name, "started_at": started.isoformat(), "status": status,
                  "finished_at": datetime.now(timezone.utc).isoformat(), **fields})


def run_news_scoring(steps: list[dict]) -> int:
    """Lọc và chấm M1 các bài báo mới trong clean.news_article vào dw.fact_news_sentiment (bài đã chấm thì bỏ qua).
    Vòng đêm chỉ nạp bài vào clean; thiếu bước này thì số bài báo trên web không tăng. Trả về số bước lỗi."""
    if not NEWS_SCORE_SCRIPT.is_file():
        return 0
    started = datetime.now(timezone.utc)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", **NEWS_SCORER_ENV)
    done = subprocess.run([sys.executable, str(NEWS_SCORE_SCRIPT)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)
    # Dòng tóm tắt lấy từ stdout; stderr chứa thanh tiến trình nạp mô hình, chỉ dùng khi lỗi.
    tail = (done.stdout if done.returncode == 0 else done.stderr or done.stdout).strip().splitlines()
    last = tail[-1][:300] if tail else ""
    if done.returncode == 0:
        _step(steps, "score", "success", started, input_name="tieu_de_bao_chi")
        print(f"  chấm cảm xúc báo chí (M1): ok. {last}")
        return 0
    _step(steps, "score", "failed", started, input_name="tieu_de_bao_chi", error=last or "không rõ lỗi")
    print("  chấm cảm xúc báo chí (M1): LỖI", last, file=sys.stderr)
    return 1


def aspect_scoring_ready() -> bool:
    return (ASPECT_SCRIPT.is_file() and (ASPECT_MODEL_DIR / "m2_info.json").is_file()
            and all(importlib.util.find_spec(name) is not None for name in ("torch", "transformers", "underthesea")))


def run_aspect_scoring(steps: list[dict]) -> int:
    """Chấm khía cạnh M2 cho đánh giá mới vào dw.fact_review_aspect (D23). Máy thiếu mô hình hoặc thư viện thì bỏ qua,
    không tính là lỗi. Trả về số bước lỗi."""
    if not aspect_scoring_ready():
        print("  bỏ qua chấm M2: chưa có models/m2_absa hoặc thư viện (torch, transformers, underthesea)")
        return 0
    started = datetime.now(timezone.utc)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    try:
        done = subprocess.run([sys.executable, str(ASPECT_SCRIPT), *ASPECT_ARGS], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", env=env, timeout=ASPECT_TIMEOUT)
    except subprocess.TimeoutExpired:
        # Phần đã commit theo khối vẫn còn; vòng sau chấm tiếp từ mốc đã lưu.
        _step(steps, "score", "partial", started, input_name="M2_phobert", error="quá thời gian, vòng sau chấm tiếp")
        print("  chấm khía cạnh M2: quá thời gian, vòng sau chấm tiếp", file=sys.stderr)
        return 1
    tail = (done.stdout if done.returncode == 0 else done.stderr or done.stdout).strip().splitlines()
    last = tail[-1][:300] if tail else ""
    if done.returncode == 0:
        counts = re.search(r"đọc (\d+) đánh giá, ghi (\d+) dòng", last)
        extra = {"rows_read": int(counts.group(1)), "rows_inserted": int(counts.group(2))} if counts else {}
        _step(steps, "score", "success", started, input_name="M2_phobert", **extra)
        print(f"  chấm khía cạnh M2: ok. {last}")
        return 0
    _step(steps, "score", "failed", started, input_name="M2_phobert", error=last or "không rõ lỗi")
    print("  chấm khía cạnh M2: LỖI", last, file=sys.stderr)
    return 1


def run_keywords(steps: list[dict]) -> int:
    """Tính lại từ khóa tiêu cực theo nền tảng (D24). Thiếu underthesea thì bỏ qua. Trả về số bước lỗi."""
    if not KEYWORD_SCRIPT.is_file() or importlib.util.find_spec("underthesea") is None:
        print("  bỏ qua từ khóa tiêu cực: thiếu mã hoặc underthesea")
        return 0
    started = datetime.now(timezone.utc)
    done = subprocess.run([sys.executable, str(KEYWORD_SCRIPT)], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    tail = (done.stdout if done.returncode == 0 else done.stderr or done.stdout).strip().splitlines()
    last = tail[-1][:300] if tail else ""
    if done.returncode != 0:
        _step(steps, "score", "failed", started, input_name="tu_khoa", error=last or "không rõ lỗi")
        print("  từ khóa tiêu cực (D24): LỖI", last, file=sys.stderr)
        return 1
    written = re.search(r"Từ khóa: (\d+) dòng", last)
    _step(steps, "score", "success", started, input_name="tu_khoa", rows_inserted=int(written.group(1)) if written else None)
    print(f"  từ khóa tiêu cực (D24): {last}")
    return 0


def run_recommendations(steps: list[dict]) -> int:
    """Tính yếu tố tác động rồi sinh khuyến nghị (D10, I5). Gọi sau bước cảnh báo. Trả về số bước lỗi."""
    if not all(path.is_file() for path in RECOMMEND_SCRIPTS) or importlib.util.find_spec("numpy") is None:
        print("  bỏ qua khuyến nghị: thiếu mã hoặc numpy")
        return 0
    started = datetime.now(timezone.utc)
    last = ""
    for script in RECOMMEND_SCRIPTS:
        done = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        tail = (done.stdout if done.returncode == 0 else done.stderr or done.stdout).strip().splitlines()
        last = tail[-1][:300] if tail else ""
        if done.returncode != 0:
            _step(steps, "alert", "failed", started, input_name="khuyen_nghi", error=last or "không rõ lỗi")
            print("  khuyến nghị (D10): LỖI", last, file=sys.stderr)
            return 1
    written = re.search(r"Khuyến nghị: (\d+) dòng", last)
    _step(steps, "alert", "success", started, input_name="khuyen_nghi",
          rows_inserted=int(written.group(1)) if written else None)
    print(f"  khuyến nghị (D10): {last}")
    return 0


def run_forecast(steps: list[dict]) -> int:
    """Dự báo M3 khi vừa có tháng mới kết thúc (D25); tháng đang chạy đã có dự báo thì không làm gì.
    Gọi sau khi dựng lại fact_platform_period. Trả về số bước lỗi."""
    if not FORECAST_SCRIPT.is_file() or importlib.util.find_spec("numpy") is None:
        print("  bỏ qua dự báo M3: thiếu mã hoặc numpy")
        return 0
    started = datetime.now(timezone.utc)
    done = subprocess.run([sys.executable, str(FORECAST_SCRIPT), "write", "--if-due"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    tail = (done.stdout if done.returncode == 0 else done.stderr or done.stdout).strip().splitlines()
    last = tail[-1][:300] if tail else ""
    if done.returncode != 0:
        _step(steps, "score", "failed", started, input_name="M3_forecast", error=last or "không rõ lỗi")
        print("  dự báo M3: LỖI", last, file=sys.stderr)
        return 1
    written = re.search(r"Đã ghi (\d+) dòng", last)
    if written:
        _step(steps, "score", "success", started, input_name="M3_forecast", rows_inserted=int(written.group(1)))
    print(f"  dự báo M3: {last}")
    return 0


def run_post_steps(args: argparse.Namespace, steps: list[dict]) -> int:
    """Chấm M1 cho đánh giá mới, dựng lại fact_platform_period, rồi sinh cảnh báo và khuyến nghị. Trả về số bước lỗi."""
    failures = 0
    scoring_ready = SCORE_SCRIPT.is_file() and MODEL_DIR.is_dir() and importlib.util.find_spec("torch") is not None
    if scoring_ready:
        started = datetime.now(timezone.utc)
        done = subprocess.run([sys.executable, str(SCORE_SCRIPT)], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        if done.returncode == 0:
            _step(steps, "score", "success", started)
            print("  chấm cảm xúc M1: ok")
        else:
            failures += 1
            tail = (done.stderr or done.stdout or "").strip().splitlines()
            _step(steps, "score", "failed", started, error=tail[-1][:300] if tail else "không rõ lỗi")
            print("  chấm cảm xúc M1: LỖI")
        failures += run_news_scoring(steps)
    else:
        print("  bỏ qua chấm M1: chưa có mô hình hoặc thư viện torch trên máy này")
    failures += run_aspect_scoring(steps)
    started = datetime.now(timezone.utc)
    try:
        with connect(args.env_file) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT to_regclass('dw.fact_review_sentiment') IS NOT NULL AND "
                            "EXISTS (SELECT 1 FROM dw.fact_review_sentiment LIMIT 1)")
                has_model_labels = bool(cur.fetchone()[0])
            result = build_platform_period(conn, "model" if has_model_labels else "rating")
            conn.commit()
        _step(steps, "platform_period", "success", started, rows_inserted=result["rows_upserted"],
              rows_read=result["fact_review_total"])
        print(f"  tổng hợp nền tảng x tháng: {result['rows_upserted']} dòng ({result['sentiment_source']})")
    except Exception as exc:  # noqa: BLE001 - ghi lỗi vào nhật ký, không dừng vòng
        failures += 1
        _step(steps, "platform_period", "failed", started, error=f"{type(exc).__name__}: {exc}")
        print("  tổng hợp nền tảng x tháng: LỖI", exc, file=sys.stderr)

    failures += run_forecast(steps)
    failures += run_keywords(steps)
    failures += run_app_version(args, steps)

    started = datetime.now(timezone.utc)
    try:
        from generate_alerts import run as generate_alerts  # nạp muộn: thiếu mã bất thường thì chỉ bước này lỗi

        with connect(args.env_file) as conn:
            alerts = generate_alerts(conn)
            conn.commit()
        _step(steps, "alert", "success", started, rows_read=alerts["detected"], rows_inserted=alerts["inserted"])
        print(f"  cảnh báo và khuyến nghị (T7): {alerts['inserted']} cảnh báo mới, điền khuyến nghị {alerts['filled']}")
    except Exception as exc:  # noqa: BLE001
        failures += 1
        _step(steps, "alert", "failed", started, error=f"{type(exc).__name__}: {exc}")
        print("  cảnh báo và khuyến nghị (T7): LỖI", exc, file=sys.stderr)
    failures += run_recommendations(steps)
    return failures


def run_app_version(args: argparse.Namespace, steps: list[dict]) -> int:
    """Cảm xúc theo phiên bản ứng dụng (N5a): điền dw.dim_app_version và ghi cảnh báo bản phát hành mới bị đánh giá thấp.
    Chạy TRƯỚC bước cảnh báo để generate_alerts điền khuyến nghị cho các cảnh báo này ngay trong vòng. Trả về số bước lỗi."""
    started = datetime.now(timezone.utc)
    try:
        sys.path.insert(0, str(ETL_DIR / "analysis"))
        from app_version import load_config as load_version_config, run as analyze_versions  # nạp muộn

        with connect(args.env_file) as conn:
            result = analyze_versions(conn, load_version_config())
            conn.commit()
        _step(steps, "alert", "success", started, input_name="app_version",
              rows_read=len(result["stats"]), rows_inserted=result["inserted"])
        print(f"  phiên bản ứng dụng (N5a): {len(result['stats'])} phiên bản đủ ngưỡng, {result['inserted']} cảnh báo mới")
        return 0
    except Exception as exc:  # noqa: BLE001 - ghi lỗi, không dừng vòng
        _step(steps, "alert", "failed", started, input_name="app_version", error=f"{type(exc).__name__}: {exc}")
        print("  phiên bản ứng dụng (N5a): LỖI", exc, file=sys.stderr)
        return 1


def run_quality(args: argparse.Namespace, run_id: str, summary: dict) -> int:
    """Kiểm tra chất lượng toàn kho, ghi dw.data_quality_log cùng run_id với vòng. Trả về 1 nếu lỗi, 0 nếu xong.

    Không ghi vào dw.etl_run_log: ràng buộc cột step của bảng đó chưa có giá trị cho bước này, và kết quả đã nằm
    trong data_quality_log. Lỗi được tính vào post_failures (vòng thành partial) và ghi trong pipeline_runs.jsonl.
    """
    try:
        sys.path.insert(0, str(ETL_DIR / "quality"))
        from check_quality import run_checks, run_extended_checks  # nạp muộn: lỗi ở bước này không chặn các bước trước
        from duplicate_rate import run as duplicate_by_period  # N5b: trùng nội dung theo nền tảng x tháng (dashboard 6)

        with connect(args.env_file) as conn:
            results = run_checks(conn, run_id=run_id)
            periods = duplicate_by_period(conn, run_id=run_id)
            collected = bool(summary.get("collectors_total"))   # vòng chỉ chấm điểm thì không xét nguồn trả 0
            results += run_extended_checks(conn, run_id, summary.get("empty_csv"), summary.get("csv_files", 0) if collected else 0)
            conn.commit()
        failed = {r["check_type"]: r["rows_failed"] for r in results if r["rows_failed"]}
        summary["quality"] = {"checks": len(results), "failed_rows": failed, "duplicate_periods": len(periods)}
        print(f"  kiểm tra chất lượng: {len(results)} kiểm tra, có lỗi ở {len(failed)} loại; "
              f"trùng nội dung theo kỳ: {len(periods)} dòng nền tảng x tháng")
        return 0
    except Exception as exc:  # noqa: BLE001 - ghi lỗi, không dừng vòng
        summary["quality"] = {"error": f"{type(exc).__name__}: {exc}"}
        print("  kiểm tra chất lượng: LỖI", exc, file=sys.stderr)
        return 1


DBT_RUNNER = ETL_DIR.parent / "dbt_dw" / "run_dbt.py"
SODA_RUNNER = ETL_DIR / "quality" / "soda" / "run_soda.py"


def run_dbt_step(args: argparse.Namespace, summary: dict) -> int:
    """Chạy dbt run && dbt test cho tầng dw_marts (tùy chọn). Bỏ qua an toàn nếu chưa cài dbt."""
    if not DBT_RUNNER.is_file():
        return 0
    try:
        sys.path.insert(0, str(DBT_RUNNER.parent))
        from run_dbt import find_dbt, run_dbt  # nạp muộn

        if find_dbt() is None:
            summary["dbt"] = "skipped (chưa cài dbt)"
            return 0
        rc = run_dbt(env_file=args.env_file)
        summary["dbt"] = "ok" if rc == 0 else f"failed ({rc})"
        return 0 if rc == 0 else 1
    except Exception as exc:  # noqa: BLE001
        summary["dbt"] = f"error: {type(exc).__name__}: {exc}"
        print("  dbt dw_marts: LỖI", exc, file=sys.stderr)
        return 1


def run_soda_step(args: argparse.Namespace, summary: dict) -> int:
    """Chạy Soda Core kiểm tra các bảng dw (tùy chọn). Bỏ qua an toàn nếu chưa cài soda-core-postgres."""
    if not SODA_RUNNER.is_file():
        return 0
    try:
        sys.path.insert(0, str(SODA_RUNNER.parent))
        from run_soda import run_soda  # nạp muộn

        if importlib.util.find_spec("soda") is None:
            summary["soda"] = "skipped (chưa cài soda-core-postgres)"
            return 0
        rc = run_soda(env_file=args.env_file)
        summary["soda"] = "ok" if rc == 0 else f"failed ({rc})"
        return 0 if rc == 0 else 1
    except Exception as exc:  # noqa: BLE001
        summary["soda"] = f"error: {type(exc).__name__}: {exc}"
        print("  Soda Core: LỖI", exc, file=sys.stderr)
        return 1


NEWS_WINDOW_DAYS = 45          # vòng đêm chỉ quét báo chí 45 ngày gần nhất; bài cũ đã có thì ON CONFLICT bỏ qua
YOUTUBE_TIMEOUT = 5400         # YouTube quét nhiều video, giãn cách 2 giây mỗi lần gọi nên cần lâu hơn collector kho
# Số video mỗi truy vấn: một lần search tốn 100 đơn vị hạn mức dù lấy 5 hay 50 video, nên lấy rộng hơn mặc định 5.
# Khoảng 24 truy vấn x 15 video, mỗi video vài trang bình luận: ước tính 3.000-4.500 / 10.000 đơn vị mỗi ngày.
YOUTUBE_PER_QUERY = 15
YOUTUBE_NO_KEY = 3             # mã thoát của youtube_collector.py khi chưa có YOUTUBE_API_KEY


def _targets(platform_ids: list[str]) -> list[str | None]:
    """Collector báo chí và YouTube chỉ nhận MỘT --only: chạy một lần cho tất cả, hoặc lần lượt từng nền tảng."""
    all_ids = [p["id"] for p in load_platforms()]
    return [None] if sorted(platform_ids) == sorted(all_ids) else list(platform_ids)


def context_dir(args: argparse.Namespace, stamp: str) -> Path:
    path = args.incoming.parent / "context_incoming" / stamp
    path.mkdir(parents=True, exist_ok=True)
    return path


def _enabled_targets(platform_ids: list[str], source: str, disabled: set[tuple[str, str]]) -> list[str | None]:
    """Như _targets nhưng bỏ nền tảng có nguồn bị tắt; khi có nền tảng bị tắt thì chạy theo từng nền tảng còn bật."""
    allowed = [p for p in platform_ids if (p, source) not in disabled]
    if len(allowed) == len(platform_ids):
        return _targets(platform_ids)
    return list(allowed)


def run_youtube(args: argparse.Namespace, platform_ids: list[str], out_dir: Path, stamp: str) -> list[dict]:
    """Thu bình luận YouTube TRƯỚC khi nạp ETL. Chỉ chép youtube_<nen_tang>.csv (12 cột chuẩn) vào out_dir để đi cùng
    Google Play và App Store qua raw -> clean -> dw; nhật ký video (khác cột) ở lại thư mục bối cảnh.
    Chưa có khóa thì bỏ qua, không tính là lỗi. Nền tảng có youtube_queries rỗng (MONKEY) được collector tự bỏ qua."""
    work = context_dir(args, stamp) / "youtube"
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    results: list[dict] = []
    for target in _enabled_targets(platform_ids, "youtube", getattr(args, "disabled", set())):
        command = [sys.executable, str(ETL_DIR / "collectors" / "youtube_collector.py"),
                   "--sleep", str(args.sleep), "--per-query", str(YOUTUBE_PER_QUERY), "--out", str(work)]
        if target:
            command += ["--only", target]
        item = {"collector": "youtube", "platform": target or "tat_ca"}
        clock = time.monotonic()
        try:
            done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=max(args.timeout, YOUTUBE_TIMEOUT), env=env)
            item["returncode"] = done.returncode
            tail = (done.stdout + done.stderr).strip().splitlines()
            item["tail"] = tail[-1][:300] if tail else ""
        except subprocess.TimeoutExpired:
            item.update(returncode=-1, tail="quá thời gian")
        item["seconds"] = round(time.monotonic() - clock, 1)
        if item["returncode"] == YOUTUBE_NO_KEY:
            print("  bỏ qua YouTube: chưa đặt YOUTUBE_API_KEY")
            return []
        print(f"  thu thập youtube    {item['platform']:<14} {'ok' if item['returncode'] == 0 else 'LỖI'}"
              f" ({item['seconds']} giây) {item['tail']}")
        results.append(item)
    for path in sorted(work.glob("youtube_*.csv")):
        if path.name != "youtube_videos_log.csv":
            (out_dir / path.name).write_bytes(path.read_bytes())
    return results


def run_news(args: argparse.Namespace, platform_ids: list[str], steps: list[dict], stamp: str) -> int:
    """Thu báo chí (Google News RSS và RSS chuyên mục giáo dục) NEWS_WINDOW_DAYS ngày gần nhất, nạp clean.news_article.
    Trả về số bước lỗi."""
    started = datetime.now(timezone.utc)
    since = (datetime.now(VN_TZ).date() - timedelta(days=NEWS_WINDOW_DAYS)).isoformat()
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    read = inserted = 0
    names: list[str] = []
    try:
        for target in _enabled_targets(platform_ids, "news", getattr(args, "disabled", set())):
            news_dir = context_dir(args, stamp) / "news" / (target or "tat_ca").replace(" ", "_")
            command = [sys.executable, str(ETL_DIR / "collectors" / "news_collector.py"),
                       "--since", since, "--sleep", str(args.sleep), "--out", str(news_dir)]
            if target:
                command += ["--only", target]
            done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=args.timeout, env=env)
            if done.returncode != 0:
                tail = (done.stderr or done.stdout or "").strip().splitlines()
                raise RuntimeError(tail[-1][:300] if tail else "collector báo chí lỗi")
            news_csv = news_dir / "news.csv"
            with connect(args.env_file) as conn:
                stats = load_news(conn, news_csv)
                conn.commit()
            read += stats.get("read") or 0
            inserted += stats.get("inserted") or 0
            names.append(f"{target or 'tat_ca'}/news.csv")
        _step(steps, "news", "success", started, input_name=", ".join(names)[:200],
              rows_read=read, rows_inserted=inserted)
        print(f"  báo chí (từ {since}): đọc {read}, {inserted} bài mới")
        return 0
    except Exception as exc:  # noqa: BLE001
        _step(steps, "news", "failed", started, error=f"{type(exc).__name__}: {exc}")
        print("  báo chí: LỖI", exc, file=sys.stderr)
        return 1


# ---------------------------------------------------------------- dữ liệu bối cảnh theo tháng / theo ngày
CONTEXT_DIR = project_root() / "data" / "raw" / "context"   # cùng chỗ với lần chạy tay; E3 đọc tệp ở đây
TRENDS_SINCE = "2019-01-01"    # khoảng > 5 năm thì Google Trends trả số theo THÁNG; giữ cố định để thang mốc ổn định
TRENDS_TIMEOUT = 2400          # pytrends nghỉ 15 giây giữa các yêu cầu và chờ lùi 60-120-240 giây khi bị 429
WIKI_TIMEOUT = 900
APP_INFO_TIMEOUT = 600


def last_complete_month(today: date) -> date:
    """Ngày đầu của tháng đã kết thúc gần nhất."""
    return (today.replace(day=1) - timedelta(days=1)).replace(day=1)


def monthly_due(latest: date | None, today: date) -> bool:
    """Nguồn theo tháng cần lấy khi kho chưa có tháng đã kết thúc gần nhất (bảng rỗng cũng tính là cần)."""
    return latest is None or latest < last_complete_month(today)


def latest_trends_month(conn) -> date | None:
    """Tháng ĐỦ (không phải tháng dở) mới nhất trong clean.trends_monthly; None khi bảng rỗng hoặc chưa có bảng."""
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('clean.trends_monthly') IS NOT NULL")
        if not cur.fetchone()[0]:
            return None
        cur.execute("SELECT max(month) FROM clean.trends_monthly WHERE NOT is_partial")
        return cur.fetchone()[0]


def _run_collector(script: str, extra: list[str], timeout: int) -> dict:
    """Gọi một collector qua dòng lệnh; trả về mã thoát, dòng cuối của đầu ra và thời gian chạy."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    command = [sys.executable, str(ETL_DIR / "collectors" / script), *extra]
    clock = time.monotonic()
    try:
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, env=env)
        tail = (done.stdout + done.stderr).strip().splitlines()
        result = {"returncode": done.returncode, "tail": tail[-1][:300] if tail else ""}
    except subprocess.TimeoutExpired:
        result = {"returncode": -1, "tail": "quá thời gian"}
    result["seconds"] = round(time.monotonic() - clock, 1)
    return result


def run_context_source(args: argparse.Namespace, steps: list[dict], step: str, script: str, extra: list[str],
                       timeout: int, csv_path: Path, load: Callable[[object, Path], dict]) -> int:
    """Một nguồn bối cảnh: chạy collector, nạp tệp nếu vừa được ghi trong lần này, ghi một bước nhật ký.

    Collector lỗi một phần nhưng vẫn ghi tệp (ví dụ một bài Wikipedia lỗi) thì vẫn nạp và ghi `partial`; không ghi
    được tệp mới thì KHÔNG nạp tệp cũ (tránh báo thành công giả) và ghi `failed`. Trả về số bước lỗi (0 hoặc 1)."""
    started = datetime.now(timezone.utc)
    result = _run_collector(script, extra, timeout)
    fresh = csv_path.is_file() and csv_path.stat().st_mtime >= started.timestamp() - 1
    label = f"{step:<8}"
    if not fresh:
        error = f"collector mã {result['returncode']}: {result['tail']}"
        _step(steps, step, "failed", started, input_name=csv_path.name, error=error[:500])
        print(f"  {label} LỖI ({result['seconds']} giây) {result['tail']}", file=sys.stderr)
        return 1
    try:
        with connect(args.env_file) as conn:
            stats = load(conn, csv_path)
            conn.commit()
    except Exception as exc:  # noqa: BLE001 - lỗi nạp một nguồn không làm hỏng vòng
        _step(steps, step, "failed", started, input_name=csv_path.name, error=f"{type(exc).__name__}: {exc}"[:500])
        print(f"  {label} LỖI khi nạp: {exc}", file=sys.stderr)
        return 1
    status = "success" if result["returncode"] == 0 else "partial"
    _step(steps, step, status, started, input_name=csv_path.name,
          rows_read=stats.get("read"), rows_inserted=stats.get("inserted"))
    print(f"  {label} {'ok' if status == 'success' else 'một phần'} ({result['seconds']} giây): "
          f"đọc {stats.get('read')}, thêm {stats.get('inserted')}, cập nhật {stats.get('updated', 0)}")
    return 0 if status == "success" else 1


def _load_trends_file(conn, path: Path) -> dict:
    return load_trends(conn, read_trends(path))


def _load_wiki_file(conn, path: Path) -> dict:
    return load_wiki_pageviews(conn, read_wiki_pageviews(path))


def _load_app_info_file(conn, path: Path) -> dict:
    developers = read_developers(path)
    result = update_platform_attributes(conn, developers)
    return {"read": len(developers), "inserted": 0, "updated": result["updated"]}


def run_context_sources(args: argparse.Namespace, steps: list[dict], today: date | None = None) -> int:
    """Thông tin ứng dụng mỗi đêm; Google Trends và Wikipedia khi đến hạn tháng. Trả về số bước lỗi."""
    today = today or datetime.now(VN_TZ).date()
    failures = run_context_source(
        args, steps, "app_info", "app_info_collector.py", ["--sleep", str(args.sleep), "--out", str(CONTEXT_DIR)],
        APP_INFO_TIMEOUT, CONTEXT_DIR / "app_info.csv", _load_app_info_file)
    try:
        with connect(args.env_file) as conn:
            trends_latest, wiki_latest = latest_trends_month(conn), latest_wiki_month(conn)
    except Exception as exc:  # noqa: BLE001 - không đọc được kho thì coi như cần lấy
        print(f"  không đọc được tháng mới nhất ({type(exc).__name__}); lấy lại cả hai nguồn tháng", file=sys.stderr)
        trends_latest = wiki_latest = None
    month = f"{last_complete_month(today):%m/%Y}"
    if getattr(args, "refresh_context", False) or monthly_due(trends_latest, today):
        failures += run_context_source(
            args, steps, "trends", "trends_collector.py", ["--since", TRENDS_SINCE, "--out", str(CONTEXT_DIR)],
            TRENDS_TIMEOUT, CONTEXT_DIR / "trends_monthly.csv", _load_trends_file)
    else:
        print(f"  trends   bỏ qua: kho đã có tháng {month}")
    if getattr(args, "refresh_context", False) or monthly_due(wiki_latest, today):
        failures += run_context_source(
            args, steps, "wiki", "wiki_pageviews_collector.py", ["--sleep", str(args.sleep), "--out", str(CONTEXT_DIR)],
            WIKI_TIMEOUT, CONTEXT_DIR / "wiki_pageviews_monthly.csv", _load_wiki_file)
    else:
        print(f"  wiki     bỏ qua: kho đã có tháng {month}")
    return failures


def save_run_steps(args: argparse.Namespace, run_id: str, steps: list[dict]) -> None:
    """Ghi các bước vào dw.etl_run_log. Thiếu bảng hoặc không nối được CSDL thì chỉ cảnh báo, nhật ký JSONL vẫn đủ.
    CSDL chưa áp migration 0008 thì từ chối bước bối cảnh (trends, wiki, app_info): ghi lại các bước còn lại để
    không mất cả vòng."""
    try:
        with connect(args.env_file) as conn:
            write_steps(conn, run_id, steps)
            conn.commit()
        return
    except Exception as exc:  # noqa: BLE001
        print(f"Cảnh báo: chưa ghi được dw.etl_run_log ({type(exc).__name__}: {exc})", file=sys.stderr)
    base = [s for s in steps if s["step"] not in CONTEXT_STEPS]
    if len(base) == len(steps) or not base:
        return
    try:
        with connect(args.env_file) as conn:
            write_steps(conn, run_id, base)
            conn.commit()
        print("  đã ghi các bước còn lại, bỏ bước bối cảnh (chạy migration 0008 để ghi đủ)", file=sys.stderr)
    except Exception as exc:  # noqa: BLE001
        print(f"Cảnh báo: vẫn chưa ghi được dw.etl_run_log ({type(exc).__name__}: {exc})", file=sys.stderr)


# ---------------------------------------------------------------- một vòng
def run_cycle(args: argparse.Namespace) -> int:
    all_ids = [p["id"] for p in load_platforms()]
    platform_ids = args.only or all_ids
    unknown = [p for p in platform_ids if p not in all_ids]
    if unknown:
        print(f"Nền tảng không có trong config/platforms.yml: {', '.join(unknown)}", file=sys.stderr)
        return 2

    lock = acquire_lock()
    if lock is None:
        print("Đang có vòng khác chạy (pipeline.lock còn mới). Bỏ qua vòng này.", file=sys.stderr)
        return 4

    started = datetime.now(timezone.utc)
    clock = time.monotonic()
    entry: dict = {"run_id": uuid.uuid4().hex[:12], "started_at": started.isoformat(),
                   "dry_run": args.dry_run, "platforms": platform_ids, "count": args.count,
                   "status": "running"}
    summary: dict = {}
    steps: list[dict] = []
    try:
        stamp = datetime.now(VN_TZ).strftime("%Y%m%d_%H%M%S")
        out_dir = args.incoming / stamp
        if args.skip_collect:
            # chỉ nạp các tệp có sẵn: lấy mọi CSV trong thư mục incoming
            files = sorted(args.incoming.rglob("*.csv"))
            collector_results: list[dict] = []
        else:
            out_dir.mkdir(parents=True, exist_ok=True)
            print(f"Thu thập {len(platform_ids)} nền tảng, mỗi nền tảng tối đa {args.count} đánh giá mỗi kho:")
            args.disabled = disabled_sources(args.env_file)
            collector_results = run_collectors(platform_ids, out_dir, args.count, args.sleep, args.timeout,
                                               args.disabled)
            if args.with_context and not args.dry_run:
                collector_results += run_youtube(args, platform_ids, out_dir, stamp)
            files = sorted(out_dir.glob("*.csv"))
        failed = sum(1 for r in collector_results if r["returncode"] != 0)
        # collector thoát mã 0 nhưng CSV rỗng (ví dụ nguồn cấp RSS của Apple trả 0 mục): báo rõ, không im lặng
        csv_rows = {path.name: count_csv_rows(path) for path in files}
        empty_files = sorted(name for name, n in csv_rows.items() if n == 0)
        summary.update(collectors_total=len(collector_results), collectors_failed=failed,
                       csv_files=len(files), csv_rows=csv_rows, empty_csv=empty_files)
        if empty_files:
            print(f"Cảnh báo: {len(empty_files)} tệp CSV không có dòng nào (nguồn trả rỗng): {', '.join(empty_files)}")
        entry["collectors"] = collector_results

        if not args.skip_collect and collector_results and failed == len(collector_results):
            raise RuntimeError("Mọi collector đều lỗi: không có dữ liệu mới để nạp (kiểm tra mạng hoặc nguồn bị chặn)")

        _step(steps, "collect", "dry_run" if args.dry_run else ("partial" if failed else "success"), started,
              rows_read=len(collector_results), rows_dropped=failed)
        raw_inserted = raw_read = 0
        etl_started = datetime.now(timezone.utc)
        with connect(args.env_file) as conn:
            for path in files:
                stats = load_raw(conn, path)
                raw_read += stats["read"]
                raw_inserted += stats["inserted"]
            clean_stats = load_clean(conn)
            dw_stats = load_dw(conn)
            if args.dry_run:
                conn.rollback()
            else:
                conn.commit()
        summary.update(raw_read=raw_read, raw_inserted=raw_inserted, clean_inserted=clean_stats["inserted"],
                       clean_dropped_empty=clean_stats["dropped_empty"], fact_inserted=dw_stats["inserted"],
                       fact_total=dw_stats["fact_total"])
        etl_status = "dry_run" if args.dry_run else "success"
        _step(steps, "raw", etl_status, etl_started, rows_read=raw_read, rows_inserted=raw_inserted)
        _step(steps, "clean", etl_status, etl_started, rows_inserted=clean_stats["inserted"],
              rows_dropped=clean_stats["dropped_empty"])
        _step(steps, "dw", etl_status, etl_started, rows_read=dw_stats["fact_total"], rows_inserted=dw_stats["inserted"])
        extra_failures = 0
        if not args.dry_run:
            if not args.no_post:
                print("Bước sau ETL:")
                extra_failures += run_post_steps(args, steps)
            if args.with_context:
                print("Dữ liệu bối cảnh:")
                extra_failures += run_news(args, platform_ids, steps, stamp)
                extra_failures += run_context_sources(args, steps)
            if not args.no_post:
                extra_failures += run_quality(args, entry["run_id"], summary)
                extra_failures += run_dbt_step(args, summary)
                extra_failures += run_soda_step(args, summary)
        summary["post_failures"] = extra_failures
        entry["status"] = "dry_run" if args.dry_run else ("partial" if failed or extra_failures else "success")
        entry["summary"] = summary
        code = 0
    except Exception as exc:  # ghi nhật ký rồi báo lỗi rõ ràng, không nuốt lỗi
        entry["status"] = "failed"
        entry["error"] = f"{type(exc).__name__}: {exc}"
        entry["summary"] = summary
        print("LỖI:", entry["error"], file=sys.stderr)
        code = 1
    finally:
        entry["finished_at"] = datetime.now(timezone.utc).isoformat()
        entry["seconds"] = round(time.monotonic() - clock, 1)
        append_log(entry)
        if steps and not args.dry_run:   # vòng chạy thử không để lại dấu vết trong CSDL
            save_run_steps(args, entry["run_id"], steps)
        lock.unlink(missing_ok=True)

    print(f"Trạng thái: {entry['status']} ({entry['seconds']} giây). Tóm tắt: "
          f"{json.dumps(summary, ensure_ascii=False)}")
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Một vòng pipeline: thu thập, ETL, ghi nhật ký")
    parser.add_argument("--only", action="append", metavar="ID",
                        help="Chỉ chạy nền tảng này (lặp lại được); mặc định tất cả nền tảng trong platforms.yml")
    parser.add_argument("--count", type=int, default=100, help="Số đánh giá mỗi nền tảng mỗi kho (mặc định 100)")
    parser.add_argument("--sleep", type=float, default=2.0, help="Giây nghỉ giữa các lần gọi nguồn (tối thiểu 2)")
    parser.add_argument("--timeout", type=int, default=900, help="Giây tối đa cho mỗi lần gọi collector")
    parser.add_argument("--incoming", type=Path, default=project_root() / "data" / "raw" / "incoming",
                        help="Thư mục chứa CSV thu thập theo từng vòng (ngoài Git)")
    parser.add_argument("--skip-collect", action="store_true", help="Không thu thập, chỉ nạp CSV có sẵn trong incoming")
    parser.add_argument("--dry-run", action="store_true", help="Chạy thử, hoàn tác ETL, vòng không tính vào bằng chứng")
    parser.add_argument("--env-file", type=Path, default=None, help="Tệp .env chứa POSTGRES_*")
    parser.add_argument("--no-post", action="store_true",
                        help="Không chấm M1, không dựng fact_platform_period và không sinh cảnh báo sau khi nạp")
    parser.add_argument("--with-context", action="store_true",
                        help="Thu thập thêm YouTube (nếu có YOUTUBE_API_KEY), báo chí 45 ngày gần nhất, thông tin ứng "
                             "dụng, và Google Trends cùng Wikipedia khi đến hạn tháng")
    parser.add_argument("--refresh-context", action="store_true",
                        help="Cùng --with-context: lấy lại Google Trends và Wikipedia dù kho đã có tháng gần nhất")
    parser.add_argument("--report", action="store_true", help="In bằng chứng tự chạy liên tiếp rồi thoát")
    parser.add_argument("--min-days", type=int, default=3, help="Số ngày liên tiếp tối thiểu khi --report (mặc định 3)")
    args = parser.parse_args(argv)

    if args.sleep < 2:
        parser.error("--sleep phải từ 2 giây trở lên (docs/dao_duc_phap_ly.md)")
    if args.count < 1:
        parser.error("--count phải lớn hơn 0")
    if args.report:
        return print_report(args.min_days)
    return run_cycle(args)


if __name__ == "__main__":
    raise SystemExit(main())
