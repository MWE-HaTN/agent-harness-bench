# yara-python chưa có bản cho Python 3.14 -> ảnh riêng 3.12 cho yara_test.
FROM python:3.12-slim
RUN pip install --no-cache-dir yara-python
COPY yara_test.py /opt/agent-tools/
