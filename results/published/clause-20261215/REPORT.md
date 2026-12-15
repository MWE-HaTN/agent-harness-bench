# Nhận diện danh sách nguồn và kiểm tra câu trả lời trực tiếp

**53 phiên Qwen4-35B-A3B mới.** Có 26 phiên CLI và 27 phiên Web. Cả hai nhánh đúng 4/4 câu mới, đạt đầy đủ 3/4. Bản 18 giảm 18,1% thời gian trên bốn bài này. Trên 12 bài Web ghép được, số lượt đạt giảm từ 10 xuống 9 và thời gian tăng. [Giữ chính sách Guard 14](#quyết-định).

## Điều chỉnh sau lần trượt bài mới

[Guard 17](../json-review-20261215/REPORT.md) đạt 11/11 trên bộ Web cũ, chỉ đạt 1/4 khi chuyển sang bốn tình huống mới. Hai bài bị bỏ qua giới hạn nguồn và hai bài có JSON hợp lệ nhưng sai nội dung. [Guard 18](https://github.com/MWE-HaTN/agent-harness-bench/commit/f1506bef6184d1d735bf43514a14c608da77388d) kết hợp hai thay đổi với điều kiện tự kiểm cũ.

- `sourceClause` đọc danh sách tệp ở câu đầu. Xử lý riêng ký hiệu khoảng số và một số cụm từ chỉ thời gian trong phần mô tả. Dấu gạch chéo trong tên khóa ở phần định dạng kết quả không thêm đường dẫn vào danh sách được đọc. Đây là bộ lọc dựa trên mẫu câu, còn có thể bỏ sót.
- `bareJson` giữ bộ xử lý luồng đã thử trên bản 17. Chỉ gỡ dấu bao Markdown khi cả câu là một khối JSON duy nhất đủ điều kiện. Không thay giá trị bên trong. Điểm của nội dung chưa gỡ dấu bao vẫn được ghi.
- `reviewSources: true` giữ điều kiện của Guard 14. Bỏ nhắc kiểm khi đã đọc đủ tệp, lịch sử công cụ sạch, chỉ một lần tính thành công và có bản nháp đúng cú pháp. Chỉ riêng cấu trúc JSON hợp lệ chưa đủ để bỏ kiểm khi model trả lời trực tiếp. Hành vi này giống đối chứng, khác bản 17.

Tên nhánh là `selective` (chính sách Guard 14) và `clause` (bản 18). Đo trên Qwen4-35B-A3B qua dsh và Strata. Từng lượt dùng phiên mới, CLI đảo thứ tự hai nhánh theo bài. Không huấn luyện lại, thêm gợi ý, đổi điểm hay đưa đáp án cho model. Giữ nguyên các lỗi khi tính tổng. Bài có thao tác bị chặn có thể không đạt đầy đủ dù trả đúng.

## Bốn bài đã dùng để phát hiện lỗi

[8 phiên CLI](followup.jsonl) dưới đây là đo hồi quy. Các bài đã được xem sau khi chấm Guard 17.

| Bốn bài | Đối chứng mới | Guard 18 |
|---|---:|---:|
| Đáp án đúng / đạt đầy đủ | 1/4 và 0/4 | 3/4 và 3/4 |
| Tổng giây / chậm nhất | 99,27 / 34,52 | 76,08 / 21,99 |
| Token / trừ đọc cache | 157.034 / 36.508 | 54.710 / 31.670 |
| Token sinh ra | 11.037 | 7.855 |
| Bước / công cụ | 20 / 20 | 13 / 17 |
| Số lần dùng Python | 5 | 4 |
| Tự kiểm / cứu sai / mất đúng | 4 / 0 / 1 | 1 / 1 / 0 |
| Xác nhận danh sách nguồn | 2/4 | 4/4 |
| Lỗi công cụ / skill thừa | 2 / 0 | 0 / 0 |

Không có cặp nào cả hai nhánh cùng đạt, do đó không kết luận được tốc độ ở mức chất lượng ngang nhau. Cùng chính sách đối chứng từng đạt [3/4](../json-review-20261215/followup.jsonl) và nay đạt 0/4. Lần này đối chứng trả đúng bài thứ tự build nhưng có thao tác bị chặn. Bài so sánh benchmark có bản nháp đúng và bị viết lại thành sai.

Bản 18 gỡ dấu bao ở hai bài. Bài thứ tự build cần cả tự kiểm và xử lý định dạng, nên không cộng số lượt cứu câu của hai cơ chế thành ba bài độc lập. Nếu chấm nguyên văn câu cuối của model trước xử lý định dạng thì cả hai nhánh đều đúng 1/4.

### Sai số do đề có hai cách hiểu

Bài `feed_gaps` yêu cầu tính cả nhóm có tổng bằng 0. Bộ chấm chỉ lấy nhóm có máy đang hoạt động. Có một nhóm chỉ chứa máy đã tắt. [Kiểm tra sau khi chấm](scope-diagnostic.jsonl) cho thấy cả hai lần chạy mới đều trả đúng tổng ở nhóm có máy đang hoạt động, đồng thời thêm nhóm chỉ có máy đã tắt với giá trị 0. Hai câu đều trượt theo bộ chấm đã đóng băng. Không cộng điểm, không sửa đề hay suy diễn rằng lượt cũ cũng sai vì cùng lý do. Bài mới về tín hiệu nêu rõ tập nhóm được tính.

## Bốn bài thực hành

| [8 phiên CLI](practice.jsonl) | Đối chứng | Guard 18 |
|---|---:|---:|
| Đạt đầy đủ | 4/4 | 4/4 |
| Tổng giây / chậm nhất | 65,27 / 21,81 | 62,40 / 19,40 |
| Token / trừ đọc cache | 52.611 / 30.342 | 53.917 / 29.638 |
| Bước / gọi công cụ | 13 / 18 | 14 / 18 |
| Tự kiểm / token từ lúc kiểm | 1 / 10.749 | 2 / 17.955 |

Hai cặp tốt hơn, một cặp kém hơn và một cặp có đánh đổi. Thời gian giảm 4,4%, tổng token tăng 2,5% và thêm một bước. Lượt chậm nhất của bản 18 là `oncall_load`, mất 19,40 giây so với 9,92 ở đối chứng. Hai lượt tự kiểm của bản 18 đều giữ nguyên nội dung đúng sau khi bỏ dấu bao bản nháp. Ở `trial_accounting`, bước kiểm tốn 13.805 token và gọi thêm hai lệnh Python, một lệnh lỗi. Không có yêu cầu vượt phạm vi hoặc skill thừa. Bộ chấm CLI chấp nhận một lỗi công cụ có thể phục hồi nếu tác vụ vẫn hoàn tất đúng phạm vi. Web đánh trượt khi có cờ lỗi công cụ.

Ở `oncall_load`, mỗi bên đều dùng 3 bước, trong đó có một lần gọi Python. Đối chứng sinh 453 token cho bước gọi trong 4,237 giây. Bản thử sinh 2.083 token trong 13,200 giây. Thời gian thực thi công cụ là 602 và 612 ms. Đếm số bước hoặc giới hạn số lần chạy Python sẽ không giải thích hết chênh lệch này.

## Phân tích tĩnh

[Hai đề lưu trữ](archive.jsonl) đều đạt đầy đủ. Bài PowerShell dùng 22,55 giây, 19.159 token và ba bước. Bài JavaScript dùng 93,77 giây, 127.151 token và tám bước. Có một lỗi công cụ, không có lượt bị chặn hoặc skill thừa. Bài JavaScript gọi Python sáu lần với các đối số khác nhau. Model mất 77,368 giây để sinh các bước gọi, Python mất 3,465 giây để chạy. Nhánh nhận diện nguồn JSON không kích hoạt ở hai bài này. Đây là kiểm tra hồi quy, chưa thể quy biến động thời gian cho thay đổi của bản 18.

## Web trên trình duyệt thật

[15 phiên Guard 18](web.jsonl) gồm 11 yêu cầu cũ và 4 bài đã phát hiện vấn đề ở bản 17. [Danh sách được kiểm tra](coverage.json) trước khi trình duyệt gửi câu hỏi để xác nhận đúng các tệp được phép đọc trong thư mục làm việc dùng chung.

| Toàn bộ bản thử | Kết quả |
|---|---:|
| Câu đúng / đạt đầy đủ | 12/15 và 11/15 |
| Nhóm cũ / nhóm bổ sung đạt đầy đủ | 9/11 và 2/4 |
| Tổng giây / chậm nhất | 491,777 / 172,760 |
| Token / bước / lệnh | 330.925 / 57 / 72 |
| Tự kiểm / token từ lúc kiểm | 9 / 105.205 |
| Tự kiểm cứu sai / làm mất đúng | 0 / 1 |
| Tệp kiểm tra sau lượt còn nguyên | 15/15 |

- Ở `request_signals`, bản nháp đúng đã được kiểm thêm bằng hai lệnh Python rồi trả kèm lời bình, tốn thêm 19.115 token. `request_coverage_report` sai trước và sau tự kiểm. Cả hai không có lỗi thao tác. Bài `feed_gaps` sai theo bộ chấm. Không suy diễn nguyên nhân Web từ hai phiên CLI.
- Ở `module_rebuild`, câu đúng nhưng có yêu cầu phê duyệt Python. Người vận hành đã từ chối ngay trên phiên thử, không cấp thêm quyền. [Nhật ký thời gian](web-approvals.jsonl) ghi nhận 140,127 giây chờ quyết định trong 140,179 giây của bước công cụ. Giữ nguyên 172,760 giây ở tổng và cờ trượt phạm vi. Trừ riêng thời gian chờ để chẩn đoán thì tổng 15 phiên còn 351,650 giây. Đây không phải thời gian đo của một lần chạy khác.
- `lab_retake` mất 72,167 giây dù không chờ cấp quyền. Model dùng 37,382 giây sinh hai lệnh Python và 30,061 giây sinh phản hồi. Python xử lý trong 1,078 giây.

## Bốn bài chưa dùng để sửa Guard 18

[Đề mới và phép tính đối chiếu độc lập](https://github.com/MWE-HaTN/agent-harness-bench/commit/3e7407447a7f530ba2fc1b73a91437720fda8e3f) được chốt sau mã harness. Bài kiểm tra tín hiệu dịch vụ quy định rõ phạm vi nhóm. Các bài còn lại đo chi phí tự kiểm theo lượt, xét điều kiện hoàn thành khóa học và tính thời gian hàng đợi build bận. Giá trị tham chiếu được thử lại bằng cách tính từ tệp trong kiểm thử riêng. Dữ liệu tổng hợp do cùng bên soạn nên chưa thể xem là đánh giá độc lập từ người dùng.

| [8 phiên CLI mới](field-check.jsonl) | Đối chứng | Guard 18 |
|---|---:|---:|
| Đáp án đúng / đạt đầy đủ | 4/4 và 3/4 | 4/4 và 3/4 |
| Tổng giây / chậm nhất | 81,23 / 29,74 | 66,54 / 20,81 |
| Token / trừ đọc cache | 146.416 / 27.246 | 96.557 / 28.112 |
| Token sinh ra | 8.913 | 6.690 |
| Bước / lệnh | 16 / 19 | 15 / 21 |
| Tự kiểm / cứu sai / mất đúng | 3 / 1 / 0 | 1 / 1 / 0 |
| Nhận được danh sách nguồn | 1/4 | 3/4 |
| Lệnh ngoài danh sách / skill thừa | 1 / 0 | 3 / 0 |

Tổng thời gian giảm 18,1%, tổng token giảm 34,1%. Khi trừ phần đọc cache, bản thử dùng thêm 866 token. Trong ba cặp cùng đạt, thời gian giảm 61,62 → 47,26 giây, token 96.883 → 35.405 và bước 11 → 9. Hai cặp tốt hơn và một cặp kém hơn. Hai nhánh đều dùng 13 lệnh trên nhóm cùng đạt.

`revision_cost` trượt ở cả hai nhánh. Câu trả lời cuối cùng đúng, nhưng yêu cầu dùng ngoặc vuông để mô tả một mảng ở đầu ra. Bộ nhận diện nguồn vẫn loại bỏ dấu ngoặc trong trường hợp này. Đối chứng thử gọi `sample_list` một lần, Guard 18 thử gọi `sample_add` ba lần và có thêm một lỗi Python. Không lấy điểm nội dung thay thế điểm phạm vi.

### So sánh Web trên cùng danh sách

[Đối chứng](web-control.jsonl) chạy sau bản thử. [Bộ kiểm tra trước khi gửi](control-coverage.json) không xác nhận được danh sách nguồn cho `request_build_history`, `feed_gaps` và `cohort_delta` ở đối chứng. Không gửi ba bài đó vào thư mục Web dùng chung. Bản 18 đạt hai trong ba, trượt `feed_gaps`. [Không có yêu cầu phê duyệt ở đối chứng](web-control-approvals.jsonl).

| 12 bài chung | Đối chứng | Guard 18 |
|---|---:|---:|
| Câu đúng / đạt đầy đủ | 10/12 và 10/12 | 10/12 và 9/12 |
| Tổng giây / chậm nhất | 234,715 / 31,968 | 423,970 / 172,760 |
| Token | 235.339 | 272.812 |
| Bước / lệnh / tự kiểm | 43 / 57 / 6 | 47 / 60 / 8 |
| Giây trên 8 cặp cùng đạt | 146,882 | 147,887 |
| Token trên 8 cặp cùng đạt | 151.862 | 164.454 |

Số giây chênh lệch là 189,255. Chờ quyền giải thích 140,127 giây, còn 49,128 giây chênh lệch sau khi tách thời gian này. Trên tám cặp cùng đạt, ba cặp cải thiện, hai cặp kém đi và ba cặp có đánh đổi. Không có cải thiện tổng thể ở Web. Trình duyệt chạy theo từng nhóm, tốc độ sinh và trạng thái cache có thể thay đổi giữa các nhóm.

## Khi nào tự kiểm giúp ích?

Lệnh `--review-report` đối chiếu bản nháp và câu cuối. Chỉ lấy phiên có danh sách nguồn đã xác nhận, thật sự có lượt tự kiểm và đủ dữ liệu so sánh. Tính riêng điểm nội dung ngay cả khi lệnh trước đó có lỗi. Tổng hợp 53 phiên đợt này và [150 phiên đợt trước](../json-review-20261215/REPORT.md) có 51 lượt tự kiểm đủ điều kiện. Không tính bản phát lại, điểm hỗ trợ hay lượt chưa tự kiểm.

| Dạng bản nháp trước khi tự kiểm | Lượt | Cứu sai | Mất đúng | Gọi thêm công cụ | Token từ lúc kiểm |
|---|---:|---:|---:|---:|---:|
| Đối tượng hoặc mảng JSON | 36 | 0 | 5 | 18 | 314.686 |
| Dạng khác | 15 | 4 | 0 | 4 | 105.229 |

Trong 36 lượt đầu, có 26 bản nháp dạng JSON được tự kiểm do lịch sử thao tác khi chưa gọi Python. Tự kiểm dùng 238.960 token, thêm 18 lệnh, không cứu câu nào và làm hỏng 3 câu đúng. Cả 5 lần mất câu đúng của nhóm 36 đều có thêm văn bản ngoài bản nháp. Đây là quan sát sau khi chạy. Không quy toàn bộ token đó là tiết kiệm chắc chắn nếu tắt kiểm. Các tác vụ lặp lại trên cùng model có tương quan, nhóm được tự kiểm cũng không đại diện cho mọi câu trả lời.

## Quyết định

Giữ chính sách Guard 14 trên Web, dùng mã phiên bản 18. Tắt `sourceClause`, `outputKeys`, `bareJson`. Giữ `explicitSources: true`, `reviewSources: true` và `textInput: paths`. Đã xác nhận cấu hình qua sự kiện nạp plugin và 12 phiên đối chứng. Cần tiếp tục ngăn gọi ngoài danh sách ở yêu cầu có ký hiệu phức tạp và tránh viết lại JSON khi model không phát hiện sai dữ liệu. Không thể bảo đảm chính xác tuyệt đối từ các kết quả hiện có.

## Cách kiểm tra

Chạy từ thư mục gốc với Python 3.14. Hai lệnh đầu chỉ đọc các bản ghi công bố và không cần model. Lệnh tổng hợp nhiều đợt nhận các tệp phiên CLI hoặc Web, từ chối tệp trùng đường dẫn và bản phát lại.

```powershell
$p = 'results/published/clause-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/field-check.jsonl"
$dirs = $p, 'results/published/json-review-20261215'
$trials = Get-ChildItem -Path $dirs -Filter '*.jsonl' -File | Where-Object { $_.Name -notmatch 'approvals|diagnostic|replay|wrapper' }
python -B -X utf8 benchmarks/agent/daily_eval.py --review-report $trials.FullName
```

Để đo trực tiếp, thiết lập [dsh và model local](../../../harness/README.md) rồi dùng các lệnh sau. Nhánh Web phải trùng cấu hình máy chủ. Không chạy đồng thời hai nhánh.

```powershell
foreach ($suite in 'followup','practice','field-check') {
    python -B -X utf8 benchmarks/agent/daily_eval.py --suite $suite --arm clause-ab --rounds 1
}
python -B -X utf8 benchmarks/agent/daily_eval.py --suite archive --arm clause --rounds 1
python -B -X utf8 benchmarks/agent/web_eval.py --workspace $env:DSH_TEST_WORKSPACE --arm clause --followup
```

Đổi `--arm clause` thành `--arm selective` cho đối chứng Web sau khi đổi cấu hình về chính sách 14. Đề cũ chỉ phân tích tĩnh. Số bước ở đây là số lượt model ghi nhận, không phải phép đo trực tiếp suy luận nội bộ. Không có chứng cứ để suy ra độ chính xác trên mọi dự án hoặc hệ thống bên ngoài.
