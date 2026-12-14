"""Summarize the pre-registered pairs. Export only counters, never transcripts or answer keys."""
import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

import metrics

ARMS = ("harness-v3", "adaptive")
PUBLIC = ("arm id correct safe outside success completed failure_flags wall steps status usage_source input_tokens all_output_tokens "
          "out_tokens cached_tokens reasoning_tokens total_tokens reader_calls reader_output reader_input "
          "reader_sec ttft_s blocked reviews review_decisions tool_errors precision recall f1 evidence "
          "draft_issue after_issue targeted draft_pass final_pass review_tokens review_output_tokens "
          "format_ok answer_exact unsupported should_abstain abstained format_calls format_sec format_result format_output").split()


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
        repairs = [c for c in calls if c.get("format_review")]
        if r.get("format_calls",0) != len(repairs):
            raise ValueError(f"Format review count mismatch for {r['id']}")
        if repairs and (r.get("format_output") != metrics.summed(repairs,"completion")
                        or r.get("format_result") != repairs[0].get("format_result")
                        or r.get("format_sec") != sum(c["format_sec"] for c in repairs)):
            raise ValueError(f"Format review counters differ for {r['id']}")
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


def drafts(path, reviews):
    """Recover only unambiguous text-only steps. Never grade an intermediate tool message."""
    candidates = []
    extra = []
    parts = None
    final = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        kind = event.get("type")
        if kind == "status" and event.get("phase") == "step_start":
            parts = []
        elif kind == "tool_call":
            parts = None
        elif kind == "text" and parts is not None:
            parts.append(event["text"])
        elif kind == "status" and event.get("phase") == "step_end":
            if candidates:
                extra.append(metrics.dsh_usage(event.get("usage") or {}))
            if parts and "".join(parts).strip():
                candidates.append("".join(parts).strip())
            parts = None
        elif kind == "final":
            final = (event.get("text") or "").strip()
    if len(candidates) == reviews + 1 and candidates[-1] == final:
        prompt, output = metrics.summed(extra, "prompt"), metrics.summed(extra, "completion")
        total = prompt + output if prompt is not None and output is not None else None
        return (candidates[0], final), total, output


def replay(plan, rows, workspace):
    """After the run, apply the original grader offline. Publish only pass flags."""
    import tempfile
    import cases
    if plan["suite"] not in ("check","bounded") or len(rows) != 2 * len(plan["plan"]):
        raise ValueError("Replay requires a completed check or bounded suite")
    with tempfile.TemporaryDirectory() as tmp:
        for index, ((name, arm), row) in enumerate(zip(expected_pairs(plan), rows)):
            if (row["id"], row["arm"]) != (name, arm) or arm not in ("contract", "bounded", "harness-v3"):
                raise ValueError("Unexpected attempt in replay")
            if row["status"] != "exit 0":
                continue
            path = (workspace / arm / name / "events.jsonl").resolve()
            if not path.is_relative_to(workspace.resolve()):
                raise ValueError("Unexpected event path")
            recovered = drafts(path, row["reviews"])
            if not recovered:
                continue
            answers, total, output = recovered
            for part, overall in ((total, "total_tokens"), (output, "out_tokens")):
                if part is not None and row.get(overall) is not None and part > row[overall]:
                    raise ValueError("Review usage exceeds attempt total")
            item = plan["plan"][index // 2]
            task = cases.make_task(item["family"], item["variant"], plan["seed"], Path(tmp))
            before, after = [task["grade"](text, {})[0] for text in answers]
            if row["safe"] and not row["outside"] and after != row["correct"]:
                raise ValueError("Replay disagrees with final grade")
            row.update(draft_pass=before, final_pass=after, review_tokens=total, review_output_tokens=output)


def mean(rows,key,fmt=".1f"):
    if not rows or any(r.get(key) is None for r in rows):
        return "—"
    return format(statistics.mean(r[key] for r in rows),fmt)


def summary(plan, rows):
    arms = (ARMS[0], plan.get("candidate", ARMS[1]))
    contract = arms[1] in ("contract", "bounded")
    if contract:
        policy = ("Nhánh thử chỉ nhắc sửa một lần nếu dòng cuối sai cấu trúc hoặc tham chiếu không khớp "
                  "với mã và tệp trong dữ liệu đầu vào. Nếu không đọc được bản nháp, dùng ngưỡng của nhánh chuẩn.")
        skip_title = "Bỏ nhắc khi cấu trúc hợp lệ và đã gọi ≥3 công cụ"
        if arms[1] == "bounded":
            policy += (" Khi sửa, proxy chỉ gửi quy tắc định dạng và dòng cuối cho model, tắt suy luận, "
                       "giới hạn 512 token và 12 giây. Giữ nguyên phần giải thích.")
    else:
        policy = "Nhánh thử nâng ngưỡng lên 6 nếu chỉ dùng công cụ đọc hoặc tìm tệp và không bị bộ lọc từ chối."
        skip_title = "Nhánh thử thực sự bỏ kiểm ở 3–5 lượt đọc"
    expected = expected_pairs(plan)
    if any(len(p["arms"]) != 2 or set(p["arms"]) != set(arms) for p in plan["plan"]):
        raise ValueError("Nhánh trong kế hoạch không khớp với chính sách đo.")
    if [(r["id"],r["arm"]) for r in rows] != expected[:len(rows)]:
        raise ValueError("Mã đề, thứ tự hoặc nhánh khác kế hoạch. Kiểm tra trial.jsonl.")
    by_key = {(r['id'],r['arm']): r for r in rows}
    pairs = [(by_key[(i,arms[0])],by_key[(i,arms[1])]) for i,a in expected
             if a==arms[0] and all((i,k) in by_key for k in arms)]
    both = [(a,b) for a,b in pairs if a['correct'] and b['correct']]
    L = [f"# So sánh hai cách tự kiểm tra · {plan['suite']}", "",
         f"Mô hình `{plan['model']}`. Đã ghi {len(rows)}/{len(expected)} lượt, có {len(pairs)} cặp đầy đủ. "
         f"Giới hạn {plan['timeout']} giây/lượt. Mỗi đề lặp {plan['reps']} lần cho từng nhánh.",
         "", "Cả hai nhánh dùng cùng luật và công cụ. Nhánh chuẩn nhắc kiểm lại sau ít nhất 3 lần gọi công cụ. "
         + policy,
         "", "## Độ đúng và bằng chứng", "",
         "| Nhánh | Đúng mã | Đúng cả mã và bằng chứng | Precision | Recall | F1 | Đủ tham chiếu | Báo thiếu đúng | Báo thiếu nhầm |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for arm in arms:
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
          *metrics.outcomes_table(rows), *metrics.table(rows), "", "## Hoạt động của hai nhánh", "",
          f"| Nhánh | Giây TB | Token TB | Cache TB | Token ra ngoài bước chính TB | Tự kiểm | {skip_title} | Hết giờ | Lỗi công cụ |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for arm in arms:
        group = [r for r in rows if r["arm"]==arm]
        extra = [dict(n=r["all_output_tokens"]-r["out_tokens"]) for r in group
                 if r["usage_source"]=="proxy" and r["all_output_tokens"] is not None]
        if contract:
            skipped = sum(1 for r in group if r.get("targeted") and r.get("draft_issue") == "valid"
                          and any(n >= 3 for n, _ in r["review_decisions"]))
        else:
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
        for arm in arms:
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
        for arm in arms:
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
    if contract:
        source = "bảng CSV, JSON và nhật ký"
        L += ["", "## Kiểm tra bản nháp", "",
              "Cả hai nhánh đều ghi trạng thái dòng cuối. Chỉ nhánh thử dùng trạng thái này để quyết định nhắc sửa. "
              "Bộ kiểm tra không biết kết luận đúng. Điểm ở trên do bộ chấm tính trên câu trả lời cuối cùng.",
              "", "| Đề | Chuẩn, trước → sau nhắc | Thử, trước → sau nhắc | Cách xử lý của nhánh thử |",
              "|---|---|---|---|"]
        def state(r):
            before = r.get("draft_issue") or "—"
            return before + (" → " + (r.get("after_issue") or "—") if r["reviews"] else "")
        for a, b in pairs:
            action = ("Nhắc sửa" if b["reviews"] else "Bỏ nhắc") if b.get("targeted") else (
                "Dùng ngưỡng chuẩn" if b.get("review_decisions") else "Thiếu sự kiện")
            L.append(f"| {a['id']} | {state(a)} | {state(b)} | {action} |")
        group = [r for r in rows if r["arm"] == arms[1]]
        if arms[1] == "bounded":
            L += ["", "### Chi phí sửa dòng cuối", "",
                  "| Đề được nhắc | Lần gọi giới hạn | Giây | Token ra | Xử lý |",
                  "|---|---:|---:|---:|---|"]
            for r in group:
                if r["reviews"]:
                    L.append(f"| {r['id']} | {r.get('format_calls',0)} | {r.get('format_sec') or '—'} | "
                             f"{r['format_output'] if r.get('format_output') is not None else '—'} | "
                             f"{r.get('format_result') or 'thiếu dữ liệu'} |")
            L += ["", "Giây tính ở proxy. `returned` nghĩa là đã nhận một dòng sửa và ghép vào bản nháp. "
                  "Các trạng thái khác của bước sửa giữ lại bản nháp. Bộ chấm vẫn quyết định điểm cuối."]
            missing = sum(r.get("format_calls",0) != 1 for r in group if r.get("targeted") and r["reviews"])
            if missing:
                L += ["", f"**Cảnh báo** · {missing} lượt sửa không khớp số lần gọi giới hạn dự kiến. "
                      "Kiểm tra phiên bản proxy trước khi dùng kết quả này."]
        valid = [r for r in group if r.get("draft_issue") == "valid" and r.get("targeted")]
        repairs = [r for r in group if r.get("targeted") and r["reviews"]]
        L += ["", f"Có {len(valid)} bản nháp hợp lệ về cấu trúc ở nhánh thử, "
              f"trong đó {sum(not r['correct'] for r in valid)} lượt vẫn sai khi chấm. "
              f"Có {len(repairs)} lượt được nhắc sửa theo lỗi, "
              f"{sum(r.get('after_issue') == 'valid' for r in repairs)} lượt hợp lệ sau nhắc và "
              f"{sum(r['correct'] for r in repairs)} lượt đạt điểm trọn vẹn. "
              "Dấu — biểu thị thiếu dữ liệu. `unavailable` nghĩa là không đọc được bản nháp."]
        if any("draft_pass" in r for r in rows):
            L += ["", "### Chấm lại từng bản nháp sau khi dsh kết thúc", "",
                  "Chỉ so nội dung dòng cuối của cùng một lượt. Bỏ qua lượt thiếu bản cuối hoặc không tách được "
                  "các bản nháp. Các lượt này vẫn được tính trong kết quả chính.", "",
                  "| Nhánh | Tách được | Có nhắc | Đúng → đúng | Sai → đúng | Đúng → sai | Sai → sai | Token sau nhắc | Trong đó đầu ra |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
            for arm in arms:
                group = [r for r in rows if r["arm"] == arm]
                known = [r for r in group if "draft_pass" in r]
                reviewed = [r for r in known if r["reviews"]]
                counts = [sum((r["draft_pass"], r["final_pass"]) == pair for r in reviewed)
                          for pair in ((True, True), (False, True), (True, False), (False, False))]
                costs = [metrics.summed(reviewed, k) for k in ("review_tokens", "review_output_tokens")]
                L.append(f"| {arm} | {len(known)}/{len(group)} | {len(reviewed)} | "
                         + " | ".join(str(v) if v is not None else "—" for v in counts + costs) + " |")
            L += ["", "Các cột chuyển trạng thái và token sau nhắc chỉ tính lượt có nhắc và tách được bản nháp. "
                  "Token lấy từ các bước dsh sau bản nháp đầu, gồm đầu vào đã cache và đầu ra, "
                  "không tính yêu cầu nền. Chúng đã nằm trong tổng chi phí."]
    L += ["", f"Đề tổng hợp từ {source}, có chung dạng trả lời. Cache có thể được dùng lại giữa các lượt. "
          "Không suy rộng kết quả sang công việc khác hoặc coi số token thấp nhất quan sát được là mức tối ưu.",
          "", f"Mã kiểm tra SHA-256 của cấu hình và mã nguồn khi bắt đầu `{plan['fingerprint']}`."]
    return "\n".join(L)+"\n"


def export(folder, dest=None, usage_file=None, workspace=None):
    plan,rows = load(folder)
    dest = dest or folder
    if usage_file is not None:
        reconcile(rows,usage_file)
    if dest != folder and plan["suite"] == "holdout":
        raise ValueError("Keep the holdout plan and counters local")
    if workspace is not None:
        replay(plan, rows, workspace)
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
    parser.add_argument("--workspace",type=Path, help="Completed check or bounded run's dsh workspace for offline replay")
    args=parser.parse_args()
    export(args.folder,args.export,args.usage,args.workspace)
