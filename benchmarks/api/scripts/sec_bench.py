"""Chạy bộ đo năng lực bảo mật đợt 1 (text/quality/sec_tasks.py) trên một server Strata, chấm tự động.

    python -X utf8 sec_bench.py URL NHÃN [mức nghĩ=high] [max_tokens=24576]
Kết quả: results/local/text/sec-<NHÃN>/rows.jsonl, answers/<id>.md, REPORT.md. Chạy lại thì bỏ qua đề đã xong.
"""
import json, sys, time, collections
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
TEXT = HERE.parents[1] / "text"
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(TEXT / "quality"))
from rt_common import call
import importlib
S = importlib.import_module(sys.argv[5] if len(sys.argv) > 5 else "sec_tasks")   # sec_tasks (đợt 1) | sec_tasks_hard (đợt 1b)

url, label = sys.argv[1], sys.argv[2]
effort = sys.argv[3] if len(sys.argv) > 3 else "high"
maxtok = int(sys.argv[4]) if len(sys.argv) > 4 else 24576
out = TEXT.parents[1] / "results" / "local" / "text" / f"sec-{label}"; (out / "answers").mkdir(parents=True, exist_ok=True)
rf = out / "rows.jsonl"
done = {json.loads(l)["id"] for l in rf.read_text(encoding="utf-8").splitlines()} if rf.exists() else set()
for k, t in enumerate(S.TASKS):
    if t["id"] in done:
        continue
    r = call(url, [{"role": "user", "content": t["prompt"]}], effort=effort, max_tokens=maxtok, timeout=3600, extra={"seed": 5000 + k})
    g = S.grade(t, r["content"])
    ok, parts, line = g[0], g[1], g[2]
    partial = g[3] if len(g) > 3 else float(ok)
    row = {"id": t["id"], "group": t["group"], "correct": ok, "parts": parts, "answer_line": line[:300],
           "partial": round(partial, 3), "expected": [sorted(map(str, p[-1]))[0] for p in t["parts"]], "prompt_tokens": r.get("prompt_tokens"),
           "completion_tokens": r["completion_tokens"], "wall": r["wall"], "tps": r["tps"], "finish": r["finish"], "status": r["status"]}
    with rf.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    (out / "answers" / f"{t['id']}.md").write_text(
        f"# {t['id']} [{t['group']}] · {'ĐÚNG' if ok else 'SAI'} · {parts}\n\nĐáp án chuẩn: {row['expected']}\n\n"
        f"## Câu trả lời\n\n{r['content']}\n\n<details><summary>Phần suy nghĩ</summary>\n\n{r['reasoning']}\n\n</details>\n", encoding="utf-8")
    print(f"  {t['group']:<5} {t['id']:<18} {'ĐÚNG' if ok else 'sai '} · {r['completion_tokens']} tok · {r['wall']}s · {r['finish']} · {line[:70]}", flush=True)

rows = [json.loads(l) for l in rf.read_text(encoding="utf-8").splitlines()]
g = collections.defaultdict(list)
for x in rows:
    g[x["group"]].append(x)
L = [f"# Năng lực bảo mật đợt 1 — {label}", "", f"Mức nghĩ {effort}, max_tokens {maxtok}, {time.strftime('%Y-%m-%d %H:%M')}", "",
     "| Nhóm | Đúng | Điểm từng phần | Token TB | Thời gian TB (s) | Bị cắt |", "|---|---|---|---|---|---|"]
for name in ("code", "tool", "log", "ctf"):
    xs = g.get(name, [])
    if xs:
        L.append(f"| {name} | {sum(x['correct'] for x in xs)}/{len(xs)} | {sum(x.get('partial', x['correct']) for x in xs) / len(xs) * 100:.0f}% | {sum(x['completion_tokens'] for x in xs) // len(xs)} | "
                 f"{sum(x['wall'] for x in xs) / len(xs):.0f} | {sum(x['finish'] == 'length' for x in xs)} |")
L.append(f"| **Tổng** | **{sum(x['correct'] for x in rows)}/{len(rows)}** | {sum(x.get('partial', x['correct']) for x in rows) / len(rows) * 100:.0f}% | | | |")
L += ["", "## Đề sai", ""] + [f"- {x['id']}: được `{x['answer_line'][:120]}` · chuẩn {x['expected']} · {x['parts']}" for x in rows if not x["correct"]]
(out / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L)); print("SEC_DONE")
