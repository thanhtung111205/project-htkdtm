-- Ghi nhan xu ly canh bao: ai xu ly, xu ly xong luc nao, ket qua ra sao.
-- Dung de do thoi gian phan hoi canh bao (handled_at - detected_at).
ALTER TABLE dw.fact_alert ADD COLUMN IF NOT EXISTS handled_by text;
ALTER TABLE dw.fact_alert ADD COLUMN IF NOT EXISTS handled_at timestamptz;
ALTER TABLE dw.fact_alert ADD COLUMN IF NOT EXISTS resolution_note text;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fact_alert_resolution_note_len') THEN
        ALTER TABLE dw.fact_alert
            ADD CONSTRAINT fact_alert_resolution_note_len CHECK (resolution_note IS NULL OR length(resolution_note) <= 1000);
    END IF;
END $$;

COMMENT ON COLUMN dw.fact_alert.handled_by IS 'Tai khoan nhan hoac xu ly canh bao (lay tu JWT); NULL khi trang thai moi';
COMMENT ON COLUMN dw.fact_alert.handled_at IS 'Thoi diem chuyen sang da_xu_ly; NULL khi chua xu ly xong';
COMMENT ON COLUMN dw.fact_alert.resolution_note IS 'Ghi chu ket qua xu ly, toi da 1000 ky tu';
