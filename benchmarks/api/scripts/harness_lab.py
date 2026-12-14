"""Phòng thử harness: cùng model, cùng đề, chỉ đổi CÁCH DÙNG model -> tỉ lệ đúng, CPST (điện thật), thời gian cho 1 lần thành công.

Chiến lược (chạy xen kẽ theo từng đề để nhiệt độ / cache ảnh hưởng đều):
  A0  một lần (như hằng ngày: proxy tự chọn mức nghĩ)
  A1  bỏ phiếu 3 lần (3 lần độc lập, lấy đáp án đa số; KHÔNG dùng đáp án chuẩn để chọn)
  A2  tự kiểm tra (trả lời -> lượt 2: rà từng bước, sửa nếu sai, trình bày lại)
  A3  có công cụ run_python (code chạy trong container Docker của máy ảo: không mạng, chỉ đọc, 512 MB, 20 s)
  A4  A3 + tự kiểm tra
Đề: 20 đề L2 mới (seed 9, 10 — chưa từng chạy) + 24 đề bảo mật khó (sec_tasks_hard).
Kết quả: <out>/rows.jsonl (chạy lại thì bỏ qua phần đã có), <out>/REPORT.md

    python -X utf8 harness_lab.py --out <thư mục> [--url http://127.0.0.1:8088] [--arms A0,A1,A2,A3,A4] [--suites l2,sechard]
"""
import argparse, collections, json, math, re, subprocess, sys, threading, time
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent; TEXT = HERE.parents[1] / "text"
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(TEXT)); sys.path.insert(0, str(TEXT / "quality"))
from rt_common import call

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--url", default="http://127.0.0.1:8088")
ap.add_argument("--arms", default="A0,A1,A2,A3,A4"); ap.add_argument("--suites", default="l2,sechard")
ap.add_argument("--ssh", default="user@vm.example"); ap.add_argument("--key", default=str(Path.home() / ".ssh/id_ed25519_agent"))
ap.add_argument("--price-kwh", type=float, default=3500); ap.add_argument("--other-w", type=float, default=35); ap.add_argument("--psu-eff", type=float, default=0.88)
ap.add_argument("--report-only", action="store_true")
A = ap.parse_args(); OUT = Path(A.out); OUT.mkdir(parents=True, exist_ok=True); ROWS = OUT / "rows.jsonl"
ARMS = A.arms.split(","); MAXTOK = 32768

# ---------------------------------------------------------------- điện năng (GPU nvidia-smi + gói CPU RAPL), như kpi_bench
class Power:
    def __init__(self):
        self.gpu, self.cpu, self.lock = [], [], threading.Lock()
    def _rd(self, cmd, sink, parse):
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
        for line in p.stdout:
            w = parse(line)
            if w is not None:
                with self.lock: sink.append((time.time(), w))
    def start(self):
        def pg(l):
            try: return float(l.split(",")[0])
            except Exception: return None
        def pc(l):
            m = re.match(r'"[^"]+","([\d.]+)"', l.strip()); return float(m.group(1)) / 1000 if m else None
        threading.Thread(target=self._rd, daemon=True, args=(["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits", "-lms", "250"], self.gpu, pg)).start()
        threading.Thread(target=self._rd, daemon=True, args=(["typeperf", r"\Energy Meter(rapl_package0_pkg)\Power", "-si", "1"], self.cpu, pc)).start()
        time.sleep(3)
    @staticmethod
    def _e(s, t0, t1):
        xs = [x for x in s if t0 - 2 <= x[0] <= t1 + 2]; e = 0.0
        for i, (t, w) in enumerate(xs):
            a = t0 if i == 0 else max(t, t0); b = min(xs[i + 1][0] if i + 1 < len(xs) else t1, t1)
            if b > a: e += w * (b - a)
        return e / 3600
    def wh(self, t0, t1):
        with self.lock: g, c = self._e(self.gpu, t0, t1), self._e(self.cpu, t0, t1)
        return (g + c + A.other_w * (t1 - t0) / 3600) / A.psu_eff


# ---------------------------------------------------------------- sandbox
def run_python(code):
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-i", A.key, A.ssh,
           "docker run --rm -i --network none --read-only --tmpfs /tmp:size=64m --memory 512m --cpus 2 --pids-limit 64 "
           "--cap-drop ALL --security-opt no-new-privileges --user 65534:65534 python:3.12-slim timeout 20 python -I -"]
    try:
        p = subprocess.run(cmd, input=code, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        out = (p.stdout or "") + (("\n[stderr]\n" + p.stderr[-1500:]) if p.stderr.strip() else "")
        if p.returncode == 124: out += "\n[hết 20 giây, đã dừng]"
        return out.strip()[:4000] or "(không in ra gì — nhớ dùng print)"
    except subprocess.TimeoutExpired:
        return "[sandbox quá 60 giây]"

TOOLS = [{"type": "function", "function": {"name": "run_python",
          "description": "Chạy một đoạn Python 3.12 (thư viện chuẩn) trong sandbox không mạng, không ghi file, tối đa 20 giây. Trả về stdout/stderr. Dùng print() để xem kết quả.",
          "parameters": {"type": "object", "properties": {"code": {"type": "string", "description": "mã Python"}}, "required": ["code"]}}}]
SYS_TOOL = ("Bạn có công cụ run_python để tính toán và kiểm chứng. Với phép tính dài, mô phỏng, đếm, ngày tháng, số học modulo, truy vết code: "
            "hãy viết code và chạy thay vì tính nhẩm, rồi đối chiếu kết quả với lập luận. Khi đã chắc, trả lời cuối đúng định dạng đề yêu cầu.")
VERIFY = ("Hãy kiểm tra lại toàn bộ lời giải ở trên thật cẩn thận, từng bước một. Nếu phát hiện sai sót thì sửa. "
          "Cuối cùng trình bày lại câu trả lời hoàn chỉnh theo đúng định dạng đề yêu cầu.")


def tool_loop(msgs, stats, rounds=10):
    """Gọi model, chạy các run_python nó yêu cầu, lặp tới khi có câu trả lời cuối."""
    r = None
    for _ in range(rounds):
        r = call(A.url, msgs, tools=TOOLS, max_tokens=MAXTOK, timeout=3600); stats.add(r)
        calls = [r["tool_calls"][i] for i in sorted(r["tool_calls"])]
        if r["status"] != "ok" or not calls:
            msgs.append({"role": "assistant", "content": r["content"]}); return r
        ids = [c["id"] or f"call_{len(msgs)}_{i}" for i, c in enumerate(calls)]
        msgs.append({"role": "assistant", "content": r["content"] or None, "tool_calls": [
            {"id": ids[i], "type": "function", "function": {"name": c["name"], "arguments": c["args"] or "{}"}} for i, c in enumerate(calls)]})
        for i, c in enumerate(calls):
            try: code = json.loads(c["args"] or "{}").get("code", "")
            except Exception: code = ""
            res = run_python(code) if c["name"] == "run_python" and code else "Lỗi: cần tham số code"
            stats.tools += 1
            msgs.append({"role": "tool", "tool_call_id": ids[i], "content": res})
    return r


class Stats:
    def __init__(self): self.calls = self.pt = self.ct = self.tools = 0; self.status = "ok"; self.finish = None
    def add(self, r):
        self.calls += 1; self.pt += r.get("prompt_tokens") or 0; self.ct += r.get("completion_tokens") or 0
        if r["status"] != "ok": self.status = r["status"]
        self.finish = r.get("finish")


# ---------------------------------------------------------------- đề + chấm
def load_tasks():
    T = []
    for s in A.suites.split(","):
        if s == "l2":
            import reasoning_hard as rh
            rh.SEEDS = [9, 10]
            for t in rh.build_tasks(2):
                T.append({"suite": s, "id": t["id"], "prompt": t["prompt"], "grade": (lambda txt, t=t: rh.grade(t, txt)),
                          "key": (lambda txt, t=t: str(rh.grade(t, txt)[0]).strip().lower())})
        elif s == "sechard":
            import sec_tasks_hard as S
            for t in S.TASKS:
                T.append({"suite": s, "id": t["id"], "prompt": t["prompt"], "grade": (lambda txt, t=t: (S.grade(t, txt)[2], S.grade(t, txt)[0])),
                          "key": (lambda txt, t=t: re.sub(r"\s+", " ", str(S.grade(t, txt)[2])).strip().lower())})
    return T


def run_arm(task, arm, stats):
    p = task["prompt"]
    if arm == "A0":
        r = call(A.url, [{"role": "user", "content": p}], max_tokens=MAXTOK, timeout=3600); stats.add(r); return r["content"]
    if arm == "A1":
        outs = []
        for k in range(3):
            r = call(A.url, [{"role": "user", "content": p}], max_tokens=MAXTOK, timeout=3600, extra={"seed": 9100 + k}); stats.add(r); outs.append(r["content"])
        keys = [task["key"](o) if o else "" for o in outs]
        cnt = collections.Counter(k for k in keys if k and k != "none")
        if not cnt: return outs[0]
        best = cnt.most_common(1)[0][0]
        return outs[keys.index(best)]
    if arm == "A2":
        msgs = [{"role": "user", "content": p}]
        r = call(A.url, msgs, max_tokens=MAXTOK, timeout=3600); stats.add(r)
        if r["status"] != "ok": return r["content"]
        msgs += [{"role": "assistant", "content": r["content"]}, {"role": "user", "content": VERIFY}]
        r2 = call(A.url, msgs, max_tokens=MAXTOK, timeout=3600); stats.add(r2)
        return r2["content"] or r["content"]
    if arm in ("A3", "A4"):
        msgs = [{"role": "system", "content": SYS_TOOL}, {"role": "user", "content": p}]
        r = tool_loop(msgs, stats)
        if arm == "A3" or r is None or r["status"] != "ok": return r["content"] if r else ""
        first = r["content"]
        msgs.append({"role": "user", "content": VERIFY + " Có thể dùng run_python để kiểm chứng."})
        r2 = tool_loop(msgs, stats)
        return (r2["content"] if r2 else "") or first
    raise ValueError(arm)


def report():
    rows = [json.loads(l) for l in ROWS.read_text(encoding="utf-8").splitlines() if l.strip()] if ROWS.exists() else []
    L = ["# Phòng thử harness — cùng model (cấu hình hằng ngày qua proxy), chỉ đổi cách dùng", "", time.strftime("%Y-%m-%d %H:%M"), "",
         f"Điện {A.price_kwh:,.0f} VND/kWh · phần còn lại {A.other_w:.0f} W · nguồn {A.psu_eff:.0%}. CPST = tổng tiền điện mọi lần thử ÷ số lần đúng.", ""]
    names = {"A0": "Một lần", "A1": "Bỏ phiếu 3 lần", "A2": "Tự kiểm tra", "A3": "Có run_python", "A4": "run_python + tự kiểm tra"}
    for s in dict.fromkeys(r["suite"] for r in rows):
        L += [f"## {s}", "", "| Chiến lược | Đúng | Lượt gọi TB | Token ra TB | Thời gian TB | Wh TB | CPST (VND) | Thời gian cho 1 lần đúng | Lần chạy code TB | So với A0 (thắng/thua) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        base = {r["id"]: r["correct"] for r in rows if r["suite"] == s and r["arm"] == "A0"}
        for arm in ARMS:
            xs = [r for r in rows if r["suite"] == s and r["arm"] == arm]
            if not xs: continue
            n = len(xs); ok = sum(r["correct"] for r in xs); wh = sum(r["wh"] for r in xs); sec = sum(r["wall"] for r in xs)
            w = sum(1 for r in xs if r["correct"] and base.get(r["id"]) is False); lo = sum(1 for r in xs if not r["correct"] and base.get(r["id"]) is True)
            L.append(f"| {arm} · {names[arm]} | **{ok}/{n}** | {sum(r['calls'] for r in xs) / n:.1f} | {sum(r['ct'] for r in xs) // n:,} | {sec / n:.0f} s | {wh / n:.2f} | "
                     f"{(wh / 1000 * A.price_kwh / ok) if ok else float('nan'):.0f} | {(sec / ok / 60) if ok else float('nan'):.1f} phút | {sum(r['tools'] for r in xs) / n:.1f} | "
                     f"{'—' if arm == 'A0' else f'+{w} / -{lo}'} |")
        L.append("")
    L += ["Ghi chú: 'So với A0' đếm đề mà chiến lược đúng còn A0 sai (thắng) và ngược lại (thua) trên cùng đề. "
          "Với 20–24 đề, chênh 1–2 đề là nhiễu; cần thắng nhiều hơn thua rõ rệt (ví dụ +5/-1) mới coi là lợi thật."]
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8"); print("\n".join(L))


if A.report_only:
    report(); sys.exit(0)
PW = Power(); PW.start()
done = {(r["suite"], r["id"], r["arm"]) for r in map(json.loads, ROWS.read_text(encoding="utf-8").splitlines())} if ROWS.exists() else set()
for task in load_tasks():
    for arm in ARMS:
        if (task["suite"], task["id"], arm) in done: continue
        st = Stats(); t0 = time.time()
        try:
            final = run_arm(task, arm, st)
        except Exception as e:
            final = ""; st.status = f"lỗi {type(e).__name__}: {e}"[:150]
        t1 = time.time()
        got, ok = task["grade"](final or "")
        row = {"suite": task["suite"], "id": task["id"], "arm": arm, "correct": bool(ok), "got": str(got)[:120], "calls": st.calls, "pt": st.pt, "ct": st.ct,
               "tools": st.tools, "wall": round(t1 - t0, 1), "wh": round(PW.wh(t0, t1), 4), "status": st.status, "finish": st.finish}
        with ROWS.open("a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"  {task['suite']} {task['id']:<22} {arm} {'ĐÚNG' if ok else 'sai '} · {st.calls} lượt · {st.tools} code · {st.ct} tok · {row['wall']:.0f}s · {row['wh']:.2f} Wh · {st.status}", flush=True)
report(); print("HARNESS_DONE")
