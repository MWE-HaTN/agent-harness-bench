# Giới hạn tệp từ câu đầu và chi phí viết lại

**63 phiên Qwen4-35B-A3B.** Cùng đạt 12/13 trên Web, Guard 19 giảm 33,4% thời gian và 28,5% token. Với [bốn bài mới](#bốn-bài-mới-sau-khi-đóng-băng-guard-19), điểm giảm từ 4/4 xuống 2/4. Giữ chính sách Guard 14.

## Thay đổi được đo

Trong [hai đợt trước](../clause-20261215/REPORT.md), 36 lượt tự kiểm trên bản nháp là mảng hoặc đối tượng JSON không cứu câu sai nào và làm hỏng năm câu đúng. Bản 18 cũng chưa giữ được giới hạn tệp khi phần mô tả kết quả dùng ngoặc vuông. Đã có ba yêu cầu dùng công cụ ngoài danh sách ở `revision_cost`.

[Guard 19](https://github.com/MWE-HaTN/agent-harness-bench/commit/18d2d954d78669835fbfdc8eeb71d33c15cacb69) dùng nhánh `first`. Đối chứng `selective` dùng chính sách Guard 14 trên cùng mã.

- `sourceClause: first` lấy danh sách giới hạn từ câu đầu nếu người dùng nêu trọn danh sách tên tệp dữ liệu và yêu cầu kết quả JSON. Trong trường hợp này, chỉ giữ quyền đọc các tệp đã liệt kê và tính cục bộ. Phần sau dù có dấu đường dẫn, biểu thức, mô tả mảng hoặc lời yêu cầu đọc thêm cũng không mở rộng phạm vi. Không sửa nội dung người dùng gửi. Trường hợp người dùng muốn cả đầu ra JSON lẫn một việc khác có thể bị giới hạn quá chặt.
- `reviewSources: json` bỏ nhắc viết lại khi lịch sử công cụ khớp, đọc đủ tệp, không lỗi và bản nháp JSON đúng cú pháp, kể cả khi không dùng Python. Không coi cú pháp là bằng chứng đúng nội dung. Vẫn giữ điều kiện tự kiểm khi có lỗi, thiếu dữ liệu hoặc sai định dạng.
- `bareJson: true` gỡ đúng một cặp dấu bao Markdown trọn câu khi thỏa điều kiện. Chấm riêng văn bản gốc và câu giao cho người dùng. Đây là phép đo kết hợp, chưa tách được tác động từng thay đổi.

Mỗi lượt dùng một phiên Qwen4-35B-A3B mới qua dsh. Strata phục vụ truy cập model. Không thêm chỉ dẫn theo đề, không chuyển lời giải, điểm hoặc tiêu chí chấm cho model. Giữ nguyên các lần thất bại. CLI đảo thứ tự nhánh theo bài. Web dùng trình duyệt, kiểm tra trước danh sách nguồn trên thư mục dùng chung, sau lượt đối chiếu trạng thái tệp. Trình chạy Web thử nghiệm chỉ từ chối yêu cầu quyền bổ sung khi còn ở đúng trang chứa câu hỏi thử. Không áp quy tắc này cho phiên sử dụng hằng ngày.

## Hồi quy CLI

### Dữ liệu dịch vụ, chi phí, học viên và hàng đợi

| [8 phiên](field-check.jsonl) | Đối chứng | Guard 19 |
|---|---:|---:|
| Đúng nguyên văn / đạt đầy đủ | 2/4 và 2/4 | 4/4 và 4/4 |
| Giây / chậm nhất | 88,39 / 29,92 | 62,43 / 20,21 |
| Token / trừ phần đọc cache | 153.021 / 30.207 | 46.959 / 29.164 |
| Token sinh ra | 10.016 | 6.105 |
| Bước / lệnh công cụ | 17 / 18 | 12 / 17 |
| Tự kiểm / làm mất câu đúng | 4 / 1 | 0 / 0 |
| Xác nhận danh sách nguồn | 1/4 | 4/4 |

Guard 19 nhanh hơn 29,4% trên nhóm này, giảm 69,3% tổng token và 3,5% nếu trừ token đọc cache. Cả bốn đáp án đúng trực tiếp, không cần gỡ dấu bao. Đối chứng có một lần tự kiểm làm hỏng câu đúng ở `build_windows`. Ở `roster_credits`, sau khi tự kiểm model gọi Python và kết quả tính khớp bộ chấm, nhưng câu cuối vẫn giữ nguyên định dạng sai. Hai bài cả hai nhánh cùng đạt mất 53,49 → 25,81 giây, 96.896 → 21.660 token và 9 → 6 bước.

### Trạng thái thiết bị, phụ thuộc, học lại và so sánh lượt chạy

| [8 phiên](followup.jsonl) | Đối chứng | Guard 19 |
|---|---:|---:|
| Đạt đầy đủ | 1/4 | 1/4 |
| Tổng giây | 90,37 | 78,68 |
| Token | 140.432 | Ít nhất 46.765 |
| Bước / lệnh | 18 / 19 | 11 / 16 |
| Số lần tự kiểm | 3 | 1 |

- Ở `feed_gaps`, [cả hai phiên mới](scope-diagnostic.jsonl) vẫn thêm nhóm chỉ có thiết bị đã tắt với tổng bằng 0. Tổng cho các nhóm có thiết bị hoạt động đều đúng. Giữ nguyên điểm trượt vì bộ chấm không nhận nhóm chỉ có thiết bị đã tắt. Xem [vấn đề đã phát hiện trước đó](../clause-20261215/REPORT.md).
- Ở `module_rebuild`, [bước thứ hai](output-stop.jsonl) của bản thử báo `max-tokens`. Sau đó còn phát sinh một lần gọi Python. Mã dsh đang dùng ở phiên bản `841f76d3c5` giữ trạng thái hết token đến cuối lượt nếu bất kỳ bước nào báo hết token. Không có câu cuối hoàn chỉnh. Không xác định được nguyên nhân phía model hoặc nhà cung cấp từ cờ dừng này.
- Ba lượt hoàn tất có tổng 35.329 token. Phiên chưa hoàn tất ghi nhận 2.551 + 4.212 + 4.673 = 11.436 token của ba bước model chính. Tổng chính thức vẫn thiếu. Cột trên dùng cận dưới từ bộ đếm đã đối chiếu, không cộng chồng với bộ đếm từng phần. Không so sánh phần trăm token trên bốn cặp.
- Hai nhánh đều sai ở `lab_retake` và đạt `cohort_delta`. Không suy ra cải thiện tốc độ chung từ một cặp cùng đạt.

## Phân tích tĩnh và công việc hằng ngày

[Hai đề phân tích tĩnh](archive.jsonl) đều đạt, không lỗi công cụ, không bị chặn hoặc gọi skill thừa. PowerShell dùng 54,64 giây, 41.244 token và 5 bước. JavaScript dùng 87,48 giây, 64.018 token và 4 bước. Model mất 70,849 giây sinh hai bước Python ở bài JavaScript, trong khi Python chạy 1,146 giây. Các thay đổi giới hạn nguồn JSON không áp dụng cho các bài này.

[Năm việc hằng ngày](daily.jsonl) đều đạt, tổng 59,26 giây, 64.356 token, 14 bước và 16 lệnh, không có lỗi thao tác hoặc skill không liên quan. Bài dạy học không gọi công cụ. Hai lượt đọc trùng ở bài chỉnh mã diễn ra sau bước sửa. [Lần chạy trước](../json-review-20261215/daily.jsonl) cũng đạt 5/5 trong 52,07 giây, 58.686 token và 13 bước. Bản 19 chậm hơn trong lần quan sát này. Chưa có đối chứng cùng đợt trên nhóm này.

## Web

[Bộ kiểm tra danh sách nguồn](coverage.json) xác nhận đủ 19 trường hợp trên thư mục Web dùng chung. [19 phiên thật](web.jsonl) dùng 286,125 giây, 275.522 token, 55 bước và 82 lệnh. Trạng thái tệp còn nguyên ở 19/19 phiên. Không có [yêu cầu phê duyệt](web-approvals.jsonl). Không có bước phê duyệt để so thời gian phản hồi tự động với lần từ chối thủ công ở Guard 18.

| Nhóm | Nguyên văn đúng | Sau định dạng | Đạt đầy đủ | Giây | Token |
|---|---:|---:|---:|---:|---:|
| Đọc tệp cũ | 10/11 | 11/11 | 10/11 | 146,019 | 156.810 |
| Thiết bị và phụ thuộc | 1/4 | 3/4 | 3/4 | 88,511 | 61.637 |
| Dịch vụ và hàng đợi | 3/4 | 4/4 | 4/4 | 51,595 | 57.075 |
| Tổng | 14/19 | 18/19 | 17/19 | 286,125 | 275.522 |

Bốn câu có dấu Markdown bao trọn giá trị JSON ở `request_build_history`, `module_rebuild`, `lab_retake` và `service_freshness`. Gỡ dấu bao giúp cả bốn đạt mà không thay nội dung. Ở `request_lab_attendance`, lệnh Python đầu tiên báo `TypeError`. Lần sau model trả đúng, tự kiểm giữ nguyên câu trả lời, nhưng lỗi công cụ vẫn làm lượt đó trượt. Đây là lượt duy nhất bản thử tự kiểm trên Web, dùng thêm 6.563 token. Lượt chậm nhất là `feed_gaps` (41,815 giây). [Chẩn đoán sau khi chấm](web-scope-diagnostic.jsonl) xác nhận sai khác giống hai phiên CLI về nhóm chỉ có thiết bị tắt.

## Bốn bài mới sau khi đóng băng Guard 19

[Đề và phép tính đối chiếu](https://github.com/MWE-HaTN/agent-harness-bench/commit/f565a85418ca066efa375da02e4c2a422491ccb9) được tạo sau khi chốt mã harness. Chấm bằng giá trị tham chiếu, kiểm tra riêng bằng cách tính từ dữ liệu nguồn. Chỉ đưa tệp và câu hỏi cho model. Đề vẫn do cùng bên soạn và thử, không phải đánh giá mù từ một tổ chức độc lập.

| [8 phiên](transfer-check.jsonl) | Đối chứng | Guard 19 |
|---|---:|---:|
| Đúng nguyên văn / đạt đầy đủ | 4/4 và 4/4 | 2/4 và 2/4 |
| Tổng giây / chậm nhất | 61,05 / 25,72 | 88,35 / 41,43 |
| Token / trừ đọc cache | 85.377 / 24.836 | 74.843 / 32.733 |
| Token sinh ra | 5.588 | 8.786 |
| Bước / gọi công cụ | 14 / 20 | 17 / 21 |
| Tự kiểm / token từ lúc kiểm | 1 / 12.336 | 3 / 25.975 |
| Tự kiểm cứu sai / mất đúng | 0 / 0 | 0 / 1 |
| Lỗi công cụ / yêu cầu vượt danh sách | 0 / 0 | 2 / 0 |

Dù tổng token giảm 12,3%, bản thử chậm hơn 44,7% và dùng nhiều hơn 31,8% token khi trừ phần đọc cache. Hai cặp cùng đạt mất 23,74 → 31,22 giây và 22.725 → 33.211 token. Không có skill thừa. Bản 19 nhận đủ 4/4 danh sách nguồn, đối chứng nhận 2/4.

- `sensor_inventory` trượt ở bản 19. [Dạng văn bản](format-diagnostic.jsonl) ban đầu có một khối Markdown và văn bản sau khối. Sau tự kiểm lại có hai cặp dấu bao và lời bình. Không tự chọn một khối tùy ý để tăng điểm.
- `package_cost` đạt ở cả hai nhánh. Bản 19 dùng 10,06 giây và 9.679 token, đối chứng 11,38 giây và 11.934 token.
- `lesson_policy` đạt cả hai. Bản 19 mất 21,16 giây, gặp lỗi Python rồi tính thành công và giữ nguyên bản nháp đúng sau tự kiểm.
- `study_selection` thất bại ở bản 19. Sau lỗi Python, model tính lại và viết đúng JSON. Tự kiểm dùng thêm 4.642 token, không gọi công cụ mới và thêm lời bình ngoài bản nháp. Đó là một lần biến câu đúng thành sai. Cả hai lỗi Python trong nhóm này đều không phải lỗi cú pháp hoặc lệnh bị chặn. Chưa đủ dữ liệu để kết luận một nguyên nhân cụ thể hơn.

### So sánh trên 13 bài chung

[Đối chứng Web](web-control.jsonl) chạy sau bản thử, [xác nhận được 13/19 danh sách nguồn](control-coverage.json). Không gửi sáu bài còn lại trên cấu hình đó. Bản 19 đạt 5/6 bài chạy thêm, chỉ trượt `feed_gaps`. [Đối chứng không có yêu cầu phê duyệt](web-control-approvals.jsonl).

| 13 bài cùng chạy | Đối chứng | Guard 19 |
|---|---:|---:|
| Nguyên văn đúng | 12/13 | 11/13 |
| Đúng sau xử lý định dạng | 12/13 | 13/13 |
| Đạt đầy đủ | 12/13 | 12/13 |
| Tổng giây / chậm nhất | 249,371 / 59,512 | 166,038 / 25,218 |
| Token | 249.878 | 178.561 |
| Bước / lệnh | 44 / 62 | 37 / 58 |
| Tự kiểm / token từ lúc kiểm | 5 / 40.277 | 1 / 6.563 |

Thời gian giảm 33,4%, token giảm 28,5%, số bước giảm 15,9%. Cả hai trượt `request_lab_attendance` do hai lý do khác nhau. Đối chứng sai câu cuối, Guard 19 có lỗi công cụ. Trên 12 cặp cùng đạt, thời gian giảm 232,167 → 146,458 giây, token 229.315 → 151.873 và bước 40 → 32. Tám cặp tốt hơn, hai cặp kém hơn, hai cặp có đánh đổi. Lượt chậm nhất của đối chứng là `lab_retake`, của bản 19 là `request_release_review`. Các nhánh Web chạy theo từng đợt, chưa loại trừ biến động tải máy và sinh câu.

## Quyết định

Giữ chính sách Guard 14 trên dsh Web với mã phiên bản 19. Hai nhánh đạt cùng số bài Web chung nhưng bản 19 chỉ đạt 2/4 trên bốn bài mới, so với 4/4 ở đối chứng. Còn lỗi tự kiểm sau khi Python đã tính lại thành công. Không nới quyền đọc, không bỏ qua lỗi khi chấm. Kết quả 63 phiên gồm 31 phiên CLI và 32 phiên Web. Không cộng thành điểm chung vì tiêu chí chấm và phạm vi bài khác nhau.

## Tái lập

Dùng Python 3.14 tại gốc dự án. Để đối chiếu mà không gọi model, đọc riêng từng nhóm. Tùy chọn `--paired-report` cũng nhận nhiều tệp nếu mỗi cặp chỉ xuất hiện một lần.

```powershell
$p = 'results/published/first-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/field-check.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/transfer-check.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --review-report "$p/web.jsonl" "$p/web-control.jsonl"
```

Để đo mới, dùng [cấu hình dsh](../../../harness/README.md), cùng model và máy chủ. Mỗi lệnh tạo các phiên mới.

```powershell
foreach ($suite in 'field-check','followup','transfer-check') {
    python -B -X utf8 benchmarks/agent/daily_eval.py --arm first-ab --suite $suite --rounds 1
}
python -B -X utf8 benchmarks/agent/daily_eval.py --arm first --suite archive
python -B -X utf8 benchmarks/agent/daily_eval.py --arm first --suite daily
python -B -X utf8 benchmarks/agent/web_eval.py --workspace $env:DSH_TEST_WORKSPACE --arm first --followup --field-check
```

Bản Web thử dùng `explicitSources: true`, `textInput: paths`, `sourceClause: first`, `reviewSources: json`, `bareJson: true` và `outputKeys: false`. Đối chứng dùng `--arm selective` trên cấu hình đang được giữ lại. Xác minh cài đặt trước khi gửi. Không dùng lại hội thoại cũ hay đo song song. Số bước đếm lượt sinh của model, không có bộ đếm riêng đáng tin cậy cho token suy luận.
