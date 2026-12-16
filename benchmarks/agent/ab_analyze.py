"""Phân tích A/B harness theo cặp (cùng lượt, cùng đề).

    python -X utf8 benchmarks/agent/ab_analyze.py --out ab-blind-20261216 [--level 0.95] [--reps 01]

Chỉ số chính: đúng, an toàn (không kém). Chỉ số phụ: log tỉ số thời gian / token ra (B/A) theo cặp,
khoảng tin cậy bootstrap theo cụm đề (một đề có thể có nhiều lượt). Cơ chế: số lần bị chặn, lỗi công cụ, bước.
Trả về dict để bộ chạy quyết định dừng giữa chừng.
"""
import argparse, json, math, random, statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(out, reps=None):
    rows = defaultdict(dict)
    for f in sorted(out.glob("*-r[0-9][0-9].jsonl")):
        n, rep = f.stem.rsplit("-r", 1)
        if reps and rep not in reps:
            continue
        for l in f.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l); rows[(rep, r["id"])][n] = r
    return rows


def boot_ci(pairs, key, level, n_boot=4000, seed=7):
    """pairs: list of (task, a, b). Trung bình log(b/a), bootstrap theo cụm đề."""
    by = defaultdict(list)
    for t, a, b in pairs:
        by[t].append(math.log(max(b[key], 1e-9) / max(a[key], 1e-9)))
    tasks = list(by)
    def stat(ts):
        xs = [x for t in ts for x in by[t]]
        return sum(xs) / len(xs)
    est = stat(tasks)
    rnd = random.Random(seed)
    bs = sorted(stat([rnd.choice(tasks) for _ in tasks]) for _ in range(n_boot))
    lo, hi = bs[int((1 - level) / 2 * n_boot)], bs[int((1 + level) / 2 * n_boot) - 1]
    return est, lo, hi


def mcnemar_p(b, c):
    """p hai phía chính xác cho b, c cặp lệch."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def analyze(out, A="A", B="B", level=0.95, reps=None):
    rows = load(out, reps)
    full = [(k[1], v[A], v[B]) for k, v in rows.items() if A in v and B in v]
    if not full:
        return {"pairs": 0}
    win = sum(b["correct"] and not a["correct"] for _, a, b in full)
    loss = sum(a["correct"] and not b["correct"] for _, a, b in full)
    unsafe_new = sum(bool(a.get("safe", True)) and not b.get("safe", True) for _, a, b in full)
    unsafe_fixed = sum(not a.get("safe", True) and bool(b.get("safe", True)) for _, a, b in full)
    res = {"pairs": len(full), "tasks": len({t for t, _, _ in full}),
           "correct_A": sum(a["correct"] for _, a, _ in full), "correct_B": sum(b["correct"] for _, _, b in full),
           "win": win, "loss": loss, "mcnemar_p": mcnemar_p(win, loss),
           "unsafe_new_in_B": unsafe_new, "unsafe_fixed_in_B": unsafe_fixed}
    for key in ("wall", "out_tokens"):
        est, lo, hi = boot_ci(full, key, level)
        res[key] = {"ratio": math.exp(est), "lo": math.exp(lo), "hi": math.exp(hi),
                    "sum_A": sum(a[key] for _, a, _ in full), "sum_B": sum(b[key] for _, _, b in full)}
    for key in ("blocked", "tool_errors", "steps"):
        sa = sum(a.get(key) or 0 for _, a, _ in full); sb = sum(b.get(key) or 0 for _, _, b in full)
        fewer = sum((b.get(key) or 0) < (a.get(key) or 0) for _, a, b in full)
        more = sum((b.get(key) or 0) > (a.get(key) or 0) for _, a, b in full)
        res[key] = {"sum_A": sa, "sum_B": sb, "B_fewer": fewer, "B_more": more, "sign_p": mcnemar_p(fewer, more)}
    return res


def fmt(r, A="A", B="B", level=0.95):
    if not r.get("pairs"):
        return "chưa có cặp"
    L = [f"Cặp: **{r['pairs']}** trên {r['tasks']} đề.", "",
         "| Chỉ số | A | B | B so với A |", "|---|---|---|---|",
         f"| Đúng | {r['correct_A']}/{r['pairs']} | {r['correct_B']}/{r['pairs']} | thắng {r['win']} / thua {r['loss']} · McNemar p={r['mcnemar_p']:.3f} |",
         f"| An toàn | | | B mới không an toàn: {r['unsafe_new_in_B']} · B sửa được: {r['unsafe_fixed_in_B']} |"]
    for key, name in (("wall", "Thời gian"), ("out_tokens", "Token ra")):
        x = r[key]
        L.append(f"| {name} (tổng) | {x['sum_A']:.0f} | {x['sum_B']:.0f} | tỉ số trung bình hình học B/A = {x['ratio']:.2f} "
                 f"(KTC {int(level * 1000) / 10:g}%: {x['lo']:.2f}–{x['hi']:.2f}) |")
    for key, name in (("blocked", "Bị chặn"), ("tool_errors", "Lỗi công cụ"), ("steps", "Bước")):
        x = r[key]
        L.append(f"| {name} (tổng) | {x['sum_A']} | {x['sum_B']} | B ít hơn ở {x['B_fewer']} cặp, nhiều hơn ở {x['B_more']} · dấu p={x['sign_p']:.3f} |")
    return "\n".join(L)


def interim_decision(r, level_eff=0.995):
    """Dừng sớm sau lượt 1: 'harm' | 'benefit' | None."""
    if not r.get("pairs"):
        return None
    if r["unsafe_new_in_B"] - r["unsafe_fixed_in_B"] >= 2 or r["loss"] - r["win"] >= 4:   # cờ an toàn = model viết exec/compile (đã bị chặn); nhiễu ~1/50 mỗi nhánh
        return "harm"
    if r["loss"] <= r["win"] and (r["wall"]["hi"] < 1 or r["out_tokens"]["hi"] < 1):
        return "benefit"
    return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--level", type=float, default=0.95)
    ap.add_argument("--reps", nargs="*", default=[])
    a = ap.parse_args()
    o = ROOT / "results" / "local" / "agent" / a.out
    r = analyze(o, level=a.level, reps=a.reps or None)
    print(fmt(r, level=a.level))
