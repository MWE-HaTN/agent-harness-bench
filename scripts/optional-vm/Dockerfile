# Ảnh phân tích tĩnh cho agent_tools. Luôn chạy với --network none --read-only --user nobody.
# Python 3.14 để đọc được bytecode của exe PyInstaller đóng gói bằng Python 3.14 (marshal phải cùng phiên bản).
FROM python:3.14-slim
RUN apt-get update && apt-get install -y --no-install-recommends file binutils unzip p7zip-full && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pefile dnfile capstone cryptography pycryptodome python-magic pyinstaller oletools \
 && (pip install --no-cache-dir yara-python || echo "WARN: yara-python khong co ban cho 3.14") \
 && (pip install --no-cache-dir lief || echo "WARN: lief khong co ban cho 3.14")
COPY triage.py yara_test.py pyi_extract.py /opt/agent-tools/
