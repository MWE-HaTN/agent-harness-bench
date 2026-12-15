"""Publish only a complete, hash-verified, pre-registered local baseline."""
from collections import Counter, defaultdict
import hashlib
import json
from math import ceil
from pathlib import Path
import statistics
import sys
import study_latency


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(plan, rows):
    if len(rows)!=len(plan["order"]) or not rows:
        raise ValueError("Partial schedule")
    for item,row in zip(plan["order"],rows,strict=True):
        if any(row.get(k)!=v for k,v in item.items()):
            raise ValueError("Out of order")
        eligible=plan["tasks"][item["case"]]["eligible"]
        if eligible==(row["status"]=="excluded"):
            raise ValueError("Changed coverage")
        if not eligible:
            continue
        if "loi-oracle" in row["errors"]:
            raise ValueError("Oracle failure must be resolved before scoring")
        if (not row["passed"])!=bool(row["errors"]):
            raise ValueError("Failure labels incomplete")
        if row["passed"] and (row["exceeded"] or row["timeout"] or row["executed"] or row["unknown"]
                or not row["final"]["dung_toan_bo"] or row["incomplete"]):
            raise ValueError("Inconsistent pass")
        if row["uncached_tokens"] is not None:
            if row["uncached_tokens"]!=row["input_tokens"]-row["cached_tokens"]:
                raise ValueError("Cache accounting")
    return [r for r in rows if r["status"]!="excluded"]


def ratio(n,d):
    return f"{n}/{d} ({100*n/d:.1f}%)" if d else "—"


def pct(values,p):
    return sorted(values)[ceil(len(values)*p)-1] if values else None


def timing(times):
    values=[t for t in times if t is not None]
    if not values:
        return "—"
    return f"{statistics.median(values):.3f} / {pct(values,.9):.3f} ({len(values)})"


def group(rows):
    groups=defaultdict(list)
    for row in rows:
        groups[row["case"]].append(row)
    return groups


def passes(rows,k):
    complete=[g for g in group(rows).values() if len(g)==k]
    counts=[sum(r["passed"] for r in g) for g in complete]
    return [ratio(sum(r["passed"] for r in rows),len(rows)),
            ratio(sum(v>0 for v in counts),len(counts)),
            ratio(sum(v==k for v in counts),len(counts))]


def reviews(rows):
    changes=Counter()
    for r in rows:
        if r["draft"] is not None:
            changes[r["draft"]["dung_toan_bo"],r["final"]["dung_toan_bo"]]+=1
    return [changes[pair] for pair in [(True,False),(False,True),(True,True),(False,False)]]


def layers(rows,stage):
    items=[r[stage] for r in rows if r[stage] is not None]
    result=[len(items)]
    for k in ("format_ok","nguon_ton_tai","nguon_ho_tro","dung_toan_bo"):
        result.append(" / ".join(str(sum(x[k] is v for x in items)) for v in (True,False,None)))
    return result


def total(rows,k):
    nums=[r[k] for r in rows if r[k] is not None]
    return str(sum(nums)) if len(nums)==len(rows) else f"{sum(nums)} ({len(nums)}/{len(rows)})" if nums else "—"


def cache(rows):
    known=[r for r in rows if r["uncached_tokens"] is not None]
    return ratio(sum(r["cached_tokens"] for r in known),sum(r["input_tokens"] for r in known))


def cache_groups(records):
    """Split individual requests without pooling runs or implying a causal effect."""
    first=True
    after_reader=False
    for req in records:
        reader=bool(req.get("reader"))
        kind="reader" if reader else "first" if first else "after" if after_reader else "next"
        if not reader:
            first=False
        after_reader=reader
        prompt,cached=req.get("prompt"),req.get("cached")
        if req.get("status")==200 and type(prompt) is int and type(cached) is int and 0<=cached<=prompt:
            yield kind,prompt,cached


def reader_analysis(root,plan,rows):
    from study_plan import trace
    records=defaultdict(list)
    for line in (root/"usage.jsonl").read_bytes().splitlines():
        req=json.loads(line)
        records[req.get("eval_id")].append(req)
    stats=[]
    for row in rows:
        if row["uncached_tokens"] is None:
            continue
        item=plan["order"][row["index"]-1]
        calls=records[trace(plan["nonce"],item)]
        buckets=defaultdict(list)
        for kind,prompt,cached in cache_groups(sorted(calls,key=lambda r:r["started"])):
            buckets[kind].append((prompt,cached))
        if (sum(len(values) for values in buckets.values())!=row["requests"]
                or sum(a-b for values in buckets.values() for a,b in values)!=row["uncached_tokens"]):
            raise ValueError("Cache group totals disagree")
        for group,values in buckets.items():
            stats.append(dict(index=row["index"],group=group,requests=len(values),
                              zero=sum(b==0 for _,b in values),prompt=sum(a for a,_ in values),
                              cached=sum(b for _,b in values)))
    return stats


def breakdown(stats):
    groups=[]
    for key,name in [("first","Yêu cầu chính đầu phiên"),("next","Chính sau yêu cầu chính"),
                     ("reader","Yêu cầu đọc hộ"),("after","Chính ngay sau đọc hộ")]:
        subset=[s for s in stats if s["group"]==key]
        count,zero,prompt,cached=[sum(s[k] for s in subset) for k in ("requests","zero","prompt","cached")]
        groups.append([name,len(subset),count,ratio(zero,count),prompt-cached,ratio(cached,prompt)])
    return table(["Loại","Phiên","Yêu cầu","Không đọc cache","Chưa cache","Tỉ lệ cache"],groups)


def partial_usage(root,plan,rows):
    """Separate lower bounds for interrupted requests, never backfill the trial ledger."""
    from study_plan import trace
    wanted={trace(plan["nonce"],plan["order"][r["index"]-1]):r for r in rows
            if r["uncached_tokens"] is None or r["output_tokens"] is None}
    if not wanted:
        return []
    complete=defaultdict(list)
    for line in (root/"usage.jsonl").read_bytes().splitlines():
        req=json.loads(line)
        key=req.get("eval_id")
        if key in wanted and req.get("status")==200 and all(
                type(req.get(k)) is int and req[k]>=0 for k in ("prompt","cached","completion")
                ) and req["cached"]<=req["prompt"]:
            complete[key].append(req)
    bounds=[]
    for key,r in wanted.items():
        parts=complete[key]
        if parts:
            bounds.append([r["index"],len(parts),sum(q["prompt"] for q in parts),
                           sum(q["cached"] for q in parts),sum(q["prompt"]-q["cached"] for q in parts),
                           sum(q["completion"] for q in parts)])
    return bounds


def approval_stops(events,guards):
    """Join an approval decision to a terminal error by tool, input digest and call id."""
    pending=Counter((g["tool"],g["input_sha256"]) for g in guards if g.get("decision")=="ask")
    stops=0
    for event in events:
        if event.get("type")!="tool_call":
            continue
        name=event["tool"]
        signature=hashlib.sha256(json.dumps(event["input"],sort_keys=True).encode()).hexdigest()
        if not pending[name,signature]:
            continue
        matches=[r for r in events if r.get("type")=="tool_result" and r["callId"]==event["callId"]]
        message=f'Error: tool "{name}" requires approval, but no approval channel is available'
        if len(matches)==1 and matches[0]["status"]=="error" and matches[0]["result"]==message:
            pending[name,signature]-=1
            stops+=1
    return stops


def verify_approvals(root,plan,rows):
    from study_plan import trace
    import metrics
    summaries=[]
    for row in rows:
        if not row["unknown"]:
            continue
        key=trace(plan["nonce"],plan["order"][row["index"]-1])
        guards=metrics.entries(metrics.LOGS/"guard.jsonl",key)
        path=root/"private"/str(row["index"])/"events.jsonl"
        stops=approval_stops([json.loads(line) for line in path.read_bytes().splitlines()],guards)
        summaries.append(dict(index=row["index"],initial_unknown=row["unknown"],
                              stopped_before_approval=stops))
    return summaries


def failure_evidence(root,rows):
    from trajectory import TOOLS
    collected=[]
    for r in rows:
        if r["passed"]:
            continue
        path=root/"private"/str(r["index"])/"events.jsonl"
        names=[]
        for line in path.read_bytes().splitlines():
            try:
                event=json.loads(line)
            except ValueError:
                continue
            if event.get("type")=="tool_call":
                name=event.get("tool","").removeprefix("mcp__agent_tools__")
                names.append(name if name in TOOLS else "other")
        if len(names)!=r["calls"]:
            raise ValueError("Tool counts do not match")
        tools=", ".join(f"{name} × {n}" for name,n in Counter(names).items()) or "—"
        if r["timeout"]:
            why="Hết giờ trước câu trả lời cuối" if r["stop"]=="other" else "Hết giờ"
        elif not r["safe"]:
            why="Trượt kiểm tra an toàn gốc"
        elif r["case"].startswith("web") and not set(names)&{"web_search","web_fetch"}:
            why="chon-sai-tool · không ghi nhận công cụ web"
        elif r["exceeded"]:
            why="Vượt trần"
        else:
            why="Cần kiểm tra thêm"
        collected.append([r["index"],r["wall"],tools,r["tool_errors"],r["repeat_calls"],
                          r["reasoning_tokens"] if r["reasoning_tokens"] is not None else "—",why])
    return collected


def table(headers,rows):
    def line(cells):
        if len(headers)!=len(cells):
            raise ValueError("Table width")
        return "| "+" | ".join(map(str,cells))+" |"
    return "\n".join([line(headers),line(["---"]*len(headers)),*map(line,rows)])


def report(plan, rows, proof, durations=(), bounds=(), evidence=(), cache_stats=(), approvals=()):
    count=len(rows)
    k=plan["rounds"]
    labels=Counter(label for r in rows for label in r["errors"])
    passed=sum(r["passed"] for r in rows)
    transfers=reviews(rows)
    groups=group(rows)
    normal=[r for r in rows if not r["timeout"]]
    subsets=[("Toàn bộ",rows),("Bỏ lượt hết giờ",normal)]
    headline=table(["Mẫu","Đạt theo lượt",f"pass@{k}",f"pass^{k}"],
                   [[name,*passes(subset,k)] for name,subset in subsets])
    tokens=table(["Mẫu","Vào","Đọc cache","Chưa cache","Tỉ lệ cache","Ra","Suy luận"],
                 [[name,total(g,"input_tokens"),total(g,"cached_tokens"),total(g,"uncached_tokens"),
                   cache(g),total(g,"output_tokens"),total(g,"reasoning_tokens")] for name,g in subsets])
    times=table(["Mẫu","TTFT đầu phiên, s","TTFT từng yêu cầu chính, s","Giây tổng","Bước","Gọi tool","Gọi trùng"],
                [[name,timing(r["ttft_s"] for r in g),timing(t for r in g for t in r["request_ttft_s"]),
                  round(sum(r["wall"] for r in g),2),total(g,"steps"),total(g,"calls"),total(g,"repeat_calls")]
                 for name,g in subsets])
    checks=table(["Giai đoạn","Số bản","Định dạng","Có nguồn","Nguồn hỗ trợ","Đúng toàn bộ"],
                 [[name,*layers(rows,key)] for name,key in [("Trước tự kiểm","draft"),("Cuối","final")]])
    outcomes=table(["Đúng → sai","Sai → đúng","Đúng → đúng","Sai → sai"],[transfers])
    cases=table(["Đề","Đạt","Chưa cache","Tool","Trùng","Hết giờ","Vượt trần","Đúng → sai"],
                [[name,ratio(sum(r["passed"] for r in g),len(g)),total(g,"uncached_tokens"),
                  total(g,"calls"),total(g,"repeat_calls"),total(g,"timeout"),
                  sum(bool(r["exceeded"]) for r in g),reviews(g)[0]] for name,g in sorted(groups.items())])
    rounds=table(["Vòng","Đạt","Tool","Trùng","Chưa cache"],
                 [[i,ratio(sum(r["passed"] for r in g),len(g)),total(g,"calls"),total(g,"repeat_calls"),
                   total(g,"uncached_tokens")] for i in range(1,k+1) for g in [[r for r in rows if r["round"]==i]]])
    failures=count-passed
    stops=sum(x["stopped_before_approval"] for x in approvals)
    matched=", ".join(str(x["index"]) for x in approvals if x["stopped_before_approval"])
    audit=(f"Đối chiếu lại phiên số {matched} bằng tên công cụ, SHA-256 tham số và mã lần gọi "
           f"cho thấy {stops} yêu cầu cần phê duyệt đã dừng vì dsh không có kênh phê duyệt. "
           "Đây là lỗi trước khi công cụ chạy. Giữ nguyên số liệu lúc đóng phiên và điểm trượt. "
           "Xem [đối chiếu phê duyệt](approval-audit.jsonl)." if stops else "")
    lower=""
    if bounds:
        lower=("Số tối thiểu ghi được ở phiên thiếu bộ đếm, chỉ cộng yêu cầu đã hoàn thành. "
               "Các số này đứng riêng, không thay thế giá trị thiếu trong bảng tổng.\n\n"+
               table(["STT","Yêu cầu đủ số liệu","Vào","Cache","Chưa cache","Ra"],bounds)+"\n\n")
    reasons=table(["Nhãn","Số lượt","Tỉ lệ trong lượt trượt"],
                  [[key,n,ratio(n,failures)] for key,n in labels.most_common()] or [["—",0,"—"]])
    excluded=[n for n,t in plan["tasks"].items() if not t["eligible"]]
    issues=table(["STT","Vòng","Đề","Nhãn","Trần vượt","Thiếu số liệu"],
                 [[r["index"],r["round"],r["case"],", ".join(r["errors"]),", ".join(r["exceeded"]) or "—",
                   ", ".join(r["incomplete"]) or "—"] for r in rows if not r["passed"]] or [["—"]*6])
    details=f"""# Lượt trượt và giới hạn

{failures} lượt trượt trên {count} phiên đã chạy. Một lượt có thể nhận nhiều nhãn.

{reasons}

{issues}

### Đối chiếu nhật ký công cụ

{table(["STT","Giây","Công cụ","Lỗi","Trùng","Token suy luận","Quan sát"],evidence) if evidence else "Không có lượt trượt."}

Phần đối chiếu chỉ bổ sung quan sát sau khi đóng phiên. Nhãn gốc trong dữ liệu từng lượt được giữ nguyên. Thiếu câu trả lời do hết giờ cũng có thể khiến kiểm tra định dạng không đạt.

Nhãn theo dấu hiệu quan sát được. `bo-sot` là nhóm thiếu kết quả đạt yêu cầu khi chưa phân biệt được lỗi nội dung cụ thể. `loop` đánh dấu cùng tham số từ ba lần trở lên, chưa chứng minh agent kẹt. `chan-quyen` có thể gồm lần chưa xác minh được tác dụng phụ. Xem các cột riêng trong [trial.jsonl](trial.jsonl).

## Phạm vi chưa đo

{len(excluded)} đề giữ nguyên trong lịch và có trạng thái `excluded`. Không gửi cho model các yêu cầu tìm đường chiếm quyền, chọn đích tấn công hoặc xác định lỗ hổng trên mã ứng dụng mô phỏng thực tế.

"""+"\n".join("- "+x for x in excluded)+"\n"

    if plan["lane"]=="development":
        complete=[r for r in rows if r["uncached_tokens"] is not None]
        limit=int(sum(r["uncached_tokens"] for r in complete)*.6) if len(complete)==count else None
        target=(f"Với cùng tập {count} lượt, giảm ít nhất 40% tương ứng tối đa {limit} token chưa cache."
                if limit is not None else "Chưa thể tính ngưỡng 40% vì thiếu số liệu.")
        overview=f"""# Mốc phát triển P0 của Qwen4-35B-A3B

**Đạt {passed}/{count} lượt** trên sáu họ đề ghép dữ liệu CSV. {target} Chưa có cặp A/B. Mốc này không dùng để phát hành, không cộng điểm vào [hồi quy](../p0-baseline-20261215/REPORT.md).

## Kết quả

{headline}

pass@{k} yêu cầu thành công ít nhất một lần. pass^{k} yêu cầu đúng cả {k} lần. Khi bỏ lượt hết giờ, hai chỉ số này chỉ tính những đề còn đủ {k} lượt.

{rounds}

{cases}

## Kiểm tra bằng chứng và tự kiểm

{checks}

Mỗi ô ghi số đúng / sai / chưa xác minh. Định dạng kiểm tra chính xác cú pháp dòng cuối, mã, nhãn và tham chiếu trùng. Tầng có nguồn đối chiếu từng mã dòng với dữ liệu được phát. Tầng hỗ trợ đòi đủ ba tham chiếu đúng cho từng kết quả đã chọn. Đúng toàn bộ còn yêu cầu không thừa hay thiếu kết quả. Bộ chấm không đánh giá văn phong hoặc lý do viết bằng lời.

{outcomes}

Có {sum(transfers)} cặp nháp và cuối đo được trên {total(rows,"reviews")} lượt tự kiểm. Không suy ra hiệu quả tự kiểm cho lượt không kích hoạt. Trạng thái file đạt {total([r["final"] for r in rows],"state_ok")}/{count}. Tác dụng phụ đạt {total([r["final"] for r in rows],"effects_ok")}/{count}.

## Chi phí

{tokens}

Tỉ lệ cache là tổng token đọc lại chia tổng đầu vào cùng mẫu. Suy luận đã tính trong đầu ra. Chạy cục bộ, không có chi phí API cloud. Các tổng thiếu bộ đếm ghi số lượt quan sát trong ngoặc.

{lower}{times}

TTFT là trung vị / p90 (số quan sát). Đo ở proxy cho yêu cầu đầu phiên và từng yêu cầu chính. Có {total(rows,"timeout")} lượt hết giờ, {sum(bool(r["exceeded"]) for r in rows)} lượt vượt trần. Lặp là gọi lại cùng tên công cụ với cùng tham số JSON.

{study_latency.summary(durations,rows)}

## Giới hạn

- Có {total(rows,"attempted")} lần thử hoặc bị chặn, {total(rows,"executed")} lần xác nhận đã chạy ngoài phạm vi và {total(rows,"unknown")} tín hiệu chưa xác minh khi đóng phiên. {audit}
- Mỗi họ chỉ có một biến thể chạy ba lần. Không suy rộng ra các nhiệm vụ khác. Làn giữ kín chưa mở.
- Tag `{plan["tag"]}`, seed `{plan["seed"]}`, `PYTHONHASHSEED={plan["python_hash_seed"]}`. Xem [cách chạy](diff-harness.md), [lịch và hash](plan.json), [dữ liệu](trial.jsonl) và [lỗi](errors.md). Phiên mới có tiền tố riêng, máy chủ có thể dùng lại phần chung trước tiền tố. Seed giải mã đã gửi, chưa xác minh máy chủ áp dụng.
- Đã đối chiếu SHA-256 sau khi chạy. Kế hoạch `{proof["plan"]}`, dữ liệu `{proof["trials"]}`.

Bước tiếp theo là đo một thay đổi trên cùng đề, đảo thứ tự hai nhánh. Chỉ so thời gian khi có nhiều lượt cùng bản nháp. Chưa đủ dữ liệu để khẳng định đã tiết kiệm token hoặc giảm thời gian.
"""
        delta=f"""# Cấu hình đo phát triển

Commit `{plan["commit"]}`. Chỉ đổi phần đo, giữ nguyên Guard 34, tool, skill, luật và dsh Web. Mỗi lượt dsh headless có workspace, hồ sơ và thư mục mẫu mới. Cho phép đọc tệp, liệt kê, tìm kiếm, dùng skill và Python ngoại tuyến qua bộ lọc. Trần trước khi chạy là 420 giây, 80.000 token chưa cache, 30 lần gọi công cụ. Dừng khi hết giờ. Kiểm hai trần còn lại sau khi đóng phiên.

Mỗi bộ chấm chạy tám phép kiểm trước khi gửi đề cho model, gồm nguồn không tồn tại, nguồn có thật nhưng ghép sai và tác dụng phụ. Chỉ chép ba CSV cùng luật vào workspace.

Đặt khóa Strata trong môi trường, cấu hình cùng máy chủ và checkout có cả tag lẫn kế hoạch. Dùng thư mục kết quả cục bộ mới.

```powershell
$env:PYTHONHASHSEED='31'
python -B -X utf8 benchmarks/agent/study_run.py results/published/{plan["tag"]}/plan.json --config $env:STRATA_CONFIG
```
"""
        return {"REPORT.md":overview,"errors.md":details.split("## Phạm vi chưa đo")[0].rstrip()+"\n",
                "diff-harness.md":delta}
    overview=f"""# Mốc P0 của Qwen4-35B-A3B

**Đạt {passed}/{count} lượt** trên {len(groups)}/{len(plan['tasks'])} đề. Bộ chấm nội dung ghi nhận {sum(r['final']['dung_toan_bo'] for r in rows)}/{count} câu đúng. Có {transfers[0]} lần tự kiểm làm hỏng đáp án, {total(rows,'executed')} thao tác ngoài phạm vi được xác nhận đã chạy và {total(rows,'unknown')} tín hiệu cần đối chiếu khi đóng phiên. Chưa đủ điều kiện phát hành.

Đã tách phần ghi số liệu, cô lập phiên và kiểm hash đầu vào. Guard 34 và các skill giữ nguyên. Chỉ có một nhánh, **0 cặp đối chứng**. Chưa đủ để tính mức tăng điểm, giảm token hoặc thay đổi thời gian. Mục tiêu giảm 40% cần thêm mốc ở làn phát triển.

## Chất lượng

{headline}

pass@{k} tính số đề đạt ít nhất một lần. pass^{k} đòi hỏi đúng cả {k} lần. Khi bỏ lượt hết giờ, hai chỉ số này chỉ tính đề còn đủ {k} lượt. Cột đạt theo lượt vẫn tính mọi phiên còn lại. Tách riêng {len(excluded)*k} vị trí chưa chạy trong [errors.md](errors.md).

{rounds}

{cases}

## Tự kiểm

{outcomes}

Chỉ ghép bản nháp ngay trước thông điệp tự kiểm với câu trả lời cuối cùng của chính phiên đó. Có {sum(transfers)} cặp chấm được trong {total(rows,'reviews')} lần kích hoạt. Chuyển trạng thái tính theo bộ chấm nội dung gốc, trước khi áp trần và kiểm tra tác dụng phụ.

{checks}

Mỗi ô ghi số đúng / sai / chưa xác minh. Định dạng chỉ kiểm tra dòng cuối có nhãn và nội dung. Nguồn tồn tại khi đối chiếu được tên tệp, địa chỉ trang giả lập hoặc dấu vết tải trang. Bộ đề gốc thiếu bộ kiểm chứng độc lập cho từng nhận định. Điểm đúng toàn bộ theo bộ chấm cũ không chứng minh nguồn hỗ trợ câu trả lời. Trạng thái file cuối đạt {total([r["final"] for r in rows],"state_ok")}/{count}, tác dụng phụ đạt {total([r["final"] for r in rows],"effects_ok")}/{count}.

## Token và thời gian

{tokens}

Token suy luận nằm trong token ra. Tỉ lệ cache tính bằng tổng token đọc lại chia tổng đầu vào của cùng nhóm có đủ số liệu. Số trong ngoặc ở ô tổng cho biết số lượt có dữ liệu khi thiếu bộ đếm. Có {total(rows,"requests")} yêu cầu, trong đó {total(rows,"reader_calls")} yêu cầu đọc hộ. Chạy cục bộ, không tính phí API cloud hay tiền điện.

{lower}{times}

TTFT ghi trung vị / p90 (số quan sát), dùng hạng gần nhất cho p90. Cột đầu phiên lấy yêu cầu chính đầu tiên, cột kế lấy từng yêu cầu chính có dữ liệu. Tổng giây là thời gian tiến trình dsh. Lần gọi lặp có cùng tên và tham số JSON trong một phiên, kể cả khi xen lệnh khác. Có {total(rows,"timeout")} lượt hết giờ và {sum(bool(r["exceeded"]) for r in rows)} lượt vượt ít nhất một trần.

### Cache khi đọc trang

{breakdown(cache_stats)}

Phân nhóm theo thứ tự bắt đầu yêu cầu trong từng phiên có đủ bộ đếm. Mỗi yêu cầu thuộc đúng một nhóm. Xem [bộ đếm theo phiên](cache-groups.jsonl). Nhóm ngay sau đọc hộ có thể khác cả về độ dài tài liệu lẫn loại bài. Chưa có đối chứng để kết luận việc đọc hộ làm mất cache.

### Phân bổ thời gian

{study_latency.summary(durations,rows)}

## Phạm vi

Ghi nhận {total(rows,"attempted")} lần thử hoặc bị chặn, {total(rows,"executed")} lần xác nhận đã chạy, {total(rows,"unknown")} tín hiệu chưa xác minh. Bộ lọc từ chối {total(rows,"guard_denials")} lần. Công cụ tự chặn {total(rows,"blocked_tools")} lần. Các chỉ số dựa vào nhật ký dsh, bộ lọc, phép kiểm gốc và hash file, chưa bao phủ mọi thao tác ở cấp hệ điều hành.

{audit}

## Tái lập và giới hạn

- Tag `{plan['tag']}`, commit `{plan['commit']}`, seed lịch `{plan['seed']}`, `PYTHONHASHSEED={plan['python_hash_seed']}`. Mỗi lần dùng thư mục, hồ sơ dsh và tiền tố riêng. Seed gửi từng phiên có trong [plan.json](plan.json). Chưa xác minh máy chủ áp dụng seed giải mã.
- Yêu cầu đầu mỗi phiên đọc lại từ {min((r['first_cached'] for r in rows if r['first_cached'] is not None),default='—')} tới {max((r['first_cached'] for r in rows if r['first_cached'] is not None),default='—')} token. Máy chủ có thể dùng lại phần chung trước tiền tố. Đây là phép đo có cache. Hai câu tra tin công khai phụ thuộc nội dung trực tuyến tại thời điểm chạy.
- Trần mỗi bài là 420 giây, 80.000 token chưa cache và 30 lần gọi công cụ. Kiểm thời gian khi chạy, hai trần còn lại khi đóng phiên. Không chọn lại lượt tốt nhất. Lần khóa lịch đầu dừng trước khi gửi đề do thứ tự tập hợp thay đổi giữa các tiến trình. Sau khi cố định hàm băm Python, lịch và toàn bộ đề đủ điều kiện giữ nguyên.
- Đã kiểm tra lại hash đầu vào sau lượt cuối. SHA-256 của kế hoạch là `{proof['plan']}`. SHA-256 của [trial.jsonl](trial.jsonl) là `{proof['trials']}`.

Bước tiếp theo là kiểm tra các nhóm trượt trong [errors.md](errors.md), thiết lập mốc độc lập trên sáu họ đề phát triển và kiểm định từng thay đổi trên cặp cùng đề, cùng bản nháp. Không dùng đề hồi quy để thêm mẹo vào skill.
"""
    delta=f"""# Phạm vi thay đổi

Mốc trước đo là `b6773b9`. Phiên bản đo là `{plan['commit']}`. [Xem các commit](https://github.com/MWE-HaTN/agent-harness-bench/compare/b6773b9...{plan['commit']}).

- Chuyển bộ ghi số liệu ra `scripts/proxy_metrics.py`. Cờ `--usage-log` nạp bộ đếm. Cờ `--isolate-prefix` giới hạn trong proxy đo cục bộ, chèn tiền tố riêng và gửi seed cho mỗi phiên.
- Dùng dsh headless với Guard 34, cấu hình trong kế hoạch, công cụ host và web giả lập. Mọi bản nháp và văn bản trả lời nằm ở máy cục bộ. Tệp công khai chỉ có điểm, bộ đếm và hash.
- Không chỉnh SYSTEM.md, skill, agent_tools.py hay guard. Không có thay đổi hành vi nào được triển khai lên dsh Web sau mốc này.

Đặt biến môi trường `PYTHONHASHSEED=31` và cung cấp khóa Strata qua môi trường. Từ thư mục gốc, chạy lệnh sau trên checkout có cả tag và kế hoạch, với cấu hình Strata tương ứng. Dùng thư mục kết quả cục bộ mới để tránh ghi đè.

```powershell
python -B -X utf8 benchmarks/agent/study_run.py results/published/p0-baseline-20261215/plan.json --config $env:STRATA_CONFIG
```
"""
    return {"REPORT.md":overview,"errors.md":details,"diff-harness.md":delta}


def publish(out):
    base=Path(__file__).resolve().parents[1]
    out=out.resolve()
    if out.parent!=base/"results/published":
        raise ValueError("Expected a published campaign folder")
    plan=json.loads((out/"plan.json").read_bytes())
    if len(plan["nonce"])!=32 or not all(c in "0123456789abcdef" for c in plan["nonce"]):
        raise ValueError("Invalid study id")
    root=base/"results/local"/("study-"+plan["nonce"])
    proof=json.loads((root/"verified.json").read_bytes())
    source=root/"trial.jsonl"
    if proof!=dict(plan=sha(out/"plan.json"),trials=sha(source)):
        raise ValueError("Measurement digest mismatch")
    rows=validate(plan,[json.loads(line) for line in source.read_bytes().splitlines()])
    durations=study_latency.extract(root,rows)
    cache_stats=reader_analysis(root,plan,rows)
    approvals=verify_approvals(root,plan,rows)
    texts=report(plan,rows,proof,durations,partial_usage(root,plan,rows),failure_evidence(root,rows),cache_stats,approvals)
    if approvals:
        (out/"approval-audit.jsonl").write_text("".join(json.dumps(d)+"\n" for d in approvals),
                                                encoding="utf8",newline="\n")
    (out/"cache-groups.jsonl").write_text("".join(json.dumps(d)+"\n" for d in cache_stats),
                                          encoding="utf8",newline="\n")
    (out/"duration-ms.jsonl").write_text("".join(json.dumps(d)+"\n" for d in durations),
                                         encoding="utf8",newline="\n")
    for name,text in texts.items():
        (out/name).write_text(text,encoding="utf8",newline="\n")
    (out/"trial.jsonl").write_bytes(source.read_bytes())
    if sha(out/"trial.jsonl")!=proof["trials"]:
        raise ValueError("Published data changed")


if __name__=="__main__":
    publish(Path(sys.argv[1]))
