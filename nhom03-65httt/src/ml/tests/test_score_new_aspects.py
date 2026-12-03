from src.ml.aspects import score_aspects as sa


class FakeConn:
    def __init__(self):
        self.commits = 0

    def commit(self):
        self.commits += 1


def _fake_scoring(keys, calls):
    def fake(conn, scorer, *, limit, after_key, **kwargs):
        calls.append(after_key)
        batch = [k for k in keys if k > after_key][:limit]
        stats = {"reviews_read": len(batch), "reviews_with_aspects": 0, "aspect_rows_written": 0}
        if batch:
            stats["last_review_key"] = batch[-1]
        return stats

    return fake


def test_only_new_commits_per_chunk_and_remembers_reviews_without_aspects(monkeypatch, tmp_path):
    state = tmp_path / "m2.json"
    calls = []
    monkeypatch.setattr(sa, "_scored_max_key", lambda *a: 0)
    monkeypatch.setattr(sa, "score_reviews", _fake_scoring([1, 2, 3, 4, 5], calls))
    conn = FakeConn()

    total = sa.score_new_reviews(conn, None, model_name="M", model_version="v1", state_path=state, chunk_size=2)

    assert total["reviews_read"] == 5 and calls == [0, 2, 4, 5]
    assert conn.commits == 4 and sa.read_watermark(state, "M:v1") == 5

    calls.clear()
    again = sa.score_new_reviews(conn, None, model_name="M", model_version="v1", state_path=state, chunk_size=2)
    assert again["reviews_read"] == 0 and calls == [5], "không chấm lại đánh giá đã qua mốc dù không có khía cạnh"


def test_watermark_falls_back_to_warehouse_when_state_file_is_missing_or_broken(monkeypatch, tmp_path):
    state = tmp_path / "m2.json"
    state.write_text("khong phai json", encoding="utf-8")
    calls = []
    monkeypatch.setattr(sa, "_scored_max_key", lambda *a: 40)
    monkeypatch.setattr(sa, "score_reviews", _fake_scoring([39, 40, 41], calls))

    total = sa.score_new_reviews(FakeConn(), None, model_name="M", model_version="v1", state_path=state)

    assert calls[0] == 40 and total["reviews_read"] == 1


def test_after_key_is_passed_as_a_parameter():
    class Cursor:
        def execute(self, query, params=None):
            self.query, self.params = query, params

        def fetchall(self):
            return []

    cur = Cursor()
    sa._load_reviews(cur, 10, after_key=7)
    assert "c.review_key > %s" in cur.query and cur.params == (7, 10)
