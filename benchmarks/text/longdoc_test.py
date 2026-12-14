"""Đọc tài liệu dài thật: sách bảo mật (Markdown) cắt theo các mức 32K-200K token, chèn 5 ghi chú để chấm tự động.

Mỗi mức hỏi 2 câu trong cùng một cuộc hội thoại:
  1. Tìm 5 ghi chú IR-7731 rải ở 10/30/50/70/90% tài liệu -> chấm tự động.
  2. Hỏi tiếp: tóm tắt 5 ý chính của tài liệu -> lưu để đọc tay, và đo xem câu hỏi thứ hai có dùng lại phần đã nạp không.
Ghi lại: số token prompt, thời gian nạp (chờ chữ đầu), tốc độ nạp, tốc độ sinh.

Dùng:
  python longdoc_test.py --label prefill4096 --offset 0.05
  python longdoc_test.py --label prefill8192 --offset 0.40   # đoạn khác của cùng cuốn sách để không trúng cache
"""
import argparse
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path

import strata_benchmark as sb

ROOT = Path(__file__).resolve().parent
MD = Path(__import__("os").environ.get("LONGDOC_MD", "longdoc-md"))  # thư mục tài liệu dài .md do bạn tự cung cấp; đổi tên file trong BOOKS cho khớp
BOOKS = {  # mỗi mức một cuốn khác nhau để các mức không dùng lại cache của nhau
    32768: "Malware__Malware Analysis__Practical Malware Analysis.md",
    65536: "Forensic__The Art of Memory Forensics - Detecting Malware and Threats in Windows, Linux, and Mac Memory (2014).md",
    131072: "Malware__Windows Internals, Part 1, 7th Edition - 2017.md",
    204800: "Malware__Windows Internals, 7th Edition, Part 2 - 2021.md",
    409600: "Malware__Windows Internals, 7th Edition, Part 2 - 2021.md",  # chỉ dùng cho bài 512K
}
NEEDLES = [
    (0.10, "Case note IR-7731: the implant found on host FIN-SRV-22 created the mutex Global\\qx9_lattice."),
    (0.30, "Case note IR-7731: that implant contacted the C2 domain update-cdn-relay.net on port 8443."),
    (0.50, "Case note IR-7731: the analyst assigned to the case was Lena Okafor from the Tier-3 team."),
    (0.70, "Case note IR-7731: persistence was a scheduled task named SyncCheck under \\Microsoft\\Windows\\Shell."),
    (0.90, "Case note IR-7731: the incident was closed on 2026-09-14 after FIN-SRV-22 was reimaged."),
]
Q1 = """Trong tài liệu trên có rải rác vài ghi chú "Case note IR-7731". Chỉ dựa vào tài liệu, hãy cho biết:
1. Mutex mà implant tạo ra là gì?
2. Domain C2 mà implant liên lạc là gì?
3. Ai là analyst phụ trách vụ việc?
4. Tên scheduled task dùng để duy trì (persistence) là gì?
5. Vụ việc được đóng ngày nào?
Dòng cuối cùng phải có dạng: `ĐÁP ÁN: mutex=<...>; c2=<...>; analyst=<họ tên>; task=<tên task>; closed=<YYYY-MM-DD>`"""
CHECKS = [("mutex (10%)", r"mutex\s*=.*qx9_lattice"), ("c2 (30%)", r"c2\s*=.*update-cdn-relay"),
          ("analyst (50%)", r"analyst\s*=.*Lena Okafor"), ("task (70%)", r"task\s*=.*SyncCheck"),
          ("closed (90%)", r"closed\s*=.*2026-09-14")]
Q2 = ("Bỏ qua các ghi chú IR-7731. Tóm tắt 5 ý chính quan trọng nhất của đoạn tài liệu trên cho người đang học bảo mật, "
      "mỗi ý 1-2 câu, bằng tiếng Việt.")


def chat_msgs(api, messages, max_tokens, timeout, effort):
    """Như sb.chat nhưng nhận cả lịch sử hội thoại."""
    payload = {"model": "strata", "messages": messages, "max_tokens": max_tokens, "stream": True,
               "stream_options": {"include_usage": True}, "reasoning_effort": effort}
    answer, reasoning, usage, finish = [], [], {}, None
    t0 = time.time(); first = None; status = "ok"
    try:
        with api.stream(payload, timeout) as resp:
            for raw in resp:
                if time.time() - t0 > timeout:
                    status = "timeout"; break
                line = raw.decode("utf-8", errors="replace").strip()
                if not line.startswith("data: "):
                    continue
                if line[6:] == "[DONE]":
                    break
                chunk = json.loads(line[6:])
                usage = chunk.get("usage") or usage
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
        status = f"lỗi: {e}"
    end = time.time()
    if status == "ok" and finish == "length":
        status = "truncated"
    ctoks = usage.get("completion_tokens") or 0
    ptoks = usage.get("prompt_tokens")
    prefill = (first or end) - t0
    dec = (ctoks - 1) / (end - first) if first and end > first and ctoks > 1 else 0
    return {"answer": "".join(answer), "reasoning": "".join(reasoning), "status": status,
            "wall_s": round(end - t0, 1), "prefill_s": round(prefill, 1), "decode_tok_s": round(dec, 1),
            "pp_tok_s": round(ptoks / prefill, 1) if ptoks and prefill > 0 else 0,
            "prompt_tokens": ptoks, "completion_tokens": ctoks}


def build_doc(api, book, target, offset):
    text = (MD / book).read_text(encoding="utf-8", errors="replace")
    start = int(len(text) * offset)
    # ký tự / token: lấy mẫu rải khắp đoạn sẽ dùng (đầu sách hay là mục lục toàn dấu chấm, làm lệch ước lượng),
    # rồi chỉnh lại 1 lần bằng cách đếm cả đoạn đã cắt
    rough = text[start:start + int(target * 6)]
    sample = "\n".join(rough[int(len(rough) * f):int(len(rough) * f) + 8000] for f in (0.15, 0.35, 0.55, 0.75, 0.9))
    cpt = len(sample) / max(sb.count_tokens(api, "Đếm thử: " + sample) - 20, 1)
    if len(text) - start < target * cpt:  # sách ngắn hơn mức cần: nối thêm từ đầu sách
        text = text + "\n\n" + text[:start]
    chars = int((target - 1500) * cpt)
    body = text[start:start + chars]
    real = sb.count_tokens(api, "Đếm thử: " + body)
    chars = int(chars * (target - 1500) / max(real, 1))
    body = text[start:start + chars]
    paras = body.split("\n\n")
    for frac, note in reversed(NEEDLES):
        paras.insert(int(len(paras) * frac), note)
    return "TÀI LIỆU:\n\n" + "\n\n".join(paras), cpt


def grade(answer):
    lines = [l for l in answer.strip().splitlines() if "ĐÁP ÁN" in l.upper()]
    line = lines[-1] if lines else answer[-600:]
    res = [(n, bool(re.search(p, line, re.I))) for n, p in CHECKS]
    return sum(ok for _, ok in res) / len(res), [n for n, ok in res if ok]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--label", required=True)
    ap.add_argument("--offset", type=float, default=0.05, help="bắt đầu cắt từ vị trí này của mỗi cuốn (0-1)")
    ap.add_argument("--sizes", default="32768,65536,131072,204800")
    ap.add_argument("--reasoning-effort", default="high")
    ap.add_argument("--max-tokens", type=int, default=16384)
    ap.add_argument("--timeout", type=int, default=3600)
    args = ap.parse_args()
    api = sb.Api(args.url, "")
    health = sb.wait_ready(api, 60)
    if not health:
        sys.exit(f"Không kết nối được {args.url}")
    out = ROOT.parents[1] / "results" / "local" / "text" / f"longdoc-{args.label}-{dt.datetime.now():%Y%m%d-%H%M%S}"
    (out / "raw").mkdir(parents=True, exist_ok=True)
    print(f"model {health.get('model')} · max_context {health.get('max_context')}\nKết quả: {out}\n", flush=True)
    rows = []
    for size in [int(s) for s in args.sizes.split(",")]:
        book = BOOKS[size]
        if size + args.max_tokens > (health.get("max_context") or 0):
            print(f"  - {size // 1024}K: vượt max_context, bỏ qua"); continue
        doc, cpt = build_doc(api, book, size, args.offset)
        msgs = [{"role": "user", "content": doc + "\n\n" + Q1}]
        r1 = chat_msgs(api, msgs, args.max_tokens, args.timeout, args.reasoning_effort)
        score, found = grade(r1["answer"])
        msgs += [{"role": "assistant", "content": r1["answer"]}, {"role": "user", "content": Q2}]
        r2 = chat_msgs(api, msgs, args.max_tokens, args.timeout, args.reasoning_effort)
        row = {"size": size, "book": book, "chars_per_token": round(cpt, 2), "score": score, "found": found,
               "q1": r1, "q2": r2}
        sb.save(out / "raw" / f"doc_{size}.json", row)
        rows.append(row)
        print(f"  - {size // 1024}K ({book[:40]}): tìm được {len(found)}/5 · prompt {r1['prompt_tokens']} tok · "
              f"nạp {r1['prefill_s']}s ({r1['pp_tok_s']} tok/s) · sinh {r1['decode_tok_s']} tok/s · {r1['status']} | "
              f"câu 2: chờ {r2['prefill_s']}s · sinh {r2['decode_tok_s']} tok/s · {r2['status']}", flush=True)
    L = [f"# Đọc tài liệu dài: {args.label}", "", f"Model: {health.get('model')} · {dt.datetime.now():%Y-%m-%d %H:%M} · "
         f"mức nghĩ {args.reasoning_effort} · cắt từ {args.offset:.0%} mỗi cuốn", "",
         "| Mức | Sách | Prompt (token) | Tìm được | Chờ chữ đầu (s) | Nạp tok/s | Sinh tok/s | Câu 2: chờ (s) | Câu 2: sinh tok/s |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        q1, q2 = r["q1"], r["q2"]
        L.append(f"| {r['size'] // 1024}K | {r['book'][:45]} | {q1['prompt_tokens']} | {len(r['found'])}/5 | {q1['prefill_s']} | "
                 f"{q1['pp_tok_s']} | {q1['decode_tok_s']} | {q2['prefill_s']} | {q2['decode_tok_s']} |")
    for r in rows:
        L += ["", f"## {r['size'] // 1024}K: {r['book']}", "", "**Câu 1 (tìm ghi chú):**", "", r["q1"]["answer"], "",
              "**Câu 2 (tóm tắt):**", "", r["q2"]["answer"]]
    (out / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    print(f"\nHOÀN TẤT. Báo cáo: {out / 'REPORT.md'}")


if __name__ == "__main__":
    main()
