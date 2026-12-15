# Model có ngừng mở lại tệp khi đổi mô tả đầu vào Python?

Mô tả ngắn đang dùng trên Web nói rõ Python không đọc được thư mục làm việc. Ở nhánh thử `values`, giới hạn này được đặt ngay tại trường `code` trong định nghĩa công cụ, cùng yêu cầu truyền dữ liệu đầu vào ngay trong mã. Không đổi cách chạy Python, quyền, câu hỏi, luật hệ thống hay skill. [Mã đã chạy](https://github.com/MWE-HaTN/agent-harness-bench/tree/678b3ad8267e4e489aa7c7c1ca31775dd691947e) chỉ bật thử nghiệm qua biến môi trường của từng phiên MCP.

Đo 40 phiên dsh CLI mới trên Windows, Qwen4-35B-A3B qua Strata, tắt yêu cầu model đặt tên. Trong mỗi cặp xen kẽ, hai nhánh dùng môi trường riêng với cùng dữ liệu. Đảo thứ tự nhánh sau mỗi đề. Tám bài có tên nhóm `web-files` dùng cùng dữ liệu với Web và chạy qua CLI trong thí nghiệm này.

## 16 bài hồi quy

| Chi phí | [Đang dùng, đợt trước](../titles-20261215/full.jsonl) | [Mô tả tại trường code](full.jsonl) |
|---|---:|---:|
| Đáp án đúng | 14/16 | 14/16 |
| Đạt đầy đủ | 14/16 | 13/16 |
| Đạt không ghi nhận lỗi công cụ | 13/16 | 13/16 |
| Giây | 215,25 | 316,15 |
| Giây ở lượt chậm nhất | 46,86 | 125,82 |
| Token đầu vào | 185.454 | 261.104 |
| Token đầu ra | 21.392 | 38.237 |
| Tổng token | 206.846 | 299.341 |
| Bước model / gọi công cụ | 42 / 53 | 44 / 57 |
| Gọi Python / gọi công cụ trùng tham số | 8 / 0 | 7 / 1 |
| Giây trên 12 cặp cùng đạt | 142,72 | 167,96 |
| Token trên 12 cặp cùng đạt | 157.400 | 163.197 |

Bản thử trả đúng bài tĩnh JavaScript nhưng bị chặn một lần sau khi model chọn gọi Python. Lượt này có ba lần gọi Python và hai lỗi trả về. Bài đối chiếu bằng chứng evidence vẫn sai. Bản thử lấy lại selection nhưng mất workshop, một bài dạy học. Cả hai đợt không ghi nhận skill ngoài phạm vi hoặc nhắc tự kiểm. Bản thử có một lời gọi trùng ở migration.

Hai bài Claude chiếm 163,54 giây trong 316,15 giây của bản thử. Trên 14 bài còn lại, số lần gọi Python giảm từ 6 xuống 3. Cả hai đều đạt 12/14 sau 35 bước và 47 lần gọi. Tổng thời gian tăng 137,88 → 152,61 giây, token tăng 146.592 → 154.551. Giảm số lần dùng một công cụ chưa đủ để giảm chi phí. Hai nhóm hồi quy chạy ở hai thời điểm khác nhau, có biến động lớn ở bài JavaScript.

## Bốn cặp trên đề kiểm tra mới

| Tiêu chí | Đang dùng | Mô tả tại trường code |
|---|---:|---:|
| Đạt | 3/4 | 2/4 |
| Đạt không ghi nhận lỗi công cụ | 2/4 | 1/4 |
| Tổng giây | 59,08 | 68,35 |
| Tổng token | 53.560 | 62.144 |
| Bước / gọi công cụ | 13 / 18 | 14 / 19 |
| Gọi Python | 5 | 6 |
| Bị chặn / yêu cầu duyệt | 0 / 0 | 1 / 1 |

Trong [tám phiên xen kẽ](validation.jsonl), hai bản đều giải đúng bài đánh giá phát hành và sức khỏe nguồn log. Bài sức khỏe nguồn log từng trượt ở cả hai nhánh trong [lần đo trước](../scope-20261215/REPORT.md). Lần này cả hai đều vượt qua, kể cả nhánh giữ nguyên mô tả. Nhánh thử trượt bài điểm ôn tập, vừa sai đáp án vừa có thao tác bị chặn. Cả hai đều trượt bài hàng đợi. Không có cơ sở quy mọi thay đổi về độ đúng cho mô tả công cụ.

## Tám cặp dữ liệu nhiều tệp

[Tất cả 16 phiên](cli-files.jsonl) đều đạt. Mỗi nhánh có một phiên đạt sau lỗi công cụ.

| Tiêu chí | Đang dùng | Mô tả tại trường code |
|---|---:|---:|
| Thời gian | 114,38 s | 97,96 s |
| Chậm nhất | 22,28 s | 15,83 s |
| Token | 89.680 | 80.093 |
| Bước / gọi công cụ | 23 / 38 | 22 / 37 |
| Gọi Python | 7 | 6 |

Bản thử giảm 14,4% thời gian và 10,7% token trong nhóm này. Năm cặp cải thiện mà không tăng chi phí nào, hai cặp kém hơn và một cặp phải đánh đổi. Kết quả này không lặp lại trên bốn cặp ở nhóm trên.

**Quyết định** giữ mô tả ngắn trên Web. Trên toàn bộ 12 cặp xen kẽ, điểm giảm 11/12 → 10/12, thời gian giảm 173,46 → 166,31 giây và token giảm 143.240 → 142.237. Cả hai đều dùng 36 bước, 56 lần gọi công cụ và 12 lần gọi Python. Bản thử vẫn có một thao tác bị chặn và một lần cần duyệt. Không có bằng chứng rằng chuyển mô tả sang trường đầu vào loại bỏ các lỗi mở tệp. Không chọn cấu hình dựa trên riêng nhóm có kết quả tốt.

## Lệnh tái lập trên CLI

Từ gốc repo, dùng môi trường dsh và Strata đã thiết lập theo [hướng dẫn](../../../harness/README.md#cài-đặt-trên-máy-chủ-web).

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm values --suite full
python -B -X utf8 benchmarks/agent/daily_eval.py --arm values-ab --suite validation
python -B -X utf8 benchmarks/agent/daily_eval.py --arm values-ab --suite web-files
```

Chỉ đọc số liệu có sẵn bằng lệnh sau.

```powershell
$dir = "results/published/inputs-20261215"
python -B -X utf8 benchmarks/agent/daily_eval.py --report "$dir/full.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$dir/validation.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$dir/cli-files.jsonl"
```
