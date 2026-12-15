# Phạm vi thay đổi

Mốc trước đo là `b6773b9`. Phiên bản đo là `916ba16d57eff27df99e4dc655df5ccf00e83c0f`. [Xem các commit](https://github.com/MWE-HaTN/agent-harness-bench/compare/b6773b9...916ba16d57eff27df99e4dc655df5ccf00e83c0f).

- Chuyển bộ ghi số liệu ra `scripts/proxy_metrics.py`. Cờ `--usage-log` nạp bộ đếm. Cờ `--isolate-prefix` giới hạn trong proxy đo cục bộ, chèn tiền tố riêng và gửi seed cho mỗi phiên.
- Dùng dsh headless với Guard 34, cấu hình trong kế hoạch, công cụ host và web giả lập. Mọi bản nháp và văn bản trả lời nằm ở máy cục bộ. Tệp công khai chỉ có điểm, bộ đếm và hash.
- Không chỉnh SYSTEM.md, skill, agent_tools.py hay guard. Không có thay đổi hành vi nào được triển khai lên dsh Web sau mốc này.

Đặt biến môi trường `PYTHONHASHSEED=31` và cung cấp khóa Strata qua môi trường. Từ thư mục gốc, chạy lệnh sau trên checkout có cả tag và kế hoạch, với cấu hình Strata tương ứng. Dùng thư mục kết quả cục bộ mới để tránh ghi đè.

```powershell
python -B -X utf8 benchmarks/agent/study_run.py results/published/p0-baseline-20261215/plan.json --config $env:STRATA_CONFIG
```
