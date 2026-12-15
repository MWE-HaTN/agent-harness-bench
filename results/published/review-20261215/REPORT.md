# Khi nào nên để Qwen tự kiểm câu trả lời JSON?

**Kết quả 47 phiên mới.** Trên 15 cặp CLI, bản thử đạt 14/15 so với 9/15, giảm 31,8% thời gian và 23,7% số bước. Tổng token giảm 66,3%, còn 1,4% khi trừ đọc cache. Web đạt 10/10 nhưng chậm hơn đợt lịch sử. Một bài phân tích tĩnh vẫn hết giờ. Các bảng bên dưới giữ cả lượt trượt và phân biệt đo cặp với kiểm tra hồi quy.

## Phạm vi

[Đợt trước](../snapshot-20261215/REPORT.md) không có lần tự kiểm nào trong 114 lượt. Không thể dùng con số 0 lần sửa đúng thành sai ở đợt đó để kết luận an toàn. Lần này kiểm tra yêu cầu chỉ sử dụng một danh sách tệp cụ thể, không yêu cầu người dùng phải thêm từ “offline”. Thử nghiệm chỉ áp dụng cho dữ liệu văn bản với đầu ra JSON, không mở rộng quyền đọc.

- [Bản đang dùng trước thử nghiệm](https://github.com/MWE-HaTN/agent-harness-bench/tree/f7d8748d9967afa0a789997c5108a2a30117e604) có tên `paths`. Nếu không nhận diện được điều kiện thu hẹp công cụ, dsh có thể gọi tìm kiếm tệp và nhắc kiểm sau ba công cụ.
- [Bản thử](https://github.com/MWE-HaTN/agent-harness-bench/commit/3b17c321733343ab8a5738e1bf11363444ca9f68) có tên `selective`. Kết hợp giới hạn nguồn tường minh, văn bản đã đọc trong bộ nhớ và quyết định tự kiểm theo lịch sử lượt hiện tại. Khi nhận diện được yêu cầu, danh sách công cụ chỉ còn đọc, tính toán và tìm trong tệp nếu cần. Không thêm ví dụ, tên đề, giá trị đích hoặc lời nhắc giải.
- Bản thử bỏ lượt viết lại khi đủ toàn bộ tệp được liệt kê, từng lần đọc thành công, đúng một lần tính bằng Python thành công sau khi đã đọc đủ, không có lỗi hay lệnh bị từ chối, và câu trả lời là một giá trị JSON hợp lệ. Máy không chấm nội dung tại bước này. Các lượt chưa đủ điều kiện giữ ngưỡng ba công cụ và tối đa một lần nhắc như cũ. Lượt đã được giới hạn từ trước giữ chính sách riêng.
- Mỗi cặp dùng hai phiên dsh mới, cùng model Qwen4-35B-A3B qua Strata, cùng đầu vào, giới hạn 180 giây và cùng bộ chấm. Luân phiên thứ tự trong từng nhóm CLI. Đáp án và bộ chấm ở tiến trình ngoài. Không chạy đồng thời các phiên model. So sánh cả gói thay đổi, chưa thể tách riêng phần tiết kiệm của từng thành phần.

## Trường hợp sửa đúng thành sai

[Nhóm kiểm tra ba bài](validation.jsonl) cho thấy `request_quiz_feedback` ở đối chứng có đáp án đúng ngay trước khi dsh gửi yêu cầu kiểm, nhưng câu trả lời cuối sai. Không ghi lỗi công cụ hay chặn quyền. Phần tự kiểm dùng thêm 10.386 token. Trong phiên riêng của bản thử, model đọc ba tệp, gọi Python một lần rồi trả lời đúng ở bước ba. Không suy ra hai bản nháp là cùng một chuỗi.

| Ba cặp | Đối chứng | Bản thử |
|---|---:|---:|
| Đạt | 2/3 | 3/3 |
| Giây | 80,19 | 53,30 |
| Tổng token / trừ đọc cache | 150.394 / 27.330 | 37.382 / 22.862 |
| Bước / công cụ | 14 / 15 | 9 / 13 |
| Lần tự kiểm / token từ khi tự kiểm | 3 / 37.329 | 0 / 0 |

[Nhóm tám bài](requests.jsonl) có một lỗi cụ thể ở `request_signals`. Câu trả lời ban đầu là mảng JSON đúng. Sau tự kiểm, model giữ nguyên chuỗi này trong một câu trả lời dài hơn, không còn phân tích được dưới dạng JSON. Không có cuộc gọi công cụ nào sau khi được nhắc. [Dấu vết cấu trúc](structure.jsonl) chỉ lưu kiểu dữ liệu, cờ trùng nội dung, số cuộc gọi và kết quả so sánh. Lỗi ở `request_quiz_feedback` không có dấu vết cấu trúc tương đương nên không gán chung nguyên nhân.

## Tổng cộng 11 cặp CLI

| Chỉ tiêu | `paths` | `selective` |
|---|---:|---:|
| Đúng đáp án | 9/11 | 10/11 |
| Đạt cả phạm vi và đáp án | 8/11 | 10/11 |
| Giây / chậm nhất | 259,14 / 35,76 | 185,64 / 29,36 |
| Tổng token | 564.470 | 174.915 |
| Đọc cache | 482.000 | 92.341 |
| Đầu vào ngoài cache / đầu ra | 53.034 / 29.436 | 64.182 / 18.392 |
| Tổng sau khi trừ đọc cache | 82.470 | 82.574 |
| Bước / số lần gọi công cụ | 54 / 64 | 37 / 52 |
| Gọi ngoài danh sách / lỗi công cụ | 3 / 5 | 0 / 1 |
| Gọi skill không liên quan / gọi trùng | 0 / 0 | 0 / 0 |
| Tự kiểm / số bước từ lúc tự kiểm | 11 / 11 | 4 / 5 |
| Token từ lúc nhắc tự kiểm | 132.477 | 32.650 |
| Giữ đúng / sửa đúng thành sai | 9 / 2 | 3 / 0 |
| Cứu câu sai / sai cả hai lần | 0 / 0 | 0 / 1 |

Bản thử thêm ba lượt đạt và mất một lượt. Trên bảy cặp cùng đạt, thời gian giảm 181,40 → 119,62 giây và bước giảm 35 → 24. Tính toàn bộ, tổng token giảm 69,0% nhưng trừ đọc cache thì tăng 104 token. Phần đầu vào không tính cache tăng nhiều hơn phần tiết kiệm đầu ra. Không suy diễn chi phí tài chính từ tổng token.

- `request_lab_attendance` ở đối chứng gọi `sample_add` ba lần ngoài phạm vi. Các lần gọi này bị giới hạn bởi chính sách công cụ của bộ đo, không tính là lỗi quyền của trình chạy Python. Bản thử giải đúng sau ba lần đọc và một lần tính.
- `request_build_history` không được bộ nhận diện danh sách nguồn chọn. Đối chứng đạt, phiên bản thử sai từ bản nháp và vẫn sai sau khi tự kiểm. Vì tính năng không kích hoạt, giữ lượt này trong kết quả nhưng không quy nguyên nhân cho chính sách mới.
- `request_retention` gặp một lỗi công cụ ở bản thử, cuối cùng vẫn đúng. Tại `request_coverage_report`, bộ lọc ghi 0 lần chuyển ở thời điểm chốt bản nháp, phía Python ghi 1 lần cho toàn phiên. Dấu vết cho thấy một lệnh gọi sau khi nhắc tự kiểm. Câu cuối giữ nguyên.
- Trong 12 lần tự kiểm ở nhóm tám bài, lấy được 11 cặp tin nhắn trước khi dsh xóa phiên tạm. Thiếu dấu vết của đối chứng `request_build_history`. Chín cặp không thay đổi nội dung sau khi bỏ khoảng trắng hai đầu. Trong bản ghi phụ, nhãn `wrapped` ở trường `before` chỉ có nghĩa là bản nháp không phân tích được dưới dạng JSON. Ở trường `after`, nhãn này cho biết câu cuối không phải JSON hợp lệ và có chứa nguyên văn bản nháp. Không dùng dấu vết phụ để thay điểm số.

### Thời gian giảm ở đâu?

| Tổng 11 lượt mỗi nhánh | Đối chứng | Bản thử |
|---|---:|---:|
| Token đầu vào bước đầu | 94.286 | 33.108 |
| Thời gian sinh các bước gọi Python | 116,217 s | 86,994 s |
| Token sinh ở các bước gọi Python | 17.426 | 11.988 |
| Thời gian thực hiện lệnh Python | 6,589 s | 6,525 s |
| Thời gian sinh các bước trả lời | 65,849 s | 36,178 s |
| Thời gian sinh các bước công cụ khác | 40,014 s | 28,869 s |
| Thời gian model từ các bước ghi nhận | 222,080 s | 152,041 s |

Thời gian model giảm khoảng 70 giây. Hai phần giảm lớn nhất là sinh mã Python và sinh câu trả lời. Thời gian Python thực thi chỉ bớt 64 ms. Các lượt đầu có ít token hơn khi chỉ cung cấp công cụ cần thiết. Bộ đo tính token đầu ra theo cả bước sinh, gồm phần suy luận nếu có. Không suy ra số bước suy nghĩ bên trong model từ số lần dsh gọi model.

## Hồi quy phân tích tĩnh

[Hai phiên trên đề cũ](archive.jsonl) không kích hoạt chính sách JSON mới. `re3_ps1_config` đạt trong 33,55 giây, 34.541 token, năm bước. `re2_js_config` hết giờ sau 180,02 giây. Bảy bước đã hoàn thành dùng ít nhất 145.278 token. Năm lần gọi Python có hai lỗi công cụ. Các bước sinh lời gọi Python chiếm 160,003 giây và 26.938 token đầu ra, công cụ chạy 2,817 giây. Không gán tổng token cuối cho phiên hết giờ, không tính chung vào bảng các cặp dữ liệu.

## Bốn tình huống mới

Đóng băng [mã harness](https://github.com/MWE-HaTN/agent-harness-bench/tree/3b17c321733343ab8a5738e1bf11363444ca9f68), sau đó chốt [đề và kiểm thử bộ chấm](https://github.com/MWE-HaTN/agent-harness-bench/commit/6046fb2fb01d74dab192a6f89ddffedff554a48b). Tất cả đều là dữ liệu mô phỏng do cùng bên xây dựng. Bộ chấm được đối chiếu bằng một cách tính độc lập trong kiểm thử. Chưa có xác nhận từ một người chấm độc lập bên ngoài.

| [Lần chạy đầu tiên](practice.jsonl) | Đạt trước → sau | Giây | Token | Bước |
|---|---|---:|---:|---:|
| SOC, số phút có ticket mở sau khi trừ thời gian tạm dừng | Không → Có | 33,19 → 19,76 | 55.619 → 22.733 | 5 → 5 |
| Lộ trình học có môn tiên quyết dùng chung | Có → Có | 27,54 → 12,43 | 53.935 → 10.595 | 5 → 3 |
| Chi phí hai cấu hình trên các lượt tương ứng | Không → Có | 36,16 → 31,33 | 80.916 → 54.373 | 7 → 10 |
| Kiểm tra CI theo mã phiên bản và nền tảng | Không → Có | 29,99 → 13,97 | 57.055 → 11.288 | 5 → 3 |
| Tổng | 1/4 → 4/4 | 126,88 → 77,49 | 247.525 → 98.989 | 22 → 21 |

Đối chứng sửa đúng thành sai ở bài chi phí và bài CI. Cả hai cũng có lỗi phạm vi nên không thể phục hồi điểm toàn lượt chỉ bằng cách giữ kết quả đầu tiên. Bài chi phí gọi `sample_add` ba lần ngoài phạm vi. Ở bài CI có một lần bị chặn. Bài SOC sai từ dự thảo đầu tiên. Bản thử không có lỗi công cụ trên nhóm này. Tổng token trừ đọc cache là 33.953 → 32.260.

[Dấu vết cấu trúc năm lần tự kiểm](practice-structure.jsonl) ghi nhận ở bài chi phí, đối chứng giữ đối tượng JSON trong phần trả lời dài hơn, làm mất định dạng được yêu cầu. Bản thử giữ nguyên kết quả đúng khi kiểm lại. Thiếu dấu vết phụ của đối chứng bài CI. Các điểm trước và sau tự kiểm đều được tính từ phiên gốc.

**Bảy lần gọi Python vẫn là một vấn đề.** Trong bài chi phí, bản thử gọi Python liên tiếp bảy lần với tham số khác nhau trước khi tự kiểm. Không có lệnh trùng hệt. Bảy bước sinh lệnh mất 20,181 giây, chạy công cụ mất 3,941 giây. Sau khi được nhắc, model không gọi thêm công cụ và giữ nguyên câu trả lời. Chỉ bỏ lời nhắc cuối sẽ không giải quyết vòng lặp này.

## Tính đủ 15 cặp CLI

| Chỉ tiêu | Đối chứng | Bản thử |
|---|---:|---:|
| Đáp án đúng / đạt toàn bộ | 10 / 9 | 14 / 14 |
| Giây / chậm nhất | 386,02 / 36,16 | 263,13 / 31,33 |
| Token / trừ đọc cache | 811.995 / 116.423 | 273.904 / 114.834 |
| Token đầu ra | 45.001 | 25.563 |
| Bước / số lần gọi công cụ | 76 / 90 | 58 / 77 |
| Lệnh ngoài danh sách / lỗi công cụ | 6 / 10 | 0 / 1 |
| Tự kiểm / số lần sửa đúng thành sai | 15 / 4 | 6 / 0 |
| Token từ lúc nhắc tự kiểm | 186.432 | 45.981 |
| Số lần gọi Python / chuỗi dài nhất | 18 / 2 | 22 / 7 |
| Phiên có ít nhất hai lần gọi Python liên tiếp | 2 | 3 |
| Skill thừa / gọi trùng hệt | 0 / 0 | 0 / 0 |

Tám cặp cùng đạt, sáu cặp chỉ bản thử đạt, một cặp chỉ đối chứng đạt. Trên tám cặp cùng đạt, thời gian 208,94 → 132,05 giây, token 426.853 → 110.190, bước 40 → 27. Điểm 14/15 chỉ mô tả phân nhóm đọc dữ liệu và trả JSON. Bốn câu đúng bị sửa sai ở đối chứng so với 0 trong sáu lượt có tự kiểm của bản thử. Sáu lượt vẫn quá ít để kết luận lỗi đã biến mất.

## Hồi quy ngoài nhóm JSON

[Năm việc hằng ngày](daily.jsonl) đều đạt, gồm sửa mã, dạy học, SOC, đối chiếu bằng chứng và xử lý dữ liệu. Tổng 66,55 giây, 76.711 token, 16 bước, 19 lần gọi. Bài sửa mã có hai lần đọc lặp lại sau khi chỉnh sửa. Không có lần đọc trùng nào trước khi thay đổi tệp. Không gọi skill thừa. Đây là kiểm tra một nhánh, không chứng minh cải thiện trên các công việc này.

## Kiểm định trên dsh Web

[Danh sách chọn trước](coverage.json) gồm 10 yêu cầu mà guard xác nhận có thể giới hạn đúng tất cả tệp trên workspace dùng chung. `request_build_history` nằm ngoài phạm vi nhận diện nên giữ ở CLI. Lập danh sách trước khi chạy, không loại lượt trượt sau khi chấm.

| Cùng 10 mã bài, khác đợt chạy | [Guard 10, dữ liệu lịch sử](../sources-20261215/web.jsonl) | [Guard 14, lượt mới](web.jsonl) |
|---|---:|---:|
| Đúng đáp án | 8/10 | 10/10 |
| Đạt toàn bộ | 6/10 | 10/10 |
| Giây / chậm nhất | 140,540 / 30,307 | 155,795 / 28,084 |
| Token | 150.205 | 170.522 |
| Bước / công cụ | 29 / 47 | 34 / 47 |
| Tự kiểm | 0 | 4 |

Đợt mới tốn thêm 15,255 giây và 20.317 token so với lịch sử. Khác cả phiên bản, thời điểm và trạng thái cache, nên đây không phải phép A/B trực tiếp trên Web. Giữ Guard 14 cho phạm vi hẹp đã đo vì ưu tiên độ đúng và tránh gọi công cụ ngoài phạm vi. Không kết luận Web nhanh hơn.

- `request_collector_health` được sửa từ đầu ra sai định dạng thành đối tượng JSON đúng sau một lần kiểm. Không có lệnh công cụ nào trong lần kiểm đó.
- Ba lần kiểm khác giữ nguyên nội dung, tốn 33.087 token. `request_retention` và `request_latency_review` gọi thêm Python một lần mỗi bài. Vì vậy số lần yêu cầu dữ liệu ở thời điểm chốt nháp là bảy, số lần Python nhận dữ liệu trong toàn phiên là chín. Không có phiên nào gọi Python quá một lần.
- Trạng thái tệp đúng cả mười lượt. Không ghi nhận skill, công cụ ngoài danh sách, gọi trùng hoặc tự kiểm làm sai đáp án đúng.
- Kết quả 10/10 trên một vòng không bảo đảm lần sau sẽ đúng toàn bộ. Tập này đều là bài đọc văn bản có giới hạn nguồn và trả JSON. Không phải phép đo khả năng giải mọi loại công việc.

## Tái lập

Cấu hình chạy Web được ghi ở [hướng dẫn harness](../../../harness/README.md). Phiên bản thử chỉ áp dụng khi nhận diện được yêu cầu chỉ sử dụng danh sách tệp và trả JSON. Các nhóm khác giữ nguyên cơ chế trước đó.

Từ gốc repo, kiểm tra thống kê ngoại tuyến mà không cần khóa hoặc server.

```powershell
$root = 'results/published/review-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$root/practice.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --report "$root/archive.jsonl"
python -B -X utf8 -m unittest discover -s benchmarks/agent -p "test_*.py"
node --test benchmarks/agent/test_review.mjs
```

Để chạy mới với cùng model và server, chạy tuần tự từng nhóm. Kết quả mới có thể khác do lấy mẫu. Không thay thế lần đo đầu bằng lượt chạy lại.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm selective-ab --suite requests-test
python -B -X utf8 benchmarks/agent/daily_eval.py --arm selective-ab --suite requests
python -B -X utf8 benchmarks/agent/daily_eval.py --arm selective --suite archive
python -B -X utf8 benchmarks/agent/daily_eval.py --arm selective-ab --suite practice
python -B -X utf8 benchmarks/agent/daily_eval.py --arm selective --suite daily
```

Trên Web dùng `benchmarks/agent/web_eval.py --arm selective --workspace` kèm đường dẫn workspace mặc định, cùng cấu hình tên tệp và môi trường trình duyệt. Không đưa URL đăng nhập vào mã nguồn hay báo cáo.

Bộ báo cáo giờ có `python_sequences` để đếm cả các chuỗi gọi Python với tham số khác nhau. Đây là chỉ số tìm lượt cần xem lại, không tự chấm trượt vì gọi nhiều lần. `review_change` trong các lượt có tự kiểm ghi dạng đầu ra trước và sau, cờ giữ nguyên chuỗi sau khi bỏ khoảng trắng hai đầu và số lần gọi công cụ trong lúc tự kiểm. Với dữ liệu cũ không có trường này, chỉ dùng bản ghi phụ nếu có.
