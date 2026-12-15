# Điều chỉnh kế hoạch và lỗi

- Bỏ DRY vì Strata 0.1.77 đang cài không hỗ trợ các trường DRY trên đường xử lý Qwen này.
- Bỏ model nhỏ vì không có bản cùng họ và cùng lượng tử hóa tương thích trên máy. Vòng nhỏ cũng không rút ngắn bước xác nhận trên 35B.
- Rút lưới từ bốn ô xuống hai, giảm từ mười xuống năm lượt cho từng đề theo yêu cầu mới để tập trung vào khác biệt lớn nhất và giới hạn thời gian thử. Chạy A0 rồi R1, mỗi ô sáu đề × năm lượt. R1 ở đây là 1,00/0. Không tự mở R2 hoặc P1.

## Kiểm tra đường truyền tham số

Với kế hoạch ban đầu ở commit `d822988`, yêu cầu đầu tiên của A0 tới engine có `penalty_repeat=1.08`, `penalty_last_n=4096` và thêm `penalty_present=1.5`. Bộ kiểm tra từ chối cấu hình trước khi ghi điểm. Giữ [nhật ký đã bỏ dữ liệu riêng](invalid-gen.json) của một yêu cầu ngoài mẫu 60 lượt. Ghim cả hai hệ số presence và frequency bằng 0, khóa lại kế hoạch và khởi động lại A0. Không thay đổi đề hoặc luật tính điểm.
