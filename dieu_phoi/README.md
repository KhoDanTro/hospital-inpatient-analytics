# Điều phối bằng Dagster

`python -m etl xay` đủ để dựng kho. Dagster thêm những thứ dòng lệnh không có: lịch chạy 2 giờ sáng, cảm biến nạp lại khi tệp nguồn đổi, thử lại khi đọc tệp lỗi, lịch sử từng lần chạy và 29 kiểm định hiển thị trên giao diện.

```bash
pip install -r requirements-mo-rong.txt
dagster dev -m dieu_phoi        # mở http://localhost:3000, bấm Materialize all
```

Luồng gồm sáu asset nối tiếp: `ods`, `ref`, `stg`, `dw`, `mart`, `ban_dang_dung`. Mỗi asset gọi đúng hàm mà dòng lệnh gọi, không có bản sao SQL thứ hai. Quy tắc mức CHẶN bị vi phạm thì `ban_dang_dung` không chạy và người dùng vẫn thấy bản cũ.

Hai lựa chọn khác bản bài tập:

- **Sáu asset thay cho 61.** Bản cũ tách mỗi bảng thành một asset và phải giữ bản sao riêng của SQL. Chạy lại một nhánh nghe có lợi, nhưng cả kho xây lại chỉ mất vài giây nên không đáng.
- **Một tiến trình.** Mở tiến trình riêng cho mỗi bước tốn thời gian khởi động Python nhiều hơn chính công việc. Trên cùng máy Linux 2 nhân, nạp toàn bộ mất 11 giây so với 1 phút 51 giây của bản cũ.

Lịch và cảm biến mặc định tắt, bật ở thẻ Automation.
