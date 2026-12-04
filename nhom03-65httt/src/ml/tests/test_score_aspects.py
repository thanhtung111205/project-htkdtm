from src.ml.aspects.score_aspects import _load_reviews, _predict_batch


class FakeCursor:
    def __init__(self):
        self.query = None
        self.params = None

    def execute(self, query, params=None):
        self.query = query
        self.params = params

    def fetchall(self):
        return [(1, "Ứng dụng dễ dùng", 20261203, 7)]


def test_load_reviews_applies_parameterized_sample_limit():
    cur = FakeCursor()

    rows = _load_reviews(cur, 200)

    assert len(rows) == 1
    assert cur.query.rstrip().endswith("LIMIT %s")
    assert cur.params == (200,)


def test_load_reviews_rejects_non_positive_limit():
    cur = FakeCursor()

    try:
        _load_reviews(cur, 0)
    except ValueError as exc:
        assert "lớn hơn 0" in str(exc)
    else:
        raise AssertionError("limit bằng 0 phải bị từ chối")


def test_predict_batch_calls_the_m2_batch_hook_in_chunks():
    calls = []

    def scorer(text):
        raise AssertionError("M2 should use its batch hook")

    def predict_many(texts):
        calls.append(texts)
        return [[{"text": text}] for text in texts]

    scorer.predict_many = predict_many

    results = _predict_batch(scorer, ["a", "b", "c"], batch_size=2)

    assert calls == [["a", "b"], ["c"]]
    assert [result[0]["text"] for result in results] == ["a", "b", "c"]
