# Cấu hình: Strata + MTP + proxy + Basalt + dsh/harness

Đây là cấu hình đang chạy hằng ngày trên máy gốc, kèm lý do và số đo cho từng tham số. Phần lớn số đo lấy từ
[results/published/GHI-CHU-TOI-UU.md](../results/published/GHI-CHU-TOI-UU.md), sổ ghi chép tinh chỉnh từ 05/12 đến 12/12/2026.

**Máy gốc:**
- RTX 5060 Ti 16 GB
- i5-14600K (14 nhân)
- 64 GB DDR4-2933
- Windows 11

Máy khác (VRAM/RAM khác) phải đo lại các tham số đánh dấu ⚙.

## 1. Sơ đồ chạy

```
 ứng dụng chat / dsh web (3080) / bộ test
              │  http://127.0.0.1:8088   (OpenAI-compatible)
              ▼
   proxy auto_thinking_proxy(.py|_v2.py)   tự chọn mức nghĩ · chặn chữ CJK lạc · nhắc ngôn ngữ · cứu trả lời rỗng
              │  http://127.0.0.1:8087
              ▼
   Strata server (terminal/serve/server.py --engine strata --config strata-qwen4.json)
              │
              ▼
   strata.exe: Qwen4-35B-A3B abliterated (Orca), Mix-33G · MTP · 512K YaRN 2 · KV int8
```

Nhánh Basalt dùng khi so sánh: proxy v2 `--basalt-script-filter` ở cổng 8091, chuyển tới Basalt ở cổng 8080.

**Bật hằng ngày trên Windows** bằng [launcher mẫu](../configs/run-strata-mau.bat). Đặt `STRATA_API_KEY` trong môi trường Windows trước khi mở launcher. dsh Web và Strata dùng cùng khóa. Proxy chuyển tiếp thông tin xác thực của từng yêu cầu. Các ứng dụng khác gọi API model cũng cần gửi khóa.

Đặt `DSH_DIR` thành thư mục mã dsh nếu muốn launcher mẫu mở giao diện. Xem [cấu hình profile web](../harness/README.md#cài-đặt-trên-máy-chủ-web). Chế độ `host` chạy trực tiếp trên máy chủ, chỉ cần Node.js và môi trường Python đã cài thư viện.

## 2. Model và các file cần có

| File | Vai trò | Ghi chú |
|---|---|---|
| Strata 0.2.32, engine 0.1.81 (`engine-q4-0181/strata.exe`, từ gói `strata-q4-lite-0.1.81-windows-x86_64-cuda-cuda13`) | engine | Nâng cấp 16/12/2026 từ 0.2.29/0.1.77. Chạy lại 20 đề: 19/20, thời gian ×1,03 (KTC 95% 0,81–1,27), token ×1,02 so với bản cũ — không thấy kém đi. Trước đó: 0.1.77 đọc prompt nhanh hơn 0.1.74 khoảng 25–34% |
| Pack `qwen4_orca_abl/` (tokenizer, index, `expert-profile.bin`) | mô tả model cho Strata | dựng bằng công cụ của Strata từ GGUF Orca |
| `qwen4-orca-abl-trunk40.gguf` | trọng số native (`--native`, `--native-dense-gguf`) | |
| `Qwen4-35B-A3B-abliterated-Mix-33G.gguf` | bảng PLE (`--ple-gguf`) | đọc thẳng từ đĩa (`--ple-io direct`) |
| MTP `qwen4-unsloth-rt-1207/` (~500 MB) | lớp đoán trước (draft) | xem mục 4 |
| `draft_vocab_vi_en.bin` (có trong kit) | tập token MTP được phép đoán | xem mục 4 |

Bản abliterated (đã gỡ phần từ chối) được chọn vì người dùng làm phân tích mã độc và pentest. Abliterate không làm MTP đoán kém đi: tỉ lệ trúng của bản gốc là 78,2%, bản Mix-33G abliterated là 78,8%.

## 3. Strata: [configs/strata-qwen4.json](../configs/strata-qwen4.json)

Thay `<BENCH_ROOT>` bằng thư mục của bạn.

| Tham số | Giá trị | Lý do và số đo |
|---|---|---|
| `--expert-cache` | `auto` | Strata tự chia slot expert giữa GPU và RAM theo VRAM còn trống ⚙ |
| `--prefill` | `8192` | Đọc prompt nhanh hơn ~10% (200K token: 2.649 so với 2.435 tok/s) |
| `--max-context` | `524288` | 512K |
| `--rope-scaling yarn --rope-scale 2` | | Model chỉ được huấn luyện tới 256K token. Khi YaRN 2, tài liệu 448K tìm được 5/5 chi tiết, so với 3/5 khi không có. Suy luận L2 giữ nguyên (32/40 ở cả hai). Không đẩy lên 1M vì YaRN 4 áp cho mọi câu và chưa đo ở ngữ cảnh ngắn |
| `--kv` | `int8` | KV cache chỉ còn một nửa. Thử `k8v4` chậm hơn 12%, nên không dùng |
| `--kv-resident` | `20480` ⚙ | Phần KV giữ trên GPU, phần còn lại nằm trong RAM. Giảm từ 65536 xuống 20480 thì thêm được ~270 slot expert trên GPU: chat nhanh hơn ~12%, suy luận ~5%. Tài liệu 128K/200K/400K vẫn 5/5 |
| `--vram-reserve-mib` | `512` ⚙ | Đừng hạ thấp hơn: dễ tràn sang bộ nhớ GPU chia sẻ của Windows và chậm đi nhiều lần |
| `--conversation-cache-mib` | `8192` | Lưu hội thoại trong RAM (~330K token, ~25 KB/token). Câu hỏi tiếp trên hội thoại 65K chỉ chờ 0,3 s |
| `--ple-io` | `direct` | Bảng PLE đọc thẳng từ đĩa: RAM thật giảm từ 31,4 xuống 19,9 GB mà không chậm hơn |
| `--mtp`, `--spec 3`, `--spec-min-p 0.5`, `--mtp-draft-vocab` | | Xem mục 4 |
| `reasoning_effort` | `high` | Mức mặc định khi app không gửi. Proxy chọn lại theo từng câu |
| `sampling` | T `0.8`, top_p `0.95`, top_k `20` | Chỉ có tác dụng khi app **không** gửi temperature. Quét T: 0.8 = 18/20 là cao nhất ở lần đo đầu. Các lần quét sau cho thấy chênh lệch nằm trong mức nhiễu (xem results mục 8). Không dùng `min_p`, không giới hạn độ dài suy nghĩ |
| `api_monitor` | `true` | Trang theo dõi của server |

**Đã thử, không có lợi:**
- `--batch`: chậm hơn 10–25% mỗi yêu cầu trên card 16 GB.
- `--spec 4`/`5`, lookup-chain, suffix/coupled draft.
- Expert profile tự học (`--expert-profile-save`).
- MTP Q8, MTP tách từ Orca, nén MTP 4-bit.
- `--kv k8v4`.

**Lưu ý phần cứng:**
- Kiểm tra `GPU Adapter Memory → Shared Usage` (Performance Monitor). Mức này phải dưới ~1 GB. Nếu cao hơn là model đã tràn sang RAM qua PCIe, và tốc độ có thể giảm từ ~43 xuống ~5 tok/s.
- Cắm màn hình vào cổng iGPU sẽ trả lại cho model khoảng 0,5–1 GB VRAM.

## 4. MTP (multi-token prediction): nhanh hơn mà không đổi câu trả lời

**MTP là gì:** một lớp nhỏ đoán trước vài token tiếp theo, rồi model chính kiểm tra cả loạt trong một lượt. Token nào đoán sai bị bỏ, nên **câu trả lời giống hệt khi không dùng MTP**: độ đúng đo được 20/20, 20/20, 19/20.

- **Nguồn:** lớp MTP của Unsloth (`MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf`), chuyển sang định dạng của Strata bằng công cụ có sẵn trong Strata:

  ```sh
  python terminal/tools/qwen4_mtp_rt.py --gguf mtp-Qwen4-35B-A3B-Q8_0.gguf --out Strata-data/mtp/qwen4-unsloth-rt-1207 --experts native
  ```

- **`--spec 3`:** đoán 3 token mỗi lượt. Nếu `--spec 2`, chat chậm hơn 9,8%; `--spec 4` không nhanh hơn.
- **`--spec-min-p 0.5`:** chỉ đoán khi xác suất ≥ 0,5. Nếu 0,6 thì trúng nhiều hơn (82,8%) nhưng chậm hơn khoảng 3%.
- **Hiệu quả:** Unsloth Q4 tăng từ 100 lên 140 tok/s. Cấu hình hằng ngày đạt ~145 tok/s khi chat và ~270 tok/s khi chép code. Tỉ lệ đoán trúng ~80%.
- **Tập token đoán `draft_vocab_vi_en.bin`:** gồm 44.481 token Việt + Anh + code, bỏ sót 0,20%.
  - Tập token gốc của Strata dựng từ tiếng Anh và code nên đoán kém khi viết tiếng Việt.
  - Khi dùng tập mới: 173 tok/s, 20/20, so với 156,8 tok/s khi không có.
  - Viết tiếng Việt hiện đạt 137 tok/s, tiếng Anh 143 tok/s (`dv_speed.py`).
- **Tự dựng tập token:**
  1. `dv_corpus.py <out>` gom câu trả lời của model trong `KET-QUA`, chia thành phần train và phần giữ lại.
  2. Dùng `terminal/tools/draft_vocab.py` của Strata (cần `pip install regex`) để dựng tập token.
  3. `dv_check.py <model.gguf> <vocab.bin>` để xem tập token có những gì.
- **DFlash2** là bộ đoán thay thế, nhanh ngang MTP. Server chỉ dùng được **một** bộ đoán mỗi lần chạy. Máy gốc giữ MTP.

## 5. Proxy

Có hai bản proxy, đều chỉ dùng thư viện chuẩn của Python và không dùng GPU.

| | [auto_thinking_proxy.py](../scripts/auto_thinking_proxy.py) (bản cũ, ghi log ở `results/local/`) | [proxy.py](../harness/proxy.py) (bản dùng cho benchmark hiện tại) |
|---|---|---|
| Tự chọn mức nghĩ | ✅ | ✅ |
| Chặn chữ Đông Á lạc vào câu trả lời | `logit_bias` −100 cho token chữ Hán/kana/hangul ([cjk_ban.json](../benchmarks/data/cjk_ban.json)) | Theo bảng chữ ([script_ban.json](../benchmarks/data/script_ban.json)); chỉ mở bảng chữ có trong đầu vào hoặc được nhờ dịch sang |
| Nhắc ngôn ngữ trả lời (`--lang-reminder`) | — | ✅ thêm một câu vào system prompt |
| Upstream là Basalt (`--basalt-script-filter`) | — | ✅ gửi `script_filter` thay cho `logit_bias` |
| Bộ test ngôn ngữ (26 ca) | 25/26 · 104 chữ lạ lọt | **26/26 · 19 chữ lạ lọt** (bật câu nhắc) |

**Cách chọn mức nghĩ:**
- **xhigh:** câu có "nghĩ kỹ", "think hard", hoặc bắt đầu bằng `!!`.
- **high:** có code, log, lỗi, toán, bảo mật, yêu cầu phân tích, câu dài, hoặc hội thoại có tài liệu dài. Đây cũng là mức mặc định.
- **low:** chỉ cho câu ngắn và đơn giản như chào hỏi, cảm ơn, dịch, viết lại câu. Ở mức low, chat nhanh gấp ~2 lần, nhưng L2 chỉ đúng 17/20 so với 20/20 ở mức high.
- **Ứng dụng tự chọn:** nếu ứng dụng gửi `off`/`none` hoặc `xhigh`/`max` thì proxy giữ nguyên lựa chọn đó.

**Hội thoại dài** (≥ 48.000 ký tự): proxy giữ nguyên mức nghĩ, vì Qwen4 ghi mức nghĩ ở đầu prompt và đổi mức thì phải đọc lại cả hội thoại (~11 s mỗi 32K token). Nếu người dùng muốn nghĩ kỹ hơn, proxy thêm một câu nhắc vào cuối tin nhắn thay vì đổi mức.

**Cứu trả lời rỗng:** đôi khi model không đóng phần suy nghĩ (~4–10% ở bài chép code), nên phần trả lời bị rỗng. Khi đó proxy chép phần suy nghĩ sang phần trả lời. Tắt bằng `--no-rescue`.

**Nhắc nén:** khi prompt ≥ 400K token, proxy thêm dòng nhắc gõ `/compact`. Đổi ngưỡng bằng `--warn-tokens`.

**Phát hiện vòng lặp của agent (v2, mới 13/12):** proxy đếm lời gọi công cụ của assistant kể từ tin nhắn người dùng gần nhất.
- ≥15 lần liên tiếp cùng nhóm công cụ (đọc/tìm file, web...): chèn dòng `⟦NHẮC TỪ HARNESS⟧` vào cuối kết quả công cụ gần nhất, nhắc tóm tắt điều đã biết và đổi cách làm.
- ≥45 lần liên tiếp hoặc 100 lần tổng: thêm `tool_choice: "none"` để lượt đó buộc trả lời.
- Chỉ sửa request gửi đi, không sửa lịch sử của app. Header `X-Auto-Thinking` ghi `loop-nudge:…` / `force-answer:…`.
- Đổi ngưỡng: `--loop-thresholds 15,45,100`; tắt: `--no-loop-guard`. dsh có sẵn nhắc khi lời gọi GIỐNG HỆT nhau; cái này bắt kiểu dsh gốc grep 173 lần với 173 chuỗi khác nhau.
- Model không phải Qwen4: chạy kèm `--no-cjk-ban` (danh sách token cấm dựng cho tokenizer Qwen4). `run_bench.py proxy` tự làm theo `BENCH_TOKENIZER_QWEN4`.

**Chạy:**

```sh
python harness/proxy.py --listen 8088 --upstream http://127.0.0.1:8087 --lang-reminder
python harness/proxy.py --listen 8091 --upstream http://127.0.0.1:8080 --basalt-script-filter   # trước Basalt
python harness/proxy.py --explain "câu hỏi thử"                                                   # xem proxy chọn mức nào
```

**Nhật ký:** proxy ghi `auto_thinking.log` (thời gian, mức nghĩ, lý do, độ dài). Không ghi nội dung câu hỏi.

**Dựng lại danh sách token cấm** khi đổi tokenizer: `build_cjk_ban.py` hoặc `build_script_ban.py` trong `benchmarks/api/scripts/`.

## 6. Basalt (dùng khi so sánh): [configs/basalt-best.json](../configs/basalt-best.json)

- Basalt 0.7.3, model SC117 `Qwen4-35B-A3B-abliterated-NVFP4.basalt` (19,6 GB), bộ đoán DFlash2.
- Phần lớn tham số giống Strata: KV int8, 512K, `kv-resident 20480`, `ple-io direct`, lưu hội thoại 8 GB, chừa 512 MB VRAM.
- `max-running 1`: chỉ một yêu cầu một lúc, nên **chưa đo batch thật**.
- `script-filter` để `off` trong file cấu hình; proxy v2 gửi giá trị này theo từng yêu cầu.
- Bản T=0.3 là bản "tốt nhất" ở bộ L2. [basalt-t08.json](../configs/basalt-t08.json) là bản T=0.8, dùng cho bộ 20 đề.
- Lưu ý: RAM working set chỉ 5 GB nhưng commit 23,5 GB. Nếu chạy cùng máy ảo, cần đủ pagefile.

## 7. dsh + harness

- **dsh:** [deepseek-harness](https://github.com/deepseek-ai/deepseek-harness) 0.2.3-alpha.3.
- **Provider** trỏ tới proxy, xem [overlay-base.yml](../benchmarks/agent/overlay-base.yml):
  - `baseURL http://127.0.0.1:8088/v1`;
  - `apiKeyEnv` là một biến chứa khóa bất kỳ, vì dsh bắt buộc có khóa còn Strata chạy không khóa.
- **Harness v3:** overlay-harness thêm MCP `agent_tools` và thư mục skill, đồng thời tắt `web_fetch` dựng sẵn; overlay-guard thêm plugin `agent-guard` (chặn công cụ file đọc/sửa nơi chứa khóa, sửa file luật, truy cập ngoài thư mục); overlay-safety tắt `pwsh`/`jobs`/`workflow`. Bộ đánh giá chép `harness/SYSTEM.md` thành `AGENTS.md` trong thư mục làm bài. Với dsh web, lệnh `deploy` chép luật sang `~/.dsh/AGENTS.md`.
- Hướng dẫn đầy đủ: [harness/README.md](../harness/README.md).
- **Chạy dsh không giao diện** (bộ 20 đề dùng cách này):

  ```sh
  TSX_TSCONFIG_PATH=$DSH_DIR/tsconfig.json node --conditions=development \
    --import file:///$DSH_DIR/node_modules/tsx/dist/esm/index.mjs $DSH_DIR/apps/cli/src/bin.ts \
    --profile headless --patch overlay-base.yml --patch overlay-harness.yml --json "đề bài"
  ```

  Luồng sự kiện `--json` gồm `session`, `status`, `thinking`, `tool_call`, `tool_result`, `final`. `eval_run.py` đọc luồng này để chấm.

## 8. Đổi sang model hoặc engine khác

- **llama.cpp / vLLM / Ollama:** các bộ test gọi thẳng API chạy được ngay.
  - Đặt `BENCH_MODEL` nếu server cần đúng tên model.
  - Đặt `BENCH_API_KEY` nếu server cần khóa.
  - Proxy dùng được trước mọi server OpenAI-compatible. Danh sách token cấm phải dựng lại theo tokenizer của model mới.
- **llama.cpp, MoE lớn hơn VRAM:**
  - Dùng `-ngl 99 -ncmoe N` (đưa expert của N lớp đầu xuống CPU). Tăng N cho tới khi Shared Usage dưới 1 GB.
  - `--fit on` bị bỏ qua khi đã đặt `-ot`.
  - Bật MTP bằng `--spec-type draft-mtp --spec-draft-n-max 2`, `-fa on -ctk q8_0 -ctv q8_0`.
