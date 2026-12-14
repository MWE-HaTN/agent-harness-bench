# KPI vận hành + chi phí cho mỗi tác vụ thành công — Strata Qwen4 local

2026-12-10 04:50 · RTX 5060 Ti 16 GB · cấu hình hằng ngày (512K YaRN 2, spec 3, MTP 1207) · đo qua proxy 8088 trừ khi ghi khác

**Giả định chi phí** (đổi bằng tham số): điện 3,500 VND/kWh · phần còn lại của máy 35 W · hiệu suất nguồn 88% · khấu hao 14,000,000 VND / 3 năm / 6 giờ mỗi ngày = 2,131 VND/giờ · 1 USD = 26,300 VND. GPU đo bằng nvidia-smi, gói CPU đo bằng bộ đếm RAPL; RAM/bo mạch/quạt là giả định.

## 1. Tốc độ xử lý

| Loại yêu cầu | n | TTFT P50 | TTFT P95 | TTFT P99 | Chữ trả lời đầu (TTFA) P50 | TPS P50 | E2E P50 | E2E P95 | Đúng |
|---|---|---|---|---|---|---|---|---|---|
| Chat ngắn (proxy tự chọn mức nghĩ) | 20 | 0,32 s | 0,41 s | 0,45 s | 1,95 s | 131,4 | 6,22 s | 17,42 s | — |
| Prompt mới ~4K token, không nghĩ | 5 | 1,56 s | 1,57 s | 1,57 s | 1,56 s | 99,0 | 1,64 s | 1,65 s | 5/5 |
| Prompt mới ~16K token, không nghĩ | 5 | 4,61 s | 4,62 s | 4,62 s | 4,61 s | 148,0 | 4,65 s | 4,67 s | 5/5 |
| Prompt mới ~65K token, không nghĩ | 5 | 18,32 s | 18,35 s | 18,35 s | 18,32 s | 153,7 | 18,38 s | 18,41 s | 5/5 |
| Câu hỏi tiếp trên hội thoại ~65K token có cache | 5 | 0,16 s | 0,19 s | 0,19 s | 0,16 s | 114,6 | 0,24 s | 0,26 s | 5/5 |

TTFT trên **mọi yêu cầu** của buổi đo (n=147): P50 0,50 s · P95 16,35 s · P99 18,35 s · lớn nhất 160,74 s. P99 chỉ đáng tin khi n ≥ 100; dưới mức đó nó gần như là giá trị lớn nhất.

TTFT = token đầu tiên (kể cả token suy nghĩ). TTFA = chữ đầu tiên của câu trả lời (người dùng thật sự thấy). Với mức nghĩ high, TTFA ≈ thời gian suy nghĩ.

| Bộ tác vụ | E2E P50 | E2E P95 | TPS P50 (sinh) | Token ra TB |
|---|---|---|---|---|
| l2 | 39 s | 153 s | 170,3 | 12,519 |
| sechard | 17 s | 145 s | 136,1 | 3,951 |
| sec | 9 s | 22 s | 133,2 | 1,195 |
| agent | 16 s | 19 s | — | 1,657 |
| l2lap | 18 s | 74 s | 169,8 | 4,344 |

## 2. Thông số kỹ thuật của model

| Thông số | Giá trị |
|---|---|

## 3. Giới hạn sử dụng và độ tin cậy

Local không có hạn mức áp đặt như API; con số dưới đây là **công suất thực tế** máy làm được (1 slot, chạy liên tục).

| Thông số | Giá trị | Ghi chú |
|---|---|---|
| RPM (chat ngắn) | 9,6 | 60 / E2E trung vị; yêu cầu xếp hàng, không bị từ chối |
| TPM ra (sinh) | 7.884 | 1 luồng; nhiều luồng tối đa 0 (c=4) |
| TPM vào (đọc prompt) | 214.160 | prompt mới ~65K token; dài hơn thì chậm dần (xem bảng prefill) |
| RPD | 13.893 | chat ngắn, chạy 24/24 |
| Rate limit | Không có | Giới hạn thật là 1 yêu cầu được xử lý tại một thời điểm |
| Uptime trong buổi đo | 100,00% (220 lần kiểm /health) | Lâu dài cần chạy kiểm tra định kỳ (chưa cài) |
| Error rate | 0,00% (0/147 yêu cầu) | Lỗi HTTP / mất kết nối |
| Bị cắt vì hết max_tokens | 0 | Không tính là lỗi server nhưng tính là thất bại tác vụ |
| Công suất khi rảnh (model nạp sẵn) | 66 W ổ cắm (GPU 5 W, CPU 18 W) | Để server bật 24/24: 1,57 kWh ≈ 5.508 VND/ngày |

## 4. Chi phí cho mỗi tác vụ thành công (CPST)

CPST = tổng chi phí của **mọi lần thử** (kể cả lần sai) ÷ số lần thành công. Chi phí biên = chỉ tiền điện (phần cứng đã mua sẵn); chi phí đầy đủ = điện + khấu hao phần cứng theo thời gian chạy.

| Bộ tác vụ | Thành công | Token vào / ra TB | Thời gian TB | Điện TB mỗi lần (Wh) | W trung bình (GPU+CPU) | **CPST biên** | CPST đầy đủ | Thời gian cho 1 thành công | Token ra cho 1 thành công |
|---|---|---|---|---|---|---|---|---|---|
| l2 | 17/20 (85%) | 239 / 12,519 | 74 s | 5,71 | 210 | **24 VND** (0,089 ¢) | 75 VND | 1,4 phút | 14,728 |
| sechard | 22/24 (92%) | 24,660 / 3,951 | 35 s | 2,58 | 199 | **10 VND** (0,037 ¢) | 32 VND | 0,6 phút | 4,310 |
| sec | 32/32 (100%) | 5,808 / 1,195 | 10 s | 0,75 | 199 | **3 VND** (0,010 ¢) | 9 VND | 0,2 phút | 1,195 |
| agent | 3/3 (100%) | 63,368 / 1,657 | 16 s | 1,12 | 187 | **4 VND** (0,015 ¢) | 13 VND | 0,3 phút | 1,657 |
| l2lap | 8/10 (80%) | 266 / 4,344 | 26 s | 1,97 | 209 | **9 VND** (0,033 ¢) | 28 VND | 0,5 phút | 5,430 |
| **Tất cả** | 82/89 | | | 223,2 tổng | | **10 VND** | 31 VND | | |

Quy ra giá theo token để so với bảng giá API: chi phí biên ≈ **0.021 USD / 1M token** (vào + ra gộp), 0.069 USD / 1M token ra; chi phí đầy đủ ≈ 0.222 USD / 1M token ra.

### So với API (cùng số token mỗi tác vụ)

Một API có tỉ lệ thành công s và giá P (USD/1M token) có CPST = (token vào × P_vào + token ra × P_ra) / s. Model API thường nghĩ ít token hơn và đúng nhiều hơn, nên muốn so công bằng phải chạy chính bộ đề này trên API đó.

| Bộ | Hòa vốn với CPST biên của local: giá ra tối đa của API (USD/1M), nếu API đúng 100% | ... nếu API đúng bằng local |
|---|---|---|
| l2 | 0.071 | 0.061 |
| sechard | 0.095 | 0.087 |
| sec | 0.083 | 0.083 |
| agent | 0.090 | 0.090 |
| l2lap | 0.075 | 0.060 |

## 5. Thông số bổ sung nên theo dõi

| Thông số | Giá trị | Ý nghĩa |
|---|---|---|
| Khoảng cách giữa các token (ITL) P50 / P95 | 0 / 20 ms (chat; khựng lâu nhất 180 ms) | Độ mượt khi chữ chạy ra; MTP trả theo cụm nên P50 thấp, P95 cao hơn |
| Tỉ lệ phần suy nghĩ | chat 30% · tác vụ 84% (theo ký tự) | Phần lớn token (và tiền điện) đi vào suy nghĩ, không hiện ra |
| Hiệu suất năng lượng | 1.935 token ra / Wh ổ cắm · 0,52 Wh / 1K token | So máy/cấu hình với nhau; cao hơn là rẻ hơn |
| Nhiệt độ GPU cao nhất / VRAM cao nhất | 67 °C / 15.425 MiB của 16.311 | Theo dõi bóp xung vì nhiệt, tràn VRAM sang RAM chung |
| Tool call hợp lệ (agent) | 36/36 | Gọi công cụ sai cú pháp làm agent hỏng giữa chừng |
| Số lượt cho 1 tác vụ agent | 7,0 lượt, 63,368 token vào TB | Agent đọc lại lịch sử mỗi lượt: token vào lớn, nhờ cache mới rẻ |
| Độ ổn định khi chạy lại cùng đề | cùng đúng/sai 8/10 · cùng đáp án 8/10 | Thấp thì nên cho chạy 2 lần và so (tốn gấp đôi) |
| Trúng cache hội thoại | 100,0% token prompt (câu hỏi tiếp trên hội thoại ~65K) | Trượt cache = đọc lại cả hội thoại, chờ lâu |
| Tra cứu đúng trong ngữ cảnh dài | 20/20 (prompt ~4K–65K token) | Mốc 128K–448K: xem bảng prefill lab |
| Bị cắt vì hết max_tokens | 0 | Trả lời dở dang = thất bại |
