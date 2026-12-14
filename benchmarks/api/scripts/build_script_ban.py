"""Dựng danh sách token theo TỪNG bảng chữ Đông Á cho proxy (logit_bias), để proxy chỉ cấm bảng chữ không có trong đầu vào.

Lớp:
  han     chữ Hán (CJK thống nhất + mở rộng A..H, tương thích, bộ thủ, nét, chú âm)
  kana    hiragana, katakana (cả nửa khổ)
  hangul  âm tiết + jamo (cả nửa khổ, jamo tương thích)
  shared  dấu câu / ký hiệu CJK dùng chung (U+3000-303F, toàn khổ FF00-FF64, ký tự đóng khung, FE30-FE4F, FFE0-FFEE)
          và mảnh byte không phân định được (E3 đứng cuối, EF đứng cuối...)
Mỗi token được xét theo ký tự hoàn chỉnh trong nó và theo mảnh byte cuối (byte đầu của ký tự bị tách sang token sau).
Một token có thể thuộc nhiều lớp; proxy cấm token nếu nó thuộc bất kỳ lớp nào bị cấm.
Không đụng: tiếng Việt, Latin, Hy Lạp, Cyrillic, Ả Rập, Thái..., emoji.
    python -X utf8 build_script_ban.py <vocab.json> <tokenizer.json> <file ra .json>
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


def cls_cp(c: int):
    if 0x2E80 <= c <= 0x2FFF or 0x3100 <= c <= 0x312F or 0x31A0 <= c <= 0x31EF or 0x3400 <= c <= 0x4DBF or 0x4E00 <= c <= 0x9FFF \
            or 0xF900 <= c <= 0xFAFF or 0x20000 <= c <= 0x3FFFF:
        return "han"
    if 0x3040 <= c <= 0x30FF or 0x31F0 <= c <= 0x31FF or 0xFF65 <= c <= 0xFF9F:
        return "kana"
    if 0x1100 <= c <= 0x11FF or 0x3130 <= c <= 0x318F or 0xA960 <= c <= 0xA97F or 0xAC00 <= c <= 0xD7FF or 0xFFA0 <= c <= 0xFFDC:
        return "hangul"
    if 0x3000 <= c <= 0x303F or 0x3190 <= c <= 0x319F or 0x3200 <= c <= 0x33FF or 0xFE30 <= c <= 0xFE4F or 0xFF00 <= c <= 0xFF64 \
            or 0xFFE0 <= c <= 0xFFEE:
        return "shared"
    return None


def cls_tail(p: bytes):
    """Lớp của một ký tự nhiều byte bị cắt ở cuối token (p = byte đầu + 0..2 byte tiếp)."""
    a = p[0]; b = p[1] if len(p) > 1 else None
    if 0xE4 <= a <= 0xE9: return "han"
    if a in (0xEB, 0xEC): return "hangul"
    if a == 0xED: return "hangul" if b is None or 0x80 <= b <= 0x9F else None
    if a == 0xEA: return "hangul" if b is None or 0xB0 <= b <= 0xBF else None
    if a == 0xE2: return "han" if b is not None and 0xBA <= b <= 0xBF else None
    if a == 0xF0: return "han" if b is not None and 0xA0 <= b <= 0xBF else None
    if a == 0xE1: return "hangul" if b is not None and 0x84 <= b <= 0x87 else None
    if a == 0xE3:
        if b is None or b in (0x80, 0x84, 0x86, 0x87) or 0x88 <= b <= 0x8F: return "shared"
        if 0x81 <= b <= 0x83: return "kana"
        if b == 0x85: return "hangul"
        return "han"   # E3 90..BF: mở rộng A
    if a == 0xEF:
        if b is None or b in (0xBC, 0xBD, 0xBE): return "shared"
        if 0xA4 <= b <= 0xAB: return "han"
        return None
    return None


def classes(b: bytes) -> set:
    out = set(); i = 0; n = len(b)
    while i < n:
        x = b[i]
        ln = 1 if x < 0x80 else 2 if 0xC0 <= x < 0xE0 else 3 if 0xE0 <= x < 0xF0 else 4 if 0xF0 <= x < 0xF8 else 0
        if ln == 0:            # byte tiếp nối đứng đầu token: mảnh của ký tự ở token trước, bỏ qua
            i += 1; continue
        if i + ln > n:         # ký tự bị cắt ở cuối token
            c = cls_tail(b[i:]);  out.add(c) if c else None
            break
        if ln > 1:
            try:
                c = cls_cp(ord(b[i:i + ln].decode("utf-8")))
                if c: out.add(c)
            except UnicodeDecodeError:
                pass
        i += ln
    return out


def main():
    vocab = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    special = {t["id"] for t in json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")).get("added_tokens", [])}
    dec = byte_decoder()
    groups = {"han": [], "kana": [], "hangul": [], "shared": []}
    for tok, i in vocab.items():
        if i in special: continue
        try: b = bytes(dec[c] for c in tok)
        except KeyError: continue
        for c in classes(b):
            groups[c].append(i)
    for g in groups.values(): g.sort()
    Path(sys.argv[3]).write_text(json.dumps({"note": "token theo bảng chữ Đông Á cho auto_thinking_proxy.py (logit_bias -100 cho lớp không có trong đầu vào); "
                                                     "dựng bằng benchmarks/api/scripts/build_script_ban.py", "vocab_size": len(vocab), "classes": groups},
                                            ensure_ascii=False), encoding="utf-8")
    allids = set().union(*map(set, groups.values()))
    print({k: len(v) for k, v in groups.items()}, "tổng (hợp):", len(allids))
    enc = {v: k for k, v in dec.items()}
    for w in ["访", "攻击", "。", "，", "の", "カ", "한국", "ệ", "Привет", "😀", "“", "→"]:
        print(f"  {w!r}: {sorted(classes(w.encode('utf-8'))) or '—'}")


main()
