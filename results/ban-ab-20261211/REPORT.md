# Cấm chữ Hán có làm hại suy luận không (60 đề L2 mới, T=0.8, mức nghĩ high)

| | L2 đúng | Token TB | Chạm trần | Chữ Hán trong suy nghĩ | Tốc độ |
|---|---|---|---|---|---|
| Có cấm (qua proxy 8088) | 44/60 | 12722 | 0 | 0 | 176.0 |
| Không cấm (thẳng 8087) | 45/60 | 12882 | 0 | 0 | 182.6 |

Đề chỉ đúng khi có cấm / chỉ đúng khi không cấm: 5 / 6 · p (McNemar chính xác) = 1.00

Đề khác kết quả: code_trace_L2_11 (không cấm đúng), code_trace_L2_13 (cấm đúng), code_trace_L2_9 (không cấm đúng), combinatorics_L2_11 (cấm đúng), combinatorics_L2_12 (cấm đúng), combinatorics_L2_13 (cấm đúng), combinatorics_L2_9 (không cấm đúng), grid_paths_L2_13 (không cấm đúng), grid_paths_L2_14 (không cấm đúng), josephus_L2_10 (cấm đúng), modpow_L2_11 (không cấm đúng)
