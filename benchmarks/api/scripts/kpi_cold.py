"""Yêu cầu đầu tiên ngay sau khi Strata vừa sẵn sàng (đi thẳng 8087, không nghĩ, 32 token)."""
import json, time, urllib.request


def first(url="http://127.0.0.1:8087"):
    body = {"model": "qwen4-35b-a3b-orca-abliterated", "messages": [{"role": "user", "content": "Chào bạn, trả lời một câu ngắn."}],
            "stream": True, "max_tokens": 32, "reasoning_effort": "none"}
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.time(); tf = None
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            for raw in r:
                line = raw.decode("utf-8", "replace").strip()
                if tf is None and line.startswith("data: ") and '"content"' in line:
                    tf = time.time()
        st = "ok"
    except Exception as e:
        st = f"lỗi {e}"
    return {"first_ttft": round(tf - t0, 3) if tf else None, "first_e2e": round(time.time() - t0, 3), "status": st}
