# Nhật ký và sai khác với kế hoạch

## Phase 0

Đếm trực tiếp tệp trial.jsonl ở tag `sampler-20261216` được 60 dòng. Bỏ qua Phase N theo điều kiện số lượt. Không chạy lại lưới.

- Bỏ DRY vì đường chạy Qwen của Strata 0.1.77 không hỗ trợ.
- Bỏ model nhỏ vì máy không có bản cùng họ tương thích và vòng sàng lọc này không rút ngắn bước xác nhận trên 35B.
- Lưới rút từ bốn ô xuống hai, năm lượt mỗi đề thay vì mười theo quyết định tập trung vào cặp đối chứng mạnh nhất.
- TTFT đã đổi mốc đo. Lưới đo từ đầu yêu cầu trực tiếp tới token đầu, khác mốc proxy hoặc dsh nên không so với số cũ.
