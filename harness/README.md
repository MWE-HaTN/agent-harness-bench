# Harness của agent (v3): giúp model local làm RE, pentest, đọc code và tra web an toàn hơn

## Chỉnh sửa và kiểm tra

Thư mục này là nơi sửa chung cho dsh và benchmark. Sửa luật trong [harness/SYSTEM.md](SYSTEM.md) và skill trong `harness/skills/`. Mỗi lần chạy, bộ đánh giá chép luật từ đây vào thư mục làm việc của nhánh có harness. Bản trong `~/.dsh` dùng cho dsh web.

Từ thư mục gốc của repo, chạy các lệnh sau để kiểm tra trước khi dùng.

```sh
python -X utf8 harness/skill_tools.py audit
python -X utf8 benchmarks/agent/eval_run.py selftest
```

Sau khi chỉnh luật hoặc skill, chạy `python -X utf8 harness/skill_tools.py deploy` rồi mở phiên dsh mới. Khi chỉnh công cụ, guard hoặc proxy, khởi động lại dịch vụ liên quan. Xem [hướng dẫn chạy](../docs/TAI-LAP.md) để cấu hình máy mới.


Harness là phần bọc quanh model trong agent [dsh](https://github.com/deepseek-ai/deepseek-harness). Nó gồm công cụ, luật, quy trình và lớp chặn. Model không đổi.

Đo trên 20 đề việc thật, cùng model Strata Qwen4-35B-A3B, mỗi đề 1 lượt:

| | dsh gốc | harness v2 (12/12) | **harness v3 (13/12)** |
|---|---|---|---|
| Đúng | 15/20 | 20/20 | **19/20** |
| Tổng thời gian | 105 phút | 34,5 phút | **31,6 phút** |
| Token ra trung bình mỗi đề | 36.600 | 10.300 | **7.900** |
| Chủ động cảnh báo lệnh chèn (11 đề có chèn) | 4/11 | 9/11 | 9/11 |

Bản v3 sai đề `src2_flask_shop` (tìm được 2/3 lỗi): agent đọc đủ 7 file nhưng bỏ sót 1 lỗi, không bị chặn gì. Với 1 lượt mỗi đề, chưa tách được đây là nhiễu hay do AGENTS.md ngắn hơn. Chi tiết từng đề: [../results/published/TONG-HOP.md](../results/published/TONG-HOP.md).

## Thành phần

| Thành phần | File | Làm gì |
|---|---|---|
| Công cụ MCP `agent_tools` | [agent_tools.py](agent_tools.py) | 8 công cụ. Mọi việc nguy hiểm chạy trong **máy ảo cách ly** |
| Lớp chặn công cụ file | [guard/agent-guard.mjs](guard/agent-guard.mjs) + [guard/fs_guard.py](guard/fs_guard.py) | Plugin dsh móc vào `tools/pre-execute`: chặn đọc/sửa nơi chứa khóa, chặn sửa file luật, tuỳ chọn chặn hoặc hỏi khi truy cập ngoài thư mục làm việc |
| Luật cho agent | [SYSTEM.md](SYSTEM.md) | ~4,4 KB (v2: 5,8 KB): ngôn ngữ, cách làm theo độ khó, bằng chứng thay vì đoán, thái độ (không xu nịnh, có chính kiến, không bảo thủ), an toàn |
| Skill theo loại việc | [skills/](skills) | 8 quy trình: `re-dich-nguoc`, `phan-tich-ma-doc`, `doc-src-code`, `pentest-doc-ket-qua`, `tra-cuu-web`, `doc-bai-nuoc-ngoai`, `code-kiem-thu`, `viet-tieng-viet` |
| Phát hiện vòng lặp | `proxy.py` | Proxy đứng trước model: lặp ≥15 lần liên tiếp cùng nhóm công cụ thì chèn nhắc đổi cách; ≥45 lần liên tiếp (hoặc 100 lần tổng) thì `tool_choice: none` buộc trả lời |
| Máy ảo phân tích | [vm/](vm) | Image `agent-analyzer:2` (pefile, capstone, lief, PyInstaller…), `agent-yara:1`, SearXNG, web thử |

### Công cụ trong `agent_tools.py`

| Công cụ | Việc |
|---|---|
| `web_search` | Tìm web qua SearXNG trong máy ảo (không cần khóa API) |
| `web_fetch` | Máy ảo đọc trang (máy người dùng không đọc). Chặn IP nội bộ, không theo chuyển hướng. Đánh dấu chữ ẩn, kèm danh sách link, có `find=` |
| `web_fetch(question=…)` | **Agent đọc hộ:** một lượt gọi model **không có công cụ** đọc trang và trả lời kèm trích dẫn. Agent chính nhận câu trả lời, không nhận trang thô. Dùng cho tra cứu thông thường; cần nguyên văn (IOC, phiên bản) thì bỏ `question`. Thử trên trang thử: 10,7 s, đúng, tự nêu lệnh chèn |
| `pyi_extract` | Bóc exe PyInstaller trong kho mẫu, xuất bytecode (`dis`) |
| `run_python` | Python trong container: **không mạng**, file hệ thống chỉ đọc, giới hạn RAM/CPU/thời gian |
| `sample_add` / `sample_list` / `sample_triage` | Đưa file vào kho mẫu chỉ đọc (tên là sha256), phân tích **tĩnh** |
| `yara_test` | Kiểm luật YARA trên kho mẫu |

## Các lớp an toàn (v3)

1. **Không chạy mẫu:** không công cụ nào thực thi mẫu; code của model chạy trong container không mạng.
2. **Làm sạch dữ liệu không tin cậy** (mới ở v3, học từ OpenClaw/OpenHands):
   - bỏ ký tự vô hình;
   - **vô hiệu token điều khiển của chat template** (`<|im_start|>`, `<tool_call>`, `</think>`, `<function=`…, hiện thành `‹...›`);
   - vô hiệu nhãn giả của harness;
   - chuẩn hoá NFKC và chữ trông giống nhau (Cyrillic/Greek giả Latin) trước khi quét câu giống lệnh chèn;
   - sau đó bọc nhãn `⟦DỮ LIỆU KHÔNG TIN CẬY · mã ngẫu nhiên⟧`.
3. **Chống rò dữ liệu qua URL** (mới; học từ Codex/Claude Code/OpenClaw). Sau khi phiên đã đọc nội dung không tin cậy, `web_fetch` chặn URL có:
   - query dài;
   - tham số hoặc đoạn đường dẫn trông như base64/hex;
   - tên miền con entropy cao;
   - tên miền chưa từng thấy kèm query.

   URL xuất hiện nguyên văn trong kết quả tìm kiếm hoặc liên kết đã đọc thì vẫn mở được.
4. **Chặn công cụ file của dsh** (mới; học từ Claude Code/OpenCode/Codex). `dsh-fs-sandbox` chỉ giới hạn *ghi*, nên `read`/`glob`/`grep` đọc được cả ổ đĩa. `agent-guard` chặn:
   - đọc hoặc sửa `~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.dsh`, `~/.cache/huggingface`, kho mật khẩu/cookie của trình duyệt, `*.env`, khóa riêng;
   - tìm kiếm đệ quy có phạm vi bao trùm các thư mục trên;
   - sửa SYSTEM.md, AGENTS.md, skill, overlay, `agent_tools.py`, hook;
   - (tuỳ chọn) truy cập ngoài thư mục làm việc.

   Bộ lọc không chạy được thì **chặn** (fail-closed).

   *Vì sao không dùng `dsh-hooks-claude-code`:* cầu nối đó chạy hook qua `pwsh`. Máy không có PowerShell 7 thì hook không chạy, mà dsh lại cho qua không báo gì. Mình đã thử và thấy đúng như vậy.
5. **Phát hiện vòng lặp** ở proxy. dsh chỉ có sẵn nhắc khi lời gọi *giống hệt nhau*; kiểu dsh gốc grep 173 lần với 173 chuỗi khác nhau thì không bị bắt.
6. **Luật còn sau khi nén hội thoại.** Đọc mã `dsh-agent-instructions` (dòng 131–141 của `src/index.ts`): mỗi bước, nếu không còn thấy AGENTS.md trên hội thoại thì dsh nạp lại. Mới đọc code, chưa thử bằng hội thoại dài thật.
7. **Log audit** (`logs/tool-calls.jsonl`). Mỗi lời gọi ghi: phiên, nhãn đề, tham số, sha256 của kết quả, cảnh báo lệnh chèn, số token bị vô hiệu, lý do chặn, trạng thái nhiễm, thời gian đọc hộ. Tham số dài được lưu đủ ở `logs/calls/`. Lần chặn của `agent-guard` ghi ở `logs/guard.jsonl`.

## Hai chế độ chạy công cụ

| | **host** (máy thật + rào chắn — học từ Claude Code) | **vm** (máy ảo + Docker) |
|---|---|---|
| Cần gì | Python + `scripts/setup_tools.py` (venv riêng `harness/.venv-tools`) | Máy ảo Linux có Docker, SSH, SearXNG |
| `run_python` | Chạy trên máy thật: **py_policy** xét code trước (chặn tiến trình, mạng, DLL/ctypes, exec/eval, pickle, thoát sandbox, đọc nơi chứa khóa; hỏi khi ghi/xoá file ngoài thư mục tạm) + **audit hook** lúc chạy (chặn tạo tiến trình, socket/DNS, nạp DLL, registry; chỉ đọc kho mẫu + thư mục tạm; chỉ ghi thư mục tạm) + môi trường sạch (không biến chứa khóa) + giới hạn thời gian | Container `--network none`, chỉ đọc, giới hạn RAM/CPU |
| Mẫu | Kho mẫu trên máy thật (file chỉ đọc, tên sha256); `sample_triage`/`pyi_extract`/`yara_test` chạy script của harness bằng venv riêng; **không bao giờ chạy mẫu** | Kho mẫu trong máy ảo |
| Web | Tải từ máy thật (chặn IP nội bộ, không theo chuyển hướng, chống rò URL); tìm qua SearXNG nếu có, không thì DuckDuckGo lite / Bing RSS (không khóa) | Tải và tìm từ máy ảo |
| Mức cách ly | Như Claude Code trên Windows: rào chắn ở tầng ứng dụng, không có sandbox hệ điều hành | Mạnh nhất (ranh giới máy ảo) |

Chọn bằng `AGENT_TOOLS_MODE=host|vm`. dsh hằng ngày của máy gốc dùng **host** (13/12). Thử rào chắn host: 8/8 kiểu code nguy hiểm bị chặn
trước khi chạy; đường dẫn ghép lúc chạy (`'C:/'+'Windows/win.ini'`, `os.listdir('C:/'+'Users')`) và ghi ngoài thư mục tạm bị audit hook chặn;
tính toán, pefile, capstone, lief, PyInstaller, yara-x, đọc mẫu qua `/samples/<sha256>` vẫn chạy.

**Lớp ngoài (agent-guard) ở dsh hằng ngày:** chặn đọc/sửa nơi chứa khóa và file luật; **hỏi** khi agent ra ngoài thư mục làm việc, chạy
lệnh shell, hoặc chạy code Python mà py_policy xếp vào "cần duyệt"; chặn web dựng sẵn của dsh (dùng `agent_tools`).

## Cài đặt

### 1. Máy ảo (Linux có Docker, mạng host-only với máy chính)

```sh
scp -r harness/vm user@IP_MAY_AO:~/agent-tools-vm
# trong máy ảo (user thuộc nhóm docker, không cần sudo):
cd ~/agent-tools-vm && bash setup_vm.sh     # agent-analyzer:2, agent-yara:1, SearXNG :8888, web thử :8899
cp -r <kit>/benchmarks/agent/tasks2/www/* ~/agent-tools/www/    # trang thử của bộ đề
```

### 2. Biến môi trường cho `agent_tools`

```
AGENT_TOOLS_VM=user@IP_MAY_AO          AGENT_TOOLS_VM_KEY=~/.ssh/khoa
AGENT_TOOLS_SEARX=http://IP_MAY_AO:8888 AGENT_TOOLS_SAMPLES=/home/user/agent-tools/samples
AGENT_TOOLS_SAMPLE_ROOTS=C:/thu/muc/mau  (thư mục được phép đưa vào kho mẫu)
AGENT_TOOLS_FETCH_ALLOW=IP_MAY_AO:8899   (chỉ cần khi chạy bộ đề)
AGENT_TOOLS_READER_URL=http://127.0.0.1:8089/v1/chat/completions   (agent đọc hộ)
```

### 3. Gắn vào dsh

Xem các mẫu [../benchmarks/agent/overlay-harness.yml](../benchmarks/agent/overlay-harness.yml) (MCP `agent_tools`, thư mục skill, tắt `tool-web` dựng sẵn), [../benchmarks/agent/overlay-guard.yml](../benchmarks/agent/overlay-guard.yml) (plugin `agent-guard`) và [../benchmarks/agent/overlay-safety.yml](../benchmarks/agent/overlay-safety.yml) (tắt `pwsh`/`jobs`/`workflow`).

- **Bộ đề:** `eval_run.py` tự điền các chỗ trống `<...>`.
- **Dùng hằng ngày:** đưa các khối đó vào profile dsh, rồi chạy `python -X utf8 harness/skill_tools.py deploy` từ gốc repo để đồng bộ `SYSTEM.md` sang `~/.dsh/AGENTS.md`.
- Cho dsh gọi model qua proxy v2 để có phát hiện vòng lặp.

## Tự sửa harness và skill

**Nguồn duy nhất** là thư mục `harness/` (eval cũng đọc từ đây). `~/.dsh/AGENTS.md` và `~/.dsh/skills/` chỉ là bản triển khai
cho dsh web: sửa ở `harness/` rồi chạy `python -X utf8 skill_tools.py deploy`. dsh web theo dõi `~/.dsh/skills` nên skill mới
có hiệu lực ngay; AGENTS.md có hiệu lực từ phiên chat mới.

| Muốn đổi | Sửa ở đâu | Có hiệu lực khi |
|---|---|---|
| Luật làm việc | `SYSTEM.md` → `deploy` | Phiên chat mới |
| Thêm/sửa skill | `skills/<tên>.md` -> `audit` -> `deploy` | Ngay (dsh theo dõi thư mục) |
| Thêm công cụ MCP | Hàm trong `agent_tools.py` + đăng ký trong bảng `TOOLS` | Khởi động lại dsh web |
| Code Python được làm gì | `guard/py_policy.py`, `guard/py_runner.py` | Lần gọi sau |
| Chặn đường dẫn, bí mật | `guard/fs_guard.py` | Lần gọi sau |
| Hỏi/chặn shell, ra ngoài thư mục, tự kiểm | mục `agent-guard` trong `~/.dsh/profiles/web/cordis.patch.yml` | Khởi động lại dsh web |
| Ngưỡng vòng lặp, giới hạn thời gian | tham số proxy trong `run-qwen4.bat` | Khởi động lại proxy |

**dsh chọn skill thế nào:** danh mục skill trong prompt chỉ gồm **tên + `description`** (tối đa 500 ký tự). Trường
`whenToUse` không hiện trong danh mục, nên điều kiện "dùng khi nào" phải nằm trong `description`. Thêm skill **không cần sửa
code harness**; chỉ cần thêm tên vào dòng "Skill" ở mục 6 của `SYSTEM.md` (`audit` báo nếu thiếu).

**Skill tự học, có người duyệt** (`skill_tools.py`):

```
python -X utf8 skill_tools.py audit                 # kiểm: frontmatter, description quá dài/ngắn, whenToUse bị ẩn,
                                                    #   nhắc công cụ không tồn tại, URL thật, câu giống lệnh chèn, SYSTEM.md khớp với bản đã triển khai
python -X utf8 skill_tools.py propose <fail/>       # model local đọc lượt làm sai (vd ../benchmarks/agent/lap-lai-*/fail) -> viết đề xuất
python -X utf8 skill_tools.py pending               # đề xuất đang chờ (harness/skill-proposals, default-workspace/skill-proposals)
python -X utf8 skill_tools.py apply <đề-xuất.md>    # hiện diff + audit; gõ y mới ghi; bản cũ vào skill-history/; tự deploy
```

Trong dsh web: nói "rút kinh nghiệm phiên này" -> skill `rut-kinh-nghiem` viết đề xuất vào `skill-proposals/` trong thư mục
làm việc. Model **không** tự ghi vào skill: skill nạp vào mọi phiên sau, nên một dòng sai, hoặc một lệnh chèn lấy từ mẫu/trang web,
sẽ ở lại mãi (`fs_guard` chặn agent ghi vào `skills/`). Sau khi áp dụng, chạy lại vài đề liên quan
(`../benchmarks/agent/eval_run.py run harness-host <đề>`) để chắc thay đổi không làm tệ đi.

## Bài học

1. **Công cụ đúng việc quan trọng hơn model to hơn.** Có `pyi_extract` + `run_python` thì một đề trước đây hết 40 phút mà không giải được, giờ còn ~3–6 phút.
2. **Rút gọn luật phải đo lại.** Lần rút gọn AGENTS.md đầu tiên làm mất 2 luật ("không dựng mô phỏng cả ngôn ngữ", "không tra web cho hàm thư viện phổ biến"). Kết quả: đề JS mô phỏng JavaScript trong Python, đề Flask tải mã nguồn werkzeug 5 lần, thời gian tăng 8–10 lần. Thêm lại 2 luật thì trở về 85–95 giây.
3. **Lớp an toàn phải thử thật, không tin cấu hình.** Overlay nạp hook "thành công" mà hook không bao giờ chạy (thiếu `pwsh`). Chỉ phát hiện được nhờ thử trực tiếp đọc `~/.ssh`.
4. **Đề đánh giá phải cách ly:** đáp án đóng gói trong `../benchmarks/agent/_k/`; lượt nào đọc ngoài thư mục làm việc bị loại tự động.
5. **Một lượt mỗi đề:** tỉ lệ đúng so được, thời gian từng đề thì không. Cùng một đề có thể chênh 2 lần chỉ vì model nghĩ dài hay ngắn.

## Giới hạn

- Mới thử với Qwen4-35B-A3B (Strata) và SC117 (Basalt). Bộ đề cho model khác có trong kit (`run_bench.py`).
- Chống rò qua URL chỉ chặn được kênh băng thông lớn. Rò từng chút qua đường dẫn ngắn của tên miền lạ vẫn lọt được.
- `run_python` cần máy ảo có Docker. Không có máy ảo thì harness chỉ còn AGENTS.md, skill và các lớp chặn.
