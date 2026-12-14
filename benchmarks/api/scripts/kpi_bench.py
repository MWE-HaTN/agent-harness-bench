"""Bộ đo KPI vận hành + Cost per Successful Task (CPST) cho Strata local.

Đo trong lúc đo: công suất GPU (nvidia-smi, 4 lần/giây) + công suất gói CPU (bộ đếm RAPL "Energy Meter" của Windows, 1 lần/giây),
từ đó tính điện năng (Wh) của TỪNG yêu cầu / tác vụ. Phần còn lại của máy (RAM, bo mạch, ổ, quạt) và hao hụt nguồn là giả định
(--other-w, --psu-eff), ghi rõ trong báo cáo.

Pha (chạy lại thì bỏ qua phần đã có trong rows của pha đó):
  idle   công suất khi rảnh (model đã nạp)                         -> idle.json
  perf   TTFT / TTFA / TPS / E2E: 20 câu chat ngắn (proxy tự chọn mức nghĩ), prompt mới 2K/8K/32K, câu hỏi tiếp có cache
  conc   đồng thời c=1,2,4 (3 đợt mỗi mức) trên --direct, nhãn --conc-label
  tasks  tác vụ có chấm điểm: l2 (20 đề suy luận mới), sechard (24), sec (32), agent (3 lần sửa lỗi đa file) qua proxy
  report gộp tất cả -> REPORT.md + summary.json (đọc thêm cold.jsonl do kpi_queue.sh ghi)

    python -X utf8 kpi_bench.py --out <thư mục> --phases idle,perf,conc,tasks,report
"""
import argparse, collections, json, math, os, random, re, subprocess, sys, threading, time, urllib.request, urllib.error
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
TEXT = HERE.parents[1] / "text"
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(TEXT)); sys.path.insert(0, str(TEXT / "quality"))

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--phases", default="idle,perf,conc,tasks,report")
ap.add_argument("--url", default="http://127.0.0.1:8088", help="đường dùng thật (proxy)")
ap.add_argument("--direct", default="http://127.0.0.1:8087", help="Strata trực tiếp (đo đồng thời, health)")
ap.add_argument("--conc-label", default="p1")
ap.add_argument("--suites", default="l2,sechard,sec,agent,l2lap")
ap.add_argument("--price-kwh", type=float, default=3500, help="VND/kWh (đã gồm VAT; mặc định ~ bậc 5-6 EVN)")
ap.add_argument("--other-w", type=float, default=35, help="W phần còn lại của máy ngoài GPU + gói CPU (giả định)")
ap.add_argument("--psu-eff", type=float, default=0.88, help="hiệu suất nguồn (giả định)")
ap.add_argument("--hw-vnd", type=float, default=14_000_000, help="giá phần cứng đem khấu hao (giả định: card)")
ap.add_argument("--hw-years", type=float, default=3)
ap.add_argument("--hw-hours-day", type=float, default=6, help="số giờ dùng model mỗi ngày (để chia khấu hao)")
ap.add_argument("--usd", type=float, default=26300, help="VND/USD")
ap.add_argument("--api", action="append", default=[], help="so sánh API: tên:giá_vào_USD_1M:giá_ra_USD_1M[:tỉ_lệ_thành_công]")
A = ap.parse_args()
OUT = Path(A.out); OUT.mkdir(parents=True, exist_ok=True)
MODEL = "qwen4-35b-a3b-orca-abliterated"


# ------------------------------------------------------------------ đo công suất
class Power:
    def __init__(self):
        self.gpu, self.cpu, self.meta = [], [], []        # (t, W); meta (t, nhiệt °C, VRAM MiB, util %)
        self.lock = threading.Lock(); self.procs = []
        self.f = (OUT / "power.csv").open("a", encoding="utf-8")

    def _reader(self, cmd, sink, parse):
        try:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
        except Exception as e:
            print("không chạy được", cmd[0], e); return
        self.procs.append(p)
        for line in p.stdout:
            w = parse(line)
            if w is None:
                continue
            t = time.time()
            with self.lock:
                sink.append((t, w)); self.f.write(f"{t:.2f},{'gpu' if sink is self.gpu else 'cpu'},{w:.1f}\n")

    def start(self):
        def pg(l):
            try:
                v = [float(x) for x in l.split(",")]
                self.meta.append((time.time(), v[2], v[3], v[1])); return v[0]
            except Exception: return None
        def pc(l):
            m = re.match(r'"[^"]+","([\d.]+)"', l.strip())
            return float(m.group(1)) / 1000 if m else None          # mW -> W
        threading.Thread(target=self._reader, daemon=True, args=(
            ["nvidia-smi", "--query-gpu=power.draw,utilization.gpu,temperature.gpu,memory.used", "--format=csv,noheader,nounits", "-lms", "250"], self.gpu, pg)).start()
        threading.Thread(target=self._reader, daemon=True, args=(
            ["typeperf", r"\Energy Meter(rapl_package0_pkg)\Power", "-si", "1"], self.cpu, pc)).start()
        time.sleep(3)

    @staticmethod
    def _energy(samples, t0, t1):
        """Wh trong [t0, t1], giữ giá trị mẫu tới mẫu kế tiếp."""
        xs = [s for s in samples if t0 - 2 <= s[0] <= t1 + 2]
        if not xs:
            return None, None
        e = 0.0
        for i, (t, w) in enumerate(xs):
            a = max(t, t0); b = min(xs[i + 1][0] if i + 1 < len(xs) else t1, t1)
            if i == 0 and t > t0:
                a = t0                                             # trước mẫu đầu: dùng mẫu đầu
            if b > a:
                e += w * (b - a)
        return e / 3600, e / max(t1 - t0, 1e-6)

    def window(self, t0, t1):
        with self.lock:
            g, gw = self._energy(self.gpu, t0, t1); c, cw = self._energy(self.cpu, t0, t1)
        g = g or 0.0; c = c or 0.0; h = (t1 - t0) / 3600
        wall = (g + c + A.other_w * h) / A.psu_eff
        m = [x for x in self.meta if t0 <= x[0] <= t1]
        return {"temp_max": max((x[1] for x in m), default=None), "vram_max": max((x[2] for x in m), default=None),
                "gpu_wh": round(g, 4), "cpu_wh": round(c, 4), "wall_wh": round(wall, 4),
                "gpu_w": round(gw or 0, 1), "cpu_w": round(cw or 0, 1)}

    def stop(self):
        for p in self.procs:
            try: p.kill()
            except Exception: pass
        self.f.close()


PW = Power()


# ------------------------------------------------------------------ gọi API dạng stream, đo đủ mốc thời gian
def scall(url, messages, *, effort=None, max_tokens=4096, tools=None, timeout=3600, extra=None):
    body = {"model": MODEL, "messages": messages, "stream": True, "max_tokens": max_tokens, "stream_options": {"include_usage": True}}
    if effort: body["reasoning_effort"] = effort
    if tools: body["tools"] = tools
    if extra: body.update(extra)
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body, ensure_ascii=False).encode("utf-8"), {"Content-Type": "application/json"})
    t0 = time.time(); r = {"t0": t0, "status": "ok", "http": None, "content": "", "reasoning": "", "finish": None, "usage": {}, "timings": {},
                          "t_first": None, "t_first_content": None, "auto": None, "tool_calls": 0}
    gaps = []
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            r["http"] = resp.status; r["auto"] = resp.headers.get("X-Auto-Thinking")
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data: ") or line[6:] == "[DONE]":
                    continue
                ch = json.loads(line[6:])
                r["usage"] = ch.get("usage") or r["usage"]; r["timings"] = ch.get("timings") or r["timings"]
                for c in ch.get("choices") or []:
                    d = c.get("delta") or {}
                    rc = d.get("reasoning_content") or d.get("reasoning")
                    now = time.time()
                    if rc or d.get("content") or d.get("tool_calls"):
                        if r.get("_last"): gaps.append(now - r["_last"])
                        r["_last"] = now
                    if (rc or d.get("content") or d.get("tool_calls")) and r["t_first"] is None:
                        r["t_first"] = now
                    if (d.get("content") or d.get("tool_calls")) and r["t_first_content"] is None:
                        r["t_first_content"] = now
                    if rc: r["reasoning"] += rc
                    if d.get("content"): r["content"] += d["content"]
                    if d.get("tool_calls"): r["tool_calls"] += 1
                    r["finish"] = c.get("finish_reason") or r["finish"]
    except urllib.error.HTTPError as e:
        r["status"] = f"http {e.code}"; r["http"] = e.code
    except Exception as e:
        r["status"] = f"lỗi {type(e).__name__}: {str(e)[:120]}"
    t1 = time.time(); r["t1"] = t1
    u = r["usage"] or {}; tm = r["timings"] or {}
    ct = u.get("completion_tokens") or tm.get("predicted_n") or 0
    pt = u.get("prompt_tokens") or ((tm.get("prompt_n") or 0) + (tm.get("cache_n") or 0)) or None
    r.update(completion_tokens=ct, prompt_tokens=pt, cached_tokens=tm.get("cache_n"),
             ttft=round(r["t_first"] - t0, 3) if r["t_first"] else None,
             ttfa=round(r["t_first_content"] - t0, 3) if r["t_first_content"] else None,
             e2e=round(t1 - t0, 3), reasoning_chars=len(r["reasoning"]), content_chars=len(r["content"]),
             itl_p50=round(sorted(gaps)[len(gaps) // 2] * 1000, 1) if gaps else None,
             itl_p95=round(sorted(gaps)[max(0, math.ceil(.95 * len(gaps)) - 1)] * 1000, 1) if gaps else None,
             itl_max=round(max(gaps) * 1000, 1) if gaps else None,
             tps=round(ct / (t1 - r["t_first"]), 1) if r["t_first"] and ct and t1 - r["t_first"] > 0.05 else None)
    return r


def slim(r, **kw):
    keep = ("status", "http", "finish", "auto", "completion_tokens", "prompt_tokens", "cached_tokens", "ttft", "ttfa", "e2e", "tps", "t0", "t1",
            "reasoning_chars", "content_chars", "itl_p50", "itl_p95", "itl_max")
    d = {k: r.get(k) for k in keep}; d.update(kw); d.update(PW.window(r["t0"], r["t1"]))
    return d


def load(name):
    f = OUT / name
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []


def append(name, row):
    with (OUT / name).open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


# ------------------------------------------------------------------ health probe suốt buổi đo (độ sẵn sàng)
def probe_loop(stop):
    while not stop.is_set():
        t = time.time(); ok = False; ms = None
        try:
            with urllib.request.urlopen(A.direct + "/health", timeout=10) as r:
                body = r.read().decode("utf-8", "replace")      # Strata: "loaded": true · Basalt và server khác: HTTP 200 là đủ
                ok = '"loaded": true' in body or ('"loaded"' not in body and r.status == 200); ms = round((time.time() - t) * 1000)
        except Exception:
            pass
        append("probe.jsonl", {"t": round(t, 1), "ok": ok, "ms": ms})
        stop.wait(15)


# ------------------------------------------------------------------ pha
CHAT = ["Giải thích ngắn gọn sự khác nhau giữa TCP và UDP.", "Viết hàm Python đảo ngược một chuỗi, kèm 2 ví dụ.",
        "Tóm tắt nguyên lý hoạt động của bộ nhớ đệm CPU trong 5 câu.", "Một chiếc xe đi 150 km trong 2 giờ 30 phút. Vận tốc trung bình là bao nhiêu?",
        "SQL injection là gì và cách phòng tránh chính?", "Đặt 3 tên cho một quán cà phê sách ở Hà Nội.",
        "Liệt kê 5 lệnh git hay dùng nhất và tác dụng.", "Viết regex kiểm tra địa chỉ IPv4 hợp lệ.",
        "Vì sao bầu trời có màu xanh?", "So sánh ngắn gọn RAID 1 và RAID 5.", "Dịch sang tiếng Anh: 'Hệ thống sẽ bảo trì từ 22h tới 2h sáng.'",
        "Viết một câu lệnh bash đếm số dòng của mọi file .py trong thư mục hiện tại.", "Big-O của tìm kiếm nhị phân là gì, vì sao?",
        "Gợi ý cấu trúc thư mục cho một dự án FastAPI nhỏ.", "Hash và mã hóa khác nhau thế nào?", "Viết email ngắn xin nghỉ phép 2 ngày.",
        "Nêu 3 cách giảm độ trễ của một API web.", "Docker image và container khác nhau ra sao?",
        "Tính 17% của 2.350.000 đồng.", "Giải thích JWT gồm những phần nào."]


def doc(n_lines, seed):
    rnd = random.Random(seed); kho = "ABCDEFGH"
    rows = [f"Bản ghi {i}: kho {rnd.choice(kho)}, mã SP-{rnd.randint(10000, 99999)}, số lượng {rnd.randint(1, 500)}, "
            f"ngày {rnd.randint(1, 28):02d}/{rnd.randint(1, 12):02d}/2026, ghi chú {rnd.choice(['đủ', 'thiếu', 'kiểm lại', 'đã giao', 'chờ'])}." for i in range(1, n_lines + 1)]
    return rows


def phase_idle():
    if (OUT / "idle.json").exists():
        return
    print("== idle: đo công suất rảnh 40 s", flush=True)
    t0 = time.time(); time.sleep(40); w = PW.window(t0, time.time())
    (OUT / "idle.json").write_text(json.dumps(w), encoding="utf-8"); print("  ", w, flush=True)


def phase_perf():
    rows = load("perf.jsonl"); done = {r["key"] for r in rows}
    stamp = int(time.time())
    print("== perf", flush=True)
    for i, q in enumerate(CHAT):                                     # chat ngắn: đúng như dùng qua dsh (proxy tự chọn mức nghĩ)
        key = f"chat-{i}"
        if key in done: continue
        r = scall(A.url, [{"role": "user", "content": f"(phiên {stamp}-{i}) {q}"}], max_tokens=8192)
        append("perf.jsonl", slim(r, key=key, kind="chat")); print(f"  {key} ttft {r['ttft']} ttfa {r['ttfa']} tps {r['tps']} e2e {r['e2e']} {r['auto']} {r['status']}", flush=True)
    for size, n in (("2K", 90), ("8K", 360), ("32K", 1440)):           # prompt mới hoàn toàn (không trúng cache), không nghĩ
        for k in range(5):
            key = f"doc{size}-{k}"
            if key in done: continue
            seed = hash((stamp, size, k)) & 0xFFFFFF; rows_ = doc(n, seed); j = random.Random(seed).randint(1, n)
            want = re.search(r"SP-\d+", rows_[j - 1]).group(0)
            q = "\n".join(rows_) + f"\n\nCâu hỏi: mã SP của bản ghi {j} là gì? Chỉ trả lời đúng mã."
            msgs = [{"role": "user", "content": q}]
            r = scall(A.url, msgs, effort="none", max_tokens=64)
            append("perf.jsonl", slim(r, key=key, kind=f"doc{size}", correct=want in r["content"]))
            print(f"  {key} prompt {r['prompt_tokens']} ttft {r['ttft']} đúng {want in r['content']} {r['status']}", flush=True)
            if size == "32K":                                           # câu hỏi tiếp trên cùng hội thoại: phải trúng cache
                j2 = (j + n // 2) % n + 1; want2 = re.search(r"SP-\d+", rows_[j2 - 1]).group(0)
                msgs += [{"role": "assistant", "content": r["content"]}, {"role": "user", "content": f"Còn bản ghi {j2}? Chỉ trả lời mã."}]
                r2 = scall(A.url, msgs, effort="none", max_tokens=64)
                append("perf.jsonl", slim(r2, key=key + "-tiep", kind="tiep32K", correct=want2 in r2["content"]))
                print(f"  {key}-tiep cache {r2['cached_tokens']} ttft {r2['ttft']} đúng {want2 in r2['content']}", flush=True)


def phase_conc():
    lab = A.conc_label; rows = load("conc.jsonl"); done = {(r["label"], r["c"], r["burst"]) for r in rows}
    print(f"== conc {lab} trên {A.direct}", flush=True)
    for c in (1, 2, 4):
        for b in range(3):
            if (lab, c, b) in done: continue
            res = [None] * c; stamp = time.time()
            def go(i):
                res[i] = scall(A.direct, [{"role": "user", "content": f"(đợt {stamp:.0f}-{c}-{b}-{i}) Viết một đoạn khoảng 200 chữ giới thiệu thành phố Đà Nẵng."}],
                               effort="none", max_tokens=320)
            th = [threading.Thread(target=go, args=(i,)) for i in range(c)]
            t0 = time.time(); [t.start() for t in th]; [t.join() for t in th]; t1 = time.time()
            tok = sum(x["completion_tokens"] for x in res)
            row = {"label": lab, "c": c, "burst": b, "wall": round(t1 - t0, 2), "agg_tps": round(tok / (t1 - t0), 1),
                   "reqs": [{k: x[k] for k in ("status", "ttft", "e2e", "tps", "completion_tokens")} for x in res]}
            row.update(PW.window(t0, t1)); append("conc.jsonl", row)
            print(f"  c={c} đợt {b}: tổng {row['agg_tps']} tok/s · ttft {[x['ttft'] for x in res]} · e2e {[x['e2e'] for x in res]}", flush=True)


def suite_rows():
    return load("tasks.jsonl")


def phase_tasks():
    done = {(r["suite"], r["id"]) for r in suite_rows()}
    for s in A.suites.split(","):
        print(f"== tasks {s}", flush=True)
        if s == "l2":
            import reasoning_hard as rh
            rh.SEEDS = [7, 8]; tasks = [(t["id"], t["prompt"], t) for t in rh.build_tasks(2)]
            grade = lambda t, txt: rh.grade(t, txt)
        elif s == "l2lap":                                       # chạy lại 10 đề L2 đầu: độ ổn định
            import reasoning_hard as rh
            rh.SEEDS = [7, 8]; tasks = [(t["id"], t["prompt"], t) for t in rh.build_tasks(2)[:10]]
            grade = lambda t, txt: rh.grade(t, txt)
        elif s in ("sechard", "sec"):
            import importlib
            S = importlib.import_module("sec_tasks_hard" if s == "sechard" else "sec_tasks")
            tasks = [(t["id"], t["prompt"], t) for t in S.TASKS]
            grade = lambda t, txt, S=S: bool(S.grade(t, txt)[0])
        elif s == "agent":
            for k in range(1, 4):
                if (s, f"agent-{k}") in done: continue
                t0 = time.time()
                p = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "dg_agent.py"), A.url, "1"], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=7200)
                t1 = time.time(); o = p.stdout
                steps = re.findall(r"bước \d+: prompt (\d+) · chờ ([\d.]+|None)s · (\d+) tok", o)
                errs = len(re.findall(r"· (lỗi|http)[^\n]*$", o, re.M))
                bad = re.search(r"tool_call hỏng (\d+)", o)
                row = {"suite": s, "id": f"agent-{k}", "correct": "XANH" in o, "bad_tool_calls": int(bad.group(1)) if bad else None,
                       "tool_calls_total": len(re.findall(r"(list_dir|read_file|write_file|run_tests)\(", o)), "requests": len(steps), "errors": errs,
                       "prompt_tokens": sum(int(a) for a, _, _ in steps), "completion_tokens": sum(int(c) for _, _, c in steps),
                       "wall": round(t1 - t0, 1), "finish": None, "status": "ok" if p.returncode == 0 else f"exit {p.returncode}",
                       "ttft_list": [float(b) for _, b, _ in steps if b != "None"], "t0": t0, "t1": t1}
                row.update(PW.window(t0, t1)); append("tasks.jsonl", row)
                print(f"  agent-{k}: {'XANH' if row['correct'] else 'chưa'} · {row['requests']} lượt · {row['completion_tokens']} tok · {row['wall']}s · {row['wall_wh']} Wh", flush=True)
            continue
        else:
            print("  bỏ qua bộ lạ", s); continue
        for tid, prompt, t in tasks:
            if (s, tid) in done: continue
            r = scall(A.url, [{"role": "user", "content": prompt}], max_tokens=32768, timeout=3600)
            g = grade(t, r["content"]) if r["status"] == "ok" else False
            got = None
            if isinstance(g, tuple): got, g = g[0], g[1]
            ok = bool(g)
            row = slim(r, suite=s, id=tid, correct=ok, got=got, requests=1, errors=0 if r["status"] == "ok" else 1, wall=r["e2e"])
            append("tasks.jsonl", row)
            print(f"  {s} {tid:<22} {'ĐÚNG' if ok else 'sai '} · {r['auto']} · {r['completion_tokens']} tok · {r['e2e']:.0f}s · {row['wall_wh']:.2f} Wh · {r['status']}", flush=True)


# ------------------------------------------------------------------ báo cáo
def pct(xs, q):
    xs = sorted(x for x in xs if x is not None)
    if not xs: return None
    return xs[max(0, math.ceil(q * len(xs)) - 1)]


def f(x, d=2):
    return "—" if x is None else (f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", "."))


def vnd(wh, sec):
    """(điện, khấu hao) VND cho một khoảng dùng."""
    e = wh / 1000 * A.price_kwh
    hw = A.hw_vnd / (A.hw_years * 365 * A.hw_hours_day * 3600) * sec
    return e, hw


def phase_report():
    idle = json.loads((OUT / "idle.json").read_text()) if (OUT / "idle.json").exists() else None
    perf, conc, tasks, probe, cold = load("perf.jsonl"), load("conc.jsonl"), suite_rows(), load("probe.jsonl"), load("cold.jsonl")
    spec = json.loads((OUT / "spec.json").read_text(encoding="utf-8")) if (OUT / "spec.json").exists() else {}
    hw_h = A.hw_vnd / (A.hw_years * 365 * A.hw_hours_day)
    L = [f"# KPI vận hành + chi phí cho mỗi tác vụ thành công — Strata Qwen4 local", "",
         f"{time.strftime('%Y-%m-%d %H:%M')} · RTX 5060 Ti 16 GB · cấu hình hằng ngày (512K YaRN 2, spec 3, MTP 1207) · đo qua proxy 8088 trừ khi ghi khác", "",
         "**Giả định chi phí** (đổi bằng tham số): điện " + f"{A.price_kwh:,.0f} VND/kWh · phần còn lại của máy {A.other_w:.0f} W · hiệu suất nguồn {A.psu_eff:.0%} · "
         f"khấu hao {A.hw_vnd:,.0f} VND / {A.hw_years:g} năm / {A.hw_hours_day:g} giờ mỗi ngày = {hw_h:,.0f} VND/giờ · 1 USD = {A.usd:,.0f} VND. "
         "GPU đo bằng nvidia-smi, gói CPU đo bằng bộ đếm RAPL; RAM/bo mạch/quạt là giả định.", ""]

    # 3. Tốc độ
    L += ["## 1. Tốc độ xử lý", "", "| Loại yêu cầu | n | TTFT P50 | TTFT P95 | TTFT P99 | Chữ trả lời đầu (TTFA) P50 | TPS P50 | E2E P50 | E2E P95 | Đúng |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    kinds = [("chat", "Chat ngắn (proxy tự chọn mức nghĩ)"), ("doc2K", "Prompt mới 2K, không nghĩ"), ("doc8K", "Prompt mới 8K, không nghĩ"),
             ("doc32K", "Prompt mới 32K, không nghĩ"), ("tiep32K", "Câu hỏi tiếp trên hội thoại 32K có cache")]
    for k, name in kinds:
        xs = [r for r in perf if r["kind"] == k and r["status"] == "ok"]
        if not xs: continue
        c = [r.get("correct") for r in xs if "correct" in r]
        if k != "chat":
            name = re.sub(r"\d+K", f"~{pct([r['prompt_tokens'] for r in xs], .5) / 1000:.0f}K token", name, count=1)
        L.append(f"| {name} | {len(xs)} | {f(pct([r['ttft'] for r in xs], .5))} s | {f(pct([r['ttft'] for r in xs], .95))} s | {f(pct([r['ttft'] for r in xs], .99))} s | "
                 f"{f(pct([r['ttfa'] for r in xs], .5))} s | {f(pct([r['tps'] for r in xs], .5), 1)} | {f(pct([r['e2e'] for r in xs], .5))} s | {f(pct([r['e2e'] for r in xs], .95))} s | "
                 f"{(str(sum(c)) + '/' + str(len(c))) if c else '—'} |")
    tk = [r for r in tasks if r.get("ttft") is not None]
    allt = [r["ttft"] for r in perf + tk if r.get("ttft") is not None] + [x for r in tasks for x in r.get("ttft_list", [])]
    L += ["", f"TTFT trên **mọi yêu cầu** của buổi đo (n={len(allt)}): P50 {f(pct(allt, .5))} s · P95 {f(pct(allt, .95))} s · P99 {f(pct(allt, .99))} s · lớn nhất {f(max(allt) if allt else None)} s. "
          "P99 chỉ đáng tin khi n ≥ 100; dưới mức đó nó gần như là giá trị lớn nhất.", "",
          "TTFT = token đầu tiên (kể cả token suy nghĩ). TTFA = chữ đầu tiên của câu trả lời (người dùng thật sự thấy). Với mức nghĩ high, TTFA ≈ thời gian suy nghĩ.", ""]
    # tasks E2E
    L += ["| Bộ tác vụ | E2E P50 | E2E P95 | TPS P50 (sinh) | Token ra TB |", "|---|---|---|---|---|"]
    for s in dict.fromkeys(r["suite"] for r in tasks):
        xs = [r for r in tasks if r["suite"] == s]
        L.append(f"| {s} | {f(pct([r['wall'] for r in xs], .5), 0)} s | {f(pct([r['wall'] for r in xs], .95), 0)} s | {f(pct([r.get('tps') for r in xs], .5), 1)} | "
                 f"{sum(r['completion_tokens'] for r in xs) // max(len(xs), 1):,} |")

    # đồng thời
    if conc:
        L += ["", "### Đồng thời", "", "| Cấu hình | c | Tổng tok/s | TPS mỗi luồng | TTFT P50 | TTFT lớn nhất | E2E lớn nhất |", "|---|---|---|---|---|---|---|"]
        for lab in dict.fromkeys(r["label"] for r in conc):
            for c in (1, 2, 4):
                xs = [r for r in conc if r["label"] == lab and r["c"] == c]
                if not xs: continue
                rq = [q for r in xs for q in r["reqs"]]
                L.append(f"| {'1 slot (hằng ngày)' if lab == 'p1' else lab + ' (thử, chưa áp dụng)'} | {c} | {f(pct([r['agg_tps'] for r in xs], .5), 1)} | {f(pct([q['tps'] for q in rq], .5), 1)} | "
                         f"{f(pct([q['ttft'] for q in rq], .5))} s | {f(max(q['ttft'] or 0 for q in rq))} s | {f(max(q['e2e'] for q in rq))} s |")
    if cold:
        L += ["", "### Khởi động nguội (tắt hẳn Strata rồi bật lại, file model đã nằm trong cache RAM của Windows)", "",
              "| Lần | Tới lúc sẵn sàng | Token đầu của yêu cầu đầu | Tổng |", "|---|---|---|---|"]
        for i, r in enumerate(cold, 1):
            L.append(f"| {i} | {f(r.get('ready_s'), 1)} s | {f(r.get('first_ttft'))} s | {f((r.get('ready_s') or 0) + (r.get('first_e2e') or 0), 1)} s |")
        L.append("\nSau khi khởi động lại Windows (file model không còn trong RAM) sẽ chậm hơn vì phải đọc ~50 GB từ SSD; chưa đo.")

    # 4. thông số kỹ thuật
    L += ["", "## 2. Thông số kỹ thuật của model", "", "| Thông số | Giá trị |", "|---|---|"]
    for k, v in spec.items():
        L.append(f"| {k} | {v} |")

    # 5. giới hạn / độ tin cậy
    ok_reqs = [r for r in perf if r["kind"] == "chat" and r["status"] == "ok"]
    allreq = len(perf) + sum(len(r["reqs"]) for r in conc) + sum(r.get("requests", 1) for r in tasks)
    errs = sum(r["status"] != "ok" for r in perf) + sum(q["status"] != "ok" for r in conc for q in r["reqs"]) + sum(r.get("errors", 0) for r in tasks)
    trunc = sum(r.get("finish") == "length" for r in perf + tasks)
    up = (sum(p["ok"] for p in probe) / len(probe) * 100) if probe else None
    chat_e2e = pct([r["e2e"] for r in ok_reqs], .5); chat_tps = pct([r["tps"] for r in ok_reqs], .5)
    d32 = [r for r in perf if r["kind"] == "doc32K" and r["status"] == "ok" and r.get("ttft")]
    pp = pct([(r["prompt_tokens"] or 0) / r["ttft"] for r in d32], .5)
    best = max([r["agg_tps"] for r in conc if r["c"] == 4] or [0])
    L += ["", "## 3. Giới hạn sử dụng và độ tin cậy", "",
          "Local không có hạn mức áp đặt như API; con số dưới đây là **công suất thực tế** máy làm được (1 slot, chạy liên tục).", "",
          "| Thông số | Giá trị | Ghi chú |", "|---|---|---|",
          f"| RPM (chat ngắn) | {f(60 / chat_e2e if chat_e2e else None, 1)} | 60 / E2E trung vị; yêu cầu xếp hàng, không bị từ chối |",
          f"| TPM ra (sinh) | {f(chat_tps * 60 if chat_tps else None, 0)} | 1 luồng; nhiều luồng tối đa {f(best * 60, 0)} (c=4) |",
          f"| TPM vào (đọc prompt) | {f(pp * 60 if pp else None, 0)} | prompt mới ~65K token; dài hơn thì chậm dần (xem bảng prefill) |",
          f"| RPD | {f(60 / chat_e2e * 1440 if chat_e2e else None, 0)} | chat ngắn, chạy 24/24 |",
          "| Rate limit | Không có | Giới hạn thật là 1 yêu cầu được xử lý tại một thời điểm |",
          f"| Uptime trong buổi đo | {f(up, 2)}% ({len(probe)} lần kiểm /health) | Lâu dài cần chạy kiểm tra định kỳ (chưa cài) |",
          f"| Error rate | {f(errs / allreq * 100 if allreq else None, 2)}% ({errs}/{allreq} yêu cầu) | Lỗi HTTP / mất kết nối |",
          f"| Bị cắt vì hết max_tokens | {trunc} | Không tính là lỗi server nhưng tính là thất bại tác vụ |"]
    if idle:
        iw = (idle["gpu_w"] + idle["cpu_w"] + A.other_w) / A.psu_eff
        L.append(f"| Công suất khi rảnh (model nạp sẵn) | {f(iw, 0)} W ổ cắm (GPU {f(idle['gpu_w'], 0)} W, CPU {f(idle['cpu_w'], 0)} W) | "
                 f"Để server bật 24/24: {f(iw * 24 / 1000, 2)} kWh ≈ {f(iw * 24 / 1000 * A.price_kwh, 0)} VND/ngày |")

    # CPST
    L += ["", "## 4. Chi phí cho mỗi tác vụ thành công (CPST)", "",
          "CPST = tổng chi phí của **mọi lần thử** (kể cả lần sai) ÷ số lần thành công. Chi phí biên = chỉ tiền điện (phần cứng đã mua sẵn); "
          "chi phí đầy đủ = điện + khấu hao phần cứng theo thời gian chạy.", "",
          "| Bộ tác vụ | Thành công | Token vào / ra TB | Thời gian TB | Điện TB mỗi lần (Wh) | W trung bình (GPU+CPU) | **CPST biên** | CPST đầy đủ | Thời gian cho 1 thành công | Token ra cho 1 thành công |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    summ = {}
    for s in dict.fromkeys(r["suite"] for r in tasks):
        xs = [r for r in tasks if r["suite"] == s]; n = len(xs); ok = sum(bool(r["correct"]) for r in xs)
        wh = sum(r["wall_wh"] for r in xs); sec = sum(r["wall"] for r in xs)
        e, hw = vnd(wh, sec)
        pin = sum(r.get("prompt_tokens") or 0 for r in xs); pout = sum(r["completion_tokens"] for r in xs)
        w = sum((r["gpu_wh"] + r["cpu_wh"]) for r in xs) / (sec / 3600) if sec else 0
        cb = e / ok if ok else None; cf = (e + hw) / ok if ok else None
        summ[s] = {"n": n, "ok": ok, "wh": wh, "sec": sec, "vnd_e": e, "vnd_hw": hw, "tok_in": pin, "tok_out": pout, "cpst_e": cb, "cpst_full": cf}
        L.append(f"| {s} | {ok}/{n} ({ok / n:.0%}) | {pin // n:,} / {pout // n:,} | {sec / n:.0f} s | {f(wh / n, 2)} | {f(w, 0)} | "
                 f"**{f(cb, 0)} VND** ({f(cb / A.usd * 100 if cb else None, 3)} ¢) | {f(cf, 0)} VND | {f(sec / ok / 60 if ok else None, 1)} phút | {(pout // ok if ok else 0):,} |")
    if summ:
        T = {k: sum(v[k] for v in summ.values()) for k in ("n", "ok", "wh", "sec", "vnd_e", "vnd_hw", "tok_in", "tok_out")}
        L.append(f"| **Tất cả** | {T['ok']}/{T['n']} | | | {f(T['wh'], 1)} tổng | | **{f(T['vnd_e'] / T['ok'], 0)} VND** | {f((T['vnd_e'] + T['vnd_hw']) / T['ok'], 0)} VND | | |")
        tot = T["tok_in"] + T["tok_out"]
        L += ["", f"Quy ra giá theo token để so với bảng giá API: chi phí biên ≈ **{T['vnd_e'] / tot * 1e6 / A.usd:.3f} USD / 1M token** (vào + ra gộp), "
              f"{T['vnd_e'] / T['tok_out'] * 1e6 / A.usd:.3f} USD / 1M token ra; chi phí đầy đủ ≈ {(T['vnd_e'] + T['vnd_hw']) / T['tok_out'] * 1e6 / A.usd:.3f} USD / 1M token ra.", ""]
        L += ["### So với API (cùng số token mỗi tác vụ)", "",
              "Một API có tỉ lệ thành công s và giá P (USD/1M token) có CPST = (token vào × P_vào + token ra × P_ra) / s. "
              "Model API thường nghĩ ít token hơn và đúng nhiều hơn, nên muốn so công bằng phải chạy chính bộ đề này trên API đó.", "",
              "| Bộ | Hòa vốn với CPST biên của local: giá ra tối đa của API (USD/1M), nếu API đúng 100% | ... nếu API đúng bằng local |", "|---|---|---|"]
        for s, v in summ.items():
            if not v["ok"]: continue
            per_out = v["tok_out"] / v["n"] / 1e6
            L.append(f"| {s} | {v['cpst_e'] / A.usd / per_out:.3f} | {v['cpst_e'] / A.usd * (v['ok'] / v['n']) / per_out:.3f} |")
        for spec_api in A.api:
            p = spec_api.split(":"); name, pi, po = p[0], float(p[1]), float(p[2]); sr = float(p[3]) if len(p) > 3 else None
            L.append(f"\n**{name}** (vào {pi} / ra {po} USD/1M, tỉ lệ thành công {'bằng local' if sr is None else f'{sr:.0%}'}):")
            for s, v in summ.items():
                srr = sr if sr is not None else v["ok"] / v["n"]
                c = (v["tok_in"] / v["n"] * pi + v["tok_out"] / v["n"] * po) / 1e6 * A.usd / srr if srr else None
                L.append(f"- {s}: CPST ≈ {f(c, 0)} VND so với local biên {f(v['cpst_e'], 0)} VND")
    # 5. thông số bổ sung
    chat = [r for r in perf if r["kind"] == "chat" and r["status"] == "ok"]
    every = perf + tasks + [dict(q) for r in conc for q in r["reqs"]]
    rs = lambda xs: (sum(r.get("reasoning_chars") or 0 for r in xs), sum((r.get("reasoning_chars") or 0) + (r.get("content_chars") or 0) for r in xs))
    L += ["", "## 5. Thông số bổ sung nên theo dõi", "", "| Thông số | Giá trị | Ý nghĩa |", "|---|---|---|"]
    L.append(f"| Khoảng cách giữa các token (ITL) P50 / P95 | {f(pct([r.get('itl_p50') for r in chat], .5), 0)} / {f(pct([r.get('itl_p95') for r in chat], .5), 0)} ms "
             f"(chat; khựng lâu nhất {f(max([r.get('itl_max') or 0 for r in chat] or [0]), 0)} ms) | Độ mượt khi chữ chạy ra; MTP trả theo cụm nên P50 thấp, P95 cao hơn |")
    a, b = rs(chat); a2, b2 = rs(tasks)
    L.append(f"| Tỉ lệ phần suy nghĩ | chat {f(a / b * 100 if b else None, 0)}% · tác vụ {f(a2 / b2 * 100 if b2 else None, 0)}% (theo ký tự) | Phần lớn token (và tiền điện) đi vào suy nghĩ, không hiện ra |")
    if tasks:
        wh = sum(r["wall_wh"] for r in tasks); to = sum(r["completion_tokens"] for r in tasks)
        L.append(f"| Hiệu suất năng lượng | {f(to / wh if wh else None, 0)} token ra / Wh ổ cắm · {f(wh / to * 1000 if to else None, 2)} Wh / 1K token | So máy/cấu hình với nhau; cao hơn là rẻ hơn |")
    tmax = max([r.get("temp_max") or 0 for r in every if isinstance(r, dict)] + [0]); vmax = max([r.get("vram_max") or 0 for r in every if isinstance(r, dict)] + [0])
    L.append(f"| Nhiệt độ GPU cao nhất / VRAM cao nhất | {f(tmax, 0)} °C / {f(vmax, 0)} MiB của 16.311 | Theo dõi bóp xung vì nhiệt, tràn VRAM sang RAM chung |")
    ag = [r for r in tasks if r["suite"] == "agent"]
    if ag:
        tb = sum(r.get("bad_tool_calls") or 0 for r in ag); tt = sum(r.get("tool_calls_total") or 0 for r in ag)
        L.append(f"| Tool call hợp lệ (agent) | {tt - tb}/{tt} | Gọi công cụ sai cú pháp làm agent hỏng giữa chừng |")
        L.append(f"| Số lượt cho 1 tác vụ agent | {f(sum(r['requests'] for r in ag) / len(ag), 1)} lượt, {sum(r['prompt_tokens'] for r in ag) // len(ag):,} token vào TB | Agent đọc lại lịch sử mỗi lượt: token vào lớn, nhờ cache mới rẻ |")
    lap = {r["id"]: r for r in tasks if r["suite"] == "l2lap"}; l2 = {r["id"]: r for r in tasks if r["suite"] == "l2"}
    both = [i for i in lap if i in l2]
    if both:
        same_ok = sum(lap[i]["correct"] == l2[i]["correct"] for i in both); same_ans = sum(str(lap[i].get("got")) == str(l2[i].get("got")) for i in both)
        L.append(f"| Độ ổn định khi chạy lại cùng đề | cùng đúng/sai {same_ok}/{len(both)} · cùng đáp án {same_ans}/{len(both)} | Thấp thì nên cho chạy 2 lần và so (tốn gấp đôi) |")
    tp = [r for r in perf if r["kind"] == "tiep32K" and r.get("prompt_tokens")]
    if tp:
        L.append(f"| Trúng cache hội thoại | {f(sum((r.get('cached_tokens') or 0) for r in tp) / sum(r['prompt_tokens'] for r in tp) * 100, 1)}% token prompt (câu hỏi tiếp trên hội thoại ~65K) | Trượt cache = đọc lại cả hội thoại, chờ lâu |")
    dc = [r for r in perf if r["kind"].startswith("doc") or r["kind"] == "tiep32K"]
    if dc:
        L.append(f"| Tra cứu đúng trong ngữ cảnh dài | {sum(bool(r.get('correct')) for r in dc)}/{len(dc)} (prompt ~4K–65K token) | Mốc 128K–448K: xem bảng prefill lab |")
    L.append(f"| Bị cắt vì hết max_tokens | {trunc} | Trả lời dở dang = thất bại |")
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps({"suites": summ, "errors": errs, "requests": allreq, "uptime_pct": up}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(L)); print("KPI_REPORT_DONE")


phases = A.phases.split(",")
need_power = any(p in phases for p in ("idle", "perf", "conc", "tasks"))
stop = threading.Event()
if need_power:
    PW.start(); threading.Thread(target=probe_loop, args=(stop,), daemon=True).start()
try:
    for ph in phases:
        {"idle": phase_idle, "perf": phase_perf, "conc": phase_conc, "tasks": phase_tasks, "report": phase_report}[ph]()
finally:
    stop.set()
    if need_power: PW.stop()
print("KPI_PHASES_DONE", A.phases)
