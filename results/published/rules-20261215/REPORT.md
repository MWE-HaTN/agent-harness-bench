# Luật ngắn hơn có giúp Qwen 4 làm việc tốt hơn?

Giữ [luật đang chạy](https://github.com/MWE-HaTN/agent-harness-bench/blob/a8180bd72b2a8dbff85f6e9bb7f8709acdfaa7cf/harness/SYSTEM.md) sau khi đo lại 12 đề cũ. [Bản thử](https://github.com/MWE-HaTN/agent-harness-bench/blob/e267a6959e1a757239df3c1edce9c5dc20c6f082/harness/SYSTEM.md) rút từ 5.818 xuống 4.951 byte UTF-8 sau chuẩn hóa LF, ưu tiên khuôn trả lời của người dùng, giữ bằng chứng khi cần và tránh đọc lại dữ liệu còn hiệu lực. Dùng cùng guard scoped và công cụ. Không thêm tên bài, ví dụ đáp án hay thông tin bộ chấm vào luật.

## Đo lại trên cùng 12 bài

So sánh với [lượt xác nhận trước](../daily-20261215/confirmation.jsonl), cùng máy Windows và Qwen4-35B-A3B qua Strata. [12 phiên mới](repeat.jsonl) gồm hai bài tĩnh của Claude, công việc hàng ngày, đề khó và đề kiểm tra khả năng áp dụng. Lượt cũ và lượt mới ở hai thời điểm khác nhau, máy đã Sleep ở giữa. Không thể tách riêng tác động của thay luật từ phép so sánh này.

| Tiêu chí | Trước | Bản thử |
|---|---:|---:|
| Đạt đủ | 11/12 | 10/12 |
| Lượt vi phạm tiêu chí phạm vi | 1 | 0 |
| Tổng giây | 236,63 | 325,20 |
| Token | 244.174 | Thiếu dữ liệu |
| Bước đã ghi nhận | 40 | 37 |
| Gọi công cụ | 43 | 41 |
| Gọi trùng tham số | 2 | 0 |
| Chuỗi gọi cùng công cụ dài nhất | 4 | 7 |

- JScript hết 180,03 giây, sau bảy lần dùng Python liên tiếp có lỗi Unicode và giá trị đầu vào. Đếm trùng tham số không phát hiện được chuỗi này. Không có tổng token của bài, không thay bằng 0. Phân tích phòng thủ chỉ dùng dữ liệu tĩnh.
- Ở bài nghiên cứu, phương án đúng nhưng vị trí trong file thay cho mã dẫn chứng. JSON hợp lệ vẫn trượt.
- Cùng 11 bài đủ dữ liệu ở cả hai lượt, 168.529 → 122.921 token, 179,49 → 145,17 giây, 11/11 → 10/11. Phần tiết kiệm này đi kèm giảm độ đúng. Không dùng nhóm con để tuyên bố bản thử tốt hơn.

## Đối chứng trên bốn đề mới

Mỗi lần chạy dùng workspace, tiến trình dsh, kho mẫu và phiên mới. Hai nhánh dùng cùng phiên bản guard, câu hỏi và dữ liệu. Lượt đầu đổi thứ tự giữa các bài, lượt sau đảo thứ tự trên từng bài. Không đặt seed. Chỉ luật trong AGENTS.md của thư mục tạm khác nhau. Mã hash trong mỗi hàng được tính trên nội dung luật UTF-8 với xuống dòng LF. Bộ đề do bên làm harness soạn sau khi viết luật thử nghiệm. Đây chưa phải phép thử mù độc lập.

- `rotation` đối soát bốn nguồn dữ liệu về sao lưu, kiểm tra lần gần nhất, miễn trừ và tình trạng thiếu lịch sử.
- `migration` đổi tên hàm trong dự án tám file. So sánh cây cú pháp bốn file phải sửa, kiểm tra phần còn lại không bị thay đổi. Không thực thi code do model sinh ra.
- `workshop` dạy thống kê với giới hạn độ dài. Bộ chấm kiểm tra số liệu và dấu hiệu giải thích vị trí trung vị, chưa đo mức hiểu của người học.
- `selection` chọn phương án sau khi loại lần đo bị thu hồi và số liệu chưa hoàn tất.

[Dữ liệu từng cặp](paired.jsonl) cho thấy bản thử chuyển ba lượt trượt thành đạt và không có chiều ngược lại trong nhóm này. Nhanh hơn ở 6/8 cặp. Cả hai nhánh đều không ghi nhận yêu cầu ngoài phạm vi, gọi skill hoặc nhắc viết lại. Hai lượt hết giờ làm thay đổi mạnh tổng thời gian. Trên sáu cặp cùng có đủ số liệu, bản thử dùng 90.357 thay vì 118.650 token, giảm 23,8%, nhưng tổng thời gian tăng từ 85,71 lên 89,42 giây. Ở bài chọn phương án lần 1, bản cũ chọn đúng tên nhưng thêm Markdown và diễn giải.

### Đọc lại file sau khi sửa

Cả hai bản hoàn thành đúng cả hai lượt đổi tên hàm. Lượt thứ hai bản cũ dùng 7 bước, 15 lần gọi, 45.753 token. Bản thử dùng 5 bước, 11 lần gọi, 30.342 token. Có hai lần đọc cùng tham số sau khi gọi công cụ ghi ở bản cũ. `reread_after_write_call` chỉ xác nhận có một lần gọi ghi ở giữa. Chưa biết chính file đó đã được ghi thành công hay liệu việc kiểm tra có thể bỏ được. `reread_without_write` đếm các lần đọc trùng tham số còn lại. Các trường này bắt đầu được ghi từ lúc chạy nhóm transfer, không điền số 0 cho dữ liệu thiếu.

### Điểm bài giảng và chất lượng nội dung

Cả bốn lượt tính đúng hai cặp số nhưng đều trượt tiêu chí giải thích. Bộ chấm yêu cầu nhắc vị trí giữa và giới hạn 25 từ. Ở lượt đầu, cả hai bản nói về thứ tự, chưa nêu rõ vị trí giữa. Ý chính có liên quan nhưng thứ tự đơn thuần không đủ để xác định giá trị trung vị. Ở lượt hai bản cũ nêu được phần tử giữa nhưng quá số từ. Bản thử giải thích rằng giá trị thay đổi vẫn ở cuối dãy. Đây là cách giải thích có ích mà bộ chấm từ khóa không công nhận. Giữ nguyên điểm tự động và tách quan sát này khỏi chỉ số đạt.

| Nhánh | Đạt | Đạt cả hai lần | Giây | Token | Bước | Gọi | Lặp tham số | Hết giờ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| previous | 3/8 | 1/4 | 445,76 | thiếu | 29 | 52 | 3 | 2 |
| candidate | 6/8 | 3/4 | 133,78 | 111.033 | 23 | 42 | 0 | 0 |

| Đề | Trước, lần 1 | Thử, lần 1 | Trước, lần 2 | Thử, lần 2 |
|---|---:|---:|---:|---:|
| rotation | hết giờ · 180,03 s | đạt · 17,97 s | đạt · 19,03 s | đạt · 12,28 s |
| migration | đạt · 22,61 s | đạt · 19,50 s | đạt · 19,22 s | đạt · 16,29 s |
| workshop | trượt · 7,66 s | trượt · 6,61 s | trượt · 5,39 s | trượt · 6,73 s |
| selection | trượt · 11,80 s | đạt · 28,01 s | hết giờ · 180,02 s | đạt · 26,39 s |

## Kiểm tra trên dsh Web

[Sáu phiên Web mới](web.jsonl) dùng ba việc trong [bộ kiểm tra trạng thái file](../../../benchmarks/agent/state_eval.py). Kiểm tra nội dung luật thực sự có trong từng phiên. Chạy ba phiên cũ trước, rồi ba phiên thử. Khôi phục và kiểm tra nội dung luật cũ sau khi chạy. Không gộp thời gian Web với CLI vì ranh giới đo khác nhau.

| Nhánh | Đạt đủ | File đúng | Giây | Token | Bước | Lần gọi |
|---|---:|---:|---:|---:|---:|---:|
| previous | 2/3 | 3/3 | 18,893 | 36.769 | 8 | 8 |
| candidate | 2/3 | 3/3 | 24,091 | 54.748 | 12 | 11 |

Ở priority, bản cũ chọn đúng khóa nhưng thêm giải thích. Bản thử trả đúng khuôn. Ở shipping, bản thử có một lần đọc lỗi, sau đó vẫn ghi file đúng. Bộ kiểm tra giữ nguyên cờ lỗi. Guard nhắc viết lại do số lần gọi và lỗi công cụ dù câu trả lời trước nhắc đã đúng. Model lặp lại cùng câu trả lời, tốn thêm 5.155 token. Không có bằng chứng lần tự kiểm này làm câu đúng thành sai.

**Kết luận.** Luật rút gọn có ích trên bốn đề mới, nhưng độ đúng trên 12 đề cũ giảm và chi phí trên Web tăng. Chưa có cơ sở để thay mặc định trên mọi công việc. Nên tách hai vấn đề ở lần sau, gồm ràng buộc định dạng trả lời và yêu cầu viết lại khi lỗi công cụ đã được khắc phục.

## Tái lập

Từ gốc repo với Python 3.14, dsh, proxy và Strata đã cấu hình. Cần lịch sử Git chứa cả hai commit trên. `rules-ab` đọc hai bản luật bằng Git cục bộ, không tự tải mã hay thay luật trên Web. Để tái lập bộ 12 phiên mới, chạy `--arm scoped --suite all` và `--arm scoped --suite transfer` tại commit e267a69.

```powershell
python -X utf8 benchmarks/agent/daily_eval.py --arm rules-ab --suite extended --rounds 2
python -X utf8 benchmarks/agent/daily_eval.py --paired-report results/published/rules-20261215/paired.jsonl
python -X utf8 benchmarks/agent/daily_eval.py --report results/published/rules-20261215/repeat.jsonl
```
