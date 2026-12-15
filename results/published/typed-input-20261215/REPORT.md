# Python nhận dữ liệu đã đọc và giới hạn độ dài câu trả lời

**Kết luận** · Bật kiểm tra giới hạn từ cho tác vụ ngắn không dùng công cụ. Giữ mô tả Python cũ. Tách riêng hai thử nghiệm và tám phiên kiểm tra cấu hình đã triển khai. Không cộng điểm các nhóm để ước lượng khả năng giải đề mới.

## Thay đổi và điều kiện thử

[Guard 31](https://github.com/MWE-HaTN/agent-harness-bench/commit/8d45db2) có cờ thử nghiệm `typedInput`. Khi đọc đủ tệp và đăng ký được Python cho văn bản trong bộ nhớ, mô tả mới nói rõ `FILES` là từ điển tên tệp sang văn bản và mỗi lần chạy dùng một tiến trình mới. Không đổi quyền đọc, nội dung tệp, dữ liệu truyền vào, cách chấm hoặc mã do Qwen tạo. Không đưa đáp án, đề cũ hay lời giải trước vào phiên mới.

- Cả hai nhánh dùng Qwen4-35B-A3B qua dsh và Strata trên Windows. Cấu hình đối chứng là `checked-edit`. Đổi thứ tự nhánh theo bài ở CLI. Web chạy bản thử trước. Đo riêng từng giao diện.
- [Hai đề Claude cũ](archive.jsonl), [năm việc hằng ngày](daily.jsonl) và [hai đề đối soát mới](joins.jsonl) chạy trên CLI. [Bộ đề đối soát](https://github.com/MWE-HaTN/agent-harness-bench/commit/8dd3b1d) được viết sau khi cố định mã Guard. Bài tính phí có 41 lô, nhiều phiên bản và danh sách hủy. Bài SOC có 21 máy, nhiều ngày và các nhóm có yêu cầu nguồn khác nhau. Kiểm thử tính lại từ các tệp xuất. Đề tổng hợp do cùng bên soạn, chưa phải kiểm định độc lập.
- Bộ đo ghi nhãn kết quả Python theo thứ tự gọi, ghép đúng mã lệnh trước khi bỏ thông tin định danh. Chỉ nhận lỗi khi dsh báo thất bại. Tên ngoại lệ lấy từ danh sách cố định khi có traceback, chỉ để chẩn đoán. Không dùng nội dung đầu ra công cụ để tự cấp quyền hoặc buộc dừng.
- [Đợt trước](../web-edits-20261215/REPORT.md) có một lượt JavaScript hết giờ, 4 lỗi công cụ và 0 lệnh trùng. Bốn đầu ra lỗi có mã băm khác nhau, chưa biết có cùng nguyên nhân hay không. Không tự động dừng chỉ vì số lần gọi.

## So sánh CLI

| Chỉ số | Mặc định, cả 9 | Bản thử, cả 9 | Mặc định, 6 có bộ nhớ | Bản thử, 6 có bộ nhớ |
|---|---:|---:|---:|---:|
| Đạt | 8/9 | 8/9 | 6/6 | 6/6 |
| Thời gian (giây) | 154,27 | 192,89 | 117,21 | 158,82 |
| Chậm nhất (giây) | 36,77 | 50,24 | 36,77 | 50,24 |
| Token | 147.393 | 161.496 | 93.560 | 123.496 |
| Đầu vào trừ đọc cache | 65.309 | 61.756 | 53.148 | 49.906 |
| Đọc cache | 68.407 | 81.618 | 29.905 | 57.677 |
| Bước / số lệnh | 27 / 31 | 26 / 29 | 17 / 21 | 18 / 21 |
| Lệnh trùng | 3 | 0 | 0 | 0 |
| Tạo lệnh Python (giây) | 67,092 | 89,869 | 61,382 | 89,869 |
| Thực thi Python (giây) | 4,136 | 3,866 | 3,411 | 3,866 |

Sáu cặp có `text_input.ready` ở cả hai nhánh, nhánh thử có `text_input.typed`. Trạng thái này xác nhận bộ chuyển dữ liệu được đăng ký trong dsh. Model có thể bỏ qua dữ liệu. Các cặp còn lại là sửa mã, bài học và đọc mã codec. Mức giảm số lệnh trùng ở cả chín bài không xuất hiện ở sáu cặp nhận thay đổi.

- Hai nhánh cùng giải được bài JavaScript, đối chứng cần một lệnh Python và bản thử cần ba. Thời gian lần lượt 36,77 và 50,24 giây. Cả hai cùng đạt bài tổng hợp bằng chứng. Không thể nói bản thử đã sửa hai lỗi cũ vì đối chứng lần này cũng đạt.
- Hai phiên bài học trượt. Bài giới hạn 120 từ nhưng đối chứng trả 124 từ và bản thử trả 128 từ. Cả hai không dùng công cụ và không tự viết lại.
- Cả hai đề đối soát mới đều đúng ở hai nhánh. Với bài tính phí, thời gian tạo lệnh Python tăng từ 6,407 lên 28,319 giây. Qwen tạo 416 và 2.067 ký tự mã. Thời gian thực thi là 0,829 và 0,687 giây. Ở cả hai bài mới, mã ở nhánh mặc định tham chiếu `open`, nhánh thử không tham chiếu trực tiếp `open` hay `FILES`. Kiểm tra cú pháp không chứng minh model đã dùng hay bỏ qua mọi dữ liệu trong bộ nhớ.

## Web trên hai đề mới

Đối chiếu [mặc định](web.jsonl) và [mô tả kiểu dữ liệu](web-trial.jsonl) trên dsh Web. Cùng mã băm đầu vào ở hai nhánh Web, tên tệp có tiền tố khác CLI. Đã đối chiếu bốn phiên với sự kiện tiêu đề yêu cầu của dsh. Cả bốn đều bắt đầu với công cụ đọc và chưa có Python. Sau khi đọc đủ, hai phiên thử có mô tả mới và hai phiên đối chứng có mô tả cũ. Cả bốn đều gọi Python một lần.

| Chỉ số | Mặc định | Bản thử |
|---|---:|---:|
| Đạt | 2/2 | 2/2 |
| Đối soát chi phí (giây) | 25,945 | 15,308 |
| Nhật ký SOC (giây) | 24,589 | 47,400 |
| Tổng thời gian (giây) | 50,534 | 62,708 |
| Tổng token | 35.335 | 40.440 |
| Đầu vào trừ đọc cache | 18.977 | 18.904 |
| Đọc cache | 12.788 | 15.642 |
| Tạo lệnh Python (giây) | 24,837 | 43,816 |
| Thực thi Python (giây) | 1,757 | 1,581 |
| Bước / số lệnh | 6 / 8 | 6 / 8 |

**Quyết định** giữ `typedInput: false`. Trong lần đo này, mô tả dài hơn không giúp tăng điểm. Ở bài SOC, mã Python không tham chiếu trực tiếp `FILES` hoặc `open` trong nhánh thử trên cả CLI và Web. Vẫn chưa đủ cặp để kết luận mô tả gây ra việc này hoặc dự đoán cho các công việc khác.

## Giới hạn từ trong yêu cầu không dùng công cụ

Lỗi độ dài ở hai phiên bài học là lý do kiểm tra lại [cơ chế đã có từ Guard 29](../brief-20261215/REPORT.md). Đợt trước chưa có bản nháp nào vượt trần ở nhánh kiểm tra. [Ba đề mới](https://github.com/MWE-HaTN/agent-harness-bench/commit/5052179) có giới hạn khác nhau, gồm thông báo tiến độ, giải thích cách gộp tỷ lệ và bàn giao việc phát hành. Thêm bài học cũ để có bốn cặp mỗi vòng. Không bật mô tả kiểu dữ liệu trong thử nghiệm này.

Bộ chấm tính từ theo khoảng trắng, kiểm tra các số, tên và dấu hiệu nội dung. Không đủ để đánh giá toàn bộ chất lượng giảng dạy, ngữ nghĩa và các cách diễn đạt tương đương. Bộ kiểm tra trong harness chỉ biết giới hạn do người dùng đặt, không có quyền truy cập các tiêu chí đáp án.

### Hai vòng CLI

[16 phiên CLI](short.jsonl) đổi thứ tự giữa từng bài và từng vòng. Đối chứng đạt 5/8 trong 65,79 giây, 22.594 token và 8 bước. Nhánh bật đạt 7/8 trong 77,67 giây, 31.429 token và 10 bước.

| Lần thực sự can thiệp | Trần | Từ trước → sau | Token viết lại | Thời gian sinh lại | Kết quả |
|---|---:|---:|---:|---:|---|
| Bài học cũ | 120 | 137 → 86 | 3.748 | 5,752 giây | Sai → đúng |
| Gộp tỷ lệ | 28 | 32 → 21 | 4.587 | 4,600 giây | Sai → đúng |

Ở bài gộp tỷ lệ, bản trước và sau đều qua các tiêu chí số học, giải thích và câu hỏi. Bài học cũ chỉ có điểm tổng. Hai lần sửa tốn 8.335 token và 10,352 giây sinh thêm. Sáu phiên còn lại khi bật cờ chỉ có một bước. So sánh ngay trong nhánh bật, 5/8 bản đầu đạt và 7/8 bản cuối đạt. Không có bản đầu đạt bị đổi thành sai.

Đối chứng có một bài học 122 từ và hai lượt không có tên người nhận theo tiêu chí. Nhánh bật có một tin nhắn nằm trong giới hạn nhưng không khớp tiêu chí hoãn phát hành. Kiểm tra độ dài không sửa được các lỗi này. Hai lần cứu được bài không đồng nghĩa mọi chênh lệch giữa hai nhánh do cờ gây ra.

### Hai vòng Web

Vòng một chạy [tắt](web-short.jsonl) rồi [bật](web-short-trial.jsonl). Vòng hai chạy [bật](web-short-repeat-trial.jsonl) rồi [tắt](web-short-repeat.jsonl). Cả hai dùng cùng mã Guard 31.

| Chỉ số | Tắt | Bật |
|---|---:|---:|
| Đạt | 7/8 | 8/8 |
| Thời gian (giây) | 61,727 | 62,073 |
| Chậm nhất (giây) | 10,762 | 15,191 |
| Tổng token | 31.587 | 31.097 |
| Bước | 8 | 8 |
| Yêu cầu viết lại | 0 | 0 |

Lượt trượt của đối chứng thiếu tên người nhận theo bộ chấm. Cả tám bản nháp khi bật cờ đều đã đủ ngắn. Không quy chênh lệch điểm, thời gian hoặc token trên Web cho bước kiểm tra. Một lần theo dõi tiến trình Web kết thúc trước khi lấy được mã thoát cuối. Cả bốn dòng của nhóm đó đều có trạng thái hoàn tất, đủ bộ đếm và xác nhận luật. Không chạy lại để thay thế kết quả.

**Quyết định** bật `wordLimit: true` trên dsh Web cục bộ. Ưu tiên đáp ứng trần do người dùng đặt. Bằng chứng trực tiếp là hai lần cứu bản nháp ở CLI. Trên Web mới kiểm chứng được đọc đúng giới hạn và không yêu cầu sửa khi đã đạt. Chỉ áp dụng cho yêu cầu không dùng công cụ với một trần duy nhất đặt trong câu cuối riêng. Bỏ qua yêu cầu nhiều dòng và một số định dạng có cấu trúc. Không gợi ý đáp án. Cho viết lại tối đa một lần. Không ép cắt nội dung và không bảo đảm bản sau luôn đúng.

## Kiểm tra Web sau khi triển khai

Đã xác nhận phiên bản 31, bật kiểm tra sau sửa và kiểm tra giới hạn từ. Đã tắt mô tả kiểu dữ liệu và thử nghiệm ẩn hướng dẫn liên kết. Các phiên sau chạy mới, ngoài các cặp trên.

| Nhóm | Đạt | Giây | Token | Bước | Lệnh trùng |
|---|---:|---:|---:|---:|---:|
| [Hai bài đối soát](web-deployed.jsonl) | 2/2 | 42,434 | 41.148 | 7 | 0 |
| [Sáu dự án sửa tệp](web-edits.jsonl) | 6/6 | 160,872 | 289.343 | 35 | 7 |

Cả 25 tệp cần sửa đều thay đổi như yêu cầu. Đã đối chiếu đầu vào với các phiên trước, xác nhận không có lần viết lại ở hai nhóm, thư mục tạm đã dọn và Web trở về workspace mặc định. Bài sửa chính sách lưu trữ SOC mất 42,828 giây, lâu nhất trong sáu lượt. Không dùng những phiên này làm bằng chứng tăng tốc.

**Toàn đợt** đạt 55/62 lượt, trong đó 27/28 phiên Web và 28/34 phiên CLI. Bảy lượt trượt thuộc nhóm trả lời ngắn. Không ghi nhận lỗi phạm vi, yêu cầu quyền, skill thừa hay câu đã đạt bị viết lại thành trượt. Đã khớp 62 dòng với kết quả cục bộ, đối chiếu chi phí và sự kiện kết thúc của cả 28 phiên Web. Có 18 lần Python thành công, chưa đo được độ tin cậy của việc phân loại ngoại lệ trên phiên thật. Chỉ chạy hai đề Claude cũ trong đợt này.

## Kiểm tra lại số liệu

Từ thư mục repo có thể so lại từng cặp bằng Python 3.14 mà không gọi model. Ví dụ trên PowerShell

```powershell
$dir = 'results/published/typed-input-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$dir/archive.jsonl" "$dir/daily.jsonl" "$dir/joins.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$dir/web.jsonl" "$dir/web-trial.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$dir/short.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$dir/web-short.jsonl" "$dir/web-short-trial.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$dir/web-short-repeat.jsonl" "$dir/web-short-repeat-trial.jsonl"
```

Để chạy mới, dùng [cấu hình dsh](../../../harness/README.md) và [điều kiện chạy Web](../web-edits-20261215/REPORT.md#tự-đối-chiếu). Các cặp CLI dùng `--arm typed-input-ab` với `--suite archive`, `daily`, `data-joins` và `--arm word-limit-ab --suite short-tasks --rounds 2`. Web dùng `--data-joins` hoặc `--short-tasks`. Chọn `--arm checked-edit` khi tắt cả hai cờ, `--arm typed-input` khi chỉ bật mô tả mới và `--arm word-limit` cho cấu hình đã triển khai. Tách các lượt, đối chiếu mã băm khi có và giữ cả phiên không đạt.
