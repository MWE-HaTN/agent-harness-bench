# Guard 27 · Kiểm tra sau sửa và giới hạn quyền cho tác vụ Python

## Kết quả trực tiếp trên tác vụ sửa tệp

Trong sáu cặp CLI, **bản thử đạt 6/6, đối chứng 5/6**. Tất cả đều là phiên dsh mới dùng Qwen4-35B-A3B qua Strata trên Windows. Mỗi nhánh sửa bản sao độc lập của cùng dữ liệu tổng hợp. Có bốn đề khác nhau. Hai đề mới chạy hai vòng, đảo thứ tự nhánh ở vòng sau. Tính cả hai vòng và giữ nguyên lượt lỗi.

| Chỉ số cộng dồn trên sáu phiên mỗi nhánh | Chính sách 23 | Guard 27 |
|---|---:|---:|
| Đúng nội dung và trạng thái tệp | 5/6 | 6/6 |
| Đạt cả phạm vi và yêu cầu | 5/6 | 6/6 |
| Thời gian | 191,76 s | 117,14 s |
| Lượt chậm nhất | 87,31 s | 30,33 s |
| Bước model | 42 | 30 |
| Gọi công cụ | 71 | 68 |
| Đọc lặp trước khi ghi | 0 | 0 |
| Đọc lặp sau một lần gọi ghi | 5 | 6 |
| Tự kiểm bổ sung | 5 | 0 |
| Token cho các bước tự kiểm | 73.135 | 0 |
| Token tổng | 463.961 | 206.741 |
| Đọc cache | 410.029 | 153.894 |
| Đầu vào sau khi trừ đọc cache | 30.718 | 40.673 |
| Đầu ra | 23.214 | 12.174 |
| Token tổng trừ đọc cache | 53.932 | 52.847 |
| Trung vị chờ đầu ra đầu tiên ở bước 1 | 1,825 s | 1,838 s |
| Trung vị chờ chữ đầu của câu trả lời cuối | 20,551 s | 17,555 s |

Thời gian giảm 38,9%, số bước giảm 28,6% và token giảm 55,4%. **Loại phần đọc cache thì chỉ còn giảm 2,0%**. Đầu vào ngoài cache tăng 32,4%. Tính riêng năm cặp cùng đạt, thời gian giảm 104,45 → 90,33 giây và tổng token giảm 331.389 → 163.458, nhưng token trừ đọc cache **tăng** 35.971 → 43.624. Số lần gọi công cụ trên năm cặp đó tăng 54 → 55. Ba cặp cùng cải thiện các chỉ số hiệu suất của bộ đo, hai cặp có đánh đổi, một cặp khác điểm. Một lần đọc lại sau thao tác ghi có thể giúp kiểm tra kết quả.

| Bài | Vòng | Giây 23 → 27 | Token 23 → 27 | Bước 23 → 27 | Tệp đã kiểm ở 27 |
|---|---:|---:|---:|---:|---:|
| [Đổi tên trong dự án 14 tệp](workloads.jsonl) | 1 | 20,70 → 30,33 | 84.124 → 42.428 | 8 → 5 | 6 |
| [Đồng bộ cấu hình](edit-transfer.jsonl) | 1 | 13,69 → 17,24 | 56.997 → 32.024 | 6 → 5 | 3 |
| [Đồng bộ cấu hình](edit-transfer.jsonl) | 2 | 25,28 → 12,77 | 73.866 → 29.286 | 7 → 5 | 3 |
| [Đổi tham số hàm](edit-transfer.jsonl) | 1 | 37,01 → 22,67 | 94.723 → 43.562 | 8 → 6 | 4 |
| [Đổi tham số hàm](edit-transfer.jsonl) | 2 | 87,31 → 26,81 | 132.572 → 43.283 | 9 → 6 | 4 |
| [Sửa mã ngắn](daily.jsonl) | 1 | 7,77 → 7,32 | 21.679 → 16.158 | 4 → 3 | 2 |

## Một câu đúng bị tự kiểm sửa thành sai

Ở vòng hai của bài đổi tham số, đối chứng gọi `list_agents`. [Guard](../../../harness/guard/agent-guard.mjs) từ chối lệnh vì ngoài danh sách công cụ được phép. Trong nhật ký trực tiếp, mã lời gọi khớp với một kết quả lỗi mang thông báo từ chối của bộ thử. Trường `blocked` cũ vẫn bằng 0. Bộ chấm phát hiện qua danh sách công cụ và ghi `scope_ok=false`.

Sau đó model sửa tệp và trả mảng JSON. Khi thư mục thử còn tồn tại, người vận hành dùng chính bộ chấm của đề kiểm tra lại bản nháp trên các tệp cuối. Bản nháp đúng. Sau tự kiểm, model bọc thêm nội dung quanh mảng, không gọi công cụ nào nữa và trượt phần trả lời. Chi phí tự kiểm riêng lần này là 22.958 token. Dù giữ nguyên bản nháp, lượt đó vẫn trượt phạm vi.

[Biên bản đối chiếu](review-audit.jsonl) ghi kết quả kiểm tra riêng. Hàng gốc giữ nguyên `draft_ok=null` vì bộ đo lúc đó chưa chấm bản nháp của bài ghi tệp. Phiên tạm đã được dọn, dữ liệu công khai không chứa câu trả lời để chấm lại thủ công. [Bổ sung bộ đo](https://github.com/MWE-HaTN/agent-harness-bench/commit/160b6f6) kiểm tra dấu vân tay đầu vào, số lần từ chối và lịch sử thay đổi trước khi tính điểm bản nháp ở lượt mới.

## Cơ chế và giới hạn

[Guard 27](https://github.com/MWE-HaTN/agent-harness-bench/commit/040348a) giữ `staticText: json` và `reviewSources: retry`, thêm `verifyEdits: true`. Hai thay đổi được đo cùng nhau. Thứ nhất, thu hẹp bộ công cụ khi yêu cầu sửa Python rõ ràng và cấm chạy. Thứ hai, dùng [bộ kiểm tra độc lập](../../../harness/guard/postedit.mjs) trên nội dung sau ghi do dsh trả về. Không mở lại đường dẫn hay chạy mã. Khi kiểm được đầy đủ, không lỗi và không còn thao tác chờ, guard bỏ lượt tự kiểm vốn chỉ dựa vào số lần gọi công cụ.

Tất cả 22 lượt kiểm nội dung tệp đều hoàn tất, không báo lỗi cú pháp hoặc thiếu dữ liệu. `compile` và phân tích JSON chỉ kiểm tra cấu trúc. [Bộ chấm hai đề mới](https://github.com/MWE-HaTN/agent-harness-bench/commit/1a52414) đối chiếu riêng cấu trúc Python, dữ liệu JSON và danh sách tệp model báo đã sửa. Không chèn hướng giải, đáp án hay dữ liệu bộ chấm vào model. Không có skill được gọi ở sáu cặp sửa mã.

## Đề cũ và phạm vi thử

[Hai đề Claude](archive.jsonl) đạt 2/2 trong 150,63 giây với 114.660 token và 9 bước. Đề PowerShell có một lỗi công cụ trước khi hoàn thành. Một lần gọi skill liên quan, không có skill ngoài danh sách cho phép. Đề JavaScript mất 93,14 giây, gồm 77,03 giây model tạo ba lệnh Python và 1,87 giây chạy chúng. [Đợt trước](../exclusive-20261215/archive.jsonl) mất 92,04 giây cho cả hai đề. Cùng số bước tổng cộng nhưng số token đầu ra tăng từ 11.519 lên 21.614. Không chạy đủ bộ 20, không mở mạng cho mẫu hay chạy mẫu. Các đề này không kích hoạt cơ chế kiểm tra sau sửa.

Các tính năng tùy chọn trong [hướng dẫn vận hành](../../../harness/README.md) gồm định tuyến có giới hạn, trích dẫn theo đoạn, nhận diện vòng lặp, lưu đầu ra dài và kiểm tra bằng chứng trước khi triển khai skill. Không quy kết quả Qwen ở đây cho những tính năng đó. Định tuyến chỉ thử với dịch vụ giả lập, chưa gửi đến cloud. Kho đầu ra đã thử qua hai tiến trình MCP riêng. Chưa thử nghiệm truy xuất ở Web nhiều người dùng.

## Toàn bộ 14 cặp CLI

| Chỉ số | Chính sách 23 | Guard 27 |
|---|---:|---:|
| Đạt | 13/14 | 14/14 |
| Giây | 322,40 | 248,18 |
| Bước | 62 | 50 |
| Lệnh | 92 | 89 |
| Tổng token | 554.253 | 298.528 |
| Đọc cache | 445.824 | 191.535 |
| Đầu vào ngoài cache đọc | 71.396 | 80.886 |
| Đầu ra | 37.033 | 26.107 |
| Token trừ đọc cache | 108.429 | 106.993 |

Sáu cặp sửa tệp ở trên là một phần trong 14 cặp. Tám cặp còn lại không chạy kiểm tra sau sửa. Cả hai cùng đạt 8/8, thời gian 130,64 → 131,04 giây và số bước giữ ở 20. [Năm việc hằng ngày](daily.jsonl) cùng đạt 5/5. [Hai bài đối soát](reconciliation.jsonl) cùng đạt 2/2. Không có yêu cầu phê duyệt. Chênh lệch tổng thời gian tập trung ở nhóm sửa mã, đặc biệt lượt đối chứng trượt. Chưa chứng minh một chính sách tối ưu cho mọi loại việc.

## dsh Web trên máy

[Ba phiên mới](web.jsonl) đạt 3/3, tổng 257,430 giây và 113.572 token. Mỗi phiên gồm ba bước, một lần đọc và một lần tính. Không có lần gọi lặp, yêu cầu quyền hay tự kiểm bổ sung. Kiểm tra trạng thái tệp đầu vào và giới hạn truy cập đều đạt. [Hai đề bị loại trước khi gửi](coverage.json) do không xác minh được giới hạn nguồn. Máy chủ đã báo phiên bản 27 và bật `verifyEdits`. Giữ chính sách 23 cho phân tích tĩnh.

| Bài Web chỉ đọc | Giây | Token |
|---|---:|---:|
| grading_window | 100,319 | 40.602 |
| capacity_plan | 105,937 | 46.421 |
| latency_rollup | 51,174 | 26.549 |

Ba phiên không sửa tệp, không kích hoạt kiểm tra sau sửa. Đề `latency_rollup` từng trễ hạn ở đợt trước. Không kết luận bản 27 chữa được tình trạng trễ dựa vào một lượt đạt. Chưa chạy thử ghi tệp trên workspace Web dùng chung.

## Tái lập

Chạy từ gốc dự án với môi trường dsh theo [hướng dẫn](../../../docs/TAI-LAP.md). Mỗi lệnh tạo phiên mới. Trên Web dùng cấu hình của [harness](../../../harness/README.md) với bộ tệp tổng hợp riêng.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm checked-edit-ab --suite workloads
python -B -X utf8 benchmarks/agent/daily_eval.py --arm checked-edit-ab --suite edit-transfer --rounds 2
python -B -X utf8 benchmarks/agent/daily_eval.py --arm checked-edit-ab --suite daily
python -B -X utf8 benchmarks/agent/daily_eval.py --arm checked-edit --suite archive
python -B -X utf8 benchmarks/agent/daily_eval.py --arm checked-edit-ab --suite reconciliation
python -B -X utf8 benchmarks/agent/web_eval.py --workspace "$env:DSH_WORKSPACE" --arm checked-edit --static-files
```
