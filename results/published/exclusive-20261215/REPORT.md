# Guard 26 · Cấp văn bản khi đề giới hạn nguồn

**Giữ `staticText: json` trên Web.** CLI cùng đạt 11/11 trong nhóm đối chiếu. Phiên bản thử nhanh hơn ở 7 cặp nhưng chậm hơn 17,6% tổng thời gian và tốn thêm 2,5% token. Trên Web có một câu trả lời đúng sau hạn, vẫn tính trượt. Đây là 39 phiên có kết quả chấm, kèm một lần lỗi ghi số liệu. Không suy rộng 11/11 sang việc hằng ngày.

## Thiết kế

[Thay đổi ở Guard 26](https://github.com/MWE-HaTN/agent-harness-bench/commit/1ebd522) giới hạn biến `SOURCE_TEXT` của [Guard 24](../single-20261215/REPORT.md) vào trường hợp phân tích tĩnh một tệp được nêu đích danh, yêu cầu chỉ dùng nguồn đó, đọc trước và trả JSON. Nhánh đối chứng `static-json` chạy chính sách 23. Cả hai vẫn nhận văn bản bằng cơ chế sẵn có. Không tăng quyền, đổi đề gốc, thêm đáp án hoặc đưa hướng giải vào prompt.

[Ba việc mới và phép đo](https://github.com/MWE-HaTN/agent-harness-bench/commit/fb83216) gồm đổi tên trong dự án Python 14 tệp, dạy một khái niệm và đối chiếu kết quả nghiên cứu. Chấm thay đổi dự án bằng cấu trúc mã và các tệp cần giữ nguyên. Mỗi lượt dùng một phiên dsh mới với Qwen4-35B-A3B qua Strata. CLI đổi thứ tự hai nhánh theo bài trong mỗi nhóm, mỗi nhánh một lượt. Những đề này do bên làm harness soạn. Chưa có đánh giá độc lập của người học hay người dùng thực tế.

## Mười một cặp CLI cùng đợt

| Nhóm | Bản | Đúng | Đạt | Giây | Token | Trừ đọc cache | Bước | Gọi công cụ | Lỗi công cụ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [Kiểm tra](source-check.jsonl) | 23 | 2/2 | 2/2 | 138,54 | 93.177 | 38.693 | 8 | 6 | 1 |
| [Kiểm tra](source-check.jsonl) | 26 | 2/2 | 2/2 | 87,57 | 50.409 | 29.213 | 6 | 4 | 0 |
| [Chuyển giao](source-transfer.jsonl) | 23 | 3/3 | 3/3 | 111,46 | 71.918 | 41.425 | 10 | 7 | 0 |
| [Chuyển giao](source-transfer.jsonl) | 26 | 3/3 | 3/3 | 193,56 | 167.743 | 56.757 | 15 | 12 | 1 |
| [Đọc mã](source-data.jsonl) | 23 | 3/3 | 3/3 | 116,44 | 104.556 | 44.485 | 13 | 11 | 1 |
| [Đọc mã](source-data.jsonl) | 26 | 3/3 | 3/3 | 198,90 | 93.587 | 59.970 | 11 | 8 | 0 |
| [Dự án, bài học, nghiên cứu](workloads.jsonl) | 23 | 3/3 | 3/3 | 98,21 | 124.533 | 34.562 | 12 | 20 | 0 |
| [Dự án, bài học, nghiên cứu](workloads.jsonl) | 26 | 3/3 | 3/3 | 66,30 | 92.186 | 26.301 | 10 | 20 | 0 |
| Tất cả | 23 | 11/11 | 11/11 | 464,65 | 394.184 | 159.165 | 43 | 44 | 2 |
| Tất cả | 26 | 11/11 | 11/11 | 546,33 | 403.925 | 172.241 | 42 | 44 | 1 |

Cột trừ đọc cache gồm đầu vào còn lại và toàn bộ đầu ra, không phải hóa đơn. Cả hai cùng đạt sau xử lý định dạng. Trước xử lý, đối chứng đúng 10/11 vì một câu có khung mã, bản thử 11/11. Không có lượt gọi skill, yêu cầu quyền, vi phạm phạm vi hay tự kiểm biến đúng thành sai được ghi nhận trong 22 phiên. Nhóm đối chứng có 1 lần tự kiểm, bản thử có 2. Hai nhánh đều tự kiểm dự án sau sửa. Chưa có bằng chứng nội dung tệp ngay trước lần kiểm từ điểm chấm cuối.

| Chỉ số CLI | Chính sách 23 | Guard 26 |
|---|---:|---:|
| Đầu vào sau khi trừ cache đọc | 92.629 | 90.731 |
| Đọc cache | 235.019 | 231.684 |
| Đầu ra, gồm cả phần suy luận nếu có | 66.536 | 81.510 |
| Trung vị chờ tín hiệu đầu bước 1 | 1,532 s | 1,497 s |
| Trung vị chờ tín hiệu trên mọi bước | 0,745 s | 1,100 s |
| Trung vị đến chữ đầu câu trả lời cuối | 33,023 s | 35,159 s |
| Lượt chậm nhất | 116,36 s | 120,74 s |

[Đồng hồ của dsh](../../../benchmarks/agent/stream_metrics.py) đo đến sự kiện đầu tiên có nội dung suy luận, gọi công cụ hoặc văn bản. Độ trễ hiển thị câu trả lời cuối tính từ đầu lượt. Có đủ 85 bước. Không có bộ đếm độc lập cho mọi token suy luận, nên số bước không đại diện cho độ dài suy luận.

## Vì sao ít bước vẫn chậm

- Sáu cặp có `exclusive_sources` cùng đạt 6/6. Thời gian giảm từ 319,52 xuống 242,92 giây, token từ 195.211 xuống 171.389. Số bước tăng từ 21 lên 22. Chỉ hai lệnh Python thực sự dùng biến đơn. Chưa tách được ảnh hưởng của biến khỏi dao động giữa các phiên.
- Năm cặp còn lại không nhận thay đổi này. Thời gian tăng từ 145,13 lên 303,41 giây. Riêng `delay_buckets` tăng 81,43 giây. Bản thử bỏ hẳn bước tính bằng công cụ nhưng bước trả lời mất 115,65 giây và 20.343 token đầu ra. Đối chứng chỉ mất 2,46 giây ở bước trả lời sau khi tính. Ở `research_trials`, thời gian model chuẩn bị lệnh ngoài Python tăng từ 2,78 lên 78,12 giây. Thời gian công cụ thực thi tương ứng dưới một giây ở mỗi nhánh.
- Cả hai trường hợp chậm nhất vừa nêu đều ngoài điều kiện mới. Cần kiểm tra lặp trước khi quy nguyên nhân cho chính sách. Không chọn lượt nhanh nhất hay loại các lượt chậm.

## Hồi quy một nhánh

[Hai đề Claude cũ](archive.jsonl) đạt 2/2 trong 92,04 giây, 76.063 token. [Năm việc hằng ngày](daily.jsonl) đạt 4/5 trong 67,88 giây, 50.452 token. Bài dạy học trượt sau một bước, không gọi công cụ. Hai lần gọi lặp ở bài sửa mã xảy ra khi đọc lại sau sửa. Không có skill thừa hay vi phạm phạm vi ghi nhận trong bảy phiên này. Chỉ chạy hai đề cũ được chọn, chưa chạy đủ 20 đề.

Lần chạy CLI trước đợt hồi quy dừng ở `re3_ps1_config` với `NameError: name 'static_modes' is not defined` trong bộ đo. Không có hàng điểm cho lần này. Sau [bản sửa](https://github.com/MWE-HaTN/agent-harness-bench/commit/4d20acf) chạy lại cả nhóm trong phiên mới. Không coi lỗi đo là một lượt model đạt.

## Năm cặp dsh Web thực tế

| Nhánh | Đạt | Giây | Bước | Công cụ | Token | Đầu vào ngoài cache đọc | Đầu ra | Trung vị đến câu cuối |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [23](web-control.jsonl) | 4/5 | 264,806 | 15 | 10 | 151.467 | 49.749 | 39.436 | 56,746 s |
| [26](web.jsonl) | 4/5 | 620,763 | 17 | 12 | 277.004 | 52.644 | 93.431 | 103,517 s |

Trên ba bài cùng đạt, đối chứng mất 146,506 giây, 91.392 token. Bản thử mất 217,047 giây, 123.229 token. Không có yêu cầu quyền, lần tự kiểm hay gọi lặp ghi nhận ở cả hai nhánh. Hai nhánh chạy theo khối, bản thử trước, mỗi bài một lần, không kiểm soát độ nóng của cache. Chưa đủ mẫu để ước lượng độ trễ dài hạn.

- `grading_window` mất 30,525 giây ở đối chứng nhưng sai nội dung dù luồng xử lý được đánh dấu `clean`. Bản thử đúng trong 166,585 giây, trong đó 127,050 giây ở bước model chuẩn bị lệnh Python và 0,594 giây thực thi. Cả hai đều không trả JSON trực tiếp từ lệnh tính. Không có bằng chứng để quy lỗi cho một phép tính cụ thể.
- `latency_rollup` đạt trong 87,775 giây ở đối chứng. Ở bản thử, trình duyệt chờ quá hạn 182 giây. dsh tiếp tục và kết thúc sau 237,131 giây, tiêu thụ 96.198 token. Khôi phục số liệu từ đúng phiên tổng hợp, gồm cả chi phí sau hạn. Kết quả muộn qua bộ chấm nội dung, nhưng hết giờ và không xác minh được trạng thái tại hạn. Giữ `answer_ok=false`, `state_ok=null`, `passed=false`. [Bản sửa trình điều khiển](https://github.com/MWE-HaTN/agent-harness-bench/commit/eeb92e6) áp dụng cho các phiên sau. Chưa gặp thêm timeout để xác nhận cách dừng trên phiên thật.
- [Dữ liệu thời gian bổ sung](web-timing.jsonl) của hai phiên đầu được tính lại từ nhật ký, đối chiếu tên bài, số bước và tổng token. Giữ nguyên hai dòng gốc. [Điều kiện vào Web](coverage.json) loại `display_table`, `delay_buckets`, `research_trials` trước khi gửi vì chưa xác nhận được danh sách nguồn giới hạn. Cả ba có đối chiếu CLI.

## Tái lập

Dùng môi trường dsh riêng theo [hướng dẫn](../../../docs/TAI-LAP.md). Chạy `python -B -X utf8 benchmarks/agent/daily_eval.py --arm one-source-ab --suite workloads` và thay tên nhóm bằng `source-check`, `source-data`, `source-transfer`. Đổi sang `--arm one-source` cho `archive` và `daily`. Trên Web chỉ dùng workspace thử có dữ liệu tổng hợp, kiểm tra cấu hình đã nạp rồi chạy [web_eval.py](../../../benchmarks/agent/web_eval.py) với `--all-static` cho từng nhánh. Không dùng chung workspace chứa tài liệu riêng.
