# Trợ lý hỏi đáp bằng tiếng Việt

Người dùng hỏi bằng tiếng Việt, mô hình ngôn ngữ viết SQL trên schema `mart`, chương trình kiểm tra, chạy và trả về bảng số kèm nhận xét ngắn.

## Bốn lớp bảo vệ

1. Tài khoản PostgreSQL chỉ đọc được schema `mart`, giới hạn 15 giây mỗi câu. Chương trình không khởi động nếu tài khoản có quyền rộng hơn.
2. `bao_ve.py` phân tích câu SQL thành cây cú pháp, chỉ cho phép view và hàm trong danh sách, rồi chạy câu SQL dựng lại từ cây đó. 53 câu phải bị từ chối nằm trong `tests/test_bao_ve.py`.
3. Câu bị chặn thì dừng, không gửi lại cho mô hình sửa.
4. Nhận xét có con số không nằm trong bảng kết quả thì bị bỏ.

Mô tả cột gửi cho mô hình được đọc từ chú thích trong cơ sở dữ liệu, cùng nguồn với từ điển dữ liệu.

## Cài đặt

1. Chạy `python -m etl xay` trước.
2. Đổi mật khẩu trong `tao_tai_khoan.sql` rồi chạy tệp đó bằng tài khoản quản trị trên đúng database của kho.
3. Điền `TRO_LY_DSN`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` trong `.env`. Dịch vụ nào theo chuẩn API của OpenAI đều dùng được, ví dụ Gemini (có gói miễn phí) hoặc Ollama chạy trên máy.
4. `streamlit run tro_ly/app.py`

Khi dùng dịch vụ bên ngoài, nội dung gửi đi gồm mô tả view, các giá trị phân loại, câu hỏi và tối đa 30 dòng kết quả.

## Đo độ chính xác

```bash
python -m tro_ly.danh_gia                      # 40 câu, chế độ đầy đủ
python -m tro_ly.danh_gia --khong-ngu-nghia    # mốc so sánh: mô hình chỉ thấy tên cột
python -m tro_ly.danh_gia --tiep-tuc           # chạy tiếp khi hết hạn mức giữa chừng
```

Bộ câu hỏi gồm 30 câu có đáp án (8 tra cứu, 10 đòi hỏi đúng định nghĩa, 12 nhiều bước) và 10 câu phải từ chối. Không câu nào trùng ví dụ trong lời nhắc. Kết quả được chấm bằng cách chạy cả hai câu SQL và so từng dòng, nên bảng đủ số nhưng ghép sai nhãn vẫn tính là sai.

**Bản này chưa được chấm bằng mô hình thật.** Con số đang có là của bản trợ lý trong bài nhóm: `gemini-3.8-flash` đúng 19/20 câu và chặn 4/4 yêu cầu không an toàn, trên một bộ câu hỏi khác, dễ hơn và ít câu hơn.

Với 30 câu, khoảng tin cậy của tỷ lệ đúng rộng khoảng 20–30 điểm phần trăm, nên chênh lệch vài câu giữa hai mô hình chưa nói lên điều gì.
