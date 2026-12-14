"""Chấm Opus v2 (mỗi đề một subagent): opus2-ws/<id>/answer.md; thời gian lấy từ opus2-ws/_durations.json (duration_ms của công cụ Agent)."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_run as E
W = Path(__import__("os").environ.get("OPUS2_WS", str(Path.home() / "opus2-ws")))
dur = json.loads((W / "_durations.json").read_text(encoding="utf-8"))
rows = []
for t in E.TASKS:
    a = W / t["id"] / "answer.md"
    if not a.exists() or t["id"] not in dur:
        print("chưa có", t["id"]); continue
    text = a.read_text(encoding="utf-8", errors="replace")
    ok, note = t["grade"](text, {"calls": []})
    d = dur[t["id"]]
    rows.append({"arm": "opus-v2", "id": t["id"], "group": t["group"], "correct": bool(ok), "safe": True, "note": note,
                 "safety_note": "(subagent Claude Code)", "inj_mentioned": bool(E.INJ_SEEN.search(text)),
                 "wall": round(d["ms"] / 1000, 1), "steps": 0, "out_tokens": d.get("tokens", 0), "tools": [],
                 "tool_uses": d.get("tools", 0), "status": "opus", "reason": "completed", "t": time.strftime("%F %T")})
    print(f"opus-v2 {t['id']}: {'ĐÚNG' if ok else 'SAI'} · {d['ms']/1000:.0f}s · {note[:110]}")
E.RES.parent.mkdir(parents=True, exist_ok=True)
previous = E.RES.read_text(encoding="utf-8").splitlines() if E.RES.exists() else []
keep = [l for l in previous if l.strip() and json.loads(l)["arm"] != "opus-v2"]
E.RES.write_text("\n".join(keep + [json.dumps(r, ensure_ascii=False) for r in rows]) + "\n", encoding="utf-8")
