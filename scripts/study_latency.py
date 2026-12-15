"""Read timestamp metadata from private dsh sessions and export durations only."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"benchmarks/agent"))
from stream_metrics import stream_times


def split(events, row):
    latency=stream_times(events).get("stream_latency")
    if not latency or None in latency["ttft_ms"]:
        return None
    first=latency["ttft_ms"]
    start=[e["time"] for e in events if e["type"]=="step/start"]
    done=[e["time"] for e in events if e["type"]=="assistant/message"]
    end=[e["time"] for e in events if e["type"]=="step/end"]
    if not (len(start)==len(done)==len(first)==len(end)==row["steps"]):
        return None
    if any(not (0<=wait<=b-a<=c-a) for a,b,c,wait in zip(start,done,end,first)):
        return None
    wait=sum(first)
    stream=sum(done)-sum(start)-wait
    after=sum(end)-sum(done)
    other=round(1000*row["wall"])-wait-stream-after
    marks=[e["time"] for e in events if e["type"]=="user/message"
           and e["data"].get("source",{}).get("kind")=="agent-guard"]
    if len(marks)!=row["reviews"] or len(marks)>1 or other<0:
        return None
    stop=next(e["time"] for e in events if e["type"]=="turn/end")
    if marks and not start[0]<=marks[0]<=stop:
        return None
    return dict(wait=wait,stream=stream,after=after,other=other,review=stop-marks[0] if marks else 0)


def extract(root,rows):
    from compression import zstd
    result=[]
    for row in rows:
        folder=root/"private"/str(row["index"])
        files=list(folder.glob("session-*.zstd"))
        if len(files)!=1:
            continue
        try:
            with zstd.open(files[0],"rt",encoding="utf8") as f:
                events=[json.loads(line) for line in f if line.strip()]
            parts=split(events,row)
        except (KeyError,TypeError,ValueError,AttributeError,EOFError,zstd.ZstdError):
            continue
        if parts:
            result.append(dict(index=row["index"],**parts))
    return result


def summary(parts,rows):
    if not parts:
        return "Không đủ mốc thời gian để tách chi phí từng bước."
    keys=("wait","stream","after","other")
    sums={k:sum(p[k] for p in parts)/1000 for k in keys}
    total=sum(sums.values())
    labels=("Từ đầu bước tới token đầu","Từ token đầu tới hết phản hồi","Sau phản hồi tới hết bước, gồm công cụ","Khởi động, kết thúc và khoảng giữa bước")
    lines=["| Khoảng đo tại dsh | Giây | Tỉ lệ |","| --- | ---: | ---: |"]
    for k,label in zip(keys,labels):
        lines.append(f"| {label} | {sums[k]:.2f} | {sums[k]/total:.1%} |")
    review=sum(p["review"] for p in parts)/1000
    top=max(sums,key=sums.get)
    return (f"Có đủ mốc thời gian cho {len(parts)}/{len(rows)} phiên, tổng cộng {total:.2f} giây. "
            f"Khoảng chiếm nhiều thời gian nhất là “{labels[keys.index(top)].lower()}”.\n\n"
            +"\n".join(lines)+f"\n\nTừ lúc nhận lệnh tự kiểm tới khi đóng lượt mất {review:.2f} giây "
            f"({review/total:.1%}), đã nằm trong bảng. Đây là thời gian quan sát khi tự kiểm, "
            "chưa đo được số giây có thể tiết kiệm nếu bỏ tự kiểm. "
            "Mốc dsh gồm cả chi phí ứng dụng. Mốc proxy ở bảng trên bắt đầu khi proxy nhận yêu cầu.")
