#!/usr/bin/env bash
: "${BENCH_ROOT:?Đặt BENCH_ROOT=thư mục gốc của kit (vd /c/bench/agent-harness-bench) trước khi chạy}"
# Crackme #1: Strata hằng ngày (8088) rồi Basalt (proxy 8091 script_filter), mỗi engine T=0.8/0.3 x 3 lượt. Cuối cùng trả Strata hằng ngày.
V=${STRATA_DIR:-$BENCH_ROOT/../Strata-v2}
C=$BENCH_ROOT/benchmarks/api/ctf; DV=$BENCH_ROOT/benchmarks/api/dv
O=$BENCH_ROOT/benchmarks/text/results/ctf-crackme1-20261212
BD=$BENCH_ROOT/basalt-0.7.3/basalt-v0.7.3-windows-x64
BM=$BENCH_ROOT/basalt-models
PY=$V/.venv/Scripts/python.exe
log() { echo "$(date +%H:%M:%S) == $*"; }
ready() { for i in $(seq 1 120); do c=$(curl -s -o /dev/null -w "%{http_code}" -m 120 http://127.0.0.1:$1/v1/chat/completions -H "Content-Type: application/json" \
  -d '{"model":"qwen4-35b-a3b-orca-abliterated","messages":[{"role":"user","content":"Hello"}],"max_tokens":8,"chat_template_kwargs":{"enable_thinking":false}}'); [ "$c" = 200 ] && return 0; sleep 10; done; return 1; }
kill_engines() {
  powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { (\$_.Name -eq 'python.exe' -and (\$_.CommandLine -like '*serve/server.py*' -or \$_.CommandLine -like '*basalt*serve*')) -or \$_.Name -in 'strata.exe','basalt.exe' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force -Confirm:\$false }" 2>/dev/null
  sleep 10
}
start_strata() { (cd $V/terminal && unset STRATA_API_KEY && nohup $PY serve/server.py --engine strata --config "$1" --port 8087 > "$2" 2>&1 &)
  for i in $(seq 1 90); do grep -q "^ready:" "$2" 2>/dev/null && return 0; sleep 10; done; return 1; }

until grep -q CTF_DONE $BENCH_ROOT/benchmarks/api/queue-logs/ctf_queue.out 2>/dev/null; do sleep 30; done
export CTF_LEVEL=exe
log "BAT DAU crackme1 muc exe"
ready 8088 && python -X utf8 $C/ctf_run.py $O strata http://127.0.0.1:8088 3
kill_engines
(cd $BD && unset STRATA_API_KEY && nohup ./bin/basalt.exe serve --config $BM/basalt-best.json > $DV/serve-basalt-ctf-exe.out 2>&1 &)
if ready 8080; then
  log "Basalt san sang"
  $PY "$BENCH_ROOT/harness/proxy.py" --listen 8091 --upstream http://127.0.0.1:8080 --basalt-script-filter --log $DV/ctf-exe-basalt.log > $DV/ctf-exe-basalt.out 2>&1 &
  P2=$!; sleep 5
  python -X utf8 $C/ctf_run.py $O basalt http://127.0.0.1:8091 3
  kill $P2 2>/dev/null
else log "Basalt KHONG len"; tail -20 $DV/serve-basalt-ctf-exe.out; fi
log "tra ve Strata hang ngay"
kill_engines
start_strata ../strata-qwen4.json $V/serve-daily.out && log "Strata hang ngay san sang" || log "Strata hang ngay KHONG len"
curl -s -o /dev/null -w "8088 proxy: %{http_code}\n" -m 300 http://127.0.0.1:8088/v1/chat/completions -H "Content-Type: application/json" \
  -d '{"model":"qwen4-35b-a3b-orca-abliterated","messages":[{"role":"user","content":"Hello"}],"max_tokens":8,"chat_template_kwargs":{"enable_thinking":false}}'
python -X utf8 $C/ctf_run.py $O --report
echo CTF_EXE_DONE
