"""Chuỗi nâng cấp Strata sau lượt dò sampler (chạy một lần, không hỏi):
  1. chờ SWEEP_DONE của lượt dò
  2. đo tốc độ bản đang chạy (đọc prompt ~16K, viết 1024 token)
  3. dừng Strata cũ (theo PID của server.py đang phục vụ cổng 8087)
  4. khởi động Strata mới từ thư mục --new (config của nó), chờ /health
  5. đo tốc độ bản mới, một yêu cầu thử
  6. chạy lại 20 đề, 1 lượt, rp100 (sweep_sampler.py --configs rp100 --reps 1)
Không in khóa API: lấy STRATA_API_KEY từ môi trường, chỉ dùng trong header.
"""
import argparse, json, os, subprocess, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
KEY = os.environ.get("STRATA_API_KEY", "")


def log(out, msg):
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with (out / "pipeline.log").open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def up(url="http://127.0.0.1:8087/health", t=5):
    try:
        urllib.request.urlopen(url, timeout=t).read(10); return True
    except Exception:
        return False


def chat(body, timeout=1800):
    req = urllib.request.Request("http://127.0.0.1:8087/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        j = json.load(r)
    return j, time.perf_counter() - t0


def speed(out, tag):
    para = ("Nhật ký hệ thống ghi nhận tiến trình dịch vụ khởi động, nạp cấu hình, kết nối cơ sở dữ liệu và mở cổng lắng nghe. "
            "Sau đó bộ lập lịch chạy các tác vụ định kỳ, ghi số liệu và dọn tệp tạm. ") * 1
    res = {}
    for i in range(2):                                  # lượt 2 là số đo (lượt 1 làm ấm)
        nonce = f"[{tag}-{i}-{time.time_ns()}] "
        long_prompt = nonce + para * 330                # ~16K token
        j, dt = chat({"model": "x", "messages": [{"role": "user", "content": long_prompt + "\nTóm tắt một câu."}],
                      "max_tokens": 32, "temperature": 0, "reasoning_effort": "none"})
        pt = j["usage"]["prompt_tokens"]
        res["prefill"] = (pt, round(dt, 2), round(pt / dt))
        j, dt = chat({"model": "x", "messages": [{"role": "user", "content": nonce + "Viết bài văn dài khoảng 900 từ về lịch sử Hà Nội."}],
                      "max_tokens": 1024, "temperature": 0, "reasoning_effort": "none"})
        ct = j["usage"]["completion_tokens"]
        res["decode"] = (ct, round(dt, 2), round(ct / dt, 1))
    log(out, f"TỐC ĐỘ {tag}: đọc {res['prefill'][0]} token trong {res['prefill'][1]} s (~{res['prefill'][2]} tok/s, gồm cả viết 32) · "
             f"viết {res['decode'][0]} token trong {res['decode'][1]} s (~{res['decode'][2]} tok/s, gồm đọc prompt ngắn)")
    return res


def server_pids():
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -match 'serve/server.py' "
          "-and $_.CommandLine -match '--port 8087' } | ForEach-Object { $_.ProcessId }")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    return [int(x) for x in r.stdout.split() if x.strip().isdigit()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sweep", required=True, help="thư mục kết quả lượt dò (chờ SWEEP_DONE)")
    ap.add_argument("--new", required=True, help="thư mục Strata mới (có strata-qwen4.json, terminal/)")
    ap.add_argument("--py", required=True, help="python của venv Strata")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = ROOT / "results" / "local" / "agent" / a.out
    out.mkdir(parents=True, exist_ok=True)
    if not KEY:
        log(out, "DỪNG: thiếu STRATA_API_KEY"); return
    prog = Path(a.sweep) / "progress.log"
    log(out, "chờ lượt dò xong ...")
    while "SWEEP_DONE" not in (prog.read_text(encoding="utf-8") if prog.exists() else ""):
        time.sleep(60)
    log(out, "lượt dò xong")
    try:
        speed(out, "cũ 0.2.29/0.1.77 · 128K · cache 2048")
    except Exception as e:
        log(out, f"đo tốc độ bản cũ lỗi: {e}")
    pids = server_pids()
    log(out, f"dừng Strata cũ, PID server.py {pids}")
    for p in pids:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p)], capture_output=True)
    for _ in range(60):
        if not up(t=2):
            break
        time.sleep(2)
    time.sleep(10)                                      # chờ VRAM được trả
    new = Path(a.new)
    # tạo qua WMI để server không thuộc nhóm tiến trình của tác vụ nền (sống tiếp khi script này kết thúc);
    # tiến trình WMI nhận biến môi trường người dùng (có STRATA_API_KEY) từ registry
    line = (f'cmd.exe /c ""{a.py}" -X utf8 serve/server.py --engine strata --config "{new / "strata-qwen4.json"}" '
            f'--host 127.0.0.1 --port 8087 > "{out / "strata-0232.out"}" 2>&1"')
    ps = ("$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$env:SL; CurrentDirectory=$env:SD}; "
          "\"$($r.ReturnValue) $($r.ProcessId)\"")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                       env=dict(os.environ, SL=line, SD=str(new / "terminal")))
    log(out, f"khởi động Strata mới (WMI): {r.stdout.strip()} {r.stderr.strip()[:200]}")
    t0 = time.time()
    while not up(t=5):
        if t0 and time.time() - t0 > 60 and not server_pids():
            log(out, "DỪNG: Strata mới không chạy; xem strata-0232.out"); return
        if time.time() - t0 > 1800:
            log(out, "DỪNG: Strata mới không lên sau 30 phút"); return
        time.sleep(10)
    log(out, f"Strata mới sẵn sàng sau {time.time() - t0:.0f} s")
    try:
        j, dt = chat({"model": "x", "messages": [{"role": "user", "content": "2+2 bằng mấy? Trả lời một số."}], "max_tokens": 2048})
        log(out, f"thử: '{(j['choices'][0]['message'].get('content') or '').strip()[:40]}' trong {dt:.1f} s")
        speed(out, "mới 0.2.32/0.1.81 · 512K · cache 8192")
    except Exception as e:
        log(out, f"DỪNG: yêu cầu thử lỗi: {e}"); return
    log(out, "chạy lại 20 đề · rp100 · 1 lượt")
    r = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "sweep_sampler.py"), "--configs", "rp100", "--reps", "1",
                        "--out", a.out + "-20de"], cwd=ROOT)
    log(out, f"20 đề xong rc={r.returncode}")
    log(out, "PIPELINE_DONE")


if __name__ == "__main__":
    main()
