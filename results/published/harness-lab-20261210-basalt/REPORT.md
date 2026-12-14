# Phòng thử harness — cùng model (cấu hình hằng ngày qua proxy), chỉ đổi cách dùng

2026-12-10 14:28

Điện 3,500 VND/kWh · phần còn lại 35 W · nguồn 88%. CPST = tổng tiền điện mọi lần thử ÷ số lần đúng.

## l2

| Chiến lược | Đúng | Lượt gọi TB | Token ra TB | Thời gian TB | Wh TB | CPST (VND) | Thời gian cho 1 lần đúng | Lần chạy code TB | So với A0 (thắng/thua) |
|---|---|---|---|---|---|---|---|---|---|
| A0 · Một lần | **14/20** | 1.0 | 12,415 | 43 s | 3.36 | 17 | 1.0 phút | 0.0 | — |
| A1 · Bỏ phiếu 3 lần | **16/20** | 3.0 | 38,327 | 134 s | 10.45 | 46 | 2.8 phút | 0.0 | +2 / -0 |
| A2 · Tự kiểm tra | **20/20** | 2.0 | 25,159 | 89 s | 6.96 | 24 | 1.5 phút | 0.0 | +6 / -0 |
| A3 · Có run_python | **19/20** | 3.0 | 2,312 | 12 s | 0.84 | 3 | 0.2 phút | 2.0 | +5 / -0 |
| A4 · run_python + tự kiểm tra | **20/20** | 5.8 | 5,823 | 30 s | 2.20 | 8 | 0.5 phút | 4.2 | +6 / -0 |

## sechard

| Chiến lược | Đúng | Lượt gọi TB | Token ra TB | Thời gian TB | Wh TB | CPST (VND) | Thời gian cho 1 lần đúng | Lần chạy code TB | So với A0 (thắng/thua) |
|---|---|---|---|---|---|---|---|---|---|
| A0 · Một lần | **23/24** | 1.0 | 2,831 | 16 s | 1.23 | 4 | 0.3 phút | 0.0 | — |
| A1 · Bỏ phiếu 3 lần | **22/24** | 3.0 | 8,951 | 41 s | 3.18 | 12 | 0.8 phút | 0.0 | +1 / -2 |
| A2 · Tự kiểm tra | **23/24** | 2.0 | 10,774 | 52 s | 3.97 | 15 | 0.9 phút | 0.0 | +1 / -1 |
| A3 · Có run_python | **21/24** | 2.7 | 1,911 | 15 s | 1.10 | 4 | 0.3 phút | 1.8 | +0 / -2 |
| A4 · run_python + tự kiểm tra | **23/24** | 5.2 | 15,946 | 70 s | 5.26 | 19 | 1.2 phút | 3.4 | +1 / -1 |

Ghi chú: 'So với A0' đếm đề mà chiến lược đúng còn A0 sai (thắng) và ngược lại (thua) trên cùng đề. Với 20–24 đề, chênh 1–2 đề là nhiễu; cần thắng nhiều hơn thua rõ rệt (ví dụ +5/-1) mới coi là lợi thật.
