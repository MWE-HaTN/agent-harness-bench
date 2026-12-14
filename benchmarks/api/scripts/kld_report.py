"""Gom log llama-perplexity --kl-divergence thành bảng: KLD trung bình, KLD p99, cùng top-1, tỉ lệ PPL theo loại văn bản.
    python -X utf8 kld_report.py <thư mục kết quả>   -> <thư mục>/REPORT.md"""
import re, sys
from pathlib import Path
R = Path(sys.argv[1])
CATS = [("vi", "Tiếng Việt"), ("code", "Code Python"), ("en", "Tài liệu kỹ thuật EN"), ("sec", "Bảo mật / log"), ("ans", "Lời giải của model")]
QS = [("q6kxl", "UD-Q6_K_XL", "30,5 + 21,8 GB"), ("q5kxl", "UD-Q5_K_XL", "27,8 + 15,4 GB"), ("q4kxl", "UD-Q4_K_XL", "24,7 + 11,5 GB"),
      ("q4km", "UD-Q4_K_M", "23,7 + 11,5 GB"), ("iq4xs", "UD-IQ4_XS", "20,5 + 11,5 GB"),
      ("nvfp4", "Basalt NVFP4 (SC117)", "19,6 GB")]


def grab(t, pat):
    m = re.search(pat, t)
    return float(m.group(1)) if m else None


def parse(p):
    if not p.exists(): return None
    t = p.read_text(encoding="utf-8", errors="replace")
    d = {"kld": grab(t, r"Mean\s+KLD:\s+([\d.]+)"), "kld_e": grab(t, r"Mean\s+KLD:\s+[\d.]+\s*±\s*([\d.]+)"),
         "p99": grab(t, r"99\.0%\s+KLD:\s+([\d.]+)"), "top": grab(t, r"Same top p:\s+([\d.]+)"),
         "ppl": grab(t, r"Mean\s+PPL\(Q\)/PPL\(base\)\s*:\s+([\d.]+)")}
    if d["kld"] is None:  # log của basalt-bench --kld
        d = {"kld": grab(t, r"KLD mean\s+([\d.]+)"), "kld_e": None, "p99": grab(t, r"KLD mean.*?p99\s+([\d.]+)"),
             "top": grab(t, r"same top-1\s+([\d.]+)%"), "ppl": None}
        lr = grab(t, r"ln\(PPL/base\)\s+(-?[\d.]+)")
        if lr is not None:
            import math; d["ppl"] = math.exp(lr)
    return d if d["kld"] is not None else None


L = ["# KLD các bản nén SC117 so với UD-Q8_K_XL", "",
     "Thước đo: llama-perplexity b13132, đoạn 512 token, chấm 256 token sau của mỗi đoạn; gốc so sánh là UD-Q8_K_XL (bản BF16 không được công bố). "
     "KLD càng thấp càng gần bản gốc; 'cùng top-1' = tỉ lệ token mà hai bản chọn giống nhau. Dòng NVFP4 đo bằng basalt-bench --kld trên cùng file gốc (đường decode của Basalt).", "",
     "| Bản | Dung lượng | KLD TB (cả 5 loại) | " + " | ".join(n for _, n in CATS) + " | Cùng top-1 TB | PPL / gốc |",
     "|---|---|---|" + "---|" * len(CATS) + "---|---|"]
for q, name, size in QS:
    rows = {c: parse(R / f"{q}-{c}.log") for c, _ in CATS}
    ok = [r for r in rows.values() if r]
    if not ok: continue
    avg = lambda k: sum(r[k] for r in ok if r[k] is not None) / max(1, sum(1 for r in ok if r[k] is not None))
    cells = [f"{rows[c]['kld']:.4f}" if rows[c] else "—" for c, _ in CATS]
    L.append(f"| {name} | {size} | **{avg('kld'):.4f}** | " + " | ".join(cells) + f" | {avg('top'):.2f}% | {avg('ppl'):.4f} |")
L += ["", "KLD p99 (1% token lệch nhiều nhất) theo loại:", "", "| Bản | " + " | ".join(n for _, n in CATS) + " |", "|---|" + "---|" * len(CATS)]
for q, name, _ in QS:
    rows = {c: parse(R / f"{q}-{c}.log") for c, _ in CATS}
    if any(rows.values()):
        L.append(f"| {name} | " + " | ".join(f"{rows[c]['p99']:.3f}" if rows[c] and rows[c]["p99"] is not None else "—" for c, _ in CATS) + " |")
(R / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
