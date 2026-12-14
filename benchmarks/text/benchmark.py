"""
===============================================================================
 BENCHMARK MODEL AI LOCAL  —  HƯỚNG DẪN CHẠY
===============================================================================

 CÁCH CHẠY
   1. Tắt mọi app đang dùng GPU (game, LM Studio, Ollama, ComfyUI...).
   2. Mở PowerShell rồi chạy:
        cd <thư mục kit>
        python benchmark.py
   3. Để máy chạy (nhiều giờ, nên chạy qua đêm). Không cần làm gì thêm.

 SCRIPT LÀM GÌ
   Chạy lần lượt TỪNG model .gguf trong thư mục models\\ (theo thứ tự trong thu-tu.txt),
   hết model này mới sang model khác, cho tới khi hết thư mục. Với mỗi model:
     a) Chất lượng: 15 câu (code, cybersecurity, reasoning, chat tiếng Việt; 6 câu security
        dạng JSON lấy từ FRIEND_BENCHMARK_PACKAGE.md),
        chấm tự động (chạy test thật, đối chiếu đáp án).
     b) Long-context: tài liệu dài 32k -> 64k -> 128k -> 256k token (chỉ tới mức
        model hỗ trợ), giấu 5 dữ kiện ở 8/26/44/62/88%, model phải tìm và nối lại.

 LUẬT TIẾT KIỆM THỜI GIAN
   - Câu chất lượng đầu tiên sinh < 20 tok/s  -> BỎ LUÔN model đó (quá chậm để chat/suy luận).
   - Long-context: một mức sinh < 20 tok/s    -> bỏ các mức lớn hơn.
   - Long-context dưới 256k: mức trước bị cắt/lỗi, hoặc dự đoán nạp prompt > 45 phút -> bỏ mức kế.
   - Mức 256k: CHỈ bỏ khi mức trước sinh < 20 tok/s.

 KẾT QUẢ
   results\\run-<ngày-giờ>\\REPORT.md          <- file báo cáo chính, cập nhật sau MỖI model
   results\\run-<ngày-giờ>\\answers\\<câu>\\   <- câu trả lời đầy đủ của từng model (để chấm tay)
   results\\run-<ngày-giờ>\\server-logs\\      <- log llama-server nếu model nào lỗi
   Báo cáo ghi thêm SHA-256 từng file model (cache ở sha256-cache.json, lần đầu mất ~15 giây/model),
   nhiệt độ và công suất GPU. Dòng "Phiên bản bộ test" cho biết có so điểm được với tháng trước không.

 DỪNG / CHẠY TIẾP
   Ctrl+C để dừng. Chạy tiếp đúng chỗ đã dừng (không làm lại phần đã xong):
        python benchmark.py --resume results\\run-<ngày-giờ>

 TÙY CHỌN HAY DÙNG
   python benchmark.py --models "Qwen3.6*"        chỉ chạy model khớp tên
   python benchmark.py --skip-longctx             chỉ đo chất lượng
   python benchmark.py --skip-quality             chỉ đo long-context
   python benchmark.py --min-tok-s 15             đổi ngưỡng tốc độ (mặc định 20)
   python benchmark.py --no-exec                  không chạy code do model viết (2 câu code sẽ không được chấm)

 THỨ TỰ CHẠY: sửa file thu-tu.txt (mỗi dòng một tên file .gguf, dòng bắt đầu bằng # là ghi chú).
   Model có trong file chạy trước theo đúng thứ tự; model không có trong file chạy sau, theo tên.

 MODEL DỰ BỊ: để trong models-du-bi\\ (script không chạy). Muốn test thì chuyển vào models\\.

 THÊM MODEL MỚI: chỉ cần thả file .gguf vào models\\ rồi chạy lại.
   Model dạng Bonsai / PQ2_0 / PTQ1_0 tự dùng engine-prism\\ (bản llama.cpp của PrismML).

 LƯU Ý: script chạy code Python do model viết (2 câu code) trong thư mục tạm, tối đa 30 giây.
===============================================================================
"""

import argparse
import fnmatch
import hashlib
import json
import re
import struct
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "quality"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from tasks import TASKS  # noqa: E402
from run_quality import grade as grade_quality, vram_used_mb, wait_ready, stop_server  # noqa: E402
from long_context import sized_prompt, grade as grade_longctx  # noqa: E402

LADDER = [32768, 65536, 131072, 262144]
QUALITY_CTX = 16384
PORT = 8091

# CPU thật của máy (đo bằng Get-CimInstance Win32_Processor, không phải suy đoán): i5-14600K = 14 nhân
# vật lý (6P+8E) / 20 luồng. Đặt -t bằng đúng số nhân vật lý cho mọi model: nguyên tắc chung của llama.cpp
# là phần tính toán chạy trên CPU (tầng MoE bị đẩy khỏi VRAM) nhanh hơn khi không tranh chấp hyperthread.
PHYSICAL_CORES = 14

# Đổi mỗi khi thay bộ đề hoặc thông số đo: kết quả khác phiên bản không so điểm trực tiếp được.
BENCH_VERSION = ("v2.3 (2026-09-30): 15 câu chất lượng (9 gốc + 6 từ FRIEND_BENCHMARK_PACKAGE), "
                 "context dài 5 dữ kiện, KV q8_0 mọi mức, reasoning budget 8192, "
                 f"threads={PHYSICAL_CORES}, KHÔNG ép n_cpu_moe cho model nào (để --fit tự lo hoàn toàn — "
                 "xem ghi chú ở PROFILES); đã sửa lỗi timeout không có tác dụng khi nạp prompt dài")
SHA_CACHE = ROOT / "sha256-cache.json"


def sha256_of(path):
    """SHA-256 của file model, lưu cache theo tên + dung lượng + thời gian sửa để không phải tính lại mỗi tháng."""
    cache = {}
    if SHA_CACHE.exists():
        try:
            cache = json.loads(SHA_CACHE.read_text(encoding="utf-8"))
        except ValueError:
            cache = {}
    st = path.stat()
    key = f"{path.name}|{st.st_size}|{int(st.st_mtime)}"
    if key in cache:
        return cache[key]
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(16 * 1024 * 1024), b""):
            h.update(chunk)
    cache[key] = h.hexdigest()
    SHA_CACHE.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    return cache[key]


class GpuMonitor:
    """Đọc nhiệt độ, công suất, VRAM của GPU mỗi 2 giây trong lúc model chạy."""

    def __init__(self, interval=2.0):
        self.interval = interval
        self.samples = []
        self._stop = threading.Event()
        self._thread = None

    def _run(self):
        while not self._stop.is_set():
            try:
                out = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu,power.draw,memory.used",
                                      "--format=csv,noheader,nounits"],
                                     capture_output=True, text=True, timeout=10).stdout
                self.samples.append(tuple(float(x) for x in out.strip().splitlines()[0].split(",")))
            except Exception:
                pass
            self._stop.wait(self.interval)

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=15)

    def summary(self):
        if not self.samples:
            return {}
        temps, powers, vram = zip(*self.samples)
        return {"temp_max_c": int(max(temps)), "power_avg_w": round(sum(powers) / len(powers), 1),
                "power_max_w": round(max(powers), 1), "vram_peak_gb": round(max(vram) / 1024, 1)}

# Mục đích chính + thông số lấy mẫu khuyến nghị theo họ model (khớp chuỗi con trong tên file, dòng đầu tiên khớp được dùng).
#
# n_cpu_moe: KHÔNG đặt cho model nào. Từng thử theo friend_benchmark_profiles.json (qwen3.6=16,
# qwen3-coder/gpt-oss=0) ở lượt 2026-09-28 — đó chỉ là số liệu tham khảo từ máy người khác, chưa
# hề được đo A/B trên máy này. Kết quả: giá trị 16 cho qwen3.6 xung đột thật với --fit (log báo
# "failed to fit params... tensor_buft_overrides already set by user, abort" từ 64k trở lên), làm
# 256k chậm gấp ~13 lần rồi timeout. Giá trị 0 cho qwen3-coder/gpt-oss không thấy lỗi, nhưng cũng
# chưa có bằng chứng nó tốt hơn để --fit tự lo — "không lỗi" không phải "tốt hơn". Vì gợi ý ngoài chỉ
# nên áp dụng khi thật sự cần và đã kiểm chứng, đã bỏ hết, quay về mặc định an toàn: --fit tự quyết
# định toàn bộ việc đặt tầng MoE. Muốn thử lại một giá trị cụ thể, thêm "n_cpu_moe": N vào profile
# tương ứng rồi tự đối chiếu server log tìm "failed to fit" hay "abort" trước khi tin dùng.
PROFILES = [
    ("bonsai",        {"purpose": "Agent code + reasoning (bản nén của Qwen3.8-27B)", "engine": "engine-prism", "temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.05}),
    ("pq2_0",         {"purpose": "Bản nén ternary", "engine": "engine-prism", "temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.05}),
    ("ptq1_0",        {"purpose": "Bản nén ternary", "engine": "engine-prism", "temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.05}),
    ("deepseek-r1",   {"purpose": "Reasoning (distill từ DeepSeek-R1)", "temperature": 0.6, "top_p": 0.95, "top_k": 40, "min_p": 0.0}),
    ("qwen3-coder",   {"purpose": "Code / agent code", "temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "repeat_penalty": 1.05}),
    ("qwen2.5-coder", {"purpose": "Code", "temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "repeat_penalty": 1.05, "yarn_orig": 32768}),
    ("qwen3.6",       {"purpose": "Đa dụng, mạnh code + agent", "temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "presence_penalty": 0.0}),
    ("qwen3.8",       {"purpose": "Đa dụng + reasoning, đọc ảnh", "temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "presence_penalty": 0.0}),
    ("qwen3-",        {"purpose": "Đa dụng + reasoning (thinking)", "temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "yarn_orig": 32768}),
    ("gpt-oss",       {"purpose": "Reasoning + gọi tool", "temperature": 1.0, "top_p": 1.0, "top_k": 0, "min_p": 0.0}),
    ("glm-4.7",       {"purpose": "Code + agent", "temperature": 1.0, "top_p": 0.95, "top_k": 40, "min_p": 0.01, "repeat_penalty": 1.0}),
    ("gemma-4",       {"purpose": "Đa dụng + reasoning, đa ngôn ngữ", "temperature": 1.0, "top_p": 0.95, "top_k": 64, "min_p": 0.0}),
    ("gemma4",        {"purpose": "Đa dụng + reasoning, đa ngôn ngữ", "temperature": 1.0, "top_p": 0.95, "top_k": 64, "min_p": 0.0}),
    ("gemma-3",       {"purpose": "Chat đa dụng, đọc ảnh", "temperature": 1.0, "top_p": 0.95, "top_k": 64, "min_p": 0.0}),
    ("magistral",     {"purpose": "Reasoning", "temperature": 0.7, "top_p": 0.95, "top_k": 40, "min_p": 0.0}),
    ("devstral",      {"purpose": "Agent code (sửa lỗi, dùng tool)", "temperature": 0.15, "top_p": 0.95, "top_k": 40, "min_p": 0.0}),
]
DEFAULT_PROFILE = {"purpose": "Chưa rõ", "temperature": 0.6, "top_p": 0.95, "top_k": 40, "min_p": 0.05,
                   "threads": PHYSICAL_CORES}


def profile_for(path):
    name = path.name.lower()
    prof = {**DEFAULT_PROFILE, "family": "khác"}
    for key, p in PROFILES:
        if key in name:
            prof = {**DEFAULT_PROFILE, **p, "family": key}
            break
    if "uncensored" in name or "abliterated" in name:
        prof["purpose"] += " (bỏ kiểm duyệt)"
    return prof


# ------------------------------------------------------------ GGUF metadata

def gguf_context_length(path):
    """Đọc <arch>.context_length từ header GGUF (không nạp model)."""
    scalar = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}

    def read_str(f):
        (n,) = struct.unpack("<Q", f.read(8))
        return f.read(n).decode("utf-8", errors="replace")

    def read_val(f, t):
        if t in scalar:
            fmt = "<" + scalar[t]
            return struct.unpack(fmt, f.read(struct.calcsize(fmt)))[0]
        if t == 8:
            return read_str(f)
        if t == 9:
            (it,) = struct.unpack("<I", f.read(4))
            (n,) = struct.unpack("<Q", f.read(8))
            if it in scalar:
                f.seek(struct.calcsize("<" + scalar[it]) * n, 1)
            else:
                for _ in range(n):
                    read_val(f, it)
            return None
        raise ValueError(f"kiểu GGUF lạ: {t}")

    try:
        with open(path, "rb") as f:
            if f.read(4) != b"GGUF":
                return None
            f.read(4)
            _, n_kv = struct.unpack("<QQ", f.read(16))
            arch, found = None, {}
            for _ in range(n_kv):
                key = read_str(f)
                (t,) = struct.unpack("<I", f.read(4))
                val = read_val(f, t)
                if key == "general.architecture":
                    arch = val
                if key.endswith(".context_length"):
                    found[key] = val
                if arch and f"{arch}.context_length" in found:
                    return int(found[f"{arch}.context_length"])
    except Exception:
        return None
    return None


def max_context(path, prof):
    native = gguf_context_length(path) or 32768
    if prof.get("yarn_orig"):
        return max(native, 131072)
    return native


# ----------------------------------------------------------------- server

def start_server(model, prof, ctx, kv, out, tag, args):
    engine = ROOT / prof.get("engine", "engine") / "llama-server.exe"
    cmd = [str(engine), "-m", str(model), "--host", "127.0.0.1", "--port", str(PORT),
           "-c", str(ctx), "-np", "1", "-fa", "on", "-ctk", kv, "-ctv", kv, "--fit", "on",
           "--jinja", "--reasoning-format", "deepseek", "--reasoning-budget", str(args.reasoning_budget),
           "--timeout", "7200", "--no-webui"]
    if prof.get("threads"):
        cmd += ["-t", str(prof["threads"])]
    if prof.get("n_cpu_moe") is not None:
        cmd += ["-ncmoe", str(prof["n_cpu_moe"])]
    yo = prof.get("yarn_orig")
    native = gguf_context_length(model) or 0
    if yo and ctx > max(native, yo):
        cmd += ["--rope-scaling", "yarn", "--rope-scale", str(ctx // yo), "--yarn-orig-ctx", str(yo)]
    log = open(out / "server-logs" / f"{model.stem}__{tag}.log", "a", encoding="utf-8", errors="replace")
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    return subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, creationflags=flags), log


def chat(prompt, prof, max_tokens, timeout, seed=42):
    payload = {"messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens, "seed": seed,
               "stream": True, **{k: prof[k] for k in ("temperature", "top_p", "top_k", "min_p",
                                                       "repeat_penalty", "presence_penalty") if k in prof}}
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions",
                                 data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    answer, reasoning, timings, finish = [], [], {}, None
    t0 = time.time()
    first = None
    status = "ok"
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for raw in resp:
            # Kiểm tra hết giờ TRƯỚC, không phụ thuộc dòng nhận được có phải "data: " hay không.
            # Lỗi cũ: check nằm sau "continue" bên dưới nên bị bỏ qua mỗi khi server gửi dòng
            # giữ kết nối trong lúc nạp prompt dài (không phải "data: ") -> hết giờ không có tác dụng,
            # có lần chạy vượt timeout 3600s cấu hình mà chạy thật hơn 8300s mới dừng.
            if time.time() - t0 > timeout:
                status = "timeout"
                break
            line = raw.decode("utf-8", errors="replace").strip()
            if not line.startswith("data: "):
                continue
            if line[6:] == "[DONE]":
                break
            chunk = json.loads(line[6:])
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
            n = len(answer) + len(reasoning)
            if n and n % 300 == 0:
                print(".", end="", flush=True)
    end = time.time()
    if status == "ok" and finish == "length":
        status = "truncated"
    n_tok = len(answer) + len(reasoning)
    tg = timings.get("predicted_per_second") or (n_tok / (end - first) if first and end > first else 0)
    return {"answer": "".join(answer), "reasoning": "".join(reasoning), "status": status,
            "wall_s": round(end - t0, 1), "prefill_s": round((first or end) - t0, 1),
            "tg_tok_s": round(tg, 1), "pp_tok_s": round(timings.get("prompt_per_second") or 0, 1),
            "reasoning_tokens": len(reasoning), "answer_tokens": len(answer)}


def error_result(e):
    return {"answer": "", "reasoning": "", "status": f"lỗi: {e}", "wall_s": 0, "prefill_s": 0,
            "tg_tok_s": 0, "pp_tok_s": 0, "reasoning_tokens": 0, "answer_tokens": 0}


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


# ---------------------------------------------------------------- quality

def run_quality(model, prof, out, args):
    mdir = out / "raw" / model.stem
    meta = load_json(mdir / "_model.json") or {}
    if meta.get("slow"):
        print(f"  đã bị loại từ lần trước ({meta['slow']} tok/s)")
        return meta
    todo = [t for t in TASKS if not (mdir / f"q_{t['id']}.json").exists()]
    if not todo:
        return meta
    speed_checked = len(todo) < len(TASKS)

    v0 = vram_used_mb()
    proc, log = start_server(model, prof, QUALITY_CTX, "q8_0", out, "quality", args)
    mon = GpuMonitor()
    try:
        if not wait_ready(proc, PORT, 900):
            print("  KHÔNG NẠP ĐƯỢC model — xem server-logs")
            meta["load_error"] = True
            save_json(mdir / "_model.json", meta)
            return meta
        meta["vram_gb"] = round((vram_used_mb() - v0) / 1024, 1) if v0 else None
        print(f"  VRAM {meta['vram_gb']}GB (file {model.stat().st_size / 1024**3:.1f}GB)")
        mon.start()
        for task in todo:
            print(f"  - {task['id']} ", end="", flush=True)
            try:
                res = chat(task["prompt"], prof, args.max_tokens, args.task_timeout)
            except Exception as e:
                res = error_result(e)
            score, checks = grade_quality(task, res["answer"], args)
            res.update({"task": task["id"], "category": task["category"], "score": score, "checks": checks})
            save_json(mdir / f"q_{task['id']}.json", res)
            write_answer(out, model, task, res)
            print(f" {score * 100:.0f}đ · {res['tg_tok_s']} tok/s · {res['wall_s']:.0f}s · {res['status']}", flush=True)

            if not speed_checked and not res["status"].startswith("lỗi"):
                speed_checked = True
                if res["tg_tok_s"] < args.min_tok_s:
                    meta["slow"] = res["tg_tok_s"]
                    print(f"  => câu đầu chỉ {res['tg_tok_s']} tok/s (< {args.min_tok_s:g}): BỎ model này")
                    break
            if res["status"] == "timeout" or res["status"].startswith("lỗi"):
                stop_server(proc, log)
                proc, log = start_server(model, prof, QUALITY_CTX, "q8_0", out, "quality", args)
                if not wait_ready(proc, PORT, 900):
                    break
    finally:
        mon.stop()
        stop_server(proc, log)
    if mon.summary():
        meta["gpu"] = mon.summary()
    save_json(mdir / "_model.json", meta)
    return meta


def write_answer(out, model, task, res):
    lines = [f"# {model.stem} — {task['id']}", "",
             f"Điểm tự động: **{res['score'] * 100:.0f}** · {res['status']} · {res['wall_s']}s · "
             f"{res['tg_tok_s']} tok/s · {res['reasoning_tokens']} token suy nghĩ", "",
             "| Kiểm tra | Đạt | Ghi chú |", "|---|---|---|"]
    lines += [f"| {n} | {s * 100:.0f}% | {note} |" for n, s, note in res["checks"]]
    lines += ["", f"**Tiêu chí chấm tay:** {task['rubric']}"]
    if res["reasoning"]:
        lines += ["", "<details><summary>Phần suy nghĩ</summary>", "", res["reasoning"], "", "</details>"]
    lines += ["", "## Câu trả lời", "", res["answer"]]
    p = out / "answers" / task["id"] / f"{model.stem}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines), encoding="utf-8")


# ------------------------------------------------------------ long-context

def run_longctx(model, prof, out, args):
    mdir = out / "raw" / model.stem
    max_ctx = max_context(model, prof)
    # max_tokens là trần TỔNG (suy nghĩ + câu trả lời) của llama.cpp, không phải riêng câu trả lời.
    # Phải lớn hơn hẳn reasoning_budget, nếu không model reasoning sẽ dùng hết trần để "suy nghĩ"
    # rồi bị cắt trước khi kịp viết đáp án (answer rỗng, status=truncated, luôn 0 điểm oan).
    longctx_max_tokens = args.reasoning_budget + 2048
    last = None
    for ctx in LADDER:
        f = mdir / f"lc_{ctx}.json"
        k = f"{ctx // 1024}k"
        if ctx > max_ctx:
            save_json(f, {"ctx": ctx, "status": "model không hỗ trợ"})
            continue
        speed = last.get("slow_tok_s", last.get("tg_tok_s")) if last else None
        if speed is not None and speed < args.min_tok_s:
            print(f"  - {k}: bỏ qua (mức trước {speed} tok/s)")
            last = {"ctx": ctx, "status": f"bỏ qua (mức trước {speed} tok/s)", "slow_tok_s": speed}
            save_json(f, last)
            continue
        if ctx < 262144 and last and "score" in last:
            if last["status"] != "ok":
                print(f"  - {k}: bỏ qua (mức trước {last['status']})")
                save_json(f, {"ctx": ctx, "status": f"bỏ qua (mức trước {last['status']})"})
                continue
            predicted = last["prefill_s"] * (ctx / last["ctx"]) ** 1.3 / 60
            if predicted > args.max_prefill_min:
                print(f"  - {k}: bỏ qua (dự đoán nạp prompt {predicted:.0f} phút)")
                save_json(f, {"ctx": ctx, "status": f"bỏ qua (dự đoán {predicted:.0f} phút)"})
                continue
        cached = load_json(f)
        if cached and "score" in cached:
            last = cached
            continue

        kv = "q8_0" if ctx <= 32768 else args.kv_long
        print(f"  - {k} (KV {kv}) ", end="", flush=True)
        v0 = vram_used_mb()
        proc, log = start_server(model, prof, ctx, kv, out, f"lc{k}", args)
        row = {"ctx": ctx, "kv": kv}
        try:
            if not wait_ready(proc, PORT, 900):
                row["status"] = "không nạp được"
                print("KHÔNG NẠP ĐƯỢC")
            else:
                row["vram_gb"] = round((vram_used_mb() - v0) / 1024, 1) if v0 else None
                prompt, ptoks = sized_prompt(PORT, ctx - longctx_max_tokens - 256)
                row["prompt_tokens"] = ptoks
                mon = GpuMonitor()
                mon.start()
                try:
                    res = chat(prompt, prof, longctx_max_tokens, args.longctx_timeout)
                except Exception as e:
                    res = error_result(e)
                finally:
                    mon.stop()
                if mon.summary():
                    row["gpu"] = mon.summary()
                score, checks = grade_longctx(res["answer"])
                row.update({k2: res[k2] for k2 in ("status", "wall_s", "prefill_s", "pp_tok_s", "tg_tok_s")})
                row.update({"score": score, "found": [n for n, ok in checks if ok],
                            "answer": res["answer"], "reasoning": res["reasoning"]})
                print(f"{score * 100:.0f}đ · nạp {res['prefill_s']:.0f}s · {res['tg_tok_s']} tok/s · {res['status']}")
        finally:
            stop_server(proc, log)
        save_json(f, row)
        last = row


# ----------------------------------------------------------------- report

def write_report(out, models, args):
    cats = ["code", "security", "reasoning", "chat"]
    rows = []
    for m in models:
        mdir = out / "raw" / m.stem
        meta = load_json(mdir / "_model.json") or {}
        q = [load_json(mdir / f"q_{t['id']}.json") for t in TASKS]
        q = {t["id"]: r for t, r in zip(TASKS, q) if r}
        lc = {c: load_json(mdir / f"lc_{c}.json") for c in LADDER}
        if not q and not any(lc.values()):
            continue
        speeds = [r["tg_tok_s"] for r in q.values() if r.get("tg_tok_s")]
        per_cat = {}
        for c in cats:
            xs = [r["score"] for tid, r in q.items() if c in r["category"].split("+")]
            per_cat[c] = sum(xs) / len(xs) if xs else None
        done = len(q)
        if meta.get("load_error"):
            state = "không nạp được"
        elif meta.get("slow"):
            state = f"loại: {meta['slow']} tok/s"
        elif done < len(TASKS):
            state = f"đang dở ({done}/{len(TASKS)})"
        else:
            state = "đủ"
        total = sum(r["score"] for r in q.values()) / len(TASKS) if done == len(TASKS) else None
        rows.append({"m": m, "prof": profile_for(m), "meta": meta, "q": q, "lc": lc, "state": state,
                     "total": total, "per_cat": per_cat,
                     "speed": sum(speeds) / len(speeds) if speeds else None,
                     "avg_s": sum(r["wall_s"] for r in q.values()) / done if done else None})
    rows.sort(key=lambda r: (r["total"] is None, -(r["total"] or 0)))

    def pct(x):
        return "–" if x is None else f"{x * 100:.0f}"

    def lc_cell(r):
        if not r:
            return "–"
        if "score" in r:
            return f"{r['score'] * 100:.0f} · {r['tg_tok_s']} t/s"
        s = r["status"]
        return "✗ không hỗ trợ" if "không hỗ trợ" in s else ("bỏ" if s.startswith("bỏ") else s)

    L = ["# Báo cáo benchmark model AI local", "",
         f"Cập nhật: {datetime.now():%Y-%m-%d %H:%M} · Máy: RTX 5060 Ti 16GB · i5-14600K · 64GB DDR4", "",
         f"**Phiên bản bộ test:** {BENCH_VERSION}. Chỉ so điểm trực tiếp với các lần chạy cùng phiên bản.", "",
         f"Luật: bỏ model nếu câu đầu < {args.min_tok_s:g} tok/s · long-context bỏ mức lớn hơn nếu < {args.min_tok_s:g} tok/s · "
         f"KV cache q8_0 ở ≤32k, {args.kv_long} từ 64k.", "",
         "## 1. Tổng hợp", "",
         f"Điểm chất lượng tính trên {len(TASKS)} câu (0–100). Long-context: điểm tìm dữ kiện · tốc độ sinh.", "",
         "| # | Model | Mục đích chính | Trạng thái | Điểm | Code | Security | Reasoning | Chat | tok/s | giây/câu | VRAM | LC 32k | LC 64k | LC 128k | LC 256k |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        speed = "–" if r["speed"] is None else f"{r['speed']:.1f}"
        avg_s = "–" if r["avg_s"] is None else f"{r['avg_s']:.0f}"
        L.append(f"| {i} | {r['m'].stem} | {r['prof']['purpose']} | {r['state']} | **{pct(r['total'])}** | "
                 + " | ".join(pct(r["per_cat"][c]) for c in cats)
                 + f" | {speed} | {avg_s} | {r['meta'].get('vram_gb') or '–'} | "
                 + " | ".join(lc_cell(r["lc"][c]) for c in LADDER) + " |")

    L += ["", "## 2. Điểm từng câu chất lượng", "",
          "| Model | " + " | ".join(t["id"] for t in TASKS) + " |",
          "|---|" + "---|" * len(TASKS)]
    for r in rows:
        L.append(f"| {r['m'].stem} | " + " | ".join(
            pct(r["q"][t["id"]]["score"]) if t["id"] in r["q"] else "–" for t in TASKS) + " |")

    L += ["", "## 3. Chi tiết long-context", "",
          "| Model | Context | KV | Trạng thái | Điểm | Tìm được | VRAM | Nạp prompt (s) | Sinh tok/s | Tổng (s) | °C max | W max |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        for c in LADDER:
            x = r["lc"][c]
            if not x:
                continue
            if "score" in x:
                g = x.get("gpu") or {}
                L.append(f"| {r['m'].stem} | {c // 1024}k | {x.get('kv')} | {x['status']} | {x['score'] * 100:.0f} | "
                         f"{', '.join(x['found']) or 'không'} | {x.get('vram_gb') or '–'} | {x['prefill_s']:.0f} | "
                         f"{x['tg_tok_s']} | {x['wall_s']:.0f} | {g.get('temp_max_c', '–')} | {g.get('power_max_w', '–')} |")
            else:
                L.append(f"| {r['m'].stem} | {c // 1024}k | – | {x['status']} | – | – | – | – | – | – | – | – |")

    L += ["", "## 4. Cấu hình, file model và GPU", "",
          "SHA-256 để chắc các tháng đang so đúng cùng một file. Nhiệt độ/công suất đo trong vòng chất lượng. "
          "Cột `-ncmoe` = số tầng MoE ép ra CPU (`auto` = để `--fit` tự lo, mặc định cho mọi model — "
          "xem ghi chú ở PROFILES trong benchmark.py vì sao không ép cứng theo cấu hình máy khác).", "",
          "| Model | Họ | Engine | Context tối đa | temp | top_p | top_k | min_p | threads | -ncmoe | khác | SHA-256 (16 ký tự đầu) | °C max | W TB / max |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        p = r["prof"]
        extra = ", ".join(f"{k}={p[k]}" for k in ("repeat_penalty", "presence_penalty", "yarn_orig") if k in p)
        sha = (load_json(out / "raw" / r["m"].stem / "_file.json") or {}).get("sha256", "")
        g = r["meta"].get("gpu") or {}
        power = f"{g['power_avg_w']} / {g['power_max_w']}" if g else "–"
        ncmoe = p["n_cpu_moe"] if p.get("n_cpu_moe") is not None else "auto"
        L.append(f"| {r['m'].stem} | {p['family']} | {p.get('engine', 'engine')} | {max_context(r['m'], p) // 1024}k | "
                 f"{p['temperature']} | {p['top_p']} | {p['top_k']} | {p['min_p']} | {p.get('threads', '–')} | {ncmoe} | {extra or '–'} | "
                 f"`{sha[:16] or '–'}` | {g.get('temp_max_c', '–')} | {power} |")

    L += ["", "## 5. Ghi chú đánh giá", "", "*(để sau)*", ""]
    (out / "REPORT.md").write_text("\n".join(L), encoding="utf-8")


# ------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="Xem hướng dẫn ở đầu file benchmark.py")
    ap.add_argument("--models", default="*", help="lọc tên file model, vd \"Qwen3.6*\"")
    ap.add_argument("--models-dir", default="models", help="thư mục chứa model (mặc định models)")
    ap.add_argument("--resume", default="", help="thư mục results\\run-... để chạy tiếp")
    ap.add_argument("--skip-quality", action="store_true")
    ap.add_argument("--skip-longctx", action="store_true")
    ap.add_argument("--min-tok-s", type=float, default=20)
    ap.add_argument("--max-prefill-min", type=float, default=45)
    ap.add_argument("--kv-long", default="q8_0",
                    help="loại KV cache cho context >= 64k (mặc định q8_0 như 32k, để so các mức công bằng; "
                         "q4_0 = giống cấu hình trong ảnh, tốn ít VRAM hơn nhưng tìm dữ kiện kém hơn)")
    ap.add_argument("--max-tokens", type=int, default=12288,
                    help="trần TỔNG token (suy nghĩ + trả lời) cho câu chất lượng, tự nâng nếu < reasoning-budget + 4096")
    ap.add_argument("--reasoning-budget", type=int, default=8192)
    ap.add_argument("--task-timeout", type=int, default=1800, help="giây tối đa cho mỗi câu chất lượng")
    ap.add_argument("--longctx-timeout", type=int, default=3600, help="giây tối đa cho mỗi mức long-context")
    ap.add_argument("--no-exec", action="store_true")
    ap.add_argument("--max-ctx", type=int, default=262144, help="mức long-context lớn nhất cần đo (vd 131072)")
    args = ap.parse_args()
    LADDER[:] = [c for c in LADDER if c <= args.max_ctx]

    # max_tokens là trần tổng (suy nghĩ + trả lời). Khi model suy nghĩ chạm reasoning_budget,
    # phần trả lời cần đủ chỗ (code, trích dẫn...) nếu không sẽ bị cắt giữa đáp án.
    if args.max_tokens < args.reasoning_budget + 4096:
        args.max_tokens = args.reasoning_budget + 4096
    if args.max_tokens + 2048 > QUALITY_CTX:
        sys.exit(f"--max-tokens {args.max_tokens} quá lớn so với context câu chất lượng ({QUALITY_CTX}).")

    if not (ROOT / "engine" / "llama-server.exe").exists():
        print("CẢNH BÁO: không thấy engine\\llama-server.exe")
    busy = subprocess.run(["tasklist", "/FI", "IMAGENAME eq llama-server.exe"], capture_output=True, text=True).stdout
    if "llama-server.exe" in busy:
        sys.exit("Đang có llama-server khác chạy (chiếm GPU). Tắt nó trước rồi chạy lại.")

    models = [p for p in (ROOT / args.models_dir).glob("*.gguf") if fnmatch.fnmatch(p.name, args.models)]
    order_file = ROOT / "thu-tu.txt"
    order = []
    if order_file.exists():
        order = [l.strip().lower() for l in order_file.read_text(encoding="utf-8").splitlines()
                 if l.strip() and not l.lstrip().startswith("#")]
    models.sort(key=lambda p: (order.index(p.name.lower()) if p.name.lower() in order else len(order), p.name.lower()))
    if not models:
        sys.exit(f"Không có model nào khớp '{args.models}' trong models\\")

    out = Path(args.resume) if args.resume else ROOT.parents[1] / "results" / "local" / "text" / f"run-{datetime.now():%Y%m%d-%H%M%S}"
    for sub in ("raw", "answers", "server-logs"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    save_json(out / "config.json", {**vars(args), "bench_version": BENCH_VERSION})

    print(f"{len(models)} model · {len(TASKS)} câu chất lượng · kết quả: {out}\n")
    t_start = time.time()
    for i, model in enumerate(models, 1):
        prof = profile_for(model)
        print(f"[{i}/{len(models)}] {model.stem}  (họ: {prof['family']}, engine: {prof.get('engine', 'engine')}, "
              f"context tối đa: {max_context(model, prof) // 1024}k)")
        file_info = out / "raw" / model.stem / "_file.json"
        if not file_info.exists():
            print("  tính SHA-256...", end="", flush=True)
            save_json(file_info, {"file": model.name, "size": model.stat().st_size, "sha256": sha256_of(model)})
            print(" xong")
        meta = {}
        if not args.skip_quality:
            print("  CHẤT LƯỢNG")
            meta = run_quality(model, prof, out, args)
        if not args.skip_longctx and not meta.get("slow") and not meta.get("load_error"):
            print("  LONG-CONTEXT")
            run_longctx(model, prof, out, args)
        write_report(out, models, args)
        print(f"  xong · đã chạy {(time.time() - t_start) / 3600:.1f} giờ · báo cáo: {out / 'REPORT.md'}\n")

    print(f"HOÀN TẤT. Báo cáo: {out / 'REPORT.md'}")


if __name__ == "__main__":
    main()
