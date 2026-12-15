# Tự kiểm sau lỗi tính toán và khi hết token

**49 phiên mới.** Cả hai bản đạt 17/19 bài Web. Bản 20 trượt thêm một bài trong 11 cặp CLI, đạt 9/11. Trên ba bộ dữ liệu sau khi chốt mã, hai bản cùng đạt 3/3.

## Điều kiện thử nghiệm

[Guard 19](../first-20261215/REPORT.md) gặp hai vấn đề. Bản nháp đúng ở bài chọn phương án nghiên cứu bị thêm lời bình sau khi Python đã tính lại thành công. Trong bài khác, model vẫn được nhắc kiểm dù dsh đã ghi nhận hết token.

[Guard 20](https://github.com/MWE-HaTN/agent-harness-bench/commit/e4b95b196cfd14ac2c7e138d18ff98a7d490d96d) dùng nhánh `retry`. Trong các cặp CLI, đối chứng là `first` của Guard 19, cùng danh sách công cụ và điều kiện trả JSON. Thay đổi chỉ áp dụng cho yêu cầu JSON giới hạn nguồn đã được xác nhận.

- Trạng thái `retried` cần đủ lịch sử, đủ tệp, một ngoại lệ tính toán Python thông thường ở lần gọi đầu và đúng một lần tính lại thành công với đầu ra văn bản không rỗng. Bản nháp cuối phải là mảng hoặc đối tượng JSON hợp lệ. Khi đạt các điều kiện này, không nhắc viết lại. Không xóa lỗi trong bộ chấm, không biến kết quả Python thành câu trả lời.
- Lỗi quyền, yêu cầu phê duyệt, lượt đọc thất bại, thiếu kết quả, lỗi lặp lại hoặc đầu ra trống không đủ điều kiện. Nhận diện loại ngoại lệ dựa trên cấu trúc thông báo lỗi, chưa xác nhận nội dung phép tính lại là đúng.
- Trạng thái `limit` dừng nhắc kiểm nếu dsh đã báo hết token ở một bước trong cùng lượt. Giữ nguyên điểm trượt. Không tăng hạn mức hoặc gửi lại câu hỏi.

## Phát lại quyết định

[19 bản ghi](web-replay.jsonl) lấy từ [phiên Web Guard 19](../first-20261215/web.jsonl) trước lúc nhắc kiểm. Dùng thứ tự gọi, quan hệ giữa lời gọi và kết quả, thông tin lỗi, trạng thái tệp được đọc và dạng phản hồi. Bỏ nội dung suy luận, thay kết quả thành công bằng dấu hiệu có hoặc không có dữ liệu, chỉ công bố nhãn quyết định. Hàm cũ khớp nhật ký 19/19. Hàm mới thay đổi một quyết định, ở `request_lab_attendance` sau lỗi `TypeError`. Lượt kiểm cũ dùng 6.563 token và không đổi câu trả lời đúng. Dữ liệu này không chứng minh chắc chắn tiết kiệm được từng đó token ở lần chạy mới. Không cộng bản phát lại vào phiên model.


## Hai nhóm chạy lại trên CLI

Chạy thực tế Qwen4-35B-A3B qua dsh và Strata. Mỗi bài bắt đầu từ một phiên riêng, đảo thứ tự hai nhánh theo bài. Dữ liệu đầu vào và bộ chấm giống nhau giữa hai nhánh. Không gửi kết quả cũ, đáp án hoặc ví dụ cách làm cho model.

| Nhóm | Nhánh | Đạt | Giây | Chậm nhất | Token | Bước | Gọi công cụ |
|---|---|---:|---:|---:|---:|---:|---:|
| [Bốn việc chuyển giao](transfer-check.jsonl) | 19 | 4/4 | 50,56 | 16,87 | 39.851 | 11 | 18 |
| | 20 | 4/4 | 56,52 | 19,66 | 41.377 | 11 | 18 |
| [Bốn bài nâng cao](followup.jsonl) | 19 | 3/4 | 87,55 | 29,17 | 54.694 | 12 | 17 |
| | 20 | 2/4 | 70,76 | 19,80 | 55.278 | 14 | 17 |

- Cùng Guard 19, lần trước nhóm chuyển giao đạt 2/4 và lần này 4/4. Lần này cả hai nhánh đều không có lỗi Python trong 16 phiên. Không có lượt nào kích hoạt `retried` hoặc `limit`. Chênh lệch không trực tiếp đo hiệu quả của hai điều kiện mới.
- Ở `study_selection`, bản 20 bỏ dấu bao Markdown và giao JSON đúng. Ở `module_rebuild`, bản 20 trả văn bản ngoài định dạng JSON rồi tự kiểm thêm một lần. Bản nháp và câu cuối giống hệt nhau, đều trượt, dùng thêm 9.990 token từ lúc kiểm. Hai nhánh đều trượt `feed_gaps`. [Đợt trước](../first-20261215/REPORT.md) đã ghi nhận cách hiểu khác nhau về tập cần báo cáo. Giữ nguyên cách chấm.
- Sáu cặp cùng đạt dùng 96,33 → 88,35 giây, 68.594 → 67.564 token và 17 → 18 bước. Trên cả tám cặp, bản 20 giảm 10,83 giây nhưng mất một bài, tăng 2.110 token và hai bước. Thời gian model sinh lệnh Python giảm 81,623 → 61,270 giây trong khi thời gian sinh phản hồi tăng 10,763 → 18,982 giây. Python thực thi mất 4,030 → 4,008 giây.

## 19 phiên mới trên dsh Web

So với [19 phiên Web trước đó](../first-20261215/web.jsonl) của Guard 19, cùng model và danh sách đề. Hai đợt nối tiếp nhau. [Phạm vi nguồn](coverage.json) được xác nhận trước khi chạy và [nhật ký phê duyệt](web-approvals.jsonl) không ghi nhận yêu cầu nào.

| Cùng 19 bài | Guard 19 | [Guard 20](web.jsonl) |
|---|---:|---:|
| Đúng khi chưa bỏ dấu bao | 14 | 17 |
| Đúng khi giao / đạt đầy đủ | 18 / 17 | 18 / 17 |
| Giây / lâu nhất | 286,125 / 41,815 | 283,130 / 24,575 |
| Token | 275.522 | 271.469 |
| Bước / lần gọi công cụ | 55 / 82 | 55 / 82 |
| Lệnh trùng / tự kiểm | 0 / 1 | 0 / 1 |
| Đạt cả hai bản | 16 | 16 |
| Giây trên 16 bài đó | 199,512 | 226,807 |
| Token trên 16 bài đó | 209.454 | 215.585 |

Hai lần chậm nhất đều là `feed_gaps`, bài cả hai cùng trượt. Riêng bài này giảm 17,240 giây, lớn hơn mức giảm 2,995 giây của cả nhóm. Trong 16 cặp cùng đạt, 10 cặp kém hơn, 5 tốt hơn và 1 có đánh đổi. Tổng thời gian nhóm này **tăng 13,7%**.

Ở bản 20, `request_release_review` gặp lỗi công cụ. Bản nháp đúng và câu cuối giống nhau sau 6.281 token tự kiểm, vẫn trượt tiêu chí quá trình. Không có phiên Web nào kích hoạt `retried` hoặc `limit`. Trạng thái tệp đúng cả 19 phiên. Việc bỏ dấu bao cứu được `request_build_history`, không cứu được sai nội dung ở `feed_gaps`.

## Ba bộ dữ liệu sau khi chốt mã

[Chốt đề và kiểm tra độc lập](https://github.com/MWE-HaTN/agent-harness-bench/commit/a9b4a4dc1b62cb34471459f7a74a16ac186488ac) sau khi chốt Guard 20. Đề mô phỏng nhật ký chi phí có nhánh bị bỏ, lịch học chồng lấn và đối soát luồng dữ liệu SOC. Tác giả harness cũng soạn đề, nên vẫn có rủi ro thiên lệch. [Sáu phiên CLI](event-logs.jsonl) đều đạt. Mỗi nhánh có một lỗi công cụ rồi phục hồi. Bộ chấm CLI giữ các lỗi này trong số liệu nhưng không tự động loại phiên như Web.

| 3 cặp mới | Guard 19 | Guard 20 |
|---|---:|---:|
| Giây | 84,81 | 72,97 |
| Token / trừ phần đọc cache | 99.820 / 28.027 | 92.784 / 29.048 |
| Bước / gọi công cụ | 13 / 19 | 13 / 18 |
| Lượt tự kiểm | 2 | 1 |

Cả hai nhận diện được danh sách nguồn cho 2/3 bài. Ở `usage_export`, bộ phân tích danh sách chưa hỗ trợ phần mở rộng JSONL. Model vẫn đọc đúng tệp, nhưng không có giới hạn riêng theo danh sách. Hai phiên lần lượt dùng 52.670 và 57.387 token, trong đó 12.368 và 12.997 token cho bước tự kiểm giữ nguyên câu đúng. Cần đo riêng tác động của việc nhận diện loại tệp này.

**Cộng cả 11 cặp CLI**, bản 19 đạt 10/11 trong 222,92 giây, 194.365 token và 36 bước. Bản 20 đạt 9/11 trong 200,25 giây, 189.439 token và 38 bước. Trừ phần đọc cache, chi phí tính theo token tăng 88.466 → 89.859. Không có lệnh trùng hệt hay skill không liên quan. Không có lượt nào của bản thử kích hoạt điều kiện mới. Trong chín cặp cùng đạt, thời gian giảm 181,14 → 161,32 giây và token giảm 168.414 → 160.348, số bước tăng 30 → 31.

## Khi nào việc tự kiểm có ích

Tổng hợp [định dạng](../json-review-20261215/REPORT.md), [phạm vi](../clause-20261215/REPORT.md), [câu đầu](../first-20261215/REPORT.md) và đợt này. Có 66 lượt tự kiểm với giới hạn nguồn đã xác nhận. Loại một lượt dừng do hết token khỏi so sánh trước và sau tự kiểm. Đây là các quan sát lặp trên nhiều cấu hình, một số đề xuất hiện nhiều lần.

| Lý do nhắc kiểm | Lượt so được | Cứu câu sai | Làm hỏng câu đúng | Y nguyên | Gọi thêm công cụ | Token từ lúc kiểm |
|---|---:|---:|---:|---:|---:|---:|
| Lịch sử thao tác khác dự kiến | 41 | 0 | 3 | 36 | 24 | 374.646 |
| Có lỗi | 11 | 0 | 3 | 8 | 0 | 69.970 |
| Sai định dạng | 13 | 4 | 0 | 6 | 3 | 94.248 |

Ở cả sáu lần làm hỏng câu đúng, câu ban đầu là mảng hoặc đối tượng JSON, lần kiểm thêm lời bình. Nên giữ phép kiểm định dạng. Không dùng riêng số lần gọi công cụ làm bằng chứng cần viết lại. Không được xóa lỗi khỏi kết quả hoặc bỏ qua yêu cầu quyền truy cập.

Trên 147 phiên có theo dõi luồng định dạng, 115 câu gốc đúng và 125 câu giao đúng. Có 11 lần bỏ dấu bao Markdown ở câu cuối, 10 lần cứu câu sai định dạng, một câu vẫn sai nội dung. Không có câu đúng nào bị mất điểm do bước bỏ dấu bao. Đây là hai cách chấm cùng văn bản trước và sau xử lý, không so được độ trễ của hai cấu hình từ số liệu này.

<details><summary>Tính lại hai bảng thống kê từ dữ liệu đã công bố</summary>

Chạy từ thư mục gốc dự án với Python 3.14.

```python
import json, sys
from pathlib import Path
sys.path.insert(0, 'benchmarks/agent')
import daily_eval as d

runs = ['json-review', 'clause', 'first', 'retry']
rows = [r for name in runs
        for path in (Path('results/published') / (name + '-20261215')).glob('*.jsonl')
        for r in map(json.loads, path.read_text(encoding='utf8').splitlines())
        if 'passed' in r and 'answer_ok' in r]
print(d.envelope_summary([r for r in rows if r.get('stream_seen')]))
reviews = d.source_review_summary(rows)
print(reviews['reviewed'], reviews['missing'])
for reason in sorted({r['reason'] for r in reviews['groups']}):
    group = [r for r in reviews['groups'] if r['reason'] == reason]
    print(reason, {k: sum(r[k] for r in group) for k in
          ('attempts', 'recovered', 'lost', 'identical', 'extra_calls', 'tokens')})
```

</details>

## Hồi quy trên tác vụ khác

| Nhóm | Đạt | Giây | Token | Bước | Quan sát |
|---|---:|---:|---:|---:|---|
| [Phân tích tĩnh đề cũ](archive.jsonl) | 2/2 | 100,23 | 90.369 | 9 | Một lỗi công cụ ở bài JavaScript, đúng sau lần tính thứ hai |
| [Việc mở rộng](extended.jsonl) | 4/4 | 64,43 | 71.298 | 13 | Một lệnh trùng ở bài chuyển đổi mã, không có lượt đọc lại tệp chưa đổi |
| [Hai bài thực địa mô phỏng](field.jsonl) | 1/2 | 19,17 | 24.170 | 5 | `sampling` trả sai sau bốn lần liệt kê và bốn lần đọc, không có lỗi công cụ |

Lần gọi `--suite field` đầu bị từ chối ở bước phân tích tham số, chưa tạo phiên nào. Bổ sung tên nhóm này để gọi riêng hai bài có sẵn trong `static-check`. Không thay đề hoặc điều kiện chấm. Tám bài trên không có nhánh đối chứng mới.

## Kết luận và tái lập

Giữ chính sách Guard 14 sau đợt này. Bản 20 có ích trong phát lại một trường hợp nhưng chưa quan sát được tác dụng đó trực tiếp. Không triển khai chỉ dựa vào thời gian tổng khi còn mất điểm CLI. 49 phiên gồm 30 CLI và 19 Web. Không có skill thừa được ghi nhận. Các bước đếm lượt sinh model. Không suy ra số token suy luận từ số bước, không quy đổi token thành tiền.

Chạy từ gốc dự án với Python 3.14 và [cấu hình dsh](../../../harness/README.md). Để thử Web dùng `explicitSources: true`, `textInput: paths`, `sourceClause: first`, `reviewSources: retry`, `bareJson: true` và `outputKeys: false`. Mỗi lệnh đo tạo phiên mới.

```powershell
foreach ($suite in 'transfer-check','followup','event-logs') {
    python -B -X utf8 benchmarks/agent/daily_eval.py --arm retry-ab --suite $suite --rounds 1
}
foreach ($suite in 'archive','extended','field') {
    python -B -X utf8 benchmarks/agent/daily_eval.py --arm retry --suite $suite --rounds 1
}
python -B -X utf8 benchmarks/agent/web_eval.py --workspace $env:DSH_TEST_WORKSPACE --arm retry --followup --field-check
```

Đối chiếu lại kết quả đã lưu mà không gọi model.

```powershell
$p = 'results/published/retry-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/transfer-check.jsonl" "$p/followup.jsonl" "$p/event-logs.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/../first-20261215/web.jsonl" "$p/web.jsonl"
```
