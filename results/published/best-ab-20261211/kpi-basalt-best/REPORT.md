# KPI vận hành + chi phí cho mỗi tác vụ thành công — Strata Qwen4 local

2026-12-11 22:09 · RTX 5060 Ti 16 GB · cấu hình hằng ngày (512K YaRN 2, spec 3, MTP 1207) · đo qua proxy 8088 trừ khi ghi khác

**Giả định chi phí** (đổi bằng tham số): điện 3,500 VND/kWh · phần còn lại của máy 35 W · hiệu suất nguồn 88% · khấu hao 14,000,000 VND / 3 năm / 6 giờ mỗi ngày = 2,131 VND/giờ · 1 USD = 26,300 VND. GPU đo bằng nvidia-smi, gói CPU đo bằng bộ đếm RAPL; RAM/bo mạch/quạt là giả định.

## 1. Tốc độ xử lý

| Loại yêu cầu | n | TTFT P50 | TTFT P95 | TTFT P99 | Chữ trả lời đầu (TTFA) P50 | TPS P50 | E2E P50 | E2E P95 | Đúng |
|---|---|---|---|---|---|---|---|---|---|
| Chat ngắn (proxy tự chọn mức nghĩ) | 20 | 0,30 s | 1,06 s | 2,66 s | 2,16 s | 147,8 | 7,36 s | 12,50 s | — |
| Prompt mới ~4K token, không nghĩ | 5 | 0,89 s | 0,93 s | 0,93 s | 0,89 s | 90,9 | 0,97 s | 1,02 s | 5/5 |
| Prompt mới ~16K token, không nghĩ | 5 | 1,97 s | 1,99 s | 1,99 s | 1,97 s | 103,7 | 2,05 s | 2,07 s | 5/5 |
| Prompt mới ~65K token, không nghĩ | 5 | 8,38 s | 9,07 s | 9,07 s | 8,38 s | 137,7 | 8,45 s | 9,12 s | 5/5 |
| Câu hỏi tiếp trên hội thoại ~65K token có cache | 5 | 0,18 s | 0,20 s | 0,20 s | 0,18 s | — | 0,22 s | 0,24 s | 5/5 |

TTFT trên **mọi yêu cầu** của buổi đo (n=40): P50 0,36 s · P95 8,38 s · P99 9,07 s · lớn nhất 9,07 s. P99 chỉ đáng tin khi n ≥ 100; dưới mức đó nó gần như là giá trị lớn nhất.

TTFT = token đầu tiên (kể cả token suy nghĩ). TTFA = chữ đầu tiên của câu trả lời (người dùng thật sự thấy). Với mức nghĩ high, TTFA ≈ thời gian suy nghĩ.

| Bộ tác vụ | E2E P50 | E2E P95 | TPS P50 (sinh) | Token ra TB |
|---|---|---|---|---|

## 2. Thông số kỹ thuật của model

| Thông số | Giá trị |
|---|---|

## 3. Giới hạn sử dụng và độ tin cậy

Local không có hạn mức áp đặt như API; con số dưới đây là **công suất thực tế** máy làm được (1 slot, chạy liên tục).

| Thông số | Giá trị | Ghi chú |
|---|---|---|
| RPM (chat ngắn) | 8,1 | 60 / E2E trung vị; yêu cầu xếp hàng, không bị từ chối |
| TPM ra (sinh) | 8.868 | 1 luồng; nhiều luồng tối đa 0 (c=4) |
| TPM vào (đọc prompt) | 468.126 | prompt mới ~65K token; dài hơn thì chậm dần (xem bảng prefill) |
| RPD | 11.736 | chat ngắn, chạy 24/24 |
| Rate limit | Không có | Giới hạn thật là 1 yêu cầu được xử lý tại một thời điểm |
| Uptime trong buổi đo | 100,00% (18 lần kiểm /health) | Lâu dài cần chạy kiểm tra định kỳ (chưa cài) |
| Error rate | 0,00% (0/40 yêu cầu) | Lỗi HTTP / mất kết nối |
| Bị cắt vì hết max_tokens | 0 | Không tính là lỗi server nhưng tính là thất bại tác vụ |
| Công suất khi rảnh (model nạp sẵn) | 81 W ổ cắm (GPU 7 W, CPU 29 W) | Để server bật 24/24: 1,94 kWh ≈ 6.806 VND/ngày |

## 4. Chi phí cho mỗi tác vụ thành công (CPST)

CPST = tổng chi phí của **mọi lần thử** (kể cả lần sai) ÷ số lần thành công. Chi phí biên = chỉ tiền điện (phần cứng đã mua sẵn); chi phí đầy đủ = điện + khấu hao phần cứng theo thời gian chạy.

| Bộ tác vụ | Thành công | Token vào / ra TB | Thời gian TB | Điện TB mỗi lần (Wh) | W trung bình (GPU+CPU) | **CPST biên** | CPST đầy đủ | Thời gian cho 1 thành công | Token ra cho 1 thành công |
|---|---|---|---|---|---|---|---|---|---|

## 5. Thông số bổ sung nên theo dõi

| Thông số | Giá trị | Ý nghĩa |
|---|---|---|
| Khoảng cách giữa các token (ITL) P50 / P95 | 0 / 17 ms (chat; khựng lâu nhất 49 ms) | Độ mượt khi chữ chạy ra; MTP trả theo cụm nên P50 thấp, P95 cao hơn |
| Tỉ lệ phần suy nghĩ | chat 26% · tác vụ —% (theo ký tự) | Phần lớn token (và tiền điện) đi vào suy nghĩ, không hiện ra |
| Nhiệt độ GPU cao nhất / VRAM cao nhất | 65 °C / 15.419 MiB của 16.311 | Theo dõi bóp xung vì nhiệt, tràn VRAM sang RAM chung |
| Trúng cache hội thoại | 100,0% token prompt (câu hỏi tiếp trên hội thoại ~65K) | Trượt cache = đọc lại cả hội thoại, chờ lâu |
| Tra cứu đúng trong ngữ cảnh dài | 20/20 (prompt ~4K–65K token) | Mốc 128K–448K: xem bảng prefill lab |
| Bị cắt vì hết max_tokens | 0 | Trả lời dở dang = thất bại |
