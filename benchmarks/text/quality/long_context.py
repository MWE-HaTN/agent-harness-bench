"""Đo long-context: tạo bản kê kiểm kê thiết bị dài đúng N token, giấu 5 dữ kiện liên kết
ở 8% / 26% / 44% / 62% / 88% độ dài, bắt model nối chúng lại
(ticket -> mã thiết bị -> số serial -> hạn bảo hành + người phụ trách + phòng).

Chạy:
  python quality\\long_context.py --models "gpt-oss*,Qwen3-Coder*"
  python quality\\long_context.py --sizes 32768,65536,131072,262144

Tăng dần context; nếu một mức thất bại/timeout, hoặc dự đoán mức kế tiếp nạp prompt quá lâu, bỏ các mức lớn hơn.
"""

import argparse
import fnmatch
import json
import random
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

QDIR = Path(__file__).resolve().parent
ROOT = QDIR.parent
ENGINE = ROOT / "engine" / "llama-server.exe"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(QDIR))
from run_quality import final_line, stop_server, vram_used_mb, wait_ready  # noqa: E402

# tên model -> (context tối đa hỗ trợ, context gốc nếu cần YaRN để kéo dài)
MODEL_CTX = {
    "gpt-oss-20b": (131072, None),
    "Qwen3-Coder-30B-A3B": (262144, None),
    "Qwen3-14B": (131072, 32768),
    "Qwen3-32B": (131072, 32768),
    "Qwen2.5-Coder-32B": (131072, 32768),
    "DeepSeek-R1-Distill-Qwen-14B": (131072, None),
    "DeepSeek-R1-Distill-Qwen-32B": (131072, None),
    "gemma-3-27b": (131072, None),
    "Magistral-Small-2509": (131072, None),
    "Devstral-Small-2507": (131072, None),
}

NEEDLES = [
    (0.08, "[{n}] Ticket HD-48213: yêu cầu nâng RAM cho máy trạm mã thiết bị WS-7Q42 (đã duyệt)."),
    (0.26, "[{n}] Thiết bị WS-7Q42: số serial SN-88214477, ngày nhập kho 12/01/2024."),
    (0.44, "[{n}] Thiết bị WS-7Q42: người phụ trách là Trịnh Minh Khuê, bộ phận Kế toán."),
    (0.62, "[{n}] Bảo hành SN-88214477: hết hạn ngày 01/03/2026, nhà cung cấp Viettel-IT."),
    (0.88, "[{n}] Điều chuyển: thiết bị WS-7Q42 chuyển sang phòng B-417, tầng 4, tòa Bắc."),
]

QUESTION = """Trên đây là sổ ghi chép kiểm kê thiết bị IT của công ty trong một năm.
Hãy trả lời, chỉ dựa vào sổ ghi chép:
1. Ticket HD-48213 liên quan đến thiết bị có mã nào?
2. Số serial của thiết bị đó là gì?
3. Ai là người phụ trách thiết bị đó?
4. Serial đó hết hạn bảo hành ngày nào?
5. Thiết bị đó hiện đặt ở phòng nào?
Trích dẫn số thứ tự bản ghi làm bằng chứng cho từng ý.
Dòng cuối cùng phải có dạng: `ĐÁP ÁN: thiet_bi=<mã>; serial=<số>; phu_trach=<họ tên>; bao_hanh=<ngày>; phong=<mã phòng>`"""

CHECKS = [
    ("thiet_bi (8%)", r"thiet_bi\s*=\s*WS-7Q42\b"),
    ("serial (26%)", r"serial\s*=\s*SN-88214477\b"),
    ("phu_trach (44%)", r"phu_trach\s*=\s*Trịnh Minh Khuê"),
    ("bao_hanh (62%)", r"bao_hanh\s*=.*01[/-]03[/-]2026"),
    ("phong (88%)", r"phong\s*=\s*B-417\b"),
]


def filler(n, seed=7):
    """Bản ghi kiểm kê giả lập, có cài bẫy: mã thiết bị/ticket/phòng gần giống dữ kiện thật."""
    rng = random.Random(seed)
    ho = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi", "Đỗ", "Trịnh"]
    dem = ["Văn", "Thị", "Minh", "Thu", "Quốc", "Hải", "Ngọc", "Đức"]
    ten = ["An", "Bình", "Châu", "Dũng", "Hà", "Khôi", "Lan", "Nam", "Phúc", "Quân", "Trang", "Vy"]
    bp = ["Kế toán", "Nhân sự", "Kinh doanh", "Kỹ thuật", "Pháp chế", "Marketing", "Kho vận"]
    loai = ["WS", "LT", "PR", "SW", "MN", "SV"]
    toa = ["Bắc", "Nam", "Đông"]
    viec = ["thay pin CMOS", "cài lại hệ điều hành", "nâng ổ SSD", "thay bàn phím", "cập nhật BIOS",
            "vệ sinh quạt tản nhiệt", "cấp thêm màn hình", "thay cáp mạng", "nâng RAM", "cài phần mềm kế toán"]

    def ma():
        c = "".join(rng.choice("ABCDEFGHJKMNPQRSTUVWXYZ0123456789") for _ in range(4))
        return f"{rng.choice(loai)}-{c}"

    def nguoi():
        return f"{rng.choice(ho)} {rng.choice(dem)} {rng.choice(ten)}"

    def phong():
        return f"{rng.choice('ABC')}-{rng.randint(1, 9)}{rng.randint(0, 2)}{rng.randint(1, 9)}"

    traps = [
        "Ticket HD-48231: yêu cầu nâng RAM cho máy trạm mã thiết bị WS-7Q24 (bị từ chối).",
        "Thiết bị WS-7Q24: số serial SN-88214412, ngày nhập kho 03/02/2024.",
        "Thiết bị WS-7Q24: người phụ trách là Trịnh Minh Khôi, bộ phận Kho vận.",
        "Bảo hành SN-88214412: hết hạn ngày 15/07/2025, nhà cung cấp FPT-Telecom.",
        "Điều chuyển: thiết bị WS-7Q24 chuyển sang phòng B-471, tầng 7, tòa Nam.",
        "Ticket HD-48213-DUP: bản trùng, đã đóng, không xử lý.",
    ]
    out = []
    for _ in range(n):
        r = rng.random()
        if r < 0.004:
            out.append(rng.choice(traps))
        elif r < 0.35:
            out.append(f"Ticket HD-{rng.randint(10000, 99999)}: yêu cầu {rng.choice(viec)} cho thiết bị {ma()} ({rng.choice(['đã duyệt', 'đang chờ', 'hoàn tất'])}).")
        elif r < 0.65:
            out.append(f"Thiết bị {ma()}: người phụ trách là {nguoi()}, bộ phận {rng.choice(bp)}.")
        elif r < 0.9:
            out.append(f"Điều chuyển: thiết bị {ma()} chuyển sang phòng {phong()}, tầng {rng.randint(1, 9)}, tòa {rng.choice(toa)}.")
        else:
            out.append(f"Kiểm kê định kỳ: thiết bị {ma()} hoạt động bình thường, số serial {rng.randint(10**9, 10**10 - 1)}.")
    return out


def build_doc(lines):
    return "\n".join(f"[{i + 1}] {l}" for i, l in enumerate(lines))


def insert_needles(lines):
    lines = list(lines)
    for frac, text in NEEDLES:
        pos = int(len(lines) * frac)
        lines.insert(pos, text.split("] ", 1)[1])
    return lines


def http_json(url, payload, timeout=300):
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def count_tokens(port, text):
    return len(http_json(f"http://127.0.0.1:{port}/tokenize", {"content": text})["tokens"])


def sized_prompt(port, target_tokens):
    """Tạo prompt dài đúng khoảng target_tokens theo tokenizer của chính model đang nạp."""
    sample = build_doc(filler(400))
    per_line = count_tokens(port, sample) / 400
    q_tokens = count_tokens(port, QUESTION) + 64
    n = int((target_tokens - q_tokens) / per_line)
    for _ in range(3):
        doc = build_doc(insert_needles(filler(n)))
        total = count_tokens(port, doc) + q_tokens
        if abs(total - target_tokens) / target_tokens < 0.02:
            break
        n = int(n * target_tokens / total)
    prompt = "SỔ GHI CHÉP KIỂM KÊ:\n\n" + doc + "\n\n" + QUESTION
    return prompt, count_tokens(port, prompt)


def start_server(model_path, ctx, yarn_orig, args, log_path):
    cfg = getattr(args, "preset", None) or {}
    engine = ROOT / cfg["engine"] / "llama-server.exe" if cfg.get("engine") else ENGINE
    kv = cfg.get("kv", "q8_0")
    cmd = [
        str(engine), "-m", str(model_path),
        "--host", "127.0.0.1", "--port", str(args.port),
        "-c", str(ctx), "-np", "1",
        "-fa", "on", "-ctk", kv, "-ctv", kv,
        "--fit", "on", "--jinja", "--reasoning-format", "deepseek",
        "--reasoning-budget", str(args.reasoning_budget),
        "--timeout", str(args.case_timeout), "--no-webui",
    ]
    if cfg.get("cpu_moe"):
        cmd += ["--n-cpu-moe", str(cfg["cpu_moe"])]
    if cfg.get("threads"):
        cmd += ["-t", str(cfg["threads"])]
    if yarn_orig and ctx > yarn_orig:
        cmd += ["--rope-scaling", "yarn", "--rope-scale", str(ctx // yarn_orig), "--yarn-orig-ctx", str(yarn_orig)]
    log = open(log_path, "a", encoding="utf-8", errors="replace")
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    return subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, creationflags=flags), log


def ask(port, prompt, args):
    payload = {"messages": [{"role": "user", "content": prompt}], "temperature": args.temperature,
               "top_p": args.top_p, "top_k": args.top_k, "min_p": args.min_p, "repeat_penalty": args.repeat_penalty, "presence_penalty": args.presence_penalty,
               "max_tokens": args.max_tokens, "seed": 42, "stream": True}
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
                                 data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    answer, reasoning, timings, finish = [], [], {}, None
    t0 = time.time()
    first_tok = None
    status = "ok"
    with urllib.request.urlopen(req, timeout=args.case_timeout) as resp:
        for raw in resp:
            line = raw.decode("utf-8", errors="replace").strip()
            if not line.startswith("data: "):
                continue
            if line[6:] == "[DONE]":
                break
            chunk = json.loads(line[6:])
            if chunk.get("timings"):
                timings = chunk["timings"]
            for ch in chunk.get("choices", []):
                d = ch.get("delta") or {}
                if (d.get("reasoning_content") or d.get("content")) and first_tok is None:
                    first_tok = time.time()
                if d.get("reasoning_content"):
                    reasoning.append(d["reasoning_content"])
                if d.get("content"):
                    answer.append(d["content"])
                if ch.get("finish_reason"):
                    finish = ch["finish_reason"]
            if time.time() - t0 > args.case_timeout:
                status = "timeout"
                break
    if status == "ok" and finish == "length":
        status = "truncated"
    return {
        "answer": "".join(answer), "reasoning": "".join(reasoning), "status": status,
        "wall_s": round(time.time() - t0, 1),
        "prefill_s": round(((first_tok or time.time()) - t0), 1),
        "pp_tok_s": round(timings.get("prompt_per_second", 0) or 0, 1),
        "tg_tok_s": round(timings.get("predicted_per_second", 0) or 0, 1),
        "reasoning_tokens": len(reasoning),
    }


def grade(answer):
    line = final_line(answer)
    res = [(name, bool(re.search(p, line, re.I))) for name, p in CHECKS]
    return sum(ok for _, ok in res) / len(res), res


def model_key(stem):
    for k in MODEL_CTX:
        if k.lower() in stem.lower():
            return k
    return None


def build_jobs(args):
    """Trả về list nhóm; mỗi nhóm là các ca cùng một model, xếp theo context tăng dần."""
    if args.presets:
        presets = json.loads(Path(args.presets).read_text(encoding="utf-8"))
        groups = {}
        for p in presets:
            mdir = ROOT / p.get("models_dir", "models")
            hits = sorted(mdir.glob(p["model"]))
            if not hits:
                print(f"{p['name']}: không thấy file '{p['model']}' trong {mdir}, bỏ qua")
                continue
            groups.setdefault(p.get("group", p["model"]), []).append({
                "label": p["name"], "model": hits[0], "ctx": p["ctx"],
                "yarn_orig": p.get("yarn_orig"), "max_ctx": p.get("max_ctx", 10**9), "preset": p,
            })
        return [sorted(g, key=lambda j: j["ctx"]) for g in groups.values()]

    pats = [p.strip() for p in args.models.split(",")]
    models = [p for p in sorted((ROOT / "models").glob("*.gguf"))
              if any(fnmatch.fnmatch(p.name, pt if pt.endswith("*") or pt.endswith(".gguf") else pt + "*") for pt in pats)]
    order = list(MODEL_CTX)
    models.sort(key=lambda p: order.index(model_key(p.stem)) if model_key(p.stem) else 99)
    sizes = [int(s) for s in args.sizes.split(",")]
    groups = []
    for m in models:
        key = model_key(m.stem)
        if not key:
            print(f"{m.stem}: không có trong bảng MODEL_CTX, bỏ qua")
            continue
        max_ctx, yarn_orig = MODEL_CTX[key]
        groups.append([{"label": m.stem, "model": m, "ctx": c, "yarn_orig": yarn_orig,
                        "max_ctx": max_ctx, "preset": None} for c in sizes])
    return groups


def run_job(job, args, out):
    label, ctx = job["label"], job["ctx"]
    p = job["preset"] or {}
    run_args = argparse.Namespace(**vars(args))
    run_args.preset = p
    for k in ("temperature", "top_p", "top_k", "repeat_penalty", "min_p", "presence_penalty"):
        if k in p:
            setattr(run_args, k, p[k])

    print(f"\n{label} @ {ctx // 1024}k: đang nạp model...", flush=True)
    log_path = out / "server-logs" / f"{label}-{ctx}.log"
    v0 = vram_used_mb()
    proc, log = start_server(job["model"], ctx, job["yarn_orig"], run_args, log_path)
    row = {"model": label, "ctx": ctx, "kv": p.get("kv", "q8_0"), "cpu_moe": p.get("cpu_moe", "auto")}
    try:
        if not wait_ready(proc, args.port, 900):
            row["status"] = "không nạp được"
            print("  KHÔNG NẠP ĐƯỢC — xem log")
            return row
        row["vram_gb"] = round((vram_used_mb() - v0) / 1024, 1)
        prompt, ptoks = sized_prompt(args.port, ctx - args.max_tokens - 256)
        row["prompt_tokens"] = ptoks
        print(f"  VRAM {row['vram_gb']}GB · prompt {ptoks} token · đang hỏi...", flush=True)
        try:
            res = ask(args.port, prompt, run_args)
        except Exception as e:
            res = {"status": f"lỗi: {e}", "answer": "", "reasoning": "", "wall_s": 0,
                   "prefill_s": 0, "pp_tok_s": 0, "tg_tok_s": 0, "reasoning_tokens": 0}
        score, checks = grade(res["answer"])
        row.update({k: res[k] for k in ("status", "wall_s", "prefill_s", "pp_tok_s", "tg_tok_s", "reasoning_tokens")})
        row["score"] = score
        row["checks"] = {n: ok for n, ok in checks}
        (out / "raw" / f"{label}-{ctx}.json").write_text(
            json.dumps({**row, "answer": res["answer"], "reasoning": res["reasoning"]},
                       ensure_ascii=False, indent=2), encoding="utf-8")
        found = ", ".join(n for n, ok in checks if ok) or "không"
        print(f"  {score * 100:.0f}đ · nạp prompt {res['prefill_s']:.0f}s ({res['pp_tok_s']} tok/s) · "
              f"sinh {res['tg_tok_s']} tok/s · tổng {res['wall_s']:.0f}s · {res['status']} · tìm được: {found}")
        return row
    finally:
        stop_server(proc, log)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="*", help="pattern, nhiều pattern cách nhau bằng dấu phẩy")
    ap.add_argument("--sizes", default="32768,65536,131072,262144")
    ap.add_argument("--presets", default="", help="file JSON liệt kê từng cấu hình cần đo")
    ap.add_argument("--max-tokens", type=int, default=4096)
    ap.add_argument("--reasoning-budget", type=int, default=3072)
    ap.add_argument("--case-timeout", type=int, default=3600)
    ap.add_argument("--max-prefill-min", type=float, default=45, help="bỏ mức kế tiếp nếu dự đoán nạp prompt lâu hơn")
    ap.add_argument("--min-gen-tok-s", type=float, default=20, help="bỏ mức kế tiếp nếu tốc độ sinh dưới ngưỡng này")
    ap.add_argument("--resume", action="store_true", help="dùng lại kết quả đã có trong thư mục --out")
    ap.add_argument("--speed-only-from", type=int, default=262144,
                    help="từ context này trở lên, chỉ bỏ qua khi mức trước sinh dưới --min-gen-tok-s")
    ap.add_argument("--temperature", type=float, default=0.3)
    ap.add_argument("--top-p", type=float, default=0.95)
    ap.add_argument("--top-k", type=int, default=40)
    ap.add_argument("--min-p", type=float, default=0.05)
    ap.add_argument("--repeat-penalty", type=float, default=1.0)
    ap.add_argument("--presence-penalty", type=float, default=0.0)
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    # max_tokens là trần TỔNG (suy nghĩ + câu trả lời), phải lớn hơn hẳn reasoning_budget,
    # nếu không model reasoning dùng hết trần để "suy nghĩ" rồi bị cắt trước khi kịp viết đáp án.
    if args.max_tokens < args.reasoning_budget + 1024:
        old = args.max_tokens
        args.max_tokens = args.reasoning_budget + 2048
        print(f"CẢNH BÁO: --max-tokens ({old}) quá gần hoặc nhỏ hơn --reasoning-budget "
              f"({args.reasoning_budget}), tự nâng --max-tokens lên {args.max_tokens}")

    out = Path(args.out) if args.out else ROOT.parents[1] / "results" / "local" / "text" / f"longctx-{datetime.now():%Y%m%d-%H%M%S}"
    (out / "raw").mkdir(parents=True, exist_ok=True)
    (out / "server-logs").mkdir(exist_ok=True)
    rows = []

    for group in build_jobs(args):
        last = None
        for job in group:
            label, ctx = job["label"], job["ctx"]
            tag = f"{label} @ {ctx // 1024}k"
            base = {"model": label, "ctx": ctx}
            if ctx > job["max_ctx"]:
                print(f"\n{tag}: vượt context tối đa của model, bỏ qua")
                rows.append({**base, "status": "vượt giới hạn model"})
                continue
            last_speed = None
            if last:
                last_speed = last.get("slow_tok_s", last.get("tg_tok_s"))
            if last_speed is not None and last_speed < args.min_gen_tok_s:
                print(f"\n{tag}: mức trước chỉ {last_speed} tok/s (< {args.min_gen_tok_s:g}) -> bỏ qua")
                row = {**base, "status": f"bỏ qua (mức trước {last_speed} tok/s < {args.min_gen_tok_s:g})",
                       "slow_tok_s": last_speed}
                rows.append(row)
                last = row
                continue
            # Từ mức --speed-only-from trở lên (mặc định 256k), CHỈ luật tốc độ ở trên được phép chặn.
            relaxed = ctx >= args.speed_only_from
            if not relaxed and last and last["status"] != "ok":
                print(f"\n{tag}: mức trước {last['status']} -> bỏ qua")
                rows.append({**base, "status": f"bỏ qua (mức trước: {last['status']})"})
                continue
            if not relaxed and last and last.get("prefill_s"):
                predicted = last["prefill_s"] * (ctx / last["ctx"]) ** 1.3 / 60
                if predicted > args.max_prefill_min:
                    print(f"\n{tag}: dự đoán nạp prompt ~{predicted:.0f} phút -> bỏ qua")
                    rows.append({**base, "status": f"bỏ qua (dự đoán {predicted:.0f} phút)"})
                    continue
            raw_path = out / "raw" / f"{label}-{ctx}.json"
            if args.resume and raw_path.exists():
                cached = json.loads(raw_path.read_text(encoding="utf-8"))
                row = {k: v for k, v in cached.items() if k not in ("answer", "reasoning")}
                print(f"\n{tag}: dùng lại kết quả cũ -> {row.get('score', 0) * 100:.0f}đ")
            else:
                row = run_job(job, args, out)
            rows.append(row)
            last = row

    lines = ["# Kết quả long-context", "", f"Thời điểm: {datetime.now():%Y-%m-%d %H:%M}", "",
             "Điểm = tìm được bao nhiêu trong 3 dữ kiện giấu ở 12% / 51% / 83% độ dài tài liệu.", "",
             "| Model | Context | KV | CPU_MOE | Trạng thái | Điểm | VRAM GB | Nạp prompt (s) | pp tok/s | Sinh tok/s | Tổng (s) |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        head = f"| {r['model']} | {r['ctx'] // 1024}k | {r.get('kv', '–')} | {r.get('cpu_moe', '–')} | {r['status']} | "
        if "score" in r:
            lines.append(head + f"{r['score'] * 100:.0f} | {r.get('vram_gb', '–')} | {r['prefill_s']:.0f} | "
                                f"{r['pp_tok_s']} | {r['tg_tok_s']} | {r['wall_s']:.0f} |")
        else:
            lines.append(head + f"– | {r.get('vram_gb', '–')} | – | – | – | – |")
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nBáo cáo: {out / 'report.md'}")


if __name__ == "__main__":
    main()
