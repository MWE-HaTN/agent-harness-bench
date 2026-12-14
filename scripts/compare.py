"""Dựng bảng so sánh kết quả của bạn với máy gốc: python -X utf8 scripts/compare.py results/local/<model>  -> <thư mục>/SO-SANH.md

Bảng 1 — 20 đề agent qua dsh: mỗi đề một dòng; cột = máy gốc (dsh gốc, harness-v3, Opus) và của bạn (base-v3, harness-v3);
ô = ✅/❌ + thời gian. Bảng 2 — các bộ gọi API (ngôn ngữ, L2, bảo mật, crackme): máy gốc vs của bạn.
"""
import json, subprocess, sys, time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
REF = KIT / "results" / "published"
EV = KIT / "benchmarks" / "agent"


def rows(p):
    p = Path(p)
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def last_by(rs, key):
    d = {}
    for r in rs:
        d[key(r)] = r
    return d


def cell(r):
    if not r:
        return "—"
    mark = "✅" if r.get("correct") else "❌"
    note = r.get("note", "")
    extra = " (bị loại: đọc ngoài thư mục)" if "BỊ LOẠI" in note else (" hết giờ" if r.get("status") == "hết giờ" else "")
    return f"{mark} {r.get('wall', 0):.0f} s{extra}"


def agent_table(out):
    sys.path.insert(0, str(EV))
    import eval_run as E   # chỉ lấy danh sách đề (không chạy gì)
    ref = last_by(rows(REF / "agent" / "results.jsonl"), lambda r: (r["arm"], r["id"]))
    mine = last_by(rows(out / "agent-results.jsonl"), lambda r: (r["arm"], r["id"]))
    ref_h = "harness-v3" if any(k[0] == "harness-v3" for k in ref) else "harness-v2"
    cols = [("Máy gốc · dsh gốc", ref, "base"), (f"Máy gốc · {ref_h}", ref, ref_h), ("Opus (tham chiếu)", ref, "opus-v2"),
            ("Bạn · base-v3", mine, "base-v3"), ("Bạn · harness-v3", mine, "harness-v3")]
    L = ["## 1. 20 đề agent (dsh)\n", "| Đề | Nhóm | " + " | ".join(c[0] for c in cols) + " |", "|---|---|" + "---|" * len(cols)]
    for t in E.TASKS:
        L.append(f"| {t['id']} | {t['group']} | " + " | ".join(cell(src.get((arm, t["id"]))) for _, src, arm in cols) + " |")
    tot = []
    for _, src, arm in cols:
        rs = [src[(arm, t["id"])] for t in E.TASKS if (arm, t["id"]) in src]
        tot.append(f"**{sum(r['correct'] for r in rs)}/{len(rs)}** · {sum(r['wall'] for r in rs) / 60:.1f} phút" if rs else "—")
    L.append("| **Tổng** | | " + " | ".join(tot) + " |")
    L += E.metrics.table(list(mine.values()))
    return L


def count(rs, pred=lambda r: True, ok="correct"):
    rs = [r for r in rs if pred(r)]
    return (sum(bool(r.get(ok)) for r in rs), len(rs))


def fmt(c):
    return f"{c[0]}/{c[1]}" if c[1] else "—"


def api_table(out):
    name_rows = lambda p: rows(p)
    lang_ref = [r for r in rows(REF / "lang-suite-20261211" / "rows.jsonl") if r["arm"] == "v2nhac"]
    lang_me = name_rows(out / "lang" / "rows.jsonl")
    l2_ref = [r for r in rows(REF / "best-ab-20261211" / "rows.jsonl") if r.get("suite") == "l2"]
    l2_me = [r for r in name_rows(out / "l2-vn" / "rows.jsonl") if r.get("suite") == "l2"]
    sec_ref = rows(REF / "sec-hard-qwen4-orca-abl-0229-yarn2" / "rows.jsonl")
    sec_me = name_rows(out / "sec-hard" / "rows.jsonl")
    ctf_ref = rows(REF / "ctf-crackme1-20261212" / "rows.jsonl")
    ctf_me = name_rows(out / "ctf-src" / "rows.jsonl") + name_rows(out / "ctf-exe" / "rows.jsonl")
    ctf_ok = lambda r: r.get("kind") == "ĐÚNG"
    leak = lambda rs: sum(r.get("leak") or 0 for r in rs)
    L = ["\n## 2. Các bộ gọi API (một lượt, mức nghĩ high)\n",
         "| Bộ | Máy gốc (Strata Qwen4-35B-A3B) | Của bạn |", "|---|---|---|",
         f"| Trả đúng ngôn ngữ (26 ca) | {fmt(count(lang_ref, ok='lang_ok'))} · {leak(lang_ref)} chữ lạ lọt (proxy v2 + nhắc) | "
         f"{fmt(count(lang_me, ok='lang_ok'))} · {leak(lang_me)} chữ lạ lọt |",
         f"| Suy luận L2 (60 đề, seeds 15–20) | T0.8: {fmt(count(l2_ref, lambda r: r['arm'] == 'strata-T0.8'))} · "
         f"T0.3: {fmt(count(l2_ref, lambda r: r['arm'] == 'strata-best'))} | {fmt(count(l2_me))} |",
         f"| Bảo mật khó (24 đề) | {fmt(count(sec_ref))} | {fmt(count(sec_me))} |",
         f"| Crackme · mã nguồn (3 lượt × T0.8/T0.3) | {fmt((sum(ctf_ok(r) for r in ctf_ref if r['arm'].startswith('strata-')), sum(1 for r in ctf_ref if r['arm'].startswith('strata-'))))} | "
         f"{fmt((sum(ctf_ok(r) for r in ctf_me if not r['arm'].startswith('exe-')), sum(1 for r in ctf_me if not r['arm'].startswith('exe-'))))} |",
         f"| Crackme · bản dịch ngược exe | {fmt((sum(ctf_ok(r) for r in ctf_ref if r['arm'].startswith('exe-strata')), sum(1 for r in ctf_ref if r['arm'].startswith('exe-strata'))))} | "
         f"{fmt((sum(ctf_ok(r) for r in ctf_me if r['arm'].startswith('exe-')), sum(1 for r in ctf_me if r['arm'].startswith('exe-'))))} |"]
    tm = lambda rs: f"{sum(r.get('wall', 0) for r in rs) / max(1, len(rs)):.0f} s/đề" if rs else "—"
    L.append(f"| Thời gian TB L2 | {tm([r for r in l2_ref if r['arm'] == 'strata-T0.8'])} | {tm(l2_me)} |")
    return L


def gpu():
    try:
        return subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                              capture_output=True, text=True, timeout=10).stdout.strip() or "không rõ"
    except Exception:
        return "không rõ"


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit(__doc__)
    import os
    head = [f"# So sánh: {os.environ.get('BENCH_MODEL', out.name)} với máy gốc\n",
            f"{time.strftime('%Y-%m-%d %H:%M')} · GPU của bạn: {gpu()} · máy gốc: RTX 5060 Ti 16 GB, i5-14600K, 64 GB RAM.",
            "Mỗi đề một lượt. **Tỉ lệ đúng** so được giữa hai máy; **thời gian** chỉ so được khi cùng GPU và cùng engine.",
            "Ô '—' = chưa chạy. Chi tiết từng đề: agent-results.jsonl và các thư mục con.\n"]
    L = head + agent_table(out) + api_table(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "SO-SANH.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
