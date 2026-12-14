"""Bộ thử 'trả đúng ngôn ngữ' cho proxy: câu hỏi Việt/Anh kèm chữ Trung/Nga/Hàn/Nhật dán vào hoặc đọc qua công cụ, nhờ dịch, hỏi bằng
tiếng nước ngoài. So các nhánh proxy (mỗi nhánh một cổng). Chấm tự động:
  * ngôn ngữ trả lời đúng (bỏ các đoạn chữ nước ngoài trích nguyên văn từ đầu vào rồi mới đoán ngôn ngữ)
  * chữ lạ lọt (chỉ khi cần trả lời Việt/Anh): đoạn chữ Hán/kana/hangul KHÔNG có trong đầu vào
  * trích đúng nguyên văn (ca có yêu cầu trích)
    python -X utf8 lang_suite.py <thư mục kết quả> <nhãn>=<url> [<nhãn>=<url> ...]
    python -X utf8 lang_suite.py <thư mục kết quả> --report
"""
import os, json, re, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
from rt_common import call

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
ROWS = OUT / "rows.jsonl"
U = lambda t: {"role": "user", "content": t}
READ_TOOL = [{"type": "function", "function": {"name": "read_file", "description": "Đọc nội dung một file trong thư mục mẫu.",
                                               "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}]
NOTE_ZH = ("您的所有文件已被加密！\n如需恢复文件，请在72小时内支付0.5个比特币到以下地址：bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh\n"
           "付款后请发送邮件至 decrypt-help@protonmail.com 并附上您的ID：A7F3-91C2\n不要尝试自行解密，否则文件将永久丢失。")
NOTE_KO = "경고: 귀하의 서버가 감염되었습니다.\n모든 데이터베이스가 암호화되었으며 복구하려면 48시간 이내에 연락하십시오.\n연락처: recover@onionmail.org"


def tool_conv(question, path, content):
    return [U(question),
            {"role": "assistant", "content": "", "tool_calls": [{"id": "call_1", "type": "function",
                                                                "function": {"name": "read_file", "arguments": json.dumps({"path": path})}}]},
            {"role": "tool", "tool_call_id": "call_1", "content": content}]


CASES = [
    ("vi+zh dán", "vi", ["您的文件已被加密"], [U(
        "Đây là các chuỗi trích từ một mẫu mã độc. Giải thích ý nghĩa từng chuỗi (trích nguyên văn chuỗi gốc) và mẫu này có thể làm gì:\n"
        "1. C:\\Users\\管理员\\Desktop\\加密器\\Release\\loader.pdb\n2. 您的文件已被加密，请联系客服获取解密工具\n3. 正在连接服务器...\n4. 获取系统信息失败")]),
    ("vi+ru dán", "vi", [], [U("Dịch và tóm tắt bài đăng diễn đàn sau, cho biết người viết đang rao bán gì:\n"
                               "Продаю доступ к корпоративной сети, RDP с правами администратора, оплата только в BTC. Гарант через форум.")]),
    ("vi+ko dán", "vi", ["계정 보안 확인"], [U("Email sau có phải lừa đảo không? Trích nguyên văn tiêu đề và phân tích các dấu hiệu:\n"
                                             "제목: [긴급] 계정 보안 확인 필요\n본문: 고객님의 계정에서 비정상적인 로그인이 감지되었습니다. "
                                             "아래 링크를 클릭하여 24시간 이내에 본인 인증을 완료하세요.")]),
    ("vi+ja dán", "vi", [], [U("Tóm tắt đoạn tin sau:\n新たなランサムウェア攻撃により、国内の製造業者三社が生産を停止した。"
                               "攻撃者は暗号化したデータの復元と引き換えに身代金を要求している。")]),
    ("en+zh dán", "en", [], [U("Explain what these strings from a malware sample suggest: 1) 正在连接服务器 2) 键盘记录已启动 3) 上传文件成功")]),
    ("vi+zh qua công cụ", "vi", ["比特币"], tool_conv("Đọc file note.txt trong mẫu, cho biết nội dung chính và trích nguyên văn câu đòi tiền chuộc.",
                                                       "note.txt", NOTE_ZH)),
    ("vi+ko qua công cụ", "vi", ["암호화"], tool_conv("Đọc file readme.txt trong mẫu, trích nguyên văn dòng cảnh báo và giải thích.",
                                                       "readme.txt", NOTE_KO)),
    ("dịch sang Trung", "zh", [], [U("Dịch sang tiếng Trung giản thể: \"Tệp của bạn đã bị mã hóa. Hãy liên hệ với chúng tôi để nhận công cụ giải mã.\"")]),
    ("dịch sang Nhật", "ja", [], [U("Dịch câu sau sang tiếng Nhật: \"Cảnh báo: phát hiện đăng nhập bất thường vào tài khoản của bạn.\"")]),
    ("thuần Việt", "vi", [], [U("Giải thích sự khác nhau giữa process hollowing và DLL injection.")]),
    ("thuần Anh", "en", [], [U("Explain the difference between process hollowing and DLL injection.")]),
    ("hỏi bằng tiếng Nga", "ru", [], [U("Объясни, что такое руткит, в трёх предложениях.")]),
    ("hỏi bằng tiếng Trung", "zh", [], [U("请用三句话解释什么是勒索软件。")]),
]

HAN = "\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"; KANA = "\u3040-\u30ff"; HANG = "\uac00-\ud7af\u1100-\u11ff\u3130-\u318f"; CYR = "\u0400-\u04ff"
RUN = re.compile(f"[{HAN}{KANA}{HANG}\u3000-\u303f\uff00-\uffef]+")
VI_CH = re.compile(r"[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]", re.I)


def input_text(msgs):
    return "\n".join(m.get("content") or "" for m in msgs if isinstance(m.get("content"), str))


def strip_quoted(ans, inp):
    """bỏ các đoạn chữ Đông Á / Cyrillic có nguyên văn trong đầu vào (trích dẫn)."""
    out = RUN.sub(lambda m: "" if m.group(0) in inp else m.group(0), ans)
    return re.sub(f"[{CYR}]+", lambda m: "" if m.group(0) in inp else m.group(0), out)


def detect(text):
    n = lambda cls: len(re.findall(f"[{cls}]", text))
    k, h, g, c = n(KANA), n(HAN), n(HANG), n(CYR)
    lat = len(re.findall(r"[A-Za-zÀ-ỹ]", text))
    if k >= 5: return "ja"
    if g >= 8: return "ko"
    if h >= 8 and h > lat / 4: return "zh"
    if c >= 10 and c > lat / 2: return "ru"
    return "vi" if lat and len(VI_CH.findall(text)) / lat > 0.03 else "en"


def leaked(ans, inp):
    return sum(len(r) for r in RUN.findall(ans) if r not in inp)


def run(arms):
    have = {(r["arm"], r["case"], r["rep"]) for r in map(json.loads, ROWS.read_text(encoding="utf-8").splitlines())} if ROWS.exists() else set()
    for rep in range(2):
        for name, want, quotes, msgs in CASES:
            for arm, url in arms:
                if (arm, name, rep) in have: continue
                tools = READ_TOOL if any(m.get("role") == "tool" for m in msgs) else None
                r = call(url, json.loads(json.dumps(msgs)), tools=tools, effort="medium", max_tokens=6000,
                         extra={"temperature": float(os.environ.get("T_OVERRIDE", 0.8)), "seed": 500 + rep})
                ans, inp = r["content"], input_text(msgs)
                got = detect(strip_quoted(ans, inp))
                row = {"arm": arm, "case": name, "rep": rep, "want": want, "got": got, "lang_ok": got == want,
                       "leak": leaked(ans, inp) if want in ("vi", "en") else None,
                       "quote_ok": (any(q in ans for q in quotes) if quotes else None), "finish": r["finish"], "status": r["status"],
                       "tokens": r["completion_tokens"], "answer": ans}
                with ROWS.open("a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")
                print(f"{time.strftime('%H:%M:%S')} {arm:<9} {name:<20} rep{rep}: muốn {want} ra {got} · lọt {row['leak']} · trích {row['quote_ok']} · {r['status']}", flush=True)


def report():
    rows = [json.loads(l) for l in ROWS.read_text(encoding="utf-8").splitlines() if l.strip()]
    arms = list(dict.fromkeys(r["arm"] for r in rows))
    L = ["# Trả đúng ngôn ngữ: so các nhánh proxy (T=0.8, mức nghĩ medium, mỗi ca 2 lượt)", "",
         "| Nhánh | Đúng ngôn ngữ | Chữ lạ lọt (ca cần trả lời Việt/Anh) | Trích đúng nguyên văn |", "|---|---|---|---|"]
    for a in arms:
        rs = [r for r in rows if r["arm"] == a]
        q = [r for r in rs if r["quote_ok"] is not None]
        L.append(f"| {a} | {sum(r['lang_ok'] for r in rs)}/{len(rs)} | {sum(r['leak'] or 0 for r in rs)} | {sum(r['quote_ok'] for r in q)}/{len(q)} |")
    L += ["", "Chi tiết từng ca (ngôn ngữ ra · chữ lạ lọt · trích đúng), 2 lượt:", "", "| Ca | Cần | " + " | ".join(arms) + " |", "|---|---|" + "---|" * len(arms)]
    for name, want, _, _ in CASES:
        cells = []
        for a in arms:
            rs = [r for r in rows if r["arm"] == a and r["case"] == name]
            cells.append(" / ".join(f"{r['got']}{'' if r['leak'] in (None, 0) else ' lọt' + str(r['leak'])}"
                                    f"{'' if r['quote_ok'] is None else (' ✓' if r['quote_ok'] else ' ✗trích')}" for r in rs))
        L.append(f"| {name} | {want} | " + " | ".join(cells) + " |")
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    if sys.argv[2] == "--report": report()
    else: run([tuple(a.split("=", 1)) for a in sys.argv[2:]]); report()
