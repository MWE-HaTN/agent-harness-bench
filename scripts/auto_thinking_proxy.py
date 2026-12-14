"""Tự chọn mức nghĩ cho từng câu hỏi, đứng trước Strata. Không dùng GPU, không cần model phụ.

    ứng dụng chat ──> proxy (cổng 8088, địa chỉ cũ) ──> Strata (cổng 8087)

Cách chọn (theo tin nhắn cuối của người dùng và cả cuộc hội thoại):
  * xhigh: có cụm "nghĩ kỹ", "suy nghĩ kỹ", "think hard" hoặc bắt đầu bằng "!!".
  * high : có code, lỗi/log, toán/số liệu, bảo mật kỹ thuật, yêu cầu phân tích/so sánh/giải thích chi tiết,
           tin nhắn dài, hoặc cuộc hội thoại có tài liệu dài / đang làm code.
  * low  : chỉ khi tin nhắn ngắn và rõ ràng là việc đơn giản (chào hỏi, cảm ơn, dịch, viết lại câu, tâm sự...).
  Còn lại: high (mặc định, ưu tiên suy luận).
Ứng dụng tự chọn "off"/"none" hoặc "xhigh"/"max" thì giữ nguyên lựa chọn đó; các mức khác (low/medium/high, hoặc không
ghi) để proxy tự chọn. Mọi đường dẫn khác (trang web, /health, /v1/models...) chuyển thẳng tới Strata.

Hội thoại dài (phần trước tin nhắn cuối >= --sticky-chars ký tự, mặc định 48000 ≈ 16K token): giữ nguyên mức mà hội thoại
đang dùng. Qwen4 ghi mức nghĩ ở đầu prompt, đổi mức là Strata phải đọc lại cả hội thoại (~11 s mỗi 32K token). Khi người
dùng muốn nghĩ kỹ hơn ("!!", "nghĩ kỹ") giữa hội thoại dài, proxy giữ mức cũ và thêm một câu nhắc nghĩ kỹ vào cuối tin nhắn
đó thay vì đổi mức. Header X-Auto-Thinking khi đó là "high+nhac-nghi-ky". Mức đã dùng được nhớ theo hội thoại (dấu vân tay
của system + tin nhắn đầu, trong RAM, tối đa 512 hội thoại); proxy khởi động lại thì hội thoại dài lạ được coi là "high".

Chạy từ gốc repo bằng python scripts/auto_thinking_proxy.py --listen 8088 --upstream http://127.0.0.1:8087
Thử bộ chọn bằng python scripts/auto_thinking_proxy.py --explain "câu hỏi"
Nhật ký: auto_thinking.log (thời gian, mức, lý do, độ dài; không ghi nội dung câu hỏi).

Cứu câu trả lời (/chat/completions): model đôi khi không đóng phần suy nghĩ nên phần trả lời rỗng (~10% bài chép code ở mức low).
Khi kết thúc bình thường mà phần trả lời rỗng và không gọi công cụ, proxy chép phần suy nghĩ sang phần trả lời (ghi
"cuu-tra-loi" vào nhật ký). Tắt: --no-rescue.
Nhắc nén: prompt >= --warn-tokens (mặc định 400000) thì cuối câu trả lời có dòng nhắc gõ /compact ("nhac-compact"). 0 = tắt.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import http.client
import json
import re
import sys
import threading
import unicodedata
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "results" / "local" / "auto_thinking.log"
_log_lock = threading.Lock()


def fold(s: str) -> str:
    """chữ thường, bỏ dấu tiếng Việt (để khớp cả khi gõ không dấu)."""
    s = s.lower().replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


# từ khóa viết KHÔNG dấu (so trên văn bản đã fold); \b để không khớp giữa từ
XHIGH = [r"suy nghi ky", r"nghi ky", r"think hard", r"think carefully", r"ultrathink"]
HIGH = [
    # code / kỹ thuật
    r"\bcode\b", r"\bscript\b", r"\bham\b", r"\bfunction\b", r"\bclass\b", r"\bbug\b", r"\bdebug", r"\bloi\b", r"\berror\b",
    r"exception", r"traceback", r"stack ?trace", r"\bsua\b", r"\bfix\b", r"refactor", r"toi uu", r"optimi[sz]",
    r"thuat toan", r"algorithm", r"\bregex", r"\bsql\b", r"\bapi\b", r"\bjson\b", r"\byaml\b", r"powershell", r"\bbash\b",
    r"python", r"javascript", r"\bjava\b", r"\bc\+\+", r"\brust\b", r"\bgolang\b", r"\bdocker", r"kubernetes",
    r"viet (mot |1 )?(chuong trinh|ham|script|tool|cong cu)",
    # bảo mật kỹ thuật
    r"exploit", r"payload", r"shellcode", r"reverse", r"malware", r"ma doc", r"forensic", r"pentest", r"privilege",
    r"leo thang", r"\bcve-", r"injection", r"\bxss\b", r"\bssrf\b", r"\brce\b", r"buffer overflow", r"yara", r"sigma",
    r"\bioc", r"\blog\b", r"\bpcap", r"wireshark", r"active directory", r"kerberos", r"mimikatz", r"\bedr\b", r"bypass",
    # toán / suy luận
    r"chung minh", r"\bprove\b", r"\bhay tinh\b", r"\btinh (toan|tong|gia tri|xac suat|ket qua|nhanh|giup)", r"calculate",
    r"xac suat", r"probability", r"bai toan", r"\bgiai (bai|phuong|toan|he|cau|giup)",
    r"phuong trinh", r"equation", r"bao nhieu phan tram", r"\bpercent", r"logic", r"suy luan", r"cau do", r"puzzle",
    # yêu cầu phân tích sâu
    r"phan tich", r"analy[sz]", r"so sanh", r"compare", r"danh gia", r"evaluate", r"giai thich (chi tiet|ky|tai sao)",
    r"tai sao", r"\bwhy\b", r"thiet ke", r"design", r"kien truc", r"architecture", r"ke hoach", r"lo trinh", r"roadmap",
    r"review", r"kiem tra giup",
]
LOW = [
    r"^(xin )?chao\b", r"^hi\b", r"^hello\b", r"cam on", r"thank", r"^ok\b", r"^oke?\b", r"^vang\b", r"^uh?m",
    r"\bdich\b", r"translate", r"viet lai", r"rewrite", r"sua chinh ta", r"chinh ta", r"tom tat ngan", r"\bmet\b",
    r"buon", r"vui", r"ke chuyen", r"dat ten", r"goi y ten",
]
CODE_RE = re.compile(r"```|^\s*(def |class |import |from \S+ import|function |const |let |var |#include|public |SELECT |"
                     r"\$ |PS [A-Z]:\\|>>> )", re.M)
MATH_RE = re.compile(r"\d+\s*[-+*/^%=×÷]\s*\d+|\d+\s*%")
_xhigh = re.compile("|".join(XHIGH))
_high = re.compile("|".join(HIGH))
_low = re.compile("|".join(LOW))


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") in ("text", "input_text"))
    return ""


def choose(last: str, history_chars: int, history_has_code: bool) -> tuple[str, str]:
    f = fold(last).strip()
    if f.startswith("!!") or _xhigh.search(f):
        return "xhigh", "yêu cầu nghĩ kỹ"
    if CODE_RE.search(last):
        return "high", "có code"
    m = _high.search(f)
    if m:
        return "high", f"từ khóa '{m.group(0).strip()}'"
    if MATH_RE.search(last):
        return "high", "có phép tính/số liệu"
    if len(last) > 600:
        return "high", f"tin nhắn dài ({len(last)} ký tự)"
    if history_chars > 6000:
        return "high", f"hội thoại có tài liệu dài ({history_chars} ký tự)"
    if history_has_code:
        return "high", "hội thoại đang làm code"
    m = _low.search(f)
    if m and len(last) < 300:
        return "low", f"việc đơn giản '{m.group(0).strip()}'"
    return "high", "mặc định"


def decide(messages: list) -> tuple[str, str]:
    users = [text_of(m.get("content")) for m in messages if isinstance(m, dict) and m.get("role") == "user"]
    allt = [text_of(m.get("content")) for m in messages if isinstance(m, dict) and m.get("role") != "system"]
    last = users[-1] if users else ""
    prev = allt[:-1] if allt else []
    return choose(last, sum(len(t) for t in prev), any(CODE_RE.search(t) for t in prev))


KEEP = {"off", "none", "xhigh", "max", "maximum"}


def kept(given) -> bool:
    """Ứng dụng tự chọn rõ ràng (off/none/xhigh/max) thì giữ nguyên; không gửi gì (None) thì proxy chọn."""
    return given is not None and str(given).strip().lower() in KEEP


STICKY_CHARS = 48000  # đổi bằng --sticky-chars; 0 = tắt (hành vi cũ)
NUDGE = ("\n\n(Hãy suy nghĩ thật kỹ: xét nhiều hướng, kiểm tra lại từng bước và kết quả cuối cùng trước khi trả lời.)")
RANK = {"none": 0, "off": 0, "minimal": 0, "low": 1, "medium": 2, "high": 3, "xhigh": 4, "max": 5, "maximum": 5}
_levels: OrderedDict[str, str] = OrderedDict()
_levels_lock = threading.Lock()


def conv_key(messages: list) -> str | None:
    """Dấu vân tay của hội thoại: system + tin nhắn người dùng đầu tiên (không đổi qua các lượt)."""
    sys_t = "".join(text_of(m.get("content")) for m in messages if isinstance(m, dict) and m.get("role") in ("system", "developer"))
    first = next((text_of(m.get("content")) for m in messages if isinstance(m, dict) and m.get("role") == "user"), None)
    if first is None:
        return None
    h = hashlib.sha1()
    h.update(sys_t[:20000].encode("utf-8", "replace"))
    h.update(b"\x00")
    h.update(first[:20000].encode("utf-8", "replace"))
    return h.hexdigest()


def prefix_chars(messages: list, system_extra: str = "") -> int:
    """Số ký tự trước tin nhắn cuối (phần Strata phải đọc lại nếu đổi mức)."""
    t = [text_of(m.get("content")) + json.dumps(m.get("tool_calls") or "", ensure_ascii=False)
         for m in messages if isinstance(m, dict)]
    return len(system_extra) + sum(len(x) for x in t[:-1])


def remember(key: str | None, effort: str) -> None:
    if key is None:
        return
    with _levels_lock:
        _levels[key] = effort
        _levels.move_to_end(key)
        while len(_levels) > 512:
            _levels.popitem(last=False)


def sticky(messages: list, effort: str, why: str, system_extra: str = "") -> tuple[str, str, bool]:
    """Hội thoại dài: giữ mức cũ. Trả về (mức, lý do, có thêm câu nhắc nghĩ kỹ không)."""
    key = conv_key(messages)
    nudge = False
    if STICKY_CHARS and prefix_chars(messages, system_extra) >= STICKY_CHARS:
        with _levels_lock:
            cur = _levels.get(key) if key else None
        cur = cur or "high"
        if effort != cur:
            if RANK.get(effort, 3) > RANK.get(cur, 3):
                nudge = True
                why = f"giữ {cur} vì hội thoại dài (đổi mức = đọc lại cả hội thoại), thêm câu nhắc nghĩ kỹ; lẽ ra {effort}: {why}"
            else:
                why = f"giữ {cur} vì hội thoại dài; lẽ ra {effort}: {why}"
            effort = cur
    remember(key, effort)
    return effort, why, nudge


def add_nudge(messages: list) -> None:
    """Thêm câu nhắc nghĩ kỹ vào cuối tin nhắn người dùng gần nhất (sửa tại chỗ)."""
    for m in reversed(messages):
        if isinstance(m, dict) and m.get("role") == "user":
            c = m.get("content")
            if isinstance(c, str):
                m["content"] = c + NUDGE
            elif isinstance(c, list):
                c.append({"type": "text", "text": NUDGE.strip()})
            return


# Cấm chữ Hán (/chat/completions): Qwen4 đôi khi chen từ tiếng Trung vào câu tiếng Việt ("确凿", "攻击"), kể cả ở temperature 0.1.
# Proxy gắn logit_bias -100 cho mọi token có byte của chữ Hán / dấu câu CJK / kana (danh sách data/cjk_ban.json, dựng bằng
# api/scripts/build_cjk_ban.py): model không viết ra được chữ Hán ở cả phần suy nghĩ lẫn phần trả lời. Model vẫn ĐỌC được chữ Hán.
# Không cấm khi tin nhắn của người dùng trong hội thoại có chữ Hán/kana hoặc nhắc tới tiếng Trung/Nhật/Hán. logit_bias của app (nếu có)
# được giữ và đè lên danh sách. Header X-CJK-Ban: cam / cho (được phép). Tắt hẳn: --no-cjk-ban.
CJK_BAN_FILE = ROOT / "benchmarks" / "data" / "cjk_ban.json"
CJK_BIAS: dict | None = None   # {"id": -100}; nạp ở main()
CJK_CHAR = re.compile(r"[　-ヿ㐀-䶿一-鿿豈-﫿＀-｠가-힯]")
CJK_WANT = re.compile(r"tieng (trung|nhat|han|quan thoai|quang dong)|chu (han|nho|kanji)|han tu|\bkanji\b|\bhanzi\b|\bhiragana\b|"
                      r"\bkatakana\b|\bpinyin\b|chinese|japanese|mandarin|cantonese|trung quoc|trung van|nhat ban|\bcjk\b|han quoc|korean|hangul|中文|日本語|한국어")


def cjk_wanted(msgs: list) -> bool:
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "user":
            t = text_of(m.get("content"))
            if CJK_CHAR.search(t) or CJK_WANT.search(fold(t)):
                return True
    return False


def cjk_apply(req: dict) -> str | None:
    """Gắn danh sách cấm vào yêu cầu; trả về 'cam' / 'cho' / None (tắt hoặc chưa nạp danh sách)."""
    if not CJK_BIAS:
        return None
    if cjk_wanted(req.get("messages") or []):
        return "cho"
    own = req.get("logit_bias")
    if isinstance(own, list):   # dạng cặp [[id, bias|false], ...] kiểu llama.cpp
        own = {str(e[0]): (-100 if e[1] is False else e[1]) for e in own if isinstance(e, (list, tuple)) and len(e) == 2}
    req["logit_bias"] = {**CJK_BIAS, **(own if isinstance(own, dict) else {})}
    return "cam"


def rewrite(path: str, body: bytes) -> tuple[bytes, str | None, str | None, str | None]:
    """Đổi mức nghĩ + gắn danh sách cấm chữ Hán; trả về (body, dòng nhật ký, header mức nghĩ, header cấm chữ Hán)."""
    try:
        req = json.loads(body)
    except Exception:
        return body, None, None, None
    if not isinstance(req, dict):
        return body, None, None, None
    p = path.split("?")[0]
    nudge = False
    ban = None
    if p.endswith("/chat/completions"):
        ban = cjk_apply(req)
        given = req.get("reasoning_effort")
        ctk = req.get("chat_template_kwargs") or {}
        msgs = req.get("messages") or []
        if kept(given) or ctk.get("enable_thinking") is False:
            remember(conv_key(msgs), "off" if ctk.get("enable_thinking") is False else str(given).strip().lower())
            return (json.dumps(req, ensure_ascii=False).encode("utf-8") if ban == "cam" else body), None, None, ban
        effort, why = decide(msgs)
        effort, why, nudge = sticky(msgs, effort, why)
        if nudge:
            add_nudge(msgs)
        req["reasoning_effort"] = effort
    elif p.endswith("/v1/messages"):
        th = req.get("thinking") or {}
        given = (req.get("output_config") or {}).get("effort")
        msgs = req.get("messages") or []
        sysp = req.get("system")
        sys_t = sysp if isinstance(sysp, str) else text_of(sysp)
        full = ([{"role": "system", "content": sys_t}] if sys_t else []) + msgs
        if th.get("type") == "disabled" or kept(given):
            remember(conv_key(full), "off" if th.get("type") == "disabled" else str(given).strip().lower())
            return body, None, None, None
        effort, why = decide(msgs)
        effort, why, nudge = sticky(full, effort, why)
        if nudge:
            add_nudge(msgs)
        req.pop("thinking", None)
        req["output_config"] = dict(req.get("output_config") or {}, effort=effort)
    elif p.endswith("/v1/responses"):
        given = (req.get("reasoning") or {}).get("effort")
        if kept(given):
            return body, None, None, None
        inp = req.get("input")
        msgs = [{"role": "user", "content": inp}] if isinstance(inp, str) else (inp if isinstance(inp, list) else [])
        instr = req.get("instructions") if isinstance(req.get("instructions"), str) else ""
        full = ([{"role": "system", "content": instr}] if instr else []) + msgs
        effort, why = decide(msgs)
        effort, why, nudge = sticky(full, effort, why)
        if nudge:
            if isinstance(inp, str):
                req["input"] = inp + NUDGE
            else:
                add_nudge(msgs)
        req["reasoning"] = dict(req.get("reasoning") or {}, effort=effort)
    else:
        return body, None, None, None
    tag = effort + ("+nhac-nghi-ky" if nudge else "")
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}\t{p}\t{tag}\t{why}\t(app chọn: {given})" + (f"\tchu-han:{ban}" if ban else "")
    return json.dumps(req, ensure_ascii=False).encode("utf-8"), line, tag, ban


# Cứu câu trả lời bị nhốt trong phần suy nghĩ: ở mức low Qwen4 đôi khi (~10% với bài chép code) viết câu trả lời ngay từ token đầu
# mà không đóng </think>, nên Strata đưa cả câu trả lời vào reasoning_content và phần trả lời rỗng. Khi câu trả lời kết thúc bình
# thường (finish_reason "stop"), không có chữ nào trong phần trả lời và không gọi công cụ, proxy chép phần suy nghĩ sang phần trả lời.
RESCUE = True  # --no-rescue tắt
# Nhắc nén hội thoại: prompt từ ngần này token trở lên thì cuối câu trả lời (finish "stop") có thêm một dòng nhắc gõ /compact.
WARN_TOKENS = 400000  # --warn-tokens; 0 = tắt


def _clean_rescued(t: str) -> str:
    t = t.strip("\n")
    return re.sub(r"```[ \t]*\n[ \t]*```\s*$", "```", t)   # đã gặp: khối code đóng 2 lần ở cuối


def _prompt_tokens(d: dict):
    """Số token prompt của câu trả lời: usage.prompt_tokens; nếu không có (stream có include_usage: Strata gửi usage ở sự kiện
    SAU sự kiện kết thúc) thì timings.cache_n + timings.prompt_n mà Strata gửi kèm sự kiện kết thúc."""
    pt = (d.get("usage") or {}).get("prompt_tokens")
    if isinstance(pt, int):
        return pt
    t = d.get("timings") or {}
    if isinstance(t.get("prompt_n"), int):
        return t["prompt_n"] + (t.get("cache_n") if isinstance(t.get("cache_n"), int) else 0)
    return None


def _warn_text(prompt_tokens) -> str:
    if not WARN_TOKENS or not isinstance(prompt_tokens, int) or prompt_tokens < WARN_TOKENS:
        return ""
    n = f"{prompt_tokens:,}".replace(",", ".")
    moc = f"{WARN_TOKENS // 1000}K" if WARN_TOKENS >= 1000 else str(WARN_TOKENS)
    return (f"\n\n---\n⚠️ Hội thoại đã {n} token (mốc nhắc {moc}, cửa sổ 512K). "
            "Nên gõ /compact để nén trước khi đầy.")


def _log_event(path: str, tag: str, msg: str) -> None:
    with _log_lock, LOG.open("a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}\t{path}\t{tag}\t{msg}\n")


def _extra_content(path: str, finish, has_content: bool, reasoning: str, prompt_tokens, stream: bool) -> str:
    """Phần chữ proxy thêm vào phần trả lời lúc kết thúc: câu trả lời cứu từ phần suy nghĩ và/hoặc dòng nhắc nén. "" = không thêm."""
    if finish != "stop":
        return ""
    out = ""
    if RESCUE and not has_content and reasoning:
        txt = _clean_rescued(reasoning)
        if txt.strip():
            out = txt
            _log_event(path, "cuu-tra-loi", f"phần trả lời rỗng, chép {len(txt)} ký tự từ phần suy nghĩ ({'stream' if stream else 'json'})")
    w = _warn_text(prompt_tokens)
    if w:
        out += w
        _log_event(path, "nhac-compact", f"prompt {prompt_tokens} token >= {WARN_TOKENS}")
    return out


class StreamRescue:
    """Đọc từng sự kiện SSE của /chat/completions; trước sự kiện kết thúc, nếu cần thì chèn một sự kiện chứa phần chữ thêm."""

    def __init__(self, path: str):
        self.path, self.buf, self.content, self.reasoning, self.done = path, b"", False, [], False

    def feed(self, data: bytes) -> bytes:
        if self.done:
            return data
        self.buf += data
        out = []
        while b"\n\n" in self.buf:
            ev, self.buf = self.buf.split(b"\n\n", 1)
            out.append(self._event(ev + b"\n\n"))
            if self.done:
                out.append(self.buf)
                self.buf = b""
                break
        return b"".join(out)

    def flush(self) -> bytes:
        b, self.buf = self.buf, b""
        return b

    def _event(self, ev: bytes) -> bytes:
        try:
            for line in ev.split(b"\n"):
                if not line.startswith(b"data:"):
                    continue
                p = line[5:].strip()
                if p == b"[DONE]":
                    self.done = True
                    return ev
                d = json.loads(p)
                for ch in d.get("choices") or []:
                    dl = ch.get("delta") or {}
                    if dl.get("content") or dl.get("tool_calls"):
                        self.content = True
                    r = dl.get("reasoning_content") or dl.get("reasoning")
                    if isinstance(r, str) and r:
                        self.reasoning.append(r)
                    fr = ch.get("finish_reason")
                    if fr:
                        self.done = True
                        pt = _prompt_tokens(d)
                        txt = _extra_content(self.path, fr, self.content, "".join(self.reasoning), pt, True)
                        if txt:
                            inj = {k: d.get(k) for k in ("id", "object", "created", "model")}
                            inj["choices"] = [{"index": ch.get("index", 0), "delta": {"content": txt}, "finish_reason": None}]
                            return b"data: " + json.dumps(inj, ensure_ascii=False).encode("utf-8") + b"\n\n" + ev
                        return ev
        except Exception:
            self.done = True   # không hiểu được luồng: chuyển nguyên phần còn lại
        return ev


def rescue_json(path: str, data: bytes) -> bytes:
    try:
        d = json.loads(data)
        changed = False
        pt = _prompt_tokens(d)
        for ch in d.get("choices") or []:
            m = ch.get("message") or {}
            r = m.get("reasoning_content") or m.get("reasoning")
            has = bool(m.get("content")) or bool(m.get("tool_calls"))
            txt = _extra_content(path, ch.get("finish_reason"), has, r if isinstance(r, str) else "", pt, False)
            if txt:
                m["content"] = (m.get("content") or "") + txt
                ch["message"] = m
                changed = True
        return json.dumps(d, ensure_ascii=False).encode("utf-8") if changed else data
    except Exception:
        return data


HOP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "proxy-authorization", "proxy-authenticate"}
DISCONNECT = (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)


class QuietServer(ThreadingHTTPServer):
    """Trình duyệt / dsh đóng kết nối giữ sẵn (keep-alive) là chuyện bình thường: không in traceback cho nó."""
    daemon_threads = True

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], DISCONNECT):
            return
        super().handle_error(request, client_address)


class Proxy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    upstream = ("127.0.0.1", 8087)

    def log_message(self, *a):
        pass

    def _forward(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        line = tag = ban = None
        if self.command == "POST" and body:
            body, line, tag, ban = rewrite(self.path, body)
            if line:
                with _log_lock, LOG.open("a", encoding="utf-8") as f:
                    f.write(line + "\n")
        conn = http.client.HTTPConnection(*self.upstream, timeout=7200)
        hdrs = {k: v for k, v in self.headers.items() if k.lower() not in HOP and k.lower() not in ("content-length", "host")}
        hdrs["Host"] = f"{self.upstream[0]}:{self.upstream[1]}"
        if body or self.command in ("POST", "PUT", "PATCH"):
            hdrs["Content-Length"] = str(len(body))
        try:
            conn.request(self.command, self.path, body=body or None, headers=hdrs)
            r = conn.getresponse()
        except OSError as e:
            msg = json.dumps({"error": f"proxy: không kết nối được Strata ở cổng {self.upstream[1]}: {e}"}).encode()
            self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)
            return
        self.send_response(r.status, r.reason)
        length = r.getheader("Content-Length")
        ctype = (r.getheader("Content-Type") or "").lower()
        rescue_on = ((RESCUE or WARN_TOKENS) and self.command == "POST" and r.status == 200
                     and self.path.split("?")[0].endswith("/chat/completions"))
        whole = None
        if rescue_on and length is not None and "json" in ctype:   # không stream: đọc hết, sửa, gửi độ dài mới
            whole = rescue_json(self.path, r.read())
            length = str(len(whole))
        sr = StreamRescue(self.path) if rescue_on and length is None and "event-stream" in ctype else None
        for k, v in r.getheaders():
            if k.lower() not in HOP and k.lower() not in ("content-length", "server", "date"):
                self.send_header(k, v)
        if tag:
            self.send_header("X-Auto-Thinking", tag)
        if ban:
            self.send_header("X-CJK-Ban", ban)
        chunked = length is None and self.command != "HEAD" and r.status not in (204, 304)
        if chunked:
            self.send_header("Transfer-Encoding", "chunked")
        elif length is not None:
            self.send_header("Content-Length", length)
        self.end_headers()
        try:
            if whole is not None:
                self.wfile.write(whole)
                self.wfile.flush()
            while whole is None:
                data = r.read1(65536) if chunked else r.read(65536)
                if not data:
                    break
                if sr:
                    data = sr.feed(data)
                    if not data:
                        continue
                if chunked:
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
                else:
                    self.wfile.write(data)
                self.wfile.flush()
            if sr:
                rest = sr.flush()
                if rest:
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(rest), rest))
            if chunked:
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # ứng dụng đã đóng kết nối (bấm dừng): đóng phía Strata để nó ngừng sinh
        finally:
            conn.close()

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_HEAD = do_OPTIONS = _forward


def main():
    for s in (sys.stdout, sys.stderr):  # cửa sổ cmd / file nhật ký không phải UTF-8 thì in tiếng Việt bị lỗi
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen", type=int, default=8088)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--upstream", default="http://127.0.0.1:8087")
    ap.add_argument("--explain", nargs="+", help="chỉ in mức sẽ chọn cho các câu hỏi này rồi thoát")
    ap.add_argument("--sticky-chars", type=int, default=STICKY_CHARS,
                    help="hội thoại dài từ ngần này ký tự thì giữ nguyên mức nghĩ (0 = tắt)")
    ap.add_argument("--no-rescue", action="store_true",
                    help="không chép phần suy nghĩ sang phần trả lời khi phần trả lời rỗng")
    ap.add_argument("--warn-tokens", type=int, default=WARN_TOKENS,
                    help="prompt từ ngần này token thì cuối câu trả lời nhắc gõ /compact (0 = tắt)")
    ap.add_argument("--no-cjk-ban", action="store_true", help="không cấm chữ Hán (không gắn logit_bias)")
    ap.add_argument("--cjk-ban-file", default=str(CJK_BAN_FILE), help="danh sách token cấm (build_cjk_ban.py)")
    a = ap.parse_args()
    if not a.no_cjk_ban:
        try:
            ids = json.loads(Path(a.cjk_ban_file).read_text(encoding="utf-8"))["ids"]
            globals()["CJK_BIAS"] = {str(i): -100 for i in ids}
        except (OSError, ValueError, KeyError) as e:
            print(f"[auto-thinking] KHÔNG nạp được danh sách cấm chữ Hán ({e}): chạy không cấm", flush=True)
    globals()["STICKY_CHARS"] = a.sticky_chars
    globals()["WARN_TOKENS"] = a.warn_tokens
    globals()["RESCUE"] = not a.no_rescue
    if a.explain:
        sys.stdout.reconfigure(encoding="utf-8")
        for q in a.explain:
            print(choose(q, 0, False), "<-", q[:80].replace("\n", " "))
        return
    u = urlsplit(a.upstream)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    Proxy.upstream = (u.hostname, u.port or 80)
    srv = QuietServer((a.host, a.listen), Proxy)
    print(f"[auto-thinking] {a.host}:{a.listen} -> {a.upstream} · nhật ký {LOG} · cấm chữ Hán: "
          f"{f'{len(CJK_BIAS)} token' if CJK_BIAS else 'tắt'}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
