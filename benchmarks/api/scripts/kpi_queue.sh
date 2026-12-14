#!/bin/bash
: "${BENCH_ROOT:?Đặt BENCH_ROOT=thư mục gốc của kit (vd /c/bench/agent-harness-bench) trước khi chạy}"
# Bộ đo KPI + CPST. Giả định Strata hằng ngày đang chạy ở 8087, proxy ở 8088.
# 1) idle/perf/conc(1 slot)/tasks  2) khởi động nguội x3  3) thử 2 slot + --batch-mtp ở 8080 (KHÔNG áp dụng)  4) bật lại hằng ngày  5) báo cáo
B=$BENCH_ROOT; V=${STRATA_DIR:-$B/../Strata-v2}; S=$(cd "$(dirname "$0")" && pwd)
M=$B/benchmarks/text/results/kpi-$(date +%Y%m%d); OUT=$BENCH_ROOT/benchmarks/api/queue-logs/kpi.out; mkdir -p $M
unset STRATA_API_KEY; export PYTHONUTF8=1 PYTHONPATH=$S
killstrata() { powershell -NoProfile -Command "Get-CimInstance Win32_Process | ? { \$_.Name -eq 'strata.exe' -or (\$_.Name -eq 'python.exe' -and \$_.CommandLine -match 'server.py') } | % { Stop-Process -Id \$_.ProcessId -Force }" > /dev/null 2>&1; sleep 8; }
waitp() { local w=0; until curl -s localhost:$1/health | grep -q '"loaded": true'; do sleep 1; w=$((w+1)); [ $w -gt 600 ] && return 1; done; return 0; }
daily() { (cd $V/terminal && nohup ../.venv/Scripts/python.exe serve/server.py --engine strata --config ../strata-qwen4.json --port 8087 > ../serve-daily.out 2>&1 &); }
echo "=== KPI $(date '+%Y-%m-%d %H:%M') -> $M" >> $OUT
python -X utf8 $S/kpi_spec.py $M > /dev/null 2>&1
waitp 8087 || { echo "8087 không lên" >> $OUT; exit 1; }
python -X utf8 $S/kpi_bench.py --out $M --phases idle,perf,conc,tasks >> $OUT 2>&1

# khởi động nguội: tắt hẳn, bật lại, đo tới lúc sẵn sàng + yêu cầu đầu tiên
for i in 1 2 3; do
  killstrata; t0=$(date +%s.%N); daily
  if waitp 8087; then
    t1=$(date +%s.%N)
    python -X utf8 - "$t0" "$t1" "$M/cold.jsonl" >> $OUT 2>&1 <<'PY'
import sys, json, time
from kpi_cold import first
t0, t1, f = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
r = first(); r["ready_s"] = round(t1 - t0, 1)
open(f, "a", encoding="utf-8").write(json.dumps(r) + "\n"); print("  khởi động nguội", r, flush=True)
PY
  else echo "  khởi động nguội lần $i: không lên" >> $OUT; fi
done

# thử 2 slot + --batch-mtp (chỉ đo, không đổi cấu hình hằng ngày)
killstrata
python -X utf8 - <<'PY'
import json
p = __import__("os").environ["BENCH_ROOT"] + "/configs/strata-qwen4.json"
c = json.load(open(p, encoding="utf-8")); c["parallel"] = 2; c["args"] = c["args"] + ["--batch-mtp"]
c["log"] = c["log"].replace("strata-qwen4.log", "strata-opt-KPI-p2.log"); c["port"] = 8080
json.dump(c, open(p.replace("strata-qwen4.json", "strata-opt-KPI-p2.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
PY
(cd $V/terminal && nohup ../.venv/Scripts/python.exe serve/server.py --engine strata --config ../strata-opt-KPI-p2.json --port 8080 > ../serve-strata-opt-KPI.out 2>&1 &)
if waitp 8080; then
  echo "--- 2 slot lên: $(grep -hoE 'batch[^,]{0,80}' $V/strata-opt-KPI-p2.log | head -3 | tr '\n' ' ')" >> $OUT
  python -X utf8 $S/kpi_bench.py --out $M --phases conc --direct http://127.0.0.1:8080 --conc-label p2-batchmtp >> $OUT 2>&1
else
  echo "--- 2 slot: KHÔNG KHỞI ĐỘNG ĐƯỢC"; tail -5 $V/strata-opt-KPI-p2.log | cut -c1-200
fi >> $OUT
killstrata; mv $V/strata-opt-KPI-p2.* $V/serve-strata-opt-KPI.out $BENCH_ROOT/benchmarks/api/logs/ 2>/dev/null
daily; waitp 8087 && echo "  bật lại Strata hằng ngày (8087) $(date +%H:%M)" >> $OUT
python -X utf8 $S/kpi_bench.py --out $M --phases report > /dev/null 2>&1
echo "KPI_DONE $(date +%H:%M) $M/REPORT.md" >> $OUT
