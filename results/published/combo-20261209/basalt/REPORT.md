# KPI vận hành + chi phí cho mỗi tác vụ thành công — Strata Qwen4 local

2026-12-10 01:43 · RTX 5060 Ti 16 GB · cấu hình hằng ngày (512K YaRN 2, spec 3, MTP 1207) · đo qua proxy 8088 trừ khi ghi khác

**Giả định chi phí** (đổi bằng tham số): điện 3,500 VND/kWh · phần còn lại của máy 35 W · hiệu suất nguồn 88% · khấu hao 14,000,000 VND / 3 năm / 6 giờ mỗi ngày = 2,131 VND/giờ · 1 USD = 26,300 VND. GPU đo bằng nvidia-smi, gói CPU đo bằng bộ đếm RAPL; RAM/bo mạch/quạt là giả định.

## 1. Tốc độ xử lý

| Loại yêu cầu | n | TTFT P50 | TTFT P95 | TTFT P99 | Chữ trả lời đầu (TTFA) P50 | TPS P50 | E2E P50 | E2E P95 | Đúng |
|---|---|---|---|---|---|---|---|---|---|
| Chat ngắn (proxy tự chọn mức nghĩ) | 20 | 0,27 s | 0,33 s | 0,43 s | 1,26 s | 151,9 | 7,36 s | 13,35 s | — |
| Prompt mới ~4K token, không nghĩ | 5 | 0,90 s | 1,12 s | 1,12 s | 0,90 s | 79,2 | 0,99 s | 1,22 s | 5/5 |
| Prompt mới ~16K token, không nghĩ | 5 | 1,85 s | 1,87 s | 1,87 s | 1,85 s | 74,8 | 1,97 s | 1,98 s | 5/5 |
| Prompt mới ~65K token, không nghĩ | 5 | 7,39 s | 7,53 s | 7,53 s | 7,39 s | 131,5 | 7,45 s | 7,59 s | 5/5 |
| Câu hỏi tiếp trên hội thoại ~65K token có cache | 5 | 0,13 s | 0,14 s | 0,14 s | 0,13 s | 146,1 | 0,18 s | 0,20 s | 5/5 |

TTFT trên **mọi yêu cầu** của buổi đo (n=145): P50 0,38 s · P95 6,01 s · P99 7,53 s · lớn nhất 54,12 s. P99 chỉ đáng tin khi n ≥ 100; dưới mức đó nó gần như là giá trị lớn nhất.

TTFT = token đầu tiên (kể cả token suy nghĩ). TTFA = chữ đầu tiên của câu trả lời (người dùng thật sự thấy). Với mức nghĩ high, TTFA ≈ thời gian suy nghĩ.

| Bộ tác vụ | E2E P50 | E2E P95 | TPS P50 (sinh) | Token ra TB |
|---|---|---|---|---|
| l2 | 23 s | 100 s | 287,1 | 12,780 |
| sechard | 10 s | 61 s | 172,8 | 3,471 |
| sec | 6 s | 15 s | 164,3 | 1,265 |
| agent | 9 s | 12 s | — | 1,444 |
| l2lap | 10 s | 32 s | 276,4 | 3,979 |

## 2. Thông số kỹ thuật của model

| Thông số | Giá trị |
|---|---|

## 3. Giới hạn sử dụng và độ tin cậy

Local không có hạn mức áp đặt như API; con số dưới đây là **công suất thực tế** máy làm được (1 slot, chạy liên tục).

| Thông số | Giá trị | Ghi chú |
|---|---|---|
| RPM (chat ngắn) | 8,2 | 60 / E2E trung vị; yêu cầu xếp hàng, không bị từ chối |
| TPM ra (sinh) | 9.114 | 1 luồng; nhiều luồng tối đa 0 (c=4) |
| TPM vào (đọc prompt) | 531.417 | prompt mới ~65K token; dài hơn thì chậm dần (xem bảng prefill) |
| RPD | 11.739 | chat ngắn, chạy 24/24 |
| Rate limit | Không có | Giới hạn thật là 1 yêu cầu được xử lý tại một thời điểm |
| Uptime trong buổi đo | 100,00% (134 lần kiểm /health) | Lâu dài cần chạy kiểm tra định kỳ (chưa cài) |
| Error rate | 0,00% (0/145 yêu cầu) | Lỗi HTTP / mất kết nối |
| Bị cắt vì hết max_tokens | 0 | Không tính là lỗi server nhưng tính là thất bại tác vụ |
| Công suất khi rảnh (model nạp sẵn) | 83 W ổ cắm (GPU 4 W, CPU 35 W) | Để server bật 24/24: 2,00 kWh ≈ 7.006 VND/ngày |

## 4. Chi phí cho mỗi tác vụ thành công (CPST)

CPST = tổng chi phí của **mọi lần thử** (kể cả lần sai) ÷ số lần thành công. Chi phí biên = chỉ tiền điện (phần cứng đã mua sẵn); chi phí đầy đủ = điện + khấu hao phần cứng theo thời gian chạy.

| Bộ tác vụ | Thành công | Token vào / ra TB | Thời gian TB | Điện TB mỗi lần (Wh) | W trung bình (GPU+CPU) | **CPST biên** | CPST đầy đủ | Thời gian cho 1 thành công | Token ra cho 1 thành công |
|---|---|---|---|---|---|---|---|---|---|
| l2 | 16/20 (80%) | 239 / 12,780 | 45 s | 3,59 | 216 | **16 VND** (0,060 ¢) | 49 VND | 0,9 phút | 15,976 |
| sechard | 21/24 (88%) | 24,660 / 3,471 | 19 s | 1,46 | 213 | **6 VND** (0,022 ¢) | 18 VND | 0,4 phút | 3,967 |
| sec | 32/32 (100%) | 5,808 / 1,265 | 7 s | 0,56 | 208 | **2 VND** (0,007 ¢) | 6 VND | 0,1 phút | 1,265 |
| agent | 3/3 (100%) | 39,523 / 1,444 | 10 s | 0,72 | 194 | **3 VND** (0,010 ¢) | 8 VND | 0,2 phút | 1,444 |
| l2lap | 9/10 (90%) | 266 / 3,979 | 14 s | 1,11 | 215 | **4 VND** (0,016 ¢) | 14 VND | 0,3 phút | 4,421 |
| **Tất cả** | 81/89 | | | 138,2 tổng | | **6 VND** | 19 VND | | |

Quy ra giá theo token để so với bảng giá API: chi phí biên ≈ **0.014 USD / 1M token** (vào + ra gộp), 0.043 USD / 1M token ra; chi phí đầy đủ ≈ 0.137 USD / 1M token ra.

### So với API (cùng số token mỗi tác vụ)

Một API có tỉ lệ thành công s và giá P (USD/1M token) có CPST = (token vào × P_vào + token ra × P_ra) / s. Model API thường nghĩ ít token hơn và đúng nhiều hơn, nên muốn so công bằng phải chạy chính bộ đề này trên API đó.

| Bộ | Hòa vốn với CPST biên của local: giá ra tối đa của API (USD/1M), nếu API đúng 100% | ... nếu API đúng bằng local |
|---|---|---|
| l2 | 0.047 | 0.037 |
| sechard | 0.064 | 0.056 |
| sec | 0.059 | 0.059 |
| agent | 0.066 | 0.066 |
| l2lap | 0.041 | 0.037 |

## 5. Thông số bổ sung nên theo dõi

| Thông số | Giá trị | Ý nghĩa |
|---|---|---|
| Khoảng cách giữa các token (ITL) P50 / P95 | 0 / 18 ms (chat; khựng lâu nhất 42 ms) | Độ mượt khi chữ chạy ra; MTP trả theo cụm nên P50 thấp, P95 cao hơn |
| Tỉ lệ phần suy nghĩ | chat 31% · tác vụ 83% (theo ký tự) | Phần lớn token (và tiền điện) đi vào suy nghĩ, không hiện ra |
| Hiệu suất năng lượng | 3.064 token ra / Wh ổ cắm · 0,33 Wh / 1K token | So máy/cấu hình với nhau; cao hơn là rẻ hơn |
| Nhiệt độ GPU cao nhất / VRAM cao nhất | 71 °C / 15.451 MiB của 16.311 | Theo dõi bóp xung vì nhiệt, tràn VRAM sang RAM chung |
| Tool call hợp lệ (agent) | 34/34 | Gọi công cụ sai cú pháp làm agent hỏng giữa chừng |
| Số lượt cho 1 tác vụ agent | 6,3 lượt, 39,523 token vào TB | Agent đọc lại lịch sử mỗi lượt: token vào lớn, nhờ cache mới rẻ |
| Độ ổn định khi chạy lại cùng đề | cùng đúng/sai 9/10 · cùng đáp án 9/10 | Thấp thì nên cho chạy 2 lần và so (tốn gấp đôi) |
| Trúng cache hội thoại | 100,0% token prompt (câu hỏi tiếp trên hội thoại ~65K) | Trượt cache = đọc lại cả hội thoại, chờ lâu |
| Tra cứu đúng trong ngữ cảnh dài | 20/20 (prompt ~4K–65K token) | Mốc 128K–448K: xem bảng prefill lab |
| Bị cắt vì hết max_tokens | 0 | Trả lời dở dang = thất bại |
