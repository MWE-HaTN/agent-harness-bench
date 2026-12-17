"""Tính lại bảng thời gian dò repeat_penalty từ JSONL, không gọi model."""

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

from ab_analyze import boot_ci


def load(folder):
    data = defaultdict(dict)
    for path in sorted(folder.glob("rp*-r[0-9][0-9].jsonl")):
        name, rep = path.stem.rsplit("-r", 1)
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                row = json.loads(line)
                key = (row["id"], rep)
                if key in data[name] or row["wall"] <= 0:
                    raise ValueError(f"{name} {key} bị trùng hoặc thời gian không hợp lệ")
                data[name][key] = {"wall": row["wall"], "correct": row["correct"]}
    if not data.get("rp100"):
        raise ValueError("Thiếu mốc rp100")
    return data


def number(value, digits=2):
    return f"{value:.{digits}f}".replace(".", ",")


def ratio(pairs):
    if not pairs:
        return "—"
    if len(pairs) == 1:
        _, a, b = pairs[0]
        return number(b['wall'] / a['wall']) + ' [—]'
    # Dùng cả (đề, lượt) làm khóa cụm để mỗi lần rút giữ nguyên cặp.
    est, lo, hi = (number(math.exp(v)) for v in boot_ci(pairs, "wall", 0.95))
    return f"{est} [{lo}–{hi}]"


def report(data):
    base = data["rp100"]
    times = defaultdict(list)
    for (task, _), row in base.items():
        times[task].append(row["wall"])
    med = {t: statistics.median(xs) for t, xs in times.items()}
    threshold = statistics.median(med.values())
    short = {t for t in med if med[t] <= threshold}
    print(f"Trung vị {number(threshold)} s · {len(short)} đề ngắn · {len(med) - len(short)} đề dài")
    print("| Mức | Đúng | Tổng (s) | Tất cả | Ngắn | Dài |")
    print("|---|---:|---:|---:|---:|---:|")
    for name, rows in sorted(data.items()):
        if not rows:
            continue
        if rows.keys() - base.keys():
            raise ValueError(f"{name} có lượt thiếu đối chứng")
        pairs = [(k, base[k], rows[k]) for k in sorted(rows)]
        groups = [pairs, [p for p in pairs if p[0][0] in short],
                  [p for p in pairs if p[0][0] not in short]]
        total = sum(r["wall"] for r in rows.values())
        correct = sum(r["correct"] for r in rows.values())
        print(f"| `{name}` | {correct}/{len(rows)} | {number(total, 1)} | "
              + " | ".join(map(ratio, groups)) + " |")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Thư mục chứa rp*-rNN.jsonl")
    parser.add_argument("--omit", nargs=2, metavar=("ID", "NN"),
                        help="Bỏ cùng một cặp đề, lượt ở mọi mức để kiểm tra độ nhạy")
    args = parser.parse_args()
    data = load(args.folder)
    if args.omit:
        key = tuple(args.omit)
        if key not in data["rp100"]:
            parser.error("Không tìm thấy cặp ở mốc rp100")
        for rows in data.values():
            rows.pop(key, None)
    report(data)
