"""Chạy kiểm tra chất lượng dữ liệu tự động trên schema `dw` bằng Soda Core (soda-core-postgres).

Bỏ qua an toàn (trả về 0) nếu chưa cài `soda-core-postgres` để không làm gián đoạn pipeline hiện tại.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from pathlib import Path

SODA_DIR = Path(__file__).resolve().parent
ETL_DIR = SODA_DIR.parents[1]
ROOT_DIR = ETL_DIR.parents[1]
sys.path.insert(0, str(ETL_DIR))

from common import read_env_file  # noqa: E402


def load_soda_env(env_file: Path | None = None) -> None:
    file_values = read_env_file(env_file or (ROOT_DIR / ".env"))
    defaults = {
        "POSTGRES_HOST": "127.0.0.1",
        "POSTGRES_PORT": "5432",
        "POSTGRES_USER": "eduvision",
        "POSTGRES_DB": "eduvision",
    }
    for key in ("POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"):
        if not os.environ.get(key):
            val = file_values.get(key) or defaults.get(key, "")
            if val:
                os.environ[key] = val


def run_soda(env_file: Path | None = None) -> int:
    if importlib.util.find_spec("soda") is None:
        print("Bỏ qua Soda Core: chưa cài `soda-core-postgres` (xem src/etl/quality/soda/README.md).")
        return 0
    from soda.scan import Scan  # type: ignore[import-not-found]

    load_soda_env(env_file)
    scan = Scan()
    scan.set_data_source_name("eduvision_dw")
    scan.add_configuration_yaml_file(str(SODA_DIR / "configuration.yml"))
    scan.add_sodacl_yaml_file(str(SODA_DIR / "checks.yml"))
    exit_code = scan.execute()
    print(scan.get_logs_text())
    return int(exit_code)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chạy Soda Core kiểm tra chất lượng kho dữ liệu dw")
    parser.add_argument("--env-file", type=Path, default=None, help="Đường dẫn tệp .env chứa POSTGRES_*")
    args = parser.parse_args(argv)
    return run_soda(env_file=args.env_file)


if __name__ == "__main__":
    raise SystemExit(main())
