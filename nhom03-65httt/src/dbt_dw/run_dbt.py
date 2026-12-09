"""Chạy dbt-postgres bản gọn (dbt run + dbt test) cho tầng dw_marts.

Không đụng vào các bảng do Alembic quản lý (01-12); chỉ đọc source từ `dw` và tạo view ở `dw_marts`.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

DBT_DIR = Path(__file__).resolve().parent
ROOT_DIR = DBT_DIR.parents[1]
sys.path.insert(0, str(ROOT_DIR / "src" / "etl"))

from common import read_env_file  # noqa: E402


def build_dbt_env(env_file: Path | None = None) -> dict[str, str]:
    env = dict(os.environ)
    file_values = read_env_file(env_file or (ROOT_DIR / ".env"))
    for key in ("POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"):
        if not env.get(key) and file_values.get(key):
            env[key] = file_values[key]
    env["DBT_PROFILES_DIR"] = str(DBT_DIR)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def find_dbt() -> str | None:
    """Tìm lệnh dbt trên PATH, rồi đến thư mục cài đặt của chính trình Python đang chạy (venv chưa kích hoạt)."""
    found = shutil.which("dbt")
    if found:
        return found
    scripts = Path(sys.executable).resolve().parent
    for name in ("dbt.exe", "dbt"):
        candidate = scripts / name
        if candidate.is_file():
            return str(candidate)
    return None


def run_dbt(env_file: Path | None = None, docs: bool = False) -> int:
    dbt_bin = find_dbt()
    if not dbt_bin:
        print("Bỏ qua dbt: chưa cài đặt lệnh `dbt` (xem src/dbt_dw/README.md).")
        return 0
    env = build_dbt_env(env_file)
    commands = [
        [dbt_bin, "run", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)],
        [dbt_bin, "test", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)],
    ]
    if docs:
        commands.append([dbt_bin, "docs", "generate", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)])

    for cmd in commands:
        done = subprocess.run(cmd, env=env, text=True, encoding="utf-8", errors="replace")
        if done.returncode != 0:
            return done.returncode
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chạy dbt-postgres cho tầng dw_marts")
    parser.add_argument("--env-file", type=Path, default=None, help="Đường dẫn tệp .env chứa POSTGRES_*")
    parser.add_argument("--docs", action="store_true", help="Sinh thêm tài liệu lineage (dbt docs generate)")
    args = parser.parse_args(argv)
    return run_dbt(env_file=args.env_file, docs=args.docs)


if __name__ == "__main__":
    raise SystemExit(main())
