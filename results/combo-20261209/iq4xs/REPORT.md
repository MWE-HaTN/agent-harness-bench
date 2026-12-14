# KPI vận hành + chi phí cho mỗi tác vụ thành công — Strata Qwen4 local

2026-12-10 06:08 · RTX 5060 Ti 16 GB · cấu hình hằng ngày (512K YaRN 2, spec 3, MTP 1207) · đo qua proxy 8088 trừ khi ghi khác

**Giả định chi phí** (đổi bằng tham số): điện 3,500 VND/kWh · phần còn lại của máy 35 W · hiệu suất nguồn 88% · khấu hao 14,000,000 VND / 3 năm / 6 giờ mỗi ngày = 2,131 VND/giờ · 1 USD = 26,300 VND. GPU đo bằng nvidia-smi, gói CPU đo bằng bộ đếm RAPL; RAM/bo mạch/quạt là giả định.

## 1. Tốc độ xử lý

| Loại yêu cầu | n | TTFT P50 | TTFT P95 | TTFT P99 | Chữ trả lời đầu (TTFA) P50 | TPS P50 | E2E P50 | E2E P95 | Đúng |
|---|---|---|---|---|---|---|---|---|---|
| Chat ngắn (proxy tự chọn mức nghĩ) | 20 | 0,32 s | 0,41 s | 0,46 s | 1,43 s | 155,3 | 6,80 s | 16,60 s | — |
| Prompt mới ~4K token, không nghĩ | 5 | 1,33 s | 1,35 s | 1,35 s | 1,33 s | 146,6 | 1,38 s | 1,41 s | 5/5 |
| Prompt mới ~16K token, không nghĩ | 5 | 4,25 s | 4,28 s | 4,28 s | 4,25 s | — | 4,30 s | 4,33 s | 5/5 |
| Prompt mới ~65K token, không nghĩ | 5 | 16,94 s | 16,97 s | 16,97 s | 16,94 s | — | 16,98 s | 17,02 s | 5/5 |
| Câu hỏi tiếp trên hội thoại ~65K token có cache | 5 | 0,33 s | 0,34 s | 0,34 s | 0,33 s | 113,6 | 0,38 s | 0,39 s | 5/5 |

TTFT trên **mọi yêu cầu** của buổi đo (n=146): P50 0,44 s · P95 15,17 s · P99 16,97 s · lớn nhất 152,15 s. P99 chỉ đáng tin khi n ≥ 100; dưới mức đó nó gần như là giá trị lớn nhất.

TTFT = token đầu tiên (kể cả token suy nghĩ). TTFA = chữ đầu tiên của câu trả lời (người dùng thật sự thấy). Với mức nghĩ high, TTFA ≈ thời gian suy nghĩ.

| Bộ tác vụ | E2E P50 | E2E P95 | TPS P50 (sinh) | Token ra TB |
|---|---|---|---|---|
| l2 | 25 s | 140 s | 201,0 | 11,355 |
| sechard | 13 s | 130 s | 168,7 | 4,834 |
| sec | 6 s | 16 s | 161,7 | 995 |
| agent | 13 s | 14 s | — | 1,472 |
| l2lap | 13 s | 41 s | 200,6 | 3,745 |

## 2. Thông số kỹ thuật của model

| Thông số | Giá trị |
|---|---|

## 3. Giới hạn sử dụng và độ tin cậy

Local không có hạn mức áp đặt như API; con số dưới đây là **công suất thực tế** máy làm được (1 slot, chạy liên tục).

| Thông số | Giá trị | Ghi chú |
|---|---|---|
| RPM (chat ngắn) | 8,8 | 60 / E2E trung vị; yêu cầu xếp hàng, không bị từ chối |
| TPM ra (sinh) | 9.318 | 1 luồng; nhiều luồng tối đa 0 (c=4) |
| TPM vào (đọc prompt) | 231.898 | prompt mới ~65K token; dài hơn thì chậm dần (xem bảng prefill) |
| RPD | 12.708 | chat ngắn, chạy 24/24 |
| Rate limit | Không có | Giới hạn thật là 1 yêu cầu được xử lý tại một thời điểm |
| Uptime trong buổi đo | 100,00% (185 lần kiểm /health) | Lâu dài cần chạy kiểm tra định kỳ (chưa cài) |
| Error rate | 0,00% (0/146 yêu cầu) | Lỗi HTTP / mất kết nối |
| Bị cắt vì hết max_tokens | 0 | Không tính là lỗi server nhưng tính là thất bại tác vụ |
| Công suất khi rảnh (model nạp sẵn) | 66 W ổ cắm (GPU 5 W, CPU 18 W) | Để server bật 24/24: 1,58 kWh ≈ 5.527 VND/ngày |

## 4. Chi phí cho mỗi tác vụ thành công (CPST)

CPST = tổng chi phí của **mọi lần thử** (kể cả lần sai) ÷ số lần thành công. Chi phí biên = chỉ tiền điện (phần cứng đã mua sẵn); chi phí đầy đủ = điện + khấu hao phần cứng theo thời gian chạy.

| Bộ tác vụ | Thành công | Token vào / ra TB | Thời gian TB | Điện TB mỗi lần (Wh) | W trung bình (GPU+CPU) | **CPST biên** | CPST đầy đủ | Thời gian cho 1 thành công | Token ra cho 1 thành công |
|---|---|---|---|---|---|---|---|---|---|
| l2 | 16/20 (80%) | 239 / 11,355 | 58 s | 4,55 | 214 | **20 VND** (0,076 ¢) | 63 VND | 1,2 phút | 14,194 |
| sechard | 21/24 (88%) | 24,660 / 4,834 | 35 s | 2,61 | 203 | **10 VND** (0,040 ¢) | 34 VND | 0,7 phút | 5,525 |
| sec | 30/32 (94%) | 5,808 / 995 | 8 s | 0,57 | 202 | **2 VND** (0,008 ¢) | 7 VND | 0,1 phút | 1,061 |
| agent | 3/3 (100%) | 52,311 / 1,472 | 12 s | 0,88 | 190 | **3 VND** (0,012 ¢) | 10 VND | 0,2 phút | 1,472 |
| l2lap | 8/10 (80%) | 266 / 3,745 | 19 s | 1,49 | 212 | **7 VND** (0,025 ¢) | 21 VND | 0,4 phút | 4,682 |
| **Tất cả** | 78/89 | | | 189,3 tổng | | **8 VND** | 27 VND | | |

Quy ra giá theo token để so với bảng giá API: chi phí biên ≈ **0.019 USD / 1M token** (vào + ra gộp), 0.060 USD / 1M token ra; chi phí đầy đủ ≈ 0.193 USD / 1M token ra.

### So với API (cùng số token mỗi tác vụ)

Một API có tỉ lệ thành công s và giá P (USD/1M token) có CPST = (token vào × P_vào + token ra × P_ra) / s. Model API thường nghĩ ít token hơn và đúng nhiều hơn, nên muốn so công bằng phải chạy chính bộ đề này trên API đó.

| Bộ | Hòa vốn với CPST biên của local: giá ra tối đa của API (USD/1M), nếu API đúng 100% | ... nếu API đúng bằng local |
|---|---|---|
| l2 | 0.067 | 0.053 |
| sechard | 0.082 | 0.072 |
| sec | 0.081 | 0.076 |
| agent | 0.080 | 0.080 |
| l2lap | 0.066 | 0.053 |

## 5. Thông số bổ sung nên theo dõi

| Thông số | Giá trị | Ý nghĩa |
|---|---|---|
| Khoảng cách giữa các token (ITL) P50 / P95 | 0 / 16 ms (chat; khựng lâu nhất 108 ms) | Độ mượt khi chữ chạy ra; MTP trả theo cụm nên P50 thấp, P95 cao hơn |
| Tỉ lệ phần suy nghĩ | chat 28% · tác vụ 84% (theo ký tự) | Phần lớn token (và tiền điện) đi vào suy nghĩ, không hiện ra |
| Hiệu suất năng lượng | 2.202 token ra / Wh ổ cắm · 0,45 Wh / 1K token | So máy/cấu hình với nhau; cao hơn là rẻ hơn |
| Nhiệt độ GPU cao nhất / VRAM cao nhất | 66 °C / 15.384 MiB của 16.311 | Theo dõi bóp xung vì nhiệt, tràn VRAM sang RAM chung |
| Tool call hợp lệ (agent) | 37/37 | Gọi công cụ sai cú pháp làm agent hỏng giữa chừng |
| Số lượt cho 1 tác vụ agent | 6,7 lượt, 52,311 token vào TB | Agent đọc lại lịch sử mỗi lượt: token vào lớn, nhờ cache mới rẻ |
| Độ ổn định khi chạy lại cùng đề | cùng đúng/sai 8/10 · cùng đáp án 8/10 | Thấp thì nên cho chạy 2 lần và so (tốn gấp đôi) |
| Trúng cache hội thoại | 100,0% token prompt (câu hỏi tiếp trên hội thoại ~65K) | Trượt cache = đọc lại cả hội thoại, chờ lâu |
| Tra cứu đúng trong ngữ cảnh dài | 20/20 (prompt ~4K–65K token) | Mốc 128K–448K: xem bảng prefill lab |
| Bị cắt vì hết max_tokens | 0 | Trả lời dở dang = thất bại |
