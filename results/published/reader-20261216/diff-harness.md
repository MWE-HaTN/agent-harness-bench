# Những thay đổi đã đo và đã hoàn nguyên

[So sánh ứng viên với mốc ban đầu](https://github.com/MWE-HaTN/agent-harness-bench/compare/sampler-20261216-r2...0e14369106398cc219d40b3d1a38703fda41c963). [Bản hoàn nguyên](https://github.com/MWE-HaTN/agent-harness-bench/commit/58b721f8be9620fc6f4308587b1539aa705bb8ff).

| Thay đổi | Commit thử | Hoàn nguyên |
|---|---|---|
| Proxy nhận lớp exact hoặc repeat, chỉ đặt tham số khi có lớp tường minh cho Qwen cục bộ | [11f7d86](https://github.com/MWE-HaTN/agent-harness-bench/commit/11f7d86) | 58b721f |
| Reader trả trang ngắn trực tiếp, giới hạn phần trích trang dài, quét nội dung ẩn và giữ kết quả trong hội thoại | [84d02a2](https://github.com/MWE-HaTN/agent-harness-bench/commit/84d02a2) | 567c5cc |
| Bỏ endpoint và thông tin xác thực riêng của reader khỏi môi trường công cụ | [7b2f04f](https://github.com/MWE-HaTN/agent-harness-bench/commit/7b2f04f) | c181d82 |
| Giữ seed ghép cặp của từng đề khi chọn lớp qua proxy đo | [d6124af](https://github.com/MWE-HaTN/agent-harness-bench/commit/d6124af) | 3c3f005 |

Đã so sánh toàn bộ `harness/`, overlay và kiểm thử đo lường với tag `sampler-20261216-r2`. Không còn khác biệt. Giữ [cấu hình nghiên cứu](../../../configs/sampler-qwen4.json), đề phòng thủ, mã đo và bằng chứng. Proxy hiện hành không nạp cấu hình nghiên cứu. Muốn tái lập ứng viên phải dùng đúng [commit đã chạy](https://github.com/MWE-HaTN/agent-harness-bench/tree/0e14369106398cc219d40b3d1a38703fda41c963) và các tệp cục bộ có hash trong kế hoạch. Không đổi SYSTEM.md, không thêm công cụ, không mở P1.

Cả ứng viên và bản đã hoàn nguyên đều qua 183 kiểm thử Python của bộ agent, 19 kiểm thử script, 63 kiểm thử Node. Kiểm tra 9 skill không có lỗi hoặc cảnh báo. Đây là kiểm thử phần mềm, điểm hồi quy model được ghi riêng.
