"""So file runtime của bạn với máy gốc (chỉ cần khi muốn chạy Strata GIỐNG HỆT máy gốc):

    python -X utf8 scripts/verify_runtime.py <thư mục gốc>     # thư mục chứa engine-q4-0181/, Strata-data/, Strata-models/ (và text/models/)

Đọc configs/MANIFEST-RUNTIME.sha256 (sha256 · kích thước · đường dẫn tương đối) và báo từng file: khớp / khác / thiếu.
File model 31 GB mất vài phút để băm. Đường dẫn bắt đầu bằng text/models/ được tìm ở <thư mục gốc>/text/models/ hoặc
<thư mục gốc>/../text/models/.
"""
import hashlib, sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).resolve()
    ok = bad = miss = 0
    for line in (KIT / "configs" / "MANIFEST-RUNTIME.sha256").read_text(encoding="utf-8").splitlines():
        parts = line.split(None, 2)
        if len(parts) != 3:
            continue
        want, size, rel = parts[0], int(parts[1]), parts[2].strip()
        cands = [root / rel] + ([root.parent / rel] if rel.startswith("text/") else [])
        p = next((c for c in cands if c.exists()), None)
        if p is None:
            miss += 1; print(f"❌ thiếu   {rel}"); continue
        if p.stat().st_size != size:
            bad += 1; print(f"❌ khác    {rel} (kích thước {p.stat().st_size} ≠ {size})"); continue
        got = sha(p)
        if got == want:
            ok += 1; print(f"✅ khớp    {rel}")
        else:
            bad += 1; print(f"❌ khác    {rel} (sha256 {got[:16]}… ≠ {want[:16]}…)")
    print(f"\n{ok} khớp · {bad} khác · {miss} thiếu")
    sys.exit(0 if not bad and not miss else 1)


if __name__ == "__main__":
    main()
