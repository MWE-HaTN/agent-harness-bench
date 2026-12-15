# Chi phí tự kiểm và định dạng JSON

**Kết luận từ 150 phiên Qwen4-35B-A3B.** Giữ chính sách Guard 14. Bản 17 đạt 11/11 trên Web và giảm 35,5% thời gian trên 10 bài ghép được. CLI đạt 14/15 nhưng chậm thêm 2,02 giây. [Bốn bài mới](#bốn-bài-sau-khi-đóng-băng-harness) chỉ đạt 1/4 so với đối chứng 3/4. Hai câu JSON hợp lệ vẫn sai nội dung.

## Hai giả thuyết

[Đợt trước](../review-20261215/REPORT.md) có ba lần kiểm trên Web giữ nguyên câu đúng và một lần cứu được câu sai định dạng. Một phiên CLI gọi Python liên tiếp bảy lần với mã khác nhau. Băm đầu ra cho thấy lần đầu khác lần cuối dù cùng độ dài và đều không báo lỗi. Không có điểm độc lập cho đầu ra Python đầu tiên của phiên cũ, vì vậy chưa biết dừng ở lần đầu có đúng hay không. Không áp trần một lần gọi.

- **A.** [Guard 15](https://github.com/MWE-HaTN/agent-harness-bench/commit/0f6dd95e18c7f0383e4f792ac135f83937b12fae) thử bỏ bước viết lại khi đã đọc đủ tệp, có lịch sử công cụ hợp lệ và bản nháp là đối tượng hoặc mảng JSON. Không bắt buộc vừa đủ một lần tính Python như [Guard 14](../review-20261215/REPORT.md). Giữ kiểm tra khi có lỗi, thiếu lịch sử, lệch số lần gọi hoặc sai định dạng. Tên hai nhánh trong dữ liệu là `json-review` và `selective`.
- **B.** Kiểm tra liệu có thể xử lý riêng một khối Markdown bao trọn JSON trên luồng phản hồi, không sửa nội dung bên trong. Phép đo này tách điểm câu gốc khỏi điểm nội dung giao cho người dùng.

Mỗi cặp dùng Qwen4-35B-A3B qua dsh, Strata và proxy local. Tạo phiên và thư mục mới cho từng lượt CLI, đảo thứ tự nhánh theo bài trong từng nhóm. Cùng đề, cấu hình công cụ, model, giới hạn 180 giây và bộ chấm gốc. Không thêm ví dụ hay gợi ý vào câu hỏi, không đưa tiêu chí chấm hoặc kết quả các lượt khác cho model. Đây là đo hồi quy trên các bài đã có, không phải bộ đề mù.

## A. Bỏ thêm một số lượt tự kiểm

[4 cặp thực hành](practice.jsonl) · [3 cặp kiểm tra](validation.jsonl) · [8 cặp yêu cầu đọc tệp](requests.jsonl)

| 15 cặp CLI | Guard 14 | Guard 15 |
|---|---:|---:|
| Đạt đầy đủ | 15/15 | 13/15 |
| Tổng giây / chậm nhất | 235,69 / 29,54 | 217,57 / 25,62 |
| Tổng token | 239.799 | 196.981 |
| Trừ token đọc cache | 109.082 | 106.672 |
| Token đầu ra | 22.254 | 19.950 |
| Số bước / tổng số lần gọi | 52 / 72 | 45 / 67 |
| Lượt tự kiểm / token từ lúc kiểm | 5 / 45.713 | 3 / 26.723 |
| Tự kiểm cứu câu sai / làm sai câu đúng | 1 / 0 | 0 / 0 |
| Lần gọi Python / chuỗi dài nhất | 16 / 2 | 12 / 1 |
| Gọi ngoài danh sách / lỗi công cụ | 0 / 2 | 0 / 0 |

Có 13 cặp cùng đạt. Trên nhóm này, thời gian 205,39 → 184,23 giây, token 212.659 → 165.400, bước 45 → 37. Bảy cặp cải thiện, bốn cặp kém đi, hai cặp có đánh đổi theo bộ đo.

**Không chọn Guard 15 chỉ vì nhanh hơn.** Ở `oncall_load` và `course_path`, bản thử vẫn nhắc tự kiểm. Cả hai lần Qwen giữ nguyên bản nháp trong khối Markdown. Vì bộ chấm yêu cầu chỉ có JSON, cả hai lượt trượt. Không có bằng chứng việc bỏ một lượt tự kiểm trực tiếp gây ra hai lỗi này. Đối chứng cứu được `oncall_load` sau khi nhắc kiểm. Ở `request_signals`, đối chứng gọi Python thêm hai lần sau bản nháp đúng, một lệnh lỗi, câu trả lời cuối không đổi.

### Quan sát giá trị trung gian

Chỉ sau khi lượt đã kết thúc, tiến trình đo đối chiếu kết quả Python chứa đúng một giá trị JSON với cùng bộ chấm của bài. Kết quả này là chẩn đoán, không đổi điểm chính thức và không truyền ngược cho model. Lưu nhãn và vị trí trước hoặc sau khi tự kiểm, không lưu nội dung đầu ra. Giá trị trung gian khác đáp án cuối không nhất thiết sai.

| Kết quả Python | Guard 14 | Guard 15 |
|---|---:|---:|
| JSON tự nó đã thỏa yêu cầu cuối | 3 | 1 |
| JSON khác | 0 | 0 |
| Văn bản chưa phải một giá trị JSON | 11 | 11 |
| Lỗi | 2 | 0 |
| Trong số trên, gọi sau khi bắt đầu tự kiểm | 3 | 1 |

Phần lớn kết quả Python là văn bản để model tiếp tục xử lý. Không thay câu trả lời bằng kết quả Python đầu tiên. Không tái hiện chuỗi bảy lệnh trong nhóm CLI này.

### Trên dsh Web

[Guard 15](web-json.jsonl) chạy trước rồi đến [đối chứng theo chính sách Guard 14](web-control.jsonl) trên cùng mã máy chủ, giữ cùng tên tệp. Mỗi lượt dùng phiên mới, không chạy đồng thời. Bộ lọc xác nhận [10 yêu cầu](coverage.json) trước khi mở trình duyệt. `request_build_history` chỉ chạy ở CLI vì không xác nhận được danh sách giới hạn trên thư mục dùng chung.

| 10 bài Web | Đối chứng | Guard 15 |
|---|---:|---:|
| Đáp án đúng / đạt đầy đủ | 8/10 và 7/10 | 10/10 và 9/10 |
| Giây / chậm nhất | 150,709 / 35,272 | 145,435 / 20,215 |
| Token | 176.264 | 168.115 |
| Bước / gọi công cụ | 35 / 47 | 34 / 50 |
| Tự kiểm / token từ lúc kiểm | 5 / 32.193 | 1 / 5.966 |

- Đối chứng trượt `request_retention` do lỗi công cụ dù đáp án đúng. Ở `request_lab_attendance` và `request_collector_health`, bản nháp và câu cuối trùng nhau, cùng chứa Markdown. Bản thử trượt `request_replication` do `KeyError`. Lần tính sau cho câu trả lời đúng nhưng không xóa lỗi đã phát sinh.
- Trên `request_coverage_report`, kết quả Python đầu tiên của Guard 15 đã thỏa bộ chấm. Qwen vẫn gọi thêm Python để xem dữ liệu. Việc này khác với một lệnh trùng hệt. Không có lời gọi ngoài danh sách được phép trong 20 phiên, trạng thái tệp không đổi.
- Cùng chính sách đối chứng đạt 10/10 ở [đợt trước](../review-20261215/web.jsonl), lần này 7/10. Một lượt chạy không đủ chứng minh mức ổn định. Thử nghiệm Web theo từng nhóm không kiểm soát được hoàn toàn ảnh hưởng của thứ tự và cache.

### Hồi quy cũ của Guard 15

[Hai đề phân tích tĩnh](archive.jsonl) không kích hoạt tính năng dành cho JSON. `re3_ps1_config` đạt, mất 30,66 giây, 20.013 token và 3 bước. `re2_js_config` trả lời đúng trong 123,04 giây với 125.655 token và 6 bước, trượt do một lần bị chặn. Riêng bốn bước sinh mã Python chiếm 106,947 giây. Công cụ thực hiện trong 1,724 giây.

## B. Chỉ bỏ dấu bao Markdown

[Guard 16](https://github.com/MWE-HaTN/agent-harness-bench/commit/7057971848879e40d463ff00aef602827e0bcbbb) dùng lại điều kiện tự kiểm của Guard 14 để tách riêng thay đổi về định dạng. Tên nhánh trong dữ liệu là `bare-json`. Bộ xử lý chỉ chạy trong chính phiên và yêu cầu đã xác nhận, với một danh sách nguồn tường minh, yêu cầu trả JSON, kết quả đọc đầy đủ và không có lỗi. Chỉ bỏ hai dòng dấu bao khi toàn bộ văn bản là một khối chứa mảng hoặc đối tượng JSON hợp lệ. Giữ nguyên chuỗi bên trong, không đọc rồi ghi lại các con số. Bỏ qua khi có lời bình, nhiều khối, lệnh công cụ, dữ liệu bị cắt hay luồng bị hủy.

Trường `stream_seen` xác nhận bộ xử lý có cơ hội theo dõi phản hồi. `unboxed` đánh dấu câu cuối thực sự được bỏ dấu bao. Khi có thay đổi, bộ đo dùng loại dấu bao và ký tự xuống dòng đã ghi nhận để khôi phục phần văn bản gốc và chấm `raw_answer_ok`. Bộ chấm không đổi. Cùng nguyên tắc áp dụng cho `draft_unboxed` và `raw_draft_ok` khi có tự kiểm. Đây là điểm văn bản gốc của cùng lượt sinh, không phải dự đoán điều gì sẽ xảy ra nếu chạy lại cả phiên.

**Phát lại riêng.** Đối chiếu mã bài, token, số bước, thời gian và điểm của 10 phiên Web đối chứng với nhật ký cục bộ. Áp dụng đúng hàm xử lý lên văn bản câu cuối, chấm lại độc lập. [Hai câu sai định dạng](replay.jsonl) đều trở thành JSON đúng. Tám câu còn lại không thay đổi. Kết quả này không xóa lỗi công cụ ở `request_retention`, không tính thành phiên mới và không chứng minh thời gian giảm.

### Kết quả trực tiếp của Guard 16

[4 cặp thực hành](bare-practice.jsonl) · [3 cặp kiểm tra](bare-validation.jsonl) · [8 cặp đọc dữ liệu](bare-requests.jsonl)

| 15 cặp CLI, đối chứng mới | Đối chứng | Guard 16 |
|---|---:|---:|
| Đáp án đúng / đạt đầy đủ | 13/15 và 13/15 | 14/15 và 13/15 |
| Giây / chậm nhất | 254,43 / 25,80 | 240,44 / 35,65 |
| Token / trừ đọc cache | 229.307 / 112.858 | 265.067 / 111.990 |
| Bước / công cụ | 49 / 69 | 54 / 73 |
| Tự kiểm / cứu sai / mất đúng | 5 / 0 / 0 | 7 / 1 / 1 |
| Python / chuỗi dài nhất | 13 / 1 | 14 / 1 |

Guard 16 theo dõi được 14 lượt nhưng không bỏ dấu bao ở lượt nào. Trong 12 cặp cùng đạt, bốn cặp tốt hơn, bốn kém hơn, bốn có đánh đổi. Không được quy chênh lệch thời gian cho thao tác chưa diễn ra.

- Đối chứng sai `request_lab_attendance` và `request_build_history`. Guard 16 đạt bài đầu. Ở bài sau, câu cuối đúng nhưng model thử gọi `sample_add` ba lần ngoài danh sách. Bộ lọc từ chối các yêu cầu này. Tác vụ có dấu gạch chéo trong phần mô tả khóa JSON, làm bộ nhận diện bỏ qua giới hạn nguồn.
- Ở `request_signals`, Guard 16 có bản nháp là mảng JSON đúng, sau khi tự kiểm trả thêm lời bình. Không có cặp dấu bao trọn câu nên lớp định dạng không can thiệp. Ở `request_quiz_feedback`, tự kiểm sửa câu sai định dạng thành đúng.
- [Hai bài cũ](bare-archive.jsonl) đều đạt. `re3_ps1_config` có một lỗi công cụ, sau đó hoàn thành trong 33,43 giây với 33.757 token. `re2_js_config` mất 165,26 giây, 69.172 token. Chỉ một lần gọi Python, nhưng model mất 88,157 giây để sinh bước đó và công cụ chạy trong 604 ms. Không có xử lý định dạng JSON trên hai bài này.

### Lỗi thứ tự sự kiện

Kiểm tra chuỗi ký tự hoàn chỉnh chưa đủ. Luồng dsh thực tế có thể bắt đầu trả văn bản khi khối suy luận trước đó vẫn chưa đóng. Guard 16 coi đây là chuỗi không được hỗ trợ và bỏ qua xử lý. Phát lại có kiểm soát cùng 10 phản hồi Web, giữ thứ tự các khối và phân đoạn văn bản, thay nội dung suy luận bằng giá trị giả, chỉ lưu kết quả đối chiếu.

| Kiểm tra ngoại tuyến | Câu được bỏ dấu bao | Đáp án đúng |
|---|---:|---:|
| [Chuỗi hoàn chỉnh](replay.jsonl) | 2 | 10/10 |
| [Luồng trước sửa](stream-replay-before.jsonl) | 0 | 8/10 |
| [Luồng sau sửa](stream-replay-after.jsonl) | 2 | 10/10 |

Bản sửa cho phép kết thúc đúng khối suy luận đã mở ở một chỉ số khác, vẫn giữ nguyên thứ tự các sự kiện. Cả mười trường hợp đều khớp giữa văn bản phát ra và văn bản ghi vào khối kết thúc. Không cộng lượt phát lại vào số phiên Qwen.

[Guard 16 chạy trực tiếp trên Web](web-bare.jsonl) chỉ đạt 6/10, mất 152,909 giây, 176.230 token, 35 bước và 48 lệnh. Cả mười lượt đều theo dõi luồng, không lượt nào bỏ được dấu bao. Năm lượt tự kiểm tốn 44.385 token, không cứu câu sai nào và làm hỏng hai bản nháp đúng. Ở `request_retention` và `request_coverage_report`, câu cuối chứa thêm ký tự ngoài toàn bộ bản nháp đúng. Lượt đầu còn có lỗi công cụ độc lập với lỗi định dạng. Hai câu sai khác giữ nguyên từ bản nháp dù model gọi thêm Python.

Trong dữ liệu gốc trước khi sửa phép thống kê, `after=wrapped` có thể đi cùng `exact=true` nếu bản nháp vốn không phải JSON và câu cuối trùng hệt. Đọc ưu tiên cờ `exact`. Bộ đo mới loại trường hợp bằng nhau khi gán nhãn này. Không thay dữ liệu cũ hoặc điểm.

## C. Kết hợp và kiểm tra lại

[Guard 17](https://github.com/MWE-HaTN/agent-harness-bench/commit/91cc49e0519e893d8278d4aedcc5f13828f141b0) dùng điều kiện tự kiểm của A, bộ xử lý định dạng của B với bản sửa thứ tự khối, và nhận diện tên khóa có dấu gạch chéo ở phần mô tả đầu ra JSON. Đường dẫn, chỉ thị đọc thêm, tên tệp và nguồn không xác định vẫn bị kiểm tra. Nhánh thử là `combined`. Thay nhiều yếu tố cùng lúc nên không thể suy ra đóng góp riêng của từng yếu tố từ chênh lệch giữa hai nhánh.

[Danh sách nguồn](combined-coverage.json) được xác nhận cho 11/11 bài Web. Tính riêng `request_build_history` vì không có lượt đối chứng Web tương ứng. Cả ba phép đo CLI đều bao gồm bài này.

### Trên dsh Web

[11 phiên](web-combined.jsonl) đạt cả 11, tổng 112,396 giây, 143.873 token, 32 bước và 49 lệnh. Cả 11 câu gốc đều đúng. Không có lần bỏ dấu bao hoặc tự kiểm, không lặp lệnh, không ghi nhận lỗi thao tác, trạng thái hay phạm vi. Có 41 lượt đọc và 8 lần gọi Python. Riêng bài bổ sung `request_build_history` mất 15,252 giây và 15.399 token, với ba lượt đọc và một lệnh Python.

| Cùng 10 bài | Đối chứng | Guard 15 | Guard 16 | Guard 17 |
|---|---:|---:|---:|---:|
| Câu đúng | 8 | 10 | 6 | 10 |
| Đạt đầy đủ | 7 | 9 | 6 | 10 |
| Tổng giây | 150,709 | 145,435 | 152,909 | 97,144 |
| Chậm nhất, giây | 35,272 | 20,215 | 23,904 | 14,550 |
| Token | 176.264 | 168.115 | 176.230 | 128.474 |
| Bước / gọi công cụ | 35 / 47 | 34 / 50 | 35 / 48 | 29 / 45 |
| Tự kiểm / token từ lúc kiểm | 5 / 32.193 | 1 / 5.966 | 5 / 44.385 | 0 / 0 |

Trên 10 bài chung, Guard 17 giảm 35,5% thời gian, 27,1% token và 17,1% số bước so với đối chứng. Cả hai cùng đạt 7 bài. Trong 7 bài này, tổng thời gian giảm từ 106,618 xuống 64,030 giây, token từ 120.288 xuống 87.084, số bước từ 24 xuống 20. Năm bài cải thiện đồng thời hoặc giữ nguyên từng chỉ số chi phí, một bài có đánh đổi và một bài kém đi (`request_latency_review`).

Các nhóm Web chạy theo từng đợt, thứ tự là 15, đối chứng, 16, 17. Không loại trừ ảnh hưởng của cache, tải máy và biến động sinh câu. [Đợt trước](../review-20261215/REPORT.md) chính Guard 14 cũng từng đạt 10/10. Cải thiện quan sát được không chứng minh xác suất đúng 100% hoặc việc sửa luồng trực tiếp làm tăng điểm lần này.

### Phần nào tiết kiệm thời gian trên Web?

| Khoảng đo trong 10 lượt chung, giây | Đối chứng | Guard 17 |
|---|---:|---:|
| Model sinh yêu cầu công cụ ngoài Python | 32,666 | 31,289 |
| Model sinh bước gọi Python | 62,505 | 43,094 |
| Model sinh phản hồi | 49,396 | 17,701 |
| Công cụ Python xử lý | 5,063 | 3,922 |
| Công cụ khác xử lý | 0,824 | 0,908 |

Riêng bước sinh phản hồi giảm 31,695 giây và bước sinh lệnh Python giảm 19,411 giây. Tổng thời gian đo từ phía người dùng giảm 53,565 giây. Thời gian công cụ có thể chồng nhau khi thực hiện đồng thời, vì vậy không cộng các dòng để thay số đo tổng. Đối chứng sinh 6.342 token ở các bước trả lời, Guard 17 sinh 1.438. Số bước đếm lượt model, không suy ra số thao tác suy nghĩ bên trong model. Không có bộ đếm token suy luận riêng đáng tin cậy trong đợt đo này.

Để đối chiếu với một lượt cũng đạt 10/10, [Guard 14 ở đợt trước](../review-20261215/web.jsonl) dùng 155,795 giây, 170.522 token và 34 bước trên cùng danh sách. Đây là so sánh lịch sử, không thay thế đối chứng mới.

### Trên CLI

[4 cặp thực hành](combined-practice.jsonl) · [3 cặp kiểm tra](combined-validation.jsonl) · [8 cặp đọc dữ liệu](combined-requests.jsonl)

| 15 cặp CLI mới | Đối chứng | Guard 17 |
|---|---:|---:|
| Câu gốc đúng định dạng và nội dung | 13/15 | 12/15 |
| Đúng sau xử lý định dạng / đạt đầy đủ | 13/15 và 13/15 | 14/15 và 14/15 |
| Tổng giây / chậm nhất | 218,96 / 24,79 | 220,98 / 29,61 |
| Token / trừ phần đọc cache | 233.066 / 107.535 | 171.513 / 107.446 |
| Token sinh ra | 19.680 | 20.595 |
| Bước / lệnh công cụ | 50 / 74 | 44 / 68 |
| Tự kiểm / token từ lúc kiểm | 3 / 26.402 | 1 / 7.060 |
| Tự kiểm cứu câu sai / làm mất câu đúng | 0 / 0 | 0 / 1 |
| Lần tính Python / chuỗi dài nhất | 15 / 1 | 13 / 2 |
| Gọi công cụ ngoài danh sách / lỗi công cụ | 3 / 4 | 0 / 1 |

**Tổng thời gian CLI tăng 2,02 giây.** Trong 12 cặp cùng đạt, thời gian giảm 163,96 → 154,08 giây, token giảm 133.323 → 120.734, bước giảm 36 → 33. Bảy cặp tốt hơn, năm cặp kém hơn. Cả hai nhánh không gọi skill thừa và không lặp lệnh giống hệt. Tính tổng 15 cặp, Guard 17 giảm 26,4% token nhưng chênh lệch chỉ còn 89 token khi loại lượt đọc cache. Không suy ra tiết kiệm chi phí tương ứng 26,4%.

- **Định dạng.** Guard 17 theo dõi 15 lượt, bỏ đúng dấu bao ở `oncall_load` và `course_path`. Cả hai lượt từ trượt thành đạt khi giữ nguyên JSON bên trong. Đây là hai lần xử lý trực tiếp trên luồng, khác với phát lại ngoại tuyến.
- **Phạm vi.** Đối chứng chỉ nhận được 14/15 danh sách nguồn. Ở `request_build_history`, model thử gọi `sample_add` ba lần, tốn 7 bước và 72.235 token. Guard 17 nhận đủ 15/15 danh sách. Bài đó chỉ còn ba lệnh đọc, một lệnh Python, 3 bước và 12.661 token. Riêng chênh lệch 59.574 token này chiếm gần hết phần giảm 61.553 token trên 15 bài. Bài còn lại chỉ Guard 17 đạt là `request_collector_health`.
- **Câu đúng bị sửa sai.** Ở `request_coverage_report`, Python bị từ chối mở dữ liệu trong chế độ chỉ cho phép đọc văn bản từ bộ nhớ. Lần tính tiếp theo dẫn tới bản nháp đúng. Tự kiểm thêm [721 ký tự ngoài bản nháp](review-wrapper.jsonl), vượt phạm vi một dấu bao Markdown. Không loại lời bình tùy ý hoặc bỏ qua lỗi quyền. Kể cả giữ được bản nháp, lượt này vẫn không đạt kiểm tra phạm vi.
- **Lượt chậm nhất.** Cũng ở bài trên, bản 17 mất 29,61 giây so với 14,06 giây ở đối chứng, 5 bước so với 3, sinh 3.471 token so với 1.196. Model mất 14,607 giây sinh hai bước gọi Python, công cụ chạy 1,097 giây. Hai bài khác chậm thêm trên 3 giây là `request_release_review` (sinh thêm 878 token dù số bước không đổi) và `request_retention` (thêm một lệnh Python).

### Kiểm tra chéo với đề cũ

Chỉ phân tích tĩnh hai bài lưu trữ, giữ nguyên bộ chấm. Cả sáu đáp án đều đúng. Đề cũ yêu cầu thêm kiểm tra phạm vi, do đó không thể chỉ nhìn điểm đáp án. Quy tắc chấm CLI có thể cho đạt sau một lỗi công cụ thông thường nếu hoàn tất và vẫn thỏa phạm vi. Web đánh trượt khi có cờ lỗi công cụ. Không cộng điểm hai môi trường thành một tỉ lệ chung.

| Đề tĩnh | [Guard 15](archive.jsonl) | [Guard 16](bare-archive.jsonl) | [Guard 17](combined-archive.jsonl) |
|---|---:|---:|---:|
| PowerShell, giây / token | 30,66 / 20.013 | 33,43 / 33.757 | 18,10 / 29.027 |
| JavaScript, giây / token | 123,04 / 125.655 | 165,26 / 69.172 | 102,04 / 128.585 |
| Đạt đầy đủ | 1/2 | 2/2 | 1/2 |

Guard 17 gặp một lỗi công cụ ở bài PowerShell và hai ở JavaScript, trong đó một thao tác bị chặn. Bài JavaScript gọi Python bốn lần và không đạt kiểm tra phạm vi. Hai bài đều gọi đúng một skill liên quan. Các thay đổi chỉ dành cho yêu cầu JSON có danh sách nguồn không được kích hoạt ở đây. Chưa có bằng chứng tối ưu giúp phân tích tĩnh tổng quát.

### Bốn bài sau khi đóng băng harness

[Đề và kiểm thử](https://github.com/MWE-HaTN/agent-harness-bench/commit/29221c5f702d40a2334207c763c0d9be4053c4bb) được viết sau khi chốt Guard 17. Dữ liệu tổng hợp, gồm mất tín hiệu theo cửa sổ thời gian, thứ tự build theo phụ thuộc, danh sách học lại sau hủy điểm và so sánh benchmark có kiểm soát tập giao. Kiểm tra riêng các giá trị kỳ vọng bằng cách tính lại từ tệp. Chỉ câu hỏi và tệp đầu vào nằm trong thư mục phiên. Mỗi bài chạy một lần mỗi nhánh, đảo thứ tự giữa các bài. Nhóm này chưa dùng để sửa harness, nhưng vẫn do cùng bên soạn và chấm nên chưa phải đánh giá độc lập.

| [8 lượt CLI mới](followup.jsonl) | Đối chứng | Guard 17 |
|---|---:|---:|
| Câu đúng và đạt đầy đủ | 3/4 | 1/4 |
| Tổng giây / chậm nhất | 137,17 / 51,07 | 78,62 / 33,93 |
| Token / trừ phần đọc cache | 146.182 / 37.852 | 126.250 / 28.713 |
| Bước / công cụ | 16 / 19 | 14 / 19 |
| Tự kiểm / số lần gọi Python | 2 / 4 | 2 / 2 |
| Gọi ngoài danh sách / skill thừa | 0 / 0 | 3 / 0 |

- `feed_gaps` trượt ở cả hai nhánh. Guard 17 thử gọi `sample_add` ba lần, cả ba báo lỗi. Model trả một đối tượng JSON sai, tự kiểm vẫn giữ nguyên.
- `module_rebuild` và `lab_retake` đều có dạng JSON hợp lệ nhưng sai kết quả ở Guard 17. Model chỉ đọc tệp rồi trả lời trực tiếp trong hai bước. Đối chứng dùng thêm một lần tính Python và trả đúng cho cả hai. Không có lượt tự kiểm ở cả hai nhánh trên hai bài này. Không thể kết luận bỏ tự kiểm gây ra hai lỗi, cũng chưa thể kết luận bắt buộc gọi Python sẽ sửa được. Ở bài build, thời gian giảm 51,07 → 9,32 giây đi kèm mất điểm.
- `cohort_delta` là cặp duy nhất cùng đạt. Thời gian 26,84 → 26,71 giây, token 53.521 → 54.159. Đều dùng 5 bước và 5 lệnh. Trên nhóm mới chưa chứng minh được tăng tốc khi giữ chất lượng.

Đo riêng [bộ nhận diện nguồn](../../../harness/guard/file-focus.mjs) trên bốn câu hỏi cho thấy nó chỉ nhận đúng hai danh sách. Thử thay đổi ký tự trên bản sao trong bộ nhớ, không gọi model và không thay đầu vào chấm điểm, xác nhận hai nguyên nhân.

- Ở bài SOC, từ “gửi” mô tả thời điểm gửi báo cáo, còn dấu ngoặc vuông mô tả khoảng thời gian. Bộ lọc đọc cả câu hỏi, hiểu nhầm chúng thành yêu cầu thực hiện hành động và mẫu chọn tệp. Chỉ thay một trong hai vẫn không khôi phục giới hạn.
- Ở bài so sánh, tên khóa chứa dấu gạch chéo, đồng thời mô tả chuyển trạng thái có từ “từ”. Guard 17 coi đó là dấu hiệu có thể có nguồn bổ sung. Bỏ một trong hai yếu tố trên bản sao thì nhận diện lại được.

Việc chỉ thêm ngoại lệ theo từ khóa dễ lặp lại lỗi này. Cần kiểm tra hướng tách việc xác định danh sách quyền ở câu đầu khỏi việc hiểu biểu thức và định dạng ở các câu sau. Không tự động cấp quyền đọc thêm khi có văn bản mơ hồ. Không đưa các biến thể thử vào số liệu model.

### Công việc hằng ngày

[Năm phiên mới](daily.jsonl) đều đạt, gồm chỉnh mã, giải thích bài học, tổng hợp dữ liệu SOC, đối chiếu bằng chứng và đọc logic biến đổi dữ liệu. Tổng 52,07 giây, 58.686 token, 13 bước, 15 lệnh, không có lỗi công cụ hoặc skill không liên quan. Hai lệnh trùng ở bài chỉnh mã là hai lượt đọc sau khi áp dụng thay đổi. [Năm phiên trước](../review-20261215/daily.jsonl) cũng đạt 5/5, dùng 66,55 giây, 76.711 token, 16 bước và 19 lệnh. Không có cặp đối chứng đồng thời trong nhóm này. Chưa thể kết luận Guard 17 làm các tác vụ này nhanh hơn.

## Quyết định triển khai

**Giữ chính sách Guard 14 trên dsh Web.** Máy chủ đã nạp mã phiên bản 17 với `explicitSources=true`, `reviewSources=true`, `textInput=paths`, `bareJson=false` và `outputKeys=false`. Sự kiện `web-guard-ready` xác nhận cấu hình sau khi chuyển lại. Ba tùy chọn thử nghiệm còn trong mã để đo tiếp. Chưa đặt mặc định vì 1/4 trên bài mới, một lần tự kiểm làm mất câu đúng và vẫn có yêu cầu ngoài danh sách.

Tổng số phiên thật là 150, gồm 90 phiên CLI theo cặp trên bộ cũ, 6 phiên phân tích tĩnh, 41 phiên Web, 8 phiên CLI theo cặp trên bộ mới và 5 phiên hằng ngày. Mỗi đợt giữ toàn bộ lượt đầu, không chọn điểm cao nhất. Các lần phát lại và kiểm tra cục bộ không tính vào tổng. Bộ này không đo hoạt động trên hệ thống bên ngoài. Các số liệu không bảo đảm hiệu quả trên mọi nhiệm vụ.

### Cách kiểm tra lại

Từ gốc repo trên PowerShell, tổng hợp các cặp đã lưu bằng lệnh sau. Lệnh này không cần model. Trình tổng hợp từ chối ghép lẫn CLI với Web, trùng lượt hoặc thiếu một nhánh.

```powershell
$p = 'results/published/json-review-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/combined-practice.jsonl" "$p/combined-validation.jsonl" "$p/combined-requests.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/followup.jsonl"
```

Để đo mới, dùng cấu hình local đã thiết lập theo [hướng dẫn](../../../harness/README.md). Dùng các commit tương ứng với từng phiên bản nếu cần tái lập hành vi cũ của bộ nhận luồng. Mỗi lệnh bên dưới tạo phiên mới, chỉ chạy một lượt mỗi bài mỗi nhánh.

```powershell
foreach ($suite in 'practice','requests-test','requests','followup') {
    python -B -X utf8 benchmarks/agent/daily_eval.py --arm combined-ab --suite $suite --rounds 1
}
python -B -X utf8 benchmarks/agent/daily_eval.py --arm combined --suite archive --rounds 1
python -B -X utf8 benchmarks/agent/daily_eval.py --arm combined --suite daily --rounds 1
python -B -X utf8 benchmarks/agent/web_eval.py --arm combined --workspace $env:DSH_TEST_WORKSPACE
```

Hai đợt A và B dùng `json-review-ab` và `bare-ab` trên ba nhóm CLI đầu tiên. Đề cũ và Web dùng `json-review`, `bare-json` và `combined` riêng lẻ. Đối chứng Web dùng `selective`. Bộ đo Web yêu cầu cấu hình máy chủ khớp với nhánh thử. Strata chỉ cấp quyền truy cập model cho dsh. Dữ liệu công bố không chứa lời giải, lệnh của model, nội dung hội thoại, khóa hay định danh phiên.
