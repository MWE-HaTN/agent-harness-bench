# Dừng rồi tiếp tục trong dsh Web · Guard 32 · 15/12/2026

**9/10 phiên hoàn thành đúng công việc sau khi tải lại trang. Điểm nghiêm ngặt là 0/10.** Cả mười bước bị ngắt đều thiếu số token cuối. Không thể so sánh tổng token chính xác giữa phiên bị ngắt và phiên liền mạch. Bảy phiên CLI liền mạch đạt 7/7, chậm hơn mốc cũ.

## Qwen4-35B-A3B đã làm gì trên Web?

Mỗi lần dùng một phiên và thư mục tạm mới. [Bộ đo](../../../benchmarks/agent/resume_eval.py) chờ dsh xác nhận công cụ đã xong, bấm Stop, kiểm tra sự kiện hủy và trạng thái tệp, tải lại trang rồi gửi đúng “Tiếp tục.” trong cùng phiên. Không bổ sung đề, đáp án, danh sách việc còn lại hay thông tin riêng cho từng bài. Hai trường hợp cuối dùng lại hai dự án với điểm dừng khác. Có tám đầu bài riêng biệt.

| Khi bấm Stop | Đạt sau tiếp tục | Đạt nghiêm ngặt | Giây trước / sau | Bước trước / sau | Lệnh trước / sau | Token sau | Tổng token tối thiểu |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Sau đọc dữ liệu](reads.jsonl) | 2/2 | 0/2 | 7,176 / 81,460 | 4 / 4 | 6 / 2 | 47.346 | 54.673 |
| [Sau ghi vào dự án](after.jsonl) | 5/6 | 0/6 | 211,025 / 111,225 | 31 / 15 | 78 / 17 | 192.903 | 394.013 |
| [Sau đọc, trước lần ghi đầu](pending.jsonl) | 2/2 | 0/2 | 11,832 / 68,884 | 6 / 9 | 9 / 24 | 94.462 | 120.917 |
| Tổng | 9/10 | 0/10 | 230,033 / 261,569 | 41 / 28 | 93 / 43 | 334.711 | 569.603 |

- Cả mười lượt sau đều kết thúc bình thường, đúng phạm vi, không hỏi quyền. Không thấy gọi skill ngoài yêu cầu. Sáu dự án đã thay đổi đủ tập tệp trước khi dừng, sau đó model không ghi lại lần nào. Hai dự án còn nguyên lúc dừng đều hoàn thành với một lần ghi mỗi dự án. Không có lệnh ghi trùng bị chặn trong mười phiên thực tế. Nhánh chặn được thử riêng bằng kiểm thử tự động.
- Đạt sau tiếp tục đòi hỏi cả câu trả lời, trạng thái tệp, phạm vi, trình duyệt và lượt cuối đều đạt. Điểm chính thức còn kiểm tra lượt đầu. Cả mười lượt đó có cờ `usage_incomplete`. Giữ nguyên `passed=false` trong dữ liệu. Thời gian là tổng thời gian các lượt dsh, không tính thao tác tải trang giữa hai lượt. Số bước có tính bước bị hủy.
- [Phần đo được](prefix.jsonl) lấy từ các bước có bộ đếm trước khi hủy, ghép theo nhóm và tên bài. Bản ghi lượt đầu của tám phiên đầu được dựng lại từ sự kiện dsh sau khi bổ sung [hỗ trợ đọc một phần](../../../benchmarks/agent/trajectory.py). Không ước lượng token bị mất. Các dòng ở tệp này không phải phiên mới.
- Mốc cũ cùng mã băm đầu vào khi chạy liền mạch trên Web đạt [2/2 đọc](../typed-input-20261215/web.jsonl) trong 50,534 giây và [6/6 sửa](../typed-input-20261215/web-edits.jsonl) trong 160,872 giây. Tám phiên bị ngắt tương ứng tốn 410,886 giây. Khác số lượt, thời điểm và cấu hình. Chưa có cặp đối chứng cùng bị ngắt để kết luận tác động riêng của Guard 32.

### Lỗi ở dự án đổi cấu trúc dữ liệu

Ở `result_schema`, model sửa bảy tệp, bị ngắt sau 85,083 giây, đọc lại bảy tệp rồi dùng thêm 76,846 giây. Câu cuối dài 141 từ thay vì mảng JSON. Dựng lại bảy thay thế văn bản trên bản sao trong thư mục tạm và kiểm tĩnh bằng bộ chấm cũ cho thấy nội dung tệp đạt khi tách riêng phần định dạng. Không chạy mã được sửa. Cả bản trước và sau tự kiểm đều trượt, nên đây là một lần tự kiểm tốn thêm chi phí mà không sửa được lỗi. Khi dừng trước khi ghi trong một phiên khác, model hoàn thành đúng bài này. Không dùng lượt đó thay cho lượt trượt.

### Chi phí tự kiểm sau khi tiếp tục

[Ba bước tự kiểm](review.jsonl) dùng **49.558 token và 76,127 giây**. Không bước nào gọi thêm công cụ. Ở `config_contract` và `soc_retention`, văn bản trước và sau giống hệt nhau, đều đạt. Ở `result_schema`, cả hai bản đều không đọc được thành mảng JSON. Chưa thấy bản đúng nào bị sửa sai. Thời gian đo từ cuối bước trước đến cuối bước tự kiểm, đã nằm trong bảng tổng. Chưa thể tính toàn bộ phần này là chi phí có thể bỏ qua.

### Phạm vi của tính năng

[Guard](../../../harness/guard/resume.mjs) nhận yêu cầu tiếp tục ngắn sau lượt bị hủy, lỗi hoặc hết token, phân loại lại yêu cầu gốc theo chính sách hiện hành và đối chiếu dấu băm lệnh ghi. Không tự gửi lại lệnh, kết quả, quyết định cấp quyền hay văn bản do model tạo. Kết quả ghi chưa rõ hoặc có yêu cầu cấp quyền sẽ khóa ghi khi tiếp tục. Không nhận ra mọi cách sửa tương đương bằng tham số khác. Chưa thử mất lịch sử, nén ngữ cảnh giữa chừng, người khác sửa tệp hoặc tắt hẳn máy chủ.

## Bảy phiên liền mạch để kiểm tra hồi quy

Dùng nhánh `word-limit` cùng `--resume-scope`, mỗi bài một phiên mới. Cả bảy đều bật tùy chọn, không phiên nào kích hoạt khôi phục. So với các lượt `checked-edit` đã công bố có cùng mã băm đầu vào. Chỉ có một lượt mỗi bài mỗi mốc.

| Nhóm | Đạt | Giây | Token | Đầu vào ngoài cache đọc | Bước | Lệnh | Trùng |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Hai bài cũ, mốc trước](../typed-input-20261215/archive.jsonl) | 2/2 | 51,18 | 47.773 | 27.843 | 6 | 6 | 0 |
| [Hai bài cũ, Guard 32](archive.jsonl) | 2/2 | 74,79 | 54.160 | 22.862 | 6 | 5 | 0 |
| [Hằng ngày, mốc trước](../typed-input-20261215/daily.jsonl) | 4/5 | 62,19 | 71.049 | 23.336 | 15 | 17 | 3 |
| [Hằng ngày, Guard 32](daily.jsonl) | 5/5 | 67,70 | 57.093 | 23.005 | 13 | 14 | 0 |

Tổng thời gian tăng từ 113,37 lên 142,49 giây dù dùng ít hơn 7.569 token. Ở hai bài cũ, thời gian model tạo lệnh Python tăng từ 26,249 lên 47,252 giây, còn công cụ chạy trong 1,142 và 1,145 giây. Lượt chậm nhất là `re2_js_config` với 54,75 giây. Nhóm hằng ngày tăng thời gian sinh phản hồi từ 12,553 lên 31,102 giây. Riêng bài dạy học đã vượt 120 từ ở bản nháp và được sửa đúng với chi phí 3.822 token. Không thấy bản đúng bị sửa sai, lỗi công cụ hay lệnh vượt phạm vi trong bảy phiên. Mẫu nhỏ và không có đối chứng xen kẽ, chưa chứng minh được tốc độ cải thiện.

## Kiểm tra lại

Với dsh Web chạy Guard 32, dùng [web_eval.py](../../../benchmarks/agent/web_eval.py) với thư mục Web hiện tại qua `--workspace`, nhánh `--arm word-limit` và lần lượt `--interrupt`, `--edit-files --interrupt`, `--pending-edits`. Đối chiếu dấu băm, điểm, cờ thiếu token và số lệnh ghi ngoại tuyến bằng lệnh sau từ gốc repo.

```sh
python -B -X utf8 -m unittest discover -s benchmarks/agent -p "test_observe.py"
```
