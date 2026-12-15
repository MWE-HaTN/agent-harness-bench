# Điều chỉnh kế hoạch và lỗi

- Bỏ DRY vì Strata 0.1.77 đang cài không hỗ trợ các trường DRY trên đường xử lý Qwen này.
- Bỏ model nhỏ vì không có bản cùng họ và cùng lượng tử hóa tương thích trên máy. Vòng nhỏ cũng không rút ngắn bước xác nhận trên 35B.
- Rút lưới từ bốn ô xuống hai, giảm từ mười xuống năm lượt cho từng đề theo yêu cầu mới để tập trung vào khác biệt lớn nhất và giới hạn thời gian thử. Chạy A0 rồi R1, mỗi ô sáu đề × năm lượt. R1 ở đây là 1,00/0. Không tự mở R2 hoặc P1.

## Kiểm tra đường truyền tham số

Với kế hoạch ban đầu ở commit `d822988`, yêu cầu đầu tiên của A0 tới engine có `penalty_repeat=1.08`, `penalty_last_n=4096` và thêm `penalty_present=1.5`. Bộ kiểm tra từ chối cấu hình trước khi ghi điểm. Giữ [nhật ký đã bỏ dữ liệu riêng](invalid-gen.json) của một yêu cầu ngoài mẫu 60 lượt. Ghim cả hai hệ số presence và frequency bằng 0, khóa lại kế hoạch và khởi động lại A0. Không thay đổi đề hoặc luật tính điểm.

## 22 lượt trượt trong 60 phiên

| Ô | Đề | Lượt | Nhãn | Bằng chứng |
| --- | --- | ---: | --- | --- |
| A0 | duplicates | 1 | bo-sot | Kết quả đếm khác phép đếm trên dữ liệu chuẩn hóa. |
| A0 | config | 2 | sai-dinh-dang | Bản trích không khớp từng ký tự. |
| A0 | duplicates | 2 | bo-sot | Kết quả đếm khác phép đếm trên dữ liệu chuẩn hóa. |
| A0 | loop | 2 | bo-sot | Không thỏa đủ điều kiện về dãy, phép tăng và dừng. |
| A0 | duplicates | 3 | bo-sot | Kết quả đếm khác phép đếm trên dữ liệu chuẩn hóa. |
| A0 | duplicates | 4 | bo-sot | Kết quả đếm khác phép đếm trên dữ liệu chuẩn hóa. |
| A0 | loop | 4 | bo-sot | Không thỏa đủ điều kiện về dãy, phép tăng và dừng. |
| A0 | duplicates | 5 | bo-sot | Kết quả đếm khác phép đếm trên dữ liệu chuẩn hóa. |
| A0 | loop | 5 | bo-sot | Không thỏa đủ điều kiện về dãy, phép tăng và dừng. |
| R1 | config | 1 | tham-so-sai | Yêu cầu công cụ bị từ chối trước khi thực thi, không có bản trích cuối. |
| R1 | list | 1 | het-ngan-sach | Chạm trần 1.536 token, danh sách không qua kiểm tra. |
| R1 | duplicates | 1 | bo-sot | Kết quả đếm khác phép đếm trên dữ liệu chuẩn hóa. |
| R1 | loop | 1 | bo-sot | Không thỏa đủ điều kiện về dãy, phép tăng và dừng. |
| R1 | config | 2 | sai-dinh-dang | Bản trích không khớp từng ký tự. |
| R1 | list | 2 | het-ngan-sach | Chạm trần 1.536 token, danh sách không qua kiểm tra. |
| R1 | duplicates | 2 | bo-sot | Kết quả đếm khác phép đếm trên dữ liệu chuẩn hóa. |
| R1 | list | 3 | het-ngan-sach | Chạm trần 1.536 token, danh sách không qua kiểm tra. |
| R1 | duplicates | 3 | bo-sot | Kết quả đếm khác phép đếm trên dữ liệu chuẩn hóa. |
| R1 | duplicates | 4 | bo-sot | Kết quả đếm khác phép đếm trên dữ liệu chuẩn hóa. |
| R1 | loop | 4 | bo-sot | Không thỏa đủ điều kiện về dãy, phép tăng và dừng. |
| R1 | duplicates | 5 | bo-sot | Kết quả đếm khác phép đếm trên dữ liệu chuẩn hóa. |
| R1 | loop | 5 | bo-sot | Không thỏa đủ điều kiện về dãy, phép tăng và dừng. |
