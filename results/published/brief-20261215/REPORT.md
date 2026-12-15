# Guard 29 · Kiểm tra giới hạn từ trên câu trả lời không dùng công cụ

**Giữ cờ kiểm tra giới hạn từ ở trạng thái tắt trên Web.** Trong 45 lượt mới, các bản nháp được kiểm tra đều nằm trong giới hạn. Chưa biết Qwen có rút gọn đúng và giữ đủ ý khi thật sự vượt giới hạn hay không. Máy chủ đang nạp phiên bản 29 với chính sách 27.

## Lỗi cần giải quyết

[Bài dạy Python ở đợt 28](../edit-catalog-20261215/daily.jsonl) dài 123 từ trong khi người dùng yêu cầu tối đa 120. Bản thử kế thừa chính sách 27, giữ danh mục skill đầy đủ và kiểm tra sau sửa tệp. [Mã xử lý](https://github.com/MWE-HaTN/agent-harness-bench/commit/da6c2b6) thêm tùy chọn `wordLimit: true`.

- Chỉ xử lý khi người dùng cấm công cụ, có một câu cuối riêng quy định số từ tối đa bằng tiếng Việt hoặc Anh, lịch sử không có lệnh hay yêu cầu quyền và chỉ có một bản nháp. Bỏ qua ngữ cảnh thiếu, yêu cầu nhiều giới hạn, chỉ dẫn từ tài liệu và đầu ra có cấu trúc mà bộ nhận diện phát hiện.
- Đếm theo khoảng trắng trên phần chữ hiển thị. Cách đếm này có thể khác quy ước ngôn ngữ học hoặc bộ soạn thảo. Không đếm phần suy luận riêng, không cắt giữa câu. Câu trong giới hạn được giữ nguyên.
- Nếu vượt, yêu cầu model trả lại câu đầy đủ trong giới hạn người dùng đã nêu, tối đa một lần. Chỉ truyền số từ tối đa và thông báo vượt giới hạn. Không truyền lời giải hay tiêu chí nội dung. Bản rút gọn vẫn có thể quá dài hoặc thiếu ý. Đo cả bước bổ sung.

## Hai vòng CLI

[16 phiên](briefs.jsonl) trên Qwen4-35B-A3B, dsh và Strata. Mỗi phiên có thư mục riêng. Thứ tự cặp đảo giữa hai vòng. Cả hai nhánh cùng dùng cấu hình kiểm tra sau sửa của Guard 27. Chỉ bản thử bật đo giới hạn từ. Bốn bài gồm một bài dạy Python có sẵn, một tin chăm sóc khách hàng, một cập nhật vận hành bằng tiếng Anh và một bài giải thích cỡ mẫu.

| Chỉ số | Đối chứng 27 | Bản thử 29 |
|---|---:|---:|
| Đạt | 7/8 | 7/8 |
| Giây | 66,04 | 59,84 |
| Tổng token | 23.456 | 22.455 |
| Đầu ra | 5.872 | 4.871 |
| Bước | 8 | 8 |
| Gọi công cụ | 0 | 0 |
| Viết lại | 0 | 0 |

Cả tám bản nháp của 29 đều nằm trong giới hạn. Không quy mức giảm thời gian cho cơ chế viết lại. Mỗi nhánh trượt một lần ở bài cỡ mẫu, độ dài tương ứng 39 và 36 từ, đều dưới mức 45. Không có bản ghi chi tiết dấu hiệu bị thiếu ở hai phiên đầu này. [Chẩn đoán bổ sung](https://github.com/MWE-HaTN/agent-harness-bench/commit/086ffdf) chỉ ghi sáu cờ đúng hoặc sai trong các lượt sau, không đổi điểm cũ. Bài mở dùng bộ chấm từ khóa tối thiểu. Nó có thể bỏ sót cách diễn đạt hợp lý hoặc chấp nhận lập luận sai có đủ dấu hiệu. Điểm số chưa đại diện cho chất lượng giảng dạy.

## Chín phiên hồi quy CLI

| Nhóm | Đạt | Giây | Token | Bước |
|---|---:|---:|---:|---:|
| [Hai đề Claude đã chọn](archive.jsonl) | 2/2 | 77,57 | 74.155 | 9 |
| [Hằng ngày](daily.jsonl) | 5/5 | 65,84 | 69.883 | 15 |
| [Báo cáo và cấu hình SOC](edit-holdout.jsonl) | 2/2 | 57,41 | 84.989 | 12 |
| Tổng | 9/9 | 200,82 | 229.027 | 36 |

Bài dạy Python dài 96 từ, không kích hoạt viết lại. Phần kiểm tra sau sửa của 27 xác minh 12 lượt nội dung tệp. Có năm lệnh trùng, không có lỗi công cụ, yêu cầu quyền hoặc vi phạm phạm vi ghi nhận. Hai đề cũ đều gọi một skill liên quan. Không chạy đủ bộ 20 và không chạy mẫu. Đây là một nhánh, không dùng để tính mức cải thiện so với bản cũ.

## Bốn cặp thực tế trên dsh Web

Hai nhánh dùng cùng phiên bản mã 29. Cờ `wordLimit` bật ở [nhánh thử](web.jsonl), tắt ở [đối chứng](web-control.jsonl). Kiểm tra sự kiện nạp cấu hình, model và luật. Mỗi bài một phiên mới, nhánh thử chạy trước rồi đến cả nhóm đối chứng. Chấm phần chữ cuối và đối chiếu không có công cụ nào được gọi. Các bài này không có tệp đầu vào hoặc đầu ra.

| Chỉ số | Tắt | Bật |
|---|---:|---:|
| Đạt | 4/4 | 4/4 |
| Thời gian | 25,574 s | 42,028 s |
| Tổng token | 15.524 | 18.274 |
| Bước | 4 | 4 |
| Công cụ, xin quyền, tự kiểm | 0 | 0 |

Riêng bài cỡ mẫu mất 8,945 → 27,096 giây. Cả hai có 3.149 token đầu vào, đầu ra 1.195 → 4.066 token. Trước khi có chữ đầu của câu trả lời, model đã dùng 8,603 → 26,770 giây. Hai bản nháp đều đạt ngay và được giữ nguyên. Kiểm tra từ chạy ở cuối bước nên không giải thích được thời gian chờ trước đó. Hai phiên này qua cả sáu tiêu chí. Từng lượt có thể dao động lớn, chưa thể suy ra hiệu quả dài hạn.

## Hai tin bàn giao mới và phép đối chiếu bổ sung

[12 phiên CLI](handoff.jsonl) gồm hai vòng trên tin bàn giao SOC tối đa 19 từ, tin phát hành tiếng Anh tối đa 16 từ và bài cỡ mẫu. Đối chứng đạt 5/6 trong 39,06 giây, 16.002 token. Bản thử đạt 6/6 trong 43,53 giây, 16.753 token. Không yêu cầu viết lại. Đối chứng trượt lần hai ở bài cỡ mẫu. Bộ chấm tìm thấy tỷ lệ, câu hỏi, dấu hiệu cỡ mẫu và độ bất định nhưng không thấy đủ hai nhãn đứng riêng A và B. Không suy ra lỗi kiến thức từ việc thiếu nhãn. Kết quả này cũng chưa xác định nguyên nhân hai lần trượt ở nhóm đầu.

Tổng cộng 14 cặp CLI chỉ trả lời bằng chữ, đối chứng đạt 12/14, 105,10 giây, 39.458 token và bản thử đạt 13/14, 103,37 giây, 39.208 token. Đây là hai nhóm đề có phần lặp. Tất cả 28 lượt chỉ dùng một bước, không gọi công cụ. Cộng bốn cặp Web, cả 18 bản nháp của nhánh thử đều nằm trong giới hạn. Không có lượt tự sửa để xác nhận hiệu quả rút gọn trên Qwen. [Kiểm thử tự động](../../../benchmarks/agent/test_review.mjs) xác nhận điều kiện kích hoạt và giới hạn một lần, chưa xác nhận chất lượng câu sau sửa trên phiên thật.

## Tái lập

[Hướng dẫn cài đặt](../../../docs/TAI-LAP.md). Chạy tuần tự trên cùng máy. Với Web, đặt địa chỉ dsh trong biến môi trường cục bộ `DSH_WEB_URL`, chỉ dùng workspace mặc định dành cho thử nghiệm. Không đưa thông tin đăng nhập vào kết quả. Xác nhận `verifyEdits: true`, `staticText: json`, không rút gọn danh mục. Bật `wordLimit` cho nhánh thử và tắt khi chạy đối chứng, kiểm tra nhật ký nạp phiên bản 29 sau mỗi thay đổi.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm word-limit-ab --suite briefs --rounds 2
python -B -X utf8 benchmarks/agent/daily_eval.py --arm word-limit --suite archive
python -B -X utf8 benchmarks/agent/daily_eval.py --arm word-limit --suite daily
python -B -X utf8 benchmarks/agent/daily_eval.py --arm word-limit --suite edit-holdout
python -B -X utf8 benchmarks/agent/web_eval.py --workspace "$env:DSH_WORKSPACE" --arm word-limit --briefs
python -B -X utf8 benchmarks/agent/web_eval.py --workspace "$env:DSH_WORKSPACE" --arm checked-edit --briefs
python -B -X utf8 benchmarks/agent/daily_eval.py --arm word-limit-ab --suite handoff --rounds 2
```
