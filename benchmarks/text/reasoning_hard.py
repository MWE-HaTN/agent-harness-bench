"""
===============================================================================
 BỘ SUY LUẬN KHÓ  —  phân biệt các model/mức nén mà bộ 15 câu (đã chạm 100) không còn tách được
===============================================================================

 Mỗi bài được SINH BẰNG CODE từ một seed cố định, và đáp án cũng do code tính (mô phỏng, thử hết, thuật toán chuẩn),
 nên đáp án luôn đúng và chạy lại cho đúng cùng đề. 10 dạng x 2 seed = 20 bài, đáp án là một giá trị chấm khớp chính xác.

 Dùng chung API/chat với strata_benchmark.py, nên chạy được với cả Strata và llama-server:
      python reasoning_hard.py --label qwen4-mix33 --url http://127.0.0.1:8080
      python reasoning_hard.py --label qwen4-mix33-llama --temperature 1.0 --top-p 0.95 --top-k 20 --min-p 0
      python reasoning_hard.py --dry              # chỉ in đề và đáp án, không gọi model
      python reasoning_hard.py --level 2 --label ...   # bộ khó hơn (đề lớn, nhiều bước)
      python reasoning_hard.py --compare results\\hard-A results\\hard-B

 KẾT QUẢ: results\\hard-<engine>-<nhãn>-<ngày-giờ>\\REPORT.md, raw\\*.json (đủ câu trả lời và phần suy nghĩ)
===============================================================================
"""

import argparse
import datetime as dt
import heapq
import itertools
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "quality"))
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import strata_benchmark as sb  # noqa: E402

TAIL = "\n\nHãy suy luận cẩn thận từng bước. Dòng cuối cùng của câu trả lời phải có đúng dạng: `ĐÁP ÁN: <giá trị>`"


# ------------------------------------------------------------------ generators (đề + đáp án)

def code_trace(rng, lv=1):
    if lv == 1:
        A, B, K, M, N = rng.randint(2, 9), rng.randint(2, 9), rng.randint(3, 5), rng.randint(50, 97), rng.randint(18, 26)
        src = (f"def f(n):\n    a, b = {A}, {B}\n    s = 0\n    for i in range(1, n + 1):\n"
               f"        if i % {K} == 0:\n            a, b = b, (a + b) % {M}\n"
               f"        elif i % 2 == 0:\n            s += a * i\n        else:\n            s -= b\n"
               f"    return s + a - b\n")
    else:
        A, B, C, K, M, N = (rng.randint(2, 9), rng.randint(2, 9), rng.randint(1, 9), rng.randint(3, 6),
                            rng.randint(50, 97), rng.randint(25, 40))
        src = (f"def f(n):\n    a, b, c = {A}, {B}, {C}\n    s = 0\n    for i in range(1, n + 1):\n"
               f"        for j in range(i % 3 + 1):\n"
               f"            if (i + j) % {K} == 0:\n                a, b = b, (a * 2 + b + j) % {M}\n"
               f"            elif j == 1:\n                c = (c + a - b) % {M}\n                s += c\n"
               f"            else:\n                s -= a ^ j\n"
               f"        if i % 5 == 0:\n            s = s % 10007\n"
               f"    return s * 3 + a - b + c\n")
    env = {}
    exec(src, env)
    ans = env["f"](N)
    return f"Không chạy code, hãy tính giá trị trả về của f({N}):\n\n```python\n{src}```", str(ans)


def grid_paths(rng, lv=1):
    n, nb = (7, 9) if lv == 1 else (10, 20)
    while True:
        blocked = {(rng.randrange(n), rng.randrange(n)) for _ in range(nb)} - {(0, 0), (n - 1, n - 1)}
        dp = [[0] * n for _ in range(n)]
        for r in range(n):
            for c in range(n):
                if (r, c) in blocked:
                    continue
                dp[r][c] = 1 if (r, c) == (0, 0) else (dp[r - 1][c] if r else 0) + (dp[r][c - 1] if c else 0)
        if dp[-1][-1] > 0:
            break
    rows = "\n".join("".join("#" if (r, c) in blocked else "." for c in range(n)) for r in range(n))
    q = (f"Lưới {n}x{n} dưới đây, '#' là ô bị chặn, '.' là ô đi được. Đi từ ô trên cùng bên trái tới ô dưới cùng bên phải, "
         f"mỗi bước chỉ đi sang phải hoặc xuống dưới, không đi vào ô bị chặn. Có bao nhiêu đường đi khác nhau?\n\n```\n{rows}\n```")
    return q, str(dp[-1][-1])


def shortest_path(rng, lv=1):
    nodes, n_edges = ("ABCDEFGHI", 16) if lv == 1 else ("ABCDEFGHIJKLMN", 30)
    goal = nodes[-1]
    while True:
        edges = {}
        while len(edges) < n_edges:
            u, v = rng.sample(nodes, 2)
            edges[tuple(sorted((u, v)))] = rng.randint(1, 20)
        adj = {x: [] for x in nodes}
        for (u, v), w in edges.items():
            adj[u].append((v, w))
            adj[v].append((u, w))
        dist = {"A": 0}
        pq = [(0, "A")]
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist.get(u, 1e9):
                continue
            for v, w in adj[u]:
                if d + w < dist.get(v, 1e9):
                    dist[v] = d + w
                    heapq.heappush(pq, (d + w, v))
        if goal in dist and dist[goal] > max(edges.values()):
            break
    lst = "\n".join(f"- {u} — {v}: {w}" for (u, v), w in sorted(edges.items()))
    return (f"Đồ thị vô hướng có các cạnh với trọng số sau:\n{lst}\n\nĐộ dài đường đi ngắn nhất từ A tới {goal} là bao nhiêu?",
            str(dist[goal]))


def order_puzzle(rng, lv=1):
    names = ["An", "Bình", "Chi", "Dũng", "Hà", "Khoa"] + ([] if lv == 1 else ["Lan"])
    npos = len(names)
    truth = names[:]
    rng.shuffle(truth)

    def holds(c, perm):
        q = {p: i + 1 for i, p in enumerate(perm)}
        kind, x, y = c
        if kind == "at":
            return q[x] == y
        if kind == "notat":
            return q[x] != y
        if kind == "left":
            return q[x] < q[y]
        if kind == "adj":
            return abs(q[x] - q[y]) == 1
        return abs(q[x] - q[y]) > 1

    cons, perms = [], list(itertools.permutations(names))
    while len([p for p in perms if all(holds(c, p) for c in cons)]) > 1:
        kind = rng.choice(["left", "adj", "notadj", "notat", "left", "notat"])
        x, y = rng.sample(names, 2)
        if kind in ("at", "notat"):
            y = rng.randint(1, npos)
        c = (kind, x, y)
        if holds(c, truth) and c not in cons:
            cons.append(c)
    txt = {"left": "{x} đứng ở bên trái (vị trí nhỏ hơn) {y}.", "adj": "{x} đứng cạnh {y}.",
           "notadj": "{x} không đứng cạnh {y}.", "at": "{x} đứng ở vị trí {y}.", "notat": "{x} không đứng ở vị trí {y}."}
    k = rng.randint(1, npos)
    lines = "\n".join("- " + txt[c[0]].format(x=c[1], y=c[2]) for c in cons)
    word = "Sáu" if npos == 6 else "Bảy"
    return (f"{word} người {', '.join(names)} đứng thành một hàng, các vị trí đánh số 1 đến {npos} từ trái sang phải. Biết:\n{lines}\n\n"
            f"Ai đứng ở vị trí {k}? (chỉ ghi tên)", truth[k - 1])


def date_calc(rng, lv=1):
    if lv == 1:
        start = dt.date(2020, 1, 1) + dt.timedelta(days=rng.randint(0, 3650))
        n = rng.randint(800, 5000)
        end = start + dt.timedelta(days=n)
        return (f"Ngày {start.isoformat()} cộng thêm {n} ngày là ngày nào? Ghi theo dạng YYYY-MM-DD.", end.isoformat())
    start = dt.date(2000, 1, 1) + dt.timedelta(days=rng.randint(0, 14000))
    n, m = rng.randint(10000, 30000), rng.randint(100, 2000)
    end = start + dt.timedelta(days=n - m)
    return (f"Lấy ngày {start.isoformat()}, cộng thêm {n} ngày rồi trừ đi {m} ngày. Kết quả là ngày nào? Ghi theo dạng YYYY-MM-DD.",
            end.isoformat())


def _primes(lo, hi):
    sieve = bytearray([1]) * (hi + 1)
    sieve[0:2] = b"\x00\x00"
    for i in range(2, int(hi ** 0.5) + 1):
        if sieve[i]:
            sieve[i * i::i] = bytearray(len(sieve[i * i::i]))
    return [p for p in range(lo, hi + 1) if sieve[p]]


def modpow(rng, lv=1):
    if lv == 1:
        primes = [p for p in range(1009, 4000) if all(p % d for d in range(2, int(p ** 0.5) + 1))]
        m, a, b = rng.choice(primes), rng.randint(100, 999), rng.randint(1000, 9999)
    else:
        m, a, b = rng.choice(_primes(10007, 99991)), rng.randint(1000, 9999), rng.randint(100000, 999999)
    return f"Tính ({a}^{b}) mod {m}.", str(pow(a, b, m))


def warehouse(rng, lv=1):
    x, r, s, p, d = rng.randint(200, 400), rng.randint(30, 60), rng.randint(50, 90), rng.choice([5, 10, 20]), rng.randint(20, 30)
    if lv == 1:
        stock = x
        for day in range(1, d + 1):
            stock += r                             # nhận hàng mỗi sáng
            if (day - 1) % 7 < 5:                  # ngày 1 là thứ Hai: giao hàng thứ Hai-thứ Sáu
                stock -= min(s, stock)
            if day % 7 == 0:                       # cuối mỗi Chủ nhật: kiểm kê, hao hụt p% (làm tròn xuống)
                stock -= stock * p // 100
        q = (f"Một kho có {x} sản phẩm vào sáng ngày 1 (ngày 1 là thứ Hai). Mỗi sáng kho nhận thêm {r} sản phẩm. "
             f"Sau khi nhận, vào các ngày thứ Hai đến thứ Sáu kho giao đi {s} sản phẩm (nếu không đủ thì giao hết số đang có). "
             f"Cuối mỗi ngày Chủ nhật, kho kiểm kê và mất {p}% số đang có, phần trăm làm tròn xuống thành số nguyên sản phẩm bị mất. "
             f"Hỏi cuối ngày {d} kho còn bao nhiêu sản phẩm?")
        return q, str(stock)
    d, t, qty = rng.randint(40, 60), rng.randint(60, 150), rng.randint(120, 300)
    stock, arrive = x, {}
    for day in range(1, d + 1):
        stock += r + arrive.pop(day, 0)            # sáng: hàng thường ngày + đơn đặt thêm về hôm nay
        if (day - 1) % 7 < 5:
            stock -= min(s, stock)
        if day % 7 == 0:
            stock -= stock * p // 100
        if stock < t and not arrive:               # cuối ngày: đặt thêm nếu dưới ngưỡng và không có đơn đang chờ
            arrive[day + 2] = qty
    q = (f"Một kho có {x} sản phẩm vào sáng ngày 1 (ngày 1 là thứ Hai). Mỗi ngày diễn ra theo đúng thứ tự sau:\n"
         f"1. Sáng: kho nhận {r} sản phẩm, cộng thêm hàng của đơn đặt thêm nếu đơn đó về đúng sáng hôm nay.\n"
         f"2. Từ thứ Hai đến thứ Sáu: kho giao đi {s} sản phẩm (nếu không đủ thì giao hết số đang có).\n"
         f"3. Nếu là Chủ nhật: kho kiểm kê và mất {p}% số đang có, phần trăm làm tròn xuống thành số nguyên sản phẩm bị mất.\n"
         f"4. Cuối ngày: nếu số đang có nhỏ hơn {t} và không có đơn đặt thêm nào đang chờ về, kho đặt thêm {qty} sản phẩm; "
         f"đơn đặt cuối ngày D sẽ về vào sáng ngày D+2.\n\nHỏi cuối ngày {d} kho còn bao nhiêu sản phẩm?")
    return q, str(stock)


def bit_ops(rng, lv=1):
    bits, n_ops = (16, 10) if lv == 1 else (32, 20)
    mask = (1 << bits) - 1
    v = rng.randint(0, mask)
    ops, x = [], v
    kinds = ["xor", "rotl", "add", "mul"] if lv == 1 else ["xor", "rotl", "add", "mul", "rotr", "shr"]
    for _ in range(n_ops):
        kind = rng.choice(kinds)
        if kind == "xor":
            c = rng.randint(1, mask); x ^= c; ops.append(f"XOR với {c}")
        elif kind == "rotl":
            k = rng.randint(1, bits - 1); x = ((x << k) | (x >> (bits - k))) & mask; ops.append(f"xoay trái {k} bit (trong {bits} bit)")
        elif kind == "rotr":
            k = rng.randint(1, bits - 1); x = ((x >> k) | (x << (bits - k))) & mask; ops.append(f"xoay phải {k} bit (trong {bits} bit)")
        elif kind == "shr":
            k = rng.randint(1, 7); x >>= k; ops.append(f"dịch phải {k} bit (bỏ các bit bị đẩy ra)")
        elif kind == "add":
            c = rng.randint(1, mask); x = (x + c) & mask; ops.append(f"cộng {c} (mod {mask + 1})")
        else:
            c = rng.randint(3, 99); x = (x * c) & mask; ops.append(f"nhân {c} (mod {mask + 1})")
    lst = "\n".join(f"{i + 1}. {o}" for i, o in enumerate(ops))
    return (f"Bắt đầu với số nguyên không dấu {bits} bit x = {v}. Lần lượt áp dụng:\n{lst}\n\nGiá trị cuối cùng của x (thập phân)?",
            str(x))


def combinatorics(rng, lv=1):
    if lv == 1:
        n, k = rng.randint(9, 11), rng.randint(2, 4)
        cnt = sum(1 for s in itertools.product("ABC", repeat=n) if s.count("C") == k and "AA" not in "".join(s))
        return (f"Có bao nhiêu chuỗi độ dài {n} gồm các chữ A, B, C sao cho có đúng {k} chữ C và không có hai chữ A nào đứng liền nhau?",
                str(cnt))
    n, k = rng.randint(12, 13), rng.randint(3, 5)
    cnt = 0
    for s in itertools.product("ABC", repeat=n):
        if s.count("C") == k:
            j = "".join(s)
            if "AA" not in j and "CC" not in j and not j.startswith("B"):
                cnt += 1
    return (f"Có bao nhiêu chuỗi độ dài {n} gồm các chữ A, B, C sao cho: có đúng {k} chữ C, không có hai chữ A nào đứng liền nhau, "
            f"không có hai chữ C nào đứng liền nhau, và chuỗi không bắt đầu bằng chữ B?", str(cnt))


def josephus(rng, lv=1):
    if lv == 1:
        n, k = rng.randint(30, 60), rng.randint(3, 7)
    else:
        n, k = rng.randint(100, 200), rng.randint(5, 11)
    people, idx, out = list(range(1, n + 1)), 0, []
    while len(people) > 1:
        idx = (idx + k - 1) % len(people)
        out.append(people.pop(idx))
    head = (f"{n} người đứng thành vòng tròn, đánh số 1 đến {n} theo chiều kim đồng hồ. Bắt đầu đếm từ người số 1 "
            f"(người số 1 được đếm là 1), cứ đếm đến {k} thì người đó bị loại, rồi đếm lại từ 1 bắt đầu ở người kế tiếp. ")
    if lv == 1:
        return head + "Số của người cuối cùng còn lại là bao nhiêu?", str(people[0])
    m = rng.randint(n // 3, n - 10)
    return head + f"Người bị loại thứ {m} mang số mấy?", str(out[m - 1])


GENERATORS = [("code_trace", code_trace), ("grid_paths", grid_paths), ("shortest_path", shortest_path),
              ("order_puzzle", order_puzzle), ("date_calc", date_calc), ("modpow", modpow), ("warehouse", warehouse),
              ("bit_ops", bit_ops), ("combinatorics", combinatorics), ("josephus", josephus)]
SEEDS = [1, 2]


def build_tasks(level=1):
    """level 1: bộ gốc (giữ nguyên đề để so với các lần chạy trước); level 2: đề lớn hơn, nhiều bước hơn."""
    tasks = []
    for name, gen in GENERATORS:
        for seed in SEEDS:
            tag = "" if level == 1 else f"L{level}-"
            q, a = gen(random.Random(f"{name}-{tag}{seed}"), level)
            tid = f"{name}_{seed}" if level == 1 else f"{name}_L{level}_{seed}"
            tasks.append({"id": tid, "kind": name, "prompt": q + TAIL, "answer": a})
    return tasks


# ------------------------------------------------------------------ grading

def extract(answer):
    m = re.findall(r"ĐÁP\s*ÁN\s*[:：]\s*(.+)", answer or "", re.I)
    if not m:
        return None
    v = m[-1].strip().strip("`*_ ").rstrip(".。")
    return v


def norm(v):
    v = (v or "").strip().lower().replace(",", "").replace(" ", "")
    return v.strip("`*_.")


def grade(task, answer):
    got = extract(answer)
    return got, norm(got) == norm(task["answer"])


# ------------------------------------------------------------------ run / report

def run(api, out, args, tasks):
    for t in tasks:
        f = out / "raw" / f"{t['id']}.json"
        prev = sb.load(f)
        if prev and not str(prev.get("status", "")).startswith("lỗi"):
            continue
        print(f"  - {t['id']} ", end="", flush=True)
        res = sb.chat(api, t["prompt"], args, args.max_tokens, args.task_timeout, args.reasoning_effort)
        got, ok = grade(t, res["answer"])
        row = {**t, **{k: res.get(k) for k in ("status", "wall_s", "decode_tok_s", "prompt_tokens", "completion_tokens")},
               "got": got, "correct": ok, "answer_text": res["answer"], "reasoning": res["reasoning"]}
        sb.save(f, row)
        print(f"{'ĐÚNG' if ok else 'SAI'} (đáp án {t['answer']}, model {got}) · {res['decode_tok_s']} tok/s · "
              f"{res['wall_s']:.0f}s · {res['status']}", flush=True)


def load_rows(d):
    return [sb.load(p) for p in sorted((Path(d) / "raw").glob("*.json"))]


def write_report(out):
    info = sb.load(out / "info.json") or {}
    rows = [r for r in load_rows(out) if r]
    n_ok = sum(r["correct"] for r in rows)
    toks = [r["decode_tok_s"] for r in rows if r.get("decode_tok_s")]
    L = [f"# Bộ suy luận khó (level {info.get('level', 1)}) — {info.get('label')}", "",
         f"Model: {info.get('model')} · engine: {info.get('engine')} · {info.get('started')}", "",
         f"**Đúng {n_ok}/{len(rows)}** · tốc độ sinh trung bình {sum(toks) / max(len(toks), 1):.1f} tok/s · "
         f"tổng thời gian {sum(r.get('wall_s') or 0 for r in rows) / 60:.0f} phút", "",
         "| Bài | Đáp án | Model trả lời | Kết quả | Token | tok/s | Giây | Trạng thái |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['id']} | {r['answer']} | {r.get('got')} | {'đúng' if r['correct'] else '**sai**'} | "
                 f"{r.get('completion_tokens')} | {r.get('decode_tok_s')} | {r.get('wall_s')} | {r.get('status')} |")
    (out / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def compare(dirs):
    runs = [(Path(d), {r["id"]: r for r in load_rows(d) if r}) for d in dirs]
    ids = sorted({i for _, rs in runs for i in rs})
    print("| Bài | " + " | ".join(d.name for d, _ in runs) + " |")
    print("|---|" + "---|" * len(runs))
    for i in ids:
        print(f"| {i} | " + " | ".join(("đúng" if rs[i]["correct"] else "sai") if i in rs else "–" for _, rs in runs) + " |")
    print("| **Tổng** | " + " | ".join(f"{sum(r['correct'] for r in rs.values())}/{len(rs)}" for _, rs in runs) + " |")


def main():
    ap = argparse.ArgumentParser(description="Xem hướng dẫn ở đầu file")
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--api-key", default="")
    ap.add_argument("--label", default="model")
    ap.add_argument("--reasoning-effort", default="medium", choices=["none", "low", "medium", "high", "xhigh"])
    ap.add_argument("--max-tokens", type=int, default=16384)
    ap.add_argument("--task-timeout", type=int, default=1800)
    ap.add_argument("--resume", default="")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--level", type=int, default=1, choices=[1, 2], help="1: bộ gốc, 2: đề lớn và nhiều bước hơn")
    ap.add_argument("--compare", nargs="+", metavar="DIR")
    sb.add_sampling_args(ap)
    args = ap.parse_args()
    sb.collect_sampling(args)
    tasks = build_tasks(args.level)
    if args.dry:
        for t in tasks:
            print(f"=== {t['id']}  ->  {t['answer']}\n{t['prompt']}\n")
        return
    if args.compare:
        return compare(args.compare)
    api = sb.Api(args.url, args.api_key)
    health = sb.wait_ready(api, 60)
    if not health:
        sys.exit(f"Không kết nối được server tại {args.url}/health")
    out = Path(args.resume) if args.resume else ROOT.parents[1] / "results" / "local" / "text" / f"hard-{api.engine}-{args.label}-{dt.datetime.now():%Y%m%d-%H%M%S}"
    (out / "raw").mkdir(parents=True, exist_ok=True)
    sb.save(out / "info.json", {"label": args.label, "started": f"{dt.datetime.now():%Y-%m-%d %H:%M}", "model": health.get("model"),
                                "engine": api.engine, "level": args.level, "max_tokens": args.max_tokens, "reasoning_effort": args.reasoning_effort})
    print(f"{api.engine} @ {args.url} · model {health.get('model')}\nKết quả: {out}\n")
    run(api, out, args, tasks)
    write_report(out)
    print(f"\nHOÀN TẤT. Báo cáo: {out / 'REPORT.md'}")


if __name__ == "__main__":
    main()
