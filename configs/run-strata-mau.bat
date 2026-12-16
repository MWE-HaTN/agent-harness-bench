@echo off
setlocal
rem Mau bat Strata hang ngay: proxy 8088 -> Strata 8087, cau hinh lay tu repo (configs\strata-qwen4.json).
rem Dat truoc trong bien moi truong nguoi dung (hoac sua 2 dong set ben duoi):
rem   BENCH_ROOT = thu muc chua Strata-v2\ (engine-q4-0181, Strata-data, Strata-models) va text\models\
rem   STRATA_API_KEY = khoa Strata (bat buoc)
rem   DSH_DIR (tuy chon) = thu muc dsh co pnpm, de mo dsh web 3080
if not defined BENCH_ROOT set "BENCH_ROOT=C:\duong\dan\llm-benchmark"
if not defined STRATA set "STRATA=%BENCH_ROOT%\Strata-v2"
set "PY=%STRATA%\.venv\Scripts\python.exe"
set "KIT=%~dp0.."
set "PYTHONUTF8=1"
set "AGENT_TOOLS_MODE=host"

if not defined STRATA_API_KEY (
  echo Thieu STRATA_API_KEY. Dat no trong bien moi truong nguoi dung cua Windows roi chay lai.
  exit /b 1
)

rem Dung cau hinh chay duoc tu mau trong repo (ghi configs\strata-qwen4.local.json, file nay khong len git)
"%PY%" -X utf8 "%KIT%\scripts\render_strata_config.py" --root "%BENCH_ROOT%"
if errorlevel 1 (
  echo Khong dung duoc cau hinh Strata. Kiem tra BENCH_ROOT.
  pause
  exit /b 1
)

rem Proxy 8088 (harness\proxy.py: nhac ngon ngu + phat hien vong lap). Khong cap khoa rieng cho proxy.
rem Neu da co proxy chay thi ban moi tu thoat vi cong 8088 da bi dung.
setlocal
set "STRATA_API_KEY="
start "" "%STRATA%\.venv\Scripts\pythonw.exe" "%KIT%\harness\proxy.py" --listen 8088 --upstream http://127.0.0.1:8087 --lang-reminder
endlocal

if defined DSH_DIR start "dsh web" /D "%DSH_DIR%" /min cmd.exe /d /c pnpm.cmd dsh web --host 127.0.0.1 --port 3080

rem Neu cong 8087 da co Strata chay (vd. dang chay bo do), khong khoi dong them ban thu hai
netstat -ano | findstr /R /C:"127.0.0.1:8087 .*LISTENING" >nul
if not errorlevel 1 (
  echo Strata da chay o cong 8087 - bo qua khoi dong Strata. Proxy 8088 va dsh van mo.
  goto :eof
)

cd /d "%STRATA%\terminal"
"%PY%" serve\server.py --engine strata --config "%KIT%\configs\strata-qwen4.local.json" --port 8087
if errorlevel 1 pause
