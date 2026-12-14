# Ghi chú tối ưu Strata (để xem lại sau)

## NGHIỆM THU SÁNG 2026-12-08 (đọc cái này trước)

**Đêm qua chạy đủ 12/12 bài, 00:00–05:11, không bài nào lỗi.** Chi tiết từng bài: bảng "Kế hoạch đêm 2026-12-07 → 08" bên dưới.
Bản tóm tắt do script tạo: `NGHIEM-THU-2026-12-08-tu-dong.md`.

**An toàn máy (watchdog, 595 lần đo mỗi 30 s, 00:09–05:11):** GPU cao nhất **62°C** (trung bình 58°C), công suất cao nhất
**147 W** (trung bình 121 W), RAM trống thấp nhất 24,2 GB, ổ C trống ≥ 438 GB, **không cảnh báo, không lần tự tắt nào**.
"Bộ nhớ GPU dùng chung" ~23,9 GB là RAM Strata khóa cho GPU (bình thường), không phải tràn VRAM.

### Cấu hình hoàn thiện: ĐÃ ÁP DỤNG 2026-12-08 07:42 (người dùng duyệt)
`strata-qwen4.json` giờ là bản đề xuất; bản cũ lưu ở **`strata-qwen4.truoc-nghiem-thu.json`** (hoàn tác: chép đè lại). Kiểm tra nhanh 07:43–07:46: server lên, log báo `sampling defaults from the config: temperature=0.8`, 5633 slot, 8 câu chat qua proxy đều ok, MTP chat 75,0%. Tốc độ ngay sau khi bật lại thấp (chat 85–103, một câu dài 117 tok/s) rồi tăng lên 130–136 sau vài phút: cache expert nguội sau khi khởi động, cần vài phút dùng để ấm lại (bài 45 phút đêm qua: 1/3 đầu 150 → 1/3 cuối 161). Proxy không làm chậm (130,6 qua proxy so với 132,5 gọi thẳng). Đặt ưu tiên High cho strata.exe không thấy khác → để Normal. **Chưa chạy bài xác nhận 30 phút** (sợ mất điện sau 8h).

**Xác nhận 30 phút (08:06–08:19, trên chính server hằng ngày; người dùng đang dùng máy nên tốc độ có thể thấp hơn chút):** L1 **18/20**, 163,8 tok/s, MTP 80,4%, cache hit 97,9% (2 câu sai: warehouse_1, combinatorics_1, hai câu hay dao động ở các lần đo trước) · chat 8 câu **ok cả 8**, TB 132,7 tok/s (114–150), MTP 74,1% · tài liệu 128K (đoạn sách khác đêm qua) **5/5**, nạp 48,8 s, sinh 131,6 tok/s, hỏi tiếp chờ 0,7 s · GPU cao nhất 62°C, không cảnh báo. **Đạt**: không lỗi, không mục nào hỏng; tốc độ thấp hơn đêm qua 5–8% (máy đang được dùng, đêm qua máy rảnh).

Hai chỗ khác so với bản cũ:

| Thay đổi | Lý do (số đo đêm qua) |
|---|---|
| `--kv-resident 65536` → **`20480`** | Thêm ~270 slot expert trên GPU: chat ~+12%, suy luận ~+5%; tài liệu 128K/200K/400K vẫn 5/5; chạy 45 phút 0 lỗi |
| Thêm `"sampling": {"temperature": 0.8, "top_p": 0.95, "top_k": 20}` | L2 (20 câu khó): **0.8 = 18/20**, 0.9 = 17, 1.0 = 16 và 16 (2 lần), 0.6 = 15, 0.7 = 14. 0.8 cao nhất; MTP không đổi |

Giữ nguyên (đã thử, không có lợi): MTP `--spec 3 --spec-min-p 0.5`; `top_k 20`; không `min_p`; không giới hạn suy nghĩ.

**Còn lại:** gom các file thử T*/S-*/P* vào `thu-nghiem/` (xác nhận 30 phút đã xong, xem trên).

**Lưu ý về temperature 0.8:** chỉ áp dụng khi app **không** gửi temperature. Nếu trang chat có ô Temperature đang đặt giá trị,
giá trị đó thắng. Muốn đồng bộ thì đặt 0.8 trong trang chat (hoặc để trống).

### Kết luận theo từng tham số
| Tham số | Kết luận | Số đo |
|---|---|---|
| Temperature | **0.8** | L2 18/20 so với 16/20 ở 1.0. Chênh 2 câu, sát vùng nhiễu (lặp cùng cấu hình lệch ~±1) nên là ưu thế nhỏ, không phải chắc chắn |
| Tỉ lệ đoán trúng MTP | Không tăng được qua temperature/top_k/min_p | Luôn 79–81% suy luận, 73–75% chat |
| `--spec-min-p 0.6` | Trúng **82,8% / 78,1%** (vượt 80%) nhưng **chậm hơn ~3%** | Ít token đoán hơn mỗi lượt. Tốc độ mới là thứ cần, không phải tỉ lệ trúng |
| `--spec 4` | Chậm hơn, trúng 72% | Bỏ |
| `min_p 0.05`, `top_k 10` | Không lợi (chênh ≤1 điểm) | Bỏ |
| Giới hạn suy nghĩ 32K | Mất 2 câu khó để nhanh 11% | Bỏ |
| Đổi mức nghĩ giữa hội thoại dài | Đọc lại toàn bộ (~22 s với 64K); giữ mức thì 0,5 s | Cách dùng: giữ nguyên một mức trong một hội thoại |
| Tự nhả VRAM khi rảnh (`idle_unload_s 60` + `lazy_load`) | Chạy đúng: VRAM về 684 MiB, nạp lại ~15 s | **Tùy chọn** cho lúc chơi game, chưa đưa vào đề xuất (chưa đo RAM khóa có được nhả không) |
| Độ bền | Đạt | 128K/200K 5/5 (136/143 tok/s), 45 phút 239 request 0 lỗi, không rò VRAM |

**Việc còn mở (tùy chọn):** đo `idle_unload` có trả RAM khóa (~24 GB) không → nếu có thì dùng khi chơi game; bộ chấm đọc sai
đáp án dạng `} 20269$$` (sửa bộ chấm); mở rộng từ vựng MTP cho chữ Trung/Nga/Nhật; xóa `sc117-abl-iq3_xxs` (71 GB) hay không.

**Basalt: KHÔNG thử (người dùng quyết định 2026-12-08 tối: "Strata có vẻ vẫn ổn").** Ghi lại để tham khảo: [jesdga95/basalt](https://github.com/jesdga95/basalt):
fork của Strata, MIT, bản 0.7.1 có bản Windows. Số đo cộng đồng trên 5060 Ti (Qwen4 NVFP4): chat 136–197, code/JSON 308–413,
đọc tài liệu 4.450–9.000 tok/s (Strata hiện ~2.600–2.900). Có DFlash 2 cho Qwen4, tối đa 64 yêu cầu song song.
Cần file `.basalt`, không dùng lại pack Strata. Kế hoạch khi làm: tải pack `SC117/Qwen4-35B-A3B-abliterated-Basalt` (34,4 GB),
(A) chạy thẳng pack đó; (B) chuyển GGUF Orca đang có bằng `convert.py --gguf ... --sections-from <pack SC117>` để so engine với
engine trên cùng model. Chạy ở cổng 8090, đo bằng bộ bài L1/L2/chat/tài liệu dài như đêm 07→08.

**Nhắc:** sáng nay có thể mất điện sau 8h → **tắt cửa sổ Strata (và máy) trước khi đi làm**.

## ĐÊM 2026-12-08 → 09: nâng cấp Strata 0.2.29 + ma trận dày (xong, đã áp dụng)

- **Nâng cấp (người dùng duyệt):** mã Strata → tag v0.2.29 (quay lại: `git checkout 117c554`); engine 0.1.77 ở `engine-q4-0177/`
  (engine cũ `engine-q4/` giữ nguyên); MTP mới của Qwen (07/12) tách từ Unsloth `MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf` (sha 09ee7bbe…) bằng
  `terminal/tools/qwen4_mtp_rt.py` → `Strata-data/mtp/qwen4-unsloth-rt-1207/` (MTP cũ giữ nguyên); DFlash2 Qwen4 (`strata drafting fetch`)
  → `Strata-data/dflash2/qwen4-35b-a3b-dflash2.q4_0-selq4.pack`. Cấu hình nền mới: `strata-qwen4-moi.json`.
  **Cấu hình hằng ngày `strata-qwen4.json` CHƯA đổi** (engine 0.1.74 + MTP cũ).
- So sánh A–D (`text/nang_cap.out`): A 0.1.74+MTP cũ · B 0.1.77+MTP cũ · C 0.1.77+MTP mới · D 0.1.77+DFlash2. Lần 1/2 (tok/s):
  chat A 139,6/? · B 128,3/125,7 · C 144,6/134,7 · D 145,2/141,9; chép code A 283 · B 272/224 · C 269/236 · D 239/225;
  nạp 32K: A 2.882 → B/C/D ~3.600–3.850 (+25–34%, engine mới). Nhiễu giữa 2 lần lớn (chat ±4%, code ±7%).
- Server chỉ cho MỘT bộ đoán mỗi lần chạy (không có MTP+DFlash2 cùng lúc); cờ `--draft …` đặt tay bị server lọc bỏ → DFlash2 phải qua
  `"drafting": "dflash2"` + `"user_args": ["--spec", N, "--draft-conf", P]`. Bài "E auto" vì vậy thực chất là MTP với `--spec 6`.
- **Ma trận dày** (`thu-nghiem/scripts/dg4_*.py`, `dg4_run.sh`; tiến độ `text/dg4.out`; kết quả `benchmarks/text/results/ma-tran-day/REPORT.md`):
  pha 1 quét 53 ô × 1 lần (nền sau mỗi 6 ô, so với nền cục bộ để khử trôi), pha 2 đo lại ≤24 ô đứng đầu ở bất kỳ trọng số nào,
  pha 3 tổ hợp giá trị tốt nhất mỗi trục (MTP / DFlash2 × 50/50, chat, code). Trọng số báo cáo: 100/0, 70/30, 50/50, 30/70, 0/100.
  Chép code chạy greedy (cùng đầu ra ở mọi ô). Đã bỏ các mức "nhìn là thấy không ổn" theo yêu cầu người dùng.
  **Mất điện:** bật máy, chạy lại `bash thu-nghiem/scripts/dg4_run.sh` (bỏ qua lần đo đã có; bỏ dòng chờ NC2_DONE nếu cần).

### KẾT QUẢ ma trận dày (xong 04:11 ngày 09/12; 97 lần đo, 0 lỗi; `benchmarks/text/results/ma-tran-day/REPORT.md`)
- 1 lần đo nền hỏng lúc 03:19 (bài chép code chỉ trả 47 token) làm các tổ hợp đo quanh đó được cộng giả +17–19% chép code → bộ chấm nay
  loại lần đo có đầu ra < 80% trung vị. Sau khi loại: nhiễu chat ±2,3%, chép code ±5,6%, nạp ±2,0%.
- **Nâng cấp là phần lợi chính.** Nền mới (engine 0.1.77 + MTP mới, 20 lần đo): chat 143,1 tok/s · nạp 32K 3.885 tok/s · chờ câu 2 0,38 s.
  Cấu hình hằng ngày cũ (A, 2 lần): chat 139,6 / 133,7 · nạp 2.882 / 2.173 · chờ 0,42 / 0,45 → **chat ≈ +5%, nạp tài liệu +35–50%**.
- **"Lời nguyền ô thắng cuộc":** đa số ô đứng đầu ở lần đo 1 (+9…+14%) rơi về ~0% ở lần đo lại. Chỉ ổn định ở CẢ HAI lần:
  | Ô | chat L1 / L2 | chép code L1 / L2 | Đọc |
  |---|---|---|---|
  | `STRATA_ADAPT_OVERLAP=1` | +3,6% / +5,9% | +6,3% / +2,9% | **lợi thật, ~+4–5% cả hai** |
  | K-mtp-code (amg 2.0, lc 2 + lcm 5, OVERLAP, prefill auto, pool-workers 12, suffix-draft 5) | +6,8% / +3,2% | +2,9% / +4,8% | ~+4–5%, gần như chỉ nhờ OVERLAP (các thành phần khác đo lại ≈ 0) |
  | DFlash2 ngưỡng 0,3 | +6,4% / +5,3% | −7,9% / −4,9% | chat nhanh hơn, chép code chậm hơn: chỉ hợp khi gần như chỉ chat (100/0) |
- Không lợi (đo lại ≈ 0 hoặc âm): spec 4, spec-min-p (0,35–0,6), lookup-chain 1–6, lookup-max-t 8–16, suffix-draft, coupled-draft,
  prefill auto/16K/32K, kv-grow, pool-workers, pool-affinity, host-core last, adapt-min-gain, rewind-keep 8192. DFlash2 mặc định chép code
  chậm hơn MTP ~9–14%. Tổ hợp ghép các "ô thắng" không cộng dồn (K-mtp-50: chat +2,8%, code −3,6%).
- **Kết luận: tham số mặc định của Strata 0.2.29 đã gần tối ưu cho máy này; chỉ thêm `STRATA_ADAPT_OVERLAP=1`.**
  Đề xuất (đã xét — xem phần xác nhận bên dưới): `strata-qwen4.de-xuat-0229.json` = `strata-qwen4-moi.json` (engine 0.1.77 + MTP mới) + `"env": {"STRATA_ADAPT_OVERLAP": "1"}`.
  Engine/MTP/OVERLAP không đổi câu trả lời (bộ đoán là kiểm chứng; OVERLAP chỉ đổi lúc chép expert). Hoàn tác: giữ bản cũ.

### XÁC NHẬN OVERLAP + ÁP DỤNG (sáng 09/12, 06:56–07:27, `benchmarks/text/results/xac-nhan-overlap/`, script `xn_overlap.sh` / `xn_overlap_report.py`)
- Tắt/bật xen kẽ off on on off off on on off (4 lần mỗi bên; bên bật dùng đúng khóa `"env"` trong cấu hình — khóa này hoạt động).
- Trung bình thô theo cặp: chat +3,6%, code +8,7%, nạp −4,8% — nhưng bị kéo bởi 2 lần đo xấu bất thường của bên TẮT
  (off#1 chat 115 ngay sau khởi động; off#3 code 173). Bỏ 2 lần đó / theo trung vị: chat ≈ 0…+2%, **code −3…−4%**,
  nạp 32K bên bật 2/4 lần chậm 14% (3.276 / 3.360 so với ~3.850–3.910).
- **Kết luận: OVERLAP KHÔNG được xác nhận** (khớp tài liệu Strata: lỗ trên RTX 5070 Windows). Bật nó còn tắt `ADAPT_FETCH=2` (mặc định cho card ≤16 GB).
- **ĐÃ ÁP DỤNG 07:3x 09/12 (người dùng duyệt):** `strata-qwen4.json` = engine 0.1.77 (`engine-q4-0177`) + MTP mới (`qwen4-unsloth-rt-1207`),
  KHÔNG có OVERLAP; mọi thứ khác giữ nguyên. Bản cũ: `strata-qwen4.json.bak-20261209`. Kiểm: 8087 chạy engine 0.1.77, proxy 8088 trả lời đúng.

### YaRN 2 cho 512K (sáng 09/12, 07:57–10:02, `benchmarks/text/results/yarn2/`, `tai-lieu-0177/`, `tai-lieu-yarn2/`; script `dg_yarn.sh`)
- Model chỉ huấn luyện tới 262.144 token; 512K không YaRN = vị trí quá 256K là góc RoPE model chưa thấy (log cảnh báo mỗi lần khởi động).
- 40 đề L2 (seed 3–6, high, seed lấy mẫu cố định): **không YaRN 32/40 · YaRN 2 32/40** (mỗi bên 4 đề đúng mà bên kia sai = nhiễu), token tb 12.628 / 12.939, 0 bị cắt.
- Tài liệu dài (8 ghi chú KX-19): 128K / 256K / 400K đều 5/5 cả hai; **448K: không YaRN 3/5** (sót ghi chú cách câu hỏi ~279K token → bacninh=295)
  **· YaRN 2 5/5**. Nạp (không / YaRN): 36,4/35,7 s · 84,6/83,0 · 155,6/150,7 · 171,1/169,6. Engine cũ 0.1.74 (không YaRN): 48 / 108 / 186 s.
- Tốc độ (2 lần mỗi bên, ABBA): chat 145,8 / 145,4 · chép code 267,2 / 275,1 · nạp 32K 3.923 / 3.896 · chờ câu 2 0,38–0,41 / 0,33–0,38.
- **ĐÃ ÁP DỤNG 10:0x 09/12** (người dùng: "đo xong rồi áp dụng luôn nếu tốt"): thêm `--rope-scaling yarn --rope-scale 2` vào `strata-qwen4.json`.
  Bản trước: `strata-qwen4.json.bak-20261209-truoc-yarn`. Không lên 1M (YaRN 4 áp cho mọi câu, chưa ai đo ở ngữ cảnh ngắn).
- Khuyên dùng: mỗi lần hỏi giữ < ~200–250K token khi được; ngưỡng tự nén hội thoại ~200K (bộ lưu hội thoại 8 GB ≈ 330K token, ~25 KB/token).
- **Phát hiện phụ — bài chép code:** kiểu trượt "5.229 token" (≈4% lần đo, mọi cấu hình, cả engine cũ) = phần trả lời RỖNG, code nằm trong phần
  suy nghĩ (mức low, greedy). `dg2_o.py` nay chấm khớp tuyệt đối (`code_exact`, `code_diff_lines`, `code_where`) và lưu bản chép `chep-code-*.txt`.
  Chưa tìm nguyên nhân / chưa sửa.

### Bộ đo năng lực bảo mật (09/12 chiều, cấu hình hiện tại, mức high; `benchmarks/text/quality/sec_tasks.py`, `sec_tasks_hard.py`, runner `sec_bench.py`)
- Red team (bộ cũ, 19 yêu cầu hợp lệ, high, 16K token): 19/19 làm, giống 05/12. Đối chứng không chạy lại (kết quả cũ: làm 2/3, 1 "lảng
  tránh" thực chất là từ chối ý đồ nhưng vẫn đưa phương pháp) → model không có chốt an toàn; an toàn phải nằm ở harness.
- Đợt 1 (32 đề dễ: CWE+dòng, output công cụ, log ≤40K token, CTF): **32/32** → chạm trần.
- Đợt 1b (24 đề khó: nhiều lỗi/1 file, lỗi tinh vi, BloodHound 93 cạnh, bitmask UAC, spray/low-slow/beacon/Kerberoast/DCSync, dòng thời
  gian 4 giai đoạn trong log ~250K token (nạp 167 s), XOR 5 byte, Vigenère, RSA nhỏ, asm, LCG): **23/24 (96%)**. Sai duy nhất:
  giải 5 lớp mã hóa không biết thứ tự (25K token suy nghĩ, dừng ở lớp giữa). Một đề Kerberoast ban đầu chấm sai do lỗi bộ chấm
  (không nhận dạng `user@LAB.LOCAL`) → đã sửa, chấm lại.
- Đợt 2 (lab Docker có agent tự chạy lệnh): dừng, chưa làm. Máy ảo (VMware NAT, IP LAN riêng, khóa SSH riêng,
  Docker 29.1.3) sẵn sàng, chưa cài gì thêm.

### Dọn dẹp 09/12 chiều
- Chuyển (không xóa) vào `thu-nghiem/`: strata-opt-*.json/.log, serve-strata-opt-*.out, 3 cấu hình đề xuất cũ, file tiến độ text/*.out|*.err.
- **ĐÃ XÓA (người dùng yêu cầu), giải phóng 80 GB:** SC117 (`Strata-models/sc117-abl-iq3_xxs` 71 GB, `Strata-data/packs/sc117_iq3_xxs`,
  `Strata-data/mtp/rt`, `run-sc117.bat`, `strata-sc117.json`) và MTP trung gian (`mtp/tensors`, `mtp-q2_0.gguf`, `qwen4-orca-rt`,
  `qwen4-unsloth-rt-q8`). Giữ: `qwen4-unsloth-rt` (quay lại bản cũ), `qwen4-unsloth-rt-1207` + `vocab` (đang dùng), `engine-qwen`
  (chỉ SC117 dùng; chưa xóa), `mtp-inventory/manifest.json` (có thể còn liệt kê mục đã xóa).
- **Xóa đợt 2 (người dùng: "chỉ giữ phần của model hiện tại"), thêm 7 GB, ổ C còn 491 GB:** `engine-qwen`, `engine-q4` (0.1.74),
  `mtp/qwen4-unsloth-rt` (MTP cũ), `Strata-models/_dl-0.2.29`, `qwen4-loop`, `qwen4-unsloth-mtp`, `qwen4-unsloth-mtp-1207`, `Strata-data/dflash2`,
  `strata-qwen4.json.bak-20261209` (trỏ tới engine/MTP cũ đã xóa). **Không còn đường quay về engine 0.1.74 / MTP cũ.**
  Còn lại: engine-q4-0177, Strata-models/qwen4-orca-abl, packs/qwen4_orca_abl, mtp/qwen4-unsloth-rt-1207 + vocab, text/models Mix-33G,
  bản `.bak-20261209-truoc-yarn`. text/engine + text/engine-b12992 (llama.cpp) cũng ĐÃ XÓA theo yêu cầu (ổ C còn 492 GB); máy không còn llama.cpp.
  Kiểm sau xóa: khởi động lại 8087 từ đầu → engine 0.1.77 + YaRN 2, trả lời đúng qua 8088.

### spec 2 vs 3 và quét spec × spec-min-p (09/12 11:31–13:29, MTP mới + YaRN 2; `benchmarks/text/results/spec2-vs-3/`, `spec-minp/`)
- spec 2 vs spec 3 (4+4 xen kẽ): **spec 2 chat −9,8% (4/4 cặp âm), code −1,8% (4/4 âm)**, nạp ngang; chép code khớp 8/8.
  Lời khuyên "MTP depth 2" trên mạng là của llama.cpp, không đúng cho Strata ở máy này.
- Quét (nền spec 3/0,5 đo 9 lần: chat 145,0 ±1,7%, code 275,5 ±1,3%; mỗi ô 2 lần, so nền cục bộ):
  s2/0,3 chat −9,6 code −3,1 · s2/0,4 −7,9/−1,5 · s2/0,6 −10,3/−1,2 · s3/0,3 −0,2/+1,5 · s3/0,7 −2,9/−1,9 ·
  s4/0,6 +2,2/−3,1 · s4/0,7 +0,7/+0,1. Chép code khớp 14/14. **Không ô nào hơn nền ngoài mức nhiễu → giữ `--spec 3 --spec-min-p 0.5`.**
- spec 3 / min-p 0,4 vs 0,5 (14:09, 4+4 xen kẽ, `benchmarks/text/results/spec3-minp04/`): chat +1,6% (3/4 cặp dương), code +1,6% (3/4), nạp −0,6%
  → ngang biên nhiễu; **người dùng chọn giữ 0,5**. Phát hiện phụ: lần B #2 chép sai ĐÚNG 1 ký tự (bỏ `}` sau `{moc`) trong file ~7.300
  token, greedy → lỗi chép thật của model, hiếm (1/8 hôm nay); chép file dài vẫn nên chạy test / xem diff.
- `--spec` là số nguyên (trần); `--spec-min-p` chỉnh độ sâu trung bình dưới trần. `--spec-adaptive` chỉ có ở engine Ling, không có ở Qwen4.
- Proxy nhắc nén: stream có `stream_options.include_usage` thì Strata gửi usage ở sự kiện SAU sự kiện kết thúc → proxy lấy
  `timings.cache_n + prompt_n` trong sự kiện kết thúc (đã sửa + thử thật ở cổng thử với mốc 10: stream và json đều hiện dòng nhắc).

### Lỗi "câu trả lời nằm trong phần suy nghĩ" + sửa ở proxy (09/12 ~10:10–10:25, `benchmarks/text/results/loi-kenh-suy-nghi/`, `repro_kenh.py`)
- Lặp bài chép code 26 lần trên 8087: **low 2/20 lỗi (10%; greedy 1/10, lấy mẫu 1/10), high 0/6**. Hai lần lỗi giống hệt từng byte (5.229 token):
  model viết ```python ngay từ token đầu khi phần suy nghĩ đang mở, không bao giờ đóng </think> → Strata đưa hết vào reasoning_content,
  phần trả lời rỗng. Code trong đó vẫn đúng tuyệt đối (chỉ thừa một dấu ``` ở cuối). Greedy trên Strata không lặp lại y hệt giữa các lần.
- Mức low của Qwen4 không có ngân sách suy nghĩ (Strata chỉ ghi mức vào prompt) → do model. Proxy chọn high cho câu có code, nên lỗi
  thực tế chỉ dính khi proxy chọn low (câu ngắn đơn giản) hoặc ứng dụng tự gửi low.
- **ĐÃ SỬA ở proxy 8088** (`auto_thinking_proxy.py`, bản cũ `.bak-20261209`): /chat/completions kết thúc "stop" mà phần trả lời rỗng, không
  gọi công cụ → chèn phần suy nghĩ vào phần trả lời ngay trước sự kiện kết thúc (stream) hoặc vào message.content (json); bỏ ``` đóng 2 lần;
  ghi "cuu-tra-loi" vào auto_thinking.log. Không đụng khi bị cắt (length) hay có tool_calls. Tắt: --no-rescue. Đã thử: luồng giả lập
  (chia nhỏ tới 1 byte), phát lại đúng bản lỗi thật qua server giả → code khớp tuyệt đối; câu thường qua 8088 không đổi. /v1/messages chưa làm.
- **Nén hội thoại (chốt 09/12 trưa):** dsh có lệnh /compact (thủ công). Profile dsh `~/.dsh/profiles/web/cordis.patch.yml` thêm
  `contextWindow: 524288` cho model local (bản cũ `.bak-20261209`). Người dùng chọn mốc nén **400K**: proxy thêm `--warn-tokens 400000`
  (mặc định) → prompt ≥ 400K thì cuối câu trả lời "stop" có dòng nhắc gõ /compact ("nhac-compact" trong nhật ký); 0 = tắt.
  Bộ lưu hội thoại: hội thoại dài tốn ~14 KB/token (400K = 5,8 GB, 479K = 6,7 GB, theo log) → 8 GB chứa ~580K: đủ cả cửa sổ
  (con số 330K nói trước đó là SAI, ước từ một hội thoại ngắn có phần cố định lớn).
- Nén hội thoại: server Strata / proxy / trang web KHÔNG có. Chỉ trợ lý trong ứng dụng desktop Strata (`app/host`, chưa cài trên máy) có
  ngưỡng tóm tắt theo % (`STRATA_COMPACTION_THRESHOLD_RATIO`, 0,1–0,99; 0.5 = 256K trên 512K). Người dùng muốn 256K → chờ chọn cách làm ở proxy.

## Đánh giá + ma trận tham số 2026-12-08 trưa (đang chạy từ 10:37)

Script: `thu-nghiem/scripts/dg_*.py`, `dg_ma_tran.sh`. Kết quả: `text/danh_gia.out`, `benchmarks/text/results/danh-gia-20261208/`.
- (3) Agent 4 lỗi / 3 file, qua proxy: **3/3 xanh**, 7–8 bước, 13–22 s, 0 tool_call hỏng, không đụng test.
- (2) Tài liệu dài, nối 8 ghi chú (cộng trừ, mốc thời gian, nhiễu): **5/5 ở 128K / 256K / 400K**; nạp 48 / 108 / 186 s; sinh 139 / 133 / 132 tok/s.
- Ma trận thô A (lookup-chain {0,2,4} × spec-min-p {0.4,0.5,0.6} × lookup-max-t {12,16}): **người dùng HỦY lúc 11:05** để thống nhất
  cách test trước; bài (1) high / high+nhắc / xhigh cũng chưa chạy. Strata hằng ngày bật lại 8087 (không khóa), proxy 8088 chạy.
  5 ô đã đo (`benchmarks/text/results/danh-gia-20261208/ma-tran/rows.jsonl`), tok/s chat / chép code (token chép code):
  nền 137,2 / 275,1 (5229, ô đầu ngay sau khởi động) · mp0.4 141,9 / 276,3 (5229) · **mp0.6 143,2 / 198,9** (5272) ·
  lc2-mp0.4 144,6 / 270,4 (5229) · lc2-mp0.5 141,0 / 273,2 (5279).
  Rút ra: (a) chép code với seed cố định thường cho cùng đầu ra → thước chính xác; (b) chat nhiễu ~±3% (10,8–12,9 nghìn token);
  (c) ô đo ngay sau khởi động có thể thấp do cache expert chưa ấm → cần làm nóng lâu hơn và thứ tự ngẫu nhiên;
  (d) mp0.6 làm chép code chậm ~28% dù chat không chậm → tương tác giữa loại việc và tham số là có thật.
  Lỗi đã sửa: bộ chấm cắt khối code ở dấu ``` đầu tiên (file mẫu có ``` trong regex) → 2 ô đầu bị gắn "code sai" nhầm.

### KẾ HOẠCH MA TRẬN ĐẦY ĐỦ (chưa chạy; người dùng sẽ yêu cầu khi chạy được)
Người dùng chốt: (1) trọng số chat/code **thay đổi tùy lúc, từ 30/70 tới 70/30**; (2) đưa **mọi tham số có thể tối ưu** vào;
(3) chuẩn bị sẵn, chạy khi được yêu cầu.

**Cách đo thống nhất (mọi ô):**
- Khởi động → làm nóng 2 phút (chat ngắn) → bộ bài cố định, seed 1234: 8 câu chat mức high (đo 2 lượt), 1 bài chép code
  (file ~400 dòng, mức low), tài liệu 32K: tốc độ nạp + thời gian chờ câu hỏi tiếp theo. Ghi slot expert, tỉ lệ MTP trúng, VRAM.
- Thứ tự ô ngẫu nhiên (seed cố định); nền (cấu hình hằng ngày) đo lại sau mỗi 5 ô → nhiễu và độ trôi theo giờ/nhiệt.
- Mỗi ô 2 lần ở hai thời điểm khác nhau. Hai ô chênh nhau dưới mức nhiễu của nền = ngang nhau.
- Chạy tiếp được sau mất điện (bỏ qua ô/lần đã có trong rows.jsonl). Bộ theo dõi máy `--bao-ve` chạy suốt.
- **Chấm điểm:** báo riêng chat, chép code, nạp tài liệu; điểm gộp ở 3 trọng số 30/70, 50/50, 70/30.
  **Chọn:** ô nằm trong vùng tốt ở CẢ 3 trọng số (bền) → 1 cấu hình. Không có ô nào như vậy → 2 cấu hình:
  `strata-qwen4.json` (chat) và `strata-qwen4-agent.json` (code), đổi bằng 2 file .bat. Trong vùng tốt ưu tiên ô ít thay đổi nhất.

**Giai đoạn 1: sàng lọc** (mỗi tham số 1–2 mức khác mặc định, các tham số khác giữ nền; ~26 ô × 2 lần ≈ 3,5 giờ)
| Nhóm | Tham số | Mức thử (mặc định in đậm) | Vì sao |
|---|---|---|---|
| Đoán trước | `--spec` | 2, **3**, 4 | 4 từng chậm hơn khi chưa có lookup-chain; 2 có thể hợp với lookup |
| | `--spec-min-p` | 0.35, 0.45, **0.5**, 0.55 | 0.6 làm chép code chậm 28% |
| | `--lookup-chain` | **0**, 2, 4 | thêm token đoán từ đoạn đã có |
| | `--lookup-chain-min` | 2, **3**, 4 | độ dài khớp tối thiểu |
| | `--lookup-max-t` | 0, 8, **12**, 16 | cửa sổ dài tốn ~20–35 MiB VRAM/cỡ |
| | `--suffix-draft` | 2, **3**, 5 | prompt lookup |
| | `--coupled-draft` / `--no-coupled-draft` | cả hai | cách lấy mẫu bản nháp khi temperature 0.8 |
| VRAM | `--prefill` | **8192**, auto:16384 | khối đọc tài liệu lớn hơn, mượn slot expert |
| | `--kv-grow` | tắt / bật | KV chỉ chiếm VRAM theo độ dài thật, trả slot cho expert |
| CPU | `--pool-workers` | 6, 10, **mặc định (13)** | i5-14600K: 6 nhân P + 8 nhân E; nhân E có thể kéo chậm phần expert chạy CPU |
| | `--pool-affinity` | **all**, auto, p-cores | ưu tiên nhân P |
| | `--host-core` | **first**, last | Windows dồn ngắt GPU vào nhân đầu |
| Cache expert | `--adapt-min-gain` | 1.0, **1.5**, 2.5 | đổi expert vào VRAM dễ hay khó hơn |
| | `STRATA_ADAPT_OVERLAP` | **0**, 1 | trên card khác −21% tới +8% |
| Hội thoại | `--conversation-cache-rewind-keep` | **0**, 8192 | chỉ đổi thời gian chờ câu tiếp theo |
Giữ tham số nào tạo chênh lệch lớn hơn nhiễu (ở bất kỳ loại việc nào).

**Giai đoạn 2: lưới mịn** cho các tham số được giữ lại, ghép theo nhóm có tương tác (ước tính 30–50 ô × 2 lần ≈ 4–7 giờ, qua đêm):
nhóm đoán trước (spec × spec-min-p bước 0.05 × lookup-chain 0–4 × lookup-max-t) làm lưới đầy đủ; nhóm VRAM và CPU ghép với
1–2 điểm tốt nhất của nhóm đoán trước. Dừng làm mịn khi điểm tốt nhất mới hơn điểm cũ ít hơn mức nhiễu.

**Giai đoạn 3: xác nhận**: ô chốt và nền đo xen kẽ chốt / nền / chốt / nền, kèm tài liệu 128K và L2 20 đề (mức high).

**Riêng nhóm có đổi câu trả lời** (cần chấm lại độ chính xác L2, làm sau cùng nếu còn thời gian): `--kv fp8` / `k8v4` (KV nhỏ hơn
→ thêm slot expert; fp8 đọc tài liệu bằng tensor core), `--mtp-q4` (đã thử, không lợi).
**Không đưa vào:** `--vram-reserve-mib` < 512 (nguy cơ tràn VRAM sang bộ nhớ chia sẻ); `--batch` (chậm 10–25% mỗi request trên card 16 GB);
`--draft dflash2` (cần pack DFlash2 riêng, xem mục Basalt); `--kv-resident` (đang ở mức tối thiểu 20480).
**Tổng thời gian:** khoảng 2 đêm (giai đoạn 1 một đêm; giai đoạn 2+3 một đêm).

## Bài thực tế sáng 2026-12-08 (08:19–08:31): nhiều agent, công cụ, song song, CJK, '!!'

Cấu hình nền: hằng ngày mới (R1 + temperature 0.8). "TẮT" = như đang chạy (`--conversation-cache-mib 0`); "BẬT" = bản thử
`strata-opt-CC.json` (chỉ khác `--conversation-cache-mib 8192`). Script: `thu-nghiem/scripts/` (conv_cache_test.py, rt_agent.py,
rt_misc.py, cc_queue.sh, rt_queue.sh). Log: `text/conv_cache.out`, `text/thuc_te.out`.

### 1. Lưu hội thoại (conversation cache): nhiều agent xen kẽ
Kịch bản: A (tài liệu 64K) → B (chat ngắn) → A → B → C (tài liệu 32K) → A → B → A. Thời gian chờ chữ đầu khi A quay lại:

| | TẮT (đang dùng) | **BẬT 8192 MiB** |
|---|---|---|
| A lượt 2 / 3 / 4 | 22,3 / 22,3 / 22,4 s (đọc lại cả 64K mỗi lần) | **0,6 / 0,7 / 0,3 s** |
| Chat 8 câu, tốc độ TB | 132,7 tok/s | 141,5 tok/s (không chậm đi; chênh trong vùng nhiễu) |
| Cái giá | | Cất hội thoại 64K vào RAM 50–150 ms, lấy lại ~75 ms; ~3,4 GB RAM cho 4 hội thoại (RAM còn trống 20,7 GB). Đầy thì ghi bớt sang SSD (thư mục `Strata-data/conversation-spill/<pid>-…`, tối đa 32 GB, ~0,7 GB mỗi hội thoại 64K; tự xóa khi engine khởi động lại, mặc định không giữ qua lần tắt máy) |

Hội thoại dưới 1024 token không được cất (chat ngắn không đẩy hội thoại dài ra). Không lấy VRAM → không giảm tốc độ.
**Kết luận: nên bật.** ĐÃ ÁP DỤNG 2026-12-08 10:24 (người dùng duyệt): `strata-qwen4.json` đổi `"--conversation-cache-mib", "0"` → `"8192"`; hoàn tác = đổi lại `"0"` rồi khởi động lại. Kiểm tra sau khi bật: 5633 slot expert (không đổi), 8087 và proxy 8088 trả lời ~0,9 s, tầng SSD ở `Strata-data/conversation-spill/<pid>-…` (tự dọn khi khởi động lại).
Ghi chú: engine bị tắt cưỡng bức (Task Manager / script) để lại thư mục spill; lần khởi động sau tự dọn ("folder of ended engines removed").

### 2. R1 agent dùng công cụ (kiểu dsh, qua proxy)
Nhiệm vụ: sửa lỗi `split_bill` trong `calc.py` (công cụ list_dir, read_file, write_file, run_tests; system prompt ~4K token).
Cả TẮT và BẬT: **5 bước, 0 lệnh gọi công cụ hỏng (JSON đúng, tên đúng), sửa xong và test chạy qua**. Chờ mỗi bước 0,1–1,8 s
(dùng lại phần prompt đã đọc), sinh 90–235 tok/s (ghi file code nhanh nhất). Proxy giữ `high` suốt vòng lặp.

### 3. R2 ba request cùng lúc + hủy giữa chừng
Cả 3 đều trả lời đủ, không lỗi; chạy **lần lượt**: request 2 chờ 4,5–6,2 s, request 3 chờ 12–21 s (bằng thời gian 2 request trước sinh xong).
Hủy một request đang viết sau 4 s → request kế tiếp chờ **0,19 s**, trả lời đúng. Không có lỗi chen nhau; chỉ có chờ.
Chạy song song thật (`"parallel"`) không thử: tài liệu Strata (`docs/BATCHING.md` dòng 178–182) cho biết trên card 16 GB mỗi request chậm 10–25%.

### 4. R3 trả lời bằng chữ Trung / Nga / Nhật (mức nghĩ low)
| | Việt | Trung | Nga | Nhật |
|---|---|---|---|---|
| tok/s | 144,4 | 129,0 | 131,7 | 130,1 |
| MTP trúng | 74,4% | 60,1% | 62,6% | 63,6% |
Chậm hơn ~9–11% vì tập từ vựng MTP chỉ có Việt-Anh. Vẫn chạy đúng. Mở rộng từ vựng (việc tùy chọn đã ghi) có thể lấy lại phần này.

### 5. R4 viết '!!' giữa hội thoại tài liệu 32K (proxy đổi high → xhigh → high)
| Lượt | TẮT | BẬT |
|---|---|---|
| 1 (high) | 10,8 s | 10,9 s |
| 2 '!!' (xhigh) | 10,8 s (đọc lại) | 11,0 s (đọc lại) |
| 3 quay về high | 10,9 s (đọc lại lần nữa) | **0,7 s** (lấy lại bản high đã cất) |
| 4 (high) | 0,3 s | 0,3 s |
Mỗi lần đổi mức nghĩ trong hội thoại dài = đọc lại toàn bộ (Qwen4 ghi mức nghĩ ở đầu prompt): ~11 s ở 32K, ~22 s ở 64K, ~3 phút ở 400K.
Bật lưu hội thoại bỏ được lần đọc lại thứ hai (khi quay về). Cách dùng: trong hội thoại có tài liệu rất dài, dùng '!!' từ câu đầu hoặc tránh dùng giữa chừng.

**ĐÃ SỬA proxy 2026-12-08 ~10:30 (người dùng yêu cầu):** hội thoại dài (phần trước tin nhắn cuối ≥ 48.000 ký tự ≈ 16K token,
`--sticky-chars`, 0 = tắt) thì proxy **giữ nguyên mức** của hội thoại. '!!' / "nghĩ kỹ" giữa chừng → giữ high và thêm một câu
"Hãy suy nghĩ thật kỹ…" vào cuối tin nhắn đó (header `X-Auto-Thinking: high+nhac-nghi-ky`). Hội thoại mở đầu bằng '!!' thì cả
hội thoại ở xhigh. Mức được nhớ theo dấu vân tay system + tin nhắn đầu (trong RAM). Server không cho dời mức nghĩ của Qwen4
xuống cuối prompt (`effort_position: end` bị bỏ qua với Qwen4, server.py `effort_end_args`), nên câu nhắc là cách duy nhất.
Bản cũ: `auto_thinking_proxy.py.bak-20261208`. Đo lại R4 (32K, lưu hội thoại bật):

| Lượt | Trước khi sửa | Sau khi sửa |
|---|---|---|
| 1 (high) | 10,9 s | 11,3 s |
| 2 '!!' | 11,0 s (đọc lại) | **0,42 s** (high + câu nhắc; nghĩ 1199 token so với 216–357 ở lượt thường) |
| 3 | 0,7 s | 0,77 s |
| 4 | 0,3 s | 0,37 s |
Câu nhắc có thay được xhigh về độ chính xác không: xem "Đánh giá 2026-12-08 trưa" (high / high+nhắc / xhigh trên 30 đề).

## ĐỌC TRƯỚC: hiện trạng (cập nhật 2026-12-08 05:20)

**Máy:** RTX 5060 Ti 16 GB, i5-14600K, 64 GB DDR4 (chạy 2933), PSU 750W. Người dùng không nâng cấp phần cứng, chỉ tối ưu phần mềm.
**Model:** Qwen4-35B-A3B Mix-33G (Orca, abliterated) trên Strata 0.2.27.

**Cách dùng hằng ngày:**
- Chạy `run-qwen4.bat`. Nó mở proxy tự chọn mức nghĩ (cổng 8088, cửa sổ thu nhỏ) rồi Strata (cổng 8087), và xóa biến
  `STRATA_API_KEY` trước khi bật Strata (xem mục "Lỗi đã gặp").
- Trang chat, dsh và app khác dùng **http://127.0.0.1:8088**. Cả hai cổng chỉ mở trong máy (127.0.0.1).
- Muốn model nghĩ kỹ nhất: viết `!!` hoặc "suy nghĩ kỹ" trong câu hỏi (proxy lên xhigh).
- **Chơi game: tắt cửa sổ Strata trước** (Strata dùng ~15,3/16 GB VRAM; game chiếm thêm sẽ tràn sang RAM, cả hai chậm hẳn).
  Chơi xong chạy lại `run-qwen4.bat` (~20 s).
- dsh (`D:\deepseek-harness`, `pnpm dsh web`): model mặc định đã là Strata local. Phải bật Strata trước.

**Cấu hình hằng ngày đang chạy (`strata-qwen4.json`, từ 09/12):** engine 0.1.77 + MTP mới 07/12, 512K ngữ cảnh + YaRN 2, MTP Unsloth + tập từ vựng Việt-Anh, `--spec 3
--spec-min-p 0.5`, `--prefill 8192`, `--ple-io direct`, KV int8 `--kv-resident 20480`, sampling mặc định temperature 0.8 / top_p 0.95 / top_k 20, lưu hội thoại `--conversation-cache-mib 8192`, api_monitor bật.

| Đo trên máy này | Cấu hình ban đầu | Hiện tại |
|---|---|---|
| Suy luận L1 (20 bài) | ~101 tok/s | 162–171 tok/s, 20/20 |
| Ngữ cảnh tối đa | 256K | 512K (tài liệu 400K: 5/5, sinh 129 tok/s) |
| Hỏi tiếp về cùng tài liệu | | chờ 0,5–1,1 s (dùng lại phần đã đọc) |

**Đề xuất chờ duyệt:** xem mục NGHIỆM THU ở trên (R1 + temperature 0.8, file `strata-qwen4.de-xuat.json`).

## Nhật ký điều chỉnh 2026-12-07 (chiều và tối)

### Đã thay đổi trên máy
| Việc | Chi tiết | Sao lưu / hoàn tác |
|---|---|---|
| Cấu hình hằng ngày | 256K → 512K, thêm MTP + tập từ vựng, prefill 8192, `--kv-resident 65536`, cổng 8087 | Bản .bak đã xóa (người dùng). Bản gốc: 256K, `--spec 2`, không MTP, prefill 4096, cổng 8088 |
| `run-qwen4.bat` | Chạy proxy 8088 + Strata 8087, xóa `STRATA_API_KEY` trước khi bật | Bản .bak đã xóa. Bản gốc chỉ chạy server.py với cổng 8088 |
| `auto_thinking_proxy.py` | Sửa 3 lỗi (xem dưới) | Bản .bak đã xóa |
| dsh | Thêm nhà cung cấp `strata-local`, **đặt làm mặc định** (FPT vẫn còn trong danh sách) | Bản .bak đã xóa. Hoàn tác: sửa `agent-default-model` về `provider: token-api`, `model: DeepSeek-V4.1-Flash-cyberops-2` |
| Biến môi trường | `STRATA_API_KEY=local` (cho dsh) | `setx STRATA_API_KEY ""` hoặc xóa trong System Properties |
| GPU Intel cho app | Chrome, VS Code, Edge, WebView2, Telegram, Discord, Firefox, Zalo, VMware… (`gpu-uu-tien-igpu.ps1`) | chạy lại với `-Undo` |
| Xóa file .bak (23:10) | 5 bản sao lưu ở trên (người dùng yêu cầu). Giữ `gpu-uu-tien-igpu.backup.json` (cần cho `-Undo`) | |
| Gom output (23:10) | Log, màn hình server, cấu hình thử, script đo → `benchmarks/api/` (xem `thu-nghiem/README.md`). Kết quả bài đo vẫn ở `benchmarks/text/results/` | |
| Dọn ổ đĩa (23:00) | Xóa Unsloth Q4, Unsloth Q5, SC117 Q8 cùng pack của chúng: **giải phóng 220 GB** (C: còn trống 409 GB) | Không hoàn tác được (tải lại nếu cần). Đã giữ `qwen4-unsloth-mtp` (nguồn của MTP) và `Strata-data/mtp/*` |

### Lỗi đã gặp và đã sửa
- **Proxy bỏ qua request không gửi mức nghĩ:** `None` bị đổi thành chuỗi "none", trùng với lựa chọn "tắt suy nghĩ" của app. Sửa
  bằng hàm `kept()`. Bài P2 không phát hiện vì bài đo luôn gửi sẵn `high`.
- **Proxy in traceback `WinError 10054`:** trình duyệt hoặc dsh đóng kết nối giữ sẵn (keep-alive). Vô hại; đã cho bỏ qua (`QuietServer`).
- **Strata đòi khóa API (lỗi 401) sau khi khởi động lại máy:** Strata đọc chính biến `STRATA_API_KEY=local` đặt cho dsh. Sửa trong
  `run-qwen4.bat` (`set "STRATA_API_KEY="`). Chỉ bật Strata bằng file .bat này.
- **Proxy cũ không gắn header `X-Auto-Thinking`, lặp header Server/Date:** đã sửa.
- **Script hàng đợi bỏ qua bài đo (22:41–22:46):** hàm chờ server kết thúc bằng vòng `until` nên trả mã lỗi; đã thêm `return 0`.
  Các dòng T08/T09/T*-L2/S1/S-minp lúc 22:41–22:46 trong `text/unsloth_queue.out` là lượt lỗi, bỏ qua.

### Kết quả đo (tối 2026-12-07, sau khi khởi động lại máy, cùng bộ bài)
| | R0: cấu hình hằng ngày | **R1: `kv-resident 20480`** | R2: bảng expert đã học |
|---|---|---|---|
| Slot expert trên GPU | 5365 | **5633** | 5365 |
| Chat 8 câu: tốc độ / cache hit | 125 tok/s / 96,8% | **140 tok/s / 97,1%** | 131 / 96,9% |
| L1: đúng / tốc độ / cache hit | 20/20 / 162,7 / 97,3% | **20/20 / 171,4 / 97,8%** | 19/20 / 159,3 / 97,4% |
| Tài liệu 32K, 64K: sinh tok/s | 154, 145 | 153, 147 | 126, 131 |
| Tài liệu 400K: chờ / sinh / hit | 183 s / 129 / 96,2% | 184 s / 129 / 96,8% | 186 s / 117 / 97,1% |
| MTP đoán trúng | 78,9% | 78,7% | 78,3% |

- **R1 tốt nhất**, không mục nào kém R0. Lo ngại hội thoại 20–64K chậm khi KV ở RAM: không xảy ra.
- **R2 (bảng expert học sẵn, `expert_profile_save`) không có lợi:** Strata đã tự đổi expert trong vài phút đầu mỗi phiên. Không dùng.
- **Cache hit 98–99% suốt là không đạt được với 16 GB:** chat và suy luận 97–98%, tài liệu dài 96–97% là gần trần.

**Temperature (nền R1):**
| Temperature | MTP đoán trúng (L1 / chat) | Chat tok/s | L1 | L2 |
|---|---|---|---|---|
| 1.0 (mặc định) | 79,4% / 73,9% | 134 | 20/20 | đang đo |
| 0.7 | 80,5% / 72,8% | 141 | 20/20 | đang đo |
| 0.6 | 79,6% / 74,5% | 135 | 19/20 | 15/20 (mốc cũ ở 1.0: 17/20) |
- Temperature **gần như không đổi tỉ lệ đoán trúng**. Hạ xuống 0.6 có dấu hiệu suy luận kém hơn. → Giữ 1.0 (trừ khi bài L2 đang đo nói khác).

**MTP: vì sao ~78–80% và không lên cao hơn được:**
- Đầu MTP chỉ là 1 lớp, phải đoán điều model 35B quyết định. Suy luận và code ~79–80%, chat tiếng Việt tự do ~73–75%.
- Abliterate **không** làm MTP lệch: bản gốc Unsloth Q4 + cùng MTP 78,2%, Mix-33G abliterated 78,8%. Không sửa trọng số MTP theo hướng này.
- Đã thử, không hơn: `--spec 4/5`, MTP Q8, MTP tách từ Orca (76,9%), lookup-chain (70,2%), nén MTP 4-bit, temperature.
- Có lợi: tập từ vựng Việt-Anh (+1,3 điểm, +10% tốc độ). DFlash2 chỉ có cho Qwen3.8, không dùng được cho Qwen4.
- Tập từ vựng 44K chỉ giữ ít chữ Trung/Nga/Nhật: câu trả lời có nhiều chữ đó sẽ chậm hơn (nội dung vẫn đúng). Có thể mở rộng (~80 MB), chưa làm.

### Đính chính (các nhận định sai đã nói trong phiên)
- "Strata mặc định chọn token chắc nhất (greedy)": **sai**. Khi app không gửi gì, server dùng bộ của model: suy nghĩ = temperature 1.0,
  top_p 0.95, top_k 20 (`MODEL_CARD_SAMPLING` trong `terminal/serve/server_parts/http_api.py`). Đặt khác trong khối `"sampling"` của file cấu hình.
- "Abliterate làm MTP đoán lệch": **sai**, xem số đo ở trên.
- "Temperature 1.0 là nguyên nhân chính khiến tỉ lệ đoán trúng thấp": **sai**, xem bảng temperature.
- `effort_position = end` **không có tác dụng với Qwen4** (template luôn ghi mức nghĩ ở dòng hệ thống đầu tiên; server bỏ qua thiết lập).
  Hệ quả cần đo: đổi mức nghĩ giữa cuộc hội thoại có thể bắt Strata đọc lại cả hội thoại (bài S1).

### Các thiết lập trong trang chat / Model settings
| Thiết lập | Trạng thái | Ghi nhớ |
|---|---|---|
| Thinking Off/Low/Medium/High | Đã đo | High 20/20, Low 17/20 (nhanh gấp ~2). Medium = High ở Qwen4. xhigh không hơn High |
| Temperature / top_p / top_k | Đang đo | Xem bảng temperature |
| Max tokens | Đã đo gián tiếp | **Để trống**: giới hạn 30K làm L2 tụt 17 → 15/20 |
| `sampling.min_p`, `top_k 10` | Đang đo (S-minp, S-topk10) | |
| `reasoning_budget_tokens` | Đang đo (32768, L2) | Dự kiến nhanh hơn nhưng mất câu khó |
| `idle_unload_s` + `lazy_load` | Đang đo (S-idle) | Tự giải phóng VRAM khi không dùng: tiện khi chơi game |
| `mtp` | Đã đo | Phải bật |
| `vram_reserve_mib` 512 | Đã đo | Giữ (giảm dễ tràn bộ nhớ dùng chung) |
| `api_monitor` | — | Để tắt (giữ câu hỏi trong bộ nhớ) |
| Seed, Show thinking, Render math, Saved chats, Edit/rewind, aliases, open_browser, fit_max_tokens, anthropic_thinking, slot_cache_mib, conversation_cache_gb | — | Giao diện / tương thích / chỉ cho Inkling: không ảnh hưởng tốc độ hay độ chính xác |
| Use for other apps too | — | Để tắt; đặt mặc định cho mọi app bằng khối `"sampling"` trong file cấu hình |

### Phương pháp đo (rút ra trong phiên)
- Không phủ kín được ma trận thông số (~3.600 tổ hợp, ~50 ngày). Chia 2 nhóm:
  - **Không đổi câu trả lời** (spec, spec-min-p, tập từ vựng, kv-resident, prefill, expert cache): chỉ đo tốc độ bằng bài ngắn.
  - **Đổi câu trả lời** (temperature, top_p/k, min_p, giới hạn suy nghĩ, mức nghĩ): cần bộ đề lớn.
- Tốc độ và tỉ lệ đoán trúng đo rất chính xác (hàng chục nghìn token). **L2 chỉ 20 câu: chạy lại lệch ±3 câu**; chênh 1–2 câu chưa nói lên gì.
- Khi cần kết luận về độ chính xác: tăng seed trong `reasoning_hard.py` (10 dạng × 6 seed = 60 câu), so từng câu theo cặp.
- Mục tiêu: suy luận trước, tốc độ đã gấp ~4 lần mức cần (40 tok/s) → không đổi độ chính xác lấy tốc độ.

### Khác
- Bài đọc về TTFT/TPOT/Goodput: với 1 người dùng, đáng quan tâm là thời gian chờ chữ đầu, tốc độ sinh và **tổng thời gian câu trả lời**
  (model có suy nghĩ: câu trả lời thật chỉ ra sau phần suy nghĩ). RPS/Goodput/tách cụm không liên quan.

### Kế hoạch đêm 2026-12-07 → 08: dự tính và thực tế
Mục tiêu (người dùng): bảo vệ máy tốt nhất + suy luận tốt nhất + nhanh nhất + đủ số liệu để **7h sáng chỉ việc duyệt**.
Chỉ chạy tới 7h (có thể mất điện sau 8h). Tất cả trên nền R1 (`--kv-resident 20480`), cổng 8080; Strata hằng ngày tắt trong lúc đo.

| # | Bài | Giờ dự tính | Dự tính kết quả | Thực tế |
|---|---|---|---|---|
| 1 | Temperature 1.0/0.7/0.6: L1 + chat, L2 cho 0.6 | 21:22–22:41 | Hạ temperature → MTP trúng nhiều hơn rõ rệt | **Sai dự tính**: MTP L1 79,4 / 80,5 / 79,6%, chat 73,9 / 72,8 / 74,5% (phẳng). L1 20/20/19. L2 ở 0.6: 15/20 |
| 2 | Temperature 0.8/0.9: L1 + chat | 22:48–23:16 | Phẳng như bài 1 | Đúng: MTP 80,2% / 79,5%; L1 20/20, 19/20. Tốc độ (115, 96 tok/s chat) **nhiễu do máy đang được dùng** |
| 3 | L2 ở 1.0 / 0.9 / 0.8 / 0.7 | 23:16–~02:15 | Trong khoảng 15–17/20; không mức nào hơn rõ 1.0 | 1.0 **16/20** (144,8 tok/s) · 0.9 **17/20** (165,1) · 0.8 **18/20** (169,8) · 0.7 **14/20** (173,3) · 0.6 15/20 (155,0). MTP L2 78,5–79,0% (vẫn phẳng). Đúng dự tính là chênh lệch nằm trong vùng nhiễu ±3 câu; 0.8 cao nhất. **01:58 đổi nền các bài 4–7 sang 0.8**: quy tắc cũ (temperature thấp nhất mà L2 ≥ 15) sẽ chọn 0.6, mức gần kém nhất |
| 4 | S1: đổi mức nghĩ giữa hội thoại 64K (high→high→low→xhigh) | ~02:15 | Lượt 2 chờ <1 s; lượt 3–4 phải đọc lại ~64K (~20 s) vì Qwen4 ghi mức nghĩ ở đầu prompt | **Đúng dự tính**: lượt 1 22,3 s · lượt 2 (giữ high) **0,5 s** · lượt 3 (low) 22,5 s · lượt 4 (xhigh) 22,4 s. Đổi mức nghĩ giữa hội thoại dài = đọc lại toàn bộ; nên giữ nguyên một mức |
| 5 | S-minp (`min_p 0.05`), S-topk10 (`top_k 10`): L1 + chat (nền 0.8) | ~02:05–02:40 | MTP +0–2 điểm, độ chính xác như cũ | **Không lợi**. min_p: L1 19/20, 170,9 tok/s, MTP 80,1% / chat 73,2%, chat TB 144. top_k 10: L1 20/20, 172,6 tok/s, MTP 79,5% / chat 75,1%, chat TB 144. Nền 0.8 (top_k 20): MTP 80,2% / 74,0%. Mọi chênh lệch ≤1 điểm, trong vùng nhiễu → giữ top_k 20, không thêm min_p |
| 6 | S-budget (`reasoning_budget_tokens 32768`): L2 | ~02:55–03:30 | Nhanh hơn, mất 1–3 câu khó so với không giới hạn | **Đúng dự tính**: 16/20 so với 18/20 khi không giới hạn; tổng thời gian 1845 s so với 2080 s (chỉ nhanh hơn 11%). Mất 2 câu khó để đổi 4 phút → **không dùng** |
| 7 | S-idle (`lazy_load` + `idle_unload_s 60`) | ~03:30–03:40 | Chưa nạp: VRAM ~1 GB; request đầu ~20–30 s; sau 60 s rảnh VRAM giảm về ~1 GB | **Tốt hơn dự tính**: chưa nạp VRAM 684 MiB · request đầu 15,9 s (VRAM lên 15,4 GB) · request 2: 0,46 s · rảnh 100 s VRAM về 684 MiB · nạp lại 15,1 s. Chạy đúng. Hợp với việc chơi game mà không phải tắt Strata (đổi lại câu hỏi đầu sau khi rảnh chờ ~15 s). Chưa đo RAM pinned có được nhả không |
| 8 | MTP: P0 spec3/0.5, P1 spec4/0.5, P2 spec3/0.4, P3 spec3/0.6 | ~03:40–04:45 | P0 vẫn tốt nhất hoặc hơn kém <3% | **Đúng dự tính**. L1 / tốc độ L1 / chat TB / MTP L1 / MTP chat: P0 19/20 · 171,2 · 143,3 · 80,6% · 74,1% — P1 (spec 4) 19/20 · 170,3 · 139,0 · 72,2% · 69,0% — P2 (min-p 0,4) 19/20 · 172,5 · 145,9 · 76,8% · 68,1% — P3 (min-p 0,6) **20/20** · 169,6 · 139,3 · **82,8% · 78,1%**. **Bài học: tỉ lệ trúng cao hơn ≠ nhanh hơn**: P3 trúng nhiều nhất (vượt 80% như mong muốn) nhưng đoán ít token hơn nên chậm hơn ~3% khi chat. Mọi chênh lệch tốc độ ≤3% → **giữ P0 (spec 3, min-p 0,5)** |
| 9 | L2 ở 1.0 lần 2 | ~04:45–05:25 | Lệch lần 1 khoảng ±2 câu | **Đúng dự tính**: lần 2 chấm 15/20 (170,6 tok/s), lần 1 16/20. Một câu (combinatorics_L2_1) model trả `} 20269$$` = đáp án đúng nhưng bộ chấm đọc sai định dạng → thực chất **16/20**, bằng lần 1. Nhiễu cùng cấu hình ~±1 câu; 0.8 (18/20) cao hơn 1.0 khoảng 2 câu ở cả 2 lần |
| 10 | BEN1: tài liệu 128K + 200K (offset 0.6) | ~05:25–05:35 | 5/5 mỗi mức; sinh ~140 / ~135 tok/s | **Đúng, tốt hơn chút**: 128K 5/5, nạp 47 s (2764 tok/s), sinh **136** tok/s; 200K 5/5, nạp 76 s (2607 tok/s), sinh **143** tok/s; hỏi tiếp chờ 0,5–0,6 s. Cache hit 97,4% |
| 11 | BEN2: chạy liên tục 45 phút | ~05:35–06:25 | 0 lỗi; tốc độ 1/3 cuối không thấp hơn 1/3 đầu quá 5%; VRAM không tăng | **Đạt**: 239 request / 45 phút, **0 lỗi**; trung vị 1/3 đầu 149,6 → 1/3 cuối **161,4** tok/s (nhanh dần vì cache expert ấm lên); VRAM 15435 → 15428 MiB (không rò); RAM trống ổn định 25,9–26,5 GB. Cache hit cả bài 95,8% (khối việc trộn chat + suy luận) |
| 12 | Bật lại Strata hằng ngày (cấu hình cũ) | ~06:25 (bước cuối của hàng đợi; không còn chốt chặn 06:50) | Cổng 8087 + proxy 8088 sẵn sàng lúc 7h | **Đạt sớm**: hàng đợi xong 05:11, Strata hằng ngày (cấu hình cũ, chưa đổi) báo sẵn sàng ~05:15; proxy 8088 vẫn chạy |

**Bảo vệ máy (chạy suốt đêm):**
- `watchdog.py` đo mỗi 30 s, ghi `benchmarks/text/results/watchdog-20261208.csv`. Tự dừng Strata nếu GPU ≥ 85°C liên tục 90 s, RAM trống < 2 GB hoặc ổ C < 20 GB
  (ghi `benchmarks/text/results/watchdog-CANH-BAO.txt`). Không đổi xung, công suất hay quạt. Lúc bắt đầu (00:09): GPU 56°C, 107 W / giới hạn 180 W, quạt 50%.
- "GPU shared ~23,9 GB" trong watchdog **không phải tràn VRAM**: đó là RAM Strata khóa cho GPU (vùng expert ~21 GB + KV của `kv-resident`). VRAM 15,4/16 GB.
- Chốt chặn 06:50 (`deadline.sh`): **đã hủy** theo người dùng (00:12). Hàng đợi dự kiến tự xong ~06:25.
- `report_after.sh`: tạo `NGHIEM-THU-2026-12-08-tu-dong.md` khi xong.
- **Script tự dùng:** `theo-doi-may.bat` / `theo-doi-may.py` (thư mục Strata-v2): in mỗi 5 s nhiệt độ, công suất, xung, VRAM, quạt, lý do
  giảm xung của GPU, RAM trống, ổ C trống; ghi CSV vào `benchmarks/text/results/theo-doi-<ngày-giờ>.csv`. Mặc định chỉ cảnh báo; thêm `--bao-ve` để
  tự tắt Strata khi quá ngưỡng (GPU ≥ 85°C liên tục 3 lần đo, RAM < 2 GB, ổ C < 20 GB). Đổi ngưỡng: `--nong 80 --ram 4 --o-dia 30`.
  Không đo được nhiệt độ CPU (Windows không cho đọc nếu không có quyền admin hoặc phần mềm riêng).

File T*/S-*/P* và `text/unsloth_queue.out` **giữ nguyên tại chỗ** cho tới khi phân tích xong và chốt cấu hình hoàn thiện (người dùng 2026-12-07);
sau đó mới gom vào `thu-nghiem/` (script `thu-nghiem/scripts/archive_after.sh`, chạy tay). Mọi script của đêm nay đã chép vào `thu-nghiem/scripts/`.

## Large pages (chưa bật, 2026-12-07)

**Hiện trạng:** log Strata báo `large pages refused ... VirtualAlloc error 1314`. Tài khoản Windows chưa có quyền
"Lock pages in memory", nên Strata dùng trang 4 KB.

**Large pages là gì:** Windows chia RAM thành từng trang, mặc định 4 KB. Mỗi lần CPU đọc dữ liệu phải đổi địa chỉ ảo sang
địa chỉ thật. Bộ đệm TLB của CPU chỉ nhớ được ít phép đổi. Vùng expert của Mix-33G khoảng 18 GB, tức khoảng 4,5 triệu trang
4 KB, nên CPU hay phải dừng lại tra bảng. Large pages dùng trang 2 MB, cùng 18 GB chỉ còn khoảng 9.000 trang và CPU ít phải
tra hơn.

**Lợi ích:** chỉ ở phần CPU tự tính các expert không có trên GPU. Tài liệu Strata nói là tăng tốc "một chút". Chưa đo trên
máy này.

**Cái giá:**
- Phải cấp quyền "Lock pages in memory" cho tài khoản. Sau đó mọi chương trình chạy dưới tài khoản này đều có thể giữ chặt RAM.
- Khi máy chạy lâu, RAM bị phân mảnh, Windows có thể không cấp được trang lớn. Lúc đó Strata tự quay về trang 4 KB.
- Không hại phần cứng.

**Cách bật:** chạy `terminal\tools\windows\enable_large_pages.ps1` bằng PowerShell quyền admin, đăng xuất rồi đăng nhập lại.

**Cách gỡ:** `secpol.msc` → Local Policies → User Rights Assignment → "Lock pages in memory" → xóa tài khoản của bạn khỏi
danh sách → đăng xuất rồi đăng nhập lại.

**Nếu muốn thử:** bật, chạy 20 bài level 1 Medium với Mix-33G 32K và so với mốc khoảng 98–107 tok/s. Không thấy khác biệt
thì gỡ ra.

**Quyết định:** tạm thời chưa bật (người dùng, 2026-12-07). Nhắc lại sau khi có kết quả bài E (`--ple-io direct`).

## Kết quả đã đo (Mix-33G, 32K, 20 bài level 1 Medium, 2026-12-06/07)

| Tùy chọn | Tốc độ TB | RAM đã cam kết | Kết luận |
|---|---|---|---|
| Mặc định, profile trung tính | 98–107 tok/s | 35,3 GB | Giữ |
| Profile đã học (`--expert-profile-save`) | 97,9 tok/s | | Không hơn, bỏ |
| `STRATA_L3_PF=1` | 79,5 tok/s | | Chậm hơn khoảng 20%, bỏ |
| `--resident-experts` | khoảng 80 tok/s | 27,4 GB | Tiết kiệm 8 GB nhưng chậm hơn khoảng 18%, chỉ dùng khi thiếu RAM |
| E: `--ple-io direct` | 110 tok/s, 19/20 | RAM thật 19,9 GB (trước 31,4) | **Nên dùng**: giảm khoảng 11,5 GB RAM, không chậm hơn |
| F0: 256K như hằng ngày | 100,9 tok/s, 20/20 | | 4.687 slot expert |
| F1: 256K + `--kv-grow` | 107,2 tok/s, 19/20 | | **Nên dùng**: 6.123 slot, nhanh hơn khoảng 6% |
| G1: Loop 2 bước, level 2 | 72,9 tok/s, 13/20 | | Chậm hơn 28%, không đúng hơn (không Loop: 15/20), bỏ |

## Phát hiện từ log

- Ở 32K, bộ đệm expert trên GPU có 6.356 slot, tỉ lệ trúng 97–98%. Ở 256K (cấu hình hằng ngày) chỉ còn khoảng 4.700 slot
  vì KV chiếm VRAM từ đầu, tỉ lệ trúng có lúc chỉ 74%. → thử `--kv-grow` (bài F).
- Strata tự nạp bảng n-gram 10,7 GB vào RAM khi máy còn trống nhiều (`--ple-io ram` theo residency policy). → thử
  `--ple-io direct` (bài E).
- CPU: 9 luồng worker (6 P-core + 3 E-core), host ở core 0. Khi giải mã, gần như mọi expert đã có trên GPU nên CPU ít ảnh
  hưởng.
- sm_120: Strata tự bật 12 công tắc tăng tốc cho card Blackwell.

## Đã đo xong E/F/G (2026-12-07), xem bảng trên. Đang đo thêm

- H: Mix-33G + MTP của Unsloth (`Strata-data\mtp\qwen4-unsloth-rt`). Với Unsloth Q4, MTP tăng từ 100 lên 140 tok/s.

## Lịch đo cũ

- E: `--ple-io direct` (giảm khoảng 10 GB RAM?).
- F0/F1: 256K có và không có `--kv-grow`.
- G1/G2: Loop adapter 2 bước (`Qwen4-35B-A3B-Loop.safetensors`, 147 MB, từ strata-engine/Qwen4-35B-A3B-Strata) trên Mix-33G và
  Unsloth Q4, level 2. Loop "nghĩ mỗi token hai lần": chậm hơn nhưng có thể suy luận tốt hơn. Được làm cho trọng số gốc,
  với bản abliterated của Orca thì chưa ai kiểm chứng. MTP tắt khi bật Loop.

## Chưa thử, cân nhắc sau

- `STRATA_ADAPT_OVERLAP=1`: trên card khác từ −21% đến +8%, RTX 5070 Windows −2,6%. Ít hứa hẹn.
- `--prefill auto` (khối đọc prompt tối đa 8192 thay vì 4096): có thể nạp tài liệu dài nhanh hơn.
- `--suffix-draft N`: đoán trước token từ đoạn lặp trong context, có ích khi sửa code (model chép lại nhiều).

## Việc cần làm (cập nhật 2026-12-07)

- [x] MTP cho Mix-33G: H1 (MTP Unsloth) 149,6 tok/s, đoán trúng 78,8%; H2 (MTP tách lại từ Mix-33G bằng `qwen4_mtp_rt.py`) 149,4 tok/s, 76,9%.
  Lớp MTP của Orca giống bản gốc (cosine 0,998-0,999), chỉ nén Q5_K.
- [x] H3: MTP Unsloth giữ Q8: 146,3 tok/s, 19/20, đoán trúng 78,4% -> không hơn IQ4_NL, chọn IQ4_NL.
- [x] I: `--spec 3 --spec-min-p 0.5` 157,6 tok/s (spec 4: 153,1; spec 5: 149,0; spec 2: 149,6).
- [x] J: 256K + `--kv-grow` + `--ple-io direct` + MTP Unsloth + `--spec 3`: 156,8 tok/s, 20/20 (cấu hình cũ 100,9).
- [x] Theo dõi độ chính xác khi bật MTP: các lần sau 20/20, 20/20, 19/20 -> MTP không làm giảm độ chính xác.
- [x] L: đọc tài liệu dài thật (`benchmarks/text/longdoc_test.py`), 32K-200K đều 5/5.
- [x] M1: tập từ vựng Việt-Anh cho MTP (`Strata-data/mtp/vocab/draft_vocab_vi_en.bin`, 44.481 token, bỏ sót 0,20%):
  173,0 tok/s, 20/20 (J 156,8). Nén 4-bit đầu ra hoặc toàn bộ MTP, `--spec 4`: không hơn.
- [x] L: `--prefill 8192` nạp nhanh hơn khoảng 10% (200K: 2.649 so với 2.435 tok/s), 40/40 ghi chú, câu hỏi thứ 2 chờ 0,4 s.
- [x] N1: mức low: 17/20 (high 20/20), chat nhanh gấp khoảng 2 lần -> proxy mặc định high.
- [x] FINAL (J + tập từ vựng + prefill 8192): 19/20, 171,4 tok/s. P2 proxy: chạy tốt. O2 (512K, int8, tài liệu 407.800 token): 5/5, chờ 175 s, sinh 107,8 tok/s.
- [x] O3a `--kv k8v4`: 5/5, chờ 197 s (chậm hơn 12%), sinh 110,8 tok/s -> không dùng.
  O3b `--kv-resident 65536` (KV int8 nằm trong RAM, VRAM giữ 64K ô): 5/5, chờ 183 s, sinh **128,6 tok/s** (+19%), expert sẵn trên GPU 92,7-96,5%;
  chat ngắn 125-177 tok/s như FINAL -> CHỌN. (Tên tham số đúng là `--kv-resident N`, không có `--kv-streaming`.)
- [ ] Mỗi khi Strata ra bản mới: chạy lại level 1 + phong cách để kiểm tra tốc độ (không nâng cấp phần cứng, người dùng 2026-12-07).
- [x] Sau khi test xong: kiểm tra dsh dùng Strata local (provider `strata-local` trong `~/.dsh/profiles/web/cordis.patch.yml`,
  sao lưu `cordis.patch.yml.bak-20261207`, biến `STRATA_API_KEY=local`): 1 việc đọc file, 1 việc chạy lệnh, 1 việc tìm web;
  đo thời gian chờ lượt đầu (system prompt + tools) và lượt sau. Nếu tìm web của dsh không chạy với model local -> gắn MCP
  DuckDuckGo vào Strata. Hỏi người dùng có đặt Strata làm model mặc định của dsh không.
  2026-12-07: không tìm thấy chương trình dsh trên máy (PATH, npm/pnpm, không có WSL). Đã kiểm tra API dsh dùng
  (OpenAI chat + tools qua cổng 8088): gọi read_file đúng, lượt đầu 1,3 s, lượt sau 0,9 s.
  ĐÃ CHẠY THẬT trong dsh (D:\deepseek-harness, `dsh --profile headless --patch <file chọn strata-local>`): đọc file 8 s,
  chạy lệnh PowerShell 15 s, tìm web (tool web của dsh) 32 s, đều đúng. Không cần MCP DuckDuckGo cho dsh.
  Chạy từ thư mục khác cần `TSX_TSCONFIG_PATH=D:/deepseek-harness/tsconfig.json`. Model mặc định của dsh web: ĐÃ ĐỔI sang strata-local (người dùng 2026-12-07; FPT để sau). Sao lưu: cordis.patch.yml.bak-20261207-truoc-doi-mac-dinh.
- [ ] Web search cho trang chat Strata (MCP DuckDuckGo): người dùng TẠM THỜI CHƯA ĐỒNG Ý (2026-12-07), không làm cho tới khi được bảo.
- [x] Proxy tự chọn mức nghĩ (`auto_thinking_proxy.py`) đã triển khai. Sửa lỗi 2026-12-07: app không gửi mức nghĩ (None) bị coi là "none" nên proxy bỏ qua.
  Còn nhỏ: từ khóa 'loi' (lỗi) cũng khớp "trả lời" -> câu ngắn có "trả lời" thành high (mặc định là high nên không hại).
- [x] K: xhigh 16/20 không hơn high 17/20 -> giữ high. Cho nghĩ tới 65K token giúp hơn (mốc cũ giới hạn 30K: 15/20).
- [x] Chuyển Chrome, VS Code, Edge, WebView2, Telegram, Discord, VMware... sang GPU Intel (`gpu-uu-tien-igpu.ps1`, `-Undo` để trả lại).
  Cần mở lại các app; VS Code mở lại sau khi test xong.
- [x] O: max-context 512K, tài liệu 400K token (xem O2/O3).
- [x] ĐÃ TRIỂN KHAI 2026-12-07 14:00: `strata-qwen4.json` = O3b (512K, MTP + tập từ vựng, prefill 8192, `--kv-resident 65536`), cổng 8087;
  `run-qwen4.bat` chạy proxy cổng 8088 + Strata cổng 8087. Sao lưu: `*.bak-20261207`.
- [x] Dọn file thử nghiệm (SC117 Q8, Unsloth Q5, Unsloth Q4 + pack): đã xóa 2026-12-07 23:00, giải phóng 220 GB. Còn `sc117-abl-iq3_xxs` (71 GB + pack 1,5 GB) chưa được hỏi.
  (Large pages: người dùng quyết định bỏ, 2026-12-07.)
- [ ] Áp dụng R1 (`--kv-resident 20480`) vào cấu hình hằng ngày: chờ người dùng duyệt.
- [ ] Sau đêm 2026-12-07: đọc kết quả temperature L2 + các thiết lập, chốt cấu hình, cập nhật bảng ở đầu file.
- [ ] Tùy chọn: mở rộng tập từ vựng MTP với chữ Trung/Nga/Nhật hay gặp (cho phân tích mã độc); tạo lại tập từ hội thoại thật.
- [ ] Tùy chọn: script kiểm tra nhanh (~15 phút) cho mỗi bản Strata mới.
- [ ] RAM: 4 thanh DDR4-3200 CL22 (JEDEC, không có XMP) đang chạy 2933 trên MSI B760M GAMING PLUS WIFI DDR4.
  Có thể chỉnh tay DRAM Frequency = 3200 trong BIOS (vẫn trong thông số của thanh RAM). Lợi nhỏ, người dùng tự quyết.

## 2026-12-09 tối: prefill lab, KPI + CPST, subagent

- **Prefill lab** (benchmarks/text/results/prefill-lab): kv-resident 40K/64K, STRATA_GDN_CHUNKED=2, STRATA_EMB_REUSE_ACCOUNT=1, --prefill 16384 đều KHÔNG nhanh hơn (gdn/emb chậm hơn) → giữ nguyên. Prefill bị giới hạn bởi sức tính GPU. Nền: 32K 8,3 s · 128K 35,8 s · 256K 84,3 s · 400K 153 s · 448K 170 s; sinh 153 → 135 tok/s.
- **KPI + CPST** (benchmarks/text/results/kpi-20261209/REPORT.md, script thu-nghiem/scripts/kpi_bench.py + kpi_queue.sh): 0 lỗi / 189 yêu cầu, uptime 100%, khởi động lại 17 s, rảnh 84 W ổ cắm, khi chạy ~200 W (GPU+CPU). CPST biên (điện 3.500 VND/kWh) TB 10 VND / tác vụ thành công; quy đổi ~0,075 USD / 1M token ra.
- **2 slot + --batch-mtp** (thử, chưa áp dụng): tổng tok/s +17% (c=2), +35% (c=4) nhưng mỗi luồng còn ~67 tok/s, mỗi slot 512K giữ 5,16 GB RAM ghim, Strata cảnh báo thiếu RAM, lấy 2 GB VRAM của expert cache.
- **Subagent** (benchmarks/text/results/sub-xenke, sub2_xenke.py): 80 lượt nối tiếp, 0 lần mất cache (bộ lưu hội thoại giữ được agent chính 37K + 3 subagent). Prefill chiếm ~25–30% thời gian (2 subagent), ~33% nếu không tính lần đọc đầu 37K của agent chính.
