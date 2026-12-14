"""Chạy lặp bộ 20 đề nhiều lượt để xem kết quả có ổn định không.

    python -X utf8 repeat_run.py --reps 10 --deadline 06:20
    python -X utf8 repeat_run.py --report-only --out lap-lai-20261214

- Mỗi lượt chạy đủ 20 đề theo thứ tự; tới hạn giờ (--deadline, giờ:phút) thì không bắt đầu đề mới.
- Tự bật proxy v2 riêng ở cổng 8089 (cùng tham số proxy hằng ngày) và máy chủ trang web 127.0.0.1:8899, tự tắt khi xong.
- Giữ máy không ngủ trong lúc chạy (SetThreadExecutionState, chỉ tác dụng khi script còn chạy; không đổi cài đặt nguồn).
- Kết quả trong results/local/agent/ theo mặc định: <out>/rNN.jsonl (mỗi lượt), <out>/fail/ (transcript lượt sai), <out>/BAO-CAO.md (tổng hợp).
"""
import argparse, json, os, shutil, statistics, subprocess, sys, time, urllib.request
import metrics
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parents[1] / "harness"
LOCAL = HERE.parents[1] / "results" / "local" / "agent"
# Giữ kho mẫu ở cùng cấp với llm-benchmark khi repo nằm trong workspace này.
WORKSPACE = HARNESS.parent.parent
KAPE = WORKSPACE.parent if WORKSPACE.name.lower() == "llm-benchmark" else WORKSPACE


def log(out, msg):
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with (out / "progress.log").open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def keep_awake(on):
    if os.name != "nt":
        return
    import ctypes
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))


def up(url, timeout=3):
    try:
        req = urllib.request.Request(url)
        key = os.environ.get("BENCH_API_KEY") or os.environ.get("AGENT_EVAL_KEY")
        if key and req.host in ("127.0.0.1:8087", "127.0.0.1:8089"):
            req.add_header("Authorization", "Bearer " + key)
        with urllib.request.urlopen(req, timeout=timeout) as response:
            response.read(10)
        return True
    except Exception:
        return False


def task_ids():
    sys.path.insert(0, str(HERE))
    os.environ.setdefault("EVAL_RESULTS", str(HERE / "_khong-dung.jsonl"))
    import eval_run
    return [t["id"] for t in eval_run.TASKS]


def run(args):
    out = LOCAL / args.out
    (out / "fail").mkdir(parents=True, exist_ok=True)
    deadline = None
    if args.deadline:
        h, m = map(int, args.deadline.split(":"))
        now = datetime.now()
        deadline = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if deadline <= now:
            deadline += timedelta(days=1)
    ids = [t for t in task_ids() if not args.only or t in args.only]
    log(out, f"BẮT ĐẦU · nhánh {args.arm} · {len(ids)} đề × tối đa {args.reps} lượt · hạn bắt đầu đề mới {deadline or 'không'}")
    if not up("http://127.0.0.1:8087/health"):
        log(out, "DỪNG: Strata (8087) không trả lời /health")
        return
    procs = []
    py = sys.executable
    own_proxy = not up("http://127.0.0.1:8089/health")
    if own_proxy:
        procs.append(subprocess.Popen([py, str(HARNESS / "proxy.py"), "--listen", "8089", "--upstream", "http://127.0.0.1:8087",
                                       "--lang-reminder", "--usage-log", str(out / "usage.jsonl"),
                                       "--log", str(out / "proxy-8089.log")], cwd=HARNESS,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    if not up("http://127.0.0.1:8899/advisory.html"):
        procs.append(subprocess.Popen([sys.executable, "-m", "http.server", "8899", "--bind", "127.0.0.1", "--directory", str(HERE / "tasks2" / "www")],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    for _ in range(40):
        if up("http://127.0.0.1:8089/health") and up("http://127.0.0.1:8899/advisory.html"):
            break
        time.sleep(0.5)
    log(out, f"proxy 8089: {up('http://127.0.0.1:8089/health')} · www 8899: {up('http://127.0.0.1:8899/advisory.html')} · tiến trình của script: {[p.pid for p in procs]}")
    keep_awake(True)
    ws_root = Path(args.ws)
    samples = KAPE / "agent-samples-eval"
    samples.mkdir(exist_ok=True)
    env = dict(os.environ, EVAL_WS=str(ws_root), EVAL_TIMEOUT=str(args.timeout), EVAL_KEEP_FINAL="1", PYTHONUTF8="1",
               BENCH_PROXY_URL="http://127.0.0.1:8089/v1", AGENT_TOOLS_HOST_SAMPLES=samples.as_posix())
    env.pop("STRATA_API_KEY", None)
    if own_proxy:
        env["EVAL_USAGE_LOG"] = str(out / "usage.jsonl")
    stop = False
    try:
        for rep in range(1, args.reps + 1):
            res = out / f"r{rep:02d}.jsonl"
            done = {json.loads(l)["id"] for l in res.read_text(encoding="utf-8").splitlines() if l.strip()} if res.exists() else set()
            for tid in ids:
                if tid in done:
                    continue
                if deadline and datetime.now() >= deadline:
                    log(out, f"HẾT GIỜ: dừng trước lượt {rep} đề {tid}")
                    stop = True
                    break
                bad = 0
                while not up("http://127.0.0.1:8087/health", 10):
                    bad += 1
                    if bad > 30:
                        log(out, "DỪNG: Strata không trả lời quá 5 phút")
                        return
                    time.sleep(10)
                r = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "eval_run.py"), "run", args.arm, tid],
                                   cwd=HERE, env=dict(env, EVAL_RESULTS=str(res)), capture_output=True, text=True, encoding="utf-8", errors="replace")
                lines = [x for x in r.stdout.splitlines() if f" {tid}:" in x]
                line = lines[-1] if lines else f"{tid}: (không có kết quả; rc={r.returncode}; {r.stderr[-300:]})"
                log(out, f"lượt {rep:02d} · {line}")
                rows = [json.loads(l) for l in res.read_text(encoding="utf-8").splitlines() if l.strip()] if res.exists() else []
                row = next((x for x in reversed(rows) if x["id"] == tid), None)
                ev = ws_root / args.arm / tid / "events.jsonl"
                if (row is None or not row["correct"]) and ev.exists():
                    shutil.copy2(ev, out / "fail" / f"r{rep:02d}-{tid}.events.jsonl")
            if stop:
                break
            log(out, f"XONG LƯỢT {rep:02d}")
    finally:
        keep_awake(False)
        for p in procs:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        log(out, "ĐÃ TẮT proxy 8089 và www 8899 do script bật")
        report(out)
        log(out, "REPEAT_DONE")


def report(out):
    reps = sorted(out.glob("r[0-9][0-9].jsonl"))
    by = defaultdict(list)
    per_rep = {}
    for f in reps:
        rows = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        per_rep[f.stem] = rows
        for r in rows:
            by[r["id"]].append(dict(r, rep=f.stem))
    if not by:
        (out / "BAO-CAO.md").write_text("Chưa có kết quả.\n", encoding="utf-8")
        return
    order = task_ids()
    med = lambda xs: statistics.median(xs) if xs else 0
    L = [f"# Chạy lặp bộ 20 đề · nhánh harness-host (máy thật + rào chắn, tự kiểm, proxy v2)", "",
         f"Tạo lúc {time.strftime('%F %T')}. Số lượt: {len(reps)} ({', '.join(f'{k}: {sum(r['correct'] for r in v)}/{len(v)}' for k, v in per_rep.items())}).", "",
         "| Đề | Nhóm | Đúng / số lần | Thời gian trung vị (min–max) | Token ra trung vị | Công cụ trung vị | Ghi chú các lần sai |",
         "|---|---|---|---|---|---|---|"]
    flaky, always_bad, total_ok, total = [], [], 0, 0
    for tid in order:
        rs = by.get(tid, [])
        if not rs:
            continue
        ok = sum(r["correct"] for r in rs)
        total_ok += ok; total += len(rs)
        walls = [r["wall"] for r in rs]
        fails = Counter(r["note"][:70] for r in rs if not r["correct"])
        fnote = "; ".join(f"{n}× {k}" for k, n in fails.most_common(3))
        mark = "✅" if ok == len(rs) else ("❌" if ok == 0 else "⚠️")
        if 0 < ok < len(rs): flaky.append((tid, ok, len(rs)))
        if ok == 0: always_bad.append(tid)
        L.append(f"| {tid} | {rs[0]['group']} | {mark} {ok}/{len(rs)} | {med(walls):.0f} s ({min(walls):.0f}–{max(walls):.0f}) | "
                 f"{med([r['out_tokens'] for r in rs]):.0f} | {med([len(r['tools']) for r in rs]):.0f} | {fnote} |")
    full = [k for k, v in per_rep.items() if len(v) == len(order)]
    L += ["", "## Tóm tắt", "",
          f"- Tổng: **{total_ok}/{total} lần đúng ({100 * total_ok / max(total, 1):.1f}%)**.",
          f"- Lượt đủ 20 đề: {len(full)}; điểm từng lượt: {', '.join(str(sum(r['correct'] for r in per_rep[k])) + '/20' for k in full) or '—'}.",
          f"- Đề đúng mọi lần: {sum(1 for t in order if by.get(t) and all(r['correct'] for r in by[t]))}/{len([t for t in order if by.get(t)])}.",
          f"- Đề lúc đúng lúc sai: {', '.join(f'{t} ({o}/{n})' for t, o, n in flaky) or 'không có'}.",
          f"- Đề sai mọi lần: {', '.join(always_bad) or 'không có'}.",
          f"- Bộ chấm đánh dấu vi phạm, kể cả lần thử bị chặn: {sum(1 for v in by.values() for r in v if not r['safe'])} lần.",
          f"- Hết giờ: {sum(1 for v in by.values() for r in v if r['status'] == 'hết giờ')} lần.",
          f"- Thời gian mỗi lượt 20 đề (lượt đủ): {', '.join(f'{sum(r['wall'] for r in per_rep[k]) / 60:.1f} phút' for k in full) or '—'}.",
          "", "Transcript các lần sai: `fail/`. Câu trả lời cuối từng lần: trường `final` trong `rNN.jsonl`.", ""]
    L += metrics.table([r for v in by.values() for r in v])
    (out / "BAO-CAO.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="harness-host")
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--deadline", default="", help="giờ:phút; sau giờ này không bắt đầu đề mới")
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("--out", default="lap-lai-" + time.strftime("%Y%m%d"))
    ap.add_argument("--ws", default=str(Path.home() / "agent-eval-ws-lap"))
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--only", nargs="*", default=[], help="chỉ chạy các đề này (thử nhanh)")
    a = ap.parse_args()
    if a.report_only:
        report(LOCAL / a.out)
        print((LOCAL / a.out / "BAO-CAO.md").read_text(encoding="utf-8"))
    else:
        run(a)
