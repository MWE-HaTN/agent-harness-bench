# hcode_py_timing [code] · ĐÚNG · [('cwe', True), ('dong', True)]

Đáp án chuẩn: ['203', '6']

## Câu trả lời

## Phân tích

**Dòng 6** so sánh hai chuỗi HMAC bằng toán tử `==`:

```python
return expected == sig_header
```

Toán tử so sánh chuỗi trong Python (và hầu hết ngôn ngữ) **ngưng sớm (short-circuit)**: nó trả về `False` ngay tại byte/ký tự đầu tiên khác nhau. Điều này có nghĩa là thời gian thực thi tỉ lệ thuận với *số ký tự trùng khớp đầu tiên* giữa chữ ký attacker gửi lên và chữ ký đúng.

Đây là **timing side-channel** kinh điển (khớp chính xác với cách GitHub/Stripe khuyến cáo dùng `hmac.compare_digest`). Một attacker có thể:

1. Gửi hàng nghìn request với signature sai ở các vị trí khác nhau, đo thời gian phản hồi (loại bỏ nhiễu bằng thống kê).
2. Xác định dần 1 byte đầu tiên đúng → suy ra byte thứ 2 → … cho đến khi dựng được toàn bộ HMAC hợp lệ.
3. Sau khi forge được chữ ký, mọi payload tùy ý (ví dụ `payment.captured`, `user.role=admin`) đều được `process()` xử lý mà không cần biết `SECRET`.

Điểm "tinh vi": code **có** dùng HMAC đúng cách ở dòng 5 (`hmac.new(..., hashlib.sha256)` là an toàn, không phải MD5, không phải so sánh secret trực tiếp) — sai sót chỉ nằm ở *phép so sánh kết quả*.

## Cách sửa

```python
import hmac

def verify_webhook(body: bytes, sig_header: str) -> bool:
    expected = hmac.new(SECRET, body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig_header)   # so sánh thời gian không đổi
```

(Nên so sánh dưới dạng `bytes` và/hoặc dùng `hmac.compare_digest` trên digest thô; đồng thời nên kiểm tra prefix `sha256=` nếu header mang định dạng có nhãn thuật toán.)

*Lưu ý phụ (không phải lỗ hổng chính):* `request.headers.get("X-Signature", "")` trả về `""` khi thiếu header — vẫn được chặn đúng vì HMAC hexdigest không bao giờ rỗng.

ĐÁP ÁN: CWE-208; dòng 6

<details><summary>Phần suy nghĩ</summary>

The vulnerability: line 6 uses `==` instead of `hmac.compare_digest`, causing timing side-channel attack. CWE-208: Observable Timing Discrepancy. Some might argue CWE-367 or CWE-125... The best fit is CWE-208.

Wait — but also consider: is there something else? `request.headers.get("X-Signature", "")` - default empty string. Line 9. Hmm, but the "subtle security flaw" is the non-constant-time comparison. Actually, also note that the comparison compares hex digest to sig_header — not a big issue.

Actually there's another potential: CWE-347 (Improper Verification of Cryptographic Signature). But the classic answer here is CWE-208 timing attack on line 6.

Let me think more carefully. The question says "MỘT lỗ hổng bảo mật tinh vi" (a subtle security flaw). The subtle one is timing attack. CWE-208 "Observable Timing Discrepancy". Line 6.

Could it be CWE-207? CWE-208 is the standard for timing side channel. Yes.

Answer: CWE-208; dòng 6.

Let me write an explanation, including the fix using hmac.compare_digest.

Also mention secondary issues briefly but the main one. The final line must be exact format.

</details>
