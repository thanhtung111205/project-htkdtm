-- EduVision BI - Nhóm 03: mở rộng các loại kiểm tra chất lượng trong dw.data_quality_log (migration 0012, việc D25).
-- Thêm bốn loại: ty_le_tieng_viet (tỷ lệ tiếng Việt theo nguồn), thieu_truong (thiếu ngày, sao, nền tảng),
-- nguon_tra_0 (collector trả 0 dòng trong vòng chạy), phan_bo_sao (phân bố sao lệch so với kỳ trước).
-- Chỉ đổi ràng buộc CHECK của cột check_type; không đụng dữ liệu đã có. Chạy lại nhiều lần không lỗi.
-- Lưu ý: SQL đi qua SQLAlchemy nên không được có ký tự phần trăm ở bất kỳ đâu (kể cả chú thích).

ALTER TABLE dw.data_quality_log DROP CONSTRAINT IF EXISTS data_quality_log_check_type_check;
ALTER TABLE dw.data_quality_log ADD CONSTRAINT data_quality_log_check_type_check CHECK (check_type IN (
    'trung_khoa', 'thieu_van_ban', 'sao_ngoai_mien', 'ngay_ngoai_mien', 'mo_coi_khoa_ngoai', 'trung_noi_dung',
    'ty_le_tieng_viet', 'thieu_truong', 'nguon_tra_0', 'phan_bo_sao'));

COMMENT ON TABLE dw.data_quality_log IS 'Nhật ký kiểm tra chất lượng dữ liệu: mỗi lần kiểm tra ghi một đợt dòng (loại kiểm tra, số dòng kiểm, số dòng lỗi). ty_le_tieng_viet là phép đo: rows_failed là số đánh giá tiếng Việt (tử số của tỷ lệ), không phải lỗi';
