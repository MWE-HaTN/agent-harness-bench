# Nhật ký và sai khác với kế hoạch

## Phase 0

Đếm trực tiếp tệp trial.jsonl ở tag `sampler-20261216` được 60 dòng. Bỏ qua Phase N theo điều kiện số lượt. Không chạy lại lưới.

- Bỏ DRY vì đường chạy Qwen của Strata 0.1.77 không hỗ trợ.
- Bỏ model nhỏ vì máy không có bản cùng họ tương thích và vòng sàng lọc này không rút ngắn bước xác nhận trên 35B.
- Lưới rút từ bốn ô xuống hai, năm lượt mỗi đề thay vì mười theo quyết định tập trung vào cặp đối chứng mạnh nhất.
- TTFT đã đổi mốc đo. Lưới đo từ đầu yêu cầu trực tiếp tới token đầu, khác mốc proxy hoặc dsh nên không so với số cũ.

## Phase A

60/60 lượt hợp lệ. Không loại lượt nào. Thiếu cả watchdog.log, config-hash.log và README.md của ca qua đêm. Không có dữ liệu để xác nhận watchdog đã chạy trong lưới cũ. Phase N không áp dụng do đã có 60 dòng, ngưỡng A là 50 lượt.

[Đối chiếu hash](audit.json) dùng runner đúng hash trong kế hoạch. Runner so SHA-256 cấu hình thực với kế hoạch ngay trước mỗi ô, kiểm tra lại sau và chỉ tạo tệp .done nếu hai lần khớp. Cả hai .done khớp với nhật ký gốc và từng dòng trong tag. Kiểm thêm cấu hình tái tạo, tệp còn lưu, 60 cặp hash đề và 74 lệnh GEN. Đây là bằng chứng từ mã và dấu kết thúc, không có hai bản ghi thời gian hash độc lập. Không khôi phục giả các tệp thiếu.

## Watchdog trước khi tiếp tục

Không có runner đang hoạt động khi nhận lệnh dừng. Giữ nguyên dữ liệu 60 lượt. Theo yêu cầu mới, bỏ ngưỡng tuyệt đối 5 GB vì máy có bộ nhớ GPU dùng chung ngay khi rảnh. Dừng êm khi GPU shared tăng trên 3.000.000.000 byte từ mốc đầu từng nhánh, khi RAM khả dụng dưới 4.096 MiB để có khoảng dự phòng trước khi swap hoặc khi TTFT vượt hai lần trung vị lũy kế của nhánh. Lấy mẫu bộ nhớ đầu nhánh và mỗi 60 giây. Kiểm TTFT ở từng phiên vừa đo, gồm cả phiên đó trong trung vị. Không suy ra tình trạng máy từ giá trị shared tuyệt đối. Không kill model.
