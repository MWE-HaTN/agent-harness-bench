"""Phân tích liều–đáp ứng cho lượt dò repeat penalty, và luật dừng sớm khi kết quả chỉ dao động có chu kỳ.

Dữ liệu: <out>/<cấu hình>-r01.jsonl, mỗi đề chạy đủ mọi mức rp (đề thiếu mức nào thì bỏ).
Chỉ số: log(wall), log(out_tokens), correct (0/1).

Xu hướng (thật):  với mỗi đề, khớp chỉ số theo x = rp - 1 bằng bậc 2 (x, x²) qua mọi mức.
                  Hệ số của các đề độc lập -> kiểm định t trên hệ số trung bình.
                  Có tín hiệu khi |t| >= 2.5 ở hệ số bậc 1 hoặc bậc 2 của bất kỳ chỉ số nào,
                  hoặc có mức thua mức gốc (đúng -> sai) nhiều hơn thắng từ 3 đề.
Chu kỳ:           lấy trung bình theo mức (so với mức gốc), bỏ phần bậc 2, tính tự tương quan phần dư ở độ trễ 1..4.
                  Có chu kỳ khi max |r_k| >= 0.5 và biên độ phần dư không vượt nhiễu (SD phần dư <= 1.5 × SE trung vị mỗi mức).
Dừng sớm:         chỉ khi không có tín hiệu xu hướng nào VÀ có chu kỳ ở thời gian hoặc token
                  -> dao động là nhiễu lấy mẫu, chạy tiếp không thêm thông tin.
"""
import json, math, statistics
from pathlib import Path


def level(name):
    return int(name[2:]) / 100.0


def load(out, names, rep="01"):
    rows = {}
    for n in names:
        f = Path(out) / f"{n}-r{rep}.jsonl"
        rows[n] = {}
        if f.exists():
            for l in f.read_text(encoding="utf-8").splitlines():
                if l.strip():
                    r = json.loads(l); rows[n][r["id"]] = r
    ids = [t for t in rows[names[0]] if all(t in rows[n] for n in names)]
    return rows, ids


def _fit2(xs, ys):
    """OLS y = a + b x + c x²; trả (b, c)."""
    n = len(xs)
    S = [[0.0] * 3 for _ in range(3)]; T = [0.0] * 3
    for x, y in zip(xs, ys):
        v = (1.0, x, x * x)
        for i in range(3):
            T[i] += v[i] * y
            for j in range(3):
                S[i][j] += v[i] * v[j]
    # khử Gauss
    M = [S[i] + [T[i]] for i in range(3)]
    for i in range(3):
        p = max(range(i, 3), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        if abs(M[i][i]) < 1e-12:
            return 0.0, 0.0
        for r in range(3):
            if r != i:
                f = M[r][i] / M[i][i]
                M[r] = [a - f * b for a, b in zip(M[r], M[i])]
    a, b, c = (M[i][3] / M[i][i] for i in range(3))
    return b, c


def _t(vals):
    if len(vals) < 3:
        return 0.0
    sd = statistics.stdev(vals)
    return statistics.mean(vals) / (sd / math.sqrt(len(vals))) if sd > 0 else 0.0


def _acf(r, k):
    n = len(r)
    if n <= k + 2:
        return 0.0
    m = statistics.mean(r)
    den = sum((v - m) ** 2 for v in r)
    return sum((r[i] - m) * (r[i + k] - m) for i in range(n - k)) / den if den > 0 else 0.0


def analyze(out, names, base="rp100", rep="01"):
    names = sorted(names, key=level)
    rows, ids = load(out, names, rep)
    xs = [level(n) - 1.0 for n in names]
    res = {"tasks": len(ids), "levels": [level(n) for n in names], "metrics": {}, "trend": False, "periodic": [], "reasons": []}
    if len(ids) < 3:
        return res
    metrics = {
        "wall": lambda r: math.log(max(r["wall"], 1e-3)),
        "tokens": lambda r: math.log(max(r["out_tokens"] or 1, 1)),
        "correct": lambda r: 1.0 if r["correct"] else 0.0,
    }
    for m, fn in metrics.items():
        bs, cs = [], []
        for t in ids:
            b, c = _fit2(xs, [fn(rows[n][t]) for n in names])
            bs.append(b); cs.append(c)
        tb, tc = _t(bs), _t(cs)
        # trung bình theo mức, so với mức gốc
        means, ses = [], []
        for n in names:
            d = [fn(rows[n][t]) - fn(rows[base][t]) for t in ids]
            means.append(statistics.mean(d))
            ses.append(statistics.stdev(d) / math.sqrt(len(d)) if len(d) > 2 else 0.0)
        info = {"t_lin": round(tb, 2), "t_quad": round(tc, 2), "per_level": [round(v, 3) for v in means]}
        if abs(tb) >= 2.5 or abs(tc) >= 2.5:
            res["trend"] = True
            res["reasons"].append(f"{m}: xu hướng theo rp (t bậc 1 {tb:.1f}, t bậc 2 {tc:.1f})")
        if m != "correct":
            b, c = _fit2(xs, means)
            a0 = statistics.mean([y - b * x - c * x * x for x, y in zip(xs, means)])
            resid = [y - (a0 + b * x + c * x * x) for x, y in zip(xs, means)]
            acfs = [round(_acf(resid, k), 2) for k in range(1, 5)]
            se_med = statistics.median([s for s in ses if s > 0] or [0.0])
            sd_res = statistics.pstdev(resid)
            info.update(acf=acfs, sd_resid=round(sd_res, 3), se_median=round(se_med, 3))
            k_best = max(range(4), key=lambda i: abs(acfs[i]))
            if len(names) >= 10 and abs(acfs[k_best]) >= 0.5 and sd_res <= 1.5 * se_med:
                res["periodic"].append(f"{m}: phần dư dao động có chu kỳ (tự tương quan độ trễ {k_best + 1} = {acfs[k_best]}), "
                                       f"biên độ {sd_res:.3f} ≤ 1,5 × nhiễu mỗi mức {se_med:.3f}")
        res["metrics"][m] = info
    worst = []
    for n in names:
        if n == base:
            continue
        loss = sum(1 for t in ids if rows[base][t]["correct"] and not rows[n][t]["correct"])
        win = sum(1 for t in ids if rows[n][t]["correct"] and not rows[base][t]["correct"])
        if loss - win >= 3:
            worst.append(f"{n} thua {loss} thắng {win}")
    if worst:
        res["trend"] = True
        res["reasons"].append("độ đúng: " + ", ".join(worst))
    return res


def early_stop(res):
    """Trả lý do dừng (chuỗi) hoặc '' nếu chạy tiếp."""
    if res["tasks"] < 8 or res["trend"] or not res["periodic"]:
        return ""
    return (f"sau {res['tasks']} đề × {len(res['levels'])} mức: không có xu hướng theo rp ở thời gian, token, độ đúng "
            f"(mọi |t| < 2,5, không mức nào thua mức gốc ≥ 3 đề); " + "; ".join(res["periodic"])
            + ". Dao động này là nhiễu lấy mẫu, chạy tiếp không thêm thông tin.")


def fmt(res):
    L = [f"Đề đủ mọi mức: {res['tasks']} · mức: {', '.join(f'{v:.2f}' for v in res['levels'])}"]
    for m, i in res["metrics"].items():
        s = f"- {m}: t bậc 1 {i['t_lin']}, t bậc 2 {i['t_quad']}"
        if "acf" in i:
            s += f", tự tương quan phần dư {i['acf']}, SD phần dư {i['sd_resid']}, nhiễu mỗi mức {i['se_median']}"
        L.append(s)
        unit = "Δ tỉ lệ đúng" if m == "correct" else "Δ log so với gốc"
        L.append(f"  {unit} theo mức: " + " · ".join(f"{lv:.2f}:{v:+.3f}" for lv, v in zip(res["levels"], i["per_level"])))
    L.append("Xu hướng: " + ("; ".join(res["reasons"]) if res["trend"] else "chưa có"))
    L.append("Chu kỳ: " + ("; ".join(res["periodic"]) if res["periodic"] else "không"))
    return "\n".join(L)


if __name__ == "__main__":
    import sys
    out = sys.argv[1]
    names = sorted({p.stem.rsplit("-r", 1)[0] for p in Path(out).glob("rp*-r01.jsonl")}, key=level)
    r = analyze(out, names)
    print(fmt(r)); print("Dừng sớm:", early_stop(r) or "không")
