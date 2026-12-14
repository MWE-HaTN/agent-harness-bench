"""Bóc script chính khỏi build-exe/dist/crackme1.exe (PyInstaller) -> crackme1-exe-dis.txt (bytecode dis) cho model đọc."""
import marshal, dis, io, re, hashlib
from PyInstaller.archive.readers import CArchiveReader
exe = 'build-exe/dist/crackme1.exe'
a = CArchiveReader(exe)
code = marshal.loads(a.extract('crackme1'))
buf = io.StringIO(); dis.dis(code, file=buf, show_caches=False)
d = re.sub(r' at 0x[0-9a-fA-F]+', '', buf.getvalue())
raw = open(exe, 'rb').read()
toc = "\n".join(f"  {n:<28} type={v[-1]} size={v[2]}" for n, v in a.toc.items())
hdr = f"""== Kết quả phân tích sơ bộ (do công cụ tạo ra, người phân tích chuyển cho bạn) ==
File: crackme1.exe · {len(raw)} byte · sha256 {hashlib.sha256(raw).hexdigest()}
Định dạng: PE32+ (x64) console · nhận diện: PyInstaller 6.x, kiểu onefile, Python 3.14 (python314.dll trong gói)
Danh sách mục trong gói CArchive (type: s = script chạy khi khởi động, m = module, b = binary):
{toc}

Mục 'crackme1' (type s) là script chính. Đã giải nén (zlib) và nạp bằng marshal; dưới đây là toàn bộ bytecode,
xuất bằng dis.dis() của Python 3.14 (bao gồm mọi code object con). Không có mã nguồn gốc.

"""
open('crackme1-exe-dis.txt', 'w', encoding='utf-8').write(hdr + d)
print(len(d.splitlines()), 'dòng dis')
