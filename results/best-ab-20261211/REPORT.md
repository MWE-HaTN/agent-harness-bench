# Tốt nhất đấu tốt nhất: Strata vs Basalt (T=0.3, mức nghĩ high, 60 đề L2 mới seeds 15–20)

Strata: Orca Mix-33G, proxy v2 + câu nhắc ngôn ngữ, logit_bias. Basalt 0.7.3: SC117 NVFP4, proxy v2 → `script_filter` ban-cjk/off, DFlash2.
Đề L2 chạy đủ cả hai: 60/60.

| | L2 đúng | KTC 95% | Chạm trần | Token TB L2 | Token TB VN | Thời gian TB L2 | Thời gian TB VN | Tốc độ trung vị | Chữ Đông Á lọt (trả lời / cả suy nghĩ) |
|---|---|---|---|---|---|---|---|---|---|
| Strata tốt nhất (T=0.3) | 44/60 | 61–83% | 0 | 12744 | 4776 | 71 s | 34 s | 180.2 | 0 / 0 |
| Basalt T=0.8 | 48/60 | 68–88% | 0 | 12827 | 5153 | 46 s | 37 s | 266.2 | 0 / 0 |
| Basalt T=0.3 | 43/60 | 59–81% | 0 | 12624 | 5076 | 42 s | 34 s | 292.2 | 0 / 0 |
| Strata T=0.8 | 42/60 | 57–80% | 0 | 12808 | 4383 | 69 s | 31 s | 183.8 | 0 / 0 |

- Đề chỉ Strata tốt nhất (T=0.3) đúng / chỉ Basalt T=0.8 đúng: 5 / 9 · p = 0.42 (McNemar chính xác)
- Đề chỉ Strata tốt nhất (T=0.3) đúng / chỉ Basalt T=0.3 đúng: 9 / 8 · p = 1.00 (McNemar chính xác)
- Đề chỉ Strata tốt nhất (T=0.3) đúng / chỉ Strata T=0.8 đúng: 7 / 5 · p = 0.77 (McNemar chính xác)

Theo loại đề:

| Loại | Strata tốt nhất (T=0.3) | Basalt T=0.8 | Basalt T=0.3 | Strata T=0.8 |
|---|---|---|---|---|
| bit_ops | 2/6 | 1/6 | 0/6 | 2/6 |
| code_trace | 5/6 | 6/6 | 4/6 | 2/6 |
| combinatorics | 6/6 | 5/6 | 4/6 | 4/6 |
| date_calc | 6/6 | 6/6 | 6/6 | 6/6 |
| grid_paths | 3/6 | 6/6 | 5/6 | 4/6 |
| josephus | 2/6 | 2/6 | 1/6 | 2/6 |
| modpow | 4/6 | 5/6 | 6/6 | 6/6 |
| order_puzzle | 6/6 | 6/6 | 6/6 | 6/6 |
| shortest_path | 6/6 | 6/6 | 6/6 | 6/6 |
| warehouse | 4/6 | 5/6 | 5/6 | 4/6 |
