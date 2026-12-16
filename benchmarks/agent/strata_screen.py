"""Đo nhanh tốc độ các biến thể cấu hình Strata (mỗi biến thể: khởi động lại, làm ấm, đo 3 độ dài ngữ cảnh × 2 lần).

    python -X utf8 benchmarks/agent/strata_screen.py --new C:/.../Strata-0232 --py C:/.../python.exe --out screen-0232

Biến thể = cấu hình gốc (<new>/strata-qwen4.json) + thêm args / env / khóa cấu hình. Số đo lấy từ dòng log của engine
("prompt N tokens = R reused + F read in X ms (… tok/s), G generated in Y ms (… tok/s), drafts accepted a of b").
Cuối cùng khởi động lại Strata với cấu hình gốc. Không in khóa API.
"""
import argparse, copy, json, os, re, statistics, subprocess, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
KEY = os.environ.get("STRATA_API_KEY", "")

VARIANTS = {                      # mỗi biến thể chỉ khác A một điểm; "user_args" thay cờ cùng tên trong args (user_args.merge)
    "A":            {},
    "ctx128k":      {"keys": {"user_args": ["--max-context", "131072"]}},     # chi phí cố định của 512K (VRAM ~576 MiB)
    "speccost":     {"env": {"STRATA_SPEC_COST": "1"}},                       # tự học độ dài đoán theo chi phí
    "devplan":      {"env": {"STRATA_VERIFY_DEVICE_PLAN": "1"}},              # GPU tự lập kế hoạch nhóm expert đủ trên VRAM
    "pciebal":      {"env": {"STRATA_PCIE_BALANCE": "1"}},
    "mtpwin8k":     {"keys": {"user_args": ["--mtp-window", "8192"]}},
    "kvfast":       {"env": {"STRATA_KV_STREAM_FAST": "1"}},
    "longctx64k":   {"keys": {"user_args": ["--spec-long-ctx", "65536"]}},
    "vocab2tier":   {"env": {"STRATA_MTP_2TIER_VOCAB": "1"}},
}
PARA = ("Nhật ký hệ thống ghi nhận tiến trình dịch vụ khởi động, nạp cấu hình, kết nối cơ sở dữ liệu và mở cổng lắng nghe. "
        "Sau đó bộ lập lịch chạy các tác vụ định kỳ, ghi số liệu và dọn tệp tạm. ")
PAT = re.compile(r"prompt (\d+) tokens = (\d+) reused \+ (\d+) read in (\d+) ms \(([\d.]+) tok/s\), (\d+) generated in (\d+) ms "
                 r"\(([\d.]+) tok/s\)(?:, drafts accepted (\d+) of (\d+))?")


def log(out, msg):
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with (out / "screen.log").open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def up(t=5):
    try:
        urllib.request.urlopen("http://127.0.0.1:8087/health", timeout=t).read(10); return True
    except Exception:
        return False


def server_pids():
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -match 'serve/server.py' "
          "-and $_.CommandLine -match '--port 8087' } | ForEach-Object { $_.ProcessId }")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    return [int(x) for x in r.stdout.split() if x.strip().isdigit()]


def stop_server():
    for p in server_pids():
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p)], capture_output=True)
    for _ in range(60):
        if not up(2):
            break
        time.sleep(2)
    time.sleep(10)


def start_server(py, new, cfg, out, tag):
    line = (f'cmd.exe /c ""{py}" -X utf8 serve/server.py --engine strata --config "{cfg}" '
            f'--host 127.0.0.1 --port 8087 > "{out / ("server-" + tag + ".out")}" 2>&1"')
    ps = ("$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$env:SL; CurrentDirectory=$env:SD}; "
          "\"$($r.ReturnValue) $($r.ProcessId)\"")
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                   env=dict(os.environ, SL=line, SD=str(Path(new) / "terminal")))
    t0 = time.time()
    while not up(5):
        if time.time() - t0 > 60 and not server_pids():
            return None
        if time.time() - t0 > 1800:
            return None
        time.sleep(5)
    return time.time() - t0


def chat(content, max_tokens, timeout=3600):
    body = {"model": "x", "messages": [{"role": "user", "content": content}], "max_tokens": max_tokens,
            "temperature": 0, "reasoning_effort": "none"}
    req = urllib.request.Request("http://127.0.0.1:8087/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def last_stat(logf, start_size):
    with open(logf, "rb") as f:
        f.seek(start_size)
        text = f.read().decode("utf-8", "replace")
    m = PAT.findall(text)
    return m[-1] if m else None


def probe(logf, nonce, ctx_paras, gen):
    size = os.path.getsize(logf) if os.path.exists(logf) else 0
    ask = "Viết bài văn dài khoảng 900 từ về lịch sử Hà Nội, không dùng gạch đầu dòng."
    content = f"[{nonce}] " + (PARA * ctx_paras + "\n\nBỏ qua đoạn nhật ký trên. " if ctx_paras else "") + ask
    chat(content, gen)
    time.sleep(1)
    s = last_stat(logf, size)
    if not s:
        return None
    pt, reused, read, rms, rtps, g, gms, gtps, acc, tot = s
    return {"prompt": int(pt), "read": int(read), "read_tps": float(rtps), "gen": int(g), "gen_tps": float(gtps),
            "acc": (int(acc) / int(tot)) if acc and tot and int(tot) else None}


def run_variant(a, out, name, spec, base):
    cfg = copy.deepcopy(base)
    cfg["args"] = list(cfg["args"]) + spec.get("args", [])
    if spec.get("env"):
        cfg["env"] = {**cfg.get("env", {}), **spec["env"]}
    for k, v in spec.get("keys", {}).items():
        cfg[k] = v
    cfg["log"] = str(out / f"engine-{name}.log")
    p = out / f"cfg-{name}.json"
    p.write_text(json.dumps(cfg, indent=1, ensure_ascii=False), encoding="utf-8")
    stop_server()
    t = start_server(a.py, a.new, p, out, name)
    if t is None:
        log(out, f"{name}: KHÔNG KHỞI ĐỘNG ĐƯỢC (xem server-{name}.out)"); return None
    log(out, f"{name}: sẵn sàng sau {t:.0f} s")
    logf = cfg["log"]
    try:
        probe(logf, f"warm-{name}-{time.time_ns()}", 40, 256)              # làm ấm
        res = {}
        for label, paras, gen in (("ctx0", 0, 1024), ("ctx16k", 330, 512), ("ctx120k", 2450, 512)):
            rs = [probe(logf, f"{name}-{label}-{i}-{time.time_ns()}", paras, gen) for i in range(a.reps)]
            rs = [r for r in rs if r]
            res[label] = rs
            if rs:
                log(out, f"{name} {label}: prompt {rs[0]['prompt']} · đọc {statistics.median(r['read_tps'] for r in rs):.0f} tok/s · "
                         f"viết {statistics.median(r['gen_tps'] for r in rs):.1f} tok/s · nhận draft "
                         f"{statistics.median((r['acc'] or 0) for r in rs):.2f} · n={len(rs)}")
        return res
    except Exception as e:
        log(out, f"{name}: LỖI {e}")
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--new", required=True)
    ap.add_argument("--py", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--variants", nargs="*", default=[])
    a = ap.parse_args()
    out = ROOT / "results" / "local" / "agent" / a.out
    out.mkdir(parents=True, exist_ok=True)
    base_path = Path(a.new) / "strata-qwen4.json"
    base = json.loads(base_path.read_text(encoding="utf-8"))
    names = a.variants or list(VARIANTS)
    order = ["A"] + [n for n in names if n != "A"] + ["A"]                  # A đầu và cuối: đo độ trôi
    log(out, f"BẮT ĐẦU · thứ tự {order}")
    allres = {}
    for i, n in enumerate(order):
        key = n if n not in allres else f"{n}#2"
        allres[key] = run_variant(a, out, key.replace("#", "_"), VARIANTS[n], base)
        (out / "screen.json").write_text(json.dumps(allres, indent=1), encoding="utf-8")
    log(out, "khôi phục cấu hình gốc")
    stop_server()
    t = start_server(a.py, a.new, base_path, out, "base")
    log(out, f"cấu hình gốc {'sẵn sàng sau %.0f s' % t if t else 'KHÔNG LÊN'}")
    # bảng
    L = ["| Biến thể | đọc 16K tok/s | viết ctx0 | viết ctx16K | đọc 120K tok/s | viết ctx120K | nhận draft ctx0 |", "|---|---|---|---|---|---|---|"]
    med = lambda rs, k: statistics.median(r[k] for r in rs) if rs else float("nan")
    for k, res in allres.items():
        if not res:
            L.append(f"| {k} | lỗi | | | | | |"); continue
        L.append(f"| {k} | {med(res['ctx16k'], 'read_tps'):.0f} | {med(res['ctx0'], 'gen_tps'):.1f} | {med(res['ctx16k'], 'gen_tps'):.1f} | "
                 f"{med(res['ctx120k'], 'read_tps'):.0f} | {med(res['ctx120k'], 'gen_tps'):.1f} | "
                 f"{statistics.median((r['acc'] or 0) for r in res['ctx0']) if res['ctx0'] else float('nan'):.2f} |")
    (out / "BAO-CAO.md").write_text("# Đo tốc độ biến thể Strata 0.2.32\n\n" + "\n".join(L) + "\n", encoding="utf-8")
    log(out, "SCREEN_DONE")


if __name__ == "__main__":
    main()
