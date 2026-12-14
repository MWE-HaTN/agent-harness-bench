"""Bộ văn bản đo KLD: 5 loại sát với việc hằng ngày, mỗi loại khoảng 45–55K ký tự. Chỉ dùng file trên máy, lọc chuỗi giống khóa/mật khẩu.
    python -X utf8 kld_corpus.py  -> benchmarks/api/kld/corpus/{vi,code,en,sec,ans}.txt
Nguồn 'ans' là câu trả lời của bản orca (model khác SC117) để không thiên vị bản nén SC117 nào."""
import re, glob
import os
from pathlib import Path
B = Path(__file__).resolve().parents[2]; V = Path(os.environ.get("STRATA_DIR", B.parent.parent / "Strata-v2")); OUT = B / "api/kld/corpus"
SECRET = re.compile(r"(hf_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|(?i:password|passwd|api[_-]?key|secret)\s*[:=]\s*\S+)")
def clean(t): return "\n".join(l for l in t.splitlines() if not SECRET.search(l))
def take(paths, limit):
    out, n = [], 0
    for p in paths:
        t = clean(Path(p).read_text(encoding="utf-8", errors="replace"))
        out.append(t[: limit - n]); n += len(out[-1])
        if n >= limit: break
    return "\n\n".join(out)
reports = sorted(glob.glob(str(B.parent / "results/local/text/*/REPORT.md")))[-40:]
srcs = {
    "vi": [B.parent / "results/published/GHI-CHU-TOI-UU.md", B / "text/DANH-SACH-MODEL.md"] + reports,
    "code": [V / "terminal/serve/server.py"],
    "en": [V / "docs/DETAILS.md"],
    "sec": [B / "text/quality/sec_tasks_hard.py", B / "text/quality/sec_tasks.py"],
    "ans": sorted(glob.glob(str(B.parent / "results/local/text/llama-qwen4-orca-abl-mtp-20261205-141009/answers/*.md"))),
}
for k, ps in srcs.items():
    t = take(ps, 52000)
    (OUT / f"{k}.txt").write_text(t, encoding="utf-8")
    print(k, len(t), "ký tự")
