"""Tạo môi trường Python riêng cho công cụ phân tích của harness (chế độ host — chạy trên máy thật, không cần máy ảo):

    python -X utf8 scripts/setup_tools.py

Tạo harness/.venv-tools và cài: pefile, dnfile, capstone, cryptography, pycryptodome, pyinstaller, oletools, lief, yara-x,
python-magic(-bin). Chỉ cài trong thư mục đó, không đụng Python chung của máy. Cần mạng để tải gói từ PyPI.
"""
import os, subprocess, sys, venv
from pathlib import Path

V = Path(__file__).resolve().parent.parent / "harness" / ".venv-tools"
PKGS = ["pefile", "dnfile", "capstone", "cryptography", "pycryptodome", "pyinstaller", "oletools", "lief", "yara-x",
        "python-magic-bin" if os.name == "nt" else "python-magic"]

if not V.exists():
    print(f"Tạo {V}")
    venv.create(V, with_pip=True)
py = V / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
subprocess.run([str(py), "-m", "pip", "install", "-q", "--upgrade", "pip"])
bad = []
for p in PKGS:
    r = subprocess.run([str(py), "-m", "pip", "install", "-q", p], capture_output=True, text=True)
    print(("✅ " if r.returncode == 0 else "❌ ") + p)
    if r.returncode:
        bad.append(p)
print("\nXong." if not bad else f"\nThiếu: {bad} (công cụ tương ứng sẽ báo lỗi; các công cụ khác vẫn chạy).")
