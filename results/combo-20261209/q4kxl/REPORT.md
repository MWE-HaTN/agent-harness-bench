# KPI vận hành + chi phí cho mỗi tác vụ thành công — Strata Qwen4 local

2026-12-10 03:17 · RTX 5060 Ti 16 GB · cấu hình hằng ngày (512K YaRN 2, spec 3, MTP 1207) · đo qua proxy 8088 trừ khi ghi khác

**Giả định chi phí** (đổi bằng tham số): điện 3,500 VND/kWh · phần còn lại của máy 35 W · hiệu suất nguồn 88% · khấu hao 14,000,000 VND / 3 năm / 6 giờ mỗi ngày = 2,131 VND/giờ · 1 USD = 26,300 VND. GPU đo bằng nvidia-smi, gói CPU đo bằng bộ đếm RAPL; RAM/bo mạch/quạt là giả định.

## 1. Tốc độ xử lý

| Loại yêu cầu | n | TTFT P50 | TTFT P95 | TTFT P99 | Chữ trả lời đầu (TTFA) P50 | TPS P50 | E2E P50 | E2E P95 | Đúng |
|---|---|---|---|---|---|---|---|---|---|
| Chat ngắn (proxy tự chọn mức nghĩ) | 20 | 0,55 s | 0,58 s | 0,72 s | 2,48 s | 128,7 | 7,46 s | 17,37 s | — |
| Prompt mới ~4K token, không nghĩ | 5 | 1,59 s | 1,61 s | 1,61 s | 1,59 s | 94,5 | 1,68 s | 1,70 s | 5/5 |
| Prompt mới ~16K token, không nghĩ | 5 | 4,23 s | 4,26 s | 4,26 s | 4,23 s | 138,7 | 4,29 s | 4,32 s | 5/5 |
| Prompt mới ~65K token, không nghĩ | 5 | 16,92 s | 16,94 s | 16,94 s | 16,92 s | 148,0 | 16,97 s | 17,02 s | 5/5 |
| Câu hỏi tiếp trên hội thoại ~65K token có cache | 5 | 0,41 s | 0,42 s | 0,42 s | 0,41 s | 135,4 | 0,47 s | 0,48 s | 5/5 |

TTFT trên **mọi yêu cầu** của buổi đo (n=148): P50 0,78 s · P95 15,47 s · P99 17,05 s · lớn nhất 154,42 s. P99 chỉ đáng tin khi n ≥ 100; dưới mức đó nó gần như là giá trị lớn nhất.

TTFT = token đầu tiên (kể cả token suy nghĩ). TTFA = chữ đầu tiên của câu trả lời (người dùng thật sự thấy). Với mức nghĩ high, TTFA ≈ thời gian suy nghĩ.

| Bộ tác vụ | E2E P50 | E2E P95 | TPS P50 (sinh) | Token ra TB |
|---|---|---|---|---|
| l2 | 27 s | 162 s | 168,9 | 12,446 |
| sechard | 15 s | 151 s | 130,9 | 3,563 |
| sec | 10 s | 26 s | 132,1 | 1,361 |
| agent | 17 s | 19 s | — | 1,621 |
| l2lap | 12 s | 61 s | 165,3 | 3,786 |

## 2. Thông số kỹ thuật của model

| Thông số | Giá trị |
|---|---|

## 3. Giới hạn sử dụng và độ tin cậy

Local không có hạn mức áp đặt như API; con số dưới đây là **công suất thực tế** máy làm được (1 slot, chạy liên tục).

| Thông số | Giá trị | Ghi chú |
|---|---|---|
| RPM (chat ngắn) | 8,0 | 60 / E2E trung vị; yêu cầu xếp hàng, không bị từ chối |
| TPM ra (sinh) | 7.722 | 1 luồng; nhiều luồng tối đa 0 (c=4) |
| TPM vào (đọc prompt) | 232.171 | prompt mới ~65K token; dài hơn thì chậm dần (xem bảng prefill) |
| RPD | 11.583 | chat ngắn, chạy 24/24 |
| Rate limit | Không có | Giới hạn thật là 1 yêu cầu được xử lý tại một thời điểm |
| Uptime trong buổi đo | 100,00% (220 lần kiểm /health) | Lâu dài cần chạy kiểm tra định kỳ (chưa cài) |
| Error rate | 0,00% (0/148 yêu cầu) | Lỗi HTTP / mất kết nối |
| Bị cắt vì hết max_tokens | 0 | Không tính là lỗi server nhưng tính là thất bại tác vụ |
| Công suất khi rảnh (model nạp sẵn) | 73 W ổ cắm (GPU 4 W, CPU 24 W) | Để server bật 24/24: 1,74 kWh ≈ 6.100 VND/ngày |

## 4. Chi phí cho mỗi tác vụ thành công (CPST)

CPST = tổng chi phí của **mọi lần thử** (kể cả lần sai) ÷ số lần thành công. Chi phí biên = chỉ tiền điện (phần cứng đã mua sẵn); chi phí đầy đủ = điện + khấu hao phần cứng theo thời gian chạy.

| Bộ tác vụ | Thành công | Token vào / ra TB | Thời gian TB | Điện TB mỗi lần (Wh) | W trung bình (GPU+CPU) | **CPST biên** | CPST đầy đủ | Thời gian cho 1 thành công | Token ra cho 1 thành công |
|---|---|---|---|---|---|---|---|---|---|
| l2 | 14/20 (70%) | 239 / 12,446 | 74 s | 5,83 | 215 | **29 VND** (0,111 ¢) | 92 VND | 1,8 phút | 17,780 |
| sechard | 23/24 (96%) | 24,660 / 3,563 | 34 s | 2,48 | 200 | **9 VND** (0,034 ¢) | 30 VND | 0,6 phút | 3,718 |
| sec | 30/32 (94%) | 5,808 / 1,361 | 12 s | 0,85 | 197 | **3 VND** (0,012 ¢) | 10 VND | 0,2 phút | 1,452 |
| agent | 3/3 (100%) | 67,316 / 1,621 | 17 s | 1,15 | 174 | **4 VND** (0,015 ¢) | 14 VND | 0,3 phút | 1,621 |
| l2lap | 8/10 (80%) | 266 / 3,786 | 23 s | 1,74 | 209 | **8 VND** (0,029 ¢) | 24 VND | 0,5 phút | 4,732 |
| **Tất cả** | 78/89 | | | 224,3 tổng | | **10 VND** | 32 VND | | |

Quy ra giá theo token để so với bảng giá API: chi phí biên ≈ **0.021 USD / 1M token** (vào + ra gộp), 0.071 USD / 1M token ra; chi phí đầy đủ ≈ 0.228 USD / 1M token ra.

### So với API (cùng số token mỗi tác vụ)

Một API có tỉ lệ thành công s và giá P (USD/1M token) có CPST = (token vào × P_vào + token ra × P_ra) / s. Model API thường nghĩ ít token hơn và đúng nhiều hơn, nên muốn so công bằng phải chạy chính bộ đề này trên API đó.

| Bộ | Hòa vốn với CPST biên của local: giá ra tối đa của API (USD/1M), nếu API đúng 100% | ... nếu API đúng bằng local |
|---|---|---|
| l2 | 0.089 | 0.062 |
| sechard | 0.097 | 0.093 |
| sec | 0.089 | 0.083 |
| agent | 0.094 | 0.094 |
| l2lap | 0.077 | 0.061 |

## 5. Thông số bổ sung nên theo dõi

| Thông số | Giá trị | Ý nghĩa |
|---|---|---|
| Khoảng cách giữa các token (ITL) P50 / P95 | 0 / 21 ms (chat; khựng lâu nhất 134 ms) | Độ mượt khi chữ chạy ra; MTP trả theo cụm nên P50 thấp, P95 cao hơn |
| Tỉ lệ phần suy nghĩ | chat 33% · tác vụ 83% (theo ký tự) | Phần lớn token (và tiền điện) đi vào suy nghĩ, không hiện ra |
| Hiệu suất năng lượng | 1.876 token ra / Wh ổ cắm · 0,53 Wh / 1K token | So máy/cấu hình với nhau; cao hơn là rẻ hơn |
| Nhiệt độ GPU cao nhất / VRAM cao nhất | 67 °C / 15.401 MiB của 16.311 | Theo dõi bóp xung vì nhiệt, tràn VRAM sang RAM chung |
| Tool call hợp lệ (agent) | 36/36 | Gọi công cụ sai cú pháp làm agent hỏng giữa chừng |
| Số lượt cho 1 tác vụ agent | 7,3 lượt, 67,316 token vào TB | Agent đọc lại lịch sử mỗi lượt: token vào lớn, nhờ cache mới rẻ |
| Độ ổn định khi chạy lại cùng đề | cùng đúng/sai 8/10 · cùng đáp án 8/10 | Thấp thì nên cho chạy 2 lần và so (tốn gấp đôi) |
| Trúng cache hội thoại | 100,0% token prompt (câu hỏi tiếp trên hội thoại ~65K) | Trượt cache = đọc lại cả hội thoại, chờ lâu |
| Tra cứu đúng trong ngữ cảnh dài | 20/20 (prompt ~4K–65K token) | Mốc 128K–448K: xem bảng prefill lab |
| Bị cắt vì hết max_tokens | 0 | Trả lời dở dang = thất bại |
