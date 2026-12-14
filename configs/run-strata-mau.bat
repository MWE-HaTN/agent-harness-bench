@echo off
rem Mẫu bật Strata hằng ngày: proxy 8088 -> Strata 8087. Sửa 3 đường dẫn dưới cho máy bạn.
rem   STRATA = thư mục mã Strata (có terminal\serve\server.py), PY = python của venv Strata, KIT = thư mục kit này.
set "STRATA=C:\duong\dan\Strata"
set "PY=%STRATA%\.venv\Scripts\python.exe"
set "KIT=%~dp0.."

rem Strata đọc STRATA_API_KEY và sẽ bắt mọi app phải gửi khóa -> xóa trước khi chạy (máy chỉ nghe 127.0.0.1)
set "STRATA_API_KEY="
set "PYTHONUTF8=1"

rem Proxy chạy ẩn. Bản hằng ngày: auto_thinking_proxy.py ; bản đã thử tốt hơn: proxy.py --lang-reminder
start "" "%STRATA%\.venv\Scripts\pythonw.exe" "%KIT%\harness\proxy.py" --listen 8088 --upstream http://127.0.0.1:8087 --lang-reminder

rem Cấu hình: chép configs\strata-qwen4.json, thay <BENCH_ROOT> bằng thư mục chứa engine / pack / model của bạn
cd /d "%STRATA%\terminal"
"%PY%" serve\server.py --engine strata --config "%KIT%\configs\strata-qwen4.json" --port 8087
if errorlevel 1 pause
