"""So kỹ 3 mức temperature 0.3 / 0.8 / 1.0 qua proxy hằng ngày (cổng 8088: có cấm chữ Hán + hangul), đúng đường dùng thật.
  * L2: 60 đề suy luận MỚI (reasoning_hard level 2, seeds 9..14), mức nghĩ high, max 32768 token
  * VN: 16 câu tiếng Việt viết dài, mức nghĩ high, max 16384 token; lưu nguyên câu trả lời để chấm mù
Chạy xen kẽ: mỗi đề chạy liền 3 mức (thứ tự xoay vòng) để tải máy / giờ chạy chia đều cho cả 3 mức.
Chạy lại thì bỏ qua phần đã có.
    python -X utf8 temp_ab.py <thư mục kết quả>             chạy + báo cáo
    python -X utf8 temp_ab.py <thư mục kết quả> --report    chỉ báo cáo (+ trang chấm mù cham-mu.html)
"""
import os, ast, html, json, math, random, re, statistics, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
TEXT = HERE.parents[1] / "text"
sys.path[:0] = [str(HERE), str(TEXT), str(TEXT / "quality")]
from rt_common import call
import reasoning_hard as rh

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
URL = os.environ.get("TA_URL", "http://127.0.0.1:8088")
ROWS = OUT / "rows.jsonl"
SRV = HERE.parents[1] / "serve-daily.out"
TEMPS = [float(x) for x in os.environ.get("TA_TEMPS", "0.3,0.8,1.0").split(",")]
CJK = re.compile(r"[　-〿぀-ヿ㐀-䶿一-鿿豈-﫿＀-￯가-힯]")

rh.SEEDS = [9, 10, 11, 12, 13, 14]
L2 = rh.build_tasks(2)
_t = ast.parse((HERE / "temp_sweep.py").read_text(encoding="utf-8"))
VN = next(ast.literal_eval(n.value) for n in _t.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "VN")


def recov():
    try: return SRV.read_text(encoding="utf-8", errors="replace").count("repeated reasoning detected")
    except OSError: return 0


def load():
    if not ROWS.exists(): return []
    return [json.loads(l) for l in ROWS.read_text(encoding="utf-8").splitlines() if l.strip()]


def run():
    have = {(r["temp"], r["suite"], r["id"]) for r in load()}
    jobs = [("l2", t["id"], t["prompt"], t, 32768) for t in L2] + [("vn", f"vn{i:02d}", p, None, 16384) for i, p in enumerate(VN)]
    for k, (suite, tid, prompt, task, mx) in enumerate(jobs):
        order = TEMPS[k % 3:] + TEMPS[:k % 3]
        for T in order:
            if (T, suite, tid) in have: continue
            n0 = recov()
            r = call(URL, [{"role": "user", "content": prompt}], effort="high", max_tokens=mx, timeout=3600, extra={"temperature": T})
            row = {"temp": T, "suite": suite, "id": tid, "status": r["status"], "finish": r["finish"],
                   "cjk": len(CJK.findall(r["content"] + r["reasoning"])), "completion_tokens": r["completion_tokens"],
                   "reasoning_chars": len(r["reasoning"]), "tps": r["tps"], "wall": r["wall"], "t0": r["t0"], "recoveries": recov() - n0}
            if suite == "l2":
                got, ok = rh.grade(task, r["content"]) if r["status"] == "ok" else (None, False)
                row.update(correct=bool(ok), got=got, want=task["answer"])
            else:
                row["content"] = r["content"]
            with ROWS.open("a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"{time.strftime('%H:%M:%S')} T={T} {suite} {tid:<22} {'' if suite == 'vn' else ('ĐÚNG' if row['correct'] else 'sai ')} "
                  f"CJK {row['cjk']} · {r['completion_tokens']} tok · {r['tps']} tok/s · {r['finish']} · {r['status']}", flush=True)
        if k % 10 == 9: report()


def wilson(k, n, z=1.96):
    if not n: return (0, 0)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(100 * (c - h) / d), round(100 * (c + h) / d))


def mcnemar(b, c):
    """p hai phía, kiểm định dấu chính xác trên các đề bất đồng."""
    n = b + c
    if not n: return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def report():
    rows = load()
    l2 = {}
    for r in rows:
        if r["suite"] == "l2": l2.setdefault(r["id"], {})[r["temp"]] = r["correct"]
    full = {i: v for i, v in l2.items() if all(T in v for T in TEMPS)}
    L = ["# So kỹ temperature 0.3 / 0.8 / 1.0 (qua proxy 8088: cấm chữ Hán + hangul, mức nghĩ high)", "",
         f"L2 = đề suy luận mới (seeds 9–14), chỉ tính đề đã chạy đủ 3 mức: {len(full)}/{len(L2)}. Chạy xen kẽ 3 mức cho từng đề.", "",
         "| Temp | L2 đúng | Khoảng tin cậy 95% | Chạm trần (L2+VN) | Token TB L2 | Token TB VN | Chữ Hán lọt | Server cứu lặp | Tốc độ |",
         "|---|---|---|---|---|---|---|---|---|"]
    for T in TEMPS:
        rs = [r for r in rows if r["temp"] == T]
        if not rs: continue
        k = sum(1 for v in full.values() if v[T]); n = len(full); lo, hi = wilson(k, n)
        tl2 = [r["completion_tokens"] for r in rs if r["suite"] == "l2"]; tvn = [r["completion_tokens"] for r in rs if r["suite"] == "vn"]
        tps = [r["tps"] for r in rs if r["tps"]]
        L.append(f"| {T} | {k}/{n} ({round(100 * k / n) if n else 0}%) | {lo}–{hi}% | {sum(1 for r in rs if r['finish'] == 'length')} | "
                 f"{round(statistics.mean(tl2)) if tl2 else '—'} | {round(statistics.mean(tvn)) if tvn else '—'} | {sum(r['cjk'] for r in rs)} | "
                 f"{sum(r.get('recoveries', 0) for r in rs)} | {round(statistics.median(tps), 1) if tps else '—'} |")
    L += ["", "So từng cặp trên cùng đề (đề chỉ mức A đúng / đề chỉ mức B đúng, p = kiểm định McNemar chính xác):", ""]
    for a, b in [(0.3, 0.8), (1.0, 0.8), (0.3, 1.0)]:
        x = sum(1 for v in full.values() if v[a] and not v[b]); y = sum(1 for v in full.values() if v[b] and not v[a])
        L.append(f"- {a} vs {b}: {x} / {y} · p = {mcnemar(x, y):.2f}")
    kinds = sorted({i.rsplit('_L2_', 1)[0] for i in full})
    L += ["", "Theo loại đề (đúng / số đề):", "", "| Loại | " + " | ".join(str(T) for T in TEMPS) + " |", "|---|" + "---|" * len(TEMPS)]
    for kd in kinds:
        its = [v for i, v in full.items() if i.startswith(kd + "_L2_")]
        L.append(f"| {kd} | " + " | ".join(f"{sum(1 for v in its if v[T])}/{len(its)}" for T in TEMPS) + " |")
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    blind(rows)


def blind(rows):
    vn = {}
    for r in rows:
        if r["suite"] == "vn": vn.setdefault(r["id"], {})[r["temp"]] = r
    ids = sorted(i for i, v in vn.items() if all(T in v for T in TEMPS))
    if not ids: return
    rnd = random.Random(os.environ.get("TA_SEED", "cham-mu-20261211")); key = {}; parts = []
    for i in ids:
        temps = TEMPS[:]; rnd.shuffle(temps); key[i] = {"ABC"[j]: T for j, T in enumerate(temps)}
        q = VN[int(i[2:])]
        cols = "".join(f'<div class="ans"><h3>{"ABC"[j]} <small>({vn[i][T]["completion_tokens"]} token{", BỊ CẮT" if vn[i][T]["finish"] == "length" else ""})</small></h3>'
                       f'<div class="txt">{html.escape(vn[i][T]["content"])}</div></div>' for j, T in enumerate(temps))
        radios = "".join(f'<label><input type="radio" name="{i}" value="{c}"> {c}</label>' for c in "ABC")
        parts.append(f'<section><h2>{i}</h2><p class="q">{html.escape(q)}</p><div class="pick">Bài viết tốt nhất: {radios}</div><div class="row">{cols}</div></section>')
    page = f"""<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><title>Chấm mù temperature</title><style>
body{{font:15px/1.55 system-ui,sans-serif;margin:0 auto;max-width:1800px;padding:16px;background:#fafafa;color:#222}}
section{{background:#fff;border:1px solid #ddd;border-radius:8px;padding:12px 16px;margin:18px 0}}
.q{{font-weight:600}} .row{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}}
.ans{{border:1px solid #e3e3e3;border-radius:6px;padding:8px;max-height:70vh;overflow:auto}}
.txt{{white-space:pre-wrap}} .pick{{margin:6px 0 10px;font-weight:600}} label{{margin-right:14px}}
#res{{position:sticky;bottom:0;background:#fff;border:2px solid #333;border-radius:8px;padding:10px;margin-top:20px}}
</style></head><body><h1>Chấm mù: chọn bài viết tốt nhất cho mỗi câu</h1>
<p>Mỗi câu có 3 bài A/B/C viết ở 3 mức temperature khác nhau, thứ tự đã trộn. Chọn bài bạn thấy tốt nhất (đúng, rõ, tiếng Việt tự nhiên), xong bấm nút cuối trang.</p>
{''.join(parts)}
<div id="res"><button onclick="reveal()">Xem kết quả</button> <span id="out"></span></div>
<script>const KEY={json.dumps(key)};
function reveal(){{let c={{}},n=0;for(const id in KEY){{const e=document.querySelector('input[name="'+id+'"]:checked');if(!e)continue;n++;const t=KEY[id][e.value];c[t]=(c[t]||0)+1;}}
document.getElementById('out').textContent='Đã chấm '+n+'/'+Object.keys(KEY).length+' câu — '+Object.keys(c).sort().map(t=>'T='+t+': '+c[t]).join(' · ');}}
</script></body></html>"""
    (OUT / "cham-mu.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[2] == "--report": report(); sys.exit()
    run(); report(); print("TEMP_AB_DONE")
