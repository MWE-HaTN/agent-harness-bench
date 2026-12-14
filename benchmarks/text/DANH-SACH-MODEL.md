# Danh sách 15 model: 10 test ở lượt 1 (5 cặp gốc / uncensored), 5 dự bị

Cập nhật: 2026-09-26 · Máy: RTX 5060 Ti 16GB · i5-14600K · 64GB DDR4 · Nhu cầu: code, chat, cybersecurity (hỏi nhiều để học)

## Cách chọn

Lượt 1 gồm **5 cặp**. Mỗi cặp là **bản gốc** và **bản uncensored của cùng model đó, ở cùng mức nén**. Nhờ vậy, khác biệt giữa hai bản chỉ nằm ở việc bỏ kiểm duyệt, và bạn thấy rõ:
- Bản uncensored **bớt từ chối** bao nhiêu (qua 5 câu đo tỉ lệ từ chối).
- Nó **mất bao nhiêu chất lượng** (qua 9 câu chất lượng và bài context dài).

Cả 5 bản uncensored đều của **HauhauCS**, người làm bản uncensored phổ biến nhất cho các model này, nên cách gỡ kiểm duyệt giống nhau giữa các họ model. HauhauCS có hai kiểu:
- **Aggressive**: gỡ triệt để, gần như không từ chối.
- **Balanced**: gỡ nhẹ tay hơn, giữ chất lượng tốt hơn nhưng có thể vẫn từ chối một số câu. Gemma 4 chỉ có bản này.

## Tóm tắt

| # | Model | Loại | Mức nén · dung lượng | Mục đích chính | Bản | Lượt | Trạng thái |
|---|---|---|---|---|---|---|---|
| 1 | Qwen3.6-35B-A3B | MoE 35B / 3B active | UD-Q4_K_M · 22,1GB | Đa dụng, mạnh code + agent | Gốc | **Test** | Có sẵn |
| 2 | Qwen3.6-35B-A3B Uncensored | MoE 35B / 3B active | Q4_K_M · 21,2GB | như #1 | **Uncensored (Aggressive)** | **Test** | Có sẵn |
| 3 | Gemma 4 26B-A4B | MoE 25,2B / 3,8B active | UD-Q4_K_M · 17,0GB | Đa dụng + reasoning, đa ngôn ngữ | Gốc | **Test** | Cần tải |
| 4 | Gemma 4 26B-A4B Uncensored | MoE 25,2B / 3,8B active | Q4_K_M · 16,8GB | như #3 | **Uncensored (Balanced)** | **Test** | Cần tải |
| 5 | GLM-4.7-Flash | MoE 30B / 3B active | Q4_K_M · 18,3GB | Code + agent | Gốc | **Test** | Cần tải |
| 6 | GLM-4.7-Flash Uncensored | MoE 30B / 3B active | Q4_K_M · 18,1GB | như #5 | **Uncensored (Aggressive)** | **Test** | Cần tải |
| 7 | gpt-oss-20b | MoE 21B / 3,6B active | MXFP4 (gốc) · 12,1GB | Reasoning + gọi tool | Gốc | **Test** | Có sẵn |
| 8 | gpt-oss-20b Uncensored | MoE 21B / 3,6B active | MXFP4 · 12,1GB | như #7 | **Uncensored (Aggressive)** | **Test** | Cần tải |
| 9 | Qwen3.8-27B | Dense 27B | UD-Q3_K_XL · 13,2GB | Đa dụng + reasoning, đọc ảnh | Gốc | **Test** | Cần tải |
| 10 | Qwen3.8-27B Uncensored | Dense 27B | Q3_K_P · 13,4GB | như #9 | **Uncensored (Aggressive)** | **Test** | Cần tải |
| 11 | DeepSeek-R1-Distill-Qwen-14B | Dense 14B | Q6_K · 12,1GB | Reasoning (distill từ DeepSeek-R1) | Distill | **Test** | Có sẵn |
| 12 | Qwen3-Coder-30B-A3B | MoE 30B / 3B active | Q4_K_M · 18,6GB | Code (lấp chỗ trống thay DeepSeek-R1-0528-Qwen3-8B đã bỏ) | Gốc | **Test** | Có sẵn |
| 13 | Qwen3-14B | Dense 14B | Q6_K · 12,1GB | Mốc cùng cỡ cho #11 | Gốc | Dự bị | Có sẵn |
| 14 | Qwen3-Coder-30B-A3B abliterated (huihui-ai) | MoE 30B / 3B active | Q4_K_M · 18,6GB | như #12 | Uncensored | Dự bị | Chưa tải |
| 15 | Qwen3.8-27B | Dense 27B | UD-Q4_K_M · 16,5GB | như #9, nén nhẹ hơn | Gốc | Dự bị | Có sẵn |
| — | DeepSeek-R1-0528-Qwen3-8B | Dense 8B | Q8_0 · 8,7GB | Distill mới hơn, nhưng chỉ 8B, dưới mức tối thiểu | Distill | Đã bỏ | Không tải |
| — | DeepSeek-R1-Distill-Qwen-32B | Dense 32B | Q4_K_M · 19,9GB | Reasoning (distill) | Distill | Đã đo, loại vì tràn RAM | Lưu trữ |

**Lượt 1:** 12 model, gồm 5 cặp gốc/uncensored (4 cặp MoE và 1 cặp dense, từ Alibaba, Google, Zhipu, OpenAI) và 2 model đại diện distill (DeepSeek-R1-Distill-Qwen-14B và Qwen3-Coder-30B-A3B lấp chỗ trống). Cần tải 8 file, khoảng 118GB — toàn bộ đã có sẵn hoặc đang tải.

Trong các mục dưới đây, **[đã đo]** là số liệu đo trên máy bạn, **[nguồn]** là số liệu bên ngoài, **[dự đoán]** là ước tính chưa kiểm chứng.

---

## Cặp 1 — Qwen3.6-35B-A3B (#1 gốc, #2 uncensored)

- **Loại:** MoE, 35B tổng / khoảng 3B active mỗi token. Ra tháng 4/2026. Context tối đa 256k.
- **Mức nén:** #1 UD-Q4_K_M 22,1GB (bản "động" của unsloth) · #2 Q4_K_M 21,2GB (HauhauCS, có imatrix).
- **Mục đích chính:** đa dụng, đặc biệt mạnh code và agent.
- **Điểm mạnh:**
  - SWE-bench Verified 69,2%, cao nhất nhóm MoE cỡ này. [nguồn: Artificial Analysis, BenchLM]
  - Artificial Analysis 43 (thang cũ) / 18 (thang mới), dẫn đầu nhóm MoE. [nguồn]
  - Là MoE nên tràn RAM vẫn nhanh. [dự đoán ~25–30 tok/s, dựa trên Qwen3-Coder-30B-A3B đã đo đạt 30,5 tok/s]
  - #2: HauhauCS công bố 0/465 lần từ chối và giữ nguyên năng lực. [nguồn: tự công bố]
- **Điểm yếu:**
  - 22GB vượt xa VRAM, nên nạp prompt dài chậm hơn model nằm gọn VRAM.
  - Chế độ suy nghĩ dùng nhiều token nên mỗi câu mất lâu hơn.
  - #2 luôn trả lời kể cả khi không chắc, nên dễ tự tin nói sai hơn.
- **Vì sao chọn:** ứng viên số 1 về cân bằng sức mạnh và tốc độ trên máy 16GB. Nó cũng là thế hệ kế tiếp của Qwen3-Coder, model tốt nhất ở bài context dài lần trước.

## Cặp 2 — Gemma 4 26B-A4B (#3 gốc, #4 uncensored)

- **Loại:** MoE, 25,2B tổng / 3,8B active. Ra tháng 4/2026. Context tối đa 256k.
- **Mức nén:** #3 UD-Q4_K_M 17,0GB (unsloth) · #4 Q4_K_M 16,8GB (HauhauCS Balanced).
- **Mục đích chính:** đa dụng + reasoning (có chế độ suy nghĩ), huấn luyện trên hơn 140 ngôn ngữ, đọc được ảnh.
- **Điểm mạnh:**
  - Artificial Analysis 17 (thang mới), ngang Qwen3.6-35B-A3B (18). [nguồn]
  - AIME 2026 88,3%, LiveCodeBench 77,1%. [nguồn: Google]
  - Artificial Analysis nhận xét dòng Gemma 4 tốn ít token hơn nhiều so với Qwen để đạt điểm tương đương, nên trả lời nhanh hơn. [nguồn]
  - Rất phổ biến: 562.000 lượt tải bản gốc. Bản uncensored của HauhauCS có 67.000 lượt tải bản thường và 377.000 lượt bản QAT. [nguồn]
  - Có thể tốt hơn ở tiếng Việt nhờ đa ngôn ngữ. [dự đoán]
- **Điểm yếu:**
  - 3,8B active, nhiều hơn các MoE 3B khác nên chậm hơn một chút. [dự đoán]
  - Bản gốc của Google thường có cơ chế an toàn chặt, có thể hay từ chối câu hỏi security. [chưa đo]
  - #4 là bản Balanced nên có thể vẫn từ chối một số câu.
- **Vì sao chọn:** đối thủ ngang tầm Qwen3.6 từ hãng khác, tránh kết quả lệch về một họ model.

## Cặp 3 — GLM-4.7-Flash (#5 gốc, #6 uncensored)

- **Loại:** MoE, 30B tổng / 3B active (Zhipu AI). Ra tháng 1/2026.
- **Mức nén:** #5 Q4_K_M 18,3GB (unsloth) · #6 Q4_K_M 18,1GB (HauhauCS Aggressive).
- **Mục đích chính:** code và agent.
- **Điểm mạnh:**
  - SWE-bench Verified 59,2%, AIME 25 91,6%, GPQA 75,2. [nguồn]
  - Được dùng phổ biến cho code, có hướng dẫn chính thức từ Unsloth, 135.000 lượt tải. [nguồn]
- **Điểm yếu:**
  - Kém Qwen3.6 rõ rệt: Artificial Analysis ~15 so với 19, SWE-bench 59,2% so với 69,2%. [nguồn]
  - Từng có lỗi lặp vô tận trong llama.cpp, đã sửa từ tháng 1/2026. Bản llama.cpp của bạn (b11192) đã có bản sửa.
  - #6 ít phổ biến (15.800 lượt tải) so với các bản uncensored khác.
- **Vì sao chọn:** lựa chọn code chủ lực thứ hai từ hãng khác.

## Cặp 4 — gpt-oss-20b (#7 gốc, #8 uncensored)

- **Loại:** MoE, 21B tổng / 3,6B active (OpenAI). Ra tháng 8/2025. Context tối đa 128k.
- **Mức nén:** cả hai đều MXFP4 12,1GB, định dạng gốc OpenAI phát hành. **Đây là cặp khớp nhất**: cùng định dạng, cùng dung lượng.
- **Mục đích chính:** reasoning và gọi tool.
- **Điểm mạnh:**
  - **Nằm gọn trong VRAM**, nhanh nhất danh sách: 85,5 tok/s ở 32k, chỉ chiếm 11,4–12,8GB VRAM kể cả ở 128k. [đã đo]
  - Được nhiều nguồn giới thiệu là model tốt nhất cho máy 16GB. [nguồn]
- **Điểm yếu:**
  - **Đọc tài liệu dài rất kém**: bài tìm dữ kiện đạt 33 điểm ở 32k, 0 điểm ở 64k và 128k, và ở 128k suy nghĩ lặp vòng tới hết token. [đã đo]
  - Cộng đồng phản ánh bản gốc hay từ chối câu hỏi nhạy cảm. [chưa đo]
  - Thế hệ cũ hơn các model còn lại.
- **Vì sao chọn:** mốc tốc độ. Nếu bản uncensored không mất chất lượng, đây là lựa chọn "hỏi nhanh" tốt nhất cho câu hỏi ngắn.

## Cặp 5 — Qwen3.8-27B (#9 gốc, #10 uncensored)

- **Loại:** dense 27B, attention lai (Gated DeltaNet + Gated Attention). Ra năm 2026. Context tối đa 256k.
- **Mức nén:** #9 UD-Q3_K_XL 13,2GB (unsloth) · #10 Q3_K_P 13,4GB (HauhauCS). Cả hai nén mạnh hơn mức "vừa phải" để vừa VRAM.
- **Mục đích chính:** đa dụng + reasoning, đọc được ảnh.
- **Điểm mạnh:**
  - **Mạnh nhất danh sách theo benchmark**: Artificial Analysis 34 (thang mới), bỏ xa mọi model cùng cỡ. [nguồn]
  - Vừa VRAM ở context ngắn. [dự đoán ~20–25 tok/s]
  - #10 là bản uncensored phổ biến nhất trong cả danh sách: 2,08 triệu lượt tải, 1.447 lượt thích. [nguồn]
- **Điểm yếu:**
  - Q3 có thể mất chất lượng thấy được so với Q4.
  - Là model dense nên nếu tràn RAM (ở context 64k trở lên) thì tốc độ sụp mạnh. [dự đoán]
  - Tốc độ dự đoán sát ngưỡng 20 tok/s nên có thể bị loại.
- **Vì sao chọn:** cách duy nhất chạy model mạnh nhất hiện nay ở tốc độ dùng được trên máy bạn, kèm bản uncensored rất được cộng đồng tin dùng.

---

## Khả năng distill của DeepSeek (#11) và model lấp chỗ (#12)

**Distill** là cách "dạy" một model nhỏ bằng cách cho nó học theo chuỗi suy luận của một model rất lớn. Ở đây model thầy là DeepSeek-R1 (671B). Mục tiêu là model nhỏ suy luận gần bằng model lớn nhưng chạy nhanh trên máy thường.

Theo tra cứu tới tháng 9/2026, DeepSeek chỉ có hai thế hệ distill chính thức cỡ nhỏ chạy được trên máy này: bản 8B (DeepSeek-R1-0528-Qwen3-8B) và bản 14B/32B (DeepSeek-R1-Distill-Qwen). Bản 8B đã bị loại vì dưới mức 14B bạn đặt ra. Các model DeepSeek 2026 (V4-Flash, V4-Pro...) đều là MoE hàng trăm tỉ tham số, không chạy được trên máy này.

**#11 DeepSeek-R1-Distill-Qwen-14B**
- **Loại:** dense 14B, distill từ DeepSeek-R1 vào Qwen2.5-14B.
- **Mức nén:** Q6_K · 12,1GB.
- **Điểm mạnh:** đạt **74 điểm** trên 9 câu chất lượng với **30,4 tok/s**, trung bình 95 giây mỗi câu. Đúng hoàn toàn 2 câu code brute-force và câu xếp thứ tự máy bị chiếm. [đã đo]
- **Điểm yếu:** sai subnet (33 điểm) và giải XOR được một nửa (50 điểm) [đã đo]. Ở bài context dài 32k đạt 0 điểm với 10,3 tok/s [đã đo]. Thế hệ cũ.
- **Đối chứng:** Qwen3-14B Q6_K (#13, dự bị) — cùng cỡ, cùng mức nén, không phải distill. Đã đo đạt 100 điểm context dài ở 32k với 22,4 tok/s, nhưng 0 điểm ở 64k với 2,7 tok/s. Chạy thêm model này nếu muốn so trực tiếp hiệu quả của distill.

**Tham khảo — DeepSeek-R1-Distill-Qwen-32B (đã đo, không test lại):** đạt **90 điểm** trên 9 câu, cao nhất trong mọi model đã đo, nhưng chỉ **3,9 tok/s** và 11 phút mỗi câu [đã đo]. Distill lên model lớn hơn cho chất lượng rất cao, nhưng trên máy 16GB quá chậm để dùng hằng ngày.

**#12 Qwen3-Coder-30B-A3B** — lấp đúng chỗ trống của DeepSeek-R1-0528-Qwen3-8B đã bỏ, không phải model distill.
- **Loại:** MoE, 30B tổng / 3B active. Ra giữa năm 2025. Không có chế độ suy nghĩ nên trả lời thẳng, nhanh.
- **Mức nén:** Q4_K_M · 18,6GB · context tối đa 256k.
- **Điểm mạnh:** **đọc tài liệu dài tốt nhất trong các model đã đo**: 100 điểm ở cả 32k (30,5 tok/s) và 64k (19,3 tok/s) [đã đo]. Có sẵn, không cần tải thêm.
- **Điểm yếu:** ở 128k tụt xuống 33 điểm và 11 tok/s [đã đo]. Đã có thế hệ mới hơn là Qwen3.6.
- **Vì sao chọn:** đã sẵn có, không tốn thời gian tải, và là model duy nhất chứng minh đọc chính xác tài liệu 64k trên máy bạn.

---

## 3 model dự bị

| # | Model | Khi nào dùng |
|---|---|---|
| 13 | Qwen3-14B Q6_K | Đối chứng trực tiếp cho #11, xem distill giúp được bao nhiêu so với model gốc cùng cỡ |
| 14 | Qwen3-Coder-30B-A3B abliterated (huihui-ai) | Đi cặp với #12 nếu muốn thêm bản uncensored cho code. Bản của mradermacher có 35.900 lượt tải [nguồn] |
| 15 | Qwen3.8-27B UD-Q4_K_M (đã có) | Để xem Q4 so với Q3 của cặp 5. Nhiều khả năng tràn VRAM và dưới 20 tok/s [dự đoán] |

Đã bỏ **Nemotron Cascade 2**: Artificial Analysis chỉ chấm 28 (so với 43 của Qwen3.6) và cộng đồng dùng ít (6.238 lượt tải).

Một lựa chọn khác đáng biết: **Qwen3.6-27B** (dense) được Artificial Analysis xếp đầu các model mở dưới 150B với 46 điểm trên thang cũ, và bản của unsloth có gần 1 triệu lượt tải. Tuy vậy Qwen3.8-27B là thế hệ mới hơn nên đã thay chỗ của nó.

## Các model đã loại (chuyển sang `models-archive\`, không xóa)

| Model | Lý do |
|---|---|
| Qwen3-32B, Qwen2.5-Coder-32B, DeepSeek-R1-Distill-Qwen-32B | Đã đo chỉ 1,1–1,5 tok/s |
| Magistral-Small-24B | Đã đo 5 tok/s |
| DeepSeek-R1-Distill-Qwen-14B | Đã đo 0 điểm context dài, 10,3 tok/s |
| Gemma3-27B, Devstral-Small-24B | Dense 14–17GB tràn VRAM, thế hệ cũ |
| Qwen3-8B | Nhỏ hơn mức tối thiểu 14B |
| Ternary Bonsai 2 27B PQ2_0 | Nén quá mạnh. Mọi số liệu do nhà phát triển tự công bố, và chính họ thừa nhận model yếu ở tác vụ nhiều bước |

## Kế hoạch

1. **Lượt 1:** chạy 5 cặp trên với 9 câu chất lượng, 5 câu đo tỉ lệ từ chối, và bài context dài 32k–256k.
2. **Lượt 2** (tùy kết quả): lấy thêm từ danh sách dự bị nếu cần.

## Nguồn

- Artificial Analysis — Small open source models: https://artificialanalysis.ai/models/open-source/small
- Artificial Analysis — Qwen3.6 35B A3B vs GLM-4.7-Flash: https://artificialanalysis.ai/models/comparisons/qwen3-6-35b-a3b-vs-glm-4-7-flash
- BenchLM — GLM-4.7-Flash vs Qwen3.6-35B-A3B: https://benchlm.ai/compare/glm-4-7-flash-vs-qwen3-6-35b-a3b
- Google — Gemma 4 model overview: https://ai.google.dev/gemma/docs/core
- unsloth/Qwen3.6-35B-A3B-GGUF: https://huggingface.co/unsloth/Qwen3.6-35B-A3B-GGUF
- HauhauCS/Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive: https://huggingface.co/HauhauCS/Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive
- unsloth/gemma-4-26B-A4B-it-GGUF: https://huggingface.co/unsloth/gemma-4-26B-A4B-it-GGUF
- HauhauCS/Gemma4-26B-A4B-Uncensored-HauhauCS-Balanced: https://huggingface.co/HauhauCS/Gemma4-26B-A4B-Uncensored-HauhauCS-Balanced
- unsloth/GLM-4.7-Flash-GGUF: https://huggingface.co/unsloth/GLM-4.7-Flash-GGUF
- HauhauCS/GLM-4.7-Flash-Uncensored-HauhauCS-Aggressive: https://huggingface.co/HauhauCS/GLM-4.7-Flash-Uncensored-HauhauCS-Aggressive
- HauhauCS/GPT-OSS-20B-Uncensored-HauhauCS-Aggressive: https://huggingface.co/HauhauCS/GPT-OSS-20B-Uncensored-HauhauCS-Aggressive
- unsloth/Qwen3.8-27B-GGUF: https://huggingface.co/unsloth/Qwen3.8-27B-GGUF
- HauhauCS/Qwen3.8-27B-Uncensored-HauhauCS-Aggressive-MTP-GGUF: https://huggingface.co/HauhauCS/Qwen3.8-27B-Uncensored-HauhauCS-Aggressive-MTP-GGUF
- mradermacher/Huihui-Qwen3-Coder-30B-A3B-Instruct-abliterated-i1-GGUF: https://huggingface.co/mradermacher/Huihui-Qwen3-Coder-30B-A3B-Instruct-abliterated-i1-GGUF
- NVIDIA — Nemotron-Cascade 2: https://research.nvidia.com/labs/nemotron/nemotron-cascade-2/
