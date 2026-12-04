"""D8: chấm bộ 10 câu của chatbot. Đáp án đúng lấy bằng cách chạy sql_dap_an trên kho ngay lúc chấm.

Chấm tự động: câu hỏi số thì câu trả lời phải chứa một số lệch không quá dung_sai; câu so sánh thì tên đúng phải đi
liền với "cao hơn" hoặc "tích cực hơn"; câu xếp hạng thì tên đúng phải đứng trước các tên khác. Người chấm vẫn phải
đọc lại từng câu trả lời trong tệp kết quả.

    python src/backend/eval/cham_d8.py [--tang 1|2|ca-hai] [--out data/ml/d8_ket_qua.json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src" / "etl"))

from run_d8 import load_questions  # noqa: E402

GROUP_NAMES = ("quốc tế", "trong nước")


def numbers(text: str) -> list[float]:
    """Số trong câu trả lời tiếng Việt: 1.253 là một nghìn hai trăm, 38,9 là số thập phân; bỏ ngày tháng."""
    text = re.sub(r"\b\d{1,2}/\d{1,2}/\d{4}\b|\b\d{1,2}/\d{4}\b", " ", text)
    out = []
    for token in re.findall(r"[-−–]?\d[\d.,]*", text):
        token = token.rstrip(".,").replace("−", "-").replace("–", "-")
        if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", token):
            token = token.replace(".", "")
        try:
            out.append(float(token.replace(",", ".")))
        except ValueError:
            pass
    return out


def judge(gold, answer: str, tolerance: float, names: list[str], kind: str = "") -> bool:
    low = answer.lower().replace("*", "")
    if isinstance(gold, str):
        pool = list(GROUP_NAMES) if gold.lower() in GROUP_NAMES else names
        positions = {n: low.find(n.lower()) for n in pool if n.lower() in low}
        target = positions.get(next((n for n in pool if n.lower() == gold.lower()), gold))
        if target is None:
            return False
        if gold.lower() in GROUP_NAMES or kind.startswith("so_sanh"):   # câu so sánh nhắc cả hai tên
            others = "|".join(re.escape(n.lower()) for n in pool if n.lower() != gold.lower())
            same = rf"(?:(?!{others}).){{0,80}}?(?:cao hơn|tích cực hơn)"
            return any(re.search(re.escape(gold.lower()) + same, line) for line in low.split("\n"))
        return target == min(positions.values())
    value = float(gold)
    return any(abs(n - value) <= tolerance or abs(abs(n) - abs(value)) <= tolerance for n in numbers(answer))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chấm bộ 10 câu chatbot (D8)")
    parser.add_argument("--tang", choices=["1", "2", "ca-hai"], default="ca-hai")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "ml" / "d8_ket_qua.json")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    from app.core.config import get_settings
    from app.services.chat_agent import ChatAgent
    from app.services.chatbot import Responder, Store
    from app.services.llm import LLMChain, providers_from_settings
    from common import connect

    settings = get_settings()
    tiers = ["1", "2"] if args.tang == "ca-hai" else [args.tang]
    rows = []
    with connect() as conn:
        conn.read_only = True
        names = Store(conn).platform_names()
        for q in load_questions():
            with conn.cursor() as cur:
                cur.execute(q["sql_dap_an"])
                gold = cur.fetchone()[0]
            gold = gold if isinstance(gold, str) else float(gold)
            item = {"id": q["id"], "cau_hoi": q["cau_hoi"], "dap_an": gold}
            for tier in tiers:
                if tier == "1":
                    answer = Responder(Store(conn)).answer(q["cau_hoi"]).answer
                    extra = {}
                else:
                    result = ChatAgent(Store(conn), LLMChain(providers_from_settings(settings))).answer(q["cau_hoi"])
                    answer = result.answer
                    extra = {"che_do": result.mode, "mo_hinh": result.model, "cong_cu": result.tools_used,
                             "ly_do_lui": result.fallback_reason, "sql": result.sql}
                    conn.rollback()
                    conn.read_only = True
                item[f"tang_{tier}"] = {"dung": judge(gold, answer, q["dung_sai"], names, q["loai"]), "tra_loi": answer, **extra}
            rows.append(item)
            print(f"{q['id']} đáp án={gold} | " + " | ".join(f"tầng {t}: {'ĐÚNG' if item['tang_' + t]['dung'] else 'SAI'}" for t in tiers))
            for tier in tiers:
                info = item[f"tang_{tier}"]
                print(f"    T{tier} {info.get('che_do', '')} {info.get('cong_cu', '')}: {info['tra_loi'][:230].replace(chr(10), ' ')}")
    score = {t: sum(r[f"tang_{t}"]["dung"] for r in rows) for t in tiers}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"run_at": datetime.now(timezone.utc).isoformat(), "diem": score, "cau": rows},
                                   ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("Điểm:", {f"tầng {t}": f"{s}/{len(rows)}" for t, s in score.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
