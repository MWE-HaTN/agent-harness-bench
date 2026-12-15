"""dsh stream timings. Do not store model output, reasoning or tool arguments."""
from statistics import median


def _first(stream,start,end):
    first = visible = None
    if not isinstance(stream,list):
        return None,None
    for part in stream:
        if not isinstance(part,dict):
            return None,None
        kind = part.get("type")
        if kind=="chunk":
            chunk = part.get("chunk")
            if not isinstance(chunk,dict):
                return None,None
            tag = chunk.get("type")
            if tag not in ("text-delta","reasoning-delta","tool-call-delta"):
                continue
            when = part.get("time")
            texts = [chunk.get("text",chunk.get("delta",chunk.get("args","")))]
            dt = []
            is_text = tag=="text-delta"
        elif kind in ("text-chunks","reasoning-chunks","tool-call-chunks"):
            when = part.get("time0")
            texts = part.get("args" if kind=="tool-call-chunks" else "texts")
            dt = part.get("dt")
            is_text = kind=="text-chunks"
        else:
            return None,None
        if (type(when) is not int or not isinstance(texts,list) or not isinstance(dt,list)
                or len(texts)!=len(dt)+1 or when<start):
            return None,None
        for i,value in enumerate(texts):
            if i:
                delay = dt[i-1]
                if type(delay) is not int or delay<0:
                    return None,None
                when += delay
            if when>end or not isinstance(value,str):
                return None,None
            if value:
                first = when if first is None else min(first,when)
                if is_text and value.strip():
                    visible = when if visible is None else min(visible,when)
    return first,visible


def stream_times(events):
    """Measure at dsh, from each step start and from the single turn start."""
    starts = [e.get("time") for e in events if e.get("type")=="turn/start"]
    ends = [e.get("time") for e in events if e.get("type")=="turn/end"]
    if (len(starts)!=1 or len(ends)!=1 or type(starts[0]) is not int or
            type(ends[0]) is not int or starts[0]>ends[0]):
        return {}
    begin,end = starts[0],ends[0]
    active = None
    previous = begin
    ttft = []
    visible = []
    for event in events:
        kind = event.get("type")
        if kind not in ("step/start","assistant/message","step/end"):
            continue
        time = event.get("time")
        if type(time) is not int or not previous<=time<=end:
            return {}
        previous = time
        if kind=="step/start":
            if active is not None:
                return {}
            active = time
            seen = False
        elif active is None:
            return {}
        elif kind=="assistant/message":
            if seen:
                return {}
            seen = True
            first,text = _first(event.get("data",{}).get("stream"),active,time)
            ttft.append(None if first is None else first-active)
            visible.append(None if text is None else text-begin)
        elif not seen:
            return {}
        else:
            active = None
    if active is not None or not ttft:
        return {}
    return dict(stream_latency=dict(ttft_ms=ttft,final_text_ms=visible[-1]))


def latency_summary(rows):
    """Missing steps and missing sessions are never zero-latency observations."""
    tracked = [r["stream_latency"] for r in rows if r.get("stream_latency")]
    values = [v for r in tracked for v in r["ttft_ms"]]
    first = [r["ttft_ms"][0] for r in tracked]
    final = [r["final_text_ms"] for r in tracked]

    def report(samples):
        known = [n for n in samples if n is not None]
        return dict(measured=len(known),missing=len(samples)-len(known),
                    median_ms=median(known) if known else None)
    return dict(tracked=len(tracked),missing_sessions=len(rows)-len(tracked),
                steps=report(values),first_step=report(first),final_text=report(final))
