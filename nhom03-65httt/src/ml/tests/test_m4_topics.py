import pytest

from src.ml.topics.m4_topics import analyze_reviews, select_best_k


def sample_reviews():
    topic_sentences = (
        (
            "bài giảng giáo viên kiến thức học tập môn học",
            "bài học giáo viên dạy kiến thức trên lớp",
            "môn học có bài tập và nội dung học tập",
            "giáo viên giảng dạy bài mới rất dễ hiểu",
            "bài giảng cung cấp kiến thức cho học sinh",
            "học sinh xem video bài giảng trên lớp",
        ),
        (
            "thanh toán học phí gói học hằng tháng",
            "giá gói học tăng sau khi gia hạn",
            "nạp tiền để thanh toán hóa đơn học",
            "phí đăng ký gói học quá cao",
            "không thể hủy gói và đòi tiền",
            "thanh toán bằng thẻ bị trừ tiền hai lần",
        ),
        (
            "đăng nhập tài khoản bằng mật khẩu bị lỗi",
            "không thể vào ứng dụng sau khi đăng nhập",
            "quên mật khẩu nhưng không nhận được mã",
            "ứng dụng bị văng khi mở tài khoản",
            "lỗi kết nối làm đăng nhập thất bại",
            "tài khoản bị khóa và không vào được",
        ),
    )
    return [
        (review_key, sentence)
        for review_key, sentence in enumerate(
            (sentence for topic in topic_sentences for sentence in topic),
            start=1,
        )
    ]


def analyze_or_skip_app_control(reviews, **kwargs):
    try:
        return analyze_reviews(reviews, **kwargs)
    except ImportError as exc:
        if "Application Control policy has blocked" in str(exc):
            pytest.skip("Windows App Control blocks the scikit-learn native extension")
        raise


def test_m4_scores_k_range_and_is_reproducible():
    reviews = sample_reviews()
    whitespace_tokenizer = lambda text: text.lower().split()
    first = analyze_or_skip_app_control(reviews, tokenize=whitespace_tokenizer)
    second = analyze_or_skip_app_control(reviews, tokenize=whitespace_tokenizer)

    assert tuple(cluster_count for cluster_count, _ in first.silhouette_by_k) == tuple(range(3, 9))
    assert first.selected_k == select_best_k(dict(first.silhouette_by_k))
    assert first.silhouette_by_k == second.silhouette_by_k
    assert first.clusters == second.clusters
    assert first.review_count == len(reviews)
    assert first.silhouette_sample_count == len(reviews)
    assert sum(cluster.review_count for cluster in first.clusters) == len(reviews)
    assert all(len(cluster.sample_review_keys) == min(3, cluster.review_count) for cluster in first.clusters)
    assert all(cluster.keywords and cluster.sample_texts for cluster in first.clusters)


def test_empty_and_insufficient_reviews_fail_before_loading_sklearn():
    with pytest.raises(ValueError, match="Can it nhat"):
        analyze_reviews([])
    with pytest.raises(ValueError, match="Can it nhat"):
        analyze_reviews([(1, "ngắn"), (2, ""), (3, "   ")])


def test_vocabulary_without_repeated_terms_is_rejected():
    reviews = [
        (1, "alpha bravo"),
        (2, "charlie delta"),
        (3, "echo foxtrot"),
        (4, "golf hotel"),
    ]
    with pytest.raises(ValueError, match="tu hoac cum tu lap lai"):
        analyze_or_skip_app_control(reviews, tokenize=lambda text: text.split())


def test_best_k_prefers_highest_score_then_nearest_to_five():
    assert select_best_k({3: 0.4, 4: 0.8, 5: 0.8, 6: 0.8, 8: 0.8}) == 5
    assert select_best_k({3: 0.6, 4: 0.5, 5: 0.4}) == 3
    with pytest.raises(ValueError, match="silhouette"):
        select_best_k({})