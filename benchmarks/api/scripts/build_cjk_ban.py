"""Dựng danh sách token cấm chữ Hán cho proxy (logit_bias) từ vocab.json (BPE mức byte kiểu GPT-2) của pack hằng ngày.

Cấm token nào có trong chuỗi byte UTF-8 của nó:
  * byte E3..E9            -> ký tự U+3000..U+9FFF (dấu câu CJK, kana, bopomofo, CJK mở rộng A, chữ Hán thống nhất). Các byte này chỉ
                              xuất hiện làm byte đầu của ký tự 3 byte, nên cấm theo byte là kín: không ghép được chữ Hán từ mảnh nào khác.
  * EF + A4..AB / BC / BD  -> chữ Hán tương thích U+F900..U+FAFF, dấu câu toàn khổ U+FF00..U+FF7F (，。！：（）)
  * EF đứng cuối token      -> mảnh mở đầu của các ký tự trên (chặn luôn U+F000..U+FFFF ít dùng: vùng riêng, BOM, toàn khổ)
  * E2 + BA..BF            -> bộ thủ CJK U+2E80..U+2FFF
  * F0 + A0..BF            -> chữ Hán mở rộng B..H (U+20000..U+3FFFF); emoji (F0 9F) không bị đụng
  * EA + B0..BF, EB, EC, ED + 80..9F, EA/ED đứng cuối token
                           -> âm tiết hangul U+AC00..U+D7AF (+ jamo mở rộng B U+D7B0..D7FF). EA đứng cuối bị cấm để không ghép
                              được hangul từ hai mảnh; cái giá là chặn mảnh mở đầu của U+A000..ABFF (Yi, Latin mở rộng D...) — gần như không dùng.
Không đụng: tiếng Việt (C3/C4/C6/CC/E1 BA-BB), Latin, Hy Lạp, Nga, ký hiệu E2 (“ ” → …), emoji.
    python -X utf8 build_cjk_ban.py <vocab.json> <tokenizer.json> <file ra .json>
"""
import json, sys
from pathlib import Path


def byte_decoder():
    bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1)) + list(range(ord("®"), ord("ÿ") + 1))
    cs = bs[:]; n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b); cs.append(256 + n); n += 1
    return {chr(c): b for b, c in zip(bs, cs)}


def banned(b: bytes) -> bool:
    for i, x in enumerate(b):
        nxt = b[i + 1] if i + 1 < len(b) else None
        if 0xE3 <= x <= 0xE9: return True
        if x == 0xEF and (nxt is None or 0xA4 <= nxt <= 0xAB or nxt in (0xBC, 0xBD)): return True
        if x == 0xE2 and nxt is not None and 0xBA <= nxt <= 0xBF: return True
        if x == 0xF0 and nxt is not None and 0xA0 <= nxt <= 0xBF: return True
        if x in (0xEB, 0xEC): return True
        if x == 0xEA and (nxt is None or 0xB0 <= nxt <= 0xBF): return True
        if x == 0xED and (nxt is None or 0x80 <= nxt <= 0x9F): return True
    return False


def main():
    vocab = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    special = {t["id"] for t in json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")).get("added_tokens", [])}
    dec = byte_decoder()
    ids, examples = [], []
    for tok, i in vocab.items():
        if i in special: continue
        try: b = bytes(dec[c] for c in tok)
        except KeyError: continue
        if banned(b):
            ids.append(i)
            if len(examples) < 12: examples.append(b.decode("utf-8", "replace"))
    ids.sort()
    Path(sys.argv[3]).write_text(json.dumps({"note": "token cấm chữ Hán + hangul cho auto_thinking_proxy.py (logit_bias -100); dựng bằng benchmarks/api/scripts/build_cjk_ban.py",
                                             "vocab_size": len(vocab), "ids": ids}, ensure_ascii=False), encoding="utf-8")
    print(f"{len(ids)} / {len(vocab)} token bị cấm; ví dụ: {examples}")
    enc = {v: k for k, v in dec.items()}
    for w in ["访", "攻击", "语义", "确凿", "，", "。", "ệ", "Φιλικό", "“", "→", "😀", "한국", "수명", "옆", "ꞌ"]:
        t = "".join(enc[x] for x in w.encode("utf-8"))
        print(f"  {w!r}: token nguyên chữ {'có, ' + ('CẤM' if t in vocab and vocab[t] in set(ids) else 'không cấm') if t in vocab else 'không có'}"
              f" · chuỗi byte {'bị chặn' if banned(w.encode('utf-8')) else 'không bị chặn'}")


main()
