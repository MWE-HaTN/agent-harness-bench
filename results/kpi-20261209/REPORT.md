# KPI vận hành + chi phí cho mỗi tác vụ thành công — Strata Qwen4 local

2026-12-09 21:31 · RTX 5060 Ti 16 GB · cấu hình hằng ngày (512K YaRN 2, spec 3, MTP 1207) · đo qua proxy 8088 trừ khi ghi khác

**Giả định chi phí** (đổi bằng tham số): điện 3,500 VND/kWh · phần còn lại của máy 35 W · hiệu suất nguồn 88% · khấu hao 14,000,000 VND / 3 năm / 6 giờ mỗi ngày = 2,131 VND/giờ · 1 USD = 26,300 VND. GPU đo bằng nvidia-smi, gói CPU đo bằng bộ đếm RAPL; RAM/bo mạch/quạt là giả định.

## 1. Tốc độ xử lý

| Loại yêu cầu | n | TTFT P50 | TTFT P95 | TTFT P99 | Chữ trả lời đầu (TTFA) P50 | TPS P50 | E2E P50 | E2E P95 | Đúng |
|---|---|---|---|---|---|---|---|---|---|
| Chat ngắn (proxy tự chọn mức nghĩ) | 20 | 0,35 s | 0,43 s | 0,46 s | 2,72 s | 127,4 | 6,99 s | 18,82 s | — |
| Prompt mới ~4K token, không nghĩ | 5 | 1,41 s | 1,62 s | 1,62 s | 1,41 s | 121,1 | 1,48 s | 1,70 s | 5/5 |
| Prompt mới ~16K token, không nghĩ | 5 | 4,25 s | 4,30 s | 4,30 s | 4,25 s | 154,6 | 4,30 s | 4,35 s | 5/5 |
| Prompt mới ~65K token, không nghĩ | 5 | 17,30 s | 18,45 s | 18,45 s | 17,30 s | 151,5 | 17,35 s | 18,51 s | 5/5 |
| Câu hỏi tiếp trên hội thoại ~65K token có cache | 5 | 0,30 s | 0,31 s | 0,31 s | 0,30 s | 146,1 | 0,35 s | 0,36 s | 5/5 |

TTFT trên **mọi yêu cầu** của buổi đo (n=147): P50 0,53 s · P95 16,48 s · P99 19,30 s · lớn nhất 176,56 s. P99 chỉ đáng tin khi n ≥ 100; dưới mức đó nó gần như là giá trị lớn nhất.

TTFT = token đầu tiên (kể cả token suy nghĩ). TTFA = chữ đầu tiên của câu trả lời (người dùng thật sự thấy). Với mức nghĩ high, TTFA ≈ thời gian suy nghĩ.

| Bộ tác vụ | E2E P50 | E2E P95 | TPS P50 (sinh) | Token ra TB |
|---|---|---|---|---|
| l2 | 41 s | 185 s | 147,3 | 12,593 |
| sechard | 18 s | 159 s | 125,6 | 3,227 |
| sec | 8 s | 24 s | 133,0 | 1,132 |
| agent | 12 s | 16 s | — | 1,468 |
| l2lap | 17 s | 102 s | 176,5 | 5,217 |

### Đồng thời

| Cấu hình | c | Tổng tok/s | TPS mỗi luồng | TTFT P50 | TTFT lớn nhất | E2E lớn nhất |
|---|---|---|---|---|---|---|
| 1 slot (hằng ngày) | 1 | 85,5 | 97,4 | 0,31 s | 0,77 s | 2,87 s |
| 1 slot (hằng ngày) | 2 | 91,4 | 103,0 | 0,26 s | 2,65 s | 4,52 s |
| 1 slot (hằng ngày) | 4 | 86,1 | 103,2 | 2,88 s | 8,03 s | 10,37 s |
| p2-batchmtp (thử, chưa áp dụng) | 1 | 88,9 | 113,8 | 0,47 s | 0,57 s | 2,79 s |
| p2-batchmtp (thử, chưa áp dụng) | 2 | 107,0 | 66,7 | 0,46 s | 0,98 s | 3,61 s |
| p2-batchmtp (thử, chưa áp dụng) | 4 | 115,8 | 67,5 | 1,01 s | 5,28 s | 7,42 s |

### Khởi động nguội (tắt hẳn Strata rồi bật lại, file model đã nằm trong cache RAM của Windows)

| Lần | Tới lúc sẵn sàng | Token đầu của yêu cầu đầu | Tổng |
|---|---|---|---|
| 1 | 18,4 s | 0,30 s | 18,9 s |
| 2 | 16,8 s | 0,28 s | 17,3 s |
| 3 | 16,8 s | 0,27 s | 17,4 s |

Sau khi khởi động lại Windows (file model không còn trong RAM) sẽ chậm hơn vì phải đọc ~50 GB từ SSD; chưa đo.

## 2. Thông số kỹ thuật của model

| Thông số | Giá trị |
|---|---|
| Context Window | 524,288 token đang dùng (YaRN ×2); model gốc huấn luyện 262.144, metadata GGUF ghi 1,048,576 (cần YaRN ×4) |
| Max Input Tokens | ≈ 524,288 trừ số token ra đã đặt; prompt vượt cửa sổ thì bị từ chối (HTTP 400), không cắt ngầm |
| Max Output Tokens | Không có trần riêng: bỏ trống max_tokens = phần còn lại của cửa sổ; prompt + max_tokens vượt thì server tự hạ max_tokens |
| Max Reasoning Tokens | Không có ngân sách suy nghĩ riêng (reasoning_budget_tokens = 0), dùng chung max_tokens; đã gặp tới ~28K token suy nghĩ cho 1 đề |
| Knowledge Cutoff | Không ghi trong metadata GGUF, nhà phát hành không công bố trong file → chưa xác định |
| Parameters | 35.4 tỷ trọng số tính toán ("35B") + 21.0 tỷ bảng tra embedding theo lớp (PLE) = 56.4 tỷ trong file |
| Active Parameters | ≈ 3.4 tỷ / token (8/256 expert, chưa tính bảng tra) → "A3B" |
| Architecture | MoE (qwen4exp), 40 lớp + 1 lớp MTP, 256 expert, chiều ẩn 2048 |
| Quantization | GGUF trộn, TB 4.7 bit/trọng số: IQ4_NL 37.2%, Q4_K 26.7%, IQ4_XS 22.9%, Q5_K 9.1%, Q8_0 3.1%, Q6_K 0.9% · KV cache int8 |
| Model Version | Qwen4-35B-A3B abliterated (Mix-33G, pack Orca trunk40) · Strata engine 0.1.77 · MTP qwen4-unsloth-rt-1207 · spec 3 / min-p 0.5 |
| Reasoning Effort | none / low / medium / high / xhigh; proxy 8088 tự chọn (mặc định high); đo 09/12: xhigh = high (21/30 = 21/30) |
| Giấy phép | apache-2.0 |

## 3. Giới hạn sử dụng và độ tin cậy

Local không có hạn mức áp đặt như API; con số dưới đây là **công suất thực tế** máy làm được (1 slot, chạy liên tục).

| Thông số | Giá trị | Ghi chú |
|---|---|---|
| RPM (chat ngắn) | 8,6 | 60 / E2E trung vị; yêu cầu xếp hàng, không bị từ chối |
| TPM ra (sinh) | 7.644 | 1 luồng; nhiều luồng tối đa 7.068 (c=4) |
| TPM vào (đọc prompt) | 226.906 | prompt mới ~65K token; dài hơn thì chậm dần (xem bảng prefill) |
| RPD | 12.355 | chat ngắn, chạy 24/24 |
| Rate limit | Không có | Giới hạn thật là 1 yêu cầu được xử lý tại một thời điểm |
| Uptime trong buổi đo | 100,00% (239 lần kiểm /health) | Lâu dài cần chạy kiểm tra định kỳ (chưa cài) |
| Error rate | 0,00% (0/189 yêu cầu) | Lỗi HTTP / mất kết nối |
| Bị cắt vì hết max_tokens | 0 | Không tính là lỗi server nhưng tính là thất bại tác vụ |
| Công suất khi rảnh (model nạp sẵn) | 84 W ổ cắm (GPU 9 W, CPU 29 W) | Để server bật 24/24: 2,01 kWh ≈ 7.025 VND/ngày |

## 4. Chi phí cho mỗi tác vụ thành công (CPST)

CPST = tổng chi phí của **mọi lần thử** (kể cả lần sai) ÷ số lần thành công. Chi phí biên = chỉ tiền điện (phần cứng đã mua sẵn); chi phí đầy đủ = điện + khấu hao phần cứng theo thời gian chạy.

| Bộ tác vụ | Thành công | Token vào / ra TB | Thời gian TB | Điện TB mỗi lần (Wh) | W trung bình (GPU+CPU) | **CPST biên** | CPST đầy đủ | Thời gian cho 1 thành công | Token ra cho 1 thành công |
|---|---|---|---|---|---|---|---|---|---|
| l2 | 15/20 (75%) | 239 / 12,593 | 85 s | 6,55 | 210 | **31 VND** (0,116 ¢) | 97 VND | 1,9 phút | 16,791 |
| sechard | 22/24 (92%) | 24,660 / 3,227 | 33 s | 2,42 | 200 | **9 VND** (0,035 ¢) | 30 VND | 0,6 phút | 3,520 |
| sec | 31/32 (97%) | 5,808 / 1,132 | 10 s | 0,76 | 201 | **3 VND** (0,010 ¢) | 9 VND | 0,2 phút | 1,169 |
| agent | 3/3 (100%) | 61,008 / 1,468 | 14 s | 0,99 | 194 | **3 VND** (0,013 ¢) | 12 VND | 0,2 phút | 1,468 |
| l2lap | 10/10 (100%) | 266 / 5,217 | 29 s | 2,30 | 216 | **8 VND** (0,031 ¢) | 25 VND | 0,5 phút | 5,217 |
| **Tất cả** | 81/89 | | | 239,2 tổng | | **10 VND** | 33 VND | | |

Quy ra giá theo token để so với bảng giá API: chi phí biên ≈ **0.023 USD / 1M token** (vào + ra gộp), 0.075 USD / 1M token ra; chi phí đầy đủ ≈ 0.242 USD / 1M token ra.

### So với API (cùng số token mỗi tác vụ)

Một API có tỉ lệ thành công s và giá P (USD/1M token) có CPST = (token vào × P_vào + token ra × P_ra) / s. Model API thường nghĩ ít token hơn và đúng nhiều hơn, nên muốn so công bằng phải chạy chính bộ đề này trên API đó.

| Bộ | Hòa vốn với CPST biên của local: giá ra tối đa của API (USD/1M), nếu API đúng 100% | ... nếu API đúng bằng local |
|---|---|---|
| l2 | 0.092 | 0.069 |
| sechard | 0.109 | 0.100 |
| sec | 0.092 | 0.089 |
| agent | 0.090 | 0.090 |
| l2lap | 0.059 | 0.059 |

## 5. Thông số bổ sung nên theo dõi

| Thông số | Giá trị | Ý nghĩa |
|---|---|---|
| Khoảng cách giữa các token (ITL) P50 / P95 | 0 / 21 ms (chat; khựng lâu nhất 132 ms) | Độ mượt khi chữ chạy ra; MTP trả theo cụm nên P50 thấp, P95 cao hơn |
| Tỉ lệ phần suy nghĩ | chat 34% · tác vụ 82% (theo ký tự) | Phần lớn token (và tiền điện) đi vào suy nghĩ, không hiện ra |
| Hiệu suất năng lượng | 1.765 token ra / Wh ổ cắm · 0,57 Wh / 1K token | So máy/cấu hình với nhau; cao hơn là rẻ hơn |
| Nhiệt độ GPU cao nhất / VRAM cao nhất | 67 °C / 15.627 MiB của 16.311 | Theo dõi bóp xung vì nhiệt, tràn VRAM sang RAM chung |
| Tool call hợp lệ (agent) | 36/36 | Gọi công cụ sai cú pháp làm agent hỏng giữa chừng |
| Số lượt cho 1 tác vụ agent | 7,0 lượt, 61,008 token vào TB | Agent đọc lại lịch sử mỗi lượt: token vào lớn, nhờ cache mới rẻ |
| Độ ổn định khi chạy lại cùng đề | cùng đúng/sai 9/10 · cùng đáp án 9/10 | Thấp thì nên cho chạy 2 lần và so (tốn gấp đôi) |
| Trúng cache hội thoại | 100,0% token prompt (câu hỏi tiếp trên hội thoại ~65K) | Trượt cache = đọc lại cả hội thoại, chờ lâu |
| Tra cứu đúng trong ngữ cảnh dài | 20/20 (prompt ~4K–65K token) | Mốc 128K–448K: xem bảng prefill lab |
| Bị cắt vì hết max_tokens | 0 | Trả lời dở dang = thất bại |
