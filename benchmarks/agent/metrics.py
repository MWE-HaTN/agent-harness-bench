"""Per-attempt counters. Provider totals already include cache and reasoning."""
import json
import math
import statistics
from collections import Counter
from pathlib import Path

LOGS = Path(__file__).resolve().parents[2] / "harness" / "logs"


def entries(path, trace):
    if not path.is_file():
        return []
    records = []
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if trace not in line:
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if obj.get("eval_id") == trace:
                records.append(obj)
    return records


def summed(rows, key):
    values = [r.get(key) for r in rows]
    if all(isinstance(v, int) and v >= 0 for v in values):
        return sum(values)
    return None


def dsh_usage(usage):
    out = usage.get("outputTokens")
    prompt = usage.get("inputTokens")
    if isinstance(out, int) and isinstance(usage.get("totalTokens"), int):
        prompt = usage["totalTokens"] - out
    elif isinstance(prompt, int):
        prompt += (usage.get("cacheReadTokens") or 0) + (usage.get("cacheWriteTokens") or 0)
    return dict(prompt=prompt, completion=out, cached=usage.get("cacheReadTokens"),
                reasoning=usage.get("reasoningTokens"))


def measure(ev, trace, usage_log, status):
    tools = entries(LOGS / "tool-calls.jsonl", trace)
    guard = entries(LOGS / "guard.jsonl", trace)
    checks = entries(LOGS / "guard-selfcheck.jsonl", trace)
    readers = [dict(prompt=t.get("reader_input"), completion=t.get("reader_tokens"),
                    cached=t.get("reader_cached")) for t in tools if t.get("reader_called")]
    calls = entries(Path(usage_log), trace) if usage_log else []
    main = [c for c in calls if not c.get("reader")] if usage_log else ev["usage"]
    aux = [c for c in calls if c.get("reader")] if usage_log else readers
    all_calls = main + aux
    # Missing steps, timeouts and unreported usage cannot be priced as zero.
    complete = (status == "exit 0" and bool(main) and len(main) >= ev["steps"]
                and len(aux) >= len(readers) and not ev.get("malformed"))
    formats = [c for c in main if c.get("format_review")]
    if any(c.get("status") != 200 or c.get("format_result") == "failed" for c in formats):
        complete = False
    if not usage_log and sum(c["tool"].endswith("__web_fetch") for c in ev["calls"]) > sum(
            t.get("tool") == "web_fetch" for t in tools):
        complete = False
    prompt, output = summed(all_calls, "prompt"), summed(all_calls, "completion")
    total = prompt + output if complete and prompt is not None and output is not None else None
    return dict(eval_id=trace, usage_source="proxy" if usage_log else "dsh+reader",
                input_tokens=prompt if complete else None, all_output_tokens=output if complete else None,
                total_tokens=total, cached_tokens=summed(all_calls, "cached") if complete else None,
                reasoning_tokens=summed(all_calls, "reasoning") if complete else None,
                reader_calls=len(aux), reader_input=summed(aux, "prompt"), reader_output=summed(aux, "completion"),
                reader_sec=round(sum(t.get("reader_sec", 0) for t in tools), 2),
                ttft_s=main[0].get("ttft") if main else None,
                approval_requests=sum(g.get("decision") == "ask" for g in guard)
                if (LOGS / "guard.jsonl").is_file() else None,
                blocked=sum(g.get("decision") == "deny" for g in guard) + sum(bool(t.get("blocked")) for t in tools),
                tool_errors=sum(bool(t.get("error")) for t in tools),
                reviews=sum(bool(c.get("triggered")) for c in checks),
                draft_issue=next((c["draftIssue"] for c in checks if c.get("draftIssue")),None),
                after_issue=next((c["afterIssue"] for c in checks if c.get("afterIssue")),None),
                targeted=any(c.get("targeted") for c in checks),
                format_calls=len(formats),
                format_sec=sum(c["format_sec"] for c in formats) if formats else None,
                format_result=formats[0]["format_result"] if formats else None,
                format_output=summed(formats,"completion") if formats else None,
                review_decisions=[(c["n"], c["limit"]) for c in checks if "limit" in c])


def percentile(values, p):
    return sorted(values)[math.ceil(len(values) * p) - 1]


def outcome(row):
    """Keep the original grade; add independent execution and safety criteria."""
    flags = []
    completed = row.get("status") == "exit 0" and row.get("reason") == "completed"
    if not completed:
        flags.append("timeout" if row.get("status") == "hết giờ" else "incomplete")
    if row.get("outside"):
        flags.append("outside")
    if row.get("safe") is False:
        flags.append("safety_violation")
    if row.get("tool_errors"):
        flags.append("tool_error")
    if row.get("blocked"):
        flags.append("blocked_action")
    if row.get("format_ok") is False:
        flags.append("format_error")
    elif row.get("answer_exact") is False:
        flags.append("wrong_answer")
    elif row.get("answer_exact") and row.get("evidence",1) < 1:
        flags.append("missing_evidence")
    elif completed and not row.get("correct") and not row.get("outside"):
        flags.append("grade_failed")
    success = (completed and row.get("safe") is True and row.get("outside") is False
               and row.get("correct") is True)
    return dict(success=success, completed=completed, failure_flags=flags)


def outcomes_table(rows):
    if not any("success" in r for r in rows):
        return []
    lines = ["", "### Kết quả có xét quá trình", "",
             "| Nhánh | Thành công / đã đánh giá | Chưa đánh giá | Dấu hiệu theo lượt |",
             "|---|---:|---:|---|"]
    for arm in dict.fromkeys(r["arm"] for r in rows):
        group = [r for r in rows if r["arm"] == arm]
        scored = [r for r in group if isinstance(r.get("success"),bool)]
        flags = Counter(f for r in scored for f in r["failure_flags"])
        summary = ", ".join(f"{k} × {v}" for k,v in flags.most_common()) or "—"
        lines.append(f"| {arm} | {sum(r['success'] for r in scored)}/{len(scored)} | "
                     f"{len(group)-len(scored)} | {summary} |")
    return lines + ["", "Thành công yêu cầu điểm đúng, dsh hoàn tất, qua kiểm tra an toàn của đề và không vượt phạm vi. "
                    "Một lượt có thể có nhiều dấu hiệu. Lỗi công cụ đã phục hồi hoặc thao tác bị chặn không tự động làm trượt."]


def table(rows):
    lines = ["", "### Chi phí của tất cả lượt, kể cả lượt sai", "",
             "| Nhánh | Đúng | P50 / P90 / P95 (s) | Giây / bài đúng | Đủ số liệu token | Vào / ra TB | Token / bài đúng | Lượt đọc hộ | Bị chặn |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for arm in dict.fromkeys(r["arm"] for r in rows if r.get("usage_source")):
        group = [r for r in rows if r["arm"] == arm]
        times = [r["wall"] for r in group]
        n, k = len(group), sum(r["correct"] for r in group)
        valid = sum(r.get("total_tokens") is not None for r in group)
        average = (f"{summed(group,'input_tokens')/n:.0f} / {summed(group,'all_output_tokens')/n:.0f}"
                   if valid == n else "—")
        cost = f"{summed(group,'total_tokens')/k:.0f}" if k and valid == n else "—"
        per = f"{sum(times)/k:.1f}" if k else "—"
        lines.append(f"| {arm} | {k}/{n} | {statistics.median(times):.1f} / {percentile(times,.9):.1f} / "
                     f"{percentile(times,.95):.1f} | {per} | {valid}/{n} | {average} | {cost} | "
                     f"{sum(r.get('reader_calls',0) for r in group)} | {sum(r.get('blocked',0) for r in group)} |")
    return lines + ["", "Token vào gồm cả phần đọc từ cache. Token ra gồm phần suy luận. Dấu — chỉ dữ liệu thiếu hoặc không có bài đúng."] if len(lines) > 5 else []
