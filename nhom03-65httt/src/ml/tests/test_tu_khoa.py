"""Kiểm thử D24: giữ cụm từ ghép, bỏ từ dừng và tên nền tảng, TF-IDF đẩy vấn đề riêng lên, nền tảng ít dữ liệu."""

from src.ml.aspects.tu_khoa_tieu_cuc import candidates, platform_words, rank

BANNED = platform_words(["ELSA Speak", "VUIHOC"])


def test_candidates_keep_compounds_and_drop_noise():
    tokens = ["app", "elsa", "bị", "trừ", "tiền", "khi", "đăng_nhập", "!!!", "2024", "và"]
    out = candidates(tokens, BANNED)
    assert "đăng nhập" in out and "trừ tiền" in out
    assert not {"app", "elsa", "bị", "và", "2024", "!!!"} & out


def test_rank_prefers_words_specific_to_a_platform():
    common, own = {"lỗi"}, {"lỗi", "làm phiền"}
    documents = {"A": [own] * 15 + [common] * 5, "B": [common] * 20, "C": [common] * 2}
    result = rank(documents, top=2)
    assert result["A"][0][0] == "làm phiền" and result["A"][0][1] == 15
    assert result["C"] == []                       # dưới ngưỡng tối thiểu thì không bịa từ khóa
