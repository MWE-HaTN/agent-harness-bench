"""Optional per-request telemetry for local evaluations. Never persist message bodies."""
import json
import re
import threading
import time


class Usage:
    """Collect counters only. Never persist messages, generated text or headers."""
    def __init__(self, trace):
        self.start = time.perf_counter()
        self.row = {"eval_id": trace, "started": time.time()}
        self.buf = b""

    def observe(self, data):
        try:
            obj = json.loads(data)
            if not isinstance(obj, dict):
                return
            usage = obj.get("usage") or {}
            if usage:
                counts = dict(prompt=usage.get("prompt_tokens"), completion=usage.get("completion_tokens"),
                              cached=(usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
                              reasoning=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"))
                self.row.update({key: n if type(n) is int and n >= 0 else None
                                 for key, n in counts.items()})
            for choice in obj.get("choices") or ():
                delta = choice.get("delta") or {}
                if any(delta.get(k) for k in ("content", "reasoning", "reasoning_content", "tool_calls")):
                    self.row.setdefault("ttft", round(time.perf_counter() - self.start, 4))
        except (TypeError, ValueError, AttributeError):
            return

    def feed(self, data):
        self.buf += data
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            if line.startswith(b"data:"):
                self.observe(line[5:].strip())


class Meter:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        # Fail before opening the listener if storage is unavailable.
        with path.open("a", encoding="utf-8"):
            pass

    def begin(self, method, path):
        match = re.fullmatch(r"/eval/([0-9a-f]{32})(/v1/chat/completions(?:\?.*)?)", path)
        if match and method == "POST":
            return match[2], Usage(match[1])
        return path, None

    def finish(self, usage):
        with self.lock, self.path.open("a", encoding="utf-8") as stream:
            print(json.dumps(usage.row, allow_nan=False), file=stream)
