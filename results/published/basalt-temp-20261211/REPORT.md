# So kỹ temperature 0.3 / 0.8 / 1.0 (qua proxy 8088: cấm chữ Hán + hangul, mức nghĩ high)

L2 = đề suy luận mới (seeds 9–14), chỉ tính đề đã chạy đủ 3 mức: 60/60. Chạy xen kẽ 3 mức cho từng đề.

| Temp | L2 đúng | Khoảng tin cậy 95% | Chạm trần (L2+VN) | Token TB L2 | Token TB VN | Chữ Hán lọt | Server cứu lặp | Tốc độ |
|---|---|---|---|---|---|---|---|---|
| 0.3 | 43/60 (72%) | 59–81% | 1 | 12627 | 4961 | 0 | 0 | 277.8 |
| 0.8 | 46/60 (77%) | 65–86% | 0 | 12685 | 5209 | 0 | 0 | 281.5 |
| 1.0 | 43/60 (72%) | 59–81% | 0 | 12706 | 5037 | 0 | 0 | 257.1 |

So từng cặp trên cùng đề (đề chỉ mức A đúng / đề chỉ mức B đúng, p = kiểm định McNemar chính xác):

- 0.3 vs 0.8: 8 / 11 · p = 0.65
- 1.0 vs 0.8: 5 / 8 · p = 0.58
- 0.3 vs 1.0: 8 / 8 · p = 1.00

Theo loại đề (đúng / số đề):

| Loại | 0.3 | 0.8 | 1.0 |
|---|---|---|---|
| bit_ops | 1/6 | 2/6 | 0/6 |
| code_trace | 3/6 | 5/6 | 5/6 |
| combinatorics | 3/6 | 6/6 | 5/6 |
| date_calc | 6/6 | 6/6 | 6/6 |
| grid_paths | 4/6 | 6/6 | 3/6 |
| josephus | 3/6 | 1/6 | 2/6 |
| modpow | 6/6 | 6/6 | 6/6 |
| order_puzzle | 6/6 | 6/6 | 6/6 |
| shortest_path | 6/6 | 6/6 | 6/6 |
| warehouse | 5/6 | 2/6 | 4/6 |
