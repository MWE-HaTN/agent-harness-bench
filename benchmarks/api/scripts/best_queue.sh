#!/usr/bin/env bash
: "${BENCH_ROOT:?Đặt BENCH_ROOT=thư mục gốc của kit (vd /c/bench/agent-harness-bench) trước khi chạy}"
# Tốt nhất đấu tốt nhất: Strata (T=0.3, proxy v2 + nhắc) rồi Basalt NVFP4 (T=0.3, proxy v2 script_filter).
# Mỗi nhánh: 60 đề L2 mới + 16 câu VN, bộ đa ngôn ngữ, tốc độ 7 ngôn ngữ, tài liệu dài 32K/128K/256K, KPI idle+perf, nhật ký GPU.
# Cuối cùng LUÔN trả Strata hằng ngày (strata-qwen4.json, T=0.8 như cũ - chưa áp dụng gì khi chưa được duyệt).
V=${STRATA_DIR:-$BENCH_ROOT/../Strata-v2}
S=$BENCH_ROOT/benchmarks/api/scripts; DV=$BENCH_ROOT/benchmarks/api/dv
R=$BENCH_ROOT/benchmarks/text/results; O=$R/best-ab-20261211
BD=$BENCH_ROOT/basalt-0.7.3/basalt-v0.7.3-windows-x64
BM=$BENCH_ROOT/basalt-models
PY=$V/.venv/Scripts/python.exe
mkdir -p $O
log() { echo "$(date +%H:%M:%S) == $*"; }
ready() { for i in $(seq 1 120); do c=$(curl -s -o /dev/null -w "%{http_code}" -m 120 http://127.0.0.1:$1/v1/chat/completions -H "Content-Type: application/json" \
  -d '{"model":"qwen4-35b-a3b-orca-abliterated","messages":[{"role":"user","content":"Hello"}],"max_tokens":8,"chat_template_kwargs":{"enable_thinking":false}}'); [ "$c" = 200 ] && return 0; sleep 10; done; return 1; }
kill_engines() {
  powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { (\$_.Name -eq 'python.exe' -and (\$_.CommandLine -like '*serve/server.py*' -or \$_.CommandLine -like '*basalt*serve*')) -or \$_.Name -in 'strata.exe','basalt.exe' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force -Confirm:\$false }" 2>/dev/null
  sleep 10
}
start_strata() {  # $1 config, $2 log
  (cd $V/terminal && unset STRATA_API_KEY && nohup $PY serve/server.py --engine strata --config "$1" --port 8087 > "$2" 2>&1 &)
  for i in $(seq 1 90); do grep -q "^ready:" "$2" 2>/dev/null && return 0; sleep 10; done; return 1
}
gpu_log() { nvidia-smi --query-gpu=timestamp,power.draw,memory.used,utilization.gpu,temperature.gpu --format=csv,noheader -l 2 > "$1" 2>/dev/null & echo $!; }
suite() {  # $1 nhãn, $2 url proxy, $3 url engine
  G=$(gpu_log $O/gpu-$1.csv)
  log "$1: 60 de L2 moi + 16 cau VN"
  python -X utf8 $S/best_ab.py $O $1 $2
  log "$1: bo da ngon ngu"
  T_OVERRIDE=0.3 python -X utf8 $S/lang_suite.py $R/lang-suite-best-20261211 $1=$2
  log "$1: toc do 7 ngon ngu"
  T_OVERRIDE=0.3 DV_URL=$2 python -X utf8 $S/dv_speed.py $R/dv-speed-best-20261211 $1
  log "$1: tai lieu dai 32K/128K/256K"
  python -X utf8 $S/dg_tai_lieu.py $2 $O/longdoc-$1 32768,131072,262144
  log "$1: KPI idle + perf"
  python -X utf8 $S/kpi_bench.py --out $O/kpi-$1 --phases idle,perf,report --url $2 --direct $3 > $O/kpi-$1.out 2>&1
  kill $G 2>/dev/null
  powershell.exe -NoProfile -Command "Get-Process strata,basalt -ErrorAction SilentlyContinue | Select-Object ProcessName,@{n='RAM_GB';e={[math]::Round(\$_.WorkingSet64/1GB,1)}},@{n='PeakRAM_GB';e={[math]::Round(\$_.PeakWorkingSet64/1GB,1)}}" >> $O/ram-$1.txt
}

log "BAT DAU tot nhat dau tot nhat"
kill_engines
if start_strata "$BENCH_ROOT/benchmarks/api/dv/strata-best.json" $DV/serve-strata-best.out; then
  log "Strata tot nhat san sang"
  $PY "$BENCH_ROOT/harness/proxy.py" --listen 8089 --upstream http://127.0.0.1:8087 --lang-reminder --log $DV/best-strata.log > $DV/best-strata.out 2>&1 &
  P1=$!; sleep 5
  suite strata-best http://127.0.0.1:8089 http://127.0.0.1:8087
  kill $P1 2>/dev/null
else log "Strata tot nhat KHONG len"; fi

kill_engines
(cd $BD && unset STRATA_API_KEY && nohup ./bin/basalt.exe serve --config $BM/basalt-best.json > $DV/serve-basalt-best.out 2>&1 &)
if ready 8080; then
  log "Basalt tot nhat san sang"
  $PY "$BENCH_ROOT/harness/proxy.py" --listen 8091 --upstream http://127.0.0.1:8080 --basalt-script-filter --log $DV/best-basalt.log > $DV/best-basalt.out 2>&1 &
  P2=$!; sleep 5
  suite basalt-best http://127.0.0.1:8091 http://127.0.0.1:8080
  kill $P2 2>/dev/null
else log "Basalt tot nhat KHONG len"; tail -20 $DV/serve-basalt-best.out; fi

log "tra ve Strata hang ngay"
kill_engines
start_strata ../strata-qwen4.json $V/serve-daily.out && log "Strata hang ngay san sang" || log "Strata hang ngay KHONG len"
curl -s -o /dev/null -w "8088 proxy: %{http_code}\n" -m 300 http://127.0.0.1:8088/v1/chat/completions -H "Content-Type: application/json" \
  -d '{"model":"qwen4-35b-a3b-orca-abliterated","messages":[{"role":"user","content":"Hello"}],"max_tokens":8,"chat_template_kwargs":{"enable_thinking":false}}'
python -X utf8 $S/best_ab.py $O --report
echo BEST_QUEUE_DONE
