# Giới hạn nguồn cho JSON Lines và NDJSON

**30 phiên Qwen4-35B-A3B.** Hai vòng đối chiếu sau sửa đều đạt 3/3 so với 2/3. Trên sáu cặp CLI, giảm 46,7% thời gian, 45,5% số bước và 7,1% token sau khi trừ phần đọc cache. Web trả đúng 5/5, đạt toàn quá trình 4/5. Một bài phân tích tĩnh cũ hết giờ.

## Vì sao thử thay đổi này

[Đợt trước](../retry-20261215/REPORT.md) cho thấy chỉ cần một tệp JSONL trong danh sách là bộ phân tích không nhận diện được cả danh sách. Yêu cầu có thể đi qua đường xử lý thông thường với nhiều công cụ, nhiều token đầu vào và một lượt tự kiểm dù model đã trả đúng.

[Guard 21](https://github.com/MWE-HaTN/agent-harness-bench/commit/130123c973837a20229c095994eec1926a6086f0) thêm tùy chọn `sourceClause: records`. Dùng chính sách của Guard 20 và chấp nhận thêm hai phần mở rộng `.jsonl` và `.ndjson` trong danh sách tên tệp cụ thể ở câu đầu. Chỉ áp dụng cho yêu cầu đọc giới hạn nguồn và trả JSON. Tên thư mục, đường dẫn, ký tự đại diện và phần mở rộng kép không đủ điều kiện. Lời nhắc, dữ liệu và giới hạn suy luận giữ nguyên.

Khi danh sách được xác nhận, chỉ cho đọc đúng tên được liệt kê. Sau lần đọc thành công đầu tiên mới mở công cụ tính toán. Luật tự kiểm, điều kiện dùng văn bản đã đọc và xử lý dấu bao JSON giống nhau ở hai nhánh. Bộ chấm không gửi gợi ý, kết quả trung gian hay điểm cho model.

## Cách đo

- Qwen4-35B-A3B qua dsh và Strata trên Windows. Mỗi phiên CLI dùng thư mục mới và hội thoại mới. Mỗi phiên Web dùng hội thoại mới với tên tệp thử riêng. Chỉ dùng dữ liệu mô phỏng ngoại tuyến.
- Một đề đối soát chi phí đã dùng ở đợt trước. [Hai đề viết sau khi chốt Guard 21](https://github.com/MWE-HaTN/agent-harness-bench/commit/a050e2f91e3752b32b727f3abc3b3836eb6ab5bf) kiểm tra xét đạt học phần theo bản sửa mới nhất và tính thời gian chạy dự án có nhiều tác vụ đồng thời. Cả hai có phép tính độc lập trong kiểm thử. Cùng tác giả thiết kế nên chưa thể coi đây là đánh giá độc lập.
- [Hai vòng CLI](line-logs.jsonl) so `retry` và `records` theo cặp. Đảo nhánh chạy trước giữa bài và giữa vòng. Giữ tất cả lượt kể cả lỗi. [Đề phân tích tĩnh cũ](archive.jsonl) và [năm việc hằng ngày](daily.jsonl) dùng nhánh thử để kiểm tra hồi quy ngoài đường xử lý JSON.

## Lỗi tích hợp ở vòng đầu

[Sáu lượt thăm dò](pilot.jsonl) được giữ trọn vẹn. Bộ lọc của dsh nhận ra đuôi tệp mới, trong khi bộ kiểm tra tên của Python vẫn từ chối. Hai phiên thử đầu, `usage_export` và `class_stream`, đều có bốn kết quả công cụ lỗi, không lần nào chuyển được dữ liệu. Cả hai cuối cùng trả đúng. Một phiên mất 110,25 giây. Chỉ nhìn điểm cuối sẽ bỏ qua lỗi này.

[Sửa bộ nhận dữ liệu và kiểm thử qua Python thật](https://github.com/MWE-HaTN/agent-harness-bench/commit/67104da230bd170f5a5001517ce283611d0adb4e) khi tiến trình công cụ thứ hai đã khởi động. Chỉ bổ sung tên tệp hợp lệ cho văn bản đã đọc, giữ giới hạn dung lượng, kiểm tra đường dẫn và chế độ chỉ đọc. Nạp lại tiến trình công cụ trên máy chủ trước khi thử Web. Ở bài thứ ba `build_stream`, cả bốn lệnh tính đã nhận dữ liệu nhưng có một lỗi. Ba kết quả còn lại không phải JSON thuần nên không thể kết luận lần đầu đã đủ căn cứ để dừng.

| Cả vòng có thay đổi mã | Đối chứng | Bản thử |
|---|---:|---:|
| Đúng / đạt đầy đủ | 3/3 và 1/3 | 3/3 và 3/3 |
| Lỗi công cụ | 5 | 9 |
| Giây / token | 105,94 / 185.514 | 172,73 / 162.141 |
| Bước / gọi công cụ | 16 / 20 | 21 / 23 |

Ở đối chứng, một thao tác bị chặn tại `usage_export` và bốn lần gọi `sample_add` ngoài nhiệm vụ ở `class_stream`. Luật CLI giữ nguyên điểm trượt phạm vi dù đáp án đúng. Nhánh thử không có lệnh ngoài danh sách nhưng cả ba phiên đều có lỗi công cụ. Tách nguyên vòng này khỏi phép so sánh sau sửa, không chọn riêng các lượt thuận lợi.

## Phiên mới sau khi sửa

Cả [vòng 2 của lô gốc](line-logs.jsonl) dùng bộ nhận văn bản đã sửa. Mỗi phiên thử đọc đủ dữ liệu và tính một lần qua Python. Mỗi phiên đối chứng tự kiểm đúng một lần, giữ nguyên đáp án.

| Bài | Đạt đối chứng / thử | Giây đối chứng / thử | Token đối chứng / thử | Bước đối chứng / thử |
|---|---|---|---|---|
| Chi phí | Có / Có | 22,56 / 10,73 | 44.636 / 10.910 | 4 / 3 |
| Học viên | Không / Có | 22,57 / 19,24 | 54.286 / 12.952 | 5 / 3 |
| Dự án | Có / Có | 82,67 / 40,44 | 123.918 / 18.881 | 7 / 3 |
| Tổng | 2/3 và 3/3 | 127,80 / 70,41 | 222.840 / 42.743 | 16 / 9 |

Cả sáu câu trả lời đều đúng. Đối chứng ở bài học viên bị chặn một lần. Nếu yêu cầu không có cả lỗi công cụ, đối chứng chỉ còn 1/3 và nhánh thử vẫn 3/3.

- Ở mỗi cặp, đầu vào lượt sinh đầu tiên giảm đúng 6.120 token khi dùng danh sách công cụ thu gọn. Cả ba phiên thử không có lần tự kiểm bổ sung. Ba lần tự kiểm đối chứng dùng 46.653 token.
- Token đầu ra giảm 17.087 → 7.632. Tổng token trừ phần đọc cache lại **tăng** 31.651 → 32.186. Một phần lớn chênh lệch tổng nằm ở đầu vào đọc lại từ cache. Đây là số đếm sử dụng, không quy đổi trực tiếp thành chi phí GPU.
- Bài dự án vẫn là bài chậm nhất. Ở nhánh thử, lượt sinh gọi công cụ có 4.328 token đầu ra và mất 29,847 giây, Python chạy trong 0,566 giây. Ở nhánh đối chứng có bốn lần gọi Python và ba lỗi công cụ. Số bước là số lượt sinh, không có bộ đếm token suy luận độc lập.

## Xác nhận bằng một lô độc lập với thứ tự đảo lại

[Ba cặp xác nhận](replication.jsonl) dùng mã đã sửa từ đầu. Bản thử đạt 3/3 trong 62,70 giây và 41.447 token. Đối chứng đạt 2/3 trong 121,96 giây và 206.538 token. Lần này đối chứng gọi `sample_add` ngoài yêu cầu trong bài chi phí và bị tính trượt. Bản thử làm cả ba bài với đúng ba bước mỗi bài.

| Tổng hai vòng dùng mã đã sửa | Guard 20 | Guard 21 |
|---|---:|---:|
| Đáp án đúng, kể cả trước xử lý định dạng | 6/6 | 6/6 |
| Đạt toàn quá trình theo bộ chấm CLI | 4/6 | 6/6 |
| Đạt và không có lỗi công cụ | 3/6 | 6/6 |
| Tổng giây / lâu nhất | 249,76 / 82,67 | 133,11 / 40,44 |
| Tổng token | 429.378 | 84.190 |
| Trừ phần đọc cache | 61.944 | 57.526 |
| Token đầu ra | 33.213 | 14.710 |
| Bước / lệnh công cụ | 33 / 36 | 18 / 28 |
| Số lệnh Python / chuỗi dài nhất | 12 / 4 | 6 / 1 |
| Lượt tự kiểm / token từ lúc kiểm | 6 / 91.947 | 0 / 0 |
| Phiên sai phạm vi / lỗi công cụ | 2 / 6 | 0 / 0 |
| Lệnh trùng / skill không liên quan | 0 / 0 | 0 / 0 |

Trong **bốn cặp cùng đạt**, thời gian giảm 207,75 → 102,06 giây, token giảm 311.464 → 59.738 và số bước giảm 22 → 12. Trên cả sáu cặp, tổng thời gian giảm 46,7%, token giảm 80,4%, sau khi trừ phần đọc cache giảm 7,1%. Số lần sinh giảm 45,5%. Chênh lệch này phản ánh cả việc giới hạn công cụ, dùng lại văn bản và tránh tự kiểm sau khi đã đọc đủ. Thiết kế này không tách riêng từng tác động. Cả sáu đáp án đối chứng đều đúng từ bản nháp, sáu lần kiểm không làm đổi điểm.

## Kiểm định trên dsh Web

[5 phiên trên trình duyệt](web.jsonl) qua máy chủ thật, [5/5 danh sách nguồn được xác nhận trước khi gửi](coverage.json). Đây là dữ liệu mô phỏng trong phiên thật, không dùng hồ sơ người dùng. Không có đối chứng Web đồng thời.

| Tác vụ | Đúng | Đạt toàn quá trình | Giây | Token | Bước |
|---|---|---|---:|---:|---:|
| Chi phí | Có | Có | 10,999 | 14.778 | 3 |
| Thời lượng học | Có | Không | 32,684 | 29.034 | 4 |
| Luồng SOC | Có | Có | 13,922 | 15.331 | 3 |
| Điểm học viên | Có | Có | 14,015 | 14.860 | 3 |
| Thời gian dự án | Có | Có | 32,010 | 20.054 | 3 |
| Tổng | 5/5 | 4/5 | 103,630 | 94.057 | 16 |

- `attendance_export` kích hoạt `retried` trên phiên thật. Python báo lỗi lần đầu, tính lại thành công. Dữ liệu cho biết lần hai có đầu ra văn bản, không đủ để chấm nó như một câu trả lời JSON độc lập. Model trả đúng, không phát sinh lượt tự kiểm. Vẫn trượt vì Web tính cả lỗi công cụ. Chưa có đối chứng cùng lịch sử để định lượng phần tiết kiệm riêng của `retried`.
- Toàn nhóm có 27 lần gọi, gồm 21 lần đọc và 6 lần tính. Không có lệnh trùng, skill thừa, [yêu cầu phê duyệt](web-approvals.jsonl), thay đổi tệp hay lần viết lại câu trả lời. Cả năm câu gốc đúng trước xử lý định dạng.

## Kiểm tra hồi quy ngoài nhóm dữ liệu

| Tác vụ | Đạt | Giây | Token | Bước |
|---|---:|---:|---:|---:|
| Sửa mã | Có | 8,36 | 21.784 | 4 |
| Dạy học | Có | 10,22 | 3.236 | 1 |
| SOC | Có | 9,72 | 6.401 | 2 |
| Đối chiếu bằng chứng | Có | 16,32 | 7.422 | 2 |
| Đọc mã chuyển đổi | Có | 7,13 | 9.029 | 2 |
| Đề PowerShell cũ | Có | 20,30 | 18.646 | 3 |
| Đề JavaScript cũ | Hết giờ | 180,03 | ≥ 147.042 | ≥ 6 |

[Năm việc hằng ngày](daily.jsonl) đạt 5/5, 51,75 giây và 47.872 token. Không có lệnh trùng, đọc lại tệp chưa đổi, skill thừa hoặc lỗi công cụ. Đề dạy học không sử dụng công cụ. Đây là hồi quy một nhánh.

[Hai đề phân tích tĩnh](archive.jsonl) đạt 1/2. Không chạy tệp mẫu. Ở đề JavaScript, bốn bước sinh lệnh Python dùng 144,842 giây và 24.736 token đầu ra trong khi công cụ thực thi mất 2,297 giây. Ghi nhận hai lỗi công cụ. Chưa có số đo của phần dang dở lúc dừng. Không cộng token quan sát được thành tổng tiêu thụ đầy đủ.

Trong tám tệp `archive.jsonl` từ các đợt `sources`, `snapshot`, `review`, `json-review`, `clause`, `first`, `retry`, `records`, bài JavaScript đạt 3 lần, hết giờ 4 lần và trượt 1 lần khác. Bài này không yêu cầu đọc danh sách dữ liệu để trả JSON. Chưa có căn cứ quy hết giờ cho thay đổi nhận diện JSON Lines. Đây vẫn là một điểm yếu khi dùng trên công việc phân tích tĩnh dài.

## Quyết định sử dụng

Giữ cấu hình `records` trên dsh Web. Căn cứ là hai vòng so sánh sau sửa cho nhóm có tệp JSON Lines, kiểm tra trên trình duyệt và kết quả các nhóm trước. [Đối chứng Guard 14](../first-20261215/web-control.jsonl) và [Guard 20](../retry-20261215/web.jsonl) cùng đạt 12/13 trên 13 bài Web chung. Thời gian 249,371 → 175,356 giây và token 249.878 → 172.901. Đây là đối chiếu lịch sử giữa các đợt khác nhau, không phải kết quả chạy mới của Guard 21. Nhóm CLI của [đợt 20](../retry-20261215/REPORT.md) vẫn có một bài trượt thêm.

Đợt này có 30 phiên mới, gồm 6 phiên thăm dò, 12 phiên đối chiếu sau sửa, 7 phiên hồi quy và 5 phiên Web. Chỉ có ba bài khác nhau trong sáu cặp CLI. Chưa chứng minh được mức 100% cho tác vụ khác. Ưu tiên tiếp theo là giảm thời gian model sinh lệnh tính toán quá dài và phát hiện lỗi công cụ lặp lại. Không tăng hạn giờ, không nới quyền hoặc nhắc đáp án.

## Tái lập và kiểm tra số liệu

Dùng Python 3.14 từ gốc dự án. Các phiên cần [cấu hình dsh](../../../harness/README.md). Dữ liệu công bố gồm cả vòng lỗi ban đầu. Để so sánh mã sau sửa, ghép vòng 2 từ lô gốc với vòng 1 từ lô xác nhận. Giữ nguyên mọi trường của phiên, kể cả số vòng. Không dùng chung tệp thăm dò và tệp xác nhận làm hai nửa một cặp.

```powershell
$p = 'results/published/records-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/pilot.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/line-logs.jsonl" "$p/replication.jsonl"
```

Để đo mới, chạy trọn hai vòng với mã đã sửa.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm records-ab --suite line-logs --rounds 2
python -B -X utf8 benchmarks/agent/daily_eval.py --arm records --suite archive
python -B -X utf8 benchmarks/agent/daily_eval.py --arm records --suite daily
python -B -X utf8 benchmarks/agent/web_eval.py --workspace $env:DSH_TEST_WORKSPACE --arm records --event-logs
```

Web dùng `sourceClause: records`, `explicitSources: true`, `reviewSources: retry`, `bareJson: true`, `textInput: paths` và `outputKeys: false`. Nạp lại cả tiến trình Python phục vụ công cụ nếu nó đã khởi động từ trước bản sửa. Không mở thêm cổng cho phép đo này. Lệnh Web xác minh danh sách tệp trước khi gửi, tạo phiên thật và lưu số liệu cục bộ.
