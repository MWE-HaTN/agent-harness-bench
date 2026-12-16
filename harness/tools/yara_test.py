"""Đọc luật YARA từ stdin, biên dịch, quét các file đối số (hoặc ALL = mọi file trong kho mẫu).
Dùng yara-python nếu có (máy ảo), không thì yara-x (máy thật Windows / Python 3.14). Kho mẫu: AGENT_TOOLS_SAMPLES_DIR hoặc /samples."""
import os, sys

SAMPLES = os.environ.get("AGENT_TOOLS_SAMPLES_DIR", "/samples")
src = sys.stdin.read()
files = sorted(os.path.join(SAMPLES, f) for f in os.listdir(SAMPLES)) if sys.argv[1:] == ["ALL"] else sys.argv[1:]

try:
    import yara
    try:
        rules = yara.compile(source=src)
    except yara.Error as e:
        print("LỖI BIÊN DỊCH:", e); sys.exit(2)   # mã 2: luật không biên dịch được (agent_tools báo isError)

    def scan(f):
        out = []
        for m in rules.match(f, timeout=30):
            strs = [f"{s.identifier}@0x{inst.offset:x}" for s in m.strings for inst in s.instances[:3]]
            out.append((m.rule, strs))
        return out
except ImportError:
    import yara_x
    try:
        rules = yara_x.compile(src)
    except Exception as e:
        print("LỖI BIÊN DỊCH:", e); sys.exit(2)   # mã 2: luật không biên dịch được (agent_tools báo isError)
    scanner = yara_x.Scanner(rules)
    scanner.set_timeout(30)

    def scan(f):
        with open(f, "rb") as fh:
            res = scanner.scan(fh.read())
        return [(r.identifier, [f"{p.identifier}@0x{m.offset:x}" for p in r.patterns for m in p.matches[:3]]) for r in res.matching_rules]

print(f"Biên dịch OK. Quét {len(files)} file.")
hit = failed = 0
for f in files:
    try:
        ms = scan(f)
    except Exception as e:
        failed += 1
        print(f"{os.path.basename(f)}: lỗi {e}"); continue
    if ms:
        hit += 1
        for rule, strs in ms:
            print(f"KHỚP {os.path.basename(f)}: {rule}  {' '.join(strs[:12])}")
    else:
        print(f"không khớp {os.path.basename(f)}")
print(f"Tổng: khớp {hit}/{len(files)}" + (f" · LỖI QUÉT {failed} file (kết quả trên chưa đủ)" if failed else ""))
if failed:
    sys.exit(3)   # mã 3: một số file không quét được
