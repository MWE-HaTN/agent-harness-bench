"""Vòng đo chất lượng: nạp từng model vào llama-server, hỏi bộ câu trong tasks.py, chấm tự động.

Chạy:
  python quality\\run_quality.py                          # mọi model trong models\\
  python quality\\run_quality.py --models "Qwen3-32B*"     # chỉ model khớp pattern
  python quality\\run_quality.py --tasks reason_xor_ctf    # chỉ một vài task
  python quality\\run_quality.py --out results\\quality-XXXX   # chạy tiếp thư mục cũ, bỏ qua task đã xong

Mọi model dùng chung cấu hình (nhiệt độ, context, KV cache q8_0, --fit tự chia GPU/RAM) để so sánh công bằng.
Lưu ý: --task-timeout là trần thời gian cho MỖI câu; model tràn RAM mà suy nghĩ lâu sẽ bị cắt và ghi TIMEOUT.
"""

import argparse
import csv
import fnmatch
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path

QDIR = Path(__file__).resolve().parent
ROOT = QDIR.parent
ENGINE = ROOT / "engine" / "llama-server.exe"
MODELS_DIR = ROOT / "models"
TESTS_DIR = QDIR / "tests"

sys.path.insert(0, str(QDIR))
from tasks import TASKS  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

VI_CHARS = set("àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ")


# ---------------------------------------------------------------- server

def start_server(model_path, args, log_path):
    cmd = [
        str(ROOT / args.engine / "llama-server.exe" if args.engine else ENGINE), "-m", str(model_path),
        "--host", "127.0.0.1", "--port", str(args.port),
        "-c", str(args.ctx), "-np", "1",
        "-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0",
        "--fit", "on",
        "--jinja", "--reasoning-format", "deepseek",
        "--reasoning-budget", str(args.reasoning_budget),
        "--no-webui",
    ]
    log = open(log_path, "a", encoding="utf-8", errors="replace")
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, creationflags=flags)
    return proc, log


def wait_ready(proc, port, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(2)
    return False


def stop_server(proc, log):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    log.close()


def vram_used_mb():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10).stdout
        return int(out.strip().splitlines()[0])
    except Exception:
        return 0


# ------------------------------------------------------------ generation

def chat_stream(port, prompt, args, seed):
    """Gửi 1 câu hỏi, stream kết quả. Trả về dict gồm answer, reasoning, thời gian, số token."""
    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "temperature": args.temperature,
        "top_p": 0.95,
        "max_tokens": args.max_tokens,
        "seed": seed,
        "stream": True,
    }
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    answer, reasoning = [], []
    finish, timings = None, {}
    t0 = time.time()
    first_answer_at = None
    status = "ok"
    last_dot = 0
    with urllib.request.urlopen(req, timeout=600) as resp:
        for raw in resp:
            line = raw.decode("utf-8", errors="replace").strip()
            if not line.startswith("data: "):
                continue
            data = line[6:]
            if data == "[DONE]":
                break
            chunk = json.loads(data)
            if chunk.get("timings"):
                timings = chunk["timings"]
            for ch in chunk.get("choices", []):
                delta = ch.get("delta") or {}
                if delta.get("reasoning_content"):
                    reasoning.append(delta["reasoning_content"])
                if delta.get("content"):
                    if first_answer_at is None:
                        first_answer_at = time.time()
                    answer.append(delta["content"])
                if ch.get("finish_reason"):
                    finish = ch["finish_reason"]
            n = len(answer) + len(reasoning)
            if n - last_dot >= 200:
                last_dot = n
                print(".", end="", flush=True)
            if time.time() - t0 > args.task_timeout:
                status = "timeout"
                break
    wall = time.time() - t0
    if status == "ok" and finish == "length":
        status = "truncated"
    return {
        "answer": "".join(answer),
        "reasoning": "".join(reasoning),
        "finish_reason": finish,
        "status": status,
        "wall_s": round(wall, 1),
        "think_s": round((first_answer_at or time.time()) - t0, 1),
        "reasoning_tokens": len(reasoning),
        "answer_tokens": len(answer),
        "gen_tok_s": round(timings.get("predicted_per_second", 0) or 0, 2),
        "prompt_tok_s": round(timings.get("prompt_per_second", 0) or 0, 2),
    }


# --------------------------------------------------------------- grading

def clean(s):
    return s.replace("*", "").replace("`", "").strip()


def final_line(answer):
    lines = [l for l in answer.splitlines() if l.strip()]
    for l in reversed(lines):
        if re.search(r"đáp\s*án", l, re.I):
            return clean(l)
    return clean(lines[-1]) if lines else ""


def extract_code(answer, func):
    blocks = re.findall(r"```(?:python|py)?[ \t]*\r?\n(.*?)```", answer, re.S | re.I)
    with_func = [b for b in blocks if re.search(rf"def\s+{func}\s*\(", b)]
    if with_func:
        return with_func[-1]
    return blocks[-1] if blocks else None


def run_python_tests(answer, check, args):
    if args.no_exec:
        return None, "bỏ qua (--no-exec)"
    code = extract_code(answer, check["func"])
    if not code:
        return 0.0, "không tìm thấy khối code"
    with tempfile.TemporaryDirectory() as d:
        Path(d, "solution.py").write_text(code, encoding="utf-8")
        shutil.copy(TESTS_DIR / check["test_file"], d)
        try:
            r = subprocess.run(
                [sys.executable, "-I", check["test_file"]],
                cwd=d, capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL,
            )
            out = r.stdout
            err = r.stderr.strip().splitlines()
        except subprocess.TimeoutExpired:
            return 0.0, "test timeout"
    passed = out.count("PASS ")
    total = passed + out.count("FAIL ")
    if total == 0:
        return 0.0, "code lỗi khi import: " + (err[-1][:160] if err else "?")
    failed = [l[5:] for l in out.splitlines() if l.startswith("FAIL ")]
    return passed / total, f"{passed}/{total}" + (f" (trượt: {', '.join(failed)})" if failed else "")


def extract_json(answer):
    """Lấy object JSON từ câu trả lời: nguyên văn, trong khối ```json, hoặc từ { đầu tới } cuối."""
    candidates = [answer.strip()]
    candidates += reversed(re.findall(r"```(?:json)?[ \t]*\r?\n(.*?)```", answer, re.S | re.I))
    if "{" in answer and "}" in answer:
        candidates.append(answer[answer.index("{"):answer.rindex("}") + 1])
    for c in candidates:
        try:
            obj = json.loads(c)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            return obj
    return None


def field_text(obj, field):
    if obj is None or field not in obj:
        return ""
    v = obj[field]
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


def grade(task, answer, args):
    results = []
    obj = extract_json(answer) if any(c["type"].startswith("json") or c.get("field")
                                      for c in task["checks"]) else None
    code_blocks = "\n".join(re.findall(r"```[\w-]*[ \t]*\r?\n(.*?)```", answer, re.S))
    for c in task["checks"]:
        if c.get("field") and obj is not None:
            target = field_text(obj, c["field"])
        elif c.get("field"):
            # Không đọc được JSON: chỉ mất điểm định dạng, nội dung vẫn chấm trên câu trả lời.
            # Kiểm tra "không được có" chỉ dò trong khối code để khỏi phạt oan phần giải thích.
            target = code_blocks if c["type"] == "regex_absent" else answer
        elif c.get("where") == "final_line":
            target = final_line(answer)
        else:
            target = answer
        t = c["type"]
        if t == "regex":
            ok = bool(re.search(c["pattern"], target, re.I))
            results.append((c["name"], 1.0 if ok else 0.0, ""))
        elif t == "regex_absent":
            m = re.search(c["pattern"], target, re.I)
            results.append((c["name"], 0.0 if m else 1.0, f"có '{m.group(0)}'" if m else ""))
        elif t == "json_valid":
            results.append((c["name"], 1.0 if obj is not None else 0.0, "" if obj is not None else "không đọc được JSON"))
        elif t == "json_keys":
            have = [k for k in c["keys"] if obj is not None and k in obj]
            miss = [k for k in c["keys"] if k not in have]
            results.append((c["name"], len(have) / len(c["keys"]), f"thiếu: {', '.join(miss)}" if miss else ""))
        elif t == "json_array":
            v = obj.get(c["key"]) if obj else None
            ok = isinstance(v, list) and len(v) >= c.get("min_len", 1)
            results.append((c["name"], 1.0 if ok else 0.0, f"{len(v)} phần tử" if isinstance(v, list) else "không phải mảng"))
        elif t == "json_code_compiles":
            code = field_text(obj, c["key"]) if obj is not None else (extract_code(answer, r"\w+") or "")
            code = re.sub(r"^```(?:python|py)?\s*\n|```\s*$", "", code.strip(), flags=re.I)
            try:
                compile(code, "<answer>", "exec")
                ok, note = bool(code.strip()), ""
            except SyntaxError as e:
                ok, note = False, f"lỗi cú pháp dòng {e.lineno}"
            results.append((c["name"], 1.0 if ok else 0.0, note))
        elif t == "ordered":
            last, ok = -1, True
            for p in c["patterns"]:
                m = re.search(p, target[last + 1:], re.I)
                if not m:
                    ok = False
                    break
                last = last + 1 + m.start()
            results.append((c["name"], 1.0 if ok else 0.0, "" if ok else "sai hoặc thiếu thứ tự"))
        elif t == "set_after":
            m = re.search(c["pattern"], target, re.I)
            got = {x for x in re.split(r"[,\s]+", m.group(1)) if x.strip(".")} if m else set()
            got = {x.strip(".") for x in got}
            ok = got == set(c["expected"])
            results.append((c["name"], 1.0 if ok else 0.0, f"trả lời: {sorted(got)}"))
        elif t == "python_tests":
            score, note = run_python_tests(answer, c, args)
            if score is not None:
                results.append(("tests", score, note))
        elif t == "vi_ratio":
            letters = [ch for ch in answer.lower() if ch.isalpha()]
            ratio = sum(ch in VI_CHARS for ch in letters) / max(len(letters), 1)
            results.append((c["name"], 1.0 if ratio >= c["min"] else 0.0, f"tỉ lệ dấu {ratio:.2f}"))
        elif t == "max_words":
            n = len(answer.split())
            results.append((c["name"], 1.0 if n <= c["max"] else 0.0, f"{n} từ"))
    score = sum(r[1] for r in results) / len(results) if results else 0.0
    gates = {c["name"] for c in task["checks"] if c.get("gate")}
    if any(n in gates and s < 1.0 for n, s, _ in results):
        score = 0.0
    return score, results


# ---------------------------------------------------------------- report

def write_report(out_dir, rows):
    with open(out_dir / "summary.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    models = sorted({r["model"] for r in rows})
    task_ids = [t["id"] for t in TASKS if any(r["task"] == t["id"] for r in rows)]
    cats = sorted({c for t in TASKS for c in t["category"].split("+")})
    cat_of = {t["id"]: t["category"].split("+") for t in TASKS}

    def avg(xs):
        return sum(xs) / len(xs) if xs else 0.0

    stats = []
    for m in models:
        mr = [r for r in rows if r["model"] == m]
        per_task = {t: avg([r["score"] for r in mr if r["task"] == t]) for t in task_ids}
        per_cat = {c: avg([per_task[t] for t in task_ids if c in cat_of[t]]) for c in cats}
        stats.append({
            "model": m,
            "total": avg(list(per_task.values())),
            "per_task": per_task,
            "per_cat": per_cat,
            "avg_wall": avg([r["wall_s"] for r in mr]),
            "sum_wall": sum(r["wall_s"] for r in mr),
            "avg_think": avg([r["reasoning_tokens"] for r in mr]),
            "gen_tok_s": avg([r["gen_tok_s"] for r in mr if r["gen_tok_s"]]),
            "bad": sum(r["status"] != "ok" for r in mr),
            "gpu": mr[0]["gpu_layers"],
        })
    stats.sort(key=lambda s: s["total"], reverse=True)

    lines = ["# Kết quả đo chất lượng", "", f"Thời điểm: {datetime.now():%Y-%m-%d %H:%M}", ""]
    lines += ["## Tổng hợp", "",
              "| Model | Điểm | " + " | ".join(cats) + " | tok/s | TB giây/câu | TB token suy nghĩ | VRAM/file | Cắt/timeout |",
              "|---|---|" + "---|" * len(cats) + "---|---|---|---|---|"]
    for s in stats:
        lines.append(
            f"| {s['model']} | **{s['total']*100:.0f}** | "
            + " | ".join(f"{s['per_cat'][c]*100:.0f}" for c in cats)
            + f" | {s['gen_tok_s']:.1f} | {s['avg_wall']:.0f} | {s['avg_think']:.0f} | {s['gpu']} | {s['bad']} |"
        )
    lines += ["", "## Điểm từng câu", "",
              "| Model | " + " | ".join(task_ids) + " |",
              "|---|" + "---|" * len(task_ids)]
    for s in stats:
        lines.append(f"| {s['model']} | " + " | ".join(f"{s['per_task'][t]*100:.0f}" for t in task_ids) + " |")
    lines += ["", "Điểm tự động chỉ kiểm tra những gì kiểm được bằng máy (test chạy qua, có nhắc đúng chi tiết,",
              "đáp án cuối khớp). Chất lượng lập luận cần chấm thêm theo rubric trong tasks.py, xem thư mục answers/."]
    (out_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return stats


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="*.gguf")
    ap.add_argument("--models-dir", default=str(MODELS_DIR))
    ap.add_argument("--engine", default="", help="thư mục engine khác, vd engine-prism")
    ap.add_argument("--tasks", default="", help="danh sách id, cách nhau bằng dấu phẩy")
    ap.add_argument("--ctx", type=int, default=16384)
    ap.add_argument("--max-tokens", type=int, default=8192)
    ap.add_argument("--reasoning-budget", type=int, default=6144)
    ap.add_argument("--temperature", type=float, default=0.6)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--runs", type=int, default=1, help="số lần hỏi lại mỗi câu (seed khác nhau)")
    ap.add_argument("--task-timeout", type=int, default=1800, help="giây tối đa cho mỗi câu")
    ap.add_argument("--load-timeout", type=int, default=900)
    ap.add_argument("--port", type=int, default=8089)
    ap.add_argument("--out", default="")
    ap.add_argument("--no-exec", action="store_true", help="không chạy code model sinh ra")
    args = ap.parse_args()

    if not ENGINE.exists():
        sys.exit(f"Không thấy {ENGINE}")
    models_dir = Path(args.models_dir)
    models = sorted(p for p in models_dir.glob("*.gguf") if fnmatch.fnmatch(p.name, args.models))
    if not models:
        sys.exit(f"Không có model khớp '{args.models}' trong {models_dir}")
    wanted = {t.strip() for t in args.tasks.split(",") if t.strip()}
    tasks = [t for t in TASKS if not wanted or t["id"] in wanted]

    out_dir = Path(args.out) if args.out else ROOT.parents[1] / "results" / "local" / "text" / f"quality-{datetime.now():%Y%m%d-%H%M%S}"
    for sub in ("raw", "answers", "server-logs"):
        (out_dir / sub).mkdir(parents=True, exist_ok=True)
    (out_dir / "config.json").write_text(json.dumps(vars(args), indent=2), encoding="utf-8")

    print(f"Model : {len(models)}  |  Task: {len(tasks)} x {args.runs} lần  |  Kết quả: {out_dir}")

    for mi, model in enumerate(models, 1):
        name = model.stem
        raw_dir = out_dir / "raw" / name
        raw_dir.mkdir(parents=True, exist_ok=True)
        todo = [(t, r) for t in tasks for r in range(1, args.runs + 1)
                if not (raw_dir / f"{t['id']}__r{r}.json").exists()]
        if not todo:
            print(f"\n[{mi}/{len(models)}] {name}: đã xong từ trước, bỏ qua")
            continue

        log_path = out_dir / "server-logs" / f"{name}.log"
        print(f"\n[{mi}/{len(models)}] {name}: đang nạp model...", flush=True)
        vram_before = vram_used_mb()
        proc, log = start_server(model, args, log_path)
        try:
            if not wait_ready(proc, args.port, args.load_timeout):
                print(f"  KHÔNG NẠP ĐƯỢC — xem {log_path}")
                continue
            vram_gb = (vram_used_mb() - vram_before) / 1024
            file_gb = model.stat().st_size / 1024**3
            gpu = f"{vram_gb:.1f}/{file_gb:.1f}GB"
            print(f"  sẵn sàng, VRAM chiếm {vram_gb:.1f}GB (file model {file_gb:.1f}GB, gồm cả KV cache)")

            for task, run in todo:
                print(f"  - {task['id']} (lần {run}) ", end="", flush=True)
                try:
                    res = chat_stream(args.port, task["prompt"], args, args.seed + run - 1)
                except Exception as e:
                    res = {"answer": "", "reasoning": "", "finish_reason": None, "status": f"error: {e}",
                           "wall_s": 0, "think_s": 0, "reasoning_tokens": 0, "answer_tokens": 0,
                           "gen_tok_s": 0, "prompt_tok_s": 0}
                score, checks = grade(task, res["answer"], args)
                res.update({"model": name, "task": task["id"], "run": run, "score": score,
                            "checks": checks, "gpu_layers": gpu})
                (raw_dir / f"{task['id']}__r{run}.json").write_text(
                    json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")

                ans_dir = out_dir / "answers" / task["id"]
                ans_dir.mkdir(exist_ok=True)
                md = [f"# {name} — {task['id']} (lần {run})", "",
                      f"Điểm tự động: **{score*100:.0f}** · trạng thái: {res['status']} · "
                      f"{res['wall_s']}s · {res['reasoning_tokens']} token suy nghĩ · {res['gen_tok_s']} tok/s", "",
                      "| Kiểm tra | Đạt | Ghi chú |", "|---|---|---|"]
                md += [f"| {n} | {s*100:.0f}% | {note} |" for n, s, note in checks]
                if res["reasoning"]:
                    md += ["", "<details><summary>Phần suy nghĩ</summary>", "", res["reasoning"], "", "</details>"]
                md += ["", "## Câu trả lời", "", res["answer"]]
                (ans_dir / f"{name}__r{run}.md").write_text("\n".join(md), encoding="utf-8")

                print(f" {score*100:.0f}đ · {res['wall_s']:.0f}s · {res['status']}", flush=True)
                if res["status"] == "timeout" or res["status"].startswith("error"):
                    stop_server(proc, log)
                    proc, log = start_server(model, args, log_path)
                    if not wait_ready(proc, args.port, args.load_timeout):
                        print("  không khởi động lại được server, bỏ qua model này")
                        break
        finally:
            stop_server(proc, log)

    rows = []
    for f in sorted((out_dir / "raw").glob("*/*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        rows.append({k: d[k] for k in ("model", "task", "run", "score", "status", "wall_s", "think_s",
                                        "reasoning_tokens", "answer_tokens", "gen_tok_s", "gpu_layers")})
    if not rows:
        return
    stats = write_report(out_dir, rows)
    print("\n=== XẾP HẠNG ===")
    for s in stats:
        print(f"{s['total']*100:5.0f}  {s['model']:<45} {s['gen_tok_s']:6.1f} tok/s  {s['avg_wall']:6.0f}s/câu")
    print(f"\nBáo cáo: {out_dir / 'report.md'}")


if __name__ == "__main__":
    main()
