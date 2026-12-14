# Basalt 0.7.3 + SC117 NVFP4 so với Strata hằng ngày (T=0.8, mức nghĩ high, có lọc chữ Đông Á)

Strata: logit_bias qua proxy 8088 (nhánh T=0.8 của temp_ab). Basalt: proxy v2 → `script_filter` ban-cjk (thuần Việt) / off (đầu vào có chữ Đông Á).
Đề L2 chạy đủ cả hai: 60/60.

| | L2 đúng | KTC 95% | Chạm trần | Token TB L2 | Token TB VN | Thời gian TB L2 | Thời gian TB VN | Tốc độ trung vị | Chữ Đông Á lọt (trả lời / cả suy nghĩ) |
|---|---|---|---|---|---|---|---|---|---|
| Strata (hằng ngày) | 44/60 | 61–83% | 0 | 12722 | 5085 | 72 s | 36 s | 171.6 | — / 0 |
| Basalt 0.7.3 NVFP4 | 46/60 | 65–86% | 0 | 12685 | 5209 | 43 s | 36 s | 281.5 | 0 / 0 |

Đề chỉ Strata đúng / chỉ Basalt đúng: 5 / 7 · p = 0.77 (McNemar chính xác)

Theo loại đề:

| Loại | Strata | Basalt |
|---|---|---|
| bit_ops | 1/6 | 2/6 |
| code_trace | 4/6 | 5/6 |
| combinatorics | 5/6 | 6/6 |
| date_calc | 6/6 | 6/6 |
| grid_paths | 4/6 | 6/6 |
| josephus | 1/6 | 1/6 |
| modpow | 5/6 | 6/6 |
| order_puzzle | 6/6 | 6/6 |
| shortest_path | 6/6 | 6/6 |
| warehouse | 6/6 | 2/6 |
