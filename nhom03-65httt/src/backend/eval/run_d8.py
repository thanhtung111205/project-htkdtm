"""Chạy bộ 10 câu hỏi đánh giá chatbot (D8) và tính đáp án trực tiếp từ sql_dap_an trên kho thật.

Chạy từ thư mục gốc `nhom03-65httt`:
    python src/backend/eval/run_d8.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
ETL_DIR = ROOT / "src" / "etl"
if str(ETL_DIR) not in sys.path:
    sys.path.insert(0, str(ETL_DIR))

from common import connect  # noqa: E402

DEFAULT_YAML = Path(__file__).resolve().parent / "chatbot_questions.yaml"


def load_questions(yaml_path: Path = DEFAULT_YAML) -> list[dict]:
    """Đọc danh sách câu hỏi từ YAML và kiểm tra trường bắt buộc."""
    payload = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    questions = payload.get("questions") or []
    required = {"id", "loai", "cau_hoi", "sql_dap_an", "dung_sai"}
    for q in questions:
        missing = required - q.keys()
        if missing:
            raise ValueError(f"Câu {q.get('id')} thiếu trường: {sorted(missing)}")
    return questions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chạy sql_dap_an của bộ câu hỏi D8 trên PostgreSQL")
    parser.add_argument("--yaml", type=Path, default=DEFAULT_YAML)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    questions = load_questions(args.yaml)
    with connect() as conn:
        conn.read_only = True
        with conn.cursor() as cur:
            for q in questions:
                cur.execute(q["sql_dap_an"])
                row = cur.fetchone()
                if not row or row[0] is None:
                    raise RuntimeError(f"{q['id']} trả rỗng hoặc NULL")
                print(f"{q['id']} [{q['loai']}] (dung_sai={q['dung_sai']}): {q['cau_hoi']} -> {row[0]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
