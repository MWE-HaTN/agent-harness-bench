# So kỹ temperature 0.3 / 0.8 / 1.0 (qua proxy 8088: cấm chữ Hán + hangul, mức nghĩ high)

L2 = đề suy luận mới (seeds 9–14), chỉ tính đề đã chạy đủ 3 mức: 60/60. Chạy xen kẽ 3 mức cho từng đề.

| Temp | L2 đúng | Khoảng tin cậy 95% | Chạm trần (L2+VN) | Token TB L2 | Token TB VN | Chữ Hán lọt | Server cứu lặp | Tốc độ |
|---|---|---|---|---|---|---|---|---|
| 0.3 | 49/60 (82%) | 70–89% | 0 | 12520 | 4563 | 0 | 0 | 177.0 |
| 0.8 | 44/60 (73%) | 61–83% | 0 | 12722 | 5085 | 0 | 0 | 171.6 |
| 1.0 | 43/60 (72%) | 59–81% | 1 | 12834 | 4753 | 6 | 0 | 167.2 |

So từng cặp trên cùng đề (đề chỉ mức A đúng / đề chỉ mức B đúng, p = kiểm định McNemar chính xác):

- 0.3 vs 0.8: 9 / 4 · p = 0.27
- 1.0 vs 0.8: 6 / 7 · p = 1.00
- 0.3 vs 1.0: 9 / 3 · p = 0.15

Theo loại đề (đúng / số đề):

| Loại | 0.3 | 0.8 | 1.0 |
|---|---|---|---|
| bit_ops | 1/6 | 1/6 | 1/6 |
| code_trace | 5/6 | 4/6 | 5/6 |
| combinatorics | 4/6 | 5/6 | 4/6 |
| date_calc | 6/6 | 6/6 | 6/6 |
| grid_paths | 6/6 | 4/6 | 4/6 |
| josephus | 4/6 | 1/6 | 1/6 |
| modpow | 6/6 | 5/6 | 6/6 |
| order_puzzle | 6/6 | 6/6 | 6/6 |
| shortest_path | 6/6 | 6/6 | 6/6 |
| warehouse | 5/6 | 6/6 | 4/6 |
