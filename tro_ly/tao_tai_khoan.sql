-- Tài khoản chỉ đọc cho trợ lý. Chạy một lần bằng tài khoản quản trị, SAU khi đã chạy `python -m etl xay` lần đầu.
-- Đổi mật khẩu trước khi chạy. Các lần nạp sau, etl/xay_kho.py tự cấp lại quyền đọc mart cho tro_ly_ai.
CREATE ROLE tro_ly_ai LOGIN PASSWORD 'DOI_MAT_KHAU_NAY';
ALTER ROLE tro_ly_ai SET default_transaction_read_only = on;
ALTER ROLE tro_ly_ai SET statement_timeout = '15s';
GRANT USAGE ON SCHEMA mart TO tro_ly_ai;
GRANT SELECT ON ALL TABLES IN SCHEMA mart TO tro_ly_ai;
