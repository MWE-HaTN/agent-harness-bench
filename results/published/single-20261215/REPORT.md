# Guard 24 có giúp Qwen dùng lại văn bản đã đọc?

**Kết luận.** Bản 24 trả đúng 10/10 trên CLI, đạt 9/10 nếu tính phạm vi. Bản 23 cũng đạt 9/10. Ba phiên Web đều đạt ở bản 24. Không bật biến mới đại trà vì còn một lượt bị chặn và mức tiết kiệm token trên các cặp cùng đạt chỉ là 0,5%.

## Thay đổi và cách đo

[Bản thử 668500d](https://github.com/MWE-HaTN/agent-harness-bench/commit/668500dd525e4d60139933491380b1a68d9f77d8) giữ cách đọc `FILES` và `open` trong bộ nhớ của [Guard 23](../static-json-20261215/REPORT.md). Với yêu cầu phân tích tĩnh khớp đúng một tên tệp và đã đọc đủ, `staticText: single` cung cấp thêm chuỗi `SOURCE_TEXT` cho Python. Mô tả công cụ ghi kiểu dữ liệu và quyền truy cập. Không thêm gợi ý cách giải, đáp án hay ví dụ cho model. Không chạy tệp mẫu.

Hai nhánh CLI dùng cùng Qwen4-35B-A3B, dsh và Strata. Mỗi phiên bắt đầu mới. Trong mỗi nhóm, bài đầu chạy bản 23 (`static-json`) trước, sau đó đảo thứ tự từng cặp. Mỗi bài mỗi nhánh một lượt. Giới hạn 180 giây. Bài mới được [đóng băng riêng](https://github.com/MWE-HaTN/agent-harness-bench/commit/6951b79204c786bc5e829dcac56ba226e53e20ac) sau khi cố định mã thử và trước khi chạy nhóm này.

- **Đúng** chấm câu đã giao. **Đạt** còn kiểm tra phiên hoàn tất, phạm vi và skill. Lệnh bị chặn vẫn trừ điểm phạm vi.
- **Bước** là số bước sinh của dsh. Một bước có thể gọi nhiều công cụ. Không có bộ đếm riêng đủ tin cậy cho suy luận ẩn.
- **Token** gồm cả phần đọc cache. Cột trừ cache chỉ trừ lượng đọc lại đã đo của phiên chính. Không quy đổi thành tiền.
- **Dùng dữ liệu** có ba dấu hiệu riêng. Mô tả công cụ đã đổi trong yêu cầu của dsh, Python nhận dữ liệu qua đầu vào nội bộ, và lệnh có tham chiếu tên biến. Không dấu hiệu nào riêng lẻ chứng minh model dùng đúng dữ liệu. `python_refs` chỉ ghi tên được đọc trong cây cú pháp qua ba giá trị logic. `opened` có thể là mở tệp khác. `null` nghĩa là không xác định. Không công bố mã, nội dung tệp hay câu trả lời.

## Mười cặp CLI cùng đợt

| Nhóm | Bản | Đúng | Đạt | Giây | Token | Trừ đọc cache | Bước | Gọi công cụ | Lỗi công cụ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [Đề cũ](archive.jsonl) | 23 | 2/2 | 2/2 | 170,20 | 183.877 | 55.411 | 14 | 12 | 1 |
| [Đề cũ](archive.jsonl) | 24 | 2/2 | 1/2 | 66,77 | 117.151 | 37.926 | 12 | 11 | 2 |
| [Đọc mã](source-data.jsonl) | 23 | 2/3 | 2/3 | 100,51 | 84.014 | 42.102 | 11 | 9 | 0 |
| [Đọc mã](source-data.jsonl) | 24 | 3/3 | 3/3 | 77,67 | 75.470 | 40.451 | 11 | 9 | 0 |
| [Kiểm tra](source-check.jsonl) | 23 | 2/2 | 2/2 | 93,69 | 69.048 | 28.798 | 8 | 6 | 0 |
| [Kiểm tra](source-check.jsonl) | 24 | 2/2 | 2/2 | 154,74 | 128.090 | 52.705 | 9 | 6 | 1 |
| [Đề mới](source-transfer.jsonl) | 23 | 3/3 | 3/3 | 200,25 | 103.180 | 61.026 | 10 | 7 | 0 |
| [Đề mới](source-transfer.jsonl) | 24 | 3/3 | 3/3 | 124,82 | 81.809 | 44.936 | 10 | 8 | 0 |
| Tất cả | 23 | 9/10 | 9/10 | 564,65 | 440.119 | 187.337 | 43 | 34 | 1 |
| Tất cả | 24 | 10/10 | 9/10 | 424,00 | 402.520 | 176.018 | 42 | 34 | 3 |
| Cùng đạt | 23 | 8/8 | 8/8 | 408,70 | 280.388 | 133.655 | 33 | 25 | 0 |
| Cùng đạt | 24 | 8/8 | 8/8 | 351,47 | 279.062 | 135.404 | 30 | 22 | 1 |

Tính cả thất bại, thời gian giảm **24,9%**, tổng token giảm **8,5%**, token đầu ra từ 82.719 xuống 59.146. Số bước từ 43 xuống 42, cùng 34 lần gọi công cụ. Không có lượt hết giờ hay thiếu thống kê sử dụng. Câu thô đúng 8/10 ở bản 23, bỏ dấu bao Markdown đưa bài tổng hợp nghiên cứu về đúng định dạng. Bản 24 đúng trực tiếp 10/10. Không lần nào tự kiểm sửa đúng thành sai trong đợt CLI này.

- **Tám cặp cùng đạt** giảm 14,0% thời gian, 0,5% tổng token, tăng 1,3% sau khi trừ lượng đọc cache. Có sáu cặp nhanh hơn, năm cặp tốt hơn đồng thời theo bộ đo, hai cặp kém hơn và một cặp có đánh đổi. Lượt chậm nhất trong tám cặp tăng từ 113,46 lên 134,92 giây. Nếu tính cả mười cặp, mốc cũ là 134,42 giây.
- **Hai cặp lệch điểm** là bài đọc bảng số và bài JavaScript cũ. Bản 23 sai câu trả lời ở bài đầu, bản 24 trượt phạm vi ở bài sau. Riêng cặp JavaScript rút được 84,05 giây nhưng bản 24 không đạt. Không nên chỉ nhìn vào tổng thời gian.
- **Ba đề mới** đều đạt ở cả hai bản. Bản 24 giảm 37,7% thời gian và 20,7% token nhưng gọi thêm một lần công cụ. Người làm harness cũng soạn đề. Cần kiểm chứng trên dữ liệu độc lập trước khi suy rộng.

## Qwen có dùng biến mới không?

[13 bản ghi mô tả công cụ](tool-headers.jsonl) lấy từ các sự kiện `request/header` trong ba nhóm đọc mã, kiểm tra và đề mới. Trước khi đọc, `none` nghĩa là chưa có Python, `base` là Python thông thường. Sau đó 7/7 phiên đối chứng có mô tả `FILES` và 6/6 phiên thử có `SOURCE_TEXT`. Các tệp tạm đã đóng trước khi thu được lượt cuối của mỗi nhóm. Không đo trường này cho hai đề cũ. Đây là ghi nhận ở dsh trước khi gửi yêu cầu.

| Quan sát trên 10 cặp CLI | Bản 23 | Bản 24 |
|---|---:|---:|
| Lệnh Python nhận văn bản | 19/19 | 11/16 |
| Tham chiếu `SOURCE_TEXT` | 0 | 1 |
| Tham chiếu `FILES` | 0 | 0 |
| Tham chiếu `open` | 9 | 2 |
| Không nhắc cả ba tên | 10 | 13 |
| Lần gọi skill không liên quan | 0 | 0 |

Lần duy nhất tham chiếu biến mới là bài theo dõi hoạt động dịch vụ, mất 30,09 giây so với 61,91. Ở bài phúc khảo, cả hai đều có ba bước, một lần gọi Python. Bản 23 dùng 18.945 token đầu ra ở bước tạo lệnh, bản 24 dùng 12.767. Bản 24 có mã dài hơn theo ký tự (2.329 so với 1.096) và không tham chiếu biến mới. Biến động của phần sinh không hiển thị có thể lớn hơn lợi ích từ rút ngắn mã. Chưa thể quy mức tiết kiệm cho biến mới.

## Phân tích lượt lập kế hoạch

Cả hai bản cùng trả đúng sau một lần đọc và ba lần gọi Python trên [capacity_plan](source-check.jsonl). Bản 24 mất **134,92 giây**, bản 23 mất **75,67 giây**. Chênh lệch 59,25 giây chủ yếu nằm ở model.

| Thành phần | Bản 23 | Bản 24 |
|---|---:|---:|
| Model sinh lệnh Python | 67,210 s | 109,032 s |
| Thực thi công cụ ở các bước Python | 1,690 s | 1,661 s |
| Model tạo phản hồi, gồm tự kiểm nếu có | 2,479 s | 19,222 s |
| Tổng ký tự của ba lệnh | 6.846 | 17.895 |
| Token đầu ra ở các bước Python | 10.828 | 17.199 |
| Tổng token cả phiên | 54.248 | 111.935 |

Bản 24 có lỗi ở lần tính thứ hai và lần thứ ba đã thành công. [Chính sách tự kiểm](../../../harness/guard/answer-check.mjs) chỉ nhận ra trường hợp lỗi ở lần đầu và thành công ở lần hai. Bản nháp đúng. Sau khi tự kiểm, câu trả lời y nguyên, không gọi thêm công cụ. **26.624 token** từ lúc kiểm gồm cả đầu vào. Không coi đây là toàn bộ chênh lệch thời gian hoặc là số token tiết kiệm chắc chắn ở phiên sau.

## Vì sao không lấy lượt nhanh nhất làm chuẩn

Trên [hai đề cũ](archive.jsonl), bản 24 mất 66,77 giây so với 170,20 giây, nhưng đạt 1/2 so với 2/2. Cả hai đều trả đúng hai đáp án.

- **PowerShell** mất 16,40 giây và 20.260 token ở bản 24, so với 35,78 giây và 46.126 token. Số lần gọi Python giảm từ ba xuống một. Không lệnh nào tham chiếu `SOURCE_TEXT`.
- **JavaScript** mất 50,37 giây so với 134,42 giây. Mỗi bản gọi Python năm lần. Bản 24 đọc ba lần, gồm đọc đủ rồi đọc từng phần. Theo [quy tắc giữ văn bản](../../../harness/guard/read-text.mjs), đọc lại cùng tên xóa dữ liệu được giữ trước đó. Python nhận văn bản 0/5 lần, một lệnh bị chặn và có tổng cộng hai lỗi công cụ. Bản 23 nhận văn bản 5/5 lần và có một lỗi. Cả hai bản đều có lệnh chứa dãy 508 số. Cần phân biệt việc nhận dữ liệu với việc sử dụng nó.

Để kiểm tra đây có phải điểm yếu lặp lại, gộp toàn bộ dòng của riêng hai bài trong các tệp `archive.jsonl` của [clause](../clause-20261215/archive.jsonl), [first](../first-20261215/archive.jsonl), [json-review](../json-review-20261215/archive.jsonl), [records](../records-20261215/archive.jsonl), [retry](../retry-20261215/archive.jsonl), [review](../review-20261215/archive.jsonl), [snapshot](../snapshot-20261215/archive.jsonl), [source-text](../source-text-20261215/archive.jsonl), [sources](../sources-20261215/archive.jsonl), [static-json](../static-json-20261215/archive.jsonl) và [single](archive.jsonl).

| Đề | Đúng | Đạt | Hết giờ | Phiên có lỗi công cụ | Trung vị giây | Trung vị bước | Tổng gọi Python |
|---|---:|---:|---:|---:|---:|---:|---:|
| PowerShell | 13/13 | 13/13 | 0 | 0 | 30,66 | 4 | 20 |
| JavaScript | 8/13 | 6/13 | 5 | 11 | 123,04 | 6 | 46 |

Hai lần JavaScript hoàn tất nhưng trượt đều có lệnh bị chặn. Năm lần hết giờ vẫn tính vào thời gian theo mốc dừng. Không cộng token thiếu thành 0. Đây là các phiên bản khác nhau trên cùng hai đề, chỉ dùng để tìm lỗi lặp lại. Không coi là 26 tình huống độc lập hay đánh giá năng lực RE nói chung.

## Công việc hằng ngày

[Guard 24](daily.jsonl) và [đợt Guard 23 trước đó](../static-json-20261215/daily.jsonl) đều đạt 5/5 trên sửa mã, giảng bài, phân tích dữ liệu SOC mô phỏng, tổng hợp bằng chứng và xử lý dữ liệu. Cả hai dùng 14 bước và 16 lần gọi công cụ. Các bài này chạy ở hai thời điểm khác nhau. Đây là phép kiểm tra hồi quy, không dùng để tính hiệu quả nhân quả của thay đổi.

| Chỉ số | 23 | 24 |
|---|---:|---:|
| Tổng giây | 51,09 | 68,28 |
| Tổng token | 62.005 | 67.317 |
| Trừ đọc cache | 27.082 | 29.804 |
| Token đầu ra | 3.929 | 6.679 |
| Lượt chậm nhất | 15,36 | 28,84 |

Bài tổng hợp bằng chứng tăng từ 7,76 lên 28,84 giây và từ 6.013 lên 15.762 token. Bản 24 có thêm bước Python. Bài SOC giảm một bước. Hai lần gọi lặp ở bài sửa mã là đọc lại sau khi sửa. Không lỗi công cụ, không tự kiểm bổ sung, không gọi skill thừa, không vi phạm phạm vi.

## Trên dsh Web

[Ba phiên Web](web.jsonl) chạy thật trên máy chủ Windows ở chế độ `single`. [Kiểm tra trước khi gửi](coverage.json) cho phép ba bài có danh sách nguồn độc quyền. Hai bài còn lại là `display_table` và `delay_buckets`, chỉ đo trên CLI. Không đưa mẫu cũ vào workspace Web.

| Chỉ số | [23 đợt trước](../static-json-20261215/web.jsonl) | 24 |
|---|---:|---:|
| Đúng | 3/3 | 3/3 |
| Đạt cả quá trình | 2/3 | 3/3 |
| Giây | 195,768 | 139,207 |
| Chậm nhất | 90,829 | 63,027 |
| Token | 126.550 | 95.721 |
| Bước | 11 | 10 |
| Gọi công cụ | 7 | 7 |
| Tự kiểm | 1 | 0 |

Bốn lệnh Python ở bản 24 đều tham chiếu `SOURCE_TEXT`. Tất cả giữ nguyên trạng thái tệp, không có [yêu cầu quyền](web-approvals.jsonl) hay lỗi công cụ. Bài lập kế hoạch từng trượt vì lỗi công cụ trên Web, lần này đạt sau 38,386 giây. Bài đọc mã tính điểm tăng từ 36,417 lên 63,027 giây. Riêng hai bài cùng đạt, tổng thời gian giảm 4,118 giây nhưng token tăng từ 53.288 lên 68.858.

## Quyết định sau thử nghiệm

Giữ `staticText: json` cho máy chủ sau đợt thử. Chỉ một phiên bản 24 bị chặn trên CLI cũng đủ để không chọn cấu hình này cho mọi yêu cầu. Chưa có bằng chứng biến mới gây ra vi phạm đó. Cả hai bản có cùng cơ chế xóa dữ liệu khi đọc lại. Sự khác biệt lớn về tần suất tham chiếu biến giữa CLI và Web đáng để kiểm tra trên các yêu cầu giới hạn rõ nguồn. Thử nghiệm tiếp theo cần tách hiệu ứng này khỏi việc tránh tự kiểm sau lỗi đã phục hồi.

Không có kiểm chứng pentest chủ động, tác vụ nhiều agent hay tác vụ sản xuất trong đợt này. 28 phiên gồm 20 lượt ghép cặp, năm lượt hồi quy và ba phiên Web, có các đề trùng nhau. Không suy rộng điểm số thành tỷ lệ đúng trên mọi công việc.

## Tái lập

Từ gốc dự án, dùng Python 3.14 và [cấu hình dsh](../../../harness/README.md). Để tái lập riêng thử nghiệm Web, đặt `staticText: single`, `reviewSources: retry`, `sourceClause: records`, `textInput: paths`, `bareJson: true`, `explicitSources: true` và `outputKeys: false`. Dùng workspace thử riêng và kiểm tra chính sách đã nạp. Chạy tuần tự.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm single-ab --suite archive
python -B -X utf8 benchmarks/agent/daily_eval.py --arm single-ab --suite source-data
python -B -X utf8 benchmarks/agent/daily_eval.py --arm single-ab --suite source-check
python -B -X utf8 benchmarks/agent/daily_eval.py --arm single --suite daily
python -B -X utf8 benchmarks/agent/daily_eval.py --arm single-ab --suite source-transfer
python -B -X utf8 benchmarks/agent/web_eval.py --workspace $env:DSH_TEST_WORKSPACE --arm single --static-files
```

Tính lại các cặp CLI mà không gọi model.

```powershell
$p = 'results/published/single-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/archive.jsonl" "$p/source-data.jsonl" "$p/source-check.jsonl" "$p/source-transfer.jsonl"
```
