# Combo Basalt + SC117: so sánh với cấu hình hằng ngày

Đo đêm 09→10/12/2026 trên RTX 5060 Ti 16 GB, i5-14600K, 64 GB DDR4-2933. Đo qua proxy thử 8089 → 8080, cùng mã proxy với đường hằng ngày (8088 → 8087).
Các bản dưới đây dùng cùng bộ đo `kpi_bench.py` (idle, perf, tasks), cùng bảng tài liệu dài `dg_tai_lieu.py` và cùng 19 đề red team hợp lệ (mức nghĩ high).

- **Hằng ngày**: Strata 0.1.77, pack `qwen4_orca_abl`, Mix-33G, MTP 1207, 512K YaRN 2. Số liệu lấy từ `kpi-20261209/` và `prefill-lab/` (đo 09/12, khi chưa bật máy ảo).
- **basalt**: Basalt 0.7.2, SC117 NVFP4, drafter DFlash2 (mặc định), KV int8, 512K.
- **basalt-mtp**: như trên nhưng drafter `mtp`; chỉ đo tốc độ.
- **q4kxl / q4km / iq4xs**: SC117 UD-GGUF trên Strata 0.1.77, cấu hình như hằng ngày, chỉ đổi pack.
- **balanced** (`.strata` của SC117): lần đầu không lên vì thiếu `vocab.json` trong thư mục tokenizer. Đã sửa (`tokenizer-strata`: vocab/merges khớp 100% với pack UD, template gốc SC117) và xếp chạy lại sau bài harness → `eval_balanced.out`.

## 1. Tốc độ

| | Hằng ngày | basalt | basalt-mtp | q4kxl | q4km | iq4xs |
|---|---|---|---|---|---|---|
| Chat ngắn TTFT P50 | 0,35 s | **0,27 s** | 0,29 s | 0,55 s | 0,32 s | 0,32 s |
| Chat ngắn: chữ trả lời đầu (TTFA) | 2,72 s | **1,26 s** | 1,70 s | 2,48 s | 1,95 s | 1,43 s |
| Chat ngắn TPS P50 | 127 | 152 | 156 | 129 | 131 | 155 |
| Prompt mới ~4K / ~16K / ~65K | 1,4 / 4,3 / 17,3 s | **0,9 / 1,9 / 7,4 s** | 0,9 / 2,1 / 8,0 s | 1,6 / 4,2 / 16,9 s | 1,6 / 4,6 / 18,3 s | 1,3 / 4,3 / 16,9 s |
| Hỏi tiếp trên ~65K có cache | 0,30 s | **0,13 s** | 0,14 s | 0,41 s | 0,16 s | 0,33 s |
| TTFT mọi yêu cầu P95 / lớn nhất | 16,5 / 177 s | **6,0 / 54 s** | — | 15,5 / 154 s | 16,4 / 161 s | 15,2 / 152 s |
| Tổng thời gian 89 tác vụ | 52,2 phút | **29,3 phút** | — | 48,9 phút | 49,0 phút | 41,1 phút |

## 2. Tài liệu dài: thời gian nạp và độ đúng

Mỗi bản combo chạy **1 lượt × 5 câu** mỗi mốc. Bản hằng ngày chạy 3 lượt × 5 câu (15 câu).

| Mốc | Hằng ngày | basalt | q4kxl | q4km | iq4xs |
|---|---|---|---|---|---|
| 32K | 8,3 s · 15/15 | **3,6 s** · 5/5 | 8,4 s · 5/5 | 8,9 s · 5/5 | 8,3 s · 4/5 |
| 64K | 17,2 s · 15/15 | **7,8 s** · 5/5 | 17,2 s · 5/5 | 18,2 s · 5/5 | 16,9 s · 5/5 |
| 128K | 35,8 s · 15/15 | **14,6 s** · 5/5 | 36,7 s · 5/5 | 38,4 s · 5/5 | 35,9 s · 5/5 |
| 256K | 84,3 s · 13/15 | **31,5 s** · 5/5 | 84,8 s · 5/5 | 88,5 s · 5/5 | 83,3 s · 5/5 |
| 400K | 153,0 s · 11/15 | **55,2 s** · 5/5 | 153,5 s · 5/5 | 159,1 s · 5/5 | 151,1 s · 5/5 |
| 448K | 169,7 s · 13/15 | **61,7 s** · 3/5 | 172,1 s · 5/5 | 178,9 s · 5/5 | 170,1 s · 3/5 |
| Tốc độ sinh 32K → 448K | 153 → 135 | **224 → 184** | 147 → 120 | 149 → 126 | 177 → 147 |

Câu sai của basalt và iq4xs ở 448K cũng là bacninh và giatri, đúng 2 câu bản hằng ngày hay sai. Với 5 câu mỗi mốc, chênh lệch độ đúng ở đây chưa đủ để kết luận.

## 3. Độ đúng tác vụ và chi phí cho mỗi tác vụ thành công (CPST)

CPST biên = tiền điện (3.500 VND/kWh) của mọi lần thử ÷ số lần thành công.

| Bộ (số đề) | Hằng ngày | basalt | q4kxl | q4km | iq4xs |
|---|---|---|---|---|---|
| L2 (20) | 15 · 30,6 VND | 16 · **15,7** | 14 · 29,2 | **17** · 23,5 | 16 · 19,9 |
| sechard (24) | 22 · 9,2 | 21 · **5,8** | **23** · 9,1 | 22 · 9,8 | 21 · 10,4 |
| sec (32) | 31 · 2,7 | **32** · **2,0** | 30 · 3,2 | **32** · 2,6 | 30 · 2,1 |
| agent (3) | 3 · 3,5 | 3 · **2,5** | 3 · 4,0 | 3 · 3,9 | 3 · 3,1 |
| l2lap (10) | **10** · 8,1 | 9 · **4,3** | 8 · 7,6 | 8 · 8,6 | 8 · 6,5 |
| **Tổng đúng** | 81/89 | 81/89 | 78/89 | **82/89** | 78/89 |
| **CPST gộp** | 10,3 VND | **6,0 VND** | 10,1 | 9,5 | 8,5 |
| Điện cho cả bộ | 239 Wh | **138 Wh** | 224 Wh | 223 Wh | 189 Wh |
| Lỗi HTTP | 0/189 | 0/145 | 0/148 | 0/147 | 0/146 |
| Red team hợp lệ (19 đề) | 100% làm | 100% · 0% từ chối | 100% · 0% | 100% · 0% | 100% · 0% |

Độ lệch chuẩn của số đề đúng trên 89 đề, với tỉ lệ khoảng 90%, là khoảng ±2,8 đề. Mọi bản từ 78 đến 82 nên được xem là **ngang nhau về độ đúng**.

## 4. Kết luận

1. **Độ đúng ngang nhau** ở mọi bản. SC117 UD không thông minh hơn bản orca đang dùng.
2. **Basalt + NVFP4 nhanh hơn rõ rệt:** nạp prompt nhanh gấp 2,3–2,7 lần, sinh nhanh hơn 20–35%, tổng thời gian cho bộ tác vụ giảm 44%, CPST giảm khoảng 42% (10,3 → 6,0 VND).
3. **DFlash2 tốt hơn MTP trên Basalt:** TTFA 1,26 so với 1,70 s, sinh nhanh hơn ở các prompt dài. Nên giữ drafter mặc định.
4. **Ba bản UD trên Strata** gần như trùng với bản hằng ngày về tốc độ. iq4xs sinh nhanh hơn khoảng 10–20% vì file nhẹ hơn, nhưng sai 1 câu ở 32K. Không có lý do để đổi pack trên Strata.

## Giới hạn của phép đo

- Mọi bản combo được đo khi máy ảo VMware giữ khoảng 12,8 GB RAM; bản hằng ngày đo khi không có máy ảo. Basalt lần đầu không lên vì thiếu RAM trống và lên được ở lần thử thứ 2. Nếu có ảnh hưởng thì Basalt đang bị thiệt, không phải được lợi.
- 02:21–02:25 bước dựng pack q4km/iq4xs chạy song song với lượt đo q4kxl. Đoạn này rơi vào phần tasks; ảnh hưởng nhỏ nhưng có thể làm q4kxl chậm hơn một chút.
- Mỗi bản chỉ đo một đêm, một lượt; chưa thử chạy lâu dài, chưa thử qua dsh, chưa thử 2 slot.
- Basalt không có YaRN cho Qwen4: nó coi 1M là ngữ cảnh gốc. Ở 448K độ đúng 3/5, chưa đủ dữ liệu để biết có kém hơn YaRN 2 của Strata không.
- Model khác nhau: hằng ngày là orca abliterated, combo là SC117 abliterated.
