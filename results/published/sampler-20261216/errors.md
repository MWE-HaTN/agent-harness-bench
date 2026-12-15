# Điều chỉnh kế hoạch và lỗi

- Bỏ DRY vì Strata 0.1.77 đang cài không hỗ trợ các trường DRY trên đường xử lý Qwen này.
- Bỏ model nhỏ vì không có bản cùng họ và cùng lượng tử hóa tương thích trên máy. Vòng nhỏ cũng không rút ngắn bước xác nhận trên 35B.
- Rút lưới từ bốn ô xuống hai, giảm từ mười xuống năm lượt cho từng đề theo yêu cầu mới để tập trung vào khác biệt lớn nhất và giới hạn thời gian thử. Chạy A0 rồi R1, mỗi ô sáu đề × năm lượt. R1 ở đây là 1,00/0. Không tự mở R2 hoặc P1.
