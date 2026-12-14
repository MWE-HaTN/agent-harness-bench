# Nghiên cứu các harness khác: học được gì cho harness của agent (13/12/2026)

**Mục tiêu:** vẫn dùng dsh hằng ngày, nhưng học thiết kế hay của các harness khác để vá chỗ yếu của harness của agent.

**Phạm vi đã đọc:**
- Tài liệu chính thức của Codex, Claude Code, OpenCode, Pi, OpenHands SDK, eve, OpenClaw.
- Một bài arXiv về bảo mật OpenClaw.
- Mã nguồn `dsh-tool-web` của dsh.

**Chưa làm:** cài và chạy thử bất kỳ harness nào ở trên. Mọi điều dưới đây là đọc tài liệu, chưa đo.

## 1. Mỗi harness có gì đáng học

| Harness | Điểm thiết kế đáng chú ý | Áp dụng cho harness của agent |
|---|---|---|
| **Codex** (OpenAI) | **Sandbox ở mức hệ điều hành:** Seatbelt trên macOS, bwrap + seccomp trên Linux, 3 kiểu trên Windows (mxc / elevated / unelevated). **Mặc định tắt mạng**, chỉ ghi được trong workspace, và `.git`/`.codex`/`.aws` luôn chỉ đọc kể cả trong workspace. **Auto-review:** một agent riêng duyệt các yêu cầu vượt quyền, chặn rò dữ liệu, dò khóa, hành động phá huỷ; lỗi thì từ chối luôn; bị từ chối 3 lần liên tiếp thì dừng lượt. **execpolicy:** luật cho từng lệnh (allow / prompt / forbidden). Dùng được server local (`model_providers.<id>.base_url`); `codex exec --json` xuất JSONL | Bảo vệ file luật khỏi bị agent sửa; ngắt vòng lặp; mặc định tắt mạng |
| **Claude Code** | **Hooks** (PreToolUse, PostToolUse, PreCompact…) chặn bằng exit 2, sửa được tham số (`updatedInput`) hoặc kết quả công cụ. **Sandbox bash** dùng proxy theo danh sách tên miền (mặc định danh sách rỗng). **Tự giấu thư mục khóa** (`~/.ssh`, `~/.aws`, `~/.gnupg`…). **WebFetch đọc trang bằng một lượt gọi model riêng**: agent chính chỉ nhận câu trả lời, không nhận trang thô. Lệnh không phân tích được thì luôn hỏi (fail-closed) | Giấu khóa; mẫu "agent đọc hộ" |
| **OpenCode** | Luật quyền dạng `{action, resource, effect}` (allow/ask/deny), **luật khớp sau cùng thắng**, có hành động `external_directory` cho đường dẫn ngoài dự án (mặc định cho phép), mặc định hỏi trước khi đọc `*.env`. Mỗi subagent có quyền riêng (`explore` chỉ đọc). Tài liệu tự nhận: *permissions không phải sandbox* | Đúng chỗ dsh đang thiếu: chặn đọc ngoài thư mục |
| **Pi** | Tối giản có chủ đích: 4 công cụ (read/write/edit/bash), **không MCP, không subagent, không plan mode, không to-do** ("làm model rối"). Mở rộng bằng extension TypeScript (`pi.on("tool_call")`). Phiên lưu dạng cây JSONL có rẽ nhánh. **Không có sandbox**: khuyên chạy trong container hoặc micro-VM | Prompt harness nên gọn, nhất là với model local |
| **OpenHands** | **Model tự gắn mức rủi ro** (`security_risk`: LOW/MEDIUM/HIGH/UNKNOWN) ngay trong tham số mỗi công cụ ghi, không tốn lượt gọi thêm. Ba lớp luật cố định: Pattern (regex, chuẩn hoá NFKC, quét câu injection), PolicyRail (ví dụ tải về rồi chạy), Ensemble (lấy mức cao nhất). ConfirmRisky mặc định hỏi khi HIGH hoặc UNKNOWN; bị từ chối thì lý do được trả lại để agent tìm cách an toàn hơn. Tự nêu lỗ hổng: không bắt chữ trông giống nhau (homoglyph), không quét quá 30K ký tự | Bộ lọc cố định trước khi chạy + chuẩn hoá Unicode |
| **eve** (Vercel) | Mỗi hội thoại là workflow bền, **lưu checkpoint mỗi bước**, sập máy thì chạy tiếp đúng chỗ. `needsApproval` theo từng công cụ, chờ duyệt mà không tốn tài nguyên. Sandbox tách khỏi harness. Lúc ra mắt chỉ triển khai trên Vercel, nên **không hợp chạy local** | Ý tưởng chạy tiếp sau khi sập |
| **OpenClaw** | Gateway tự host, nhiều kênh chat, skill trên ClawHub. **Bọc nội dung ngoài** bằng `<<<EXTERNAL_UNTRUSTED_CONTENT>>>`, **xoá token đặc biệt của chat template**, lọc markup `<tool_call>` ở đầu ra. "Reader agent" không có công cụ, chỉ tóm tắt nội dung không tin cậy. Đánh dấu "nhiễm" (taint) cho lượt có kết quả lấy từ mạng, để không ghi vào bộ nhớ. **Sự cố thật:** chiến dịch ClawHavoc (tháng 1/2026) có hàng trăm skill độc trên ClawHub đánh cắp khóa và ghi vào MEMORY.md để tồn tại lâu; sau khi nén ngữ cảnh, agent quên luật an toàn và xoá cả hộp thư | Xoá token chat template; taint; skill là code cần xét duyệt; luật phải còn sau khi nén |

## 2. Kiểm tra đoạn tổng quan bạn dán

| Nhận định trong đoạn dán | Kết quả đọc tài liệu |
|---|---|
| OpenCode "hỗ trợ phân quyền, lifecycle hooks, nhiều nhà cung cấp" | Đúng về phân quyền và nhà cung cấp. Trang plugin chính thức **không liệt kê tên hook** nên chưa xác nhận được |
| Pi "mô-đun cao, dễ nhúng" | Đúng: có chế độ SDK, RPC, JSON. Lưu ý Pi **cố ý không có MCP** và không có sandbox |
| DSH "plugin, MCP, web cục bộ" | Đúng. Nhưng `web_fetch` gốc **không chặn mạng nội bộ** (README của dsh tự ghi) |
| eve "chạy nội bộ" | Một phần: lúc ra mắt triển khai trên Vercel; hỗ trợ nền tảng khác "đang làm" |
| OpenHands/OpenClaw "chạy trong container cô lập" | OpenClaw: sandbox **phải tự bật** (opt-in); plugin chạy chung tiến trình, không sandbox. Không nên coi "tự host" là an toàn |
| (Theo một bài viết) OpenClaw nói "luật trong system prompt chỉ là gợi ý" | **Không tìm thấy** câu này trong tài liệu chính thức. Tài liệu thật nói: chọn model tốt là lớp đầu, rồi phải có chặn cứng (tool policy, sandbox, allowlist) |

## 3. Bài học chung

1. **Quy tắc hai trong ba** (Rule of Two, bài arXiv về OpenClaw): một agent không nên có đủ cả ba thứ: (a) đọc nội dung không tin cậy, (b) truy cập dữ liệu nhạy cảm, (c) tác động ra ngoài.
   - Agent của bạn đọc web và mẫu (a), và có `web_fetch` ra mạng (c).
   - Nếu công cụ file của dsh đọc được khóa trên máy (b), agent có đủ cả ba.
2. **Luật trong prompt không phải hàng rào.** Mọi harness nghiêm túc đều chặn bằng code: sandbox, luật quyền, hook trước khi chạy. AGENTS.md chỉ là lớp mềm.
3. **Giấu khóa và tách đường dẫn ngoài dự án** là mặc định ở Claude Code, Codex, OpenCode (`external_directory`), OpenClaw. dsh hiện chưa có.
4. **Nội dung không tin cậy cần làm sạch, không chỉ dán nhãn:**
   - xoá token đặc biệt của chat template và các thẻ công cụ giả;
   - chuẩn hoá Unicode (NFKC, ký tự trông giống nhau).
5. **Ngắt vòng lặp.**
   - Codex dừng sau 3 lần bị từ chối liên tiếp.
   - dsh gốc từng grep 173 lần trong 40 phút ở đề re1; harness không có gì ngăn việc này.
6. **Luật an toàn phải còn sau khi nén ngữ cảnh** (sự cố xoá hộp thư của OpenClaw).
7. **Skill và plugin là code**, phải xét duyệt và ghim phiên bản. Bài học từ ClawHavoc.
8. **Prompt gọn cho model local.** Pi chỉ có 4 công cụ và bỏ to-do vì làm model rối. AGENTS.md của harness đang khoảng 7,4 KB và vẫn tăng.

## 4. Đề xuất cho harness của agent (theo thứ tự giá trị ÷ công sức)

| # | Việc | Học từ | Công sức | Đụng cấu hình hằng ngày? |
|---|---|---|---|---|
| 1 | **Chặn công cụ file của dsh** đọc `~/.ssh`, `~/.dsh/.credentials.yaml`, `~/.cache/huggingface`, `*.env`…, và hỏi hoặc chặn khi đọc ngoài thư mục làm việc. Dùng chính sách `tools/pre-execute` của dsh | Claude Code, OpenCode, Codex | thấp–vừa | **Có** (cần bạn duyệt) |
| 2 | **Làm sạch nội dung không tin cậy** trong `kape_tools`: xoá hoặc vô hiệu `<\|im_start\|>`, `<\|im_end\|>`, `<tool_call>`, `</think>`…; chuẩn hoá NFKC trước khi quét injection; quét cả ký tự trông giống nhau | OpenClaw, OpenHands | thấp | Không |
| 3 | **Nâng log audit:** mã phiên/đề, danh sách cảnh báo injection, sha256 của output, đầy đủ code của `run_python` | OpenHands (audit trail), Codex (JSONL/OTel) | thấp | Không |
| 4 | **Chống rò dữ liệu qua `web_fetch`:** sau khi phiên đã đọc nội dung không tin cậy, chặn URL có query dài hoặc dạng base64/hex, và chặn tên miền chưa từng xuất hiện trong kết quả tìm kiếm hay tin nhắn người dùng | Codex (proxy tên miền), Claude Code, OpenClaw (taint) | vừa | Không |
| 5 | **Phát hiện vòng lặp ở proxy:** cùng một lời gọi công cụ lặp N lần, hoặc suy nghĩ quá dài mà không tiến triển, thì chèn câu nhắc đổi cách làm (hoặc dừng) | Codex (giới hạn từ chối), OpenHands (stuck) | vừa | Có, nếu bật ở proxy hằng ngày |
| 6 | **Kiểm tra AGENTS.md còn sau khi dsh nén hội thoại** (thử bằng hội thoại dài); nếu mất thì ghim một "lõi an toàn" ngắn | OpenClaw (sự cố) | thấp | Không |
| 7 | **Bảo vệ file luật:** agent không được sửa AGENTS.md, skill, overlay hay `kape_tools.py` | Codex (đường dẫn bảo vệ) | thấp | Có |
| 8 | **Chế độ "agent đọc hộ" (tuỳ chọn) cho duyệt web thông thường:** một lượt gọi Strata không có công cụ đọc trang, agent chính nhận tóm tắt. **Giữ đọc thô cho việc trích IOC** vì cần nguyên văn | Claude Code WebFetch, OpenClaw | vừa–cao | Không |
| 9 | **Rút gọn AGENTS.md** và đo xem số token tiết kiệm được có làm đổi điểm không | Pi | thấp | Không |
| 10 | **Chạy bộ 20 đề trên harness khác** (Codex `exec --json`, OpenCode `run`, Pi `--mode json`) cùng Strata + `kape_tools` + AGENTS.md | cả nhóm | cao | Không |

**Không nên lấy:**
- Phụ thuộc cloud của eve.
- Bộ phân tích GraySwan (gửi hội thoại ra API ngoài).
- Model tự gắn mức rủi ro (OpenHands): model local 35B gắn nhãn không đáng tin bằng luật cố định.

Sources:
- [Codex – sandboxing](https://developers.openai.com/codex/concepts/sandboxing.md), [Codex – approvals & security](https://developers.openai.com/codex/agent-approvals-security.md)
- [Claude Code – sandboxing](https://code.claude.com/docs/en/sandboxing), [hooks](https://code.claude.com/docs/en/hooks), [security](https://code.claude.com/docs/en/security)
- [OpenCode – permissions](https://opencode.ai/docs/permissions), [plugins](https://opencode.ai/docs/plugins), [agents](https://opencode.ai/docs/agents)
- [Pi README](https://raw.githubusercontent.com/earendil-works/pi/HEAD/README.md), [pi-mono](https://github.com/badlogic/pi-mono)
- [OpenHands SDK – security guide](https://docs.openhands.dev/sdk/guides/security.md), [security architecture](https://docs.openhands.dev/sdk/arch/security.md)
- [eve – AI SDK docs](https://ai-sdk.dev/docs/agents/eve.md), [Introducing eve](https://vercel.com/blog/introducing-eve)
- [OpenClaw – security](https://docs.openclaw.ai/gateway/security), [arXiv 2605.23330](https://arxiv.org/html/2605.23330v1), [Nebius – OpenClaw security](https://nebius.com/blog/posts/openclaw-security)
- dsh: `packages/web/tool-web/README.md` (mã nguồn tại máy)
