#!/bin/bash
: "${BENCH_ROOT:?Đặt BENCH_ROOT=thư mục gốc của kit (vd /c/bench/agent-harness-bench) trước khi chạy}"
# Đo KLD các bản nén SC117 so với UD-Q8_K_XL (gần gốc nhất có được) trên 5 loại văn bản (thu-nghiem/kld/corpus).
# llama.cpp b13132: mọi expert trên CPU (-ncmoe 40), bảng PLE đọc từ đĩa (-ot per_layer_token_embd=CPU, lazy), đoạn 512 token. Thêm Basalt NVFP4 qua basalt-bench --kld trên cùng file gốc.
# Tắt Strata hằng ngày trong lúc đo, xong bật lại. Kết quả results/local/text/kld-20261210/ · log thu-nghiem/queue-logs/kld_run.out
B=$BENCH_ROOT; V=${STRATA_DIR:-$B/../Strata-v2}; M=$V/Strata-models; L=$B/llama-cpp-b13132
C=$BENCH_ROOT/benchmarks/api/kld/corpus; R=$B/results/local/text/kld-20261210; K=$BENCH_ROOT/benchmarks/api/kld/base
OUT=$BENCH_ROOT/benchmarks/api/queue-logs/kld_run.out; N=Qwen4-35B-A3B-abliterated
unset STRATA_API_KEY; export PYTHONUTF8=1
log() { echo "$(date +%H:%M:%S) $*" >> $OUT; }
ready() {
  local w=0
  until curl -s -m 60 -o /dev/null -w "%{http_code}" -H "Content-Type: application/json" \
        -d '{"model":"qwen4-35b-a3b-orca-abliterated","messages":[{"role":"user","content":"hi"}],"max_tokens":8,"reasoning_effort":"none"}' localhost:$1/v1/chat/completions | grep -q 200; do
    sleep 10; w=$((w+1)); [ $w -gt 120 ] && return 1
  done; return 0
}
killall_srv() { powershell -NoProfile -Command "Get-CimInstance Win32_Process | ? { \$_.Name -in 'strata.exe','strata-q4-lite.exe','basalt.exe' -or (\$_.Name -eq 'python.exe' -and (\$_.CommandLine -match 'server.py')) } | % { Stop-Process -Id \$_.ProcessId -Force }" > /dev/null 2>&1; sleep 10; }
daily() { (cd $V/terminal && nohup ../.venv/Scripts/python.exe serve/server.py --engine strata --config ../strata-qwen4.json --port 8087 > ../serve-daily.out 2>&1 &); }
# đoạn 512 token (chấm 256 token sau) — đúng khuôn của basalt-bench --kld, để bản NVFP4 dùng chung file gốc
PPL="$L/llama-perplexity.exe -ngl 99 -ncmoe 40 -ot per_layer_token_embd=CPU --load-mode mmap --lazy-mode on -fa on -c 512 -b 2048 -ub 2048 -t 14"
BB=$B/basalt-0.7.2/basalt-v0.7.2-windows-x64/bin/basalt-bench.exe; NV=$B/basalt-models/sc117-nvfp4/Qwen4-35B-A3B-abliterated-NVFP4.basalt
declare -A MODEL=(
  [q8kxl]=$M/sc117-ud-q8kxl/$N-UD-Q8_K_XL-00001-of-00002.gguf
  [q6kxl]=$M/sc117-ud-q6kxl/$N-UD-Q6_K_XL-00001-of-00002.gguf
  [q5kxl]=$M/sc117-ud-q5kxl/$N-UD-Q5_K_XL-00001-of-00002.gguf
  [q4kxl]=$M/sc117-ud-q4kxl/$N-UD-Q4_K_XL-00001-of-00002.gguf
  [q4km]=$M/sc117-ud-q4km/$N-UD-Q4_K_M-00001-of-00002.gguf
  [iq4xs]=$M/sc117-ud-iq4xs/$N-UD-IQ4_XS-00001-of-00002.gguf
)
CATS="vi code en sec ans"

DLO=$BENCH_ROOT/benchmarks/api/queue-logs/dl_kld.out
waitdl() {  # tag -> 0 nếu tải và SHA OK
  until grep -qE "DL_$1_OK|DL_$1_LỖI" $DLO 2>/dev/null; do sleep 60; done
  grep -q "DL_$1_OK" $DLO || { log "BỎ $1: tải hoặc SHA lỗi"; return 1; }
}
run_q() {  # bản: KLD trên 5 loại
  local q=$1
  for c in $CATS; do
    [ -s $R/$q-$c.log ] && grep -q "Mean    KLD" $R/$q-$c.log && continue
    t0=$(date +%s)
    $PPL -m ${MODEL[$q]} --kl-divergence-base $K/$c.kld --kl-divergence > $R/$q-$c.log 2>&1
    log "$q · $c: $(grep -E 'Mean +KLD' $R/$q-$c.log | head -1 | tr -s ' ') · $(grep -E 'Same top p' $R/$q-$c.log | tr -s ' ') · $(( $(date +%s) - t0 )) s"
  done
}
mkdir -p $R $K
# --- đợt 1: có Q8 là đo được gốc + 3 bản Q4 + NVFP4
waitdl Q8 || exit 1
log "=== KLD đợt 1 (gốc Q8, Q4_K_XL, Q4_K_M, IQ4_XS, NVFP4) · tắt Strata hằng ngày"
killall_srv
for c in $CATS; do
  [ -s $K/$c.kld ] && continue
  t0=$(date +%s)
  $PPL -m ${MODEL[q8kxl]} -f $C/$c.txt --kl-divergence-base $K/$c.kld > $R/base-$c.log 2>&1
  log "gốc Q8 · $c: $(grep -oE 'Final estimate: PPL = [0-9.]+' $R/base-$c.log) · $(( $(date +%s) - t0 )) s · $(du -h $K/$c.kld 2>/dev/null | cut -f1)"
done
for q in q4kxl q4km iq4xs; do run_q $q; done
# Basalt NVFP4 trên cùng file gốc (đường decode của Basalt, cửa sổ kiểm 3 token như mặc định của gate)
for c in $CATS; do
  [ -s $R/nvfp4-$c.log ] && grep -qiE "kld" $R/nvfp4-$c.log && continue
  nch=$(grep -oE 'over [0-9]+ chunks' $R/base-$c.log | grep -oE '[0-9]+' | head -1); nch=${nch:-20}
  t0=$(date +%s)
  (cd $(dirname $NV) && $BB --model $NV --kld $nch --kld-base $K/$c.kld) > $R/nvfp4-$c.log 2>&1
  log "nvfp4 · $c ($nch đoạn): $(grep -iE 'kld' $R/nvfp4-$c.log | tail -2 | tr -s ' ' | tr '\n' ' ' | cut -c1-200) · $(( $(date +%s) - t0 )) s"
done
python -X utf8 $BENCH_ROOT/benchmarks/api/scripts/kld_report.py $R > /dev/null 2>&1
daily; ready 8087 && log "bật lại Strata hằng ngày (8087) · KLD_DOT1_DONE"
# --- đợt 2, 3: Q6 rồi Q5 khi tải xong (Strata hằng ngày chạy trong lúc chờ)
for t in Q6:q6kxl Q5:q5kxl; do
  tag=${t%%:*}; q=${t##*:}
  waitdl $tag || continue
  log "=== KLD $q · tắt Strata hằng ngày"; killall_srv
  run_q $q
  python -X utf8 $BENCH_ROOT/benchmarks/api/scripts/kld_report.py $R > /dev/null 2>&1
  daily; ready 8087 && log "bật lại Strata hằng ngày (8087)"
done
python -X utf8 $BENCH_ROOT/benchmarks/api/scripts/kld_report.py $R >> $OUT 2>&1
log "KLD_DONE"
