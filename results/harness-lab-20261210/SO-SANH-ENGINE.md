# Harness: Strata hằng ngày so với Basalt + SC117 NVFP4

Ngày 10/12/2026. Cả hai engine chạy cùng 44 đề (20 L2 dò code, seed 9 và 10; 24 sechard), cùng 5 chiến lược và cùng sandbox docker (máy ảo).
- Strata hằng ngày: chạy qua proxy 8088 lúc 06:40–10:59. Kết quả ở `harness-lab-20261210/`.
- Basalt (DFlash2): chạy qua proxy thử 8089 → 8080 lúc 11:27–14:28. Kết quả ở `harness-lab-20261210-basalt/`. Tiêu đề trong REPORT.md của thư mục này ghi "cấu hình hằng ngày" là do mẫu báo cáo in sẵn; số liệu trong đó là của Basalt.

CPST = tiền điện của mọi lần thử ÷ số lần đúng (3.500 VND/kWh). "+/−" là số đề đúng hơn hoặc sai hơn so với A0 **trên cùng engine**.

| Chiến lược | Strata: đúng · ± · CPST · thời gian | Basalt: đúng · ± · CPST · thời gian |
|---|---|---|
| A0 · hỏi 1 lần | 32/44 · — · 17,0 VND · 34 phút | 37/44 · — · 9,1 VND · 21 phút |
| A1 · bỏ phiếu 3 lần | 42/44 · +10/−0 · 38,2 · 99 phút | 38/44 · +3/−2 · 26,3 · 61 phút |
| A2 · tự kiểm tra | 39/44 · +8/−1 · 31,4 · 76 phút | 43/44 · +7/−1 · 19,1 · 50 phút |
| A3 · run_python | 43/44 · +12/−1 · **4,9** · 14 phút | 40/44 · +5/−2 · **3,8** · 10 phút |
| A4 · run_python + tự kiểm tra | **44/44** · +12/−0 · 13,0 · 37 phút | 43/44 · +7/−1 · 13,9 · 38 phút |

Theo bộ đề:

| | L2 (20): Strata / Basalt | sechard (24): Strata / Basalt |
|---|---|---|
| A0 | 13 / 14 | 19 / 23 |
| A1 | 19 / 16 | 23 / 22 |
| A2 | 17 / 20 | 22 / 23 |
| A3 | 19 / 19 | 24 / 21 |
| A4 | 20 / 20 | 24 / 23 |

## Các lượt A3/A4 sai hoặc bị cắt

- **Hết giới hạn 10 vòng công cụ, không kịp trả lời:** combinatorics_L2_9 (A3, cả hai engine), hctf_layers (A3, Basalt). Đây là lỗi do giới hạn của harness, không phải model trả lời sai.
- **Trả lời sai thật:** hcode_multi_flask (A3 và A4, Basalt) và htool_uac (A3, Basalt).
- josephus_L2_9 (A4, Basalt) chạm giới hạn vòng sau khi đã có đáp án đúng.

## Kết luận

1. **Chạy code (A3/A4) là thay đổi lớn nhất trên cả hai engine.** A3 có CPST thấp nhất mọi bảng: rẻ hơn A0 trên cùng engine 2,4–3,5 lần. A4 cho độ đúng 43–44/44 với chi phí bằng hoặc thấp hơn A0 trên Strata.
2. **Basalt rẻ hơn khoảng 30–45% ở các chiến lược phải suy nghĩ dài (A0, A1, A2).** Ở A3/A4 hai engine gần ngang chi phí, vì model chỉ sinh khoảng 2.000–11.000 token.
3. **Độ đúng của từng chiến lược lệch qua lại giữa hai engine, không theo một hướng.** Basalt hơn ở A0/A2, Strata hơn ở A1/A3/A4. Chênh 3–5 đề trên 44 đề vẫn trong vùng nhiễu, vì mỗi ô chỉ chạy 1 lượt.
4. **Cần sửa harness trước khi đưa vào dùng:** khi chạm giới hạn vòng công cụ, phải buộc model trả lời cuối thay vì bỏ trống. Nên nâng giới hạn lên khoảng 16 vòng, hoặc ở vòng cuối gửi thêm một lời nhắc "trả lời ngay".
