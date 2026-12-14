@echo off
setlocal
rem Mẫu bật Strata hằng ngày: proxy 8088 -> Strata 8087. Sửa 3 đường dẫn dưới cho máy bạn.
rem   STRATA = thư mục mã Strata (có terminal\serve\server.py), PY = python của venv Strata, KIT = thư mục kit này.
set "STRATA=C:\duong\dan\Strata"
set "PY=%STRATA%\.venv\Scripts\python.exe"
set "KIT=%~dp0.."

if not defined STRATA_API_KEY (
  echo Missing STRATA_API_KEY. Set it in the Windows user environment before starting.
  exit /b 1
)
set "AGENT_TOOLS_MODE=host"
set "PYTHONUTF8=1"

rem Proxy 8088 chuyen tiep yeu cau cua dsh. Khong cap khoa rieng cho proxy.
setlocal
set "STRATA_API_KEY="
start "" "%STRATA%\.venv\Scripts\pythonw.exe" "%KIT%\harness\proxy.py" --listen 8088 --upstream http://127.0.0.1:8087 --lang-reminder
endlocal

rem Neu da cau hinh profile web, dat DSH_DIR thanh thu muc dsh co pnpm.
if defined DSH_DIR start "dsh web" /D "%DSH_DIR%" /min cmd.exe /d /c pnpm.cmd dsh web --host 127.0.0.1 --port 3080

rem Cấu hình: chép configs\strata-qwen4.json, thay <BENCH_ROOT> bằng thư mục chứa engine / pack / model của bạn
cd /d "%STRATA%\terminal"
"%PY%" serve\server.py --engine strata --config "%KIT%\configs\strata-qwen4.json" --port 8087
if errorlevel 1 pause
