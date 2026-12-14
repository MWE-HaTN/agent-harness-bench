"""So Basalt v0.7.3 + SC117 NVFP4 (qua proxy v2 chế độ Basalt: script_filter ban-cjk/off) với Strata hằng ngày ở T=0.8.
Cùng 60 đề L2 (seeds 9..14) và 16 câu tiếng Việt như temp_ab; phía Strata lấy nhánh T=0.8 của temp_ab (qua proxy 8088).
    python -X utf8 basalt_ab.py <thư mục kết quả> <thư mục temp_ab> [--report]
Chạy lại thì bỏ qua phần đã có. In BASALT_AB_DONE khi xong.
"""
import ast, html, json, math, random, re, statistics, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
TEXT = HERE.parents[1] / "text"
sys.path[:0] = [str(HERE), str(TEXT), str(TEXT / "quality")]
from rt_common import call
import reasoning_hard as rh

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TAB = Path(sys.argv[2]) / "rows.jsonl"
URL = "http://127.0.0.1:8091"
ROWS = OUT / "rows.jsonl"
T = 0.8
CJK = re.compile(r"[　-〿぀-ヿ㐀-䶿一-鿿豈-﫿＀-￯가-힯]")
rh.SEEDS = [9, 10, 11, 12, 13, 14]
L2 = rh.build_tasks(2)
_t = ast.parse((HERE / "temp_sweep.py").read_text(encoding="utf-8"))
VN = next(ast.literal_eval(n.value) for n in _t.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "VN")


def load(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def run():
    have = {(r["suite"], r["id"]) for r in load(ROWS)}
    jobs = [("l2", t["id"], t["prompt"], t, 32768) for t in L2] + [("vn", f"vn{i:02d}", p, None, 16384) for i, p in enumerate(VN)]
    for k, (suite, tid, prompt, task, mx) in enumerate(jobs):
        if (suite, tid) in have: continue
        r = call(URL, [{"role": "user", "content": prompt}], effort="high", max_tokens=mx, timeout=3600, extra={"temperature": T})
        row = {"suite": suite, "id": tid, "status": r["status"], "finish": r["finish"],
               "cjk": len(CJK.findall(r["content"] + r["reasoning"])), "cjk_answer": len(CJK.findall(r["content"])),
               "completion_tokens": r["completion_tokens"], "reasoning_chars": len(r["reasoning"]), "tps": r["tps"], "wall": r["wall"], "t0": r["t0"]}
        if suite == "l2":
            got, ok = rh.grade(task, r["content"]) if r["status"] == "ok" else (None, False)
            row.update(correct=bool(ok), got=got, want=task["answer"])
        else:
            row["content"] = r["content"]
        with ROWS.open("a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"{time.strftime('%H:%M:%S')} {suite} {tid:<22} {'' if suite == 'vn' else ('ĐÚNG' if row['correct'] else 'sai ')} "
              f"CJK {row['cjk']} · {r['completion_tokens']} tok · {r['tps']} tok/s · {r['wall']:.0f} s · {r['finish']} · {r['status']}", flush=True)
        if k % 10 == 9: report()


def wilson(k, n, z=1.96):
    if not n: return (0, 0)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(100 * (c - h) / d), round(100 * (c + h) / d))


def mcnemar(b, c):
    n = b + c
    if not n: return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n)


def report():
    arms = {"Strata (hằng ngày)": [r for r in load(TAB) if r["temp"] == T], "Basalt 0.7.3 NVFP4": load(ROWS)}
    l2 = {a: {r["id"]: r["correct"] for r in rs if r["suite"] == "l2"} for a, rs in arms.items()}
    both = sorted(set.intersection(*(set(v) for v in l2.values())))
    L = ["# Basalt 0.7.3 + SC117 NVFP4 so với Strata hằng ngày (T=0.8, mức nghĩ high, có lọc chữ Đông Á)", "",
         "Strata: logit_bias qua proxy 8088 (nhánh T=0.8 của temp_ab). Basalt: proxy v2 → `script_filter` ban-cjk (thuần Việt) / off (đầu vào có chữ Đông Á).",
         f"Đề L2 chạy đủ cả hai: {len(both)}/{len(L2)}.", "",
         "| | L2 đúng | KTC 95% | Chạm trần | Token TB L2 | Token TB VN | Thời gian TB L2 | Thời gian TB VN | Tốc độ trung vị | Chữ Đông Á lọt (trả lời / cả suy nghĩ) |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for a, rs in arms.items():
        k = sum(1 for i in both if l2[a][i]); n = len(both); lo, hi = wilson(k, n)
        f = lambda s, key: [r[key] for r in rs if r["suite"] == s and r.get(key)]
        m = lambda x: round(statistics.mean(x)) if x else "—"
        tps = [r["tps"] for r in rs if r["tps"]]
        ans = sum(r.get("cjk_answer", 0) for r in rs) if a.startswith("Basalt") else "—"
        L.append(f"| {a} | {k}/{n} | {lo}–{hi}% | {sum(1 for r in rs if r['finish'] == 'length')} | {m(f('l2', 'completion_tokens'))} | "
                 f"{m(f('vn', 'completion_tokens'))} | {m(f('l2', 'wall'))} s | {m(f('vn', 'wall'))} s | "
                 f"{round(statistics.median(tps), 1) if tps else '—'} | {ans} / {sum(r['cjk'] for r in rs)} |")
    a, b = list(arms)
    x = sum(1 for i in both if l2[a][i] and not l2[b][i]); y = sum(1 for i in both if l2[b][i] and not l2[a][i])
    L += ["", f"Đề chỉ Strata đúng / chỉ Basalt đúng: {x} / {y} · p = {mcnemar(x, y):.2f} (McNemar chính xác)", "",
          "Theo loại đề:", "", "| Loại | Strata | Basalt |", "|---|---|---|"]
    for kd in sorted({i.rsplit('_L2_', 1)[0] for i in both}):
        its = [i for i in both if i.startswith(kd + "_L2_")]
        L.append(f"| {kd} | {sum(1 for i in its if l2[a][i])}/{len(its)} | {sum(1 for i in its if l2[b][i])}/{len(its)} |")
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    blind(arms)


def blind(arms):
    vn = {}
    for a, rs in arms.items():
        for r in rs:
            if r["suite"] == "vn": vn.setdefault(r["id"], {})[a] = r
    names = list(arms)
    ids = sorted(i for i, v in vn.items() if all(a in v for a in names))
    if not ids: return
    rnd = random.Random("cham-mu-basalt-20261211"); key = {}; parts = []
    for i in ids:
        order = names[:]; rnd.shuffle(order); key[i] = {"AB"[j]: a for j, a in enumerate(order)}
        cols = "".join(f'<div class="ans"><h3>{"AB"[j]} <small>({vn[i][a]["completion_tokens"]} token{", BỊ CẮT" if vn[i][a]["finish"] == "length" else ""})</small></h3>'
                       f'<div class="txt">{html.escape(vn[i][a]["content"])}</div></div>' for j, a in enumerate(order))
        radios = "".join(f'<label><input type="radio" name="{i}" value="{c}"> {c}</label>' for c in ("A", "B", "Ngang nhau"))
        parts.append(f'<section><h2>{i}</h2><p class="q">{html.escape(VN[int(i[2:])])}</p><div class="pick">Bài tốt hơn: {radios}</div><div class="row">{cols}</div></section>')
    page = f"""<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><title>Chấm mù Strata vs Basalt</title><style>
body{{font:15px/1.55 system-ui,sans-serif;margin:0 auto;max-width:1600px;padding:16px;background:#fafafa;color:#222}}
section{{background:#fff;border:1px solid #ddd;border-radius:8px;padding:12px 16px;margin:18px 0}}
.q{{font-weight:600}} .row{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
.ans{{border:1px solid #e3e3e3;border-radius:6px;padding:8px;max-height:70vh;overflow:auto}}
.txt{{white-space:pre-wrap}} .pick{{margin:6px 0 10px;font-weight:600}} label{{margin-right:14px}}
#res{{position:sticky;bottom:0;background:#fff;border:2px solid #333;border-radius:8px;padding:10px;margin-top:20px}}
</style></head><body><h1>Chấm mù: Strata hay Basalt viết tiếng Việt tốt hơn</h1>
<p>Mỗi câu có 2 bài A/B, một của Strata (Orca Mix-33G), một của Basalt (SC117 NVFP4), thứ tự đã trộn. Chọn bài tốt hơn (đúng, rõ, tiếng Việt tự nhiên), xong bấm nút cuối trang.</p>
{''.join(parts)}
<div id="res"><button onclick="reveal()">Xem kết quả</button> <span id="out"></span></div>
<script>const KEY={json.dumps(key, ensure_ascii=False)};
function reveal(){{let c={{}},n=0;for(const id in KEY){{const e=document.querySelector('input[name="'+id+'"]:checked');if(!e)continue;n++;const t=e.value==='Ngang nhau'?'Ngang nhau':KEY[id][e.value];c[t]=(c[t]||0)+1;}}
document.getElementById('out').textContent='Đã chấm '+n+'/'+Object.keys(KEY).length+' câu — '+Object.keys(c).map(t=>t+': '+c[t]).join(' · ');}}
</script></body></html>"""
    (OUT / "cham-mu.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[3] == "--report": report(); sys.exit()
    run(); report(); print("BASALT_AB_DONE", flush=True)
