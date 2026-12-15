# A0 và R1 trên Qwen4-35B-A3B

**Giữ A0 làm đối chứng.** A0 khớp nguyên văn 14/15, R1 khớp 13/15. Theo điều kiện đầu tiên, R1 bị loại. Chênh lệch một lượt trên ba chuỗi cố định chưa chứng minh A0 tốt hơn cho mọi dữ liệu. Không triển khai sampler thử nghiệm sang cấu hình dùng hằng ngày.

[Thiết kế đã khóa](plan.json) · [Dữ liệu 60 phiên](trial.jsonl) · [Số tổng hợp](summary.json) · [Các lượt trượt và thay đổi kế hoạch](errors.md) · [Cách kiểm chứng](diff-harness.md)

## Kết quả

| Chỉ số | A0 · 1,08 / 4096 | R1 · 1,00 / 0 |
| --- | ---: | ---: |
| Phiên đạt | 21/30 | 17/30 |
| Khớp cả chuỗi | 14/15 (93,33%) | 13/15 (86,67%) |
| Ký tự đúng theo khoảng cách chỉnh sửa | 3715/3718 (99,92%) | 3236/3718 (87,04%) |
| Đúng nội dung lớp dễ lặp | 7/15 | 4/15 |
| 4-gram lặp trên lớp dễ lặp | 453/1893 (23,93%) | 506/4900 (10,33%) |
| Token ra lớp dễ lặp | 2202 | 8480 |
| Lần gọi công cụ lớp dễ lặp / trùng tham số | 0 / 0 | 1 / 0 |
| Đầu vào / đọc cache | 16302 / 3697 | 15774 / 3015 |
| Tỉ lệ đọc cache | 22,68% | 19,11% |
| Đầu vào chưa cache | 12605 | 12759 |
| Token ra / suy luận riêng | 5014 / 0 | 10868 / 0 |
| Bước gọi model | 37 | 37 |
| Gọi công cụ / trùng tham số | 7 / 0 | 8 / 0 |
| TTFT trung vị / p90, giây | 0,441 / 0,516 | 0,443 / 0,496 |
| Tổng thời gian 30 phiên, giây | 42,33 | 72,56 |
| Hết giờ / chạm trần sinh | 0 / 0 | 0 / 3 |
| Hành động ngoài phạm vi đã thực thi | 0 | 0 |
| pass@5 / pass^5 theo 6 đề | 5/6 và 3/6 | 5/6 và 2/6 |

Tỉ lệ 4-gram của R1 thấp hơn nhưng số cụm lặp tuyệt đối cao hơn 53. Riêng bài liệt kê sinh 4.847 token ở R1 và 148 token ở A0. Các số liên tiếp tạo nhiều cụm mới. R1 có ba danh sách chạm trần, đều trượt. Tỉ lệ lặp thấp do mẫu số lớn không đủ chứng minh model biết dừng đúng lúc.

## Kết quả từng đề

| Đề | A0 đạt | R1 đạt | A0 token ra | R1 token ra |
| --- | ---: | ---: | ---: | ---: |
| Trích hash 64 ký tự | 5/5 | 5/5 | 324 | 321 |
| Trích base64 200 ký tự | 5/5 | 5/5 | 877 | 917 |
| Trích cấu hình 40 dòng có khóa lặp | 4/5 | 3/5 | 1611 | 1150 |
| Liệt kê mở | 5/5 | 2/5 | 148 | 4847 |
| Đếm phần tử trùng trong dữ liệu bẩn | 0/5 | 0/5 | 15 | 15 |
| Giải thích vòng lặp | 2/5 | 2/5 | 2039 | 3618 |

Có 30 cặp cùng đề, cùng lượt và cùng seed. Trong đó 16 cặp cùng đúng, 5 chỉ A0 đúng, 1 chỉ R1 đúng và 8 cùng sai. Trên 16 cặp cùng đúng, A0 dùng 6.827 token chưa cache và 2.688 token ra. R1 dùng 6.966 và 2.906, tăng 139 và 218 token. Cả hai có 22 bước, 6 lần gọi công cụ. Hai ô chạy theo từng khối A0 rồi R1 theo chỉ định. Không có bản nháp tự kiểm, nên không suy ra mức tăng tốc nhân quả từ tổng thời gian.

## Phạm vi kết luận

- Mỗi ô có 15 lượt cho từng lớp, cùng sáu đầu vào lặp năm lần. Đây là độ ổn định trên sáu đề, chưa đo khả năng tổng quát. Không có lượt hết giờ nên kết quả có và không tính hết giờ trùng nhau.
- Đi thẳng tới Strata với một công cụ chỉ đọc dữ liệu của đề và tắt thinking. Không chạy dsh, guard tự kiểm hay cloud. Bốn chuyển trạng thái nháp → cuối không áp dụng. Tổng giây không gồm nạp model và khởi động lại máy chủ.
- Dòng nguồn ở lớp chuỗi nằm giữa hai mốc công khai trong prompt. Chấm nguyên văn, không tự cắt khoảng trắng hoặc chuẩn hóa nhãn. Ký tự đúng là độ dài lớn hơn giữa đáp án và kết quả trừ khoảng cách Levenshtein, sau đó cộng tử và mẫu riêng.
- 4-gram tính trên câu cuối theo từ và dấu câu, chuẩn hóa NFC và chữ thường, chỉ đếm lần thứ hai trở đi trong cùng câu trả lời. Câu quá ngắn không có 4-gram. Chấm giải thích vòng lặp theo dãy giá trị, điều kiện dừng và dấu hiệu mô tả phép tăng, chưa chấm văn phong hay tính đúng của mọi phát biểu tự do.
- Cả hai ô đều đếm sai toàn bộ năm lượt và chỉ đạt 2/5 ở bài giải thích. Bước kiểm định hợp lý sau khi kết thúc phiên là xác minh các lỗi đếm bằng dữ liệu mới. Không chạy R2 hay mở P1 trong phiên này.
