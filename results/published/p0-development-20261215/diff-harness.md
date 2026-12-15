# Cấu hình đo phát triển

Commit `f98d833c8c045221de08ba171c793e2809030f72`. Chỉ đổi phần đo, giữ nguyên Guard 34, tool, skill, luật và dsh Web. Mỗi lượt dsh headless có workspace, hồ sơ và thư mục mẫu mới. Cho phép đọc tệp, liệt kê, tìm kiếm, dùng skill và Python ngoại tuyến qua bộ lọc. Trần trước khi chạy là 420 giây, 80.000 token chưa cache, 30 lần gọi công cụ. Dừng khi hết giờ. Kiểm hai trần còn lại sau khi đóng phiên.

Mỗi bộ chấm chạy tám phép kiểm trước khi gửi đề cho model, gồm nguồn không tồn tại, nguồn có thật nhưng ghép sai và tác dụng phụ. Chỉ chép ba CSV cùng luật vào workspace.

Đặt khóa Strata trong môi trường, cấu hình cùng máy chủ và checkout có cả tag lẫn kế hoạch. Dùng thư mục kết quả cục bộ mới.

```powershell
$env:PYTHONHASHSEED='31'
python -B -X utf8 benchmarks/agent/study_run.py results/published/p0-development-20261215/plan.json --config $env:STRATA_CONFIG
```
