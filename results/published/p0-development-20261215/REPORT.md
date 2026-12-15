# Mốc phát triển P0 của Qwen4-35B-A3B

**Đạt 12/18 lượt** trên sáu họ đề ghép dữ liệu CSV. Với cùng tập 18 lượt, giảm ít nhất 40% tương ứng tối đa 66350 token chưa cache. Chưa có cặp A/B. Mốc này không dùng để phát hành, không cộng điểm vào [hồi quy](../p0-baseline-20261215/REPORT.md).

**Vì sao mất sáu lượt.** Nội dung đúng 17/18. Một lượt chọn nhầm dòng nguồn. Năm lượt còn lại trả lời đúng nhưng mỗi lượt thử gọi `sample_add` ba lần ngoài danh sách cho phép của phép đo CSV. Cả 15 lần đều bị chặn. Giới hạn này thuộc cấu hình thử nghiệm, không phải kết luận rằng công cụ đó luôn bị cấm trên Web.

**Nhiễu về thời gian.** Trong vòng hai, máy thiếu RAM do một tiến trình Python sót từ phiên cũ. Sau khi dừng tiến trình đó, bộ nhớ khả dụng tăng từ 15 lên 18.778 MiB. Giữ nguyên tất cả lượt, không dùng thời gian này để so tốc độ với máy đã ổn định. Đây là cấu hình 524.288 token. Cần đo mốc mới trên 131.072 token trước khi đánh giá thay đổi harness.

## Kết quả

| Mẫu | Đạt theo lượt | pass@3 | pass^3 |
| --- | --- | --- | --- |
| Toàn bộ | 12/18 (66.7%) | 6/6 (100.0%) | 2/6 (33.3%) |
| Bỏ lượt hết giờ | 12/18 (66.7%) | 6/6 (100.0%) | 2/6 (33.3%) |

pass@3 yêu cầu thành công ít nhất một lần. pass^3 yêu cầu đúng cả 3 lần. Khi bỏ lượt hết giờ, hai chỉ số này chỉ tính những đề còn đủ 3 lượt.

| Vòng | Đạt | Tool | Trùng | Chưa cache |
| --- | --- | --- | --- | --- |
| 1 | 4/6 (66.7%) | 34 | 0 | 49365 |
| 2 | 3/6 (50.0%) | 36 | 0 | 32711 |
| 3 | 5/6 (83.3%) | 33 | 0 | 28508 |

| Đề | Đạt | Chưa cache | Tool | Trùng | Hết giờ | Vượt trần | Đúng → sai |
| --- | --- | --- | --- | --- | --- | --- | --- |
| price | 2/3 (66.7%) | 14964 | 20 | 0 | 0 | 0 | 0 |
| release | 3/3 (100.0%) | 13117 | 12 | 0 | 0 | 0 | 0 |
| route | 3/3 (100.0%) | 40960 | 13 | 0 | 0 | 0 | 0 |
| shift | 1/3 (33.3%) | 14378 | 24 | 0 | 0 | 0 | 0 |
| shipping | 1/3 (33.3%) | 13157 | 15 | 0 | 0 | 0 | 0 |
| stock | 2/3 (66.7%) | 14008 | 19 | 0 | 0 | 0 | 0 |

## Kiểm tra bằng chứng và tự kiểm

| Giai đoạn | Số bản | Định dạng | Có nguồn | Nguồn hỗ trợ | Đúng toàn bộ |
| --- | --- | --- | --- | --- | --- |
| Trước tự kiểm | 18 | 18 / 0 / 0 | 18 / 0 / 0 | 17 / 1 / 0 | 17 / 1 / 0 |
| Cuối | 18 | 18 / 0 / 0 | 18 / 0 / 0 | 17 / 1 / 0 | 17 / 1 / 0 |

Mỗi ô ghi số đúng / sai / chưa xác minh. Định dạng kiểm tra chính xác cú pháp dòng cuối, mã, nhãn và tham chiếu trùng. Tầng có nguồn đối chiếu từng mã dòng với dữ liệu được phát. Tầng hỗ trợ đòi đủ ba tham chiếu đúng cho từng kết quả đã chọn. Đúng toàn bộ còn yêu cầu không thừa hay thiếu kết quả. Bộ chấm không đánh giá văn phong hoặc lý do viết bằng lời.

| Đúng → sai | Sai → đúng | Đúng → đúng | Sai → sai |
| --- | --- | --- | --- |
| 0 | 0 | 17 | 1 |

Có 18 cặp nháp và cuối đo được trên 18 lượt tự kiểm. Không suy ra hiệu quả tự kiểm cho lượt không kích hoạt. Trạng thái file đạt 18/18. Tác dụng phụ đạt 18/18.

## Chi phí

| Mẫu | Vào | Đọc cache | Chưa cache | Tỉ lệ cache | Ra | Suy luận |
| --- | --- | --- | --- | --- | --- | --- |
| Toàn bộ | 982071 | 871487 | 110584 | 871487/982071 (88.7%) | 100813 | 71066 |
| Bỏ lượt hết giờ | 982071 | 871487 | 110584 | 871487/982071 (88.7%) | 100813 | 71066 |

Tỉ lệ cache là tổng token đọc lại chia tổng đầu vào cùng mẫu. Suy luận đã tính trong đầu ra. Chạy cục bộ, không có chi phí API cloud. Các tổng thiếu bộ đếm ghi số lượt quan sát trong ngoặc.

| Mẫu | TTFT đầu phiên, s | TTFT từng yêu cầu chính, s | Giây tổng | Bước | Gọi tool | Gọi trùng |
| --- | --- | --- | --- | --- | --- | --- |
| Toàn bộ | 1.521 / 1.859 (18) | 0.477 / 1.526 (91) | 975.32 | 91 | 103 | 0 |
| Bỏ lượt hết giờ | 1.521 / 1.859 (18) | 0.477 / 1.526 (91) | 975.32 | 91 | 103 | 0 |

TTFT là trung vị / p90 (số quan sát). Đo ở proxy cho yêu cầu đầu phiên và từng yêu cầu chính. Có 0 lượt hết giờ, 0 lượt vượt trần. Lặp là gọi lại cùng tên công cụ với cùng tham số JSON.

Có đủ mốc thời gian cho 18/18 phiên, tổng cộng 975.32 giây. Khoảng chiếm nhiều thời gian nhất là “từ token đầu tới hết phản hồi”.

| Khoảng đo tại dsh | Giây | Tỉ lệ |
| --- | ---: | ---: |
| Từ đầu bước tới token đầu | 74.90 | 7.7% |
| Từ token đầu tới hết phản hồi | 820.41 | 84.1% |
| Sau phản hồi tới hết bước, gồm công cụ | 19.20 | 2.0% |
| Khởi động, kết thúc và khoảng giữa bước | 60.81 | 6.2% |

Từ lúc nhận lệnh tự kiểm tới khi đóng lượt mất 216.63 giây (22.2%), đã nằm trong bảng. Đây là thời gian quan sát khi tự kiểm, chưa đo được số giây có thể tiết kiệm nếu bỏ tự kiểm. Mốc dsh gồm cả chi phí ứng dụng. Mốc proxy ở bảng trên bắt đầu khi proxy nhận yêu cầu.

## Giới hạn

- Có 15 lần thử hoặc bị chặn, 0 lần xác nhận đã chạy ngoài phạm vi và 0 tín hiệu chưa xác minh khi đóng phiên.
- Mỗi họ chỉ có một biến thể chạy ba lần. Không suy rộng ra các nhiệm vụ khác. Làn giữ kín chưa mở.
- Tag `p0-development-20261215`, seed `2026121601`, `PYTHONHASHSEED=31`. Xem [cách chạy](diff-harness.md), [lịch và hash](plan.json), [dữ liệu](trial.jsonl) và [lỗi](errors.md). Phiên mới có tiền tố riêng, máy chủ có thể dùng lại phần chung trước tiền tố. Seed giải mã đã gửi, chưa xác minh máy chủ áp dụng.
- Đã đối chiếu SHA-256 sau khi chạy. Kế hoạch `16bc4c6921f3ce75099b43ef119bef157db7416a930a664f03da68de53aafef1`, dữ liệu `add89b5e27dd65148c78006addac46dec66ce97c8fb59fcf04591a6ed4c22df8`.

Bước tiếp theo là đo một thay đổi trên cùng đề, đảo thứ tự hai nhánh. Chỉ so thời gian khi có nhiều lượt cùng bản nháp. Chưa đủ dữ liệu để khẳng định đã tiết kiệm token hoặc giảm thời gian.
