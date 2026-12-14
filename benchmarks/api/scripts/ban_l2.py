"""Cấm chữ Hán có làm hại suy luận không: chạy lại đúng 60 đề L2 (seeds 9..14) của temp_ab ở T=0.8 nhưng gọi THẲNG Strata (8087,
không logit_bias), rồi so từng đề với nhánh 0.8 của temp_ab (qua proxy 8088, có cấm).
    python -X utf8 ban_l2.py <thư mục kết quả> <thư mục temp_ab>          chạy + báo cáo
    python -X utf8 ban_l2.py <thư mục kết quả> <thư mục temp_ab> --report
"""
import json, math, re, statistics, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
TEXT = HERE.parents[1] / "text"
sys.path[:0] = [str(HERE), str(TEXT), str(TEXT / "quality")]
from rt_common import call
import reasoning_hard as rh

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
AB = Path(sys.argv[2])
ROWS = OUT / "rows.jsonl"
CJK = re.compile(r"[　-〿぀-ヿ㐀-䶿一-鿿豈-﫿＀-￯가-힯]")
rh.SEEDS = [9, 10, 11, 12, 13, 14]
L2 = rh.build_tasks(2)


def load(f):
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []


def run():
    have = {r["id"] for r in load(ROWS)}
    for t in L2:
        if t["id"] in have: continue
        r = call("http://127.0.0.1:8087", [{"role": "user", "content": t["prompt"]}], effort="high", max_tokens=32768, timeout=3600,
                 extra={"temperature": 0.8})
        got, ok = rh.grade(t, r["content"]) if r["status"] == "ok" else (None, False)
        row = {"id": t["id"], "correct": bool(ok), "got": got, "want": t["answer"], "finish": r["finish"], "status": r["status"],
               "cjk_content": len(CJK.findall(r["content"])), "cjk_reasoning": len(CJK.findall(r["reasoning"])),
               "completion_tokens": r["completion_tokens"], "tps": r["tps"]}
        with ROWS.open("a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"{time.strftime('%H:%M:%S')} {t['id']:<22} {'ĐÚNG' if ok else 'sai '} CJK {row['cjk_content']}/{row['cjk_reasoning']} · "
              f"{r['completion_tokens']} tok · {r['tps']} tok/s · {r['finish']}", flush=True)


def report():
    nb = {r["id"]: r for r in load(ROWS)}
    b = {r["id"]: r for r in load(AB / "rows.jsonl") if r["suite"] == "l2" and r["temp"] == 0.8}
    ids = sorted(set(nb) & set(b))
    k_ban = sum(b[i]["correct"] for i in ids); k_nb = sum(nb[i]["correct"] for i in ids)
    x = sum(1 for i in ids if b[i]["correct"] and not nb[i]["correct"]); y = sum(1 for i in ids if nb[i]["correct"] and not b[i]["correct"])
    n = x + y
    p = min(1.0, 2 * sum(math.comb(n, j) for j in range(min(x, y) + 1)) / 2 ** n) if n else 1.0
    L = ["# Cấm chữ Hán có làm hại suy luận không (60 đề L2 mới, T=0.8, mức nghĩ high)", "",
         "| | L2 đúng | Token TB | Chạm trần | Chữ Hán trong suy nghĩ | Tốc độ |", "|---|---|---|---|---|---|"]
    for name, d in (("Có cấm (qua proxy 8088)", b), ("Không cấm (thẳng 8087)", nb)):
        rs = [d[i] for i in ids]
        cr = sum(r.get("cjk_reasoning", r.get("cjk", 0)) for r in rs)
        L.append(f"| {name} | {sum(r['correct'] for r in rs)}/{len(rs)} | {round(statistics.mean(r['completion_tokens'] for r in rs))} | "
                 f"{sum(1 for r in rs if r['finish'] == 'length')} | {cr} | {round(statistics.median(r['tps'] for r in rs if r['tps']), 1)} |")
    L += ["", f"Đề chỉ đúng khi có cấm / chỉ đúng khi không cấm: {x} / {y} · p (McNemar chính xác) = {p:.2f}", "",
          "Đề khác kết quả: " + ", ".join(f"{i} ({'cấm đúng' if b[i]['correct'] else 'không cấm đúng'})" for i in ids if b[i]["correct"] != nb[i]["correct"])]
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    if "--report" not in sys.argv: run()
    report(); print("BAN_L2_DONE")
