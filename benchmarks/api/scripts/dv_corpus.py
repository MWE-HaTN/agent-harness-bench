import sys, json, glob, os
sys.stdout.reconfigure(encoding="utf-8")
R = __import__("os").environ.get("DV_RESULTS", str(__import__("pathlib").Path(__file__).resolve().parents[3] / "results" / "published"))  # thư mục có câu trả lời của model (rows.jsonl)
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
HOLD = ("style-strata-mix33-", "hard-strata-mix33-daily-candidate-")
train, hold = [], []
def walk(o, acc):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("answer", "reasoning") and isinstance(v, str): acc.append(v)
            else: walk(v, acc)
    elif isinstance(o, list):
        for v in o: walk(v, acc)
for f in glob.glob(R + r"\**\raw\*.json", recursive=True):
    try: o = json.load(open(f, encoding="utf-8"))
    except Exception: continue
    acc = []; walk(o, acc)
    d = os.path.relpath(f, R)
    (hold if d.startswith(HOLD) else train).extend(acc)
for name, acc in (("train", train), ("hold", hold)):
    t = "\n\n".join(acc)
    open(os.path.join(out, name + ".txt"), "w", encoding="utf-8").write(t)
    print(name, len(acc), "texts", len(t) // 1000, "K chars")
