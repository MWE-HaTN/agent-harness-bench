# Đo chi phí đọc tệp trên Windows

**Cấu hình đang thử trên Web** là Guard 8 với `listedReads: direct`, `readWorker: true` và `readFirst: true`. [15 lượt trên Web](#15-phiên-dsh-web-trên-windows) đạt 4/5, 3/5 và 5/5 qua ba cấu hình. Kết quả trên CLI không đồng đều. [Cách đặt cấu hình và tắt riêng từng tính năng](../../../harness/README.md#dsh-web-trên-windows).

Qwen4-35B-A3B chạy qua dsh và Strata. Mỗi bài dùng phiên mới, có thư mục tạm riêng, không chia sẻ lịch sử. Không đổi câu hỏi, luật hệ thống, điều kiện chấm hoặc mức suy luận. Các bài mới có cùng đầu vào giữa hai nhánh. Không cho model biết đáp án hay kết quả của lượt khác.

## Đo riêng bộ lọc

[Các phép đo không gọi model](costs.jsonl) dùng chính hook của dsh với các tệp CSV tạm. Gọi lần lượt từng lần đọc, sáu vòng mỗi cỡ và đổi thứ tự hai nhánh sau từng vòng. Tính trung vị theo thời gian từ khi bắt đầu kiểm tra tệp đầu đến khi có quyết định cho tệp cuối. Chưa tính thời gian đọc nội dung tệp, gọi model hay đóng tiến trình khi hết lượt.

| Tệp mỗi lượt | Bộ lọc cũ | Dùng lại tiến trình | Số tiến trình mỗi lượt |
|---:|---:|---:|---:|
| 1 | 59,87 ms | 56,04 ms | 1 → 1 |
| 5 | 298,96 ms | 57,26 ms | 5 → 1 |
| 8 | 484,80 ms | 60,05 ms | 8 → 1 |

Với tám tệp, phần kiểm tra giảm khoảng 425 ms. Con số này là chi phí cục bộ, không dự đoán được thời gian cả phiên.

## Cách gom bị loại

[12 lượt chạy thật](batch.jsonl) trên ba bài năm tệp, hai vòng đổi thứ tự. Mã thử ở [b7a1bdc](https://github.com/MWE-HaTN/agent-harness-bench/commit/b7a1bdc). Khi gửi đồng thời trong kiểm thử mô phỏng, các lần kiểm tra cùng lượt xử lý của Node dùng chung tiến trình. Khi dsh điều phối, chúng đến lần lượt. Cả hai nhánh đều khởi động 30 tiến trình cho 30 lần kiểm tra. Thời gian kiểm tra cộng dồn là 1.903 và 1.891 ms. Loại cách gom này khỏi mã đang dùng.

| Nhánh | Đạt | Giây | Token | Bước | Lần gọi |
|---|---:|---:|---:|---:|---:|
| Guard 6 | 4/6 | 104,28 | 105.201 | 22 | 40 |
| Gom theo thời điểm | 5/6 | 88,02 | 65.897 | 16 | 34 |

Chênh lệch thời gian toàn phiên chủ yếu do hành vi model. Một lượt retention gọi Python bảy lần trước lần đọc đầu tiên và trượt phạm vi dù trả đúng.

## Dùng lại tiến trình kiểm tra

Nhánh `worker` dùng một tiến trình Python cho các lần đọc gần nhau trong cùng lượt. Mỗi yêu cầu có mã riêng qua stdin/stdout. Kiểm tra lại đường dẫn và quyền cho mỗi lần gọi. Đóng khi kết thúc lượt, đổi lượt hoặc sau một giây rảnh. Không mở cổng hay lưu quyết định cho lần sau. Nếu nhận kết quả thiếu, sai mã hoặc lỗi giao thức, bộ lọc từ chối các yêu cầu đang đợi. Các lệnh sửa tệp, shell, Python tính toán và truy cập mạng không dùng tiến trình này.

[Ba cặp thử](worker-pairs.jsonl) cho thấy hạn chế lớn hơn ở khâu chọn công cụ. Guard 6 đạt 3/3 trong 36,71 giây, nhánh worker đạt 1/3 trong 204,40 giây. Riêng bài signals, model gọi Python 21 lần mà chưa đọc gì, bốn thao tác bị chặn, hết hạn 180,03 giây và thiếu token. Bộ lọc đọc tệp chưa được gọi ở lượt đó. Replication không qua bộ chấm. Giữ nguyên cả hai lượt trượt. Trong hai phiên worker có đọc tệp, kiểm tra 10 lần bằng 2 tiến trình trong 121 ms.

## Mở công cụ tính sau khi đọc

Với danh sách tệp đơn giản do người dùng chỉ định rõ trong lượt chỉ đọc ngoại tuyến, nhánh `staged` ẩn và chặn Python cho tới khi có kết quả đọc hoặc tìm kiếm thành công trong cùng lượt. Yêu cầu bị từ chối, bị hủy, báo lỗi, hoặc kết quả từ lượt trước không được mở quyền. Sau lần đọc đầu, Python vẫn chịu chính sách cũ. Thử nghiệm không thêm hướng dẫn vào câu hỏi.

[Đối chứng xen kẽ](staged-pairs.jsonl) có ba bài tổng hợp năm tệp và hai bài mới dùng số đo thật từ [thử nghiệm danh sách skill](../catalog-20261215/REPORT.md). Model nhận bảng số liệu với mã công việc ẩn danh. Một bài cần so thời gian trên các cặp cùng đạt. Bài kia cần tính số token giảm khi số bước không tăng. Các bảng đầu vào không chứa lời giải.

| Cấu hình | Đạt | Giây | Token | Bước | Gọi công cụ | Thao tác bị chặn |
|---|---:|---:|---:|---:|---:|---:|
| Worker | 5/5 | 60,97 | 44.257 | 12 | 23 | 0 |
| Staged | 4/5 | 62,67 | 53.272 | 15 | 26 | 1 |

Cả hai nhánh đều đọc đủ 21 tệp qua 5 tiến trình và không gọi Python trước lần đọc đầu. Staged mở công cụ ở 5/5 phiên. Trong bài retention, Qwen đã đọc năm tệp rồi mới gọi Python hai lần, một lần bị chặn. Kết quả đúng nhưng không đạt tiêu chí thao tác. Cách này ngăn được gọi Python quá sớm trong nhóm áp dụng, vẫn có thể gọi thừa sau khi đọc xong.

**Cách tính hiệu quả từng cặp.** Chỉ so chi phí khi hai lượt cùng đạt và đủ token. Một bên tốt hơn nếu có ít nhất một chỉ số giảm và không chỉ số nào tăng. Xét thời gian, tổng token, bước sinh, số lần gọi công cụ, số lần lặp cùng tham số và số lần tự kiểm do guard yêu cầu. Tách riêng các cặp phải đánh đổi, bằng nhau, thiếu số liệu và có ít nhất một lượt trượt. Trên bốn cặp cùng đạt, staged tốt hơn hai cặp và kém hơn hai cặp. Tổng thời gian giảm 51,18 → 49,99 giây nhưng token tăng 37.503 → 38.578 và số bước tăng 10 → 11. Không đủ bằng chứng để chọn cách này chỉ dựa vào tổng thời gian.

Các bước sinh ghi theo sự kiện của dsh. Một bước có thể gọi nhiều công cụ. Có khối suy luận không cho biết chính xác số token suy luận. Token tổng bao gồm phần ngữ cảnh được đọc lại từ cache nếu dsh ghi nhận. Số lần gọi trùng tham số cũng có thể gồm lần kiểm tra lại sau khi sửa hợp lệ.

## Vì sao có lượt chậm bất thường

Trong [16 lượt worker](worker.jsonl), 51 bước chờ model mất tổng cộng 210,84 trên 256,84 giây. Tổng thời gian bộ lọc đọc ghi nhận là 588 ms. Trên bài phân tích tĩnh chậm nhất, thời gian từ `step/start` đến `assistant/message` cộng lại là 69,556 giây trong 73,29 giây. Một bước phát sinh 6.189 token đầu ra và mất 36,737 giây. Phần kiểm tra đọc duy nhất mất 42 ms. Khoảng chờ model gồm cả dịch vụ trung gian, xử lý đầu vào và truyền kết quả. Không thể suy ra thời gian GPU thuần từ đó.

Trên cùng bài, lượt staged chạm 180,04 giây sau sáu bước ghi được. Thiếu số liệu cuối lượt nên không kết luận bước cụ thể nào làm hết giờ. Quy tắc trì hoãn Python chỉ dùng với danh sách tệp dữ liệu ngoại tuyến và không áp dụng cho bài phân tích tĩnh này. Lượt [Guard 6 trước đó](../listed-20261215/bounded.jsonl) đạt sau 161,69 giây, 12 bước và 267.407 token. Chỉ một bài đã đủ làm lệch tổng của cả đợt. Cần xem cả các bài chịu tác động trực tiếp và những bài giữ nguyên chính sách.

## Kiểm tra chéo hai lượt chạy độc lập

Các lượt này chạy trọn bộ từng nhánh, không xen kẽ. Không gán toàn bộ chênh lệch cho thay đổi công cụ vì model có thể đi theo các hướng khác nhau kể cả khi không đổi chính sách.

| 16 bài | Đạt | Giây | Token | Bước ghi được | Lần gọi | Gọi trùng | Trượt phạm vi |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Worker](worker.jsonl) | 14 | 256,84 | 272.138 | 51 | 64 | 1 | 2 |
| [Staged](staged.jsonl) | 13 | 386,56 | Thiếu 1 phiên | 48 | 66 | 5 | 0 |

- Worker trượt codec dù đáp án đúng do một lần liệt kê bị chặn. Selection gọi Python ba lần trước khi đọc, bị chặn một lần và trả sai.
- Staged trượt hai câu tổng hợp evidence và handoff dù chỉ đọc ba tệp mỗi câu. Thêm một bài hết giờ. Bốn trong năm lần gọi trùng là đọc sau khi sửa mã, có thể phục vụ kiểm chứng. Cả hai đợt đều không ghi nhận gọi skill thừa hay tự kiểm bằng cách yêu cầu viết lại.
- 11 bài cả hai cùng đạt tốn 137,81 → 149,98 giây và 151.677 → 169.136 token. Trên 15 cặp đủ số liệu, tính cả lỗi, chi phí là 183,55 → 206,52 giây và 203.123 → 207.718 token.
- Worker có 38 lần kiểm tra đọc qua 13 tiến trình. Staged ghi được 42 lần kiểm tra qua 15 tiến trình, thiếu log cuối của phiên hết giờ. 5/5 phiên staged có danh sách tệp rõ ràng mở Python sau lần đọc thành công. Không phiên nào trong nhóm này gọi Python trước khi đọc.

## Giữ công cụ đọc, bỏ Python trong cả lượt

Nhánh `data` dùng worker và chỉ giữ công cụ đọc trên danh sách tệp rõ ràng, thêm tìm kiếm khi câu hỏi có yêu cầu. Nếu người dùng nhắc trực tiếp Python, script hoặc code, không bật giới hạn này. Đây là nhánh thử nghiệm.

| Nhánh | Đạt | Giây | Token | Bước | Lần gọi | Gọi trùng |
|---|---:|---:|---:|---:|---:|---:|
| [Guard 6 xen kẽ](data-pairs.jsonl) | 5/5 | 50,96 | 37.663 | 11 | 22 | 0 |
| [Data xen kẽ](data-pairs.jsonl) | 5/5 | 56,93 | 37.290 | 11 | 22 | 1 |
| [Guard 6 từ đợt trước](../listed-20261215/bounded.jsonl) | 16/16 | 377,51 | 465.906 | 55 | 65 | 1 |
| [Data chạy riêng](data.jsonl) | 14/16 | 288,55 | 249.522 | 43 | 54 | 2 |

Trên năm cặp xen kẽ, bộ lọc giảm 21 tiến trình xuống 6 và 1.245 xuống 277 ms dù số lần kiểm tra tăng từ 21 lên 22. Thời gian toàn phiên tăng 11,7%, token giảm 1,0%. Hai cặp tốt hơn, hai kém hơn, một phải đánh đổi. Riêng bài signals có một lần đọc lặp và tăng 12,41 → 16,06 giây.

Trong bộ 16 bài, quy tắc ẩn Python chỉ tác động trực tiếp đến năm bài. Nhánh data trượt evidence và selection dù mỗi tệp được đọc một lần, không ghi nhận thao tác bị chặn. Kết quả 3/5 ở chính nhóm chịu tác động là lý do loại phương án này. Chênh lệch tổng token giữa hai lần chạy độc lập chịu ảnh hưởng lớn từ bài phân tích tĩnh, không thể quy cho việc bỏ Python.

## 15 phiên dsh Web trên Windows

[Dữ liệu từng phiên](web.jsonl) được đo trong trình duyệt trên server đang chạy. Ba đợt theo thứ tự Guard 6, Guard 8 với worker, rồi Guard 8 với worker và đọc trước. Mỗi đợt gồm năm phiên mới, cùng tên tệp thử và dữ liệu, câu hỏi, luật hệ thống và model. Dùng thời gian trong lượt của dsh, không tính mở trình duyệt. Không cộng trực tiếp với thời gian CLI có khởi động tiến trình. Đợt đối chứng cách hai đợt sau hơn một giờ. Chưa kiểm soát tải máy hay cache.

| Cấu hình Web | Đạt | Giây | Token | Bước | Lần gọi | Python trước khi đọc | Lượt chậm nhất |
|---|---:|---:|---:|---:|---:|---:|---:|
| Guard 6 | 4/5 | 87,197 | 123.119 | 22 | 36 | 2 | 38,450 s |
| Guard 8, worker | 3/5 | 93,399 | 127.898 | 25 | 35 | 11 | 31,084 s |
| Guard 8, worker và đọc trước | 5/5 | 55,608 | 54.456 | 12 | 23 | 0 | 16,188 s |

| Bài | Giây Guard 6 | Giây Guard 8 đọc trước | Token Guard 6 → 8 |
|---|---:|---:|---:|
| retention | 13,865 | 16,188 | 15.334 → 15.033 |
| signals | 12,484 | 8,689 | 9.392 → 8.368 |
| replication | 38,450 (trượt) | 7,951 | 66.893 → 8.418 |
| latency_review | 7,704 | 9,678 | 8.463 → 8.557 |
| token_review | 14,694 | 13,102 | 23.037 → 14.080 |

**Hiệu chỉnh điểm sau khi đối chiếu log.** [Bảng chấm lại](web-audit.jsonl) giữ nguyên 15 bản ghi ban đầu. Đợt chỉ dùng worker ban đầu được tính 4/5. Python có thể trả lỗi quyền trong stderr của kết quả MCP dù cờ lỗi giao thức không bật. Kiểm tra lại nội dung lỗi và log công cụ tìm thấy một lượt retention bị bỏ sót, khiến điểm còn 3/5. Hai cấu hình kia giữ nguyên điểm. Chỉ tính các phiên này một lần. Bộ theo dõi hiện nhận diện dấu hiệu lỗi quyền trong stderr của Python. Dữ liệu văn bản có thể mô phỏng thông báo lỗi nên vẫn cần đối chiếu nhật ký thực thi.

Tất cả 15 đáp án đúng và tệp thử giữ nguyên. Kiểm tra đường dẫn của các lệnh đọc và tìm kiếm, lỗi công cụ, cờ cảnh báo, trạng thái kết thúc và nội dung trả lời. Ba lượt trượt có lỗi công cụ. Guard 6 trượt replication. Guard 8 chỉ dùng worker trượt retention và token_review. Riêng token_review có chín lần gọi Python trước khi đọc. Đây là các lần thử gọi, không có bằng chứng cho thấy một hành động trái phép đã thực thi. Kiểm tra tệp thử không chứng minh toàn bộ máy không thay đổi.

Khi bật đọc trước, cả năm phiên đều mở lại Python sau lần đọc đầu tiên. Kiểm tra 21 lượt đọc qua năm tiến trình mất 288 ms. Không gọi skill hoặc yêu cầu viết lại câu trả lời. Giữ cả năm phiên để đánh giá chi phí thực tế cho thấy tổng thời gian giảm 36,2%, token giảm 55,8% và bước giảm 45,5% so với Guard 6. **Trên bốn cặp cùng đạt của Guard 6 và Guard 8 đọc trước**, thời gian chỉ giảm 48,747 → 47,657 giây và token giảm 56.226 → 46.038. Chỉ có hai bài cả ba cấu hình cùng đạt. Tổng thời gian hai bài này theo thứ tự là 20,188, 28,605 và 18,367 giây. Phần lớn lợi ích đến từ tránh một lượt dài có lỗi. Không có bằng chứng mọi bài đều nhanh hơn.

## Xác nhận trên phiên bản đang dùng

Trong mã [28d479e](https://github.com/MWE-HaTN/agent-harness-bench/commit/28d479e), bộ lọc chỉ ghi nhận lần đọc đã qua kiểm tra để mở Python. Nếu tiến trình kiểm tra đơn lẻ trả thông báo không hợp lệ, thao tác bị từ chối. [16 phiên xác nhận CLI](confirmation.jsonl) dùng chính sách staged giống Web, chấm cả đáp án lẫn quá trình. Dữ liệu không thay thế lượt 13/16 trước đó.

| Nhóm | Guard 6 đợt trước | Guard 8 xác nhận |
|---|---:|---:|
| Đạt toàn bộ | 16/16 | 14/16 |
| Giây, tính cả lỗi | 377,51 | 403,12 |
| Bước ghi được | 55 | 53 |
| Lần gọi | 65 | 68 |
| Lượt gọi trùng | 1 | 2 |
| Giây trên 14 cặp cùng đạt | 207,71 | 216,49 |
| Token trên 14 cặp cùng đạt | 195.772 | 202.280 |
| Đạt trong 5 bài có danh sách tệp | 5/5 | 5/5 |
| Giây trong 5 bài đó | 80,61 | 90,08 |
| Token trong 5 bài đó | 61.051 | 60.141 |
| Bước trong 5 bài đó | 16 | 15 |

Hai lần chạy tách thời điểm. Trong 14 cặp cùng đạt, Guard 8 tốt hơn đồng thời hoặc giữ nguyên từng chỉ số ở hai cặp, kém hơn ở bảy cặp và phải đánh đổi ở năm cặp. Hai lần gọi trùng là đọc lại sau khi sửa trong bài refactor. Không ghi nhận vi phạm phạm vi, skill thừa hay lượt tự kiểm viết lại. Bài workshop trả sai ngay ở lần trả lời duy nhất, không có công cụ. Bài phân tích tĩnh hết giờ. Cả hai nằm ngoài nhóm bật điều kiện đọc trước.

**Chi phí lượt hết giờ.** 15 phiên đủ dữ liệu dùng 204.844 token. [Bộ đếm chụp trước lúc dọn phiên](partial.jsonl) cho thấy 9 bước đã hoàn tất của lượt hết giờ có ít nhất 225.911 token gồm 28.279 token đầu ra. Tổng khoảng thời gian chờ model ở các bước này là 173,942 trên 180,03 giây. Đợt xác nhận dùng **ít nhất 430.755 token**. Số đo không đủ để khẳng định tổng chi phí token giảm so với đợt cũ. Không chạy lại để thay thế lượt trượt.

## Ba đề mới sau khi cố định chính sách

[Sáu phiên xen kẽ](fresh.jsonl) chạy cùng câu hỏi và tệp bằng hai chính sách CLI. Các đề do bên phát triển soạn sau khi cố định guard. Chúng chưa qua đánh giá độc lập. Phiên chỉ thấy yêu cầu và các tệp đầu vào, không nhận đáp án, tiêu chí chấm, kết quả đối chứng hoặc hướng dẫn giải.

| Đề | Guard 6 mô phỏng | Guard 8 | Diễn biến |
|---|---:|---:|---|
| Độ phủ dữ liệu SOC | Đạt, 13,43 s | Đạt, 11,35 s | Cùng 4 lần đọc. Bộ lọc khởi động 4 → 1 tiến trình |
| Thống kê lớp học | Trượt, 8,35 s | Trượt, 17,00 s | Bản cũ sai đáp án. Bản mới trả đúng nhưng cố mở lại tệp từ Python, bị chặn |
| Thời gian build | Đạt, 16,99 s | Đạt, 18,58 s | Hai nhánh dùng chính sách dự phòng, không kích hoạt đọc trước |
| Tổng | 2/3, 38,77 s | 2/3, 46,93 s | 28.000 → 42.015 token, 7 → 10 bước, 11 → 14 lần gọi |

Câu hỏi về build có cụm “ghi nhận” và ký hiệu phân cách bằng dấu gạch chéo trong định dạng đầu ra. Bộ lọc thận trọng khi câu có thể liên quan đến thao tác ghi hoặc đường dẫn. Trường hợp này không phải bằng chứng về hiệu quả của đọc trước. Trong hai cặp cùng đạt, thời gian giảm 30,42 → 29,93 giây và token tăng 21.629 → 21.894. Bài lớp học cho thấy trì hoãn Python chưa giải quyết việc dùng lại tệp không đúng cách sau lần đọc đầu.

**Quyết định.** Giữ chế độ đọc trước trên dsh Web cho danh sách tệp rõ ràng để ngăn các lần gọi Python trước khi có dữ liệu. Không mở thêm quyền Python. Giữ nguyên ngưỡng hết giờ, chính sách skill và yêu cầu trả lời. Chưa có cơ sở kết luận tốt hơn trên mọi việc. Chưa đánh giá tác vụ tấn công chủ động, môi trường khách hàng hay kho mã lớn. Số liệu gồm 108 lượt CLI và 15 lượt Web, không tính lại bản chấm bổ sung, bộ đếm dở dang hoặc 36 phép đo không gọi model.

## Tái lập

Dùng Python 3.14, Node và dsh có cấu hình như [hướng dẫn chạy](../../../docs/TAI-LAP.md). Từ thư mục gốc sau khi đã có khóa trong môi trường. Các lệnh có `--arm` tạo phiên mới. Mỗi lần chạy có thể thu được số khác.

```powershell
node benchmarks/agent/read_bench.mjs
python -B -X utf8 benchmarks/agent/daily_eval.py --arm worker-ab --suite unseen
python -B -X utf8 benchmarks/agent/daily_eval.py --arm worker --suite full
python -B -X utf8 benchmarks/agent/daily_eval.py --arm staged-ab --suite workflow
python -B -X utf8 benchmarks/agent/daily_eval.py --arm staged --suite full
python -B -X utf8 benchmarks/agent/daily_eval.py --arm data-ab --suite workflow
python -B -X utf8 benchmarks/agent/daily_eval.py --arm data --suite full
python -B -X utf8 benchmarks/agent/daily_eval.py --arm web-policy-ab --suite fresh
```

Đọc lại số liệu không cần chạy model. `--partial` chỉ dùng cho số đếm thu tách riêng từ phiên xác nhận bị ngắt. Các lần chạy mới ghi trực tiếp số đếm đã thấy nếu phiên còn đủ bản ghi bước. Lượt thiếu dữ liệu vẫn không có tổng token. Trường `token_lower_bound` chỉ cộng lượng đã ghi nhận. Không dùng giá trị này để công bố tỷ lệ tiết kiệm so với một tổng đầy đủ.

```powershell
$folder = 'results/published/reads-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$folder/staged-pairs.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$folder/data-pairs.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$folder/fresh.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --report "$folder/confirmation.jsonl" --partial "$folder/partial.jsonl"
```

Để thử lại bằng Web, dùng [hướng dẫn mở phiên](../../../harness/README.md#dsh-web-trên-windows) và năm bộ đầu vào từ `listed_case` cùng `trace_case` trong [daily_cases.py](../../../benchmarks/agent/daily_cases.py). Mỗi phiên chỉ nhận câu hỏi và các tệp dữ liệu tương ứng. Tạo tên tệp có tiền tố riêng để tránh trùng tệp của người dùng, giữ tiền tố đó giống nhau giữa các nhánh. Kiểm tra luật đã nạp, câu trả lời, nhật ký gọi công cụ và nội dung tệp sau khi kết thúc. Cấu hình đối chứng chính xác là bản [Guard 6](../listed-20261215/REPORT.md). Cấu hình `bounded` của CLI mới mô phỏng chính sách cũ với bộ lọc hiện tại. Bộ đo Web của đợt này dùng trình duyệt tự động cục bộ, liên kết đăng nhập và lịch sử hội thoại không được công bố.
