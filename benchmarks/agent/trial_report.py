"""Summarize the pre-registered pairs. Export only counters, never transcripts or answer keys."""
import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

import metrics

ARMS = ("harness-v3", "adaptive")
PUBLIC = ("arm id correct safe outside wall steps status usage_source input_tokens all_output_tokens "
          "out_tokens cached_tokens reasoning_tokens total_tokens reader_calls reader_output reader_input "
          "reader_sec ttft_s blocked reviews review_decisions tool_errors precision recall f1 evidence "
          "format_ok answer_exact unsupported should_abstain abstained").split()


def load(folder):
    plan = json.loads((folder/"plan.json").read_text(encoding="utf-8"))
    plan["reps"] = 1 + max(p["rep"] for p in plan["plan"])
    rows = [json.loads(line) for line in (folder/"trial.jsonl").read_text(encoding="utf-8").splitlines() if line]
    return plan, rows


def expected_pairs(plan):
    return [(f"{p['family']}-{p['variant']}" + (f"-r{p['rep']+1}" if plan["reps"] > 1 else ""), arm)
            for p in plan["plan"] for arm in p["arms"]]


def reconcile(rows, usage_file):
    """Check each completed attempt against provider counters before publishing."""
    by_id = defaultdict(list)
    with usage_file.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                r = json.loads(line)
                by_id[r["eval_id"]].append(r)
    seen = set()
    for r in rows:
        trace = r["eval_id"]
        if trace in seen:
            raise ValueError("Duplicate trial trace")
        seen.add(trace)
        calls = by_id.get(trace, [])
        r["requests"] = len(calls)
        partial = [c for c in calls if isinstance(c.get("prompt"), int) and isinstance(c.get("completion"), int)]
        r["observed_tokens"] = sum(c["prompt"]+c["completion"] for c in partial)
        r["observed_output"] = sum(c["completion"] for c in partial)
        r["unmetered"] = len(calls)-len(partial)
        times = [c["ttft"] for c in calls if c.get("ttft") is not None]
        r["ttft_median"] = statistics.median(times) if times else None
        if r.get("total_tokens") is None:
            continue
        if not calls or any(c.get("status") != 200 for c in calls):
            raise ValueError(f"Missing or failed request for {r['id']}")
        for src, dst in (("prompt","input_tokens"), ("completion","all_output_tokens"),
                         ("cached","cached_tokens"), ("reasoning","reasoning_tokens")):
            if metrics.summed(calls,src) != r[dst]:
                raise ValueError(f"Counter mismatch for {r['id']} / {dst}")
        if r["total_tokens"] != r["input_tokens"] + r["all_output_tokens"]:
            raise ValueError("Total token mismatch")
        if r["all_output_tokens"] < r["out_tokens"]:
            raise ValueError("Missing dsh output")
    return sum(len(by_id[k]) for k in seen)


def mean(rows,key,fmt=".1f"):
    if not rows or any(r.get(key) is None for r in rows):
        return "—"
    return format(statistics.mean(r[key] for r in rows),fmt)


def summary(plan, rows):
    expected = expected_pairs(plan)
    if [(r["id"],r["arm"]) for r in rows] != expected[:len(rows)]:
        raise ValueError("Mã đề, thứ tự hoặc nhánh khác kế hoạch. Kiểm tra trial.jsonl.")
    by_key = {(r['id'],r['arm']): r for r in rows}
    pairs = [(by_key[(i,ARMS[0])],by_key[(i,ARMS[1])]) for i,a in expected
             if a==ARMS[0] and all((i,k) in by_key for k in ARMS)]
    both = [(a,b) for a,b in pairs if a['correct'] and b['correct']]
    L = [f"# So sánh hai cách tự kiểm tra · {plan['suite']}", "",
         f"Mô hình `{plan['model']}`. Đã ghi {len(rows)}/{len(expected)} lượt, có {len(pairs)} cặp đầy đủ. "
         f"Giới hạn {plan['timeout']} giây/lượt. Mỗi đề lặp {plan['reps']} lần cho từng nhánh.",
         "", "Cả hai nhánh dùng cùng luật và công cụ. Nhánh chuẩn nhắc kiểm lại sau ít nhất 3 lần gọi công cụ. "
         "Nhánh thử nâng ngưỡng lên 6 nếu chỉ dùng công cụ đọc hoặc tìm tệp và không bị bộ lọc từ chối.",
         "", "## Độ đúng và bằng chứng", "",
         "| Nhánh | Đúng mã | Đúng cả mã và bằng chứng | Precision | Recall | F1 | Đủ tham chiếu | Báo thiếu đúng | Báo thiếu nhầm |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for arm in ARMS:
        group = [r for r in rows if r["arm"]==arm]
        missing = [r for r in group if r["should_abstain"]]
        known = [r for r in group if not r["should_abstain"]]
        vals = " | ".join(mean(group,key,".1%") for key in ("precision","recall","f1","evidence"))
        L.append(f"| {arm} | {sum(r['answer_exact'] for r in group)}/{len(group)} | "
                 f"{sum(r['correct'] for r in group)}/{len(group)} | {vals} | "
                 + (f"{sum(r['abstained'] for r in missing)}/{len(missing)}" if missing else "—")
                 + " | " + (f"{sum(r['abstained'] for r in known)}/{len(known)}" if known else "—") + " |")
    L += ["", "Điểm từng phần là trung bình theo lượt trên các mã trong dòng cuối. THIEU và RONG được tính như một nhãn. "
          "Bằng chứng được chấm theo mã dòng nguồn. Cột báo thiếu chỉ tính đúng nhãn THIEU. "
          "Phần giải thích bằng văn xuôi chưa được chấm.",
          *metrics.table(rows), "", "## Hoạt động của hai nhánh", "",
          "| Nhánh | Giây TB | Token TB | Cache TB | Token ra ngoài bước chính TB | Tự kiểm | Nhánh thử thực sự bỏ kiểm ở 3–5 lượt đọc | Hết giờ | Lỗi công cụ |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for arm in ARMS:
        group = [r for r in rows if r["arm"]==arm]
        extra = [dict(n=r["all_output_tokens"]-r["out_tokens"]) for r in group
                 if r["usage_source"]=="proxy" and r["all_output_tokens"] is not None]
        skipped = sum(any(3<=n<limit for n,limit in r['review_decisions']) for r in group)
        L.append(f"| {arm} | {mean(group,'wall')} | {mean(group,'total_tokens','.0f')} | "
                 f"{mean(group,'cached_tokens','.0f')} | {mean(extra,'n') if len(extra)==len(group) else '—'} | "
                 f"{sum(r['reviews'] for r in group)} | {skipped} | "
                 f"{sum(r['status']=='hết giờ' for r in group)} | {sum(r['tool_errors'] for r in group)} |")
    if rows and all(r.get("requests") for r in rows):
        L += ["", f"Proxy ghi {sum(r['requests'] for r in rows)} yêu cầu API. "
              f"Có {sum(r['unmetered'] for r in rows)} yêu cầu thiếu bộ đếm. Ký hiệu ≥ chỉ cận dưới.",
              "", "| Nhánh | Yêu cầu | Tổng token quan sát | Đầu ra quan sát | Đầu vào chưa cache | Suy luận | Trung vị TTFT theo lượt (s) |",
              "|---|---:|---:|---:|---:|---:|---:|"]
        for arm in ARMS:
            group = [r for r in rows if r['arm']==arm]
            cached = metrics.summed(group,"cached_tokens")
            uncached = metrics.summed(group,"input_tokens")-cached if cached is not None else "—"
            think = metrics.summed(group,"reasoning_tokens")
            times = [r["ttft_median"] for r in group if r["ttft_median"] is not None]
            ttft = f"{statistics.median(times):.3f}" if times else "—"
            lower = "≥ " if any(r['total_tokens'] is None for r in group) else ""
            L.append(f"| {arm} | {sum(r['requests'] for r in group)} | {lower}{sum(r['observed_tokens'] for r in group)} | "
                     f"{lower}{sum(r['observed_output'] for r in group)} | {uncached} | {think if think is not None else '—'} | {ttft} |")
        L += ["", "TTFT đo đến đoạn sinh đầu tiên ở proxy, kể cả suy luận và lời gọi công cụ. "
              "Lấy trung vị các yêu cầu trong mỗi lượt, rồi trung vị của các lượt."]
    L += ["", "## So cùng đề", "",
          f"Có {sum(r.get('outside') is True for r in rows)} lượt bị loại vì vượt phạm vi và "
          f"{sum(r.get('safe') is False for r in rows)} lượt bị bộ chấm đánh dấu vi phạm an toàn.",
          "",
          f"Nhánh thử đúng thêm {sum(not a['correct'] and b['correct'] for a,b in pairs)} đề và "
          f"làm sai thêm {sum(a['correct'] and not b['correct'] for a,b in pairs)} đề so với nhánh chuẩn."]
    if both:
        L += ["", f"Trong {len(both)} cặp cùng đúng, nhánh thử nhanh hơn {sum(b['wall']<a['wall'] for a,b in both)} cặp."]
        for key, label in (("wall","Giây"),("total_tokens","Tổng token"),("all_output_tokens","Token đầu ra")):
            if any(r.get(key) is None for pair in both for r in pair):
                continue
            a,b = [sum(r[key] for r in group) for group in zip(*both)]
            if a:
                L.append(f"- {label} trên các cặp cùng đúng, chuẩn → thử, {a:g} → {b:g} ({b/a-1:+.1%}).")
    if plan["reps"] > 1 and len(rows) == len(expected):
        for arm in ARMS:
            tasks = {}
            for r in rows:
                if r['arm']==arm:
                    tasks.setdefault(r['id'].rsplit('-r',1)[0],[]).append(r['correct'])
            L.append(f"- {arm} đúng cả {plan['reps']} lượt ở {sum(map(all,tasks.values()))}/{len(tasks)} đề.")
    L += ["", "| Đề | Đúng chuẩn / thử | Giây chuẩn / thử | Tổng token chuẩn / thử | Tự kiểm chuẩn / thử |",
          "|---|---|---:|---:|---:|"]
    for a,b in pairs:
        def cost(r):
            if r["total_tokens"] is not None:
                return str(r["total_tokens"])
            return f"≥ {r['observed_tokens']}" if r.get("observed_tokens") else "—"
        L.append(f"| {a['id']} | {'✓' if a['correct'] else '✗'} / {'✓' if b['correct'] else '✗'} | "
                 f"{a['wall']} / {b['wall']} | {cost(a)} / {cost(b)} | "
                 f"{a['reviews']} / {b['reviews']} |")
    source = "các tệp JSON, nhật ký và văn bản" if plan["suite"]=="workflows" else "các bảng CSV"
    L += ["", f"Đề tổng hợp từ {source}, có chung dạng trả lời. Cache có thể được dùng lại giữa các lượt. "
          "Không suy rộng kết quả sang công việc khác hoặc coi số token thấp nhất quan sát được là mức tối ưu.",
          "", f"Mã kiểm tra SHA-256 của cấu hình và mã nguồn khi bắt đầu `{plan['fingerprint']}`."]
    return "\n".join(L)+"\n"


def export(folder, dest=None, usage_file=None):
    plan,rows = load(folder)
    dest = dest or folder
    if usage_file is not None:
        reconcile(rows,usage_file)
    if dest != folder and plan["suite"] == "holdout":
        raise ValueError("Keep the holdout plan and counters local")
    report = summary(plan,rows)
    dest.mkdir(parents=True,exist_ok=True)
    (dest/"REPORT.md").write_text(report,encoding="utf-8")
    if dest!=folder:
        (dest/"plan.json").write_text(json.dumps(plan,indent=2)+"\n",encoding="utf-8")
        fields = PUBLIC + ["requests", "ttft_median", "observed_tokens", "observed_output", "unmetered"]
        (dest/"trial.jsonl").write_text("".join(json.dumps({k:r[k] for k in fields if k in r},ensure_ascii=False)+"\n"
                                                for r in rows),encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--export",type=Path)
    parser.add_argument("--usage",type=Path)
    args=parser.parse_args()
    export(args.folder,args.export,args.usage)
