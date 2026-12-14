"""Hàm chung cho các bài thực tế: gọi /v1/chat/completions dạng stream, ghi thời gian chờ chữ đầu, tốc độ, tool_calls, header proxy."""
import json, os, time, urllib.request

def call(url, messages, *, tools=None, effort=None, max_tokens=4000, timeout=900, abort_after=None, extra=None):
    body = {"model": os.environ.get("BENCH_MODEL", "qwen4-35b-a3b-orca-abliterated"), "messages": messages, "stream": True, "max_tokens": max_tokens,
            "stream_options": {"include_usage": True}}
    if tools: body["tools"] = tools
    if effort: body["reasoning_effort"] = effort
    if extra: body.update(extra)
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body, ensure_ascii=False).encode("utf-8"),
                                 {"Content-Type": "application/json",
                                  **({"Authorization": "Bearer " + os.environ["BENCH_API_KEY"]} if os.environ.get("BENCH_API_KEY") else {})})
    t0 = time.time(); first = None; out = {"content": "", "reasoning": "", "tool_calls": {}, "usage": {}, "finish": None,
                                          "status": "ok", "auto": None}
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out["auto"] = r.headers.get("X-Auto-Thinking")
            for raw in r:
                if abort_after and time.time() - t0 > abort_after:
                    out["status"] = "hủy chủ động"; break
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data: ") or line[6:] == "[DONE]":
                    continue
                ch = json.loads(line[6:])
                out["usage"] = ch.get("usage") or out["usage"]
                for c in ch.get("choices") or []:
                    d = c.get("delta") or {}
                    rc = d.get("reasoning_content") or d.get("reasoning")
                    if (rc or d.get("content") or d.get("tool_calls")) and first is None:
                        first = time.time()
                    if rc: out["reasoning"] += rc
                    if d.get("content"): out["content"] += d["content"]
                    for tc in d.get("tool_calls") or []:
                        slot = out["tool_calls"].setdefault(tc.get("index", 0), {"id": None, "name": "", "args": ""})
                        slot["id"] = tc.get("id") or slot["id"]
                        fn = tc.get("function") or {}
                        slot["name"] += fn.get("name") or ""
                        slot["args"] += fn.get("arguments") or ""
                    out["finish"] = c.get("finish_reason") or out["finish"]
    except Exception as e:
        out["status"] = f"lỗi: {type(e).__name__}: {str(e)[:150]}"
    t1 = time.time()
    ct = (out["usage"] or {}).get("completion_tokens") or 0
    out["ttft"] = round(first - t0, 2) if first else None
    out["wall"] = round(t1 - t0, 1)
    out["tps"] = round(ct / (t1 - first), 1) if first and ct and t1 > first else None
    out["prompt_tokens"] = (out["usage"] or {}).get("prompt_tokens")
    out["completion_tokens"] = ct
    out["t0"], out["t1"] = t0, t1
    return out
