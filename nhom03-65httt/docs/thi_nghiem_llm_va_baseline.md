# Thí nghiệm D5: Độ đồng thuận Cohen's Kappa giữa LLM và Người & So sánh Baseline TF-IDF

**Người thực hiện:** Hoàng Anh (Nhóm 03, Lớp 65HTTT)  
**Căn cứ đề cương:** Mục 13 (chỉ tiêu định lượng) & Mục 14 / G28 (thử hai lời nhắc LLM và đối chiếu baseline)  
**Mã kiểm chứng:** `src/ml/sentiment/eval_human_gold.py`, `src/ml/labeling/llm_agreement.py`

---

## 1. Chỉ tiêu đề cương và phương pháp đo

1. **Chỉ tiêu Cohen's kappa giữa LLM và nhãn người (Mục 13):**
   - Mức tối thiểu: $\kappa \ge 0{,}50$
   - Mức mục tiêu: $\kappa \ge 0{,}60$
   - Mức mở rộng: $\kappa \ge 0{,}70$
2. **Cách xây dựng tập vàng người gán:**
   - 5 thành viên gán độc lập (mỗi người 280 đánh giá, 200 dòng gán chéo đôi) trên các tệp `BoGanNhan_*.xlsx`.
   - Với phép đánh giá chuẩn trong `eval_human_gold.py`: chỉ giữ các dòng có đồng thuận tuyệt đối và loại nhãn `bo_qua` $\rightarrow$ **1.144 dòng** (558 tiêu cực, 230 trung tính, 356 tích cực).
   - Độ đồng thuận giữa người với người trên 200 dòng gán đôi: **$\kappa = 0{,}789$** (tỷ lệ đồng ý **86,5%**), chứng tỏ tiêu chí phân loại của nhóm có độ nhất quán cao.
   - Bổ sung hàm `majority_gold` và `evaluate_llm_against_human` trong `src/ml/labeling/llm_agreement.py` để tính Cohen's kappa theo nhãn đa số, ma trận nhầm lẫn 3 lớp và F1 từng lớp.

---

## 2. Cấu hình gán nhãn LLM và thử nghiệm hai lời nhắc (G28)

### 2.1. Thông tin lần chạy chuẩn (Lời nhắc 1)
- **Mô hình & siêu tham số:** ⏳ *CẦN BỔ SUNG từ `data/raw/labeling/llm_label_meta.json` (tệp `claude-sonnet-5-5`, ngày chạy và cấu hình chi tiết).*
- **Lời nhắc 1 (Rubric chuẩn):**
  > Phân loại cảm xúc tổng thể của đánh giá thành 4 nhãn (`tich_cuc`, `trung_tinh`, `tieu_cuc`, `bo_qua`). Trong đó: `tich_cuc` (khen ngợi/hài lòng), `trung_tinh` (khách quan, khen chê cân bằng, góp ý nhẹ hoặc hỏi thông tin), `tieu_cuc` (phàn nàn, báo lỗi, bức xúc), `bo_qua` (chỉ có emoji hoặc không đủ ngữ cảnh).

### 2.2. Lời nhắc 2 (Thiết kế phục vụ kiểm định G28 trên 200 dòng tập vàng)
- **Định hướng cải thiện lớp trung tính:** Do LLM ở Lời nhắc 1 có xu hướng gán khắt khe các đánh giá vừa khen vừa chê thành `tieu_cuc`, Lời nhắc 2 làm rõ ranh giới `trung_tinh`:
  > Chọn 1 nhãn duy nhất (`tich_cuc`, `trung_tinh`, `tieu_cuc`, `bo_qua`). Chỉ gán `tieu_cuc` khi người dùng bực bội rõ ràng hoặc phản ánh lỗi làm gián đoạn việc học. Nếu câu vừa khen vừa chê cân bằng (ví dụ *"nội dung hay nhưng giá hơi cao"*, *"tạm ổn"*) hoặc nhận xét trung lập, bắt buộc chọn `trung_tinh`.

---

## 3. Kết quả thực nghiệm hiện có (trên 1.144 dòng tập vàng người gán)

Số liệu dưới đây được ghi nhận từ `src/ml/sentiment/README.md` (đo ngày 27/11/2026):

### 3.1. Độ đồng thuận giữa LLM (Lời nhắc 1) và nhãn người
- **Cohen's kappa (LLM vs Người):** **$0{,}702$** (tỷ lệ đồng ý **81,3%**) — **Đạt và vượt cả 3 mức chỉ tiêu của đề cương** (tối thiểu $0{,}50$, mục tiêu $0{,}60$, mở rộng $0{,}70$).

### 3.2. Bảng so sánh TF-IDF + Logistic Regression, PhoBERT (M1) và LLM zero-shot

| Mô hình | macro-F1 | Độ chính xác | F1 Tiêu cực | F1 Trung tính | F1 Tích cực |
|---|---:|---:|---:|---:|---:|
| **LLM zero-shot (Lời nhắc 1)** | **0,751** | **0,809** | **0,879** | **0,520** | **0,853** |
| **PhoBERT (M1 tinh chỉnh)** | 0,677 | 0,758 | 0,838 | 0,366 | 0,827 |
| **TF-IDF + Logistic Regression (Baseline)** | 0,659 | 0,727 | 0,807 | 0,396 | 0,775 |

### 3.3. So sánh Lời nhắc 1 và Lời nhắc 2 trên tập con 200 dòng (G28)
- ⏳ *CHỜ CHẠY: Cần tệp `llm_labels_gold.csv`, `llm_label_meta.json` và khóa LLM API để gán lại 200 dòng tập vàng bằng Lời nhắc 2 rồi chạy:*
  ```powershell
  python src/ml/labeling/llm_agreement.py --label-dir data/raw/labeling --llm-prompt2 data/raw/labeling/llm_labels_gold_prompt2_200.csv
  ```

---

## 4. Nhận xét về baseline TF-IDF và điểm yếu lớp trung tính

1. **Vai trò mô hình nền TF-IDF + Logistic Regression:** Sử dụng kết hợp n-gram từ `(1, 2)` và n-gram ký tự `char_wb (2, 5)` với `class_weight="balanced"`. Tuy chỉ mất vài phút huấn luyện trên CPU, baseline đạt macro-F1 **0,659** trên tập vàng người (xấp xỉ với PhoBERT 0,677 nhưng thua kém ở hai lớp cực đoan `tieu_cuc` và `tich_cuc`), đảm bảo dự phòng tin cậy khi không nạp được trọng số PhoBERT.
2. **Nhận xét lớp trung tính (`trung_tinh`):**
   - Đây là lớp có F1 thấp nhất ở cả ba phương pháp (LLM: 0,520; TF-IDF: 0,396; PhoBERT: 0,366).
   - Nguyên nhân chính: Người gán thường xếp các bình luận ngắn, nhận xét trung hòa hoặc "vừa khen vừa chê nhẹ" (230/1.144 dòng tập vàng) vào lớp `trung_tinh`, trong khi PhoBERT và LLM được huấn luyện/hướng dẫn thiên về bắt các từ khóa lỗi kỹ thuật hay khen ngợi nên đẩy nhiều mẫu trung tính sang `tieu_cuc` (114 dòng ở PhoBERT) hoặc `tich_cuc` (48 dòng ở PhoBERT).
   - TF-IDF có F1 lớp trung tính (0,396) nhỉnh hơn PhoBERT (0,366) nhờ tham số `class_weight="balanced"`, nhưng lại thua rõ về độ chính xác tổng thể (0,727 so với 0,758).
