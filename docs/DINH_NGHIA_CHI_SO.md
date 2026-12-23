# Định nghĩa chỉ số

Cùng một bộ dữ liệu, đổi định nghĩa là đổi kết luận. Tệp này ghi cách tính từng chỉ số, nguồn của định nghĩa và chỗ dự án buộc phải đặt giả định. Cột tương ứng trong kho nằm ở `docs/TU_DIEN_DU_LIEU.md`.

## 1. Đơn vị đếm

| Đơn vị | Là gì | Số lượng | Dùng khi |
|---|---|---|---|
| Lượt (`hadm_id`) | Một lần làm thủ tục nhập viện | 275, gồm 42 lượt chỉ theo dõi | Nói về hoạt động: số thủ tục, giờ nhập viện, chẩn đoán, thuốc |
| Đợt (`episode_id`) | Các lượt của một bệnh nhân nối nhau không quá 1 giờ | 272, gồm 232 đợt nằm viện thật | Nói về bệnh nhân: số ngày nằm, tái nhập viện, LACE |

Lượt chỉ theo dõi là ba loại `EU OBSERVATION`, `DIRECT OBSERVATION`, `AMBULATORY OBSERVATION`. Trung vị thời gian lưu lại của chúng từ 0,6 đến 1,2 ngày và chúng chiếm toàn bộ 42 dòng thiếu nơi ra viện. `OBSERVATION ADMIT` là theo dõi rồi chuyển thành nằm viện (trung vị 4,85 ngày) nên được tính là nằm viện.

Ngưỡng 1 giờ được chọn vì ba cặp lượt nối tiếp trong dữ liệu cách nhau 0, 1 và 15 phút, còn khoảng cách ngắn kế tiếp là 20,5 giờ. Đặt ngưỡng ở đâu trong khoảng từ 15 phút tới 20 giờ cũng ra cùng kết quả.

## 2. Các chỉ số

| Chỉ số | Cách tính | Lưu ý khi đọc |
|---|---|---|
| Số ngày nằm viện | Từ lúc nhập viện tới lúc ra viện hoặc tử vong, tính theo đợt | 4 ca tử vong có giờ ra viện ghi 00:00 cùng ngày, sớm hơn giờ tử vong; dùng giờ tử vong |
| Tử vong trong viện | Lượt nằm viện có `hospital_expire_flag = 1` chia số lượt nằm viện | Không gồm tử vong sau ra viện |
| Tái nhập viện 30 ngày | Đợt nằm viện kế tiếp bắt đầu trong 30 ngày và không theo hẹn, chia số ca trong mẫu số | Mẫu số: đợt nằm viện thật, ra viện còn sống, không tự ý ra viện, không chuyển sang bệnh viện cấp cứu khác |
| Biến cố 30 ngày | Tái nhập viện như trên hoặc tử vong trong 30 ngày sau ra viện | Đúng kết cục của bài LACE gốc |
| Thời gian trước nhập viện ở Cấp cứu | Từ `edregtime` tới `admittime` | Để trống ở 9 lượt có mốc sai thứ tự |
| Chờ giường | Từ `admittime` tới `edouttime`, ngưỡng báo động 4 giờ | Với lượt chỉ theo dõi, khoảng này là thời gian theo dõi tại chỗ, không phải chờ giường |
| Ngày giường | Số giờ nằm tại đơn vị chia 24 | Không bằng tổng số ngày nằm viện, vì gồm cả lượt khám cấp cứu rồi về |
| Tỷ lệ xét nghiệm bất thường | Số kết quả bất thường chia số kết quả kết luận được | Kết luận được khi có giá trị số và có ít nhất một cận tham chiếu; 19.822 dòng không đủ dữ kiện nằm ngoài mẫu số |
| Bối cảnh xét nghiệm | Ghép theo thời gian lấy mẫu khi nguồn để trống `hadm_id` | Theo khuyến cáo của tài liệu MIMIC-IV: `hadm_id` trong `labevents` được gán chưa đầy đủ |
| Xét nghiệm lặp lại | Lần đo sau hai lần bình thường liên tiếp của cùng chỉ số, cách lần trước không quá 30 giờ | 30 giờ đủ bao một lần "xét nghiệm mỗi sáng" bị trễ |
| Ngưỡng báo động | Kali ≤ 2,8 hoặc ≥ 6,2; Natri ≤ 120 hoặc ≥ 160 mEq/L; Magie ≤ 1,0 hoặc ≥ 4,7; Phosphat ≤ 1,0 mg/dL | Theo bảng của University of Iowa Health Care; mỗi bệnh viện có thể đặt khác |
| Dòng thuốc | Thành phần y lệnh loại MAIN hoặc ADDITIVE, không phải dung môi, dụng cụ, dịch tráng đường truyền | 13.569 trong 18.087 dòng |
| Vào ICU | Tính từ lúc nhập viện, chỉ xét lần vào đầu tiên | 12 lần vào lại ICU để riêng một nhóm |

## 3. Thang điểm LACE

Nguồn: van Walraven và cộng sự (2010). Tổng điểm từ 0 đến 19, từ 10 trở lên là nguy cơ cao.

| Thành phần | Điểm |
|---|---|
| L, số ngày nằm viện | dưới 1 ngày: 0; 1: 1; 2: 2; 3: 3; 4–6: 4; 7–13: 5; từ 14: 7 |
| A, nhập viện cấp cứu | có: 3 |
| C, bệnh kèm theo | tổng trọng số 0–3: giữ nguyên; từ 4: 5 |
| E, số lần vào Cấp cứu trong 6 tháng trước, không tính lần này | 0–3: giữ nguyên; từ 4: 4 |

Trọng số bệnh kèm: nhồi máu cơ tim cũ, bệnh mạch não, mạch máu ngoại vi, đái tháo đường được 1 điểm; suy tim, phổi mạn, gan nhẹ, ung thư được 2; sa sút trí tuệ, mô liên kết được 3; gan vừa và nặng, HIV được 4; ung thư di căn được 6. Khi có thể nặng thì không cộng thêm thể nhẹ.

Giả định của dự án:

- Bài gốc xác định bệnh kèm từ hồ sơ và phỏng vấn. Ở đây suy ra từ mã ICD khi ra viện theo bảng mã của Quan và cộng sự (2005). Bảng mã trong `ref/charlson_lace.csv` cho kết quả trùng với truy vấn `charlson.sql` của nhóm tác giả MIMIC trên cả 109.775 mã của từ điển ICD (`tests/test_charlson.py`).
- Đái tháo đường có biến chứng cũng tính 1 điểm.
- Nhập viện không theo hẹn được coi là nhập viện cấp cứu.

## 4. Khác gì so với chỉ số tái nhập viện của CMS

Quy tắc loại trừ phỏng theo chỉ số tái nhập viện toàn viện (Hospital-Wide Readmission) của CMS nhưng không phải bản sao:

- CMS chỉ tính người từ 65 tuổi có Medicare; dự án tính mọi người lớn.
- CMS loại thêm các đợt điều trị ung thư, tâm thần, phục hồi chức năng; mẫu 232 đợt quá nhỏ để loại tiếp.
- CMS nhận diện nhập viện có kế hoạch bằng thủ thuật và chẩn đoán; dự án dùng loại nhập viện (`ELECTIVE`, `SURGICAL SAME DAY ADMISSION`).
- CMS chuẩn hoá theo nguy cơ; dự án chỉ báo tỷ lệ thô kèm khoảng tin cậy.

Tỷ lệ của dự án vì vậy không so trực tiếp được với số CMS công bố.

## 5. Quy đổi mã

- **ICD-9 sang ICD-10.** Dữ liệu trộn hai phiên bản. Mỗi mã ICD-9 được quy sang một mã ICD-10-CM rồi gom theo ba ký tự đầu. 2.188 trong 2.193 dòng ICD-9 quy đổi được; 5 dòng còn lại là mã nguyên nhân ngoài (E). Quy đổi một–một làm mất phần chi tiết của các mã có nhiều mã tương ứng, chấp nhận được khi chỉ đếm theo nhóm ba ký tự.
- **Thuốc sang ATC.** 598 tên thuốc được gán hoạt chất và mã ATC bằng quy tắc viết tay, sau đó kiểm mọi mã có trong danh mục ATC của WHO. Danh sách ở `ref/thuoc_atc.csv` để người đọc soát lại.

## 6. Cách tính khoảng tin cậy và giá trị p

100 bệnh nhân tạo ra 275 lượt, có người nhập viện 20 lần. Coi mỗi lượt là một quan sát độc lập sẽ cho khoảng tin cậy quá hẹp và giá trị p quá nhỏ. Các hàm trong `phan_tich/thong_ke.py` vì vậy làm việc ở mức bệnh nhân:

- Khoảng tin cậy 95%: rút lại bệnh nhân có hoàn lại 5.000 lần, lấy phân vị 2,5 và 97,5.
- So sánh hai nhóm: xáo nhãn nhóm giữa các bệnh nhân 10.000 lần (kiểm định hoán vị).
- Tỷ lệ rất nhỏ (ngưỡng báo động): khoảng Wilson, vì bootstrap cho kết quả suy biến khi chỉ có vài ca.

`tests/test_thong_ke.py` mô phỏng dữ liệu không có khác biệt thật và cho thấy kiểm định theo bệnh nhân giữ mức báo nhầm quanh 5%, còn kiểm định theo lượt báo nhầm nhiều hơn ít nhất hai lần.

## Tài liệu tham khảo

1. van Walraven C, Dhalla IA, Bell C, và cộng sự. Derivation and validation of an index to predict early death or unplanned readmission after discharge from hospital to the community. CMAJ. 2010;182(6):551–557. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC2845681/
2. Quan H, Sundararajan V, Halfon P, và cộng sự. Coding algorithms for defining comorbidities in ICD-9-CM and ICD-10 administrative data. Med Care. 2005;43(11):1130–1139.
3. Johnson A, Bulgarelli L, Pollard T, Horng S, Celi LA, Mark R. MIMIC-IV Clinical Database Demo (version 2.2). PhysioNet. 2023. https://doi.org/10.13026/dp1f-ex47
4. Tài liệu bảng `labevents` của MIMIC-IV. https://mimic.mit.edu/docs/iv/modules/hosp/labevents
5. Bulger J, Nickel W, Messler J, và cộng sự. Choosing wisely in adult hospital medicine: five opportunities for improved healthcare value. J Hosp Med. 2013;8(9):486–492. https://doi.org/10.1002/jhm.2063
6. University of Iowa Health Care, Department of Pathology. Critical Laboratory Tests and Values. https://www.healthcare.uiowa.edu/path_handbook/Appendix/Common/UN_CRIT_LAB_VAL.html
7. Centers for Medicare & Medicaid Services. Hospital-Wide All-Cause Unplanned Readmission Measure.
8. WHO Collaborating Centre for Drug Statistics Methodology. ATC/DDD Index. https://atcddd.fhi.no/atc_ddd_index/
9. MIT Laboratory for Computational Physiology. mimic-code (giấy phép MIT). https://github.com/MIT-LCP/mimic-code
