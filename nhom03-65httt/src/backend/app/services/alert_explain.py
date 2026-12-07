"""Giải thích nguyên nhân có thể của một cảnh báo (vì sao chỉ số xấu đi).

Bước 1 (luôn chạy, không cần LLM): so 30 ngày đến ngày phát hiện với 90 ngày trước đó trên cùng nền tảng:
số đánh giá, Sentiment Index, tỷ lệ 1 đến 2 sao, tỷ lệ tiêu cực theo từng khía cạnh (ABSA), và trích vài đánh giá
tiêu cực thật của khía cạnh tăng mạnh nhất làm bằng chứng.
Bước 2 (nếu có khóa LLM): LLM viết đoạn giải thích chỉ từ các số ở bước 1; số nào không truy được về bước 1 thì bỏ
câu trả lời LLM và dùng đoạn văn theo quy tắc. Kết quả là tương quan để gợi ý rà soát, không khẳng định nhân quả.
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from app.services.chat_agent import verify_numbers
from app.services.chatbot import clean_quote, num
from app.services.llm import LLMChain, LLMUnavailable

CURRENT_DAYS = 30
BASELINE_DAYS = 90
MIN_MENTIONS = 10          # khía cạnh có ít lượt nhắc hơn trong 30 ngày thì không xét là nguyên nhân
LLM_BUDGET_SECONDS = 15
# Giới hạn cứng theo đồng hồ: timeout của urllib tính cho từng lần đọc socket, nhà cung cấp trả nhỏ giọt có thể kéo
# một lần gọi tới hàng phút. Quá mốc thì dùng đoạn văn theo quy tắc (lời gọi LLM chạy nốt ở nền rồi bị bỏ).
LLM_HARD_LIMIT_SECONDS = 18.0

ASPECT_VI = {"Technical": "lỗi kỹ thuật", "Academic": "nội dung học", "Customer Service": "chăm sóc khách hàng",
             "Pricing": "giá, gói cước", "Other": "khác"}

METRIC_VI = {"aspect_negative_rate": "tỷ lệ tiêu cực của một khía cạnh vượt ngưỡng",
             "forecast_sentiment_drop": "dự báo Sentiment Index giảm mạnh",
             "share_of_voice_drop": "thị phần thảo luận giảm",
             "app_version_negative_rate": "một phiên bản ứng dụng bị chấm 1 đến 2 sao nhiều bất thường"}

SYSTEM_PROMPT = """Bạn là chuyên viên phân tích của EduVision BI. Viết 3 đến 5 câu tiếng Việt giải thích nguyên nhân CÓ THỂ
của cảnh báo, chỉ dựa trên dữ liệu JSON người dùng gửi:
- Câu 1: cảnh báo là gì, giá trị so với ngưỡng (dùng đúng chuỗi gia_tri, nguong và vuot_nguong_pct; không phóng đại kiểu
  "gấp nhiều lần").
- Câu 2: so 30 ngày gần nhất với 90 ngày trước đó của cả nền tảng (Sentiment Index là điểm, KHÔNG có dấu %; tỷ lệ 1 đến 2
  sao có %). Nếu xu_huong_nen_tang.tong_the là "tốt lên" hoặc "gần như không đổi" thì nói rõ vấn đề nằm ở phạm vi hẹp
  (phiên bản hoặc khía cạnh), không phải toàn nền tảng.
- Câu 3: khía cạnh có tỷ lệ tiêu cực tăng mạnh nhất (kèm số trước và sau), là hướng cần rà soát. Không có khía cạnh tăng
  thì nói vậy.
- Nếu có danh_gia_mau thì trích nguyên văn 1 câu trong ngoặc kép “...”. Không tự viết câu trích.
- Câu cuối: đây là tương quan để gợi ý rà soát, chưa khẳng định nhân quả.
- Chỉ dùng số có trong dữ liệu, giữ đúng cách làm tròn; số thập phân dùng dấu phẩy. Không bịa nguyên nhân ngoài dữ liệu.
  Không nhắc tên trường dữ liệu kỹ thuật. Được dùng **đậm** cho tên khía cạnh."""


@dataclass
class Explanation:
    alert_key: int
    text: str
    mode: str                       # llm hoặc quy_tac
    model: str | None = None
    facts: dict[str, Any] = field(default_factory=dict)
    fallback_reason: str | None = None


def _rows(conn, sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [c.name for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def _pct(part: int, whole: int) -> float | None:
    return round(100.0 * part / whole, 1) if whole else None


def gather_facts(conn, alert_key: int) -> dict[str, Any] | None:
    """Số liệu so sánh quanh cảnh báo; None nếu không có cảnh báo này."""
    alert = _rows(conn, """
        SELECT a.alert_key, a.platform_key, p.platform_name, asp.aspect_name, a.metric_name,
               a.metric_value::float AS metric_value, a.threshold::float AS threshold, t.full_date AS detected_date,
               a.recommended_action
        FROM dw.fact_alert a
        JOIN dw.dim_platform p ON p.platform_key = a.platform_key
        JOIN dw.dim_time t ON t.time_key = a.time_key
        LEFT JOIN dw.dim_aspect asp ON asp.aspect_key = a.aspect_key
        WHERE a.alert_key = %(k)s""", {"k": alert_key})
    if not alert:
        return None
    a = alert[0]
    end: date = a["detected_date"]
    cur_start = end - timedelta(days=CURRENT_DAYS - 1)
    base_start = cur_start - timedelta(days=BASELINE_DAYS)
    params = {"p": a["platform_key"], "cs": cur_start, "end": end, "bs": base_start}

    overall = _rows(conn, """
        SELECT (t.full_date >= %(cs)s) AS is_cur, count(*)::int AS n,
               count(*) FILTER (WHERE s.sentiment_label = 'tich_cuc')::int AS pos,
               count(*) FILTER (WHERE s.sentiment_label = 'tieu_cuc')::int AS neg,
               count(*) FILTER (WHERE s.sentiment_label IS NOT NULL)::int AS labelled,
               count(*) FILTER (WHERE f.rating IS NOT NULL)::int AS rated,
               count(*) FILTER (WHERE f.rating <= 2)::int AS low
        FROM dw.fact_review f
        JOIN dw.dim_time t ON t.time_key = f.time_key
        LEFT JOIN dw.v_review_enriched s ON s.review_key = f.review_key
        WHERE f.platform_key = %(p)s AND t.full_date BETWEEN %(bs)s AND %(end)s
        GROUP BY 1""", params)
    windows = {}
    for r in overall:
        windows["ky_hien_tai" if r["is_cur"] else "ky_truoc"] = {
            "so_danh_gia": r["n"],
            "sentiment_index": round(100.0 * (r["pos"] - r["neg"]) / r["labelled"], 1) if r["labelled"] else None,
            "ty_le_1_2_sao_pct": _pct(r["low"], r["rated"]),
        }

    aspect_rows = _rows(conn, """
        SELECT d.aspect_name, (t.full_date >= %(cs)s) AS is_cur, count(*)::int AS mentions,
               count(*) FILTER (WHERE x.sentiment_label = 'tieu_cuc')::int AS neg
        FROM dw.fact_review_aspect x
        JOIN dw.dim_aspect d ON d.aspect_key = x.aspect_key
        JOIN dw.dim_time t ON t.time_key = x.time_key
        WHERE x.platform_key = %(p)s AND t.full_date BETWEEN %(bs)s AND %(end)s AND d.aspect_name <> 'Other'
        GROUP BY 1, 2""", params)
    by_aspect: dict[str, dict[str, Any]] = {}
    for r in aspect_rows:
        item = by_aspect.setdefault(r["aspect_name"], {"khia_canh": ASPECT_VI.get(r["aspect_name"], r["aspect_name"]),
                                                       "luot_nhac_ky_hien_tai": 0})
        rate = _pct(r["neg"], r["mentions"])
        if r["is_cur"]:
            item["luot_nhac_ky_hien_tai"] = r["mentions"]
            item["ty_le_tieu_cuc_hien_tai_pct"] = rate
        else:
            item["ty_le_tieu_cuc_ky_truoc_pct"] = rate
    aspects = []
    for name, item in by_aspect.items():
        now, before = item.get("ty_le_tieu_cuc_hien_tai_pct"), item.get("ty_le_tieu_cuc_ky_truoc_pct")
        if now is None or item["luot_nhac_ky_hien_tai"] < MIN_MENTIONS:
            continue
        item["thay_doi_diem_pct"] = None if before is None else round(now - before, 1)
        item["_name"] = name
        aspects.append(item)
    aspects.sort(key=lambda i: (i["thay_doi_diem_pct"] is not None, i["thay_doi_diem_pct"] or 0,
                                i["ty_le_tieu_cuc_hien_tai_pct"]), reverse=True)
    if a["aspect_name"] and a["aspect_name"] != "Other":   # cảnh báo theo khía cạnh: khía cạnh đó lên đầu
        aspects.sort(key=lambda i: i["_name"] != a["aspect_name"])

    focus = aspects[0]["_name"] if aspects else None
    kind, _, version = a["metric_name"].partition(":")
    if version:   # cảnh báo theo phiên bản: lấy đánh giá 1 đến 2 sao của đúng phiên bản đó
        sample_sql = """
            SELECT r.text FROM dw.v_review_filter v
            JOIN clean.review_text r ON r.review_key = v.review_key
            WHERE v.platform_name = %(pn)s AND v.app_version = %(v)s AND v.rating <= 2
            ORDER BY v.full_date DESC, v.thumbs_up DESC LIMIT 40"""
    elif focus:   # khía cạnh tăng tiêu cực mạnh nhất: đánh giá tiêu cực về khía cạnh đó, ưu tiên 1 đến 2 sao
        sample_sql = """
            SELECT r.text FROM dw.fact_review_aspect x
            JOIN dw.dim_aspect d ON d.aspect_key = x.aspect_key
            JOIN dw.dim_time t ON t.time_key = x.time_key
            JOIN dw.fact_review f ON f.review_key = x.review_key
            JOIN clean.review_text r ON r.review_key = x.review_key
            WHERE x.platform_key = %(p)s AND d.aspect_name = %(a)s AND x.sentiment_label = 'tieu_cuc'
              AND t.full_date BETWEEN %(cs)s AND %(end)s
            ORDER BY (f.rating <= 2) DESC NULLS LAST, t.full_date DESC LIMIT 40"""
    else:
        sample_sql = """
            SELECT r.text FROM dw.fact_review f
            JOIN dw.dim_time t ON t.time_key = f.time_key
            JOIN clean.review_text r ON r.review_key = f.review_key
            WHERE f.platform_key = %(p)s AND f.rating <= 2 AND t.full_date BETWEEN %(cs)s AND %(end)s
            ORDER BY t.full_date DESC LIMIT 40"""
    quotes = []
    for r in _rows(conn, sample_sql, {**params, "a": focus, "pn": a["platform_name"], "v": version}):
        q = clean_quote(r["text"])
        if q and q not in quotes:
            quotes.append(q)
        if len(quotes) >= 2:
            break

    is_points = kind == "forecast_sentiment_drop"          # mức giảm SI dự báo (điểm); các loại khác là tỷ lệ
    # Làm tròn nửa lên như giao diện (toFixed), tránh 0,3125 hiện 31,3% trên thẻ nhưng 31,2% trong giải thích.
    half_up = lambda v: round(v + 1e-9, 1)
    shown = (lambda v: f"{num(half_up(v))} điểm") if is_points else (lambda v: f"{num(half_up(v * 100))}%")
    now_w, before_w = windows.get("ky_hien_tai", {}), windows.get("ky_truoc", {})
    trend = None
    if now_w.get("sentiment_index") is not None and before_w.get("sentiment_index") is not None:
        diff = round(now_w["sentiment_index"] - before_w["sentiment_index"], 1)
        trend = {"si_thay_doi_diem": diff,
                 "tong_the": "xấu đi" if diff < -5 else "tốt lên" if diff > 5 else "gần như không đổi"}
    return {
        "canh_bao": {
            "nen_tang": a["platform_name"],
            "loai": METRIC_VI.get(kind, a["metric_name"]),
            "phien_ban": version or None,
            "khia_canh": ASPECT_VI.get(a["aspect_name"]) if a["aspect_name"] else None,
            "gia_tri": shown(a["metric_value"]), "nguong": shown(a["threshold"]),
            "vuot_nguong_pct": round(100.0 * (a["metric_value"] / a["threshold"] - 1), 1) if a["threshold"] else None,
            "ngay_phat_hien": f"{end:%d/%m/%Y}",
            "hanh_dong_de_xuat": a["recommended_action"],
        },
        "ky_hien_tai": {"tu": f"{cur_start:%d/%m/%Y}", "den": f"{end:%d/%m/%Y}", **windows.get("ky_hien_tai", {})},
        "ky_truoc": {"tu": f"{base_start:%d/%m/%Y}", "den": f"{cur_start - timedelta(days=1):%d/%m/%Y}",
                     **windows.get("ky_truoc", {})},
        "so_ngay": {"ky_hien_tai": CURRENT_DAYS, "ky_truoc": BASELINE_DAYS},
        "xu_huong_nen_tang": trend,
        "khia_canh": [{k: v for k, v in i.items() if not k.startswith("_")} for i in aspects],
        "danh_gia_mau": quotes,
    }


def rule_text(facts: dict[str, Any]) -> str:
    """Đoạn giải thích theo quy tắc, dùng khi không có LLM hoặc LLM trả số không có nguồn."""
    c, now, before = facts["canh_bao"], facts["ky_hien_tai"], facts["ky_truoc"]
    lines = [f"Cảnh báo **{c['nen_tang']}** ngày {c['ngay_phat_hien']}: {c['loai']}"
             + (f" (phiên bản {c['phien_ban']})" if c.get("phien_ban") else "")
             + (f", khía cạnh {c['khia_canh']}" if c.get("khia_canh") else "")
             + (f", giá trị {c['gia_tri']} so với ngưỡng {c['nguong']}" if c.get("gia_tri") else "") + "."]
    if now.get("so_danh_gia"):
        part = f"30 ngày gần nhất có {num(now['so_danh_gia'], 0)} đánh giá"
        if now.get("sentiment_index") is not None and before.get("sentiment_index") is not None:
            part += f", Sentiment Index {num(now['sentiment_index'])} (90 ngày trước đó: {num(before['sentiment_index'])})"
        if now.get("ty_le_1_2_sao_pct") is not None and before.get("ty_le_1_2_sao_pct") is not None:
            part += f", tỷ lệ 1 đến 2 sao {num(now['ty_le_1_2_sao_pct'])}% (trước đó {num(before['ty_le_1_2_sao_pct'])}%)"
        lines.append(part + ".")
    else:
        lines.append("30 ngày gần nhất không có đánh giá nào của nền tảng này.")
    up = [i for i in facts["khia_canh"] if (i.get("thay_doi_diem_pct") or 0) > 0]
    if up:
        top = up[0]
        lines.append(f"Khía cạnh đáng chú ý nhất: **{top['khia_canh']}**, tỷ lệ tiêu cực {num(top['ty_le_tieu_cuc_ky_truoc_pct'])}% "
                     f"→ {num(top['ty_le_tieu_cuc_hien_tai_pct'])}% ({num(top['luot_nhac_ky_hien_tai'], 0)} lượt nhắc).")
    elif facts["khia_canh"]:
        top = facts["khia_canh"][0]
        lines.append(f"Không khía cạnh nào tăng tiêu cực rõ; cao nhất hiện là **{top['khia_canh']}** "
                     f"({num(top['ty_le_tieu_cuc_hien_tai_pct'])}% tiêu cực).")
    if facts["danh_gia_mau"]:
        lines.append(f"Ví dụ: “{facts['danh_gia_mau'][0]}”")
    lines.append("Đây là tương quan để gợi ý rà soát, chưa khẳng định nhân quả.")
    return "\n".join(lines)


def explain_alert(conn, chain: LLMChain, alert_key: int,
                  hard_limit: float = LLM_HARD_LIMIT_SECONDS) -> Explanation | None:
    facts = gather_facts(conn, alert_key)
    if facts is None:
        return None
    if not chain.configured:
        return Explanation(alert_key, rule_text(facts), "quy_tac", facts=facts, fallback_reason="chưa cấu hình khóa LLM")
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(facts, ensure_ascii=False)}]
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(chain.chat, messages, None, deadline=chain.clock() + LLM_BUDGET_SECONDS)
    try:
        message, model = future.result(timeout=hard_limit)
    except LLMUnavailable as exc:
        return Explanation(alert_key, rule_text(facts), "quy_tac", facts=facts, fallback_reason=f"LLM không khả dụng ({exc})")
    except FutureTimeout:
        return Explanation(alert_key, rule_text(facts), "quy_tac", facts=facts,
                           fallback_reason=f"LLM trả lời quá {hard_limit:.0f} giây")
    finally:
        pool.shutdown(wait=False)
    text = (message.get("content") or "").strip()
    if not text:
        return Explanation(alert_key, rule_text(facts), "quy_tac", facts=facts, fallback_reason="LLM không trả lời nội dung")
    unknown = verify_numbers(text, [facts])
    if unknown:
        return Explanation(alert_key, rule_text(facts), "quy_tac", facts=facts,
                           fallback_reason=f"LLM có số không có nguồn: {', '.join(unknown[:5])}")
    return Explanation(alert_key, text, "llm", model=model, facts=facts)
