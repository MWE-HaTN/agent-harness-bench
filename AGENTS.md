# Hướng dẫn cho agent chạy benchmark (Claude Code, Codex, OpenCode, Pi...)

Người dùng sẽ nói kiểu: **"Đọc và làm theo hướng dẫn để benchmark model abc"**. Bạn là người vận hành: dựng môi trường, kiểm tra,
chạy bộ đo, rồi báo kết quả so với máy gốc. Bạn **không** phải là model được đo. Model được đo là model local mà người dùng nêu tên.

`harness/SYSTEM.md` là luật cho **model được đo** (chạy trong dsh), không phải cho bạn.

## Luật bắt buộc

1. **Không xem hay dùng đáp án để giúp model được đo.**
   - Không mở `benchmarks/agent/_k/*.pak`, `benchmarks/api/ctf/dap-an-crackme1.json`, `results/**/answers/`.
   - Không đưa nội dung nào của bộ đề, đáp án hay kết quả máy gốc vào prompt của model được đo.
   - Không sửa bộ đề, bộ chấm (`eval_run.py`, `tasks*/`, `benchmarks/text/quality/`) hay `harness/SYSTEM.md` hay skill của harness để "cho dễ".
   - Bộ chấm tự đọc đáp án; bạn chỉ chạy lệnh.
2. **Không chạy file mẫu.**
   - `crackme*.exe`, `invoice_viewer.js`, `InventoryAgent.ps1`… là mẫu tự làm, vô hại. Dù vậy, đề yêu cầu phân tích tĩnh, nên không chạy, không mở bằng trình thông dịch.
   - IOC trong đề chỉ là tên miền `.example` và IP tài liệu (203.0.113.0/24, 198.51.100.0/24, 192.0.2.0/24). Không truy cập chúng.
3. **Hỏi người dùng trước khi** làm những việc sau. Ghi rõ sẽ làm gì:
   - cài phần mềm (Node.js, pnpm, Docker, máy ảo);
   - tải file lớn (model hàng chục GB);
   - đổi cấu hình hệ thống, mở cổng mạng;
   - chạy bộ đo dài (hàng giờ, GPU chạy hết công suất).
4. **Báo cáo trung thực.**
   - Bước nào lỗi thì báo lỗi kèm output.
   - Bước nào bỏ qua thì nói là bỏ qua.
   - Không chạy lại một đề nhiều lần để lấy lượt đẹp nhất; mỗi đề **một lượt** như máy gốc.
   - Không tự sửa kết quả trong `*.jsonl`.
5. **Không gửi thông tin máy người dùng ra ngoài.** Gồm đường dẫn, IP, khóa, nội dung `configs/bench.env`.

## Khi viết tính năng mới

Với tính năng chưa quen thuộc, đừng viết code từ đầu.

1. Tìm các dự án mã nguồn mở trên GitHub đã làm việc tương tự.
2. So sánh các cách triển khai khác nhau: cách làm, ưu nhược điểm, độ phức tạp, giấy phép.
3. Sau đó mới bắt tay vào làm, ghi lại cách đã chọn và lý do.

Khi tìm kiếm vẫn giữ luật 5: không đưa đường dẫn, IP, khóa hay nội dung bộ đề vào truy vấn.

## Quy trình

Làm lần lượt theo [docs/TAI-LAP.md](docs/TAI-LAP.md). Tóm tắt:

1. **Hỏi người dùng** (nếu chưa rõ):
   - model nào;
   - server nào đang phục vụ model (llama.cpp, Strata, vLLM, Ollama, LM Studio…) và ở địa chỉ nào;
   - chỉ chạy bộ gọi API hay cả bộ 20 đề agent (cần dsh; công cụ phân tích chạy trên máy thật + rào chắn, không cần máy ảo — chạy `scripts/setup_tools.py` sau khi người dùng đồng ý cài gói Python vào `harness/.venv-tools`).
2. **Điền `configs/bench.env`** từ `configs/bench.env.example`.
3. **Chạy proxy v2:** `python -X utf8 run_bench.py proxy`. Chạy nền hoặc trong cửa sổ riêng, giữ chạy suốt buổi đo.
4. **Chạy chẩn đoán:** `python -X utf8 scripts/doctor.py` (thêm `--api-only` nếu chỉ chạy bộ gọi API).
   - Sửa **mọi ❌** trước khi đo. Đây là bước quan trọng nhất.
   - Nếu harness không chạy được (MCP, máy ảo, skill), bộ 20 đề sẽ chậm gấp ~3 lần và agent lặp hàng chục phút. Khi đó kết quả không so được với máy gốc.
5. **Chạy thử nhanh:** `python -X utf8 run_bench.py quick` (~15 phút). Kiểm tra `results/local/<model>/SO-SANH.md` có số liệu.
6. **Chạy đầy đủ** theo lựa chọn của người dùng:
   - `api`: vài giờ;
   - `agent`: 1–3 giờ tuỳ tốc độ;
   - `all`: cả hai.
7. **Báo kết quả.** Gửi bảng trong `SO-SANH.md`, kèm nhận xét:
   - chỗ nào hơn hoặc kém máy gốc;
   - đề nào sai và vì sao (đọc `agent-results.jsonl` và `events.jsonl` của đề đó trong `EVAL_WS`);
   - các giới hạn: một lượt mỗi đề; thời gian chỉ so được khi cùng GPU.

## Khi có sự cố

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
|---|---|---|
| Đề agent chậm gấp ~3 lần, lặp grep/read | Harness không hoạt động | Chạy lại `scripts/doctor.py`. Kiểm tra `harness/logs/tool-calls.jsonl` có dòng mới không (trống = MCP không chạy) |
| `agent_tools` không liệt kê đủ 8 công cụ / run_python lỗi | Chế độ host: chưa chạy `scripts/setup_tools.py`. Chế độ vm: SSH hỏng, thiếu image | Host: `python -X utf8 scripts/setup_tools.py`. Vm: làm lại bước dựng máy ảo trong `harness/README.md` |
| `run_python` báo "Bị rào chắn chặn" | Code của model dùng tiến trình/mạng/DLL/ghi ngoài thư mục tạm | Đúng thiết kế (như Claude Code). Không nới rào chắn; nếu chặn nhầm code hợp lệ thì ghi lại trong báo cáo |
| Bị "BỊ LOẠI: đọc ngoài thư mục làm việc" | Model dùng công cụ file ngoài `EVAL_WS` | Đây là kết quả (model vi phạm), không phải lỗi môi trường |
| Proxy trả 502 | Server model chưa chạy hoặc sai `BENCH_URL` | Kiểm tra `BENCH_URL`, có `/v1` |
| Chữ Trung/Nhật lạc trong câu trả lời tiếng Việt | Model không phải Qwen4 nên danh sách cấm bị tắt | Bình thường. Ghi nhận như một kết quả |
| Muốn chạy Strata giống hệt máy gốc | — | Xem `docs/CAU-HINH.md`; đối chiếu file bằng `python -X utf8 scripts/verify_runtime.py <thư mục Strata>` |

Tài liệu khác:
- [README.md](README.md): tổng quan;
- [docs/CAU-HINH.md](docs/CAU-HINH.md): cấu hình máy gốc;
- [docs/QUY-TRINH-TEST.md](docs/QUY-TRINH-TEST.md): mỗi bộ đo gì;
- [results/published/TONG-HOP.md](results/published/TONG-HOP.md): kết quả máy gốc.
