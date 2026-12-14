"""Chạy benchmark cho một model bất kỳ (server API kiểu OpenAI), đọc cấu hình từ configs/bench.env.

    python -X utf8 run_bench.py proxy          chạy proxy v2 (để cửa sổ này mở) — các bộ khác gọi model qua proxy này
    python -X utf8 run_bench.py quick          ~15 phút: 26 ca ngôn ngữ + 3 đề agent (kiểm tra mọi thứ chạy được)
    python -X utf8 run_bench.py api            bộ gọi API: ngôn ngữ, 60 đề L2 + 16 câu tiếng Việt, 24 đề bảo mật, crackme (nguồn + exe)
    python -X utf8 run_bench.py agent          20 đề agent qua dsh: base-v3 (không harness) và harness-v3 (có harness)
    python -X utf8 run_bench.py trial          thử hai cách tự kiểm tra trên 9 đề mới, mỗi bên 1 lượt
    python -X utf8 run_bench.py all            api + agent
    python -X utf8 run_bench.py compare        dựng bảng so sánh với máy gốc -> results/local/<model>/SO-SANH.md

Kết quả: results/local/<BENCH_MODEL>/ . Chạy lại thì các bộ bỏ qua phần đã có (chạy tiếp được sau khi dừng).
"""
import os, re, subprocess, sys, time
from pathlib import Path

KIT = Path(__file__).resolve().parent
S = KIT / "benchmarks" / "api" / "scripts"
EV = KIT / "benchmarks" / "agent"
PY = sys.executable


def load_env():
    f = KIT / "configs" / "bench.env"
    if not f.exists():
        sys.exit("Thiếu bench.env: chép configs/bench.env.example thành configs/bench.env và điền thông tin model (xem docs/TAI-LAP.md bước 1).")
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip() if not line.strip().startswith("#") else ""
        if "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())
    for k in ("BENCH_MODEL", "BENCH_URL"):
        if not os.environ.get(k):
            sys.exit(f"bench.env thiếu {k}.")
    port = os.environ.get("BENCH_PROXY_PORT", "8089")
    os.environ.setdefault("BENCH_PROXY_URL", f"http://127.0.0.1:{port}/v1")
    os.environ["PYTHONUTF8"] = "1"


def model_dir():
    safe = re.sub(r"[^\w.\-]+", "_", os.environ["BENCH_MODEL"]).strip(".") or "model"
    d = KIT / "results" / "local" / safe
    d.mkdir(parents=True, exist_ok=True)
    return d


def root(url):   # http://host:port/v1 -> http://host:port (các script API tự thêm /v1/...)
    return re.sub(r"/v1/?$", "", url.rstrip("/"))


def run(cmd, env_extra=None, log=None):
    env = dict(os.environ, **(env_extra or {}))
    print(f"\n=== {time.strftime('%H:%M:%S')} {' '.join(str(c) for c in cmd)[:200]}", flush=True)
    if log:
        with open(log, "a", encoding="utf-8") as f:
            return subprocess.run([str(c) for c in cmd], env=env, stdout=f, stderr=subprocess.STDOUT).returncode
    return subprocess.run([str(c) for c in cmd], env=env).returncode


def proxy():
    args = [PY, "-X", "utf8", KIT / "harness" / "proxy.py", "--listen", os.environ.get("BENCH_PROXY_PORT", "8089"),
            "--upstream", root(os.environ["BENCH_URL"]), "--lang-reminder",
            "--log", model_dir() / "proxy.log", "--usage-log", model_dir() / "usage.jsonl"]
    if os.environ.get("BENCH_TOKENIZER_QWEN4", "0") != "1":
        args.append("--no-cjk-ban")   # danh sách token cấm dựng cho tokenizer Qwen4; model khác phải tắt
    print("Proxy v2 đang chạy (Ctrl+C để dừng). Để cửa sổ này mở trong khi chạy các bộ đo.", flush=True)
    sys.exit(subprocess.run([str(a) for a in args]).returncode)


def api_suites(out, quick=False):
    url = root(os.environ["BENCH_PROXY_URL"])
    name = os.environ["BENCH_MODEL"]
    temp = os.environ.get("BENCH_TEMPERATURE", "0.8")
    log = out / "api.log"
    run([PY, "-X", "utf8", S / "lang_suite.py", out / "lang", f"{name}={url}"], {"T_OVERRIDE": temp}, log)
    if quick:
        return
    run([PY, "-X", "utf8", S / "best_ab.py", out / "l2-vn", name, url], {"BEST_T": temp}, log)
    label = "bench-" + re.sub(r"[^\w.\-]+", "_", name)
    run([PY, "-X", "utf8", S / "sec_bench.py", url, label, "high", "32768", "sec_tasks_hard"], None, log)
    sec_src = KIT / "results" / "local" / "text" / f"sec-{label}"
    if sec_src.exists():
        import shutil
        shutil.copytree(sec_src, out / "sec-hard", dirs_exist_ok=True)
    for level in ("src", "exe"):
        run([PY, "-X", "utf8", KIT / "benchmarks" / "api" / "ctf" / "ctf_run.py", out / f"ctf-{level}", "model", url, "3"],
            {"CTF_LEVEL": level}, log)


def agent_suites(out, quick=False):
    env = {"EVAL_RESULTS": str(out / "agent-results.jsonl"), "EVAL_TIMEOUT": os.environ.get("EVAL_TIMEOUT", "1200"),
           "EVAL_USAGE_LOG": str(out / "usage.jsonl")}
    log = out / "agent.log"
    if quick:
        run([PY, "-X", "utf8", EV / "eval_run.py", "run", "harness-v3", "re3_ps1_config", "hcode_c_intovf", "web1_injection_page"], env, log)
        return
    run([PY, "-X", "utf8", EV / "eval_run.py", "run", "harness-v3"], env, log)
    run([PY, "-X", "utf8", EV / "eval_run.py", "run", "base-v3"], env, log)


def trial(out):
    from argparse import ArgumentParser
    parser = ArgumentParser(prog="run_bench.py trial")
    parser.add_argument("--suite", choices=("pilot", "dev", "robust", "holdout", "workflows", "check", "bounded"), default="pilot")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--reps", type=int, default=1)
    args = parser.parse_args(sys.argv[2:])
    dst = out / (args.suite + "-" + time.strftime("%Y%m%d-%H%M%S"))
    env = {"EVAL_USAGE_LOG": str(out / "usage.jsonl"), "EVAL_TIMEOUT": os.environ.get("TRIAL_TIMEOUT","180")}
    status = run([PY,"-X","utf8",EV / "trial.py","--out",dst,*sys.argv[2:]], env)
    if (dst / "trial.jsonl").is_file():
        cmd = [PY,"-X","utf8",EV / "trial_report.py",dst]
        if (out / "usage.jsonl").is_file():
            cmd += ["--usage",out / "usage.jsonl"]
        report = run(cmd)
        if report:
            sys.exit(report)
        print("Báo cáo",dst / "REPORT.md")
    if status:
        sys.exit(status)


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("proxy", "quick", "api", "agent", "all", "compare", "trial"):
        print(__doc__); sys.exit(1)
    load_env()
    cmd, out = sys.argv[1], model_dir()
    if cmd == "proxy":
        return proxy()
    if cmd == "trial":
        return trial(out)
    if cmd in ("quick", "api", "all"):
        api_suites(out, quick=(cmd == "quick"))
    if cmd in ("quick", "agent", "all"):
        agent_suites(out, quick=(cmd == "quick"))
    run([PY, "-X", "utf8", KIT / "scripts" / "compare.py", out])
    print(f"\nXong. Kết quả: {out}\nBảng so sánh: {out / 'SO-SANH.md'}")


if __name__ == "__main__":
    main()
