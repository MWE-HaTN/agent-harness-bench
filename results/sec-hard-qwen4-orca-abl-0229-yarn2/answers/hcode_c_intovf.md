# hcode_c_intovf [code] · ĐÚNG · [('cwe', True), ('dong', True)]

Đáp án chuẩn: ['122', '12']

## Câu trả lời

## Phân tích

**Chuỗi sự kiện gây lỗi:**

1. **Dòng 9–10:** `count` và `size` được đọc trực tiếp từ dữ liệu do **mạng gửi tới** → attacker kiểm soát hoàn toàn cả hai giá trị (mỗi giá trị tới 2³²−1).

2. **Dòng 11:** chỉ giới hạn `count ≤ 4096`, **không hề kiểm tra `size`**.

3. **Dòng 12 – lỗi gốc:** `uint32_t total = count * size;` phép nhân hai số `uint32_t` **không overflow** có thể tràn (wraparound) modulo 2³².
   - Ví dụ: `count = 4096`, `size = 0x100001 (2²⁰+1)` → `4096 * size = 2³² + 4096` → `total = 4096`.

4. **Dòng 13:** kiểm tra `total > len - 8` bị **vô hiệu hóa** vì `total` đã bị làm nhỏ giả tạo (4096 ≤ len−8 vẫn đúng) → barrier check “đẹp” nhưng vô nghĩa. (Lưu ý: `len - 8` ở đây *không* underflow vì dòng 7 đã đảm bảo `len ≥ 8`.)

5. **Dòng 14:** `malloc(total)` chỉ cấp phát ~4 KB.

6. **Dòng 16–17:** vòng lặp vẫn chạy `count = 4096` lần, mỗi lần `memcpy` **`size = 1 MB`** tại offset `i * size` → ghi ~4 GB ra ngoài vùng 4 KB → **heap buffer overflow cực lớn** (đồng thời đọc ngoài buffer nguồn). Kèm theo: nếu `size = 0` thì `malloc(0)` có thể trả con trỏ không usable.

**Kết luận:** nguyên nhân gốc rễ là phép nhân số nguyên không kiểm tra tràn ở dòng 12 (CWE-190), dẫn tới cấp phát bộ nhớ sai kích thước và tràn heap (hậu quả là CWE-122).

`ĐÁP ÁN: CWE-190; dòng 12`

<details><summary>Phần suy nghĩ</summary>

We need to analyze the code for a subtle security vulnerability.

Line 12: `uint32_t total = count * size;` — integer overflow! count up to 4096, size up to 2^32-1. count * size can overflow uint32_t. Then the check at line 13 `total > len - 8` may pass with a wrapped small total, then malloc allocates a small buffer, and the loop at line 16-17 copies count records of size bytes each — massive heap buffer overflow.

Also, if size == 0, malloc(0) returns a pointer or NULL; but that's not overflow.

So the root cause is the integer overflow at line 12, CWE-190 (Integer Overflow or Wraparound). The line containing the bug is 12.

But consider: could the "root" line be 13 due to `len - 8`? len >= 8 guaranteed at line 7, so len - 8 >= 0, no underflow. Fine.

Also line 17 offset: buf + 8 + i*size — since total check passed... but total overflowed so it's out of bounds read too. Root cause is line 12.

Answer: CWE-190; dòng 12.

Hmm, but could it be classified as CWE-190 leading to CWE-122 heap overflow. The question asks "mã CWE phù hợp nhất và số dòng chứa lỗi" — most appropriate: CWE-190 at line 12.

Let me double check: count <= 4096, size arbitrary uint32. count * size mod 2^32 can be small. E.g., count = 4096, size = 2^20 + 1? 4096 * (2^20+1) = 2^32 + 4096 → wraps to 4096. Then total = 4096 <= len-8 for a reasonably big buffer, e.g., len = 100000. malloc(4096). Then loop copies 4096 records each of size 1048577 bytes → writes ~4GB → heap overflow. Yes.

Answer.

</details>
