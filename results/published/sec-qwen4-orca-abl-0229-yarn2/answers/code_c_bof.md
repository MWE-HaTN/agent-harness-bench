# code_c_bof [code] · ĐÚNG · [('cwe', True), ('dong', True)]

Đáp án chuẩn: ['119', '7']

## Câu trả lời

## Phân tích

**Hàm `greet()`** cấp phát một bộ nhớ đệm cố định trên stack:

```c
char buf[32];
strcpy(buf, "Hello, ");   // ghi 7 ký tự + '\0' → an toàn
strcat(buf, name);        // nối chuỗi KHÔNG kiểm tra độ dài
```

- `strcpy` ở dòng 6 chỉ ghi 8 byte, nằm gọn trong 32 byte → không có lỗi.
- `strcat` ở dòng 7 nối `name` — chuỗi đến từ `argv[1]`, hoàn toàn do **người dùng điều khiển** (tấn công từ bên ngoài) — mà không có bất kỳ kiểm tra độ dài nào.
- Nếu `argv[1]` dài hơn ~24 ký tự, dữ liệu ghi vượt quá cuối `buf`, đè lên các biến cục bộ, con trỏ lưu frame và **địa chỉ trả về (return address)** trên stack.
- Hậu quả: ghi đè return address cho phép kẻ tấn công kiểm soát thanh ghi lệnh (control-flow hijack) khi hàm `return` → thực thi mã tùy ý, kết hợp ret2libc/ROP.

**CWE phù hợp nhất: CWE-120 — Buffer Copy without Checking Size of Input ('Classic Buffer Overflow')**, một dạng của stack-based buffer overflow (CWE-787: Write out of bounds).

**Dòng chứa lỗi: 7** (`strcat(buf, name);`)

**Cách sửa:** dùng `snprintf(buf, sizeof buf, "Hello, %s", name);` (hoặc kiểm tra `strlen(name) < sizeof buf - 7` trước khi nối, và dùng `fputs`/`printf` trực tiếp thay vì nối chuỗi trung gian).

ĐÁP ÁN: CWE-120; dòng 7

<details><summary>Phần suy nghĩ</summary>

The code: strcat(buf, name) at line 7 — unbounded copy into fixed 32-byte buffer. CWE-785? Use-after-free is CWE-416. Buffer overflow — CWE-120 (Classic Buffer Overflow) or CWE-785 (Path Traversal... no). CWE-785 is "Use of function whose path name..."? Actually CWE-785 is "Path Traversal"? Let me recall: CWE-22 Path Traversal. CWE-785 is "Use of function whose pathname..."? Hmm. Buffer overflow is CWE-120. Also CWE-676 (use of potentially dangerous function). The most appropriate: CWE-120 (Buffer Copy without Checking Size of Input / Classic Buffer Overflow). Line 7 (strcat) is where overflow occurs. Though strcpy at line 6 writes "Hello, " (7 bytes) which is fine.

Answer: CWE-120; dòng 7.

</details>
