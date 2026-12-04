"""Sinh hai hình SVG cho docs/bao_cao_ky_thuat.md trực tiếp từ kho dữ liệu (chỉ đọc, không ghi CSDL).

  galaxy_schema.svg        sơ đồ galaxy schema: bảng dim và fact trong schema dw, đường nối là khóa ngoại thật (pg_constraint),
                           số dòng đếm bằng count(*) tại thời điểm chạy.
  m3_forecast_vs_actual.svg  dự báo M3 (Sentiment Index) kèm giá trị thực và khoảng tin cậy 95% từ dw.fact_forecast.

Chạy từ thư mục nhom03-65httt (mật khẩu lấy từ .env hoặc biến môi trường như các tập lệnh ETL):
    python src/bi/report/build_report_figures.py [--out docs/images] [--platforms "ELSA Speak,VUIHOC,Quizlet"]
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "etl"))

from common import connect  # noqa: E402

FONT = "font-family=\"Segoe UI, Arial, sans-serif\""
INK, MUTED, GRID = "#1f2937", "#6b7280", "#e5e7eb"
DIM_FILL, DIM_STROKE = "#dbeafe", "#2563eb"
FACT_FILL, FACT_STROKE = "#fef3c7", "#d97706"


# ---------------------------------------------------------------- galaxy schema
def load_schema(conn) -> tuple[list[tuple[str, int]], list[tuple[str, int]], list[tuple[str, str]]]:
    """Trả về (dims, facts, cạnh). dims và facts: [(tên, số dòng)]; cạnh: (bảng con, bảng cha) theo khóa ngoại trong dw."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'dw' AND table_type = 'BASE TABLE' "
            "AND (table_name LIKE 'dim\\_%' OR table_name LIKE 'fact\\_%') ORDER BY table_name"
        )
        names = [r[0] for r in cur.fetchall()]
        counts = {}
        for name in names:
            cur.execute(f"SELECT count(*) FROM dw.{name}")  # tên lấy từ information_schema, không do người dùng nhập
            counts[name] = cur.fetchone()[0]
        cur.execute(
            """
            SELECT c.conrelid::regclass::text, c.confrelid::regclass::text
            FROM pg_constraint c
            JOIN pg_namespace n ON n.oid = c.connamespace
            WHERE c.contype = 'f' AND n.nspname = 'dw'
            """
        )
        edges = sorted({(a.split(".")[-1], b.split(".")[-1]) for a, b in cur.fetchall()
                        if a.split(".")[-1] in counts and b.split(".")[-1] in counts})
    dims = [(n, counts[n]) for n in names if n.startswith("dim_")]
    facts = [(n, counts[n]) for n in names if n.startswith("fact_")]
    return dims, facts, edges


def galaxy_svg(dims, facts, edges, today: date) -> str:
    box_w, box_h, gap = 150, 54, 22
    cols = max(len(dims), len(facts))
    width = cols * (box_w + gap) + gap
    dim_y, fact_y = 100, 340
    height = 520

    def positions(items, y):
        total = len(items) * (box_w + gap) - gap
        start = (width - total) / 2
        return {name: (start + i * (box_w + gap), y) for i, (name, _) in enumerate(items)}

    pos = {**positions(dims, dim_y), **positions(facts, fact_y)}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" {FONT}>',
           f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
           f'<text x="{width / 2}" y="30" text-anchor="middle" font-size="18" font-weight="600" fill="{INK}">'
           f'Galaxy schema EduVision BI: {len(facts)} bảng fact, {len(dims)} dimension</text>',
           f'<text x="{width / 2}" y="52" text-anchor="middle" font-size="12" fill="{MUTED}">'
           f'Đường nối là khóa ngoại trong schema dw; số dòng đếm ngày {today:%d/%m/%Y}</text>']
    # cạnh vẽ trước để nằm dưới các hộp
    fact_edges: dict[str, list[str]] = {}
    for child, parent in edges:
        fact_edges.setdefault(child, []).append(parent)
    for child, parents in fact_edges.items():
        for k, parent in enumerate(parents):
            if child not in pos or parent not in pos:
                continue
            cx, cy = pos[child]
            px, py = pos[parent]
            if child.startswith("fact_") and parent.startswith("fact_"):   # fact -> fact (nhãn M1, M2 trỏ về fact_review)
                x1, y1, x2, y2, color, dash = cx + box_w / 2, cy + box_h, px + box_w / 2, py + box_h, FACT_STROKE, ' stroke-dasharray="5 4"'
                mid = fact_y + box_h + 28 + 10 * (k + 1)
                out.append(f'<path d="M{x1:.0f},{y1} L{x1:.0f},{mid} L{x2:.0f},{mid} L{x2:.0f},{y2}" fill="none" stroke="{color}" stroke-width="1.4"{dash}/>')
                continue
            if child.startswith("dim_") and parent.startswith("dim_"):   # dimension trỏ về dimension: vòng cung phía trên hàng
                x1, x2, top_y = cx + box_w / 2, px + box_w / 2, dim_y - 22 - 8 * k
                out.append(f'<path d="M{x1:.0f},{dim_y} L{x1:.0f},{top_y} L{x2:.0f},{top_y} L{x2:.0f},{dim_y}" fill="none" stroke="{DIM_STROKE}" stroke-width="1.2" stroke-dasharray="3 3"/>')
                continue
            slot = (k + 1) / (len(parents) + 1)
            x1, y1 = cx + box_w * slot, cy
            x2, y2 = px + box_w / 2, py + box_h
            out.append(f'<line x1="{x1:.0f}" y1="{y1}" x2="{x2:.0f}" y2="{y2}" stroke="{DIM_STROKE}" stroke-width="1" opacity="0.55"/>')
    for items, fill, stroke in ((dims, DIM_FILL, DIM_STROKE), (facts, FACT_FILL, FACT_STROKE)):
        for name, n in items:
            x, y = pos[name]
            out.append(f'<rect x="{x:.0f}" y="{y}" width="{box_w}" height="{box_h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
            out.append(f'<text x="{x + box_w / 2:.0f}" y="{y + 23}" text-anchor="middle" font-size="12.5" font-weight="600" fill="{INK}">{escape(name)}</text>')
            out.append(f'<text x="{x + box_w / 2:.0f}" y="{y + 41}" text-anchor="middle" font-size="11" fill="{MUTED}">{n:,} dòng</text>'.replace(",", "."))
    out.append(f'<text x="{gap}" y="{dim_y - 14}" font-size="12" font-weight="600" fill="{DIM_STROKE}">DIMENSION</text>')
    out.append(f'<text x="{gap}" y="{fact_y - 14}" font-size="12" font-weight="600" fill="{FACT_STROKE}">FACT</text>')
    out.append(f'<text x="{gap}" y="{height - 30}" font-size="11" fill="{MUTED}">Nét đứt cam: fact trỏ về fact_review (nhãn cảm xúc M1, khía cạnh M2). Nét đứt xanh phía trên: dimension trỏ về dim_platform.</text>')
    out.append("</svg>")
    return "\n".join(out)


# ---------------------------------------------------------------- M3 dự báo và giá trị thực
def load_forecast(conn, platforms: list[str], target: str = "M3_sentiment_index"):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT p.platform_name, t.full_date, f.forecast_value, f.ci_lower, f.ci_upper, f.actual_value
            FROM dw.fact_forecast f
            JOIN dw.dim_platform p USING (platform_key)
            JOIN dw.dim_time t USING (time_key)
            JOIN dw.dim_model m USING (model_key)
            WHERE m.model_name = %s AND p.platform_name = ANY(%s)
            ORDER BY p.platform_name, t.full_date
            """,
            (target, platforms),
        )
        rows: dict[str, list] = {}
        for name, month, value, lo, hi, actual in cur.fetchall():
            rows.setdefault(name, []).append((month, float(value), float(lo), float(hi), None if actual is None else float(actual)))
    return rows


def forecast_svg(rows: dict[str, list], platforms: list[str], today: date) -> str:
    pw, ph, left, top, bottom = 400, 250, 46, 92, 40
    width = len(platforms) * pw + 20
    height = top + ph + bottom + 36
    allv = [v for series in rows.values() for r in series for v in (r[2], r[3]) + ((r[4],) if r[4] is not None else ())]
    ymin, ymax = (min(allv) // 20) * 20 - 20 if allv else -60, (max(allv) // 20 + 1) * 20 if allv else 80
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" {FONT}>',
           f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
           f'<text x="{width / 2}" y="26" text-anchor="middle" font-size="17" font-weight="600" fill="{INK}">M3: dự báo Sentiment Index và giá trị thực theo tháng</text>',
           f'<text x="{width / 2}" y="46" text-anchor="middle" font-size="12" fill="{MUTED}">Đường liền: thực tế. Đường đứt: dự báo walk-forward. Vùng nhạt: khoảng tin cậy 95%. Chấm cam: dự báo chưa có giá trị thực</text>']
    for i, name in enumerate(platforms):
        series = rows.get(name, [])
        x0 = 10 + i * pw + left
        w = pw - left - 16
        months = [r[0] for r in series]
        out.append(f'<text x="{x0}" y="{top - 8}" font-size="13" font-weight="600" fill="{INK}">{escape(name)}</text>')
        if not series:
            out.append(f'<text x="{x0}" y="{top + 40}" font-size="12" fill="{MUTED}">Không có dòng dự báo trong dw.fact_forecast</text>')
            continue
        m0, m1 = months[0], months[-1]
        span = max((m1.year - m0.year) * 12 + m1.month - m0.month, 1)

        def sx(m):
            return x0 + w * ((m.year - m0.year) * 12 + m.month - m0.month) / span

        def sy(v):
            return top + ph * (1 - (v - ymin) / (ymax - ymin))

        for tick in range(int(ymin), int(ymax) + 1, 20):
            out.append(f'<line x1="{x0}" y1="{sy(tick):.0f}" x2="{x0 + w}" y2="{sy(tick):.0f}" stroke="{GRID}"/>')
            out.append(f'<text x="{x0 - 6}" y="{sy(tick) + 4:.0f}" text-anchor="end" font-size="10" fill="{MUTED}">{tick}</text>')
        last_x = -999.0
        for year in range(m0.year, m1.year + 1):
            xm = sx(max(date(year, 1, 1), m0))
            if xm - last_x < 34:   # chuỗi bắt đầu giữa năm thì nhãn năm sát nhau: bỏ nhãn gần nhất
                continue
            last_x = xm
            out.append(f'<text x="{xm:.0f}" y="{top + ph + 16}" font-size="10" fill="{MUTED}">{year}</text>')
        band = " ".join(f"{sx(r[0]):.1f},{sy(r[3]):.1f}" for r in series) + " " + " ".join(f"{sx(r[0]):.1f},{sy(r[2]):.1f}" for r in reversed(series))
        out.append(f'<polygon points="{band}" fill="#93c5fd" opacity="0.28"/>')
        out.append(f'<polyline points="{" ".join(f"{sx(r[0]):.1f},{sy(r[1]):.1f}" for r in series)}" fill="none" stroke="#2563eb" stroke-width="1.6" stroke-dasharray="5 3"/>')
        actual = [r for r in series if r[4] is not None]
        if actual:
            out.append(f'<polyline points="{" ".join(f"{sx(r[0]):.1f},{sy(r[4]):.1f}" for r in actual)}" fill="none" stroke="{INK}" stroke-width="1.8"/>')
        for r in series:
            if r[4] is None:
                out.append(f'<circle cx="{sx(r[0]):.1f}" cy="{sy(r[1]):.1f}" r="4.5" fill="{FACT_STROKE}"/>')
                out.append(f'<text x="{sx(r[0]) - 6:.0f}" y="{sy(r[1]) - 9:.0f}" text-anchor="end" font-size="10.5" fill="{INK}">{r[0]:%m/%Y}: {r[1]:.1f}</text>')
        out.append(f'<text x="{x0}" y="{top + ph + 32}" font-size="10.5" fill="{MUTED}">{len(actual)} tháng có giá trị thực; dự báo cuối: {months[-1]:%m/%Y}</text>')
    out.append(f'<text x="{width - 10}" y="{height - 8}" text-anchor="end" font-size="10" fill="{MUTED}">Nguồn: dw.fact_forecast (mô hình M3_sentiment_index), dựng ngày {today:%d/%m/%Y}</text>')
    out.append("</svg>")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sinh hình SVG cho báo cáo kỹ thuật từ kho dữ liệu (chỉ đọc)")
    parser.add_argument("--out", default=str(ROOT / "docs" / "images"), help="thư mục ghi hình")
    parser.add_argument("--platforms", default="ELSA Speak,VUIHOC,Quizlet", help="nền tảng vẽ biểu đồ dự báo, cách nhau bằng dấu phẩy")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    platforms = [p.strip() for p in args.platforms.split(",") if p.strip()]
    today = date.today()
    with connect() as conn:
        conn.read_only = True
        dims, facts, edges = load_schema(conn)
        rows = load_forecast(conn, platforms)
    (out_dir / "galaxy_schema.svg").write_text(galaxy_svg(dims, facts, edges, today), encoding="utf-8")
    (out_dir / "m3_forecast_vs_actual.svg").write_text(forecast_svg(rows, platforms, today), encoding="utf-8")
    print(f"dim={len(dims)} fact={len(facts)} khóa ngoại={len(edges)}; dự báo: {', '.join(f'{k}={len(v)} dòng' for k, v in rows.items())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
