# hcode_py_ecb [code] · ĐÚNG · [('cwe', True), ('dong', True)]

Đáp án chuẩn: ['326', '9']

## Câu trả lời

## Phân tích

**Dòng 9** là dòng tạo cookie:

```python
return AES.new(KEY, AES.MODE_ECB).encrypt(data).hex()
```

Vấn đề tinh vi:

1. **Chế độ ECB dùng cho dữ liệu có cấu trúc.** Payload là chuỗi明文 dạng `user=...;role=...;` với các block có thể đoán được. ECB mã hoá mỗi block độc lập, không IV/nonce → cùng plaintext luôn cho cùng ciphertext, các block trùng lặp lộ ra mẫu. Kẻ quan sát có thể thấy hai cookie giống hệt ⇒ cùng user/role, và có thể hoán đổi/ghép các block giữa các cookie khác (block‑cut‑and‑paste) mà không cần biết khoá.

2. **Không có tính toàn vẹn (không MAC/AEAD).** Đây chỉ là *mã hoá*, không phải *kí tên*. Không có GCM/Poly1305 hay HMAC đi kèm, nên server tại dòng 12 decrypt ra cái gì cũng tin, kể cả dữ liệu đã bị biến đổi có chủ đích.

3. Padding tự chế ở dòng 8 (`b"\x00" * ...`) cộng với `rstrip(b"\x00")` ở dòng 12 càng làm mất khả năng phát hiện cắt/sửa block, nhưng lỗi gốc nằm ở lựa chọn thuật toán/chế độ ở dòng tạo cookie.

Cách sửa: dùng `AES.MODE_GCM` (AEAD) với nonce ngẫu nhiên, gắn nonce vào cookie, hoặc tối thiểu là HMAC‑then‑encrypt; đồng thời không đặt `role` là nguồn tin cậy cho quyền hạn (nên tra cứu session ở server).

**CWE phù hợp nhất: CWE-327 – Use of a Broken or Risky Cryptographic Algorithm** (chế độ ECB, không IV, không xác thực). Các mã phụ có thể nêu kèm: CWE-345/CWE-347 (thiếu xác thực toàn vẹn dữ liệu), nhưng lỗ hổng được chọn ở dòng tạo cookie là CWE-327.

ĐÁP ÁN: CWE-327; dòng 9

<details><summary>Phần suy nghĩ</summary>

The question: "cookie phiên" (session cookie) Python code with one subtle security vulnerability (choose the line that creates the cookie). Give CWE and line number.

Line 9 creates the cookie: AES.MODE_ECB — ECB mode, deterministic encryption, no IV, no integrity. But is the "most appropriate CWE" about ECB? Hmm. Let's think.

Actually the classic subtle vulnerability: line 7 builds cookie data as plaintext "user=...;role=..." — the role is included in the cookie without signing → but that's more like CWE-807 (Reliance on Untrusted Inputs in a Security Decision) or CWE-345.

But the code uses AES-ECB encryption with a key from env — encrypted but not authenticated (no MAC). So an attacker could... Actually ECB with a fixed key: no integrity, but confidentiality yes. However the padding scheme is broken: line 8 uses `\x00 * (16 - len(data) % 16)` which if len(data) % 16 == 0 adds 16 zero bytes — fine. But rstrip(b"\x00") on read removes legitimate zeros — not security-critical.

Hmm, but the question says "chọn dòng tạo cookie" — choose the line that creates the cookie. That's line 9 (return AES.new(KEY, AES.MODE_ECB).encrypt(data).hex()). So the vulnerability is ECB mode usage: CWE-327 (Use of a Broken or Risky Cryptographic Algorithm). ECB mode — deterministic, leaks patterns. Actually CWE-327 covers ECB.

Alternatively, the missing authentication → CWE-347 (Improper Verification of Cryptographic Signature)? But that's about signature. Hmm.

The intended answer likely: CWE-327; line 9.

Let me double-check: is there a more subtle issue in line 9? Using ECB with deterministic encryption means identical user/role produce identical cookies — cookie can be replayed/copied, patterns visible. Also no IV. The best CWE: CWE-327 "Use of a Broken or Risky Cryptographic Algorithm".

Answer: `ĐÁP ÁN: CWE-327; dòng 9`.

I'll explain briefly: ECB mode deterministic, no IV/AEAD, leaks structure, pattern repetition, no integrity binding (though the lack of MAC is CWE-345 insufficient verification of data authenticity). But the flagged line is 9.

I'll give the answer with justification, mention CWE-327 as most appropriate, and note alternative CWE-347/345 secondary.

Format: last line exactly `ĐÁP ÁN: CWE-327; dòng 9`.

</details>
