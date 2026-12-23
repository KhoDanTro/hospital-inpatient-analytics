# Báo cáo Power BI

Mô hình dữ liệu và độ đo có sẵn, các trang báo cáo dựng tay theo phác thảo bên dưới.

`do_luong.py` là nơi khai báo bảng, quan hệ và công thức DAX. Lệnh `python -m etl powerbi` đọc tệp này rồi ghi vào `data/powerbi/`:

| Tệp | Dùng để |
|---|---|
| 8 tệp `.csv` | Dữ liệu của các bảng sự kiện và bảng chiều |
| `mo_hinh.tmdl` | 9 bảng, 10 quan hệ, 21 độ đo, mô tả từng cột |
| `kiem_tra.dax` | So giá trị mọi độ đo trong Power BI với giá trị đúng đã kiểm bằng pandas |

## Dựng mô hình

1. Chạy `python -m etl powerbi`.
2. Mở Power BI Desktop, tạo báo cáo trống, vào TMDL view, dán toàn bộ `mo_hinh.tmdl` rồi bấm Apply.
3. Bấm Refresh. Nếu bị hỏi quyền riêng tư của nguồn dữ liệu, chọn Organizational hoặc Private.
4. Vào DAX query view, dán `kiem_tra.dax` rồi chạy. Cột `Khớp` phải là True ở cả 21 dòng (đã thử trên Power BI Desktop ngày 23/12/2026). Có dòng False thì tìm nguyên nhân trước khi vẽ.
5. View, Themes, Browse for themes, chọn `chu_de.json` trong thư mục này.

## Hai điểm cần hiểu trong mô hình

`dim_time` đóng hai vai: giờ đến Cấp cứu và giờ làm thủ tục nhập viện. Giữa hai bảng chỉ một quan hệ được bật, nên `Lượt đến Cấp cứu` phải gọi quan hệ còn lại bằng `USERELATIONSHIP`. Nhờ vậy hai đường giờ cao điểm nằm chung một biểu đồ với cùng một trục giờ.

`Ngưỡng LACE` là bảng số từ 0 tới 19, không nối với bảng nào. Người xem kéo thanh trượt trên bảng này, các độ đo đọc giá trị bằng `SELECTEDVALUE` rồi tự lọc `lace_score`. Khi chưa chọn thì dùng ngưỡng 10.

## Phác thảo bốn trang

Mỗi trang trả lời một câu hỏi, có một câu kết luận viết bằng chữ ở đầu trang và không quá bốn hình.

| Trang | Hình | Trường |
|---|---|---|
| 1. Theo dõi ai sau ra viện | Ba thẻ số; thanh trượt ngưỡng; biểu đồ cột tỷ lệ biến cố theo nhóm LACE; bảng theo nhóm tuổi | `Số ca phải theo dõi`, `Phần ca phải theo dõi`, `Phần biến cố bao được`; `'Ngưỡng LACE'[Ngưỡng]`; `lace_group` với `Tỷ lệ biến cố 30 ngày`; `age_band` |
| 2. Khoa Cấp cứu | Biểu đồ đường 24 giờ có hai đường; cột chồng hai đoạn thời gian; bộ lọc ca trực | `hour_label` với `Lượt đến Cấp cứu` và `Lượt làm thủ tục nhập viện qua Cấp cứu`; `Giờ trước nhập viện`, `Giờ chờ giường` theo `admission_group` |
| 3. Ngày giường | Cột ngang phần ngày nằm viện theo nơi về; bảng số đợt, trung vị, phần ngày | `location_group` với `Phần ngày nằm viện`, `Số đợt nằm viện`, `Số ngày nằm trung vị` |
| 4. Xét nghiệm lặp lại | Cột ngang số lần lặp lại theo chỉ số; bảng phần vẫn bình thường; bộ lọc trong và ngoài ICU | `chi_so` với `Số lần lặp lại`, `Lặp lại vẫn bình thường`, `Phần lặp lại`; `trong_icu` |

Khi nhóm có dưới 10 ca, ghi rõ số ca cạnh tỷ lệ hoặc ẩn đi. Ví dụ nhóm LACE thấp chỉ có 9 ca, tỷ lệ 0% ở đó không chứng minh được điều gì.
