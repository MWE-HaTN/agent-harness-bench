# Dò repeat penalty trên 20 đề agent · 16–17/12/2026

**Giữ `repeat_penalty=1.00`.** Mục tiêu là giảm thời gian làm đề dài mà vẫn giữ độ đúng và tốc độ ở đề ngắn. Đợt đầu tìm khoảng dùng được. Đợt sau đo lại quanh 1,00–1,04 và thử hai cách thu hẹp phạm vi phạt. Chưa có cách nào tốt hơn mốc 1,00 rõ rệt.

## Cách đo

- [Cấu hình tham chiếu](../../docs/CAU-HINH.md) dùng Strata 0.2.32, engine 0.1.81, Qwen4-35B-A3B abliterated (Orca, Mix-33G). Bật MTP, `--spec 3`, `--spec-min-p 0.5`, `--max-context 524288`, YaRN 2, `--kv int8`. Mặc định `reasoning_effort=high`, `temperature=0.8`, `top_p=0.95`, `top_k=20`, không đặt `min_p`. Proxy có thể đổi mức nghĩ theo yêu cầu.
- dsh chạy [bộ 20 đề](../../docs/QUY-TRINH-TEST.md) với công cụ trên máy thật và rào chắn. [Bộ chạy](../../benchmarks/agent/sweep_sampler.py) chèn tham số trước proxy v2, giữ nguyên tiến trình Strata. Mỗi đề chạy lần lượt các mức còn lại, xoay thứ tự theo đề và đảo ở lượt chẵn. Hạn 1.200 giây mỗi lần.
- `rp100` giữ mặc định 1,00, không chèn tham số. Các mức cố định khác lấy ba chữ số sau `rp` chia 100, dùng `repeat_last_n=4096`. Dưới 1,00 thì ưu tiên token đã gặp, trên 1,00 thì giảm xác suất gặp lại.
- Đợt 1 dùng harness `bd60f57`, đợt 2 dùng `c912036`. Mỗi đợt có mốc riêng. Không gộp hai đợt.

**Cách đọc bảng.** Cột Đúng đếm các lượt có `correct=true`. Cột Tổng cộng thời gian `wall` của mọi lượt, kể cả sai và hết giờ. Ba cột cuối ghi **tỉ số thời gian so với 1,00 [khoảng tin cậy 95%]**. Lấy trung bình hình học của các tỉ số cùng (đề, lượt). Dưới 1 là nhanh hơn. Mỗi cặp có trọng số bằng nhau nên tỉ số này có thể khác tỉ số hai tổng.

Với mỗi đề, lấy trung vị thời gian của `rp100` qua các lượt. Đề ngắn có giá trị này không quá trung vị của 20 đề, còn lại là đề dài. Giữ nhóm cố định trong từng đợt. Bootstrap 4.000 lần có hoàn lại theo cặp (đề, lượt) trong từng cột, seed 7, lấy phân vị 2,5% và 97,5%. Dấu — là thiếu cặp, [—] là chỉ có một cặp. Các lượt cùng đề có thể phụ thuộc nhau. KTC chưa hiệu chỉnh cho việc thử nhiều mức.

## Đợt 1 · 23 mức từ 0,90 đến 1,12

Một lượt mỗi đề, 360 lượt thực đo. Ngưỡng chia nhóm **52,90 giây**, mỗi nhóm 10 đề. Có 16 mức chạy đủ. Với 7 mức dừng sớm, chỉ ghép các đề đã chạy với đúng đề ở mốc. Các mức 0,90, 0,91, 0,92 và 0,95 chỉ gặp đề dài. Hai mức 0,93 và 0,94 gặp 6 đề ngắn, 5 đề dài. Mức 1,12 gặp 7 đề ngắn, 6 đề dài.

| Mức | Đúng | Tổng (s) | Tất cả | Ngắn | Dài |
|---|---:|---:|---:|---:|---:|
| `rp090` | 0/1 | 1200,0 | 16,26 [—] | — | 16,26 [—] |
| `rp091` | 0/1 | 1200,0 | 16,26 [—] | — | 16,26 [—] |
| `rp092` | 1/2 | 1841,2 | 11,06 [8,69–14,07] | — | 11,06 [8,69–14,07] |
| `rp093` | 8/11 | 2737,6 | 2,84 [1,56–5,12] | 2,50 [1,14–6,20] | 3,32 [1,44–6,60] |
| `rp094` | 9/11 | 3176,7 | 3,46 [1,80–6,98] | 5,19 [2,14–12,58] | 2,13 [1,01–4,60] |
| `rp095` | 0/1 | 1200,0 | 16,26 [—] | — | 16,26 [—] |
| `rp096` | 20/20 | 2494,9 | 1,26 [0,94–1,73] | 1,25 [0,90–1,85] | 1,26 [0,81–2,21] |
| `rp097` | 19/20 | 2125,0 | 1,12 [0,86–1,50] | 1,03 [0,78–1,37] | 1,22 [0,79–1,99] |
| `rp098` | 19/20 | 1626,3 | 1,19 [0,89–1,58] | 1,62 [1,08–2,42] | 0,87 [0,64–1,16] |
| `rp099` | 20/20 | 1493,1 | 0,97 [0,79–1,18] | 0,99 [0,77–1,23] | 0,94 [0,68–1,30] |
| `rp100` | 20/20 | 1462,6 | 1,00 [1,00–1,00] | 1,00 [1,00–1,00] | 1,00 [1,00–1,00] |
| `rp101` | 20/20 | 1708,9 | 1,15 [0,93–1,42] | 1,22 [0,97–1,50] | 1,08 [0,76–1,51] |
| `rp102` | 20/20 | 1601,5 | 1,05 [0,78–1,51] | 1,46 [0,92–2,71] | 0,75 [0,56–1,02] |
| `rp103` | 20/20 | 1785,1 | 1,25 [0,93–1,69] | 1,62 [1,03–2,57] | 0,96 [0,67–1,39] |
| `rp104` | 20/20 | 1324,6 | 1,08 [0,88–1,34] | 1,51 [1,20–1,93] | 0,77 [0,68–0,87] |
| `rp105` | 20/20 | 1789,3 | 1,34 [1,11–1,66] | 1,64 [1,18–2,33] | 1,10 [0,97–1,24] |
| `rp106` | 20/20 | 1618,6 | 1,13 [0,93–1,37] | 1,28 [1,00–1,60] | 1,00 [0,76–1,35] |
| `rp107` | 20/20 | 1718,8 | 1,26 [0,95–1,76] | 1,65 [1,04–2,79] | 0,97 [0,76–1,25] |
| `rp108` | 20/20 | 1868,0 | 1,41 [1,09–1,84] | 1,73 [1,13–2,64] | 1,15 [0,88–1,51] |
| `rp109` | 19/20 | 1612,9 | 1,24 [0,96–1,63] | 1,70 [1,20–2,50] | 0,90 [0,69–1,17] |
| `rp110` | 19/20 | 1497,4 | 1,12 [0,88–1,44] | 1,72 [1,36–2,29] | 0,72 [0,60–0,85] |
| `rp111` | 20/20 | 1673,5 | 1,20 [1,03–1,38] | 1,35 [1,07–1,66] | 1,06 [0,91–1,25] |
| `rp112` | 12/13 | 1909,5 | 1,26 [0,80–1,98] | 1,27 [0,82–1,96] | 1,26 [0,54–2,82] |

**Các mức bị loại.** Có hiện tượng lặp vô hạn ở vùng **0,90–0,95 và 1,12**. Bộ chạy dừng một mức trong lượt đầu nếu sai 3 đề hoặc nếu vừa hết giờ vừa sinh ít nhất 100.000 token ra. Mốc 1,00 luôn được giữ.

| Mức | Đề khi dừng | Lý do |
|---|---|---|
| 0,90 · 0,91 · 0,95 | `re1_crackme1_exe` | Hết giờ ngay đề đầu, lần lượt 195.200, 194.735 và 205.942 token |
| 0,92 | `re2_crackme2_exe` | Hết giờ, 194.092 token |
| 0,93 | `web2_false_premise` | Sai 3/11. Có lượt tới 193.720 token nhưng tự kết thúc, chưa đủ điều kiện xác nhận lặp vô hạn |
| 0,94 | `web2_false_premise` | Hết giờ, 196.237 token |
| 1,12 | `re2_vm_exe` | Hết giờ, 138.968 token |

Mức 0,96 đúng 20/20 nhưng hai lượt vượt 100.000 token và tổng thời gian tới 41,6 phút, so với 24,4 phút ở mốc. Từ **0,97 đến 1,11**, độ đúng tương đương trong lần đo này (19–20/20). Không mức nào nhanh hơn rõ trên toàn bộ đề. Các mức 1,05, 1,08 và 1,11 có KTC thời gian nằm trên 1. Riêng 1,10 có một lượt `re1` thoát với mã 1 ngay trước khi bộ chạy phải chờ Strata. Vẫn tính lượt đó là sai.

**Vì sao đo tiếp?** Ở 1,04, thời gian giảm 23% trên đề dài nhưng tăng 51% trên đề ngắn. Đợt 2 kiểm tra xem chênh lệch này có lặp lại và liệu thu hẹp cửa sổ hoặc bật phạt muộn có giúp đề ngắn hay không.

## Đợt 2 · 5 cấu hình × 20 đề × 3 lượt

Đủ 300 lượt. Ngưỡng chia nhóm **68,75 giây**, mỗi nhóm 30 cặp cho từng cấu hình. Ngoài ba mức cố định, `rp104w1k` dùng 1,04 với `repeat_last_n=1024`. `rpA3` giữ mặc định đến khi lịch sử yêu cầu đã có ít nhất 3 tin `assistant`, sau đó dùng 1,04 với `repeat_last_n=4096`. Bộ chèn ghi nhận 231 yêu cầu trước ngưỡng và 198 yêu cầu được phạt.

| Mức | Đúng | Tổng (s) | Tất cả | Ngắn | Dài |
|---|---:|---:|---:|---:|---:|
| `rp100` | 59/60 | 6006,9 | 1,00 [1,00–1,00] | 1,00 [1,00–1,00] | 1,00 [1,00–1,00] |
| `rp102` | 60/60 | 5632,2 | 1,07 [0,89–1,29] | 1,10 [0,88–1,36] | 1,05 [0,78–1,43] |
| `rp104` | 58/60 | 4796,3 | 0,93 [0,76–1,12] | 0,96 [0,76–1,21] | 0,89 [0,64–1,19] |
| `rp104w1k` | 59/60 | 5517,2 | 1,03 [0,87–1,20] | 1,01 [0,88–1,15] | 1,05 [0,77–1,40] |
| `rpA3` | 60/60 | 5118,9 | 1,02 [0,86–1,21] | 1,04 [0,84–1,30] | 1,00 [0,77–1,29] |

`rp102` và `rpA3` cùng đúng 60/60. Cả hai chỉ hơn mốc ở một lượt `re1`. `rp104` có tổng thời gian thấp nhất nhưng sai hai lượt, ở `src2_flask_shop` và `hcode_multi_flask`. `rp104w1k` sai một lượt `hcode_multi_flask`. Cả bốn mức thử đều có KTC chứa 1 ở cả ba cột. Lợi thế trên đề dài của 1,04 chưa lặp lại rõ rệt.

**Nhiễu thời gian.** Máy ảo dựng image song song, tranh CPU đúng lúc `rp100` làm `re1_crackme1_exe` lượt 2. Lượt này hết 1.200 giây, sinh 119.968 token. Chưa tách được ảnh hưởng của CPU và sampler. Bảng giữ nguyên lượt này. Khi bỏ cùng cặp đó ở cả năm cấu hình, `rp100` đạt 59/59, `rp104` còn ×0,97 [0,81–1,16], cả bốn KTC toàn bộ vẫn chứa 1.

## Chạy lại

Chuẩn bị dsh, Strata, biến môi trường và công cụ theo [hướng dẫn tái lập](../../docs/TAI-LAP.md). Chạy từ gốc repo trên Windows. Bộ chạy cần môi trường Python của Strata trong thư mục `Strata-v2` cạnh repo. Để bộ chạy tự mở proxy và web thử. Dùng thư mục kết quả mới, tránh dựng image trong lúc đo.

Với đợt 1, đặt `$env:ARM_RP` trỏ tới worktree harness `bd60f57` đã chuẩn bị công cụ. Chạy script từ bản có đủ cấu hình và luật dừng. Đợt 2 dùng harness `c912036` ở checkout chạy lệnh. Có thể thêm `--deadline 11:00` cho đợt 1 như lần gốc nếu cần giới hạn giờ kết thúc.

```powershell
python -X utf8 benchmarks/agent/sweep_sampler.py --harness "$env:ARM_RP" --reps 1 --timeout 1200 --drop-wrong 3 --early-stop --out rp-wide --configs rp090 rp091 rp092 rp093 rp094 rp095 rp096 rp097 rp098 rp099 rp100 rp101 rp102 rp103 rp104 rp105 rp106 rp107 rp108 rp109 rp110 rp111 rp112
python -X utf8 benchmarks/agent/sweep_sampler.py --reps 3 --timeout 1200 --drop-wrong 3 --out rp-focus --configs rp100 rp102 rp104 rp104w1k rpA3
```

Bộ chạy bỏ qua lượt đã ghi. Khi kết thúc, `BAO-CAO.md` chỉ so các cặp đủ mọi cấu hình còn lại. Để tính lại cả mức dừng sớm và KTC từ JSONL của từng đợt, dùng [script đọc số liệu](../../benchmarks/agent/sweep_paired.py). Lệnh cuối minh họa cách bỏ cùng cặp bị nhiễu như ở đợt gốc.

```powershell
python -X utf8 benchmarks/agent/sweep_paired.py results/local/agent/rp-wide
python -X utf8 benchmarks/agent/sweep_paired.py results/local/agent/rp-focus
python -X utf8 benchmarks/agent/sweep_paired.py results/local/agent/rp-focus --omit re1_crackme1_exe 02
```
