"""Bộ thu YouTube chỉ nhận video nói về đúng nền tảng; bước dọn dữ liệu dùng chung quy tắc đó."""

import sys
from pathlib import Path

ETL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL / "collectors"))
sys.path.insert(0, str(ETL / "maintenance"))

from collector_utils import select_platforms  # noqa: E402
from loc_youtube import classify, clean_csvs  # noqa: E402
from youtube_collector import video_decision  # noqa: E402

PLATFORMS = {p["id"]: p for p in select_platforms(None)}


def decide(platform, title, channel="kênh nào đó", video_id="abc"):
    return video_decision(PLATFORMS[platform], video_id, title, channel)


def test_phim_khong_tinh_cho_khan_academy():
    assert decide("Khan Academy", "Xuyên Không Bị Ép Làm Phò Mã, Chàng Dùng Y Thuật Cứu Công Chúa") == "bo_khong_nhac_ten"


def test_nhan_theo_tieu_de_hoac_ten_kenh():
    assert decide("Khan Academy", "Hướng dẫn dùng KhanAcademy cho bé") == "nhan"
    assert decide("DUOLINGO", "Mẹo giữ chuỗi", channel="Duolingo Vietnam") == "nhan"
    assert decide("ELSA Speak", "Review app ELSA sau 1 năm") == "nhan"
    assert decide("VUIHOC", "Toán 6 cùng VUIHOC") == "nhan"


def test_tu_thong_thuong_khong_tinh():
    assert decide("VUIHOC", "Bé vui học chữ cái") == "bo_khong_nhac_ten"
    assert decide("HOCMAI", "Học mãi không giỏi tiếng Anh thì làm sao") == "bo_khong_nhac_ten"
    assert decide("ELSA Speak", "Elsa và Anna trong Frozen") == "bo_lac_de"


def test_moi_nen_tang_co_truy_van_deu_co_mau_nhan_dien():
    assert [p for p, cfg in PLATFORMS.items() if cfg.get("youtube_queries") and not cfg.get("youtube_match")] == []


def test_danh_sach_loai_duoc_dung():
    assert decide("DUOLINGO", "Duolingo meme", video_id="eFQYtg69K2o") == "bo_trong_danh_sach_loai"


def test_danh_sach_nhan_them_duoc_dung():
    assert decide("DUOLINGO", "App học ngoại ngữ mắng người dùng lười biếng", video_id="buFA15uR_K8") == "nhan"


def test_phan_loai_giu_binh_luan_khong_tra_duoc():
    rows = [("c1", "Khan Academy"), ("c2", "Khan Academy"), ("c3", "Khan Academy")]
    comment_video = {"c1": "v1", "c2": "v2", "c3": None}
    videos = {"v1": {"title": "Phim hay", "channel": "x"}, "v2": {"title": "Khan Academy review", "channel": "y"}}
    got = {r["review_id"]: r["decision"] for r in classify(rows, comment_video, videos, PLATFORMS)}
    assert got == {"c1": "bo_khong_nhac_ten", "c2": "nhan", "c3": "giu_khong_tra_duoc"}


def test_loc_tep_csv_da_thu_va_giu_ban_goc(tmp_path):
    source = tmp_path / "raw" / "incoming" / "20260101_000000" / "youtube_khan_academy.csv"
    source.parent.mkdir(parents=True)
    source.write_text("review_id,text\nc1,phim\nc2,hay\n", encoding="utf-8-sig")
    assert clean_csvs(tmp_path / "raw", {"c1"}, tmp_path / "goc") == (1, 1)
    assert source.read_text(encoding="utf-8-sig").split() == ["review_id,text", "c2,hay"]
    goc = tmp_path / "goc" / "incoming" / "20260101_000000" / source.name
    assert "c1,phim" in goc.read_text(encoding="utf-8-sig")
