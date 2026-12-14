#!/usr/bin/env bash
: "${BENCH_ROOT:?Đặt BENCH_ROOT=thư mục gốc của kit (vd /c/bench/agent-harness-bench) trước khi chạy}"
# Hàng đợi sau temp_ab: (2) cấm chữ Hán có hại suy luận không -> (4) proxy theo bảng chữ -> (3) tốc độ theo danh sách token MTP
# (khởi động lại Strata 2 lần, cuối cùng LUÔN trả về cấu hình hằng ngày).
V=${STRATA_DIR:-$BENCH_ROOT/../Strata-v2}
S=$BENCH_ROOT/benchmarks/api/scripts
R=$BENCH_ROOT/benchmarks/text/results
DV=$BENCH_ROOT/benchmarks/api/dv
PY=$V/.venv/Scripts/python.exe
log() { echo "$(date +%H:%M:%S) == $*"; }

until grep -q "TEMP_AB_DONE" $BENCH_ROOT/benchmarks/api/queue-logs/temp_ab.out; do sleep 60; done
log "temp_ab xong"

log "buoc 2: cam chu Han va suy luan"
python -X utf8 $S/ban_l2.py $R/ban-ab-20261211 $R/temp-ab-20261211

log "buoc 4: proxy theo bang chu (8089 khong nhac, 8090 co nhac)"
$PY "$BENCH_ROOT/harness/proxy.py" --listen 8089 --upstream http://127.0.0.1:8087 --log $DV/v2.log > $DV/v2.out 2>&1 &
P1=$!
$PY "$BENCH_ROOT/harness/proxy.py" --listen 8090 --upstream http://127.0.0.1:8087 --log $DV/v2nhac.log --lang-reminder > $DV/v2nhac.out 2>&1 &
P2=$!
sleep 5; cat $DV/v2.out $DV/v2nhac.out
python -X utf8 $S/lang_suite.py $R/lang-suite-20261211 v1=http://127.0.0.1:8088 v2=http://127.0.0.1:8089 v2nhac=http://127.0.0.1:8090
kill $P1 $P2 2>/dev/null

stop_strata() {
  powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { (\$_.Name -eq 'python.exe' -and \$_.CommandLine -like '*serve/server.py*') -or \$_.Name -eq 'strata.exe' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force -Confirm:\$false }"
  sleep 10
}
start_strata() {   # $1 = config, $2 = file log
  (cd $V/terminal && unset STRATA_API_KEY && nohup $PY serve/server.py --engine strata --config "$1" --port 8087 > "$2" 2>&1 &)
  for i in $(seq 1 90); do grep -q "^ready:" "$2" 2>/dev/null && { log "Strata san sang ($1)"; return 0; }; sleep 10; done
  log "Strata KHONG san sang sau 15 phut ($1)"; return 1
}

log "buoc 3: toc do theo danh sach token MTP"
python -X utf8 $S/dv_speed.py $R/dv-speed-20261211 A
if grep -q draft_vocab_vi_en_cjk_ru $DV/strata-dv-B.json; then
  stop_strata
  start_strata "$BENCH_ROOT/benchmarks/api/dv/strata-dv-B.json" $DV/serve-dv-B.out && python -X utf8 $S/dv_speed.py $R/dv-speed-20261211 B
else
  log "khong tao duoc cau hinh B, bo qua"
fi
stop_strata
start_strata "$BENCH_ROOT/benchmarks/api/dv/strata-dv-C.json" $DV/serve-dv-C.out && python -X utf8 $S/dv_speed.py $R/dv-speed-20261211 C
stop_strata
start_strata ../strata-qwen4.json $V/serve-daily.out
python -X utf8 $S/dv_speed.py $R/dv-speed-20261211 A2
log "QUEUE_LANG_DONE"
