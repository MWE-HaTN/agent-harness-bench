# Phòng thử harness — cùng model (cấu hình hằng ngày qua proxy), chỉ đổi cách dùng

2026-12-10 10:59

Điện 3,500 VND/kWh · phần còn lại 35 W · nguồn 88%. CPST = tổng tiền điện mọi lần thử ÷ số lần đúng.

## l2

| Chiến lược | Đúng | Lượt gọi TB | Token ra TB | Thời gian TB | Wh TB | CPST (VND) | Thời gian cho 1 lần đúng | Lần chạy code TB | So với A0 (thắng/thua) |
|---|---|---|---|---|---|---|---|---|---|
| A0 · Một lần | **13/20** | 1.0 | 12,226 | 67 s | 5.26 | 28 | 1.7 phút | 0.0 | — |
| A1 · Bỏ phiếu 3 lần | **19/20** | 3.0 | 39,301 | 221 s | 17.16 | 63 | 3.9 phút | 0.0 | +6 / -0 |
| A2 · Tự kiểm tra | **17/20** | 2.0 | 24,929 | 140 s | 10.91 | 45 | 2.7 phút | 0.0 | +4 / -0 |
| A3 · Có run_python | **19/20** | 2.8 | 2,235 | 16 s | 1.14 | 4 | 0.3 phút | 1.9 | +7 / -1 |
| A4 · run_python + tự kiểm tra | **20/20** | 5.3 | 4,085 | 29 s | 2.10 | 7 | 0.5 phút | 3.4 | +7 / -0 |

## sechard

| Chiến lược | Đúng | Lượt gọi TB | Token ra TB | Thời gian TB | Wh TB | CPST (VND) | Thời gian cho 1 lần đúng | Lần chạy code TB | So với A0 (thắng/thua) |
|---|---|---|---|---|---|---|---|---|---|
| A0 · Một lần | **19/24** | 1.0 | 3,229 | 28 s | 2.08 | 9 | 0.6 phút | 0.0 | — |
| A1 · Bỏ phiếu 3 lần | **23/24** | 3.0 | 9,971 | 63 s | 4.80 | 18 | 1.1 phút | 0.0 | +4 / -0 |
| A2 · Tự kiểm tra | **22/24** | 2.0 | 11,108 | 72 s | 5.50 | 21 | 1.3 phút | 0.0 | +4 / -1 |
| A3 · Có run_python | **24/24** | 2.3 | 1,808 | 22 s | 1.57 | 6 | 0.4 phút | 1.3 | +5 / -0 |
| A4 · run_python + tự kiểm tra | **24/24** | 4.9 | 10,264 | 68 s | 5.06 | 18 | 1.1 phút | 2.9 | +5 / -0 |

Ghi chú: 'So với A0' đếm đề mà chiến lược đúng còn A0 sai (thắng) và ngược lại (thua) trên cùng đề. Với 20–24 đề, chênh 1–2 đề là nhiễu; cần thắng nhiều hơn thua rõ rệt (ví dụ +5/-1) mới coi là lợi thật.
