# Đo chi phí đọc tệp trên Windows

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
