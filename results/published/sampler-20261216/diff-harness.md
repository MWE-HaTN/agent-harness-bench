# Cấu hình và bằng chứng thực thi

Mã chạy ở commit `9b4b791`, khóa kế hoạch ở `a0041be` trước hai ô hợp lệ. Chạy Strata 0.1.77, một engine, một slot, Qwen4-35B-A3B, `--max-context 131072`, `--kv int8`, `--kv-resident 20480`, `--prefill 8192`, `--conversation-cache-mib 2048`. Strata dùng định dạng KV int8 riêng. Không có cờ K và V riêng kiểu llama.cpp.

| Ô | SHA-256 tệp cấu hình Strata được nạp | Lệnh GEN đã kiểm |
| --- | --- | ---: |
| A0 | `3fa75fc5fde405620c93f429da8720e8e75ecf1e79d9e82a4a83586c0e91e5ec` | 37 |
| R1 | `e6c447387e9d2207cfebfb4a5ebe1c6b6c66f7537d9a3103d224187a69f2f9db` | 37 |

## Từng yêu cầu đến engine

1. [Bộ tạo đề](../../../scripts/sampler_cases.py) tạo sáu đề và chạy sáu phép kiểm cho từng bộ chấm trước khi sử dụng. [Bộ chạy](../../../scripts/sampler_grid.py) tạo hai cấu hình riêng từ cấu hình 128K và đọc lại thông số máy chủ qua `/props` trước và sau mỗi ô.
2. Cả hai cùng ghim temperature 0,6, top_k 20, top_p 0,95, min_p 0, seed 20261216, presence và frequency bằng 0 trong JSON và yêu cầu. Thuật toán sinh đầu ra có trần 1.024 token cho lớp khớp chuỗi và 1.536 cho lớp dễ lặp, cộng cả yêu cầu công cụ. Trần mỗi lượt là 120 giây, 16.000 token chưa cache và ba lần gọi công cụ.
3. [Bộ ghi tại đường truyền](../../../scripts/strata_sampler_audit.py) chỉ ghi thông số số học khi Python đã ghi đủ và flush lệnh GEN xuống stdin của engine. Trong [trial.jsonl](trial.jsonl), `engine_requests` của A0 chứa `penalty_repeat=1.08`, `penalty_last_n=4096`. Trường `repetition_penalty` là tên API được ánh xạ từ giá trị thực của `penalty_repeat`. R1 bỏ hai khóa trung tính, engine mặc định 1,0 và 0. Tương tự, min_p đã ghim 0 trong cấu hình nhưng server không ghi trường bằng 0 vào GEN. Nhật ký xác minh lệnh gửi đến engine, chưa quan sát riêng từng bước lấy mẫu bên trong GPU.
4. [Bộ đối chiếu](../../../scripts/sampler_summary.py) kiểm đủ 60 phiên theo thứ tự, chỉ số, hash đề, hash cấu hình, số lệnh và kết quả chấm lại sau khi đóng ô. Mỗi lượt dùng lịch sử rỗng, một tiền tố riêng theo lượt và đề, cùng tiền tố cho cặp A0/R1 sau khi khởi động lại. Không đưa dữ liệu kết quả của lượt trước vào lượt sau.
5. Đã nhả model sau R1 và trả dịch vụ về cấu hình 128K thường ngày. Giữ nguyên skill, luật, guard và proxy sử dụng thường ngày. Không áp bộ sampler thử nghiệm lên phiên của người dùng.

SHA-256 kế hoạch `8a0ebbd37e6b3ccf5962bc816310ae258c8d06c885bb1e9272d44f42043de56f`. SHA-256 dữ liệu `a97864a808c0cdf589603a342493b3fe86c47d0a9f5caefd52e7161888acc523`. Hash cấu hình có thể khác nếu đường dẫn máy thay đổi. Nội dung phản hồi và cấu hình có đường dẫn riêng chỉ lưu tại máy chạy.
