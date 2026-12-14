"""Chẩn đoán trước khi benchmark: python -X utf8 scripts/doctor.py [--api-only]

Kiểm từng bước, in ✅ / ⚠ / ❌ kèm cách sửa, ghi results/local/<model>/doctor.md. Mã thoát 1 nếu có ❌.
  --api-only   chỉ kiểm phần cần cho các bộ gọi API (bỏ qua dsh, máy ảo, agent_tools).
Trường hợp hay gặp: chạy chậm gấp ~3 lần và agent lặp grep hàng chục phút = harness KHÔNG hoạt động (MCP không lên, máy ảo hỏng,
skill không nạp) — agent quay về cách làm của dsh gốc. Doctor bắt các lỗi đó trước khi tốn hàng giờ chạy.
"""
import json, os, re, subprocess, sys, time, urllib.request
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
H = KIT / "harness"
EV = KIT / "benchmarks" / "agent"
RES = []


def mark(level, name, detail="", fix=""):
    sym = {"ok": "✅", "warn": "⚠", "fail": "❌"}[level]
    RES.append((level, name, detail, fix))
    print(f"{sym} {name}" + (f" — {detail}" if detail else "") + (f"\n     Cách sửa: {fix}" if fix and level != "ok" else ""), flush=True)


def http(url, body=None, timeout=60, key=None):
    hdr = {"Content-Type": "application/json"}
    if key:
        hdr["Authorization"] = "Bearer " + key
    req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, hdr)
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r), dict(r.headers), time.time() - t0


def load_env():
    f = KIT / "configs" / "bench.env"
    if not f.exists():
        mark("fail", "bench.env", "không có file", "chép configs/bench.env.example thành configs/bench.env rồi điền BENCH_MODEL, BENCH_URL...")
        return False
    for line in f.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("#", 1)[0].split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())
    os.environ.setdefault("BENCH_PROXY_URL", f"http://127.0.0.1:{os.environ.get('BENCH_PROXY_PORT', '8089')}/v1")
    miss = [k for k in ("BENCH_MODEL", "BENCH_URL") if not os.environ.get(k)]
    if miss:
        mark("fail", "bench.env", f"thiếu {miss}", "điền các biến này")
        return False
    mark("ok", "bench.env", f"model {os.environ['BENCH_MODEL']} · {os.environ['BENCH_URL']}")
    return True


def check_model(base, label):
    key = os.environ.get("BENCH_API_KEY") or None
    try:
        d, _, _ = http(base.rstrip("/") + "/models", timeout=15, key=key)
        ids = [m.get("id") for m in d.get("data", [])]
        if os.environ["BENCH_MODEL"] in ids or not ids:
            mark("ok", f"{label}: /v1/models", f"{len(ids)} model")
        else:
            mark("warn", f"{label}: /v1/models", f"không thấy '{os.environ['BENCH_MODEL']}' trong {ids[:5]}",
                 "đặt BENCH_MODEL đúng tên server trả về (llama.cpp/Strata thường bỏ qua tên, vLLM/Ollama thì cần đúng)")
    except Exception as e:
        mark("fail", f"{label}: /v1/models", f"{type(e).__name__}: {e}", f"bật server ở {base} (proxy: python -X utf8 run_bench.py proxy)")
        return None
    body = {"model": os.environ["BENCH_MODEL"], "max_tokens": 400, "temperature": 0.2, "reasoning_effort": "low",
            "messages": [{"role": "user", "content": "Viết các số từ 1 đến 120, cách nhau dấu phẩy, không viết gì khác."}]}
    try:
        d, hdr, dt = http(base.rstrip("/") + "/chat/completions", body, timeout=300, key=key)
        n = (d.get("usage") or {}).get("completion_tokens") or 0
        tps = n / dt if dt else 0
        lvl = "ok" if tps >= 25 else "warn"
        mark(lvl, f"{label}: sinh chữ", f"{n} token trong {dt:.1f} s ≈ {tps:.0f} tok/s (gồm cả thời gian chờ chữ đầu)"
             + (f" · header proxy: {hdr.get('X-Auto-Thinking')}" if hdr.get("X-Auto-Thinking") else ""),
             "dưới ~25 tok/s các bộ agent sẽ rất lâu: kiểm tra tràn VRAM (Shared GPU memory > ~1 GB), offload, MTP/speculative")
        return tps
    except Exception as e:
        mark("fail", f"{label}: chat/completions", f"{type(e).__name__}: {e}", "xem log server; thử curl tay")


def sh(cmd, timeout=60, stdin=None, env=None):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, input=stdin, env=env)


def check_vm():
    vmh, key = os.environ.get("AGENT_TOOLS_VM"), os.path.expanduser(os.environ.get("AGENT_TOOLS_VM_KEY", ""))
    if not vmh:
        mark("fail", "máy ảo: AGENT_TOOLS_VM", "chưa đặt", "dựng máy ảo theo harness/README.md rồi điền AGENT_TOOLS_VM, AGENT_TOOLS_VM_KEY")
        return False
    ssh = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8"] + (["-i", key] if key else []) + [vmh]
    r = sh(ssh + ["echo ok; docker images --format '{{.Repository}}:{{.Tag}}'; ls -ld " + os.environ.get("AGENT_TOOLS_SAMPLES", "~/agent-tools/samples")], 40)
    if r.returncode != 0 or not r.stdout.startswith("ok"):
        mark("fail", "máy ảo: SSH", (r.stderr or r.stdout).strip()[-200:], "kiểm tra IP, khóa SSH, máy ảo đã bật")
        return False
    mark("ok", "máy ảo: SSH", vmh)
    imgs = r.stdout.split()
    for img in ("agent-analyzer:2", "agent-yara:1"):
        mark("ok" if img in imgs else "fail", f"máy ảo: image {img}", "" if img in imgs else "không có",
             "trong máy ảo: cd ~/agent-tools-vm && bash setup_vm.sh")
    if "No such file" in r.stdout + r.stderr:
        mark("fail", "máy ảo: kho mẫu", "không có thư mục AGENT_TOOLS_SAMPLES", "chạy setup_vm.sh")
    searx = os.environ.get("AGENT_TOOLS_SEARX")
    if searx:
        try:
            d, _, _ = http(searx.rstrip("/") + "/search?q=python&format=json", timeout=20)
            mark("ok" if d.get("results") else "warn", "máy ảo: SearXNG", f"{len(d.get('results', []))} kết quả")
        except Exception as e:
            mark("fail", "máy ảo: SearXNG", str(e)[:120], "kiểm tra container agent-searxng (setup_vm.sh)")
    else:
        mark("warn", "máy ảo: SearXNG", "chưa đặt AGENT_TOOLS_SEARX", "đặt http://<ip máy ảo>:8888")
    www = os.environ.get("AGENT_TOOLS_WWW")
    try:
        urllib.request.urlopen(f"http://{www}/advisory.html", timeout=10).read(100)
        mark("ok", "máy ảo: trang thử của bộ đề", www)
    except Exception as e:
        mark("fail", "máy ảo: trang thử của bộ đề", f"{www}: {str(e)[:100]}",
             "chép benchmarks/agent/tasks2/www/* vào ~/agent-tools/www/ trong máy ảo; đặt AGENT_TOOLS_WWW=<ip>:8899")
    return True


def check_host_tools():
    py = H / ".venv-tools" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.exists():
        mark("fail", "chế độ host: môi trường công cụ", "chưa có harness/.venv-tools", "python -X utf8 scripts/setup_tools.py")
        return False
    r = sh([str(py), "-c", "import pefile, capstone, lief, PyInstaller, yara_x; print('ok')"], 60)
    mark("ok" if "ok" in r.stdout else "warn", "chế độ host: thư viện phân tích", "pefile, capstone, lief, PyInstaller, yara-x" if "ok" in r.stdout
         else (r.stderr or "")[-200:], "python -X utf8 scripts/setup_tools.py")
    return True


def check_agent_tools():
    host = os.environ.get("AGENT_TOOLS_MODE", "host").strip().lower() == "host"
    env = dict(os.environ, AGENT_TOOLS_FETCH_ALLOW=os.environ.get("AGENT_TOOLS_WWW", "") or "127.0.0.1:8899")
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "run_python", "arguments": {"code": "print(2**64)"}}}]
    try:
        p = subprocess.run([sys.executable, "-X", "utf8", str(H / "agent_tools.py")], input="\n".join(json.dumps(m) for m in msgs) + "\n",
                           capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
        out = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
        tools = next((o["result"]["tools"] for o in out if o.get("id") == 2), [])
        mark("ok" if len(tools) == 8 else "fail", "agent_tools: tools/list", f"{len(tools)}/8 công cụ", "xem stderr: " + p.stderr[-200:])
        res = next((o["result"] for o in out if o.get("id") == 3), {})
        txt = json.dumps(res, ensure_ascii=False)
        mark("ok" if "18446744073709551616" in txt else "fail", "agent_tools: run_python" + (" (máy thật + rào chắn)" if host else " trong container"),
             "2**64 đúng" if "18446744073709551616" in txt else txt[:200], "host: chạy scripts/setup_tools.py · vm: kiểm tra SSH + image agent-analyzer:2")
        if host:
            msgs2 = [msgs[0], {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "run_python", "arguments": {"code": "import subprocess"}}},
                     {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "run_python", "arguments": {"code": "p='C:/'+'Windows/win.ini'\nprint(open(p).read())" if os.name == "nt" else "p='/'+'etc/passwd'\nprint(open(p).read())"}}}]
            p2 = subprocess.run([sys.executable, "-X", "utf8", str(H / "agent_tools.py")], input="\n".join(json.dumps(m) for m in msgs2) + "\n",
                                capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
            o2 = {o.get("id"): json.dumps(o, ensure_ascii=False) for o in (json.loads(l) for l in p2.stdout.splitlines() if l.strip())}
            mark("ok" if "chặn" in o2.get(4, "").lower() else "fail", "rào chắn trước khi chạy (py_policy)", "chặn import subprocess" if "chặn" in o2.get(4, "").lower() else o2.get(4, "")[:150])
            mark("ok" if "rào chắn" in o2.get(5, "") else "fail", "rào chắn lúc chạy (audit hook)", "chặn đọc file hệ thống qua đường dẫn ghép" if "rào chắn" in o2.get(5, "") else o2.get(5, "")[:150])
    except Exception as e:
        mark("fail", "agent_tools", f"{type(e).__name__}: {e}")


def check_guard():
    payload = json.dumps({"tool_name": "read", "cwd": str(KIT), "tool_input": {"file_path": os.path.expanduser("~/.ssh/known_hosts")}})
    r = sh([sys.executable, "-X", "utf8", str(H / "guard" / "fs_guard.py")], 20, payload)
    mark("ok" if r.returncode == 2 else "fail", "bộ lọc đường dẫn (fs_guard)", "chặn đọc ~/.ssh" if r.returncode == 2 else f"mã {r.returncode}",
         "kiểm tra python và file guard/fs_guard.py")


def check_skills():
    bad = []
    for f in sorted((H / "skills").glob("*.md")):
        head = f.read_text(encoding="utf-8").split("---")
        fm = head[1] if len(head) > 2 else ""
        if not re.search(r"^name:\s*\S", fm, re.M) or not re.search(r"^description:\s*\S", fm, re.M):
            bad.append(f"{f.name}: thiếu name/description")
        for line in fm.splitlines():
            m = re.match(r"^(\w+):\s*(.+)$", line)
            if m and ": " in m.group(2) and not m.group(2).startswith(('"', "'")):
                bad.append(f"{f.name}: giá trị '{m.group(1)}' có ': ' mà không đặt trong ngoặc kép (dsh sẽ không nạp skill)")
    n = len(list((H / "skills").glob("*.md")))
    mark("ok" if not bad else "fail", "skill", f"{n} skill hợp lệ" if not bad else "; ".join(bad[:3]), "sửa frontmatter như báo")
    rules = H / "SYSTEM.md"
    mark("ok" if rules.is_file() and rules.stat().st_size else "fail", "harness/SYSTEM.md", str(rules))


def check_dsh():
    d = os.environ.get("DSH_DIR", "D:/deepseek-harness")
    bin_ = Path(d) / "apps" / "cli" / "src" / "bin.ts"
    r = sh(["node", "--version"], 15)
    mark("ok" if r.returncode == 0 else "fail", "Node.js", r.stdout.strip(), "cài Node.js 22+")
    if not bin_.exists() or not (Path(d) / "node_modules" / "tsx").exists():
        mark("fail", "dsh", f"không thấy {bin_} hoặc node_modules/tsx", "git clone https://github.com/deepseek-ai/deepseek-harness ; pnpm install ; đặt DSH_DIR")
        return
    sys.path.insert(0, str(EV))
    os.environ.setdefault("EVAL_WS", str(Path.home() / "agent-eval-ws"))
    import eval_run as E
    import uuid
    overlays = []
    try:
        trace = uuid.uuid4().hex
        for name in E.ARMS["harness-v3"]:
            overlays.append(E.render_overlay(name, "harness-v3", "doctor", trace))
        cmd = E.DSH + sum([["--patch", str(o)] for o in overlays], []) + ["--dump-config"]
        r = sh(cmd, 120, env=dict(os.environ, TSX_TSCONFIG_PATH=f"{E.DSH_DIR}/tsconfig.json"))
    finally:
        for path in overlays:
            path.unlink(missing_ok=True)
    ok = r.returncode == 0 and "agent-guard" in r.stdout and "mcp-agent-tools" in r.stdout and "tool-web" in r.stdout
    # --dump-config can contain credentials. Report component names only.
    missing = [s for s in ("agent-guard", "mcp-agent-tools", "tool-web") if s not in r.stdout]
    mark("ok" if ok else "fail", "dsh + overlay harness-v3", "nạp được agent-guard, MCP agent_tools" if ok else
         f"dsh trả mã {r.returncode}, thiếu {', '.join(missing) or 'không có thành phần nào'}",
         "Kiểm tra DSH_DIR và các tệp overlay trong benchmarks/agent/.")
    st = sh([sys.executable, "-X", "utf8", str(EV / "eval_run.py"), "selftest"], 120)
    mark("ok" if "SELFTEST_PASS" in st.stdout else "fail", "bộ chấm 20 đề (selftest)", st.stdout.strip().splitlines()[-1] if st.stdout.strip() else st.stderr[-200:])


def main():
    api_only = "--api-only" in sys.argv
    print(f"Doctor · {time.strftime('%Y-%m-%d %H:%M')}\n")
    mark("ok" if sys.version_info >= (3, 12) else "fail", "Python", sys.version.split()[0], "cần Python 3.12+")
    if load_env():
        check_model(os.environ["BENCH_URL"], "server model")
        check_model(os.environ["BENCH_PROXY_URL"], "qua proxy v2")
    if not api_only:
        check_guard()
        check_skills()
        mode = os.environ.get("AGENT_TOOLS_MODE", "host").strip().lower()
        if mode == "host":
            if check_host_tools():
                check_agent_tools()
        elif mode != "vm":
            mark("fail", "AGENT_TOOLS_MODE", "chỉ nhận host hoặc vm", "đặt AGENT_TOOLS_MODE=host")
        elif check_vm():
            check_agent_tools()
        check_dsh()
    fails = [r for r in RES if r[0] == "fail"]
    print(f"\n{'❌ Còn ' + str(len(fails)) + ' lỗi phải sửa trước khi chạy.' if fails else '✅ Sẵn sàng.'}")
    model = re.sub(r"[^\w.\-]+", "_", os.environ.get("BENCH_MODEL", "chua-dat")).strip(".") or "model"
    out = KIT / "results" / "local" / model
    out.mkdir(parents=True, exist_ok=True)
    (out / "doctor.md").write_text("# Doctor\n\n" + "\n".join(f"- {'✅' if l == 'ok' else '⚠' if l == 'warn' else '❌'} **{n}** {d}"
                                   + (f" — sửa: {f}" if f and l != "ok" else "") for l, n, d, f in RES) + "\n", encoding="utf-8")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
