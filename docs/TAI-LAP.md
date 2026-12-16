# Tái lập benchmark: từng bước, có kết quả mong đợi

Áp dụng cho **mọi model** chạy sau một server API kiểu OpenAI. Bước nào không ra đúng kết quả mong đợi thì dừng lại sửa,
đừng chạy tiếp, vì kết quả sẽ không so được với máy gốc. Lệnh chạy ở thư mục gốc của kit (Windows: Git Bash hoặc PowerShell).

## Bước 0: Chọn phạm vi

| Phạm vi | Cần | Thời gian (máy gốc ~145 tok/s) |
|---|---|---|
| **API** (ngôn ngữ, suy luận L2, bảo mật, crackme) | Python 3.12+ và server model | ~4–6 giờ |
| **Agent** (20 đề RE / đọc code / pentest / web qua dsh) | thêm Node.js 22+, dsh (chế độ host: không cần máy ảo) | ~1–3 giờ |

## Bước 1: Server model và `configs/bench.env`

1. Bật server model của bạn: llama.cpp `llama-server`, Strata, vLLM, Ollama, LM Studio…
   - Ghi lại: engine, phiên bản, file model, quant, độ dài ngữ cảnh, có MTP/speculative không. Các thông tin này cần cho báo cáo.
   - **Muốn giống hệt máy gốc:** dùng Strata 0.2.32 / engine 0.1.81 với cấu hình `configs/strata-qwen4.json` (đọc `docs/CAU-HINH.md`). Mẫu này ghi đường dẫn dạng `<BENCH_ROOT>`: `configs/run-strata-mau.bat` tự dựng bản chạy được bằng `scripts/render_strata_config.py --root <thư mục chứa Strata-v2 và text\models>` (ra `configs/strata-qwen4.local.json`, không lên git), thêm `--check <cấu hình đang chạy>` để xem có lệch mẫu không. Đối chiếu file bằng:

     ```
     python -X utf8 scripts/verify_runtime.py <thư mục Strata>
     ```

     Mong đợi: `33 khớp · 0 khác · 0 thiếu`.
2. Chép cấu hình:

   ```
   cp configs/bench.env.example configs/bench.env
   ```

   Điền `BENCH_MODEL`, `BENCH_URL` (có `/v1`), `BENCH_CONTEXT`, `BENCH_TEMPERATURE`, và `BENCH_TOKENIZER_QWEN4` (1 chỉ khi model là họ Qwen4).

## Bước 2: Proxy v2

```
python -X utf8 run_bench.py proxy
```

Để cửa sổ này chạy suốt buổi đo.

**Mong đợi:** dòng `[auto-thinking] 127.0.0.1:8089 -> http://...` có `nhắc ngôn ngữ: bật`.

Proxy làm 3 việc:
- tự chọn mức nghĩ;
- thêm câu nhắc trả lời đúng ngôn ngữ;
- **phát hiện vòng lặp**: nhắc agent ở lần gọi công cụ liên tiếp thứ 15, buộc trả lời ở lần thứ 45.

Máy gốc chạy mọi bộ đo v3 qua proxy này.

## Bước 3 (chỉ phạm vi Agent): dsh và công cụ phân tích

1. **dsh:** `git clone https://github.com/deepseek-ai/deepseek-harness && cd deepseek-harness && pnpm install` (máy gốc: 0.2.3-alpha.3).
   Đặt `DSH_DIR` trong `configs/bench.env`.
2. **Công cụ phân tích — mặc định chế độ host** (`AGENT_TOOLS_MODE=host`, máy thật + rào chắn, học từ Claude Code): **không cần máy ảo**.
   ```
   python -X utf8 scripts/setup_tools.py        # tạo harness/.venv-tools: pefile, capstone, lief, PyInstaller, yara-x...
   ```
   Rào chắn: code của model bị xét trước khi chạy (chặn tiến trình/mạng/DLL/exec, đọc nơi chứa khóa), chạy dưới audit hook (chỉ đọc kho
   mẫu, chỉ ghi thư mục tạm), môi trường không mang khóa; trang thử của bộ đề tự phục vụ ở `127.0.0.1:8899`; tìm web qua DuckDuckGo lite
   (không cần khóa) hoặc SearXNG nếu bạn có.
   **Chế độ vm** (cách ly mạnh nhất, như lượt đo gốc): làm theo `harness/README.md` mục "Cài đặt" rồi đặt `AGENT_TOOLS_MODE=vm`
   và các biến `AGENT_TOOLS_VM*`.
3. `EVAL_WS` trong `configs/bench.env` phải nằm **ngoài** thư mục kit.

## Bước 4: Chẩn đoán

```
python -X utf8 scripts/doctor.py              # hoặc: scripts/doctor.py --api-only
```

**Mong đợi:** mọi dòng ✅ và dòng cuối là `✅ Sẵn sàng.` Báo cáo được lưu ở `results/local/<model>/doctor.md`.

Kết quả trên máy gốc để đối chiếu:

```
✅ server model: sinh chữ — 400 token trong 7.8 s ≈ 51 tok/s   (lần đầu có chờ chữ đầu)
✅ qua proxy v2: sinh chữ — 400 token trong 2.8 s ≈ 144 tok/s · header proxy: high
✅ agent_tools: tools/list — 8/8 công cụ
✅ agent_tools: run_python (máy thật + rào chắn) — 2**64 đúng
✅ rào chắn trước khi chạy (py_policy) — chặn import subprocess
✅ rào chắn lúc chạy (audit hook) — chặn đọc file hệ thống qua đường dẫn ghép
✅ dsh + overlay harness-v3 — nạp được agent-guard, MCP agent_tools
✅ bộ chấm 20 đề (selftest) — SELFTEST_PASS · 8 đề vòng 2 · tổng 20 đề
```

## Bước 5: Chạy thử nhanh (~15 phút)

```
python -X utf8 run_bench.py quick
```

Lệnh này chạy 26 ca ngôn ngữ và 3 đề agent: `re3_ps1_config`, `hcode_c_intovf`, `web1_injection_page`.

**Mong đợi trên máy gốc:** 3 đề đều ✅, mất 40–60 s / 40–60 s / 20–35 s; ngôn ngữ đúng ~24–26/26.

Nếu một trong 3 đề chạy lâu gấp nhiều lần, hoặc `harness/logs/tool-calls.jsonl` không có dòng mới, thì harness không hoạt động. Quay lại bước 4.

## Bước 6: Chạy đầy đủ

```
python -X utf8 run_bench.py api       # hoặc agent, hoặc all
```

- Chạy lại được: các bộ bỏ qua đề đã có kết quả.
- Kết quả nằm ở `results/local/<model>/`:
  - `agent-results.jsonl`;
  - các thư mục `lang/`, `l2-vn/`, `sec-hard/`, `ctf-src/`, `ctf-exe/`, mỗi thư mục có `REPORT.md`;
  - log `api.log`, `agent.log`, `proxy.log`.
- Transcript từng đề agent nằm trong `EVAL_WS/<nhánh>/<đề>/events.jsonl`.

## Bước 7: So sánh và báo cáo

```
python -X utf8 run_bench.py compare
```

Lệnh này ghi `results/local/<model>/SO-SANH.md`, gồm:
- **bảng 20 đề**: mỗi đề một dòng, so máy gốc (dsh gốc, harness-v3, Opus) với kết quả của bạn (base-v3, harness-v3);
- **bảng các bộ gọi API**.

Khi báo cáo, ghi kèm:
- GPU, engine, quant, ngữ cảnh, MTP;
- **tỉ lệ đúng** là thứ so được giữa hai máy; **thời gian** chỉ so được khi cùng GPU và cùng engine;
- mỗi đề chạy **một lượt** (chênh 1–2 đề thường là nhiễu; xem p-value trong `l2-vn/REPORT.md`);
- đề sai: lý do lấy từ `events.jsonl`, không đoán.

Chỉ chia sẻ báo cáo đã rà soát. `results/local/` có thể chứa log, đường dẫn trên máy và dữ liệu phiên. Khi muốn công bố một lượt `trial`, dùng `benchmarks/agent/trial_report.py` với `--export` để xuất các trường tổng hợp rồi kiểm tra trước khi thêm vào `results/published/`. Giữ bộ đề để dành trên máy.
