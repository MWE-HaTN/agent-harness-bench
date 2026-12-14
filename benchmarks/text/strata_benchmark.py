"""
===============================================================================
 BENCHMARK STRATA  —  đo model đang chạy trong Strata qua API (không tự khởi động server)
===============================================================================

 Dùng lại đúng bộ đề và hàm chấm điểm của benchmark.py (quality\\tasks.py, quality\\long_context.py),
 nên điểm so được với các lần chạy llama.cpp CÙNG phiên bản bộ đề. Khác biệt cần nhớ:
   - Strata không có /tokenize: số token lấy từ "usage.prompt_tokens" của server.
   - Tham số lấy mẫu do Strata/--reasoning-effort quyết định, không phải reasoning-budget của llama-server.

 CÁCH CHẠY (mỗi lần một model; server Strata phải đang chạy)
   1. Chạy run-<model>.bat trong thư mục Strata, đợi dòng "ready".
   2. cd <thư mục kit>\\text
      python strata_benchmark.py --label qwen-iq2_xs
      python strata_benchmark.py --label sc117-iq3_s --sizes 1024,32768,131072

 SO SÁNH NHIỀU LẦN CHẠY
      python strata_benchmark.py --compare results\\strata-A results\\strata-B

 KẾT QUẢ
   results\\strata-<nhãn>-<ngày-giờ>\\REPORT.md      báo cáo đầy đủ
   results\\strata-<nhãn>-<ngày-giờ>\\raw\\*.json    số liệu thô từng câu / từng mức context
   results\\strata-<nhãn>-<ngày-giờ>\\answers\\       câu trả lời đầy đủ để chấm tay

 TÙY CHỌN
   --sizes 1024,32768,131072   các mức context cần đo (tự bỏ mức lớn hơn max_context của server)
   --skip-quality / --skip-longctx
   --reasoning-effort none|low|medium|high   (mặc định medium)
   --api-key KEY               nếu server bật khóa
   --no-exec                   không chạy code do model viết
   --resume DIR                chạy tiếp, bỏ qua phần đã có
===============================================================================
"""

import argparse
import ctypes
import json
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "quality"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from tasks import TASKS  # noqa: E402
from run_quality import grade as grade_quality  # noqa: E402
import long_context as lc  # noqa: E402

BENCH_VERSION = ("strata-v1 (2026-10-09): 15 câu chất lượng + long-context 5 dữ kiện, dùng lại tasks.py / "
                 "long_context.py của benchmark.py v2.3; gọi qua API Strata, token đếm bằng usage của server")
MACHINE = "RTX 5060 Ti 16GB · i5-14600K · 64GB RAM · Windows 11"


# ------------------------------------------------------------------ HTTP

class Api:
    def __init__(self, url, key):
        self.url = url.rstrip("/")
        self.engine = "strata"  # wait_ready() đặt lại thành "llama" nếu server là llama-server
        self.headers = {"Content-Type": "application/json"}
        if key:
            self.headers["Authorization"] = f"Bearer {key}"

    def get(self, path, timeout=30):
        req = urllib.request.Request(self.url + path, headers=self.headers)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))

    def post(self, path, payload, timeout=600):
        req = urllib.request.Request(self.url + path, data=json.dumps(payload).encode("utf-8"),
                                     headers=self.headers)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))

    def stream(self, payload, timeout):
        return urllib.request.urlopen(
            urllib.request.Request(self.url + "/v1/chat/completions", data=json.dumps(payload).encode("utf-8"),
                                   headers=self.headers), timeout=timeout)


def add_sampling_args(ap):
    """Tham số sampling cho llama-server (Strata tự quyết, bỏ qua các cờ này)."""
    for name, typ in (("temperature", float), ("top-p", float), ("top-k", int), ("min-p", float)):
        ap.add_argument(f"--{name}", type=typ, default=None)


def collect_sampling(args):
    d = {"temperature": args.temperature, "top_p": args.top_p, "top_k": args.top_k, "min_p": args.min_p}
    args.sampling = {k: v for k, v in d.items() if v is not None}


def wait_ready(api, seconds=900):
    end = time.time() + seconds
    while time.time() < end:
        try:
            h = api.get("/health", 10)
            if h.get("loaded", h.get("status") == "ok"):
                api.engine = "strata" if h.get("service") == "strata" else "llama"
                if api.engine == "llama" and not h.get("max_context"):
                    try:  # llama-server: n_ctx và tên model nằm ở /props
                        pr = api.get("/props", 10)
                        h["max_context"] = (pr.get("default_generation_settings") or {}).get("n_ctx")
                        h["model"] = Path(pr.get("model_path") or "llama-server").stem
                        h["service"] = "llama-server"
                    except Exception:
                        pass
                return h
        except Exception:
            pass
        time.sleep(5)
    return None


# --------------------------------------------------------------- monitor

class Monitor:
    """Mỗi 2 giây: nhiệt độ / công suất / VRAM của GPU và RAM hệ thống đang dùng."""

    class _MemStatus(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tp", ctypes.c_ulonglong),
                    ("ap", ctypes.c_ulonglong), ("tpf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong),
                    ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("ae", ctypes.c_ulonglong)]

    def __init__(self):
        self.gpu, self.ram = [], []
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _ram_gb(self):
        s = self._MemStatus()
        s.l = ctypes.sizeof(s)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
        return (s.tp - s.ap) / 1024 ** 3

    def _run(self):
        while not self._stop.is_set():
            try:
                out = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu,power.draw,memory.used",
                                      "--format=csv,noheader,nounits"], capture_output=True, text=True,
                                     timeout=10).stdout
                self.gpu.append(tuple(float(x) for x in out.strip().splitlines()[0].split(",")))
            except Exception:
                pass
            try:
                self.ram.append(self._ram_gb())
            except Exception:
                pass
            self._stop.wait(2.0)

    def start(self):
        self._t.start()
        return self

    def stop(self):
        self._stop.set()
        self._t.join(timeout=15)
        d = {}
        if self.gpu:
            t, p, v = zip(*self.gpu)
            d.update(temp_max_c=int(max(t)), power_avg_w=round(sum(p) / len(p), 1),
                     power_max_w=round(max(p), 1), vram_peak_gb=round(max(v) / 1024, 1))
        if self.ram:
            d.update(ram_peak_gb=round(max(self.ram), 1))
        return d


# ------------------------------------------------------------------ chat

def chat(api, prompt, args, max_tokens, timeout, effort):
    payload = {"model": "strata", "messages": [{"role": "user", "content": prompt}],
               "max_tokens": max_tokens, "stream": True, "stream_options": {"include_usage": True},
               "reasoning_effort": effort}
    if api.engine == "llama":  # llama-server không có reasoning_effort; sampling lấy từ tham số dòng lệnh
        payload.pop("reasoning_effort")
        payload.update(getattr(args, "sampling", {}))
    answer, reasoning, usage, timings, finish = [], [], {}, {}, None
    t0 = time.time()
    first = None
    status = "ok"
    try:
        with api.stream(payload, timeout) as resp:
            for raw in resp:
                if time.time() - t0 > timeout:
                    status = "timeout"
                    break
                line = raw.decode("utf-8", errors="replace").strip()
                if not line.startswith("data: "):
                    continue
                if line[6:] == "[DONE]":
                    break
                chunk = json.loads(line[6:])
                usage = chunk.get("usage") or usage
                timings = chunk.get("timings") or timings
                for ch in chunk.get("choices", []):
                    d = ch.get("delta") or {}
                    if (d.get("reasoning_content") or d.get("content")) and first is None:
                        first = time.time()
                    if d.get("reasoning_content"):
                        reasoning.append(d["reasoning_content"])
                    if d.get("content"):
                        answer.append(d["content"])
                    finish = ch.get("finish_reason") or finish
    except Exception as e:
        return {"answer": "".join(answer), "reasoning": "".join(reasoning), "status": f"lỗi: {e}",
                "wall_s": round(time.time() - t0, 1), "prefill_s": 0, "decode_tok_s": 0, "pp_tok_s": 0,
                "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens")}
    end = time.time()
    if status == "ok" and finish == "length":
        status = "truncated"
    ctoks = usage.get("completion_tokens") or (len(answer) + len(reasoning))
    ptoks = usage.get("prompt_tokens")
    prefill = (first or end) - t0
    dec = (ctoks - 1) / (end - first) if first and end > first and ctoks > 1 else 0
    return {"answer": "".join(answer), "reasoning": "".join(reasoning), "status": status,
            "wall_s": round(end - t0, 1), "prefill_s": round(prefill, 1), "decode_tok_s": round(dec, 1),
            "pp_tok_s": round(ptoks / prefill, 1) if ptoks and prefill > 0 else 0,
            "prompt_tokens": ptoks, "completion_tokens": ctoks, "finish": finish, "timings": timings}


def count_tokens(api, text):
    """Số token của text theo server (usage.prompt_tokens, đã gồm vài chục token của chat template)."""
    payload = {"model": "strata", "messages": [{"role": "user", "content": text}],
               "max_tokens": 1, "reasoning_effort": "none"}
    if api.engine == "llama":
        payload.pop("reasoning_effort")
    r = api.post("/v1/chat/completions", payload, 1800)
    return r["usage"]["prompt_tokens"]


def sized_prompt(api, target):
    """Prompt dài ~target token. Hiệu chỉnh bằng mẫu nhỏ (seed riêng, không trùng prefix với prompt thật
    để tránh cache), rồi ngoại suy tuyến tính; số token thật lấy từ usage của lần hỏi chính."""
    base = count_tokens(api, "x")
    for n_cal in (3000, 600):  # mẫu lớn để sai số ngoại suy nhỏ (<1%); 600 dòng nếu server có context nhỏ
        cal = lc.build_doc(lc.filler(n_cal, seed=991))
        try:
            per_line = (count_tokens(api, cal) - base) / n_cal
            break
        except urllib.error.HTTPError:
            if n_cal == 600:
                raise
    q = count_tokens(api, lc.QUESTION) - base + 64
    n = int((target - q - base) / per_line)
    seed = 7 + target  # mỗi mức một seed: tránh prefix cache giữa các mức
    doc = lc.build_doc(lc.insert_needles(lc.filler(n, seed=seed)))
    return "SỔ GHI CHÉP KIỂM KÊ:\n\n" + doc + "\n\n" + lc.QUESTION


# ----------------------------------------------------------------- tests

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    except OSError:  # file biến mất/bị khóa giữa chừng (vd. phần mềm diệt virus chặn): coi như chưa có
        return None


def run_quality(api, out, args):
    mon = Monitor().start()
    try:
        for task in TASKS:
            f = out / "raw" / f"q_{task['id']}.json"
            if load(f):
                continue
            print(f"  - {task['id']} ", end="", flush=True)
            res = chat(api, task["prompt"], args, args.max_tokens, args.task_timeout, args.reasoning_effort)
            score, checks = grade_quality(task, res["answer"], args)
            res.update({"task": task["id"], "category": task["category"], "score": score,
                        "checks": [[n, s, note] for n, s, note in checks]})
            save(f, res)
            lines = [f"# {task['id']}", "",
                     f"Điểm tự động: **{score * 100:.0f}** · {res['status']} · {res['wall_s']}s · "
                     f"{res['decode_tok_s']} tok/s", "", "| Kiểm tra | Đạt | Ghi chú |", "|---|---|---|"]
            lines += [f"| {n} | {s * 100:.0f}% | {note} |" for n, s, note in checks]
            lines += ["", f"**Tiêu chí chấm tay:** {task['rubric']}", ""]
            if res["reasoning"]:
                lines += ["<details><summary>Phần suy nghĩ</summary>", "", res["reasoning"], "", "</details>", ""]
            lines += ["## Câu trả lời", "", res["answer"]]
            p = out / "answers" / f"{task['id']}.md"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("\n".join(lines), encoding="utf-8")
            print(f"{score * 100:.0f}đ · {res['decode_tok_s']} tok/s · {res['wall_s']:.0f}s · {res['status']}",
                  flush=True)
    finally:
        save(out / "raw" / "_quality_gpu.json", mon.stop())


def run_longctx(api, out, args, max_ctx):
    for ctx in [int(s) for s in args.sizes.split(",")]:
        f = out / "raw" / f"lc_{ctx}.json"
        k = f"{ctx // 1024}k"
        if ctx > max_ctx:
            print(f"  - {k}: vượt max_context của server ({max_ctx}), bỏ qua")
            save(f, {"ctx": ctx, "status": f"vượt max_context ({max_ctx})"})
            continue
        prev = load(f) or {}
        if prev.get("score") is not None and not str(prev.get("status", "")).startswith("lỗi"):
            continue
        print(f"  - {k} ", end="", flush=True)
        mon = Monitor().start()
        row = {"ctx": ctx}
        try:
            prompt = sized_prompt(api, ctx - args.lc_max_tokens - 1024)
            res = chat(api, prompt, args, args.lc_max_tokens, args.longctx_timeout, args.reasoning_effort)
        except Exception as e:
            res = {"answer": "", "reasoning": "", "status": f"lỗi: {e}", "wall_s": 0, "prefill_s": 0,
                   "decode_tok_s": 0, "pp_tok_s": 0, "prompt_tokens": None, "completion_tokens": None}
        row["gpu"] = mon.stop()
        score, checks = lc.grade(res["answer"])
        row.update({k2: res.get(k2) for k2 in ("status", "wall_s", "prefill_s", "pp_tok_s", "decode_tok_s",
                                               "prompt_tokens", "completion_tokens")})
        row.update({"score": score, "found": [n for n, ok in checks if ok],
                    "answer": res["answer"], "reasoning": res["reasoning"]})
        save(f, row)
        print(f"{score * 100:.0f}đ · prompt {row['prompt_tokens']} tok · nạp {row['prefill_s']:.0f}s "
              f"({row['pp_tok_s']} tok/s) · sinh {row['decode_tok_s']} tok/s · {row['status']}", flush=True)
        if row["status"] != "ok" and not row["status"].startswith("truncated"):
            print("    mức này lỗi/timeout: dừng các mức lớn hơn")
            break


# ---------------------------------------------------------------- report

def pct(x):
    return "–" if x is None else f"{x * 100:.0f}"


def load_run(d):
    d = Path(d)
    q = {t["id"]: load(d / "raw" / f"q_{t['id']}.json") for t in TASKS}
    q = {k: v for k, v in q.items() if v}
    lcs = {}
    for p in sorted((d / "raw").glob("lc_*.json"), key=lambda p: int(p.stem.split("_")[1])):
        lcs[int(p.stem.split("_")[1])] = json.loads(p.read_text(encoding="utf-8"))
    return {"dir": d, "info": load(d / "info.json") or {}, "q": q, "lc": lcs,
            "gpu": load(d / "raw" / "_quality_gpu.json") or {}}


def write_report(out):
    r = load_run(out)
    info = r["info"]
    cats = ["code", "security", "reasoning", "chat"]
    L = [f"# Báo cáo Strata — {info.get('label', out.name)}", "",
         f"Thời điểm: {info.get('started', '')} · Máy: {MACHINE}", "",
         f"**Phiên bản bộ test:** {BENCH_VERSION}", "",
         "## 0. Cấu hình", "",
         "| Mục | Giá trị |", "|---|---|",
         f"| Nhãn | {info.get('label')} |",
         f"| Model (server báo) | {info.get('model')} |",
         f"| max_context của server | {info.get('max_context')} |",
         f"| reasoning_effort | {info.get('reasoning_effort')} |",
         f"| max_tokens (chất lượng / long-context) | {info.get('max_tokens')} / {info.get('lc_max_tokens')} |",
         f"| Server /health | `{json.dumps(info.get('health'), ensure_ascii=False)}` |", ""]

    q = r["q"]
    L += ["## 1. Chất lượng", ""]
    if q:
        tot = sum(v["score"] for v in q.values()) / len(TASKS) if len(q) == len(TASKS) else None
        speeds = [v["decode_tok_s"] for v in q.values() if v.get("decode_tok_s")]
        per = {c: [v["score"] for v in q.values() if c in v["category"].split("+")] for c in cats}
        L += [f"**Điểm tổng: {pct(tot)}** ({len(q)}/{len(TASKS)} câu) · tốc độ sinh trung bình "
              f"{sum(speeds) / len(speeds):.1f} tok/s" if speeds else "", "",
              "| " + " | ".join(c for c in cats) + " |", "|" + "---|" * len(cats),
              "| " + " | ".join(pct(sum(per[c]) / len(per[c])) if per[c] else "–" for c in cats) + " |", "",
              "| Câu | Nhóm | Điểm | Trạng thái | Token trả lời | Nạp prompt (s) | Sinh tok/s | Tổng (s) |",
              "|---|---|---|---|---|---|---|---|"]
        for t in TASKS:
            v = q.get(t["id"])
            if v:
                L.append(f"| {t['id']} | {v['category']} | {pct(v['score'])} | {v['status']} | "
                         f"{v.get('completion_tokens') or '–'} | {v['prefill_s']} | {v['decode_tok_s']} | {v['wall_s']:.0f} |")
        L += ["", "### Chi tiết các tiêu chí chấm", "", "| Câu | Tiêu chí | Đạt | Ghi chú |", "|---|---|---|---|"]
        for t in TASKS:
            for n, s, note in (q.get(t["id"]) or {}).get("checks", []):
                L.append(f"| {t['id']} | {n} | {s * 100:.0f}% | {note} |")
        g = r["gpu"]
        if g:
            L += ["", f"GPU trong vòng chất lượng: tối đa {g.get('temp_max_c', '–')}°C · công suất TB "
                      f"{g.get('power_avg_w', '–')} W / tối đa {g.get('power_max_w', '–')} W · VRAM đỉnh "
                      f"{g.get('vram_peak_gb', '–')} GB · RAM hệ thống đỉnh {g.get('ram_peak_gb', '–')} GB"]
    else:
        L.append("*(chưa chạy)*")

    L += ["", "## 2. Long-context (5 dữ kiện giấu ở 8/26/44/62/88%)", ""]
    if r["lc"]:
        L += ["| Mức | Trạng thái | Điểm | Tìm được | Prompt (token) | Nạp prompt (s) | Nạp tok/s | Sinh tok/s | "
              "Tổng (s) | °C max | W max | VRAM đỉnh GB | RAM đỉnh GB |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for ctx, x in r["lc"].items():
            if x.get("score") is None:
                L.append(f"| {ctx // 1024}k | {x['status']} | – | – | – | – | – | – | – | – | – | – | – |")
                continue
            g = x.get("gpu") or {}
            L.append(f"| {ctx // 1024}k | {x['status']} | {pct(x['score'])} | {', '.join(x['found']) or 'không'} | "
                     f"{x['prompt_tokens']} | {x['prefill_s']:.0f} | {x['pp_tok_s']} | {x['decode_tok_s']} | "
                     f"{x['wall_s']:.0f} | {g.get('temp_max_c', '–')} | {g.get('power_max_w', '–')} | "
                     f"{g.get('vram_peak_gb', '–')} | {g.get('ram_peak_gb', '–')} |")
    else:
        L.append("*(chưa chạy)*")
    L += ["", "## 3. Ghi chú", "",
          "- Điểm tự động chỉ kiểm tra dấu hiệu (regex, test code, đáp án); câu trả lời đầy đủ nằm trong `answers\\` để chấm tay.",
          "- `Nạp tok/s` = số token prompt / thời gian tới token đầu tiên; `Sinh tok/s` = (token trả lời − 1) / thời gian từ token đầu tới hết.",
          "- Mỗi mức long-context dùng một seed riêng nên không dính prefix cache của mức trước.", ""]
    (out / "REPORT.md").write_text("\n".join(L), encoding="utf-8")


def compare(dirs):
    runs = [load_run(d) for d in dirs]
    names = [r["info"].get("label", r["dir"].name) for r in runs]
    L = ["# So sánh các lần chạy Strata", "", f"Tạo lúc {datetime.now():%Y-%m-%d %H:%M}", "",
         "| Chỉ số | " + " | ".join(names) + " |", "|---|" + "---|" * len(runs)]

    def row(name, fn):
        L.append(f"| {name} | " + " | ".join(fn(r) for r in runs) + " |")

    row("Điểm chất lượng tổng", lambda r: pct(sum(v["score"] for v in r["q"].values()) / len(TASKS))
        if len(r["q"]) == len(TASKS) else f"dở ({len(r['q'])}/{len(TASKS)})")
    for c in ["code", "security", "reasoning", "chat"]:
        row(c, lambda r, c=c: pct(sum(v["score"] for v in r["q"].values() if c in v["category"].split("+")) /
                                  max(1, sum(1 for v in r["q"].values() if c in v["category"].split("+"))))
            if r["q"] else "–")
    row("Sinh tok/s (TB, vòng chất lượng)", lambda r: f"{sum(v['decode_tok_s'] for v in r['q'].values()) / len(r['q']):.1f}"
        if r["q"] else "–")
    for t in TASKS:
        row(t["id"], lambda r, t=t: pct(r["q"][t["id"]]["score"]) if t["id"] in r["q"] else "–")
    sizes = sorted({c for r in runs for c in r["lc"]})
    for c in sizes:
        row(f"LC {c // 1024}k điểm · nạp s · sinh tok/s",
            lambda r, c=c: (f"{pct(r['lc'][c]['score'])} · {r['lc'][c]['prefill_s']:.0f}s · {r['lc'][c]['decode_tok_s']}"
                            if r["lc"].get(c, {}).get("score") is not None else "–"))
    out = Path(dirs[0]).parent / f"COMPARE-{datetime.now():%Y%m%d-%H%M%S}.md"
    out.write_text("\n".join(L), encoding="utf-8")
    print(f"Đã ghi {out}")


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser(description="Xem hướng dẫn ở đầu file")
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--api-key", default="")
    ap.add_argument("--label", default="strata")
    ap.add_argument("--sizes", default="1024,32768,131072")
    ap.add_argument("--skip-quality", action="store_true")
    ap.add_argument("--skip-longctx", action="store_true")
    ap.add_argument("--reasoning-effort", default="medium", choices=["none", "low", "medium", "high"])
    ap.add_argument("--max-tokens", type=int, default=12288)
    ap.add_argument("--lc-max-tokens", type=int, default=6144)
    ap.add_argument("--task-timeout", type=int, default=1800)
    ap.add_argument("--longctx-timeout", type=int, default=3600)
    ap.add_argument("--no-exec", action="store_true")
    ap.add_argument("--resume", default="")
    ap.add_argument("--compare", nargs="+", metavar="DIR")
    add_sampling_args(ap)
    args = ap.parse_args()
    collect_sampling(args)

    if args.compare:
        return compare(args.compare)

    api = Api(args.url, args.api_key)
    health = wait_ready(api, 60)
    if not health:
        sys.exit(f"Không kết nối được Strata tại {args.url}/health (server chưa chạy hoặc chưa nạp xong).")
    max_ctx = int(health.get("max_context") or 0)

    out = Path(args.resume) if args.resume else ROOT.parents[1] / "results" / "local" / "text" / f"{api.engine}-{args.label}-{datetime.now():%Y%m%d-%H%M%S}"
    (out / "raw").mkdir(parents=True, exist_ok=True)
    save(out / "info.json", {"label": args.label, "started": f"{datetime.now():%Y-%m-%d %H:%M}",
                             "model": health.get("model"), "max_context": max_ctx, "health": health,
                             "reasoning_effort": args.reasoning_effort, "max_tokens": args.max_tokens,
                             "lc_max_tokens": args.lc_max_tokens, "sizes": args.sizes})
    print(f"Strata @ {args.url} · model {health.get('model')} · max_context {max_ctx}\nKết quả: {out}\n")

    if not args.skip_quality:
        print("CHẤT LƯỢNG")
        run_quality(api, out, args)
        write_report(out)
    if not args.skip_longctx:
        print("LONG-CONTEXT")
        run_longctx(api, out, args, max_ctx)
    write_report(out)
    print(f"\nHOÀN TẤT. Báo cáo: {out / 'REPORT.md'}")


if __name__ == "__main__":
    main()
