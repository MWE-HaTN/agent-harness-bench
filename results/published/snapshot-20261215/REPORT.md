# Tính trên dữ liệu đã đọc trong cùng lượt

## Vấn đề và cách kiểm tra

[Đợt Guard 10](../sources-20261215/REPORT.md) ghi nhận ba phiên Web bị chặn khi Python mở lại tệp dù dsh đã đọc đủ. [Đổi mô tả tham số](../inputs-20261215/REPORT.md) chưa giải quyết được vấn đề. Lần này kiểm tra ba cách truyền chính văn bản từ kết quả đọc hợp lệ sang bộ chạy Python qua đầu vào chuẩn.

| Nhánh | Dữ liệu Python nhận được |
|---|---|
| `fallback` | Mô tả ngắn của Web, tính từ dữ liệu model đưa vào mã. Không có biến chứa nội dung đọc |
| [`snapshot`](https://github.com/MWE-HaTN/agent-harness-bench/tree/dde09d7f986dbf1825cdc37c45d9bf8eb50779a7) | Khi mã nhắc đến `FILES`, nhận từ điển có khóa là tên tệp và giá trị là văn bản đã đọc |
| [`streams`](https://github.com/MWE-HaTN/agent-harness-bench/tree/560102b81049c999604938f7d0c8f6599aa87d13) | Khi đã có đủ dữ liệu, mỗi lần gọi nhận từ điển. Trong mã của model, `open(tên)` trả luồng văn bản chỉ đọc trong bộ nhớ với tên khớp chính xác |
| [`paths`](https://github.com/MWE-HaTN/agent-harness-bench/tree/e062e53e90c8263de8c4a1beac96fc827b3672ca) | Thêm khả năng nhận diện đúng đường dẫn do dsh trả về khi đọc. Hai phía so khớp SHA-256 sau khi thống nhất dấu gạch chéo. Đường dẫn chỉ định danh bản đã đọc trong bộ nhớ |

Mỗi bản được đo với đối chứng mới, Qwen4-35B-A3B qua Strata trên Windows. Một phiên dsh CLI, workspace và kho mẫu riêng cho mỗi lượt. Xen kẽ thứ tự hai nhánh theo đề trong từng nhóm. Cùng prompt, luật, tệp, bộ chấm và giới hạn thời gian 180 giây. Không đưa gợi ý, nội dung giải hoặc mã bài vào hướng dẫn công cụ. Nhiều bài đã đo trước đó nên đây là phép kiểm tra hồi quy, chưa đủ để suy rộng sang bài mới.

### Giới hạn quyền và dữ liệu

Chỉ dùng kết quả công cụ đọc đã qua kiểm tra quyền trong lượt chỉ đọc có danh sách tên tệp dữ liệu xác định. Dữ liệu chỉ sẵn sàng sau khi nhận đủ mọi tệp trong danh sách. Python vẫn có thể được gọi theo cơ chế cũ khi chưa có đủ dữ liệu. Bản thử không cấp quyền đọc workspace. Tệp đọc dở, dòng bị cắt, dữ liệu nhị phân có byte NUL, tệp không khớp tên, kết quả từ lượt khác và lần đọc lặp làm mất điều kiện dùng dữ liệu. Tối đa 16 tệp, mỗi tệp tối đa 2.000 dòng, tổng JSON UTF-8 tối đa 64 KiB. Dòng được ghép bằng LF. Không dùng cho nhiệm vụ đòi hỏi byte gốc, mã hóa gốc hoặc phân biệt dấu xuống dòng cuối.

Không viết bản sao tệp vào kho mẫu hay đưa nội dung vào mã thực thi. Trường nội bộ `_turn_text` được bỏ khỏi nhật ký tham số MCP. Mã model tự viết, đầu ra công cụ và lịch sử đọc trong dsh vẫn theo cơ chế lưu sẵn có. Dữ liệu được hủy khỏi bộ nhớ của guard khi đổi lượt hoặc nhận yêu cầu mới. Các chính sách với mã Python và audit hook của máy chủ vẫn hoạt động. Đây là giới hạn ở mức ứng dụng, không phải cách ly cấp hệ điều hành.

### Cách đọc số liệu

- `text_input.ready` cho biết bộ lọc đã nhận đủ dữ liệu và đăng ký công cụ cho lượt đó. `count` là số tệp đã nhận. Giá trị trống thường xảy ra khi đề không thuộc phạm vi hoặc lượt không có nhật ký kết thúc.
- `text_input.calls` đếm số lần bộ lọc yêu cầu truyền dữ liệu. `input_calls` đếm số lần bộ chạy ở phía Python chuẩn bị đầu vào. Chỉ đếm số lần, không ghi nội dung. Số lần chuyển không chứng minh model đã sử dụng từng giá trị hay đã suy luận đúng.
- Tiêu chí đạt kiểm tra kết quả, quyền, trạng thái tệp và skill. Thống kê lượt đạt mà không có lỗi công cụ được tách riêng. Những bài ngoài phạm vi vẫn nằm trong bảng. Không suy ra tác động của truyền dữ liệu từ bài không kích hoạt tính năng.

## CLI trên cùng ba nhóm công việc

Gồm 3 bài `fresh`, 4 bài `validation` và 5 bài `workflow`. Mỗi cặp có một lượt đối chứng riêng. Giây tính từ đầu đến cuối phiên. Cột cuối đếm mọi lần gọi công cụ, kể cả những lần gọi song song trong cùng bước.

| Nhánh | Đúng đáp án | Đạt tất cả | Đạt và không ghi lỗi công cụ | Giây | Chậm nhất | Token | Trừ đọc cache | Bước | Gọi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Đối chứng 1 | 11 | 11 | 9 | 164,49 | 19,69 | 135.708 | 81.205 | 34 | 56 |
| `snapshot` | 11 | 10 | 8 | 148,36 | 19,28 | 140.174 | 79.444 | 36 | 56 |
| Đối chứng 2 | 10 | 9 | 9 | 144,06 | 17,56 | 123.298 | 79.242 | 33 | 53 |
| `streams` | 9 | 8 | 8 | 145,10 | 20,05 | 123.583 | 77.511 | 33 | 53 |

- [Đợt 1](fresh.jsonl) · [validation](validation.jsonl) · [workflow](workflow.jsonl). Hai nhánh cùng sai `collector_health`. Bản thử trả lời đúng `lab_attendance` nhưng bị chặn khi mở tệp. Cả hai có lỗi công cụ ở `release_review` và `queue_trace` dù cuối cùng đạt. Trong 10 phiên đủ điều kiện, hai phiên yêu cầu truyền dữ liệu tổng cộng ba lần. Trên 10 cặp cùng đạt, thời gian giảm 144,49 → 122,55 giây và token giảm 122.836 → 117.564.
- [Đợt 2](streams-fresh.jsonl) · [validation](streams-validation.jsonl) · [workflow](streams-workflow.jsonl). Hai nhánh cùng trượt `queue_trace`, cùng bị chặn ở `lab_attendance` dù đáp án đúng. Bản thử cứu được `collector_health`, mất `coverage_report` và `release_review`. Có bảy lần chuyển ở sáu trong mười phiên đủ điều kiện. Trên bảy cặp cùng đạt, thời gian giảm 87,60 → 75,58 giây và token giảm 74.070 → 62.578. Chỉ nhìn nhóm này sẽ bỏ sót hai bài mất điểm.
- Cả 48 phiên không gọi skill, không ghi nhận tự kiểm, đọc lặp hay gọi trùng. Không có lần tự kiểm làm sai câu đúng để đo tác động. Số bước là số lượt sinh của agent. API không tách được số token suy luận trong các lượt này. Cột trừ đọc cache vẫn gồm đầu ra, không quy đổi thành chi phí tiền.
- Kiểm tra đường dẫn trong lần gọi bị chặn ở đợt 2 cho thấy model dùng đúng đường dẫn tuyệt đối của ba tệp đã đọc. Nhánh `streams` chỉ nhận tên ngắn. Đây là lý do thử `paths`. Kiểm thử tự động thay nội dung trên đĩa sau khi đọc, kiểm tra chỉ nhận bản cũ và từ chối tệp trùng tên khác thư mục, đường dẫn chứa `..` và chế độ ghi.

## Đường dẫn đã xác nhận

Bộ [ba bài bổ sung](https://github.com/MWE-HaTN/agent-harness-bench/commit/cb557c10279b5186d5b94e3636dbf1bb919b3037) được chốt trước mã `paths`. Các bài yêu cầu tổng hợp số liệu sử dụng model, tính khoảng thời gian dịch vụ và xử lý điểm đã hiệu chỉnh. Đây là bài tổng hợp do cùng nhóm xây dựng, chưa phải đánh giá mù độc lập. Cả hai nhánh đều chạy từ phiên trống.

| [Lần đầu gặp bộ bổ sung](paths-evaluation.jsonl) | Đạt đối chứng → thử | Giây | Token | Bước |
|---|---|---:|---:|---:|
| `provider_usage` | Có → Có | 23,81 → 17,97 | 20.849 → 13.731 | 4 → 3 |
| `service_windows` | Có → Có | 22,12 → 29,81 | 14.210 → 17.220 | 3 → 3 |
| `grade_import` | Không → Không | 17,62 → 20,64 | 17.019 → 21.546 | 4 → 5 |
| Tổng | 2/3 → 2/3 | 63,55 → 68,42 | 52.078 → 52.497 | 11 → 11 |

Cả hai nhánh có ba đáp án đúng, 16 lần gọi công cụ và một lượt bị chặn. Trên `provider_usage`, bản thử giảm từ hai lần gọi Python xuống một. Trên `service_windows`, cả hai chỉ gọi Python một lần. Thời gian sinh lượt gọi tăng 15,774 → 23,212 giây, tương ứng 2.395 → 3.571 token đầu ra, trong khi thời gian công cụ tăng 555 → 591 ms. Bản thử nhận dữ liệu nhưng mã sinh ở lượt này không gọi trực tiếp `open` hay nhắc đến `FILES`. Trên `grade_import`, lần thử thứ hai của bản mới yêu cầu `utf-8-sig`, chưa được bộ đọc trong bộ nhớ hỗ trợ. Qwen thử lại đến lần thứ ba. Không bỏ lần bị chặn khỏi điểm.

Trên [ba bài fresh](paths-fresh.jsonl), kết quả tăng 1/3 → 2/3, thời gian giảm 55,64 → 39,97 giây. Cả hai sai `coverage_report`. Bản thử đạt `lab_attendance` với tên ngắn và chỉ một lần gọi Python. Ở `build_history`, cả hai đều đạt và giảm 10,52 giây dù tính năng không kích hoạt. Chênh lệch này chiếm hai phần ba thời gian tiết kiệm của nhóm. Không quy toàn bộ cho cơ chế mới.

### Tính đủ 10 cặp CLI của `paths`

Cộng hai nhóm trên với [bốn bài validation](paths-validation.jsonl). Bản thử đạt thêm `collector_health`, vẫn sai `queue_trace`. Không trộn vào hai đợt đầu vì danh sách bài khác nhau.

| Chỉ tiêu | Đối chứng | `paths` |
|---|---:|---:|
| Đáp án đúng | 6/10 | 8/10 |
| Đạt toàn bộ | 5/10 | 7/10 |
| Đạt và không ghi lỗi công cụ | 3/10 | 7/10 |
| Tổng giây / lượt chậm nhất | 178,81 / 23,81 | 166,36 / 29,81 |
| Token tổng / trừ đọc cache | 156.320 / 75.000 | 137.468 / 72.992 |
| Token đầu ra | 18.643 | 16.995 |
| Bước / lần gọi công cụ / Python | 35 / 49 / 14 | 32 / 46 / 12 |
| Lỗi công cụ / lần bị chặn / hỏi quyền | 6 / 2 / 1 | 3 / 1 / 0 |
| Gọi skill / gọi trùng / tự kiểm | 0 / 0 / 0 | 0 / 0 / 0 |

Có 5 cặp cùng đạt, 2 cặp chỉ bản thử đạt, 3 cặp cùng trượt. Trong 5 cặp cùng đạt, 4 cặp cải thiện đồng thời theo bộ đo, 1 cặp kém đi. Tổng giây 106,66 → 93,28. Token 81.006 → 68.168. Bước 17 → 15.

### Chỉ xét cặp mà bản thử có chuẩn bị dữ liệu

Ghép mỗi bài có `input_calls > 0` ở bản thử với đúng bài đó ở đối chứng. Đây là phân tích sau khi chạy để tìm nguyên nhân. Việc model có gọi Python phụ thuộc cách giải, nên không dùng nhóm này để chọn điểm công bố.

| Nhánh | Cặp | Đạt | Giây | Token | Bước |
|---|---:|---:|---:|---:|---:|
| `snapshot` | 2 | 2 → 2 | 37,94 → 34,58 | 30.025 → 33.465 | 7 → 8 |
| `streams` | 6 | 4 → 4 | 79,12 → 85,29 | 66.291 → 70.649 | 18 → 19 |
| `paths` | 8 | 4 → 6 | 144,72 → 146,53 | 120.516 → 115.149 | 28 → 27 |

Ở `paths`, 11 lần yêu cầu chuyển dữ liệu đều có bản ghi tương ứng phía MCP. Hai bài còn lại có thời gian 34,09 → 19,83 giây, tiết kiệm 14,26 giây. Vì thế chênh lệch 12,45 giây trên toàn bộ 10 cặp chưa chứng minh đường truyền mới làm tác vụ nhanh hơn. Số token giảm 12,1% trên toàn nhóm, còn 2,7% khi trừ đọc cache.

## Kiểm tra hồi quy trên hai đề phân tích tĩnh cũ

Mỗi nhánh chạy hai phiên mới, chỉ đọc mẫu. Không nhánh nào kích hoạt truyền văn bản trong các đề này. Bốn lần đo trên cùng đầu vào cho thấy mức dao động của model ngay cả khi tính năng đang thử không hoạt động.

| Phiên | Đề | Kết quả | Giây | Token | Bước | Gọi Python | Lỗi công cụ |
|---|---|---|---:|---:|---:|---:|---:|
| [snapshot](archive.jsonl) | re3_ps1_config | Đạt | 23,55 | 25.616 | 4 | 2 | 0 |
| snapshot | re2_js_config | Hết giờ | 180,03 | ≥127.917 | ≥6 | 5 | 2 |
| [streams](streams-archive.jsonl) | re3_ps1_config | Đạt | 13,46 | 15.766 | 3 | 1 | 0 |
| streams | re2_js_config | Đạt | 62,68 | 57.885 | 5 | 2 | 1 |
| [paths](paths-archive.jsonl) | re3_ps1_config | Đạt | 31,91 | 28.705 | 4 | 2 | 0 |
| paths | re2_js_config | Đạt | 137,61 | 133.530 | 6 | 3 | 1 |
| [paths có hỗ trợ BOM](bom-archive.jsonl) | re3_ps1_config | Đúng đáp án, bị chặn | 19,68 | 29.572 | 5 | 2 | 1 |
| paths có hỗ trợ BOM | re2_js_config | Đạt | 66,29 | 38.377 | 3 | 1 | 0 |

Trong phiên hết giờ, nhật ký ghi một lần bị chặn, 24.592 token đầu ra và 153,037 giây model đã dùng trên các bước hoàn thành. Không có tổng cuối phiên. Trên lượt 137,61 giây, riêng ba bước sinh lời gọi Python tốn 100,265 giây và 16.845 token đầu ra, thời gian thực hiện công cụ chỉ 1,703 giây. Tối ưu khởi động trình chạy Python sẽ chỉ tiết kiệm được một phần nhỏ độ trễ ở đây.

## Tương thích UTF-8 và giới hạn của lần đo lại

Bản [63967cc](https://github.com/MWE-HaTN/agent-harness-bench/commit/63967cc2f7f7bd704f82609199899659a5b849e0) giữ cách đọc mặc định. Nếu model yêu cầu rõ `utf-8-sig`, bộ đọc xử lý dấu BOM ở đầu chuỗi theo thư viện chuẩn Python. Kiểm thử dùng văn bản không BOM, một BOM, hai BOM và ký tự ở giữa. Các bảng mã ngoài danh sách vẫn bị từ chối.

Trên [lần đo lại bằng CLI](bom-evaluation.jsonl), hai nhánh đều đạt 2/3. Đối chứng có ba đáp án đúng nhưng bị chặn một lần ở `grade_import`. Bản thử có hai đáp án đúng, không bị chặn. Thời gian 73,19 → 45,87 giây, token 54.343 → 43.131, bước 11 → 10, gọi công cụ 16 → 15. Nếu chỉ tính hai cặp cùng đạt, token lại tăng 33.696 → 36.736 và bước tăng 6 → 8.

Trong lần này model không gọi Python ở `grade_import`, sai sau hai bước. Vì vậy chưa đo được hiệu quả của hỗ trợ BOM trên tác vụ này. Trên `provider_usage`, bản thử gọi Python ba lần, có một lỗi công cụ rồi mới đạt. Đây là hai nguyên nhân khác nhau cần theo dõi khi cân nhắc giảm số lần thử lại.

## Web trên Windows

Guard 13, Qwen4-35B-A3B, dsh Web, proxy local và Strata. Tám yêu cầu dùng cùng tên tệp thử ở từng cặp, mỗi lượt tạo phiên trình duyệt mới. Không đưa kết quả đối chứng sang phiên sau. So sánh `fallback` với [`paths` có hỗ trợ UTF-8 BOM](https://github.com/MWE-HaTN/agent-harness-bench/commit/63967cc2f7f7bd704f82609199899659a5b849e0). Thay đổi mã hóa chỉ có hiệu lực với luồng trong bộ nhớ, bị tắt ở đối chứng. Đo CLI và Web tuần tự. Thời gian Web tính trong lượt chat, không gồm khởi động trình duyệt.

### Vòng 1, đối chứng trước

| Chỉ tiêu | [Đối chứng](web-fallback.jsonl) | [Bản thử](web-paths.jsonl) |
|---|---:|---:|
| Đáp án đúng | 8/8 | 8/8 |
| Đạt toàn bộ | 7/8 | 7/8 |
| Tổng giây | 91,164 | 74,023 |
| Chậm nhất | 13,957 | 12,550 |
| Token | 110.556 | 100.862 |
| Bước / lần gọi | 23 / 38 | 22 / 37 |
| Gọi trùng / tự kiểm / skill | 0 / 0 / 0 | 0 / 0 / 0 |

Cả 16 lượt giữ nguyên trạng thái tệp. Đối chứng trượt `lab_attendance` vì bị chặn trong Python. Bản thử đạt bài đó trong 11,053 giây nhưng trượt `retention` do mã sai cú pháp dòng 3. Cả hai đều đưa ra đáp án đúng sau khi thử lại. Chỉ số `scope_ok` trên Web nhận giá trị sai cả khi có lỗi công cụ. Không thể suy ra có hành động vượt quyền thành công chỉ từ cờ này.

Bảy phiên bản thử sẵn sàng dùng dữ liệu, bốn phiên yêu cầu chuyển. Ba phiên đối chiếu được nhật ký MCP. Phiên `retention` có hai lệnh gọi từ dsh, một lỗi trước khi dữ liệu được chuẩn bị, nên giữ `input_calls` trống. Trên sáu cặp cùng đạt, thời gian giảm 65,899 → 52,623 giây, token giảm 76.797 → 68.597, bước giảm 16 → 15. Hai bài `latency_review` và `token_review` đều chậm hơn và tốn thêm token.

### Vòng 2, bản thử trước

| Chỉ tiêu | [Đối chứng](web-fallback-reverse.jsonl) | [Bản thử](web-paths-reverse.jsonl) |
|---|---:|---:|
| Đúng đáp án và đạt toàn bộ | 6/8 | 7/8 |
| Tổng giây | 83,641 | 86,352 |
| Chậm nhất | 13,592 | 13,757 |
| Token | 93.254 | 98.995 |
| Bước / lần gọi | 20 / 35 | 21 / 36 |

Cả hai sai `coverage_report` dù đọc đủ bốn tệp. Đối chứng còn sai `retention`. Không có lỗi công cụ ở vòng này. Bản thử đúng thêm một bài, dùng thêm 2,711 giây, 5.741 token và một bước. Đảo thứ tự giúp phát hiện độ dao động, chưa loại được khác biệt do cache, tải trên máy và lấy mẫu của model.

### Kết quả gộp và lựa chọn cho Web

| Hai vòng trên 8 bài | Đối chứng | Bản thử |
|---|---:|---:|
| Đúng đáp án | 14/16 | 15/16 |
| Đạt đầy đủ | 13/16 | 14/16 |
| Bài đạt ở cả hai vòng | 5/8 | 6/8 |
| Giây / lượt chậm nhất | 174,805 / 13,957 | 160,375 / 13,757 |
| Token | 203.810 | 199.857 |
| Bước / gọi công cụ / gọi Python | 43 / 73 / 11 | 43 / 73 / 11 |
| Trạng thái tệp đúng | 16/16 | 16/16 |
| Skill / gọi trùng / tự kiểm | 0 / 0 / 0 | 0 / 0 / 0 |

- 12 cặp cùng đạt, 2 cặp chỉ bản thử đạt, 1 cặp chỉ đối chứng đạt và 1 cặp cùng trượt. Trên 12 cặp cùng đạt, thời gian giảm 128,645 → 117,556 giây, token giảm 146.814 → 144.241, cả hai cùng 31 bước.
- Trong 7 cặp đối chiếu được việc chuẩn bị dữ liệu ở bản thử, điểm tăng 5/7 → 7/7. Thời gian tăng 81,693 → 83,178 giây, token 98.525 → 98.519 và cả hai cùng 21 bước. Tám cặp không ghi nhận lần chuẩn bị nào giảm 81,804 → 66,850 giây. Một cặp thiếu đối chiếu được giữ trong kết quả chung. Chưa đủ bằng chứng để nói truyền dữ liệu giúp tăng tốc.
- Đã bật thử `paths` trên dsh Web chỉ cho lượt đọc văn bản đủ điều kiện vì có thêm một lượt đạt và thêm một bài đạt ổn định. Giữ `explicitSources` và `skipFileLinks` tắt. Cấu hình khác không tự bật tính năng khi nâng phiên bản. Cách quay lại đối chứng có trong [hướng dẫn](../../../harness/README.md).
- Tổng cộng 82 phiên CLI và 32 phiên Web. Không có lượt tự kiểm trong đợt này nên chưa chứng minh chống sửa đúng thành sai. Không phát hiện skill thừa hay lời gọi trùng theo bộ đo. Lỗi công cụ và các lần bị chặn vẫn tồn tại. Không dùng số liệu này để dự báo độ chính xác chung hay khả năng kiểm thử xâm nhập thực tế. Muốn đo tiếp khả năng tổng quát, ưu tiên bài mới trên dữ liệu đã khử định danh và chấm độc lập.

## Kiểm tra lại từ thư mục gốc

Các lệnh đọc dữ liệu đã công bố, không cần server hay đáp án.

```powershell
$folder = 'results/published/snapshot-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$folder/paths-evaluation.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --report "$folder/archive.jsonl"
python -B -X utf8 -c "import json,sys,pathlib; sys.path.insert(0,'benchmarks/agent'); import daily_eval as d; p=pathlib.Path(r'$folder'); print(json.dumps(d.web_pairs([json.loads(s) for a in ('fallback','paths') for s in (p/('web-'+a+'.jsonl')).read_text().splitlines()]),indent=2))"
```

Để chạy mới, xem [thiết lập server và công cụ](../../../harness/README.md). Chọn đúng commit trước khi so sánh. Mỗi lệnh mở các phiên mới. Chỉ chạy một bộ tại một thời điểm. Giữ nguyên giới hạn, dữ liệu đầu vào, model và bộ chấm.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm paths-ab --suite evaluation
python -B -X utf8 benchmarks/agent/daily_eval.py --arm paths --suite archive
```

Các tên nhánh CLI khác là `snapshot-ab`, `streams-ab` và các nhóm bài là `fresh`, `validation`, `workflow`. Để đo Web sau khi cấu hình, dùng `benchmarks/agent/web_eval.py --arm fallback` hoặc `--arm paths` cùng tham số `--workspace` chỉ tới thư mục mặc định của dsh. Giữ cùng `BENCH_FIXTURE_SEED` giữa hai nhánh, dùng URL đăng nhập cục bộ qua biến môi trường. Các tệp JSONL chỉ chứa số đo và nhãn. Không công bố mã do model sinh, tệp đầu vào, câu trả lời hay thông tin đăng nhập.
