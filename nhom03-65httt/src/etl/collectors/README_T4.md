Bổ sung cho [README.md](README.md) (collector Google Play và App Store).

# Collector YouTube, báo chí, Google Trends, thông tin ứng dụng (T4)

Bốn collector đọc cấu hình từ `config/platforms.yml` (mục `youtube_queries`, `news`, `trends_keyword`, `play_id`, `ios_id`),
dùng chung `collector_utils.py` (giãn cách tối thiểu 2 giây, thử lại có độ trễ tăng dần, không in khóa API).
Cài thư viện một lần: `pip install -r requirements-t4.txt` (gồm cả `requirements.txt` của collector Google Play và App Store). Chạy từ thư mục gốc kho; `--out` mặc định nằm trong `data/raw` (ngoài Git).

| Collector | Nguồn | Lệnh ví dụ | Kết quả |
|---|---|---|---|
| `youtube_collector.py` | YouTube Data API v3 chính thức, **cần `YOUTUBE_API_KEY`** trong `.env` | `python nhom03-65httt/src/etl/collectors/youtube_collector.py --only "ELSA Speak"` | `youtube_<nen_tang>.csv` (12 cột chuẩn, nạp được bằng `run_etl.py`), `youtube_videos_log.csv` |
| `news_collector.py` | Google News RSS và RSS chuyên mục giáo dục của các báo; chỉ lưu tiêu đề, tên báo, link, ngày | `python nhom03-65httt/src/etl/collectors/news_collector.py --only DUOLINGO --since 2026-10-01` | `news/news.csv` (cột khớp bảng `clean.news_article`), `news/news_summary.csv`; `--probe` kiểm tra nguồn nào chạy được |
| `trends_collector.py` | Google Trends qua `pytrends` (không chính thức, dễ bị 429) | `python nhom03-65httt/src/etl/collectors/trends_collector.py --solo --only "ELSA Speak"` | `context/trends_monthly.csv`, mỗi nền tảng mỗi tháng một dòng; tháng cuối `is_partial = True` nên bỏ khi huấn luyện |
| `app_info_collector.py` | iTunes Lookup API và `google-play-scraper` | `python nhom03-65httt/src/etl/collectors/app_info_collector.py` | `context/app_info.csv`, mỗi lần chạy là ảnh chụp theo ngày, cùng ngày không sinh trùng |
| `wiki_pageviews_collector.py` | Wikimedia Pageviews API (chính thức), bài khai báo ở `wiki_articles` | `python nhom03-65httt/src/etl/collectors/wiki_pageviews_collector.py --only DUOLINGO` | `context/wiki_pageviews_monthly.csv`, mỗi (tháng, nền tảng, bài) một dòng; chỉ tháng đã kết thúc, chỉ người đọc (bỏ bot) |

Lưu ý:
- YouTube: hạn mức mặc định 10.000 đơn vị mỗi ngày (mỗi lần tìm 100, mỗi trang bình luận 1). Khóa gửi qua tiêu đề HTTP, không nằm trong URL. Chưa có khóa thì collector dừng với mã thoát 3.
- Google Trends nghỉ tối thiểu 15 giây giữa các yêu cầu. Khoảng thời gian dưới 5 năm thì Trends trả theo tuần, collector tự gộp về tháng. Bị chặn 429 vẫn không vượt qua thì dừng, không đổi IP hay dùng proxy.
- Báo chí: Google News chỉ trả tối đa khoảng 100 tin mỗi truy vấn theo tháng; báo chí quốc tế gần như không có tin về các nền tảng này.
- Vòng `run_pipeline.py` mặc định chỉ chạy Google Play và App Store. Thêm `--with-context` (n8n bật cho vòng đêm) thì vòng chạy thêm:
  báo chí (nạp `clean.news_article`), YouTube (khi có `YOUTUBE_API_KEY`), thông tin ứng dụng mỗi đêm (cập nhật `dw.dim_platform`),
  và Google Trends cùng lượt xem Wikipedia **chỉ khi tháng vừa kết thúc chưa có trong kho** (thực tế mỗi tháng một lần, tránh 429).
  Ba bước bối cảnh ghi vào `dw.etl_run_log` với tên `app_info`, `trends`, `wiki` (cần migration 0008). Ép lấy lại: thêm `--refresh-context`.
- Nạp lượt xem Wikipedia (cần migration 0008): `python src/etl/load/load_wiki_pageviews.py` ghi vào `clean.wiki_pageviews_monthly`.
  View `dw.v_interest_monthly` gộp Trends và tổng lượt xem Wikipedia theo nền tảng x tháng cho Superset và E3.
- Nạp Google Trends vào CSDL (G12, cần migration 0007): `python src/etl/load/load_trends.py` (từ thư mục `nhom03-65httt`) ghi vào `clean.trends_monthly`, chạy lại thì ghi đè số mới nhất. `interest_self_scaled` chuẩn hóa riêng từng nền tảng nên chỉ so theo thời gian trong cùng nền tảng; muốn so giữa các nền tảng thì thu thập ở chế độ mốc (không `--solo`) để có `interest_scaled_to_anchor`.
- Kiểm thử không gọi mạng: `python -m pytest src/etl/collectors/tests`.
