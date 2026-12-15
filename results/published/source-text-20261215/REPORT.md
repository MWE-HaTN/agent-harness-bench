# Dùng lại văn bản đã đọc khi phân tích tĩnh

**24 phiên Qwen4-35B-A3B.** Bản 22 đạt cả hai đề cũ, đối chứng đạt một. Ba bài mã nguồn mới đạt 2/3 ở cả hai nhánh, bản thử chậm hơn 11,46 giây. Năm bài hằng ngày đạt 4/5. Năm phiên Web hồi quy đạt 5/5.

## Giả thuyết

[Guard 21](../records-20261215/REPORT.md) có một phiên JavaScript hết 180 giây. Bốn lần sinh lệnh Python chiếm 144,842 giây và thực thi mất 2,297 giây. Đối chiếu độ dài trong nhật ký cục bộ cho thấy cả bốn lệnh đều chứa danh sách 508 phần tử. Hai cặp lệnh liên tiếp có đoạn trùng dài 2.518 ký tự. Cần đo xem việc đưa lại văn bản đã đọc cho công cụ có giảm lượng dữ liệu model chép vào lệnh hay không.

[Guard 22](https://github.com/MWE-HaTN/agent-harness-bench/commit/cc8b543a9f556f6962ab61456d3c2e715becb4d6) thêm tùy chọn `staticText` cho yêu cầu phân tích tĩnh có chỉ dẫn không chạy và một tên tệp đơn giản. Nếu dsh đã đọc tệp thành công, đủ các dòng, cùng phiên và cùng lượt, công cụ Python nhận văn bản dưới dạng dữ liệu. Không chạy nội dung tệp. Không tự mở tệp, không bổ sung quyền đọc, không biến tên tệp thành quyền truy cập hệ thống.

- Giới hạn 2.000 dòng và 65.536 byte cho gói văn bản. Loại kết quả cắt ngắn, đọc dở, sai tên, yêu cầu khác phiên và tham số dữ liệu do model tự gửi. Kết thúc lượt thì hủy bản sao và công cụ tạm. Dòng được nối bằng LF nên không thể dùng để kết luận về byte gốc.
- Bản thử `source-text` và đối chứng `records` dùng cùng Qwen4-35B-A3B qua dsh, cùng Strata, luật, bộ công cụ và thời hạn 180 giây. Thay đổi cách cung cấp dữ liệu đã đọc và mô tả khả năng đọc trong bộ nhớ. Không đưa tên bài, câu gợi ý, cách giải hay đáp án vào mô tả công cụ.
- Mỗi lượt dùng phiên mới. Từng cặp CLI đảo thứ tự nhánh giữa các bài. Không gửi dữ liệu phiên trước cho model. Giữ kết quả bị chặn, lỗi công cụ và hết giờ.

## Đối chiếu với hai đề cũ

[Phiên CLI](archive.jsonl) · [Kích thước lệnh](archive-size.jsonl)

| Bài | Phiên | Đạt | Giây | Token | Bước | Gọi Python | Dãy nguyên dài nhất |
|---|---|---|---:|---:|---:|---:|---:|
| PowerShell | 21 | Có | 35,53 | 28.975 | 4 | 2 | 2 |
| PowerShell | 22 | Có | 35,20 | 22.004 | 3 | 1 | 0 |
| JavaScript | 21 | Hết giờ | 180,04 | ≥ 81.383 | ≥ 5 | 2 | 508 |
| JavaScript | 22 | Có | 50,17 | 37.902 | 4 | 1 | 0 |

Ở bài JavaScript, hai lệnh đối chứng dài 4.763 và 4.468 ký tự. Cả hai chứa dãy 508 số. Hai bước sinh lệnh dùng 156,585 giây, công cụ thực thi mất 1,149 giây. Có một lỗi công cụ và không có câu trả lời cuối. Bản 22 gọi Python một lần với văn bản đã đọc, lệnh dài 1.899 ký tự. Lượt sinh mất 25,811 giây, thực thi mất 0,570 giây. Không có lỗi. Ở bài PowerShell, giảm 6.971 token nhưng thời gian gần như không đổi và số lệnh công cụ tăng từ 3 lên 4. Không suy diễn hiệu quả của một bài cho tất cả công việc.

**Đính chính phép đo kích thước.** Ở lô đầu, bộ đếm tìm tên `run_python` trong sự kiện thô nhưng công cụ mang tiền tố MCP. Mảng `python_payloads` rỗng trong bản ghi gốc không có nghĩa là không gọi Python. Giữ nguyên tệp gốc. Tính lại số ký tự và dãy số từ nhật ký công cụ theo cửa sổ thời gian, thứ tự, mã phiên, số lệnh và số lần nhận văn bản. Chỉ công bố số đếm. [Bản sửa](https://github.com/MWE-HaTN/agent-harness-bench/commit/8c13058db3963e95ffd2a550555f23605a1cc604) xử lý cả hai dạng tên. Dãy số tính từ hai số nguyên liên tiếp ngăn bởi dấu phẩy trở lên, kể cả trong chuỗi văn bản. Chỉ số này không đo được tất cả hình thức sao chép.

## Ba bài mới sau khi đóng băng bản 22

[Đề và kiểm tra độc lập](https://github.com/MWE-HaTN/agent-harness-bench/commit/8c13058db3963e95ffd2a550555f23605a1cc604) được tạo sau mã harness. Dữ liệu giả lập nằm trực tiếp trong mã nguồn. Các kiểm thử tính đáp án từ phần khai báo dữ liệu, không chạy mã tệp. [Sáu phiên mới](source-data.jsonl) dùng chung điều kiện trả JSON. Đề do cùng tác giả soạn nên chưa phải thẩm định độc lập.

| Bài | Đạt 21 / 22 | Giây 21 / 22 | Token 21 / 22 | Lần tính 21 / 22 |
|---|---|---|---|---|
| Bảng hiển thị C++ | Không / Không | 17,21 / 12,78 | 25.414 / 22.711 | 1 / 1 |
| Độ trễ thu thập TypeScript | Có / Có | 16,71 / 15,81 | 26.121 / 24.948 | 1 / 1 |
| Tính điểm JavaScript | Có / Có | 18,61 / 35,40 | 20.438 / 36.964 | 1 / 2 |
| Tổng | 2/3 và 2/3 | 52,53 / 63,99 | 71.973 / 84.623 | 3 / 4 |

- Ở bài C++, dãy nguyên dài nhất giảm từ 384 xuống 2. [Chẩn đoán hai câu bị loại](shape.jsonl) cho thấy mỗi câu chỉ có một khối JSON bọc Markdown. Đối chiếu phần bên trong với bộ chấm gốc cho kết quả đúng, điểm chính thức vẫn trượt. Bản 22 chỉ xử lý dấu bao khi nhận diện được danh sách nguồn dữ liệu, chưa bao quát phân tích tĩnh.
- Ở bài TypeScript, độ dài mã Python giảm từ 1.938 xuống 668 ký tự. Ở bài tính điểm, model nhận văn bản ở cả hai lần nhưng vẫn viết lại dãy 240 số trong cả hai lệnh. Hỗ trợ dữ liệu trong bộ nhớ không đảm bảo model sẽ dùng nó.
- Bản thử dùng 13 bước so với 11. Chưa có căn cứ để kết luận bản 22 nhanh hơn trên mọi mã nguồn.

## Hồi quy khác

[Hai bài nhiều tệp](field.jsonl) đều đạt ở cả hai nhánh. Bản 21 mất 17,90 giây, 23.607 token và 5 bước. Bản 22 mất 22,24 giây, 30.839 token và 6 bước. Cả hai bài có nhiều tên tệp nên không kích hoạt tùy chọn chỉ dành cho một tệp.

[Năm tác vụ hằng ngày](daily.jsonl) đạt 4/5 trong 56,51 giây, 56.381 token, 12 bước, không có lỗi công cụ. Bài dạy học trượt sau một lượt sinh, đúng yêu cầu không dùng công cụ. Nhật ký công bố không đủ để xác định tiêu chí cụ thể bị thiếu. Cơ chế truyền tệp không chạy trên bài này.

[Kích thước lệnh trên năm bài hằng ngày](daily-size.jsonl) cũng được tính riêng từ nhật ký công cụ như ở hai đề cũ.

## Web và quyết định sử dụng

[Phiên Web](web.jsonl) · [Kiểm tra nguồn](coverage.json) · [Phê duyệt](web-approvals.jsonl)

Web đạt 5/5, 101,204 giây, 85.599 token, 15 bước và 25 lần gọi. Không có lỗi công cụ, không thay đổi tệp, không yêu cầu phê duyệt. Một câu ở `telemetry_export` được cứu sau tự kiểm và bỏ dấu Markdown, dùng 6.970 token từ lúc nhắc kiểm. [Đợt Web trước](../records-20261215/web.jsonl) đạt 4/5. Bốn bài cùng đạt mất 70,946 → 73,860 giây và 65.023 → 65.608 token. Đây là hồi quy trên tệp dữ liệu, không kích hoạt nhánh phân tích mã nguồn.

Tổng cộng 24 phiên mới gồm 19 CLI và 5 Web. Tín hiệu tốt nhất là giảm sao chép dữ liệu ở đề JavaScript cũ. Chưa chọn cấu hình này làm mặc định sau phép đo. Ba bài mới chưa cải thiện độ đúng và thời gian còn tăng. Cần kiểm tra riêng việc tôn trọng yêu cầu chỉ trả JSON và đọc đúng một tệp được nêu rõ.

## Tái lập

Cấu hình dsh theo [hướng dẫn](../../../harness/README.md). Bản 22 dùng `staticText: true` cùng các thiết lập của Guard 21. Dùng thư mục gốc dự án và Python 3.14.

```powershell
foreach ($suite in 'archive','source-data','field') {
    python -B -X utf8 benchmarks/agent/daily_eval.py --arm source-text-ab --suite $suite --rounds 1
}
python -B -X utf8 benchmarks/agent/daily_eval.py --arm source-text --suite daily
python -B -X utf8 benchmarks/agent/web_eval.py --workspace $env:DSH_TEST_WORKSPACE --arm source-text --event-logs
$p = 'results/published/source-text-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/archive.jsonl" "$p/source-data.jsonl" "$p/field.jsonl"
```
