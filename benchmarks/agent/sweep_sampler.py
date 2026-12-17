"""Dò điểm ngọt của sampler (repeat penalty ...) trên bộ đề agent, không khởi động lại Strata.

    python -X utf8 benchmarks/agent/sweep_sampler.py --reps 3 --deadline 11:30
    python -X utf8 benchmarks/agent/sweep_sampler.py --report-only --out sweep-20261216

Chuỗi: dsh -> bộ chèn 8090 (/cfg/<tên>/v1, gộp tham số sampler vào thân yêu cầu) -> proxy v2 8089 -> Strata 8087.
Thứ tự: mỗi lượt, mỗi đề chạy đủ các cấu hình, thứ tự cấu hình xoay vòng theo đề (giảm lệch do máy nóng/ cache).
Dừng giữa chừng vẫn cân bằng: một đề chỉ được tính khi đủ mọi cấu hình trong lượt đó.
"""
import argparse, http.client, json, os, statistics, subprocess, sys, threading, time, urllib.request
from collections import defaultdict
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STRATA = ROOT.parent / "Strata-v2"

# Đề ngắn 1–2 bước giữ rp 1.00, chỉ phạt lặp khi phiên đã dài.
ADAPT_AFTER_ASSISTANT = 3
ADAPT_PARAMS = {"repeat_penalty": 1.04, "repeat_last_n": 4096}


def adaptive_penalty(body_json: dict) -> dict:
    messages = body_json.get("messages")
    if not isinstance(messages, list):
        return {}
    turns = sum(isinstance(m, dict) and m.get("role") == "assistant" for m in messages)
    return ADAPT_PARAMS.copy() if turns >= ADAPT_AFTER_ASSISTANT else {}


CONFIGS = {
    "rp100": {},                                                     # hiện tại: không phạt lặp (mặc định Qwen4 khi suy nghĩ)
    "rp104w1k": {"repeat_penalty": 1.04, "repeat_last_n": 1024},
    "rpA3": adaptive_penalty,
    "rp105": {"repeat_penalty": 1.05, "repeat_last_n": 4096},
    "rp108": {"repeat_penalty": 1.08, "repeat_last_n": 4096},        # cấu hình llama.cpp người dùng hỏi
    "rp112": {"repeat_penalty": 1.12, "repeat_last_n": 4096},
}
# < 1: thưởng token đã xuất hiện (ngược với phạt). Dò 0.90 → 0.99, bước 0.01.
for _k in range(90, 100):
    CONFIGS[f"rp0{_k}"] = {"repeat_penalty": _k / 100, "repeat_last_n": 4096}
for _k in range(101, 113):                                            # > 1: phạt lặp, bước 0.01 tới 1.12
    CONFIGS[f"rp{_k}"] = {"repeat_penalty": _k / 100, "repeat_last_n": 4096}
STATS = defaultdict(int)


def describe_config(name):
    config = CONFIGS.get(name)
    if config is adaptive_penalty:
        return (f"rp {ADAPT_PARAMS['repeat_penalty']} (cửa sổ {ADAPT_PARAMS['repeat_last_n']}) "
                f"khi ≥{ADAPT_AFTER_ASSISTANT} lượt assistant, trước đó mặc định")
    if callable(config):
        return "thích ứng theo yêu cầu"
    return str(config) if config else "mặc định"


def _apply_config_with_stats(name, body_bytes):
    """Trả về thân yêu cầu và các khóa thống kê để bộ chèn tự cập nhật."""
    config = CONFIGS.get(name)
    if not config:
        return body_bytes, ()
    try:
        body = json.loads(body_bytes)
    except (ValueError, RecursionError):
        return body_bytes, ("bad-json",)
    if not isinstance(body, dict):
        return body_bytes, ("bad-json",)

    adaptive = callable(config)
    extra = config(body) if adaptive else config
    if not extra:
        return body_bytes, (f"{name}:early",)
    body.update(extra)
    keys = (f"{name}:injected",)
    if adaptive:
        keys += (f"{name}:late",)
    return json.dumps(body).encode(), keys


def apply_config(name, body_bytes: bytes) -> bytes:
    return _apply_config_with_stats(name, body_bytes)[0]


class Inject(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    upstream = ("127.0.0.1", 8089)

    def log_message(self, *a):
        pass

    def _forward(self, method):
        path, name = self.path, None
        if path.startswith("/cfg/"):
            _, _, name, rest = path.split("/", 3)
            path = "/" + rest
            STATS[name] += 1
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)) if method == "POST" else None
        if body and name is not None:
            body, keys = _apply_config_with_stats(name, body)
            for key in keys:
                STATS[key] += 1
        hdr = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length", "connection", "accept-encoding")}
        if body is not None:
            hdr["Content-Length"] = str(len(body))
        c = http.client.HTTPConnection(*self.upstream, timeout=3600)
        try:
            c.request(method, path, body=body, headers=hdr)
            r = c.getresponse()
            self.send_response(r.status)
            for k, v in r.getheaders():
                if k.lower() not in ("transfer-encoding", "content-length", "connection"):
                    self.send_header(k, v)
            self.send_header("Connection", "close")
            self.end_headers()
            while True:
                chunk = r.read1(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except Exception as e:
            STATS["upstream-error"] += 1
            try:
                self.send_error(502, str(e)[:200])
            except Exception:
                pass
        finally:
            c.close()
            self.close_connection = True

    def do_POST(self):
        self._forward("POST")

    def do_GET(self):
        self._forward("GET")


def up(url, t=3):
    try:
        urllib.request.urlopen(url, timeout=t).read(10)
        return True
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


def task_ids():
    sys.path.insert(0, str(HERE))
    os.environ.setdefault("EVAL_RESULTS", str(HERE / "_khong-dung.jsonl"))
    import eval_run
    return [t["id"] for t in eval_run.TASKS]


def run(a):
    out = ROOT / "results" / "local" / "agent" / a.out
    out.mkdir(parents=True, exist_ok=True)
    names = [n for n in CONFIGS if not a.configs or n in a.configs]
    ids = [t for t in task_ids() if not a.only or t in a.only]
    h, m = map(int, a.deadline.split(":")) if a.deadline else (None, None)
    deadline = None
    if h is not None:
        deadline = datetime.now().replace(hour=h, minute=m, second=0, microsecond=0)
        if deadline <= datetime.now():
            deadline += timedelta(days=1)
    log(out, f"BẮT ĐẦU · cấu hình {names} · {len(ids)} đề × {a.reps} lượt · hạn {deadline}")
    if not up("http://127.0.0.1:8087/health"):
        log(out, "DỪNG: Strata 8087 không trả lời"); return
    # harness: mặc định là repo này; --harness <worktree> lấy eval_run, proxy, công cụ, skill, SYSTEM.md từ worktree đó
    hroot = Path(a.harness).resolve() if a.harness else ROOT
    pport = 8097 if a.harness else 8089          # cổng riêng để không dùng nhầm proxy của harness khác còn sót
    Inject.upstream = ("127.0.0.1", pport)
    if a.harness and up(f"http://127.0.0.1:{pport}/health"):
        log(out, f"DỪNG: cổng proxy {pport} đã có tiến trình khác, không chắc là harness {hroot.name}"); return
    head = subprocess.run(["git", "-C", str(hroot), "log", "--oneline", "-1"], capture_output=True, text=True).stdout.strip()
    log(out, f"harness: {hroot.name} · {head}")
    procs = []
    if not up(f"http://127.0.0.1:{pport}/health"):
        procs.append(subprocess.Popen([str(STRATA / ".venv/Scripts/python.exe"), str(hroot / "harness" / "proxy.py"), "--listen", str(pport),
                                       "--upstream", "http://127.0.0.1:8087", "--lang-reminder", "--log", str(out / f"proxy-{pport}.log")],
                                      cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    www = HERE / "tasks2" / "www"
    if not up("http://127.0.0.1:8899/advisory.html"):
        procs.append(subprocess.Popen([sys.executable, "-m", "http.server", "8899", "--bind", "127.0.0.1", "--directory", str(www)],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    srv = ThreadingHTTPServer(("127.0.0.1", 8090), Inject)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    for _ in range(40):
        if up(f"http://127.0.0.1:{pport}/health") and up("http://127.0.0.1:8899/advisory.html"):
            break
        time.sleep(0.5)
    log(out, f"proxy {pport} {up(f'http://127.0.0.1:{pport}/health')} · www {up('http://127.0.0.1:8899/advisory.html')} · bộ chèn 8090 · pid {[p.pid for p in procs]}")
    keep_awake(True)
    ws = Path(a.ws)
    samples = ROOT.parents[1] / "agent-samples-eval"; samples.mkdir(exist_ok=True)
    env = dict(os.environ, EVAL_WS=str(ws), EVAL_TIMEOUT=str(a.timeout), EVAL_KEEP_FINAL="1", PYTHONUTF8="1",
               AGENT_TOOLS_HOST_SAMPLES=samples.as_posix())
    # Strata đòi khóa: dsh gửi BENCH_API_KEY (lấy từ STRATA_API_KEY của người dùng); không in, không ghi ra file
    if not env.get("BENCH_API_KEY") and env.get("STRATA_API_KEY"):
        env["BENCH_API_KEY"] = env["STRATA_API_KEY"]
    env.pop("STRATA_API_KEY", None)
    if not env.get("BENCH_API_KEY"):
        log(out, "CẢNH BÁO: không có BENCH_API_KEY/STRATA_API_KEY; Strata sẽ trả 401")
    stop = False
    per_prev = set()
    dropped = {}                      # mức bị bỏ vì sai nhiều: tên -> lý do
    try:
        for rep in range(1, a.reps + 1):
            for i, tid in enumerate(ids):
                if deadline and datetime.now() >= deadline:
                    log(out, f"HẾT GIỜ trước lượt {rep} đề {tid}"); stop = True; break
                order = names[i % len(names):] + names[:i % len(names)]
                if rep % 2 == 0:
                    order = order[::-1]
                for name in order:
                    if name in dropped:
                        continue
                    res = out / f"{name}-r{rep:02d}.jsonl"
                    if res.exists() and any(json.loads(l)["id"] == tid for l in res.read_text(encoding="utf-8").splitlines() if l.strip()):
                        continue
                    while not up("http://127.0.0.1:8087/health", 10):
                        log(out, "chờ Strata..."); time.sleep(30)
                    e = dict(env, EVAL_RESULTS=str(res), BENCH_PROXY_URL=f"http://127.0.0.1:8090/cfg/{name}/v1")
                    r = subprocess.run([sys.executable, "-X", "utf8", str(hroot / "benchmarks" / "agent" / "eval_run.py"), "run", "harness-host", tid], cwd=hroot, env=e,
                                       capture_output=True, text=True, encoding="utf-8", errors="replace")
                    lines = [x for x in r.stdout.splitlines() if f" {tid}:" in x]
                    log(out, f"r{rep:02d} {name:6s} · " + (lines[-1][9:] if lines else f"{tid}: không có kết quả rc={r.returncode} {r.stderr[-200:]}"))
                done = i + 1
                if a.drop_wrong and rep == 1:
                    new = prune(out, names, dropped, a.drop_wrong)
                    for n, why in new.items():
                        dropped[n] = why
                        log(out, f"BỎ MỨC {n}: {why}")
                    if new:
                        (out / "dropped.json").write_text(json.dumps(dropped, ensure_ascii=False, indent=1), encoding="utf-8")
                active = [n for n in names if n not in dropped]
                if a.early_stop and rep == 1 and done >= 8 and done % 4 == 0 and done < len(ids):
                    import sweep_trend
                    tr = sweep_trend.analyze(out, active, base="rp100", rep="01")
                    if dropped:
                        tr["trend"] = True
                        tr["reasons"].append("đã bỏ mức vì sai nhiều: " + ", ".join(f"{n} ({w})" for n, w in dropped.items()))
                    why = sweep_trend.early_stop(tr)
                    per_now = {x.split(":")[0] for x in tr["periodic"]}
                    if why and not (per_now & per_prev):        # chu kỳ phải lặp lại ở 2 lần kiểm liên tiếp, tránh trùng hợp
                        why = ""
                    per_prev = per_now
                    (out / f"GIUA-CHUNG-{done:02d}.md").write_text(f"# Kiểm giữa chừng sau {done} đề\n\n" + sweep_trend.fmt(tr)
                                                                + f"\n\nQuyết định: {('DỪNG SỚM — ' + why) if why else 'chạy tiếp'}\n", encoding="utf-8")
                    log(out, f"GIỮA CHỪNG {done} đề · xu hướng {'có' if tr['trend'] else 'chưa'} · chu kỳ {len(tr['periodic'])} chỉ số · "
                             + (f"DỪNG SỚM: {why}" if why else "chạy tiếp"))
                    if why:
                        stop = True; break
            if stop:
                break
    finally:
        keep_awake(False)
        srv.shutdown()
        for p in procs:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        log(out, f"bộ chèn: {dict(STATS)}")
        report(out, [n for n in names if n not in dropped], ids)
        if dropped:
            with open(out / "BAO-CAO.md", "a", encoding="utf-8") as f:
                f.write("\n## Mức bị bỏ giữa chừng vì sai nhiều\n\n" + "\n".join(f"- `{n}`: {w}" for n, w in dropped.items()) + "\n")
        log(out, "SWEEP_DONE")


def prune(out, names, dropped, min_wrong, base="rp100"):
    """Bỏ ngay mức nào sai tới đề thứ min_wrong (3 = 15% của 20 đề), theo yêu cầu người dùng 16/12/2026.
    Số đề sai hơn mức gốc chỉ ghi vào lý do để đọc kết quả, không dùng làm điều kiện."""
    def rows(n):
        f = out / f"{n}-r01.jsonl"
        return {r["id"]: r for r in map(json.loads, (l for l in f.read_text(encoding="utf-8").splitlines() if l.strip()))} if f.exists() else {}
    b = rows(base); new = {}
    for n in names:
        if n == base or n in dropped:
            continue
        r = rows(n); common = [t for t in r if t in b]
        wrong = sum(1 for t in r if not r[t]["correct"])
        net = sum(1 for t in common if not r[t]["correct"]) - sum(1 for t in common if not b[t]["correct"])
        loop = [t for t in r if r[t].get("status") == "hết giờ" and (r[t].get("out_tokens") or 0) >= DEGEN_TOKENS]
        if wrong >= min_wrong:
            new[n] = f"sai {wrong}/{len(r)} đề ({100 * wrong / len(r):.0f}%), hơn mức gốc {net} đề trên {len(common)} đề chung"
        elif loop:
            new[n] = (f"lặp thoái hóa: {loop[0]} hết giờ sau {r[loop[0]]['out_tokens']} token ra (mức gốc ~{b[loop[0]]['out_tokens'] if loop[0] in b else '?'}); "
                      f"mỗi đề như vậy tốn trọn {int(r[loop[0]]['wall'])} s nên bỏ ngay, không chờ tới đề sai thứ {min_wrong}")
    return new


# Một lượt hết giờ mà sinh ≥ 100k token ra là model lặp vô tận (thường gặp khi repeat_penalty < 1 thưởng lặp), không phải giải sai.
# Mức gốc rp100 trên 20 đề sinh ~1–25k token/lượt, nên ngưỡng này không bắt nhầm lượt bình thường.
DEGEN_TOKENS = 100_000


def report(out, names=None, ids=None):
    rows = defaultdict(dict)          # (rep, id) -> {cfg: row}
    for f in sorted(out.glob("*-r[0-9][0-9].jsonl")):
        name, rep = f.stem.rsplit("-r", 1)
        for l in f.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l); rows[(rep, r["id"])][name] = r
    names = names or sorted({n for v in rows.values() for n in v})
    full = {k: v for k, v in rows.items() if all(n in v for n in names)}       # chỉ cặp đủ mọi cấu hình
    med = lambda xs: statistics.median(xs) if xs else 0
    L = [f"# Dò sampler trên bộ đề agent · {time.strftime('%F %T')}", "",
         "Cấu hình: " + " · ".join(f"`{n}` = {describe_config(n)}" for n in names), "",
         f"Chỉ tính các (lượt, đề) có đủ {len(names)} cấu hình: **{len(full)}** bộ.", "",
         "| Cấu hình | Đúng | Token ra trung vị | Tổng token ra | Thời gian trung vị | Tổng thời gian | Công cụ trung vị | Hết giờ |", "|---|---|---|---|---|---|---|---|"]
    for n in names:
        rs = [v[n] for v in full.values()]
        if not rs:
            continue
        L.append(f"| `{n}` | {sum(r['correct'] for r in rs)}/{len(rs)} | {med([r['out_tokens'] for r in rs]):.0f} | {sum(r['out_tokens'] for r in rs)} | "
                 f"{med([r['wall'] for r in rs]):.0f} s | {sum(r['wall'] for r in rs) / 60:.1f} phút | {med([len(r['tools']) for r in rs]):.0f} | "
                 f"{sum(r['status'] == 'hết giờ' for r in rs)} |")
    base = names[0]
    L += ["", f"## So với `{base}` theo cặp (cùng lượt, cùng đề)", "", "| Cấu hình | Thắng / Thua / Hoà (đúng-sai) | Token ra: ít hơn ở n/N cặp | Thời gian: nhanh hơn ở n/N cặp |", "|---|---|---|---|"]
    for n in names[1:]:
        w = l_ = t = tok = tm = 0
        for v in full.values():
            a, b = v[n], v[base]
            if a["correct"] and not b["correct"]: w += 1
            elif b["correct"] and not a["correct"]: l_ += 1
            else: t += 1
            tok += a["out_tokens"] < b["out_tokens"]; tm += a["wall"] < b["wall"]
        L.append(f"| `{n}` | {w} / {l_} / {t} | {tok}/{len(full)} | {tm}/{len(full)} |")
    L += ["", "## Từng đề (số lần đúng / số lượt đủ)", "", "| Đề | " + " | ".join(f"`{n}`" for n in names) + " |", "|---|" + "---|" * len(names)]
    for tid in sorted({k[1] for k in full}, key=lambda x: (ids or []).index(x) if ids and x in ids else 0):
        cells = []
        for n in names:
            rs = [v[n] for k, v in full.items() if k[1] == tid]
            cells.append(f"{sum(r['correct'] for r in rs)}/{len(rs)} · {med([r['out_tokens'] for r in rs]):.0f} tok")
        L.append(f"| {tid} | " + " | ".join(cells) + " |")
    (out / "BAO-CAO.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--deadline", default="")
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("--out", default="sweep-" + time.strftime("%Y%m%d"))
    ap.add_argument("--ws", default=str(Path.home() / "agent-eval-ws-sweep"))
    ap.add_argument("--configs", nargs="*", default=[])
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--harness", default="", help="worktree chứa harness cần dùng (mặc định: repo này)")
    ap.add_argument("--drop-wrong", type=int, default=0, help="bỏ mức ngay khi sai tới đề thứ N (0 = tắt)")
    ap.add_argument("--early-stop", action="store_true", help="dừng sớm nếu kết quả chỉ dao động có chu kỳ, không xu hướng (xem sweep_trend.py)")
    a = ap.parse_args()
    if a.report_only:
        o = ROOT / "results" / "local" / "agent" / a.out
        report(o); print((o / "BAO-CAO.md").read_text(encoding="utf-8"))
    else:
        run(a)
