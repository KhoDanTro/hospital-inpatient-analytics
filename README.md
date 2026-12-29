# Phân tích điều trị nội trú

Kho dữ liệu và bản phân tích trả lời bốn câu hỏi vận hành của một bệnh viện: theo dõi ca nào sau ra viện, khoa Cấp cứu kẹt ở đâu, ngày giường dồn vào đâu, xét nghiệm nào lặp lại mà không thêm thông tin.

PostgreSQL, SQL, Python (pandas, numpy), pytest, GitHub Actions. [English summary](README.en.md)

## 1. Vấn đề

Người đọc giả định là phòng Kế hoạch tổng hợp của một bệnh viện. Dữ liệu nhập viện, chuyển khoa, xét nghiệm, thuốc đều có, nhưng "lượt nằm viện" hay "tái nhập viện" mỗi báo cáo hiểu một kiểu thì không so được với nhau. Dự án dựng một kho dữ liệu với định nghĩa thống nhất, rồi dùng kho đó để tìm chỗ nên can thiệp trước.

## 2. Phát hiện chính

Số trong ngoặc là khoảng tin cậy 95%, tính bằng cách lấy lại mẫu theo bệnh nhân. Cách tính và biểu đồ đầy đủ nằm trong [notebook](phan_tich/phan_tich_noi_tru.ipynb).

| Câu hỏi | Kết quả | Đề xuất |
|---|---|---|
| Theo dõi ca nào sau ra viện? | 22,2% ca có tái nhập viện ngoài kế hoạch hoặc tử vong trong 30 ngày (14,7–29,1%). Nhóm LACE ≥ 10 chiếm 52% số ca, chứa 74% số biến cố | Gọi điện và hẹn khám sớm cho nhóm LACE ≥ 10. Nâng ngưỡng cao hơn không giúp chọn trúng hơn |
| Cấp cứu kẹt ở đâu? | 75% thời gian ở Cấp cứu trôi qua trước khi làm thủ tục nhập viện (71–79%). Chỉ 2% lượt chờ giường quá 4 giờ | Rút ngắn đoạn khám và ra quyết định trước khi nghĩ tới thêm giường |
| Ngày giường dồn vào đâu? | Nhóm về cơ sở điều dưỡng: 25% số đợt, 34% số ngày; nằm lâu gấp 1,83 lần nhóm về nhà sau khi cân bằng tuổi, bệnh kèm, ICU (1,36–2,51) | Liên hệ nơi tiếp nhận từ những ngày đầu, ghi thêm mốc "đủ điều kiện ra viện" |
| Xét nghiệm nào thừa? | Ngoài ICU, 43% xét nghiệm thường quy được làm lại trong 30 giờ sau hai lần bình thường, 94% vẫn bình thường. Trong 3.065 lần lặp lại các chất điện giải, 2 lần chạm ngưỡng báo động | Thử quy tắc dừng với Magie: 895 lần lặp lại, 98% vẫn bình thường |

![Theo dõi ca nào sau ra viện](docs/hinh/1_lace.png)

![Thời gian ở khoa Cấp cứu](docs/hinh/2b_thoi_gian_cap_cuu.png)

## 3. Dữ liệu

[MIMIC-IV Clinical Database Demo 2.2](https://doi.org/10.13026/dp1f-ex47): hồ sơ đã khử định danh của 100 bệnh nhân tại Trung tâm Y tế Beth Israel Deaconess (Boston), giai đoạn 2011–2016. Dự án dùng 12 tệp: 275 lượt nhập viện, 107.727 kết quả xét nghiệm, 18.087 dòng thuốc, 4.506 chẩn đoán. Dữ liệu tải tự do, không kèm trong kho mã.

## 4. Phương pháp

```
12 tệp .csv.gz ─► ods (nguyên trạng) ─► stg (làm sạch, gắn cờ) ─► dw (13 dim, 7 fact) ─► mart (9 view) ─► 29 quy tắc kiểm định ─► công bố
```

Bốn lựa chọn đáng nói:

- **Đợt điều trị thay cho lượt nhập viện.** Có bệnh nhân chuyển từ phòng theo dõi lên khoa sau 15 phút và nhận mã nhập viện mới. Đếm theo mã thì đó là tái nhập viện, gộp thành đợt thì không.
- **Hài hoà hai hệ mã.** Dữ liệu trộn ICD-9 và ICD-10. Khi quy về một hệ, đái tháo đường týp 2 từ chỗ không có trong 10 bệnh đứng đầu lên vị trí thứ hai (110 lượt).
- **Thống kê theo bệnh nhân.** 100 người tạo ra 275 lượt, có người 20 lượt. Coi mỗi lượt là độc lập thì tỷ lệ vào ICU "tăng" từ 39% lên 55% với p = 0,013; tính đúng theo bệnh nhân thì p = 0,094.
- **Công bố nguyên khối.** Bản mới được xây ở schema riêng và chỉ thay bản cũ khi qua hết quy tắc chặn. Người dùng báo cáo không gặp trạng thái dở dang.

Định nghĩa và nguồn của từng chỉ số: [docs/DINH_NGHIA_CHI_SO.md](docs/DINH_NGHIA_CHI_SO.md). Từ điển dữ liệu: [docs/TU_DIEN_DU_LIEU.md](docs/TU_DIEN_DU_LIEU.md).

## 5. Vì sao tin được các con số

Bản đầu tiên của kho này là bài tập nhóm, chạy trơn tru và số dòng khớp hết, nhưng khi soát lại từ dữ liệu gốc thì tám định nghĩa sai và năm kết luận phải rút lại hoặc viết lại. Chi tiết ở [docs/THAM_DINH.md](docs/THAM_DINH.md). Để lỗi không quay lại, bộ kiểm thử có:

- tính lại toàn bộ đợt điều trị, tái nhập viện, điểm LACE, bối cảnh của 107.727 xét nghiệm bằng pandas từ tệp gốc, so từng dòng với kho;
- 17 bệnh nhân giả, mỗi người là một tình huống biên có đáp án tính tay (quay lại đúng 30 ngày, tử vong sau ra viện, tự ý ra viện…);
- so bảng mã bệnh kèm với truy vấn của nhóm tác giả MIMIC trên cả 109.775 mã ICD;
- đưa dữ liệu lỗi vào để chắc rằng bản lỗi không được công bố;
- cố ý cài 40 lỗi vào câu lệnh SQL (`tests/cai_loi.py`): bộ kiểm thử phát hiện cả 40.

## 6. Cách chạy

Cần Python 3.11 trở lên và PostgreSQL 14 trở lên.

```bash
pip install -r requirements.txt
cp .env.example .env            # điền chuỗi kết nối PostgreSQL
python -m etl tai               # tải 12 tệp từ PhysioNet (11 MB), kiểm SHA-256
python -m etl xay               # xây kho, khoảng 10 giây
python -m etl trang-thai        # kết quả kiểm định của lần xây gần nhất
pytest -q
```

Sau đó mở `phan_tich/phan_tich_noi_tru.ipynb`. Phần mở rộng (Dagster, trợ lý hỏi đáp) cài bằng `pip install -r requirements-mo-rong.txt`:

- `dagster dev -m dieu_phoi`: lịch nạp hằng đêm, lịch sử và kiểm định trên giao diện web. Xem [dieu_phoi/README.md](dieu_phoi/README.md).
- `streamlit run tro_ly/app.py`: hỏi bằng tiếng Việt, trợ lý viết SQL chỉ đọc. Xem [tro_ly/README.md](tro_ly/README.md).

| Thư mục | Nội dung |
|---|---|
| `sql/` | Làm sạch, lược đồ kho, nạp kho, data mart, quy tắc kiểm định |
| `phan_tich/` | Bốn câu truy vấn trả lời bốn câu hỏi, hàm thống kê, notebook |
| `etl/` | Dòng lệnh tải, xây, công bố |
| `ref/` | Bảng quy đổi ICD, ATC, thang điểm LACE và nguồn của chúng |
| `dashboard/` | Mô hình và độ đo cho Power BI |
| `dieu_phoi/`, `tro_ly/` | Phần mở rộng |
| `tests/` | Kiểm thử |

## Hạn chế

- 100 bệnh nhân của một bệnh viện, và cả 100 người đều từng vào ICU. Kết quả minh hoạ cách làm, không đại diện cho bệnh viện khác, càng không cho bệnh viện ở Việt Nam.
- Không thấy các lần nhập viện ở nơi khác, nên tỷ lệ tái nhập viện thật có thể cao hơn.
- Dữ liệu bị dời ngày theo từng bệnh nhân: không phân tích được theo mùa, tháng, thứ.
- Đây là phân tích quan sát. Các đề xuất cần được thử có đối chứng trước khi áp dụng.

## Nguồn gốc và phần việc của tôi

Dự án phát triển từ bài tập nhóm môn Kho dữ liệu và kinh doanh thông minh, Đại học Bách khoa Hà Nội, học kỳ 20261. Trong bài nhóm, tôi phụ trách kiến trúc, lược đồ kho, quy trình ETL và hai phần mở rộng. Khảo sát nghiệp vụ, phân tích khám phá và dashboard của bài nhóm do các thành viên khác làm và không có trong kho này. Phần thẩm định lại, bốn câu hỏi phân tích và bộ kiểm thử được làm riêng, không thuộc bài nhóm.

## Về việc dùng AI

Dự án được làm cùng Claude (Anthropic), ở cả bài nhóm lẫn bản này: Claude viết phần lớn mã, kiểm thử và bản nháp tài liệu. Số liệu được kiểm bằng cách tính lại độc lập trên pandas và cài thử lỗi vào câu lệnh SQL, xem [docs/THAM_DINH.md](docs/THAM_DINH.md).

## Giấy phép dữ liệu

MIMIC-IV Demo phát hành theo Open Data Commons Open Database License 1.0. Trích dẫn: Johnson A, Bulgarelli L, Pollard T, Horng S, Celi LA, Mark R. MIMIC-IV Clinical Database Demo (version 2.2). PhysioNet, 2023. RRID:SCR_007345. Nguồn của các bảng quy đổi: [ref/README.md](ref/README.md).
