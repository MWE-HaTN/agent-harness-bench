# KLD các bản nén SC117 so với UD-Q8_K_XL

Thước đo: llama-perplexity b13132, đoạn 512 token, chấm 256 token sau của mỗi đoạn; gốc so sánh là UD-Q8_K_XL (bản BF16 không được công bố). KLD càng thấp càng gần bản gốc; 'cùng top-1' = tỉ lệ token mà hai bản chọn giống nhau. Dòng NVFP4 đo bằng basalt-bench --kld trên cùng file gốc (đường decode của Basalt).

| Bản | Dung lượng | KLD TB (cả 5 loại) | Tiếng Việt | Code Python | Tài liệu kỹ thuật EN | Bảo mật / log | Lời giải của model | Cùng top-1 TB | PPL / gốc |
|---|---|---|---|---|---|---|---|---|---|
| UD-Q6_K_XL | 30,5 + 21,8 GB | **0.0307** | 0.0493 | 0.0211 | 0.0297 | 0.0353 | 0.0183 | 92.77% | 1.0004 |
| UD-Q5_K_XL | 27,8 + 15,4 GB | **0.0324** | 0.0520 | 0.0235 | 0.0302 | 0.0376 | 0.0187 | 92.64% | 1.0004 |
| UD-Q4_K_XL | 24,7 + 11,5 GB | **0.0413** | 0.0635 | 0.0291 | 0.0395 | 0.0486 | 0.0260 | 91.64% | 1.0024 |
| UD-Q4_K_M | 23,7 + 11,5 GB | **0.0404** | 0.0623 | 0.0288 | 0.0392 | 0.0470 | 0.0248 | 91.83% | 1.0053 |
| UD-IQ4_XS | 20,5 + 11,5 GB | **0.0521** | 0.0801 | 0.0387 | 0.0481 | 0.0604 | 0.0329 | 90.58% | 1.0042 |
| Basalt NVFP4 (SC117) | 19,6 GB | **0.0567** | 0.0893 | 0.0413 | 0.0536 | 0.0629 | 0.0362 | 90.33% | 1.0064 |

KLD p99 (1% token lệch nhiều nhất) theo loại:

| Bản | Tiếng Việt | Code Python | Tài liệu kỹ thuật EN | Bảo mật / log | Lời giải của model |
|---|---|---|---|---|---|
| UD-Q6_K_XL | 0.422 | 0.188 | 0.248 | 0.447 | 0.198 |
| UD-Q5_K_XL | 0.443 | 0.219 | 0.230 | 0.445 | 0.216 |
| UD-Q4_K_XL | 0.545 | 0.235 | 0.333 | 0.616 | 0.284 |
| UD-Q4_K_M | 0.522 | 0.249 | 0.330 | 0.584 | 0.278 |
| UD-IQ4_XS | 0.642 | 0.340 | 0.363 | 0.755 | 0.353 |
| Basalt NVFP4 (SC117) | 0.651 | 0.325 | 0.396 | 0.838 | 0.356 |
