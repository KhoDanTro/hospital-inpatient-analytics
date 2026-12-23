# Bảng tham chiếu

| Tệp | Nội dung | Nguồn |
|---|---|---|
| `icd9_sang_icd10.csv` | 14.379 mã ICD-9-CM, mỗi mã một mã ICD-10-CM. Cột `nguon` ghi mã lấy từ đâu | `tu_dien_1_1`: từ điển của [bhanratt/ICD9CMtoICD10CM](https://github.com/bhanratt/ICD9CMtoICD10CM) (giấy phép kiểu MIT). `gem`: bảng GEM của CMS qua [AtlasCUMC/ICD10-ICD9-codes-conversion](https://github.com/AtlasCUMC/ICD10-ICD9-codes-conversion), chọn nhóm 3 ký tự xuất hiện nhiều nhất |
| `ten_nhom_icd10.csv` | Tên tiếng Việt của 79 nhóm ICD-10 hay gặp trong dữ liệu | Dự án tự dịch; nhóm không có trong tệp dùng tên tiếng Anh của MIMIC |
| `thuoc_atc.csv` | 598 tên thuốc trong dữ liệu, hoạt chất, mã ATC, có phải dung môi hoặc dụng cụ không | Dự án tự gán, rồi kiểm mọi mã với danh mục ATC/DDD của WHO Collaborating Centre for Drug Statistics Methodology (bản 31/07/2024) |
| `charlson_lace.csv` | Mẫu mã ICD của 13 nhóm bệnh kèm và trọng số trong LACE | Mã: Quan và cộng sự 2005, trùng với `charlson.sql` của [MIT-LCP/mimic-code](https://github.com/MIT-LCP/mimic-code). Trọng số: van Walraven và cộng sự 2010 |
| `lace_nguy_co.csv` | Xác suất biến cố dự kiến theo điểm LACE | Bảng trong bài của van Walraven và cộng sự 2010 |

`thuoc_atc.csv` chứa tên thuốc trích từ MIMIC-IV Demo nên phát hành theo ODbL 1.0 như nguồn. Mã ATC thuộc bản quyền của WHO Collaborating Centre, dùng ở đây cho mục đích học tập, phi thương mại.

Muốn sửa một ánh xạ: sửa dòng tương ứng rồi chạy lại `python -m etl xay`. Quy tắc `THUOC_CHUA_ATC` và `ICD9_CHUA_QUY_DOI` báo số mã còn thiếu.
