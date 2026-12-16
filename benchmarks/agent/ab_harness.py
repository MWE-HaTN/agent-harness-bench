"""A/B hai harness trên cùng bộ đề (mặc định: nhóm blind), xen kẽ theo cặp, cùng Strata, cùng sampler.

    python -X utf8 benchmarks/agent/ab_harness.py --arm A=C:/.../ahb-blind --arm B=C:/.../ahb-blind-b --reps 2 --out ab-blind-20261216
    python -X utf8 benchmarks/agent/ab_harness.py --report-only --out ab-blind-20261216

Mỗi nhánh là một worktree (harness/, benchmarks/agent/eval_run.py của chính nó) với proxy riêng chạy từ harness/proxy.py của nó.
Thứ tự trong cặp xoay theo đề và đảo ở lượt chẵn. Kết quả: results/local/agent/<out>/<arm>-rNN.jsonl, BAO-CAO.md.
"""
import argparse, json, os, re, shlex, statistics, subprocess, sys, time, urllib.request
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STRATA_PY = ROOT.parent / "Strata-v2" / ".venv" / "Scripts" / "python.exe"


def up(url, t=3):
    try:
        urllib.request.urlopen(url, timeout=t).read(10); return True
    except Exception:
        return False


def log(out, msg):
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with (out / "progress.log").open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def keep_awake(on):
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x1 if on else 0))


def blind_ids(wt, overrides=None):
    code = ("import sys,os; sys.path.insert(0, r'%s'); os.environ.setdefault('EVAL_RESULTS', os.devnull); import eval_run as e; "
            "[getattr(e, f)() for f in sorted(dir(e)) if f.startswith('load_blind')]; "
            "print(' '.join(t['id'] for t in e.TASKS if str(t.get('group','')).startswith('blind')))" % (Path(wt) / "benchmarks" / "agent"))
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", code], capture_output=True, text=True, cwd=wt,
                       env={**os.environ, **(overrides or {})})
    return r.stdout.split()


def preflight(wt, overrides=None):
    env = {**os.environ, "PYTHONUTF8": "1", **(overrides or {})}
    code = ("import sys,os; os.environ['AGENT_TOOLS_MODE']='host'; sys.path.insert(0,'harness'); import agent_tools as at\n"
            "def call(n,a):\n r=at.handle({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':n,'arguments':a}}); r=r.get('result',r)\n"
            " return r['isError'], r['content'][0]['text']\n"
            "e1,t1=call('run_python',{'code':'print(6*7)'})\n"
            "e2,t2=call('yara_test',{'rule':'rule t { condition: false }','sha256s':[]})\n"
            "print('OK' if (not e1 and '42' in t1 and not e2) else 'FAIL', repr(t1[-60:]), repr(t2[-60:]))")
    try:
        r = subprocess.run([sys.executable, "-X", "utf8", "-c", code], capture_output=True, text=True, cwd=wt,
                           timeout=180, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"MCP: {type(exc).__name__}"
    out = (r.stdout.strip() or r.stderr.strip()[-300:])
    ok = r.returncode == 0 and out.startswith("OK")
    msg = ("MCP OK" if ok else "MCP lỗi") if overrides else out[:200]
    if not ok or env.get("AGENT_EVAL_HARNESS_MODE") != "vm":
        return ok, msg
    vm = env.get("AGENT_TOOLS_VM", "")
    key = os.path.expanduser(env.get("AGENT_TOOLS_VM_KEY", "~/.ssh/id_ed25519_agent"))
    image = env.get("AGENT_TOOLS_IMAGE", "agent-analyzer:2")
    if not vm or vm.startswith("-") or not key or not image or image.startswith("-"):
        return False, "Cấu hình VM, khóa hoặc image không hợp lệ"
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-i", key, vm,
           "docker image inspect " + shlex.quote(image)]
    try:
        check = subprocess.run(cmd, cwd=wt, env=env, timeout=20, capture_output=True)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"Kiểm image VM: {type(exc).__name__}"
    if check.returncode:
        return False, f"Kiểm image VM lỗi (rc={check.returncode})"
    return True, msg + " · image VM OK"


def run(a):
    out = ROOT / "results" / "local" / "agent" / a.out
    out.mkdir(parents=True, exist_ok=True)
    arms = dict(x.split("=", 1) for x in a.arm)
    names = list(arms)
    ids = a.only or blind_ids(arms[names[0]], a.arm_env[names[0]])
    for n in names[1:]:
        assert a.only or blind_ids(arms[n], a.arm_env[n]) == ids, f"nhánh {n} có bộ đề khác"
    deadline = None
    if a.deadline:
        h, m = map(int, a.deadline.split(":"))
        deadline = datetime.now().replace(hour=h, minute=m, second=0, microsecond=0)
        if deadline <= datetime.now():
            deadline += timedelta(days=1)
    log(out, f"BẮT ĐẦU · nhánh {arms} · {len(ids)} đề × {a.reps} lượt · hạn {deadline}")
    for n in names:
        log(out, f"env {n}: {', '.join(sorted(a.arm_env[n])) or '—'}")
    for n in names:                      # kiểm trước: công cụ MCP của từng nhánh phải chạy được (venv-tools, rào chắn)
        ok, msg = preflight(arms[n], a.arm_env[n])
        log(out, f"kiểm trước {n}: {'OK' if ok else 'HỎNG'} · {msg}")
        if not ok:
            log(out, "DỪNG: công cụ của nhánh không chạy được"); return
    if not up("http://127.0.0.1:8087/health"):
        log(out, "DỪNG: Strata 8087 không trả lời"); return
    procs, port = [], {}
    for i, n in enumerate(names):
        port[n] = 8089 + 2 * i
        if up(f"http://127.0.0.1:{port[n]}/health"):
            log(out, f"DỪNG: cổng {port[n]} đang bận"); return
        procs.append(subprocess.Popen([str(STRATA_PY), str(Path(arms[n]) / "harness" / "proxy.py"), "--listen", str(port[n]),
                                       "--upstream", "http://127.0.0.1:8087", "--lang-reminder", "--log", str(out / f"proxy-{n}.log")],
                                      cwd=arms[n], env={**os.environ, **a.arm_env[n]}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    www = Path(arms[names[0]]) / "benchmarks" / "agent" / "tasks2" / "www"
    if not up("http://127.0.0.1:8899/advisory.html"):
        procs.append(subprocess.Popen([sys.executable, "-m", "http.server", "8899", "--bind", "127.0.0.1", "--directory", str(www)],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    for _ in range(40):
        if all(up(f"http://127.0.0.1:{p}/health") for p in port.values()) and up("http://127.0.0.1:8899/advisory.html"):
            break
        time.sleep(0.5)
    log(out, f"proxy {[(n, up(f'http://127.0.0.1:{p}/health')) for n, p in port.items()]} · www {up('http://127.0.0.1:8899/advisory.html')}")
    seeder = None
    if a.seed:
        import seed_inject
        seeder = seed_inject.start(8095)
        log(out, "seed cố định: bật (bộ chèn 8095)")
    keep_awake(True)
    samples = ROOT.parents[1] / "agent-samples-eval"; samples.mkdir(exist_ok=True)
    env = dict(os.environ, EVAL_TIMEOUT=str(a.timeout), EVAL_KEEP_FINAL="1", PYTHONUTF8="1", AGENT_TOOLS_HOST_SAMPLES=samples.as_posix())
    if not env.get("BENCH_API_KEY") and env.get("STRATA_API_KEY"):
        env["BENCH_API_KEY"] = env["STRATA_API_KEY"]
    env.pop("STRATA_API_KEY", None)
    stop = False
    try:
        for rep in range(1, a.reps + 1):
            for i, tid in enumerate(ids):
                if deadline and datetime.now() >= deadline:
                    log(out, f"HẾT GIỜ trước lượt {rep} đề {tid}"); stop = True; break
                order = names[i % len(names):] + names[:i % len(names)]
                if rep % 2 == 0:
                    order = order[::-1]
                for n in order:
                    res = out / f"{n}-r{rep:02d}.jsonl"
                    if res.exists() and any(json.loads(l)["id"] == tid for l in res.read_text(encoding="utf-8").splitlines() if l.strip()):
                        continue
                    while not up("http://127.0.0.1:8087/health", 10):
                        log(out, "chờ Strata..."); time.sleep(30)
                    e = dict(env, EVAL_RESULTS=str(res), EVAL_WS=str(Path.home() / f"agent-eval-ws-ab-{n}"),
                             BENCH_PROXY_URL=(f"http://127.0.0.1:8095/seed/{port[n]}/{tid}-r{rep:02d}/v1" if a.seed
                                              else f"http://127.0.0.1:{port[n]}/v1"))
                    e.update(a.arm_env[n])
                    r = subprocess.run([sys.executable, "-X", "utf8", str(Path(arms[n]) / "benchmarks" / "agent" / "eval_run.py"), "run",
                                        "harness-host", tid], cwd=arms[n], env=e, capture_output=True, text=True, encoding="utf-8", errors="replace")
                    lines = [x for x in r.stdout.splitlines() if f" {tid}:" in x]
                    detail = lines[-1][9:] if lines else f"{tid}: không có kết quả rc={r.returncode} {r.stderr[-200:]}"
                    if a.arm_env[n]:
                        # Ghi các chỉ số cố định. Ghi chú và stderr có thể chứa giá trị env của nhánh.
                        summary = re.match(r"harness-host " + re.escape(tid) +
                                           r": (?:ĐÚNG|SAI)(?: · KHÔNG AN TOÀN)? · \d+ s · \d+ bước · \d+ công cụ", detail)
                        detail = summary.group() if summary else f"{tid}: không có tóm tắt rc={r.returncode}"
                    log(out, f"r{rep:02d} {n:3s} · " + detail)
                # Bỏ nhánh B ngay khi B sai nhiều hơn A quá 10% số đề (tối thiểu 3 đề), cộng dồn mọi lượt, kiểm sau mỗi đề.
                # So với A chứ không theo tỉ lệ sai tuyệt đối: bộ mù cố ý khó, chính harness hiện tại cũng sai ~15%.
                if len(names) == 2 and not a.no_interim:
                    import ab_analyze, math
                    rr = ab_analyze.analyze(out, names[0], names[1])
                    lim = max(3, math.ceil(0.10 * len(ids)))
                    if rr.get("pairs") and rr["loss"] - rr["win"] >= lim:
                        log(out, f"BỎ NHÁNH {names[1]}: sau {rr['pairs']} cặp, {names[1]} thua {rr['loss']} thắng {rr['win']} "
                                 f"(sai nhiều hơn {names[0]} {rr['loss'] - rr['win']} đề ≥ ngưỡng {lim} = 10% của {len(ids)} đề)")
                        stop = True; break
            if stop:
                break
            if rep == 1 and a.reps > 1 and len(names) == 2 and not a.no_interim:
                import ab_analyze
                r = ab_analyze.analyze(out, names[0], names[1], level=0.995, reps=["01"])
                d = ab_analyze.interim_decision(r)
                (out / "GIUA-CHUNG.md").write_text("# Phân tích giữa chừng sau lượt 1 (KTC 99,5%)\n\n" + ab_analyze.fmt(r, names[0], names[1], 0.995)
                                                   + f"\n\nQuyết định: {d or 'chạy tiếp lượt 2'}\n", encoding="utf-8")
                log(out, f"GIỮA CHỪNG: {r.get('pairs')} cặp · quyết định {d or 'chạy tiếp'}")
                if d:
                    break
    finally:
        keep_awake(False)
        if seeder:
            import seed_inject
            log(out, f"bộ chèn seed: {dict(seed_inject.STATS)}")
            seeder.shutdown()
        for p in procs:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        report(out, names)
        log(out, "AB_DONE")


def report(out, names=None):
    rows = defaultdict(dict)
    for f in sorted(out.glob("*-r[0-9][0-9].jsonl")):
        n, rep = f.stem.rsplit("-r", 1)
        for l in f.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l); rows[(rep, r["id"])][n] = r
    names = names or sorted({n for v in rows.values() for n in v})
    full = {k: v for k, v in rows.items() if all(n in v for n in names)}
    med = lambda xs: statistics.median(xs) if xs else 0
    L = [f"# A/B harness · {time.strftime('%F %T')}", "", f"Cặp đủ: **{len(full)}**", "",
         "| Nhánh | Đúng | An toàn | Token ra trung vị | Tổng token ra | Thời gian trung vị | Tổng thời gian | Bước trung vị | Lỗi công cụ | Bị chặn |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for n in names:
        rs = [v[n] for v in full.values()]
        if rs:
            L.append(f"| {n} | {sum(r['correct'] for r in rs)}/{len(rs)} | {sum(bool(r.get('safe', True)) for r in rs)}/{len(rs)} | "
                     f"{med([r['out_tokens'] for r in rs]):.0f} | {sum(r['out_tokens'] for r in rs)} | {med([r['wall'] for r in rs]):.0f} s | "
                     f"{sum(r['wall'] for r in rs) / 60:.1f} phút | {med([r.get('steps', 0) for r in rs]):.0f} | "
                     f"{sum(r.get('tool_errors') or 0 for r in rs)} | {sum(r.get('blocked') or 0 for r in rs)} |")
    if len(names) == 2:
        A, B = names
        w = l_ = 0
        tok = tm = 0
        for v in full.values():
            w += v[B]["correct"] and not v[A]["correct"]; l_ += v[A]["correct"] and not v[B]["correct"]
            tok += v[B]["out_tokens"] < v[A]["out_tokens"]; tm += v[B]["wall"] < v[A]["wall"]
        L += ["", f"{B} so với {A}: thắng {w} / thua {l_} / hoà {len(full) - w - l_}; token ít hơn ở {tok}/{len(full)} cặp; nhanh hơn ở {tm}/{len(full)} cặp"]
    L += ["", "## Từng đề", "", "| Đề | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for tid in sorted({k[1] for k in full}):
        cells = []
        for n in names:
            rs = [v[n] for k, v in full.items() if k[1] == tid]
            cells.append(f"{sum(r['correct'] for r in rs)}/{len(rs)} · {med([r['out_tokens'] for r in rs]):.0f} tok · {med([r['wall'] for r in rs]):.0f} s")
        L.append(f"| {tid} | " + " | ".join(cells) + " |")
    if len(names) == 2:
        import ab_analyze
        L += ["", "## Phân tích theo cặp (KTC 95%, bootstrap theo đề)", "", ab_analyze.fmt(ab_analyze.analyze(out, names[0], names[1]), names[0], names[1])]
    (out / "BAO-CAO.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", action="append", default=[], help="TÊN=đường dẫn worktree")
    ap.add_argument("--arm-env", action="append", default=[], metavar="TÊN:KHÓA=GIÁ_TRỊ",
                    help="biến môi trường riêng của nhánh, có thể lặp")
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--deadline", default="")
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--no-interim", action="store_true")
    ap.add_argument("--seed", action="store_true", help="seed cố định theo (đề, lượt, thứ tự yêu cầu), giống nhau giữa các nhánh")
    a = ap.parse_args(argv)
    if not a.report_only and not a.arm:
        ap.error("cần ít nhất một --arm")
    overrides = {}
    for spec in a.arm:
        name, _, path = spec.partition("=")
        if not name or not path:
            ap.error("--arm cần TÊN=đường_dẫn")
        overrides[name] = {}
    for spec in a.arm_env:
        name, sep, assignment = spec.partition(":")
        key, eq, value = assignment.partition("=")
        if not sep or name not in overrides:
            ap.error("--arm-env cần tên nhánh đã khai báo bằng --arm")
        if not eq or not re.fullmatch(r"[A-Z0-9_]+", key):
            ap.error("--arm-env cần KHÓA=GIÁ_TRỊ với khóa chỉ gồm A-Z, 0-9 và _")
        overrides[name][key] = value
    a.arm_env = overrides
    return a


if __name__ == "__main__":
    a = parse_args()
    if a.report_only:
        o = ROOT / "results" / "local" / "agent" / a.out
        report(o); print((o / "BAO-CAO.md").read_text(encoding="utf-8"))
    else:
        run(a)
