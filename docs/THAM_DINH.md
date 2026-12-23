# Thẩm định lại bản bài tập nhóm

Kho dữ liệu này bắt đầu từ bài tập lớn môn Kho dữ liệu và kinh doanh thông minh. Khi tách ra làm bản riêng, toàn bộ quy trình được chạy lại từ tệp gốc và từng kết luận được đối chiếu với dữ liệu. Phần mềm chạy đúng như thiết kế: số dòng mọi bảng và mọi chỉ số trên báo cáo đều tái lập được. Lỗi nằm ở định nghĩa và ở cách suy luận từ con số.

Tệp này ghi lại những gì sai, bằng chứng, cách sửa và kiểm thử giữ cho lỗi không quay lại. Nhãn `[Sửa n]` trong `sql/` trỏ về các mục dưới đây.

## Tám chỗ đã sửa trong kho

| | Bản bài tập | Bản này | Kiểm thử |
|---|---|---|---|
| 1. Theo dõi hay nằm viện | 275 lượt đều tính là nằm viện: trung vị 4,85 ngày, tử vong 5,5% | Tách 42 lượt chỉ theo dõi: trung vị 5,7 ngày, tử vong 6,5% trên 232 đợt | `test_ly_do_loai_khoi_mau_so` |
| 2. Lượt hay đợt | Chuyển từ phòng theo dõi lên khoa sau 0–15 phút bị đếm thành tái nhập viện (3 lần, cùng một người) | Gộp các lượt cách nhau không quá 1 giờ thành một đợt | `test_hai_ma_noi_tiep_15_phut_la_mot_dot` |
| 3. Dấu hiệu sinh tồn | Nhận cả giá trị 0 do tháo cảm biến | Loại giá trị 0, dùng ngưỡng của mimic-code | `test_icu` |
| 4. Xét nghiệm "ngoại trú" | Mọi dòng trống `hadm_id` là ngoại trú: 28.420 dòng | Ghép theo thời gian: 8.335 dòng thuộc một lượt nhập viện, 1.638 dòng thuộc lần khám cấp cứu rồi về, còn 18.447 dòng ngoại trú thật. Nhãn cũ sai 35% | `test_boi_canh_xet_nghiem` |
| 5. Xét nghiệm bất thường | 37,4%, mẫu số gồm cả dòng không có kết quả hoặc không có khoảng tham chiếu | 44,5% trên 87.905 dòng kết luận được | `test_boi_canh_xet_nghiem` |
| 6. Đếm bệnh | Theo mã ICD gốc: rối loạn lipid máu xuất hiện hai lần (57 và 55 lượt), đái tháo đường týp 2 không có trong 10 bệnh đứng đầu | Quy ICD-9 về ICD-10 rồi gom nhóm: lipid máu 139 lượt, đái tháo đường týp 2 là 110 lượt, đứng thứ hai | `test_thu_tu_nhom_benh_pho_bien` |
| 7. Nhóm thuốc | Dò từ khoá: nystatin (chống nấm) vào nhóm tim mạch vì chứa "statin"; 358 trong 598 tên thuốc rơi vào "Khác" | Gán mã ATC của WHO cho cả 598 tên, tách 4.518 dòng dung môi và dịch pha | `test_thuoc` |
| 8. Tái nhập viện | 20,4% (53/260), tính mọi lượt, mọi lý do | 19,3% (41/212), tính theo đợt, chỉ lần quay lại ngoài kế hoạch | `test_dot_dieu_tri_va_tai_nhap_vien` |

Mục 8 cho hai con số gần nhau, nhưng đó là do các sai lệch bù trừ: tử số cũ thừa 12 ca, mẫu số cũ thừa 48 ca.

## Kết luận đã rút lại hoặc viết lại

**"Tỷ lệ vào ICU tăng từ 39% lên 55% giữa hai giai đoạn."** Kiểm định theo lượt cho p = 0,013. Nhưng 275 lượt chỉ đến từ 100 người, và lượt của cùng một người giống nhau. Kiểm định theo bệnh nhân cho p = 0,094 (43 và 57 người). Chưa đủ căn cứ để nói là tăng. Phụ lục của notebook có cả hai phép tính.

**"Giờ cao điểm là 23 giờ."** Đó là giờ làm thủ tục nhập viện. Bệnh nhân đến khoa Cấp cứu nhiều nhất lúc 18 giờ, và trung vị phải hơn 4 giờ sau mới có thủ tục. Ca đêm làm 35% số thủ tục nhưng chỉ đón 16% số bệnh nhân.

**"Mức độ nặng APR-DRG báo trước tử vong."** APR-DRG được gán khi mã hoá hồ sơ sau ra viện, khi kết cục đã biết. Dùng nó để dự báo là rò rỉ thông tin từ tương lai. Kho giữ cột này kèm chú thích "chỉ biết sau khi ra viện".

**"Trung vị 2,3 giờ từ lúc nhập viện tới lúc vào ICU."** Con số trộn 12 lần vào lại ICU. Chỉ tính lần đầu thì là 1,75 giờ.

**Đường dự báo số lượt còn nằm viện theo ngày.** Đường tuyến tính kéo dài cho ra số bệnh nhân âm. Bản này thay bằng tỷ lệ thật sự còn nằm viện theo từng ngày (câu hỏi 3 của notebook).

## Đã kiểm và không cần sửa

- Nhịp tim trung bình có trọng số theo thời gian so với trung bình thường: lệch bình quân 0,85 nhịp/phút.
- Tử vong trong ICU theo mốc chặt và theo mốc nới 6 giờ: đều là 12 ca.
- Cờ bất thường của nguồn so với cờ tự tính từ khoảng tham chiếu: trùng 99,8%.
- Ba bệnh nhân bị MIMIC gộp tuổi về 91: mọi lượt của họ vẫn nằm đúng nhóm từ 90 tuổi trở lên.

## Phần kỹ thuật

| | Bản bài tập | Bản này |
|---|---|---|
| Nạp lại khi đang có người dùng | Xoá bảng rồi tạo lại. Một lần chạy lỗi làm mất toàn bộ view mart, quyền đọc của trợ lý cũng mất theo | Xây bản mới ở schema riêng, kiểm định đạt mới đổi tên trong một giao dịch, cấp lại quyền. Có kiểm thử đọc liên tục trong lúc nạp |
| Kiểm định | Ghi nhật ký lỗi, vẫn nạp | 15 quy tắc chặn công bố, 8 quy tắc cảnh báo, 6 mục thông tin; lưu lịch sử từng lần |
| Dagster | Bản sao riêng của SQL, 61 asset, mỗi bước một tiến trình: 1 phút 51 giây | Gọi lại đúng các hàm của dòng lệnh, 6 asset, một tiến trình: 11 giây trên cùng máy |
| Chặn SQL của trợ lý | Biểu thức chính quy; lách được bằng 5 cách (tên trong nháy kép, `query_to_xml`, `table_to_xml`, chú thích chèn giữa, `TABLE` lồng trong truy vấn con) | Phân tích cây cú pháp, danh sách cho phép, chạy câu SQL dựng lại từ cây; 53 câu phải bị từ chối trong `tests/test_bao_ve.py` |
| Đo trợ lý | 19/20, trong đó 2 câu trùng ví dụ mẫu và khoảng 8 câu có sẵn định nghĩa trong lời nhắc | 30 câu không trùng ví dụ, 10 câu phải từ chối, chấm theo từng dòng kết quả, có mốc so sánh khi bỏ phần mô tả |
| Từ điển dữ liệu | Viết tay, tách khỏi mã | Sinh từ chú thích trong SQL; thiếu chú thích thì kiểm thử báo lỗi |

## Bài học rút ra

Tổng số dòng khớp và biểu đồ hiển thị đúng chưa nói lên rằng chỉ số đúng. Ba câu hỏi đã phát hiện phần lớn lỗi ở trên:

1. Một dòng của bảng này là một bệnh nhân, một đợt hay một thủ tục hành chính?
2. Giá trị trống có nghĩa là "không biết", "không áp dụng" hay "chưa ghép được"?
3. Tại thời điểm cần ra quyết định, cột này đã có giá trị chưa?
