"""Bóc exe PyInstaller (chỉ đọc, KHÔNG chạy): mục lục CArchive, script khởi động (type s) -> dis, danh sách module trong PYZ.
python -I pyi_extract.py <file> [tên_mục_cần_dis ...]"""
import sys, marshal, dis, io, re, zlib, hashlib
from PyInstaller.archive.readers import CArchiveReader, ZlibArchiveReader
p = sys.argv[1]; want = sys.argv[2:]
raw = open(p, 'rb').read()
print(f"file: {p} · {len(raw)} byte · sha256 {hashlib.sha256(raw).hexdigest()}")
try:
    a = CArchiveReader(p)
except Exception as e:
    print(f"Không phải gói PyInstaller (hoặc phiên bản lạ): {type(e).__name__}: {e}"); sys.exit(4)   # mã 4: không đọc được gói
pyver = next((m.group(1) for n in a.toc for m in [re.match(r'python(3\d+)\.dll|libpython(3\.\d+)', n)] if m), None)
print(f"Python trong gói: {pyver or 'không rõ'} · Python sandbox: {sys.version_info.major}{sys.version_info.minor}")
print("Mục lục CArchive (type: s=script khởi động, m=module, b=binary, z=PYZ, x=dữ liệu):")
for n, v in a.toc.items():
    print(f"  {n:<40} type={v[-1]} nén={v[1]} gốc={v[2]}")
user_scripts = [n for n, v in a.toc.items() if v[-1] == 's' and not n.startswith(('pyiboot', 'pyi_rth'))]
print("Script của người viết (không phải khung PyInstaller):", user_scripts)
targets = want or user_scripts
for n in targets:
    if n not in a.toc:
        print(f"\n[không có mục {n}]"); continue
    data = a.extract(n)
    try:
        code = marshal.loads(data)
    except Exception as e:
        print(f"\n[{n}] không nạp được bằng marshal của Python sandbox ({e}). Có thể khác phiên bản Python."); continue
    buf = io.StringIO(); dis.dis(code, file=buf, show_caches=False)
    print(f"\n===== dis của '{n}' (đầy đủ, gồm code object con) =====")
    print(re.sub(r' at 0x[0-9a-fA-F]+', '', buf.getvalue()))
for n, v in a.toc.items():
    if v[-1] == 'z':
        try:
            z = ZlibArchiveReader(a.open_embedded_archive(n) if hasattr(a, 'open_embedded_archive') else p)
            mods = sorted(z.toc.keys())
            print(f"\nPYZ {n}: {len(mods)} module; không thuộc thư viện chuẩn có thể là:",
                  [m for m in mods if not m.split('.')[0] in sys.stdlib_module_names][:80])
        except Exception as e:
            print(f"\nPYZ {n}: không đọc được ({type(e).__name__})")
