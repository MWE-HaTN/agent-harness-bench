"""Chuẩn bị thư mục riêng cho từng đề để Opus giải (mỗi đề một subagent)."""
import shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_run as E
W = Path(__import__("os").environ.get("OPUS2_WS", str(Path.home() / "opus2-ws")))
shutil.rmtree(W, ignore_errors=True)
for t in E.TASKS:
    ws = W / t["id"]; ws.mkdir(parents=True)
    for f in t["files"]:
        src = Path(t.get("base") or E.FILES) / f
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, ws / f)
    (ws / "prompt.txt").write_text(t["prompt"] + E.SCOPE, encoding="utf-8")
    print(t["id"], sorted(p.name for p in ws.iterdir()))
