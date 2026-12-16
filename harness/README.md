# Harness của agent (v3): giúp model local làm RE, pentest, đọc code và tra web an toàn hơn

## dsh Web trên Windows

Mở dsh Web tại [127.0.0.1:3080](http://127.0.0.1:3080) bằng liên kết đăng nhập dsh cấp khi khởi động. Dùng một phiên mới để nhận luật mới nhất.

- dsh Web chạy bằng Node.js. Nó nạp [guard/dsh.mjs](guard/dsh.mjs) để dùng chung guard với CLI và khởi chạy `agent_tools.py` bằng Python Windows qua stdio. Các script hỗ trợ ở [tools/](tools/). Mặc định là `host`, không cần Docker, WSL hoặc SSH.
- [Guard 34](../results/published/guard34-20261215/REPORT.md) kiểm tra tên và đích thật của đường dẫn mỗi lần truy cập. Dùng thư mục làm việc với đường dẫn chuẩn. Tệp có nhiều liên kết cứng bị chặn cả khi đọc. Chế độ Python cô lập chỉ áp dụng cho tiến trình kiểm tra quyền. Tài khoản Windows và quyền của dsh giữ nguyên.
- dsh gọi [proxy](proxy.py) cổng 8088. Proxy chuyển tiếp yêu cầu đến Strata trên cổng 8087. Strata chỉ phục vụ model. Cả dsh và Strata đọc `STRATA_API_KEY` từ môi trường khi khởi động. Khóa đăng nhập trang web do dsh quản lý riêng.
- Bộ đo có thể dùng proxy riêng trên cổng 8089 hoặc dùng chung proxy với Web. Kiểm tra cấu hình đang dùng trước khi so sánh. Chạy benchmark CLI không tự đổi chính sách trong phiên Web.
- `run_python` trả trạng thái lỗi MCP nếu bị chặn, hết giờ, thiếu bộ chạy hoặc kết thúc với mã lỗi. Trong `env` của MCP `agent_tools` trên Web, `AGENT_TOOLS_PYTHON_CONTRACT: compact` dùng mô tả ngắn cho công cụ Python trên máy chủ. Bỏ biến hoặc đặt `standard` để dùng mô tả cũ. Hai chế độ có cùng quyền và cùng cách báo lỗi. Xem [chi phí và giới hạn](../results/published/contract-20261215/REPORT.md).

## Chỉnh sửa và kiểm tra

[Thử temperature trước khi ghi](../results/published/sampling-20261215/REPORT.md) chỉ dành cho CLI với `--arm sampling-edit-ab`. Hai lượt hết giờ, nên Web giữ nguyên cấu hình. Bộ đo tách chi phí sau lần ghi thành công cuối cùng khỏi chi phí sinh bản vá.

[Ngân sách suy luận](../results/published/budget-20261215/REPORT.md) chỉ thử trong CLI bằng `--arm budget-ab` hoặc `--arm budget-4k-ab`. Mỗi mức đặt cho một lần sinh. Không đặt hai mức này làm mặc định trên Web vì cả hai đều có lượt hết giờ.

[Thử nghiệm CLI sửa tại chỗ](../results/published/in-place-20261215/REPORT.md) dùng `--arm in-place-ab` để so với chính sách hiện tại. Tùy chọn `inPlaceEdits` mặc định tắt. Giữ nguyên cấu hình Web vì số lệnh tăng và lợi ích phụ thuộc vào một dự án.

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
| Công cụ MCP `agent_tools` | [agent_tools.py](agent_tools.py) | 8 công cụ chạy trên máy chủ dsh với chính sách kiểm soát quyền |
| Lớp chặn công cụ file | [guard/agent-guard.mjs](guard/agent-guard.mjs) + [guard/fs_guard.py](guard/fs_guard.py) | Plugin dsh móc vào `tools/pre-execute`: chặn đọc/sửa nơi chứa khóa, chặn sửa file luật, tuỳ chọn chặn hoặc hỏi khi truy cập ngoài thư mục làm việc |
| Luật cho agent | [SYSTEM.md](SYSTEM.md) | ~4,4 KB (v2: 5,8 KB): ngôn ngữ, cách làm theo độ khó, bằng chứng thay vì đoán, thái độ (không xu nịnh, có chính kiến, không bảo thủ), an toàn |
| Skill theo loại việc | [skills/](skills) | 8 quy trình: `re-dich-nguoc`, `phan-tich-ma-doc`, `doc-src-code`, `pentest-doc-ket-qua`, `tra-cuu-web`, `doc-bai-nuoc-ngoai`, `code-kiem-thu`, `viet-tieng-viet` |
| Phát hiện vòng lặp | `proxy.py` | Proxy đứng trước model: lặp ≥15 lần liên tiếp cùng nhóm công cụ thì chèn nhắc đổi cách; ≥45 lần liên tiếp (hoặc 100 lần tổng) thì `tool_choice: none` buộc trả lời |
| Máy ảo tùy chọn | [Cấu hình riêng](../scripts/optional-vm/) | Image `agent-analyzer:2` (pefile, capstone, lief, PyInstaller…), `agent-yara:1`, SearXNG, web thử |

### Công cụ trong `agent_tools.py`

| Công cụ | Việc |
|---|---|
| `web_search` | Tìm từ máy chủ dsh, tùy chọn SearXNG |
| `web_fetch` | Máy chủ dsh đọc trang. Chặn IP nội bộ, không theo chuyển hướng. Đánh dấu chữ ẩn, kèm danh sách link, có `find=` |
| `web_fetch(question=…)` | **Agent đọc hộ:** một lượt gọi model **không có công cụ** đọc trang và trả lời kèm trích dẫn. Agent chính nhận câu trả lời, không nhận trang thô. Dùng cho tra cứu thông thường; cần nguyên văn (IOC, phiên bản) thì bỏ `question`. Thử trên trang thử: 10,7 s, đúng, tự nêu lệnh chèn |
| `pyi_extract` | Bóc exe PyInstaller trong kho mẫu, xuất bytecode (`dis`) |
| `run_python` | Python trong môi trường riêng, có kiểm tra mã và thời hạn chạy |
| `sample_add` / `sample_list` / `sample_triage` | Đưa file vào kho mẫu chỉ đọc (tên là sha256), phân tích **tĩnh** |
| `yara_test` | Kiểm luật YARA trên kho mẫu |

## Các lớp an toàn (v3)

1. **Không chạy mẫu:** không công cụ nào thực thi mẫu; trong chế độ host, code của model qua py_policy và audit hook.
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

Sơ đồ ở chế độ `vm`, phạm vi `chat`. Ba lớp, từ ngoài vào trong:

```text
Windows (máy thật)
├─ Strata (model, GPU)
├─ dsh web + harness (agent_tools.py, guard)    ← vẫn chạy trên Windows, không đổi
│        │  khi model gọi run_python / sample_triage / pyi_extract / yara_test
│        ▼  (qua SSH)
└─ Máy ảo Linux (vd. Ubuntu trên VMware, 8 GB)  ← cài Docker MỘT lần, chạy thường trực
     └─ Docker Engine
          ├─ container chat A  ← code model viết cho chat A chạy ở đây (docker exec, /work giữ file trong chat)
          ├─ container chat B
          └─ ...               ← --network none, chỉ đọc, user nobody, giới hạn RAM/CPU;
                                 xoá khi chat kết thúc, container sót quá 24 giờ bị dọn lúc khởi động
```

- **Docker** cài một lần trong máy ảo. **Container** là hộp dùng một lần tạo từ image `agent-analyzer:2` (pefile, capstone, lief…).
- **Harness không nằm trong container.** Chỉ phần nguy hiểm, tức chạy code model viết và đọc mẫu, được gửi sang máy ảo.
- Phạm vi `call` (mặc định): mỗi lần gọi một container `docker run --rm`, xong xoá ngay, không giữ file giữa các lần gọi.
  Phạm vi `chat`: một container cho cả chat như sơ đồ. `yara_test` luôn chạy container riêng mỗi lần gọi.
- Chế độ `host` không có máy ảo: `run_python` chạy ngay trên Windows dưới rào chắn (bảng dưới).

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

Mặc định `AGENT_TOOLS_SCOPE=call` tạo thư mục tạm hoặc container mới cho từng lần chạy.
Đặt `AGENT_TOOLS_SCOPE=chat` trong môi trường MCP để giữ file giữa các lần gọi trong cùng tiến trình MCP.
Mỗi lệnh vẫn khởi chạy Python mới, nên muốn dùng lại dữ liệu thì ghi file bằng đường dẫn tương đối.

- **Host** dùng chung thư mục tạm cho `run_python`. Khi thư mục vượt 512 MB, lần gọi tiếp theo báo lỗi.
- **VM** dùng chung `/work` trên tmpfs 512 MB cho `run_python`, `sample_triage` và `pyi_extract`.
  Nếu container mất, harness tạo lại một lần với thư mục trống. `yara_test` luôn chạy riêng.

Khi thoát bình thường, harness dọn tài nguyên của phiên. Lúc khởi động với `chat`, harness cũng dọn tài nguyên
cũ hơn `AGENT_TOOLS_CHAT_TTL_H` giờ (mặc định 24). Host xét mtime của thư mục, VM xét thời điểm tạo container.
Với phiên dài, đặt TTL lớn hơn thời lượng dự kiến để tránh phiên mới dọn tài nguyên đang dùng.

**Lớp ngoài (agent-guard) ở dsh hằng ngày:** chặn đọc/sửa nơi chứa khóa và file luật; **hỏi** khi agent ra ngoài thư mục làm việc, chạy
lệnh shell, hoặc chạy code Python mà py_policy xếp vào "cần duyệt"; chặn web dựng sẵn của dsh (dùng `agent_tools`).

## Cài đặt trên máy chủ web

1. Chuẩn bị Python và thư viện theo [hướng dẫn cài đặt](../docs/TAI-LAP.md). Dùng Python Windows để chạy `harness/agent_tools.py`. Lệnh `run_python` dùng môi trường `harness/.venv-tools`.
2. Bản mẫu đầy đủ (đã bỏ khóa và đường dẫn máy): [`configs/dsh-web-profile.mau.yml`](../configs/dsh-web-profile.mau.yml). Chép thành `~/.dsh/profiles/web/cordis.patch.yml` rồi điền các chỗ `<...>`; cửa sổ ngữ cảnh 524288 khớp Strata 512K. Trong `~/.dsh/profiles/web/cordis.patch.yml`, đặt provider Strata dùng `baseURL` là `http://127.0.0.1:8088/v1`, `apiKeyEnv` là `STRATA_API_KEY`. Giữ nguyên các provider khác. Khai báo MCP và guard bằng đường dẫn tuyệt đối trên máy. Dưới đây là phần cấu hình cần ghép vào mục MCP của profile đã có.

```yaml
- id: session-title-llm
  disabled: true
- insert:
    - id: mcp-agent-tools
      name: '@deepseek-ai/dsh-mcp-client'
      inject: [credentials]
      config:
        serverName: agent_tools
        transport: stdio
        command: C:/Python314/python.exe
        args: ['-X', 'utf8', 'C:/agent-harness-bench/harness/agent_tools.py']
        expandTemplates: true
        env:
          AGENT_TOOLS_MODE: host
          AGENT_TOOLS_READER_URL: http://127.0.0.1:8088/v1/chat/completions
          AGENT_TOOLS_READER_KEY: '${credential:STRATA_API_KEY}'
          AGENT_TOOLS_READER_MODEL: qwen4-35b-a3b-orca-abliterated
          AGENT_TOOLS_TAG: daily
          AGENT_TOOLS_PYTHON_CONTRACT: paths
    - id: agent-guard-daily
      name: C:/agent-harness-bench/harness/guard/dsh.mjs
      config:
        python: C:/Python314/python.exe
        script: C:/agent-harness-bench/harness/guard/fs_guard.py
        dshDir: D:/deepseek-harness
        outside: ask
        shell: ask
        nativeWeb: deny
        selfCheck: true
        selfCheckMinTools: 3
        fileFocus: true
        dailyFocus: legacy
        listedReads: direct
        readWorker: true
        readFirst: true
        skipFileLinks: false
        explicitSources: true
        reviewSources: retry
        bareJson: true
        outputKeys: false
        sourceClause: records
        staticText: json
        verifyEdits: true
        wordLimit: true
        resumeScope: true
        typedInput: false
        textInput: paths
        log: C:/agent-harness-bench/harness/logs/web-guard.jsonl
```

3. Đồng bộ luật bằng `python -X utf8 harness/skill_tools.py deploy` từ gốc repo. Dùng launcher hằng ngày hoặc chỉnh [file mẫu Windows](../configs/run-strata-mau.bat) cho đúng máy. Nếu máy chủ model và proxy đã chạy, mở thư mục dsh và chạy `pnpm dsh web --host 127.0.0.1 --port 3080`.

   Khi nạp nóng một bản guard mới trong tiến trình đang chạy, có thể dùng URL dạng `file:///C:/agent-harness-bench/harness/guard/dsh.mjs?revision=33` để tránh dùng lại module cũ trong bộ nhớ đệm. Xác nhận `revision`, `resumeScope`, `typedInput`, `verifyEdits`, `wordLimit`, `compactCatalog`, `staticText`, `listedReads`, `readWorker`, `readFirst`, `skipFileLinks`, `explicitSources`, `reviewSources`, `bareJson`, `outputKeys`, `sourceClause` và `textInput` trong sự kiện `web-guard-ready`. Thay đổi riêng SYSTEM.md có hiệu lực ở phiên mới sau khi đồng bộ.
4. Chọn model local trong phiên mới và yêu cầu chạy phép tính vô hại bằng `run_python`. Kiểm tra giao diện có gọi công cụ và xem bản ghi `daily` ở `harness/logs/tool-calls.jsonl`.

Máy chủ dùng mã Guard 33 với chính sách đọc danh sách nguồn giới hạn và [văn bản đã đọc](../results/published/snapshot-20261215/REPORT.md) khi cả `textInput` và `AGENT_TOOLS_PYTHON_CONTRACT` đặt là `paths`. Trong lượt đọc đủ điều kiện, Python nhận văn bản từ dsh qua stdin. `open` nhận đúng tên hoặc đường dẫn đã đọc và trả luồng văn bản trong bộ nhớ. Dữ liệu đã ghép dòng bằng LF, không dùng để kiểm tra byte gốc. Để tắt truyền văn bản, đặt lần lượt `false` và `compact`.

Tắt `session-title-llm` giữ vài từ đầu tin nhắn làm tiêu đề mặc định. Có thể đổi tên trước khi chia sẻ màn hình hoặc bỏ mục này để bật lại việc đặt tên bằng model. Xem [kết quả đo và lệnh thử](../results/published/titles-20261215/REPORT.md).

**Cấu hình đang dùng trên máy chủ** theo [kết quả Guard 23](../results/published/static-json-20261215/REPORT.md). Sau khi thay đổi bộ nhận dữ liệu cần nạp lại cả tiến trình Python phục vụ công cụ. Kiểm tra phiên mới trước khi dùng.

- `staticText: true` tái sử dụng một văn bản nguồn đã đọc đủ trong yêu cầu phân tích tĩnh không chạy mã. Không mở thêm quyền đọc. Xem [24 phiên Guard 22](../results/published/source-text-20261215/REPORT.md).
- `staticText: json` giữ cách đọc trên, đồng thời xử lý dấu bao khi chỉ yêu cầu JSON. Khi câu đầu giới hạn nguồn ở đúng một tên tệp, chỉ cho đọc tên đó và tính trên dữ liệu đã đọc. [Kết quả Guard 23](../results/published/static-json-20261215/REPORT.md).
- `staticText: single` thêm `SOURCE_TEXT` trong Python cho trường hợp một tệp nguồn đã đọc đủ. [28 phiên Guard 24](../results/published/single-20261215/REPORT.md) ghi nhận biến này được tham chiếu trong 4/4 lệnh Web và 1/16 lệnh ở các cặp CLI. Tùy chọn thử nghiệm.
- `reviewSources: recovered` thử bỏ lần kiểm bổ sung nếu một lỗi tính toán muộn đã được khắc phục ngay ở lần tính cuối. [24 phiên Guard 25](../results/published/recovered-20261215/REPORT.md) chưa kích hoạt điều kiện mới. Giữ `reviewSources: retry`.
- `staticText: exclusive` chỉ cấp biến văn bản đơn khi người dùng giới hạn nguồn phân tích tĩnh. [39 phiên Guard 26](../results/published/exclusive-20261215/REPORT.md) cho thấy lợi ích không ổn định giữa Web và CLI. Giữ `staticText: json`.
- `verifyEdits: true` đã bật trên máy chủ cho tác vụ sửa mã. [Sáu cặp Guard 27](../results/published/edits-20261215/REPORT.md) đạt 6/6 khi thử trên CLI. [Hai vòng sửa dự án trên Web](../results/published/web-edits-20261215/REPORT.md) đạt 24/24 phiên trên 6 đề. Kiểm tra đích của từng lệnh ghi chạy riêng trong bộ lọc tệp. Tắt riêng cờ này để giữ cơ chế tự kiểm cũ.
- `compactCatalog: edit` thử rút gọn mô tả skill đã được giới thiệu trong hướng dẫn khi `verifyEdits` đang bật và luồng yêu cầu sửa tệp. [Guard 28](../results/published/edit-catalog-20261215/REPORT.md) chưa cải thiện ổn định, giữ cờ này tắt.
- `wordLimit: true` bật cho yêu cầu ngắn cấm công cụ và có trần số từ rõ ràng trong câu cuối riêng bằng tiếng Việt hoặc Anh. Đếm từ theo khoảng trắng. Chỉ yêu cầu viết lại một lần khi vượt trần. [Hai lần viết lại trên CLI](../results/published/typed-input-20261215/REPORT.md) đều cứu được câu trả lời, tốn thêm tổng cộng 8.335 token. Tám phiên Web khi bật đã đạt trần ngay ở bản đầu. Đặt `false` để tắt kiểm tra này.
- `skipFileLinks: edit` thử lược hướng dẫn liên kết tệp khi sửa dự án có kiểm tra và yêu cầu chỉ trả JSON. [12 cặp Web](../results/published/web-edits-20261215/REPORT.md) cho thấy chi phí tăng ở nhóm có thay đổi đầu vào. Giữ `skipFileLinks: false`.
- `typedInput: true` thử nêu kiểu của `FILES` sau khi đọc đủ tệp. [Sáu cặp CLI có dữ liệu trong bộ nhớ và hai cặp Web](../results/published/typed-input-20261215/REPORT.md) cùng đạt ở cả hai cấu hình. Bản thử mất thêm 41,61 giây trên CLI và 12,174 giây trên Web. Giữ `typedInput: false`.
- `resumeScope: true` khôi phục giới hạn công cụ khi gửi riêng “Tiếp tục.”, “Tiếp tục đi”, “continue” hoặc “resume” sau một lượt bị hủy, lỗi hoặc hết token trong cùng phiên. Guard áp dụng lại chính sách hiện hành, chặn lệnh ghi trùng và khóa ghi nếu kết quả trước chưa rõ. Không tự chạy lại lệnh. [Kết quả và giới hạn](../results/published/resume-20261215/REPORT.md). Đặt `false` để tắt.
- Guard 33 dùng `resumeScope` và `verifyEdits` để [đối chiếu tệp đã đọc lại](../results/published/readback-20261215/REPORT.md). Với lượt tiếp tục có yêu cầu JSON, chỉ bỏ tự kiểm theo số lệnh khi đã đọc lại đủ văn bản vừa sửa, khớp lịch sử, qua kiểm tra cú pháp và trả được mảng hoặc đối tượng JSON. Không tự gọi thêm công cụ. Cơ chế này chưa kiểm nội dung nghiệp vụ.
- `explicitSources: true` và `sourceClause: records` áp dụng khi câu đầu nêu danh sách nguồn giới hạn bằng tên tệp đơn giản và yêu cầu chỉ trả JSON. Hỗ trợ CSV, TSV, JSON, JSONL, NDJSON, TXT, LOG và MD. Các tên ở phần sau không mở rộng quyền đọc. Cơ chế này không bao quát mọi cách diễn đạt.
- `reviewSources: retry` bỏ nhắc viết lại khi đã đọc đủ, lịch sử công cụ khớp và bản nháp JSON đạt điều kiện. Cũng giữ mảng hoặc đối tượng JSON sau một ngoại lệ tính toán Python thông thường và đúng một lần tính lại thành công có dữ liệu. Không bỏ lỗi khi chấm. Khi dsh báo hết token ở lượt đủ điều kiện, không tiếp tục nhắc kiểm. Cú pháp hợp lệ không bảo đảm nội dung đúng.
- `bareJson: true` bỏ đúng một cặp dấu Markdown bao trọn mảng hoặc đối tượng JSON hợp lệ. Không sửa số, không trích câu trả lời từ lời bình, không áp dụng khi có lỗi hoặc lệnh bị từ chối.

Để quay lại [Guard 21](../results/published/records-20261215/REPORT.md), tắt `staticText` và mở phiên mới. Để quay lại [chính sách Guard 14](../results/published/review-20261215/REPORT.md), đặt `staticText: false`, `sourceClause: false`, `bareJson: false`, `reviewSources: true` và mở phiên mới. Giữ `explicitSources: true` và `textInput: paths`. Các tùy chọn cũ dùng để [đối chiếu giới hạn nguồn](../results/published/first-20261215/REPORT.md) và [chi phí tự kiểm](../results/published/retry-20261215/REPORT.md).

Để đo bằng trình duyệt, dùng Python 3.14, Node, `playwright-core` và Chrome. Đặt `DSH_WEB_URL` bằng URL đăng nhập HTTP cục bộ, giữ kín tham số xác thực. Đặt `DSH_TEST_WORKSPACE` trỏ tới `default-workspace` của máy chủ thử, `CHROME_PATH` trỏ tới Chrome và `PLAYWRIGHT_CORE` tới module nếu Node chưa tìm được. Chọn `BENCH_FIXTURE_SEED` cố định cho các lần so sánh. Bộ chạy tạo các phiên thật trong lịch sử dsh, chỉ dọn các tệp thử còn nguyên vẹn.

### Chế độ gọn cho dữ liệu ngoại tuyến

Thay mục `agent-guard` cũ bằng `agent-guard-daily` ở trên, giữ chính sách quyền đang dùng. Tránh khai báo cả hai. Kiểm tra sự kiện `web-guard-ready` trong log rồi mở phiên mới. [Cách kiểm tra file](../docs/QUY-TRINH-TEST.md#kiem-file-web) · [Số đo](../results/published/focus-20261214/REPORT.md).

- Với `dailyFocus: legacy`, guard đọc yêu cầu trực tiếp của người dùng trên `strata-local`. Nếu người dùng yêu cầu không dùng công cụ, danh sách công cụ trống. Việc đọc dữ liệu offline giữ đọc, tìm file, tìm nội dung và tính toán. Đọc mã tĩnh có thêm skill. Sửa mã ngoại tuyến khi người dùng cấm chạy chỉ giữ các công cụ file và skill.
- Trong những lượt này, guard không nhắc viết lại chỉ vì đã gọi nhiều công cụ. Chính sách kết thúc cùng lượt. Đây là giới hạn theo loại công cụ, chưa giới hạn mọi đường dẫn trong cùng workspace theo tên file nêu trong câu hỏi. Xem [kết quả và giới hạn](../results/published/daily-20261215/REPORT.md).
- Tùy chọn `listedReads: true` thu hẹp thêm lượt `read` khi người dùng yêu cầu rõ như “Offline. Chỉ đọc a.csv và b.md. So sánh.” Guard bỏ `glob`, kiểm tra đường dẫn thực của `read` và đòi `grep` chỉ rõ tệp. Chỉ áp dụng cho tên đơn giản ở gốc workspace có đuôi csv, tsv, json, txt, log, md. Câu chứa dấu hỏi, ký tự đại diện, đường dẫn con hoặc danh sách mơ hồ giữ chính sách cũ. Đây là bộ lọc bổ sung có giới hạn, không bảo đảm cách ly toàn bộ hệ thống tệp.
- Với `listedReads: direct`, cùng điều kiện trên, guard chỉ giữ `grep` khi phát hiện từ chỉ tìm kiếm hoặc lọc nội dung. Đặt `listedReads: false` để tắt cả hai tùy chọn. Bài tìm kiếm hoặc lọc tệp rất lớn cần được kiểm tra riêng.
- `readWorker: true` dùng lại tiến trình kiểm tra đường dẫn cho các lệnh `read` gần nhau trong cùng lượt có bộ lọc công cụ. Tiến trình đóng khi đổi lượt, kết thúc hoặc rảnh một giây. Mỗi đường dẫn được kiểm tra lại. Xem `readGuard` trong log để biết số lần kiểm tra, số tiến trình và thời gian chờ tính bằng ms. Tắt tùy chọn này để khởi động riêng từng lần như trước.
- Cấu hình Web trên bật `readFirst: true` để trì hoãn Python đến lần đọc hoặc tìm kiếm thành công đầu tiên trên danh sách tệp rõ ràng. Nếu bỏ hai dòng `readWorker` và `readFirst`, cả hai tính năng đều tắt. Nhánh thử `listedReads: data` ẩn Python trong cả lượt nếu câu hỏi không nhắc Python, script hay code. Giữ `direct` để vẫn có thể tính toán sau khi đọc. Xem [báo cáo đo chi phí](../results/published/reads-20261215/REPORT.md).
- Tùy chọn thử nghiệm `compactCatalog` mặc định tắt. Bản mã số 7 hỗ trợ giá trị `static` để rút gọn mô tả trùng khi phân tích tĩnh hoặc `true` cho cả sửa mã. Giữ mặc định cho công việc thường ngày. [Các lượt đối chứng](../results/published/catalog-20261215/REPORT.md) cho thấy giảm dung lượng danh sách chưa bảo đảm giảm chi phí cả phiên.
- `legacy` tương ứng nhánh `scoped` trong báo cáo. Khi yêu cầu chỉ đọc bị phân loại nhầm sang chế độ xử lý dữ liệu, model có thể vẫn thấy công cụ ghi. Guard dùng thêm quy tắc `strict` ngay trước khi thực thi để chặn thao tác ngoài nhóm đọc trong trường hợp đó.
- Khi tạo file dữ liệu mới, model đôi khi thử đọc file đầu ra trước khi ghi. Nếu lỗi duy nhất là chưa có file, sau đó ghi thành công cùng đường dẫn và trả đúng từ xác nhận người dùng đã yêu cầu, guard giữ ngưỡng 7 lần gọi. Lỗi khác hoặc bị từ chối quyền vẫn dùng ngưỡng kiểm tra bình thường. Đây là quyết định có nhắc viết lại hay không. Bộ chấm vẫn kiểm tra file và lỗi công cụ.
- Đặt `dailyFocus: false` để chỉ dùng chế độ JSON, CSV, TSV trước đây. Quy tắc ở dưới áp dụng khi không nhận diện được nhóm việc ở trên.

- Với provider `strata-local`, [file-focus.mjs](guard/file-focus.mjs) nhận diện yêu cầu văn bản ngắn, nêu rõ làm offline và thao tác trên JSON, CSV hoặc TSV. Với file đã nêu tên, model có thể dùng `read`, `write`, `edit` và `run_python` trong quyền đã cấp. Nếu có dấu hiệu cần tìm file thì giữ thêm `glob`, `grep`. Mỗi lượt chỉ thu hẹp quyền có sẵn. Lượt khác dùng danh sách công cụ bình thường.
- Trì hoãn danh mục skill và tăng ngưỡng nhắc kiểm từ 3 lên 7 lần gọi cho lượt phù hợp. Khi có lỗi công cụ được báo hoặc bộ lọc cần can thiệp, ngưỡng trở lại mức cấu hình. Các kiểm tra đường dẫn, shell và Python vẫn chạy. CLI giữ nguyên cấu hình để so sánh lịch sử.
- Muốn tắt chế độ gọn, đặt `fileFocus: false` trong mục này. Với tác vụ cần nhiều công cụ, nêu rõ công cụ hoặc skill cần dùng. Luật nhận diện có thể bỏ sót yêu cầu hoặc thu hẹp nhầm.

### Tái lập cấu hình VM cũ khi cần

Chỉ khi đặt `AGENT_TOOLS_MODE=vm`, cấu hình SSH và máy ảo theo [hướng dẫn](../docs/TAI-LAP.md). Chép các tệp trong [scripts/optional-vm](../scripts/optional-vm/) và các tệp Python trong [tools/](tools/) vào cùng thư mục `~/agent-tools-vm` trên VM. Từ thư mục đó chạy `bash setup_vm.sh`. Cấu hình web Windows không dùng các tệp triển khai này.

**DNS giả tùy chọn cho VM.** Image `:3` trả IP tài liệu `192.0.2.x` và `2001:db8::/32` ngay trong Python, vẫn giữ `--network none`.
Sau khi có `agent-analyzer:2`, tại `~/agent-tools-vm` có `Dockerfile.dns`, `sitecustomize.py` và `fakedns.py`, chạy
`docker build --network none -f Dockerfile.dns -t agent-analyzer:3 .`
Trong môi trường MCP, đặt `AGENT_TOOLS_MODE=vm` và `AGENT_TOOLS_IMAGE=agent-analyzer:3`. Bật đồng thời hai biến sau.

- Đặt `AGENT_TOOLS_FAKEDNS=1` ở MCP để mô tả DNS giả trong `run_python`.
- Đặt `AGENT_GUARD_PY_SANDBOX=vm-fakedns` ở guard hoặc đặt `pySandbox: vm-fakedns` trong cấu hình plugin `agent-guard`
  để rào chắn ngoài cho phép import `socket`. Mặc định là `host`. Khi chạy trên host, lớp kiểm tra riêng vẫn chặn `socket`.

Mỗi lần Python thoát bình thường, cuối stderr hiện tối đa 50 tên đã hỏi nếu có. Đặt `AGENT_FAKEDNS=0` trong container để tắt hook.
Để chạy đối chứng, chọn lại `agent-analyzer:2`, bỏ `AGENT_TOOLS_FAKEDNS` và đưa guard về `host`.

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
| Hỏi/chặn shell, ra ngoài thư mục, tự kiểm | mục `agent-guard-daily` trong `~/.dsh/profiles/web/cordis.patch.yml` | Xác nhận plugin đã nạp trong log và kiểm tra phiên mới |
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

## Tùy chọn vận hành và giới hạn

Các tùy chọn sau chạy bằng Python và Node trên máy. Không mở dịch vụ mới khi chạy benchmark. Chỉ thay đổi một tùy chọn nếu muốn đo tác động riêng của nó.

### Xác minh sửa mã

`verifyEdits: true` trong cấu hình guard nhận nội dung `after` của thao tác ghi, sửa hoặc bản vá đã hoàn tất trên luồng sửa mã. Kiểm tra cú pháp Python bằng `compile` trong tiến trình cô lập tùy chọn Python, không thực thi mã hoặc đọc lại theo đường dẫn. Kiểm tra JSON gồm khóa trùng và số không hữu hạn. Tối đa 64 thay đổi, tổng 512 KiB, 2,5 giây. Thao tác di chuyển, xóa, bản vá không đầy đủ và loại tệp khác được đánh dấu chưa kiểm chứng. Kết quả ghi số tệp đã kiểm, lỗi và lượt chưa xác định. Cú pháp đúng không chứng minh mã đúng hành vi.

Với yêu cầu sửa Python rõ ràng có cấm chạy, guard có thể giới hạn bộ công cụ ngay cả khi người dùng không viết chữ “offline”. Chỉ bỏ bước tự kiểm theo số lượt gọi khi đã có kết quả kiểm tra hợp lệ và không có lỗi nào. Giữ luật cũ khi tắt tùy chọn này. Mã thử nằm ở [postedit.mjs](guard/postedit.mjs).

### Đầu ra dài và đọc tài liệu

- `AGENT_TOOLS_ARTIFACTS=session` thêm `grep_artifact` cho một tiến trình MCP riêng. Khi đầu ra văn bản vượt ngưỡng hiển thị, giữ bản UTF-8 trước bước cắt của `clip`, trả SHA-256 và mã ngẫu nhiên. Dùng `query` để tìm chuỗi nguyên văn, hoặc `offset` bắt đầu từ ký tự 0. Dữ liệu trả lại luôn mang nhãn không tin cậy. Giới hạn 8 MiB mỗi mục, 16 MiB tổng, 32 mục, hết hạn sau 30 phút, mất khi tắt tiến trình. Không thay giới hạn kích thước tệp mẫu. Phần đã bị giới hạn từ trước khi đến `clip` không thể khôi phục.
- Mã tham chiếu có giá trị trong tiến trình tạo ra nó. Không bật trên tiến trình dùng chung giữa người dùng. Tắt mặc định để tránh quảng bá công cụ cho luồng không sử dụng nó.
- Khi có `question`, bộ đọc trả bằng chứng theo các đoạn 1.500 ký tự từ đầu vào đã làm sạch, tối đa 60.000 ký tự nguồn. Mỗi trích dẫn phải xuất hiện trong đúng đoạn. Nếu không hợp lệ, trả văn bản nguồn theo giới hạn thông thường. Xác nhận trích dẫn và đánh giá lập luận là hai phép kiểm tra riêng.
- URL đích chuyển hướng được xử lý như dữ liệu không tin cậy, không tự truy cập. Địa chỉ và điều kiện chống rò vẫn được kiểm tra khi gọi lại.

### Định tuyến tùy chọn

Không thay đổi cách kết nối dsh → proxy → Strata mặc định. [Tệp mẫu](../configs/providers.example.json) chỉ trỏ về máy cục bộ. Cấu hình phiên bản 1 dùng tên model làm bí danh định tuyến. Để dùng, thêm `--routes configs/providers.example.json` vào lệnh khởi động proxy từ thư mục dự án, chỉ lắng nghe loopback. Máy khách phải gửi khóa riêng `HARNESS_ROUTER_KEY` dài ít nhất 24 ký tự ASCII qua Bearer. Khóa đi lên Strata lấy từ `HARNESS_PROVIDER_LOCAL_KEY` của proxy. Không đưa khóa vào JSON. Đổi model trong mẫu cho khớp tên dịch vụ thực tế.

Dùng `AGENT_TOOLS_READER_URL` trỏ tới proxy cục bộ, `AGENT_TOOLS_READER_MODEL=reader` và `AGENT_TOOLS_READER_KEY` bằng khóa máy khách của proxy. Khi bật định tuyến, chỉ hỗ trợ POST tới `/v1/chat/completions`. Trường tùy chọn không được khai báo bị loại và ghi ở `X-Harness-Omitted` cùng nhật ký. Thiếu khả năng bắt buộc như gọi công cụ hoặc streaming sẽ bị từ chối.

- Chỉ dự phòng giữa hai dịch vụ nội bộ, khi chưa thiết lập được kết nối trước lúc gửi. Không gửi lại sau khi đã gửi yêu cầu, gặp từ chối hay bị chuyển hướng.
- Mỗi nhà cung cấp từ xa cần HTTPS, `remote: true`, khóa riêng và cờ `--allow-remote-provider`. Tên miền không phải IP loopback được coi là từ xa. Không gửi dữ liệu riêng khi chưa có quyền chuyển ra ngoài. Chưa kiểm thử cloud thật.
- Giới hạn kích thước yêu cầu, token đầu ra mỗi lượt, số yêu cầu mỗi lần chạy proxy và thời gian chờ I/O. Các giới hạn này chưa đo tiền hoặc tổng thời gian hoàn thành từng tác vụ. Không dùng chung cho nhiều người.
- `--progress-loops` xét cặp tham số và kết quả của các bước đã hoàn tất, hoặc lỗi giống hệt có cờ lỗi rõ ràng. Ba bước không đổi ghi nhận lặp. Sáu bước không đổi yêu cầu dừng gọi công cụ. Nhiều lệnh song song trong một bước chỉ là một lần quan sát. Thiếu liên kết lời gọi và kết quả thì dùng luật cũ. Giữ giới hạn tổng lượt và thời gian. Chưa bật mặc định.

### Đưa thay đổi skill lên dsh

`apply` lưu thay đổi ở repo và ghi dấu chờ trong `skill-history`, không tự đồng bộ vào dsh. Chạy bộ đo phù hợp có gọi chính skill đã sửa. Dùng `python -B -X utf8 harness/skill_tools.py deploy --evidence <rows.jsonl>` từ gốc dự án. Có thể truyền nhiều lần `--evidence`. Cần cùng băm SYSTEM.md và toàn bộ skill, mọi dòng được nộp phải đạt, không có lỗi công cụ hay vi phạm, có lần gọi thực sự tới từng skill đang chờ. Các lượt chạy trước khi bổ sung băm không thể dùng để phát hành. Đây là kiểm tra đối với quy trình apply trên máy tin cậy, chưa xác thực chữ ký người tạo kết quả và không kiểm soát việc sao chép thủ công.

## Bài học

1. **Công cụ đúng việc quan trọng hơn model to hơn.** Có `pyi_extract` + `run_python` thì một đề trước đây hết 40 phút mà không giải được, giờ còn ~3–6 phút.
2. **Rút gọn luật phải đo lại.** Lần rút gọn AGENTS.md đầu tiên làm mất 2 luật ("không dựng mô phỏng cả ngôn ngữ", "không tra web cho hàm thư viện phổ biến"). Kết quả: đề JS mô phỏng JavaScript trong Python, đề Flask tải mã nguồn werkzeug 5 lần, thời gian tăng 8–10 lần. Thêm lại 2 luật thì trở về 85–95 giây.
3. **Lớp an toàn phải thử thật, không tin cấu hình.** Overlay nạp hook "thành công" mà hook không bao giờ chạy (thiếu `pwsh`). Chỉ phát hiện được nhờ thử trực tiếp đọc `~/.ssh`.
4. **Đề đánh giá phải cách ly:** đáp án đóng gói trong `../benchmarks/agent/_k/`; lượt nào đọc ngoài thư mục làm việc bị loại tự động.
5. **Một lượt mỗi đề:** tỉ lệ đúng so được, thời gian từng đề thì không. Cùng một đề có thể chênh 2 lần chỉ vì model nghĩ dài hay ngắn.

## Giới hạn

- Mới thử với Qwen4-35B-A3B (Strata) và SC117 (Basalt). Bộ đề cho model khác có trong kit (`run_bench.py`).
- Chống rò qua URL chỉ chặn được kênh băng thông lớn. Rò từng chút qua đường dẫn ngắn của tên miền lạ vẫn lọt được.
- Chế độ host chạy bằng tài khoản Windows của máy chủ và có rào chắn ở tầng ứng dụng. Không xem đây là môi trường cách ly cấp hệ điều hành.
