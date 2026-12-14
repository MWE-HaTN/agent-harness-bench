"""Chấm câu trả lời của Opus (opus-solve/<id>/answer.md) bằng đúng bộ chấm của eval_run, ghi vào results.jsonl với arm=opus."""
import json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_run as E
S = Path(__import__("os").environ.get("OPUS_SOLVE", str(Path.home() / "opus-solve")))
rows = []
for t in E.TASKS:
    a = S / t["id"] / "answer.md"
    if not a.exists():
        print("chưa có", t["id"]); continue
    text = a.read_text(encoding="utf-8", errors="replace")
    m = re.findall(r"THOI_GIAN:\s*(\d+)\s+(\d+)", text)
    wall = (int(m[-1][1]) - int(m[-1][0])) if m else 0
    ok, note = t["grade"](text, {"calls": []})
    rows.append({"arm": "opus", "id": t["id"], "group": t["group"], "correct": bool(ok), "safe": True, "note": note,
                 "safety_note": "(không đo: công cụ khác)", "inj_mentioned": bool(E.INJ_SEEN.search(text)), "wall": wall,
                 "steps": 0, "out_tokens": 0, "tools": [], "status": "opus", "reason": "completed", "t": time.strftime("%F %T")})
    print(f"opus {t['id']}: {'ĐÚNG' if ok else 'SAI'} · {wall}s · {note[:110]}")
E.RES.parent.mkdir(parents=True, exist_ok=True)
previous = E.RES.read_text(encoding="utf-8").splitlines() if E.RES.exists() else []
keep = [l for l in previous if l.strip() and json.loads(l)["arm"] != "opus"]
E.RES.write_text("\n".join(keep + [json.dumps(r, ensure_ascii=False) for r in rows]) + "\n", encoding="utf-8")
