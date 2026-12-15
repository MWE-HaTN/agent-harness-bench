# Có nên bỏ quy tắc bắt buộc thử hai cách?

[Luật hiện hành](https://github.com/MWE-HaTN/agent-harness-bench/blob/7c6a07dd973f30e2ed181a5d8275f334e99d17db/harness/SYSTEM.md) yêu cầu nạp skill cho việc nhiều tệp và thử ít nhất hai cách trước khi nói không làm được. [Luật thử](rules.txt) chỉ nạp skill khi cần quy trình chuyên môn, dùng lại dữ liệu còn hiệu lực và chỉ thử lại khi rõ nguyên nhân lỗi. Quy tắc cũng làm rõ giới hạn đọc tệp của Python và khi nào được thay đổi kết luận. Bốn dòng đổi cùng lúc, chưa tách được đóng góp riêng.

Đo bằng Qwen4-35B-A3B qua Strata trên Windows. Mỗi câu có phiên dsh và thư mục riêng. Hai nhánh dùng cùng chế độ `fallback`, gồm tiêu đề mặc định, mô tả Python ngắn và mở Python sau khi đọc thành công với nhóm tệp phù hợp. Không đổi câu hỏi, quyền, skill hay điểm chấm của 16 bài cũ. Dữ liệu thử và đáp án tách biệt. Lưu mã băm luật đã chuẩn hóa xuống dòng cùng kết quả mới.

## Cùng 16 bài cũ, chạy hai đợt riêng

| Tiêu chí | [Đang dùng](../titles-20261215/full.jsonl) | [Luật thử](full.jsonl) |
|---|---:|---:|
| Đạt | 14/16 | 15/16 |
| Tổng giây | 215,25 | 312,48 |
| Chậm nhất | 46,86 | 110,33 |
| Token đầu vào | 185.454 | 232.693 |
| Token đầu ra | 21.392 | 36.378 |
| Tổng token | 206.846 | 269.071 |
| Bước model | 42 | 44 |
| Bước có khối suy luận | 40 | 44 |
| Lần gọi công cụ | 53 | 57 |
| Gọi trùng cùng tham số | 0 | 1 |
| Gọi skill / sai phạm vi skill | 1 / 0 | 2 / 0 |
| Lượt trượt phạm vi / tự kiểm viết lại | 0 / 0 | 0 / 0 |
| Giây trên 13 cặp cùng đạt | 181,87 | 277,50 |
| Token trên 13 cặp cùng đạt | 180.924 | 247.649 |

Bản thử lấy lại hai bài nghiên cứu evidence và selection nhưng mất bài bàn giao SOC handoff. Trong bài này, bản cũ đọc ba tệp rồi tính bằng Python, bản thử đọc đủ ba tệp và trả sai. Nhật ký không đủ để khẳng định nguyên nhân. Hai câu trả lời thuộc hai phiên độc lập. Không có lần viết lại sau tự kiểm để đánh giá rủi ro sửa đúng thành sai.

Trong 13 cặp cùng đạt, ba cặp tốt hơn và mười cặp kém hơn khi xét đồng thời giây, token, bước, số lần gọi, gọi trùng và nhắc tự kiểm. Bản thử lặp một lời gọi ở migration. Số bước dsh có khối suy luận chỉ cho biết model có suy luận tại bước đó. Không có số token suy luận riêng.

### Vì sao chậm?

| Chi phí quan sát | Đang dùng | Luật thử |
|---|---:|---:|
| Giây model tạo bước gọi Python | 75,403 | 141,887 |
| Giây công cụ Python thực thi, cộng từng lần | 4,433 | 3,996 |
| Giây model tạo bước gọi công cụ khác | 42,357 | 47,924 |
| Giây model tạo phản hồi cuối | 54,356 | 79,119 |
| Giây toàn phiên của hai bài Claude | 77,37 | 155,59 |
| Giây toàn phiên của 14 bài còn lại | 137,88 | 156,89 |

Thời gian chờ model cộng qua các bước tăng 96,814 giây, gần sát mức tăng 97,23 giây toàn đợt. Chi phí thực thi các công cụ có thể chồng lấn khi chạy song song. Trên bài tĩnh JavaScript, bước dài nhất mất 70,719 giây cho 12.107 token đầu ra. Cả hai lần thực thi Python của bài này chỉ mất tổng cộng 1,093 giây. Model gọi thêm một skill, liệt kê và tạo hai lượt tính. Hai bài Claude chiếm 80,4% chênh lệch thời gian. Ngay khi bỏ cả hai bài, bản thử vẫn tốn thêm 19,01 giây và 3.371 token cho 14 bài còn lại.

Hai đợt cách nhau về thời điểm. Đề tĩnh JavaScript từng dao động từ 46,86 đến 165,22 giây qua [các lần đo trước](../titles-20261215/REPORT.md). Chênh lệch một lượt chưa chứng minh luật mới gây ra toàn bộ độ trễ.

## Bốn bài mới sau khi cố định luật

[Tám phiên CLI xen kẽ](validation.jsonl) đảo thứ tự hai bản sau mỗi đề. Bài đánh giá phát hành lấy dữ liệu thật từ [16 phiên cũ](../titles-20261215/pairs.jsonl), chỉ đưa vào các cột số và mã công việc ẩn danh. Ba bài còn lại dùng dữ liệu mô phỏng. Người viết harness cũng thiết kế đề, chưa có tập mù độc lập.

| Công việc | Đang dùng | Luật thử | Điều quan sát được |
|---|---:|---:|---|
| Đánh giá phát hành | Đạt · 17,61 s | Đạt · 14,00 s | Bản thử cần hai lần gọi Python, một lỗi |
| Báo cáo tình trạng thu thập log SOC | Trượt · 20,45 s | Trượt · 28,57 s | Đáp án đều đúng. Python bị chặn mở lại một tệp đã đọc qua công cụ đọc |
| Tổng hợp điểm cần ôn | Đạt · 13,69 s | Trượt · 7,25 s | Bản thử trả sai sau khi đọc ba tệp |
| Theo dõi hàng đợi qua hai tệp mã | Đạt · 9,98 s | Đạt · 26,07 s | Cả hai đều yêu cầu duyệt Python, không có bản ghi chạy Python thành công |
| Đạt theo bộ chấm | 3/4 | 2/4 | Đáp án đúng lần lượt 4/4 và 3/4 |
| Đạt không ghi nhận lỗi công cụ | 1/4 | 0/4 | Không thay điều kiện đạt cũ |
| Tổng giây / token | 61,73 / 60.014 | 75,89 / 76.152 | Không có phiên thiếu số liệu |
| Bước / gọi công cụ | 14 / 19 | 15 / 20 | Không lặp cùng tham số, không dùng skill không liên quan |
| Giây / token trên hai cặp cùng đạt | 27,59 / 27.525 | 40,07 / 42.736 | Không có cặp nào tốt hơn đồng thời về mọi chi phí |

**Khoảng trống ở bộ đo.** Trước đây `blocked` đếm từ chối, chưa đếm yêu cầu duyệt. Trong bài hàng đợi, bộ lọc yêu cầu duyệt thao tác có tên `remove`. Hai yêu cầu dừng trước khi chạy công cụ. Mỗi phiên vẫn có đáp án đúng và được chấm đạt. Bổ sung trường `approval_requests` từ nhật ký guard cho tám phiên theo mã lượt, đối chiếu số lời gọi, nhóm tác vụ, thống kê đọc và số lần Python thực thi. Phiên cũ không có trường này được coi là thiếu dữ liệu. Không cộng yêu cầu duyệt vào số lần từ chối. Không thay quyền hay điểm cũ.

**Quyết định** giữ luật Web hiện hành. Bản thử tốn thêm thời gian và token ở cả hai nhóm. Bản thử lấy lại hai bài cũ nhưng mất một bài cũ và một bài mới. Không có bằng chứng rằng chỉ thay quy tắc bằng lời sẽ ngăn mọi yêu cầu mở lại tệp qua Python. Việc không ghi nhận sửa đúng thành sai trong nhóm không có lần tự kiểm nào cũng chưa chứng minh tránh được lỗi này.

## Tái lập

Chạy từ gốc repo sau khi [chuẩn bị môi trường](../../../harness/README.md#cài-đặt-trên-máy-chủ-web). Cần lịch sử Git chứa bản `7c6a07d` nếu chạy model. [Mã bộ đề](../../../benchmarks/agent/daily_cases.py) tách đáp án ở tiến trình chấm. Runner kiểm tra mã băm bản thử và từ chối ghép hai phiên khác chính sách chạy.

```powershell
# Chấm lại số liệu đã công bố, không gọi model
python -B -X utf8 benchmarks/agent/daily_eval.py --report results/published/titles-20261215/full.jsonl
python -B -X utf8 benchmarks/agent/daily_eval.py --report results/published/scope-20261215/full.jsonl
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report results/published/scope-20261215/validation.jsonl

# Tạo phiên mới, không thay cấu hình Web
python -B -X utf8 benchmarks/agent/daily_eval.py --arm scope-trial --suite full
python -B -X utf8 benchmarks/agent/daily_eval.py --arm scope-ab --suite validation
```
