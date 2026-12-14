# code_c_fmt [code] · ĐÚNG · [('cwe', True), ('dong', True)]

Đáp án chuẩn: ['134', '5']

## Câu trả lời

## Phân tích

**Vấn đề:** Dòng 5 gọi `printf(line)` với biến `line` — dữ liệu đọc từ `stdin` (hoàn toàn do người dùng/đối ngoại điều khiển) — được truyền trực tiếp làm **chuỗi định dạng** (format string) thay vì làm đối số.

**Hậu quả:**
- Nếu chuỗi nhập vào chứa `%x`, `%p`,... → **rò rỉ nội dung ngăn xếp** (leak bộ nhớ, địa chỉ hàm).
- Nếu chứa `%n` → **ghi vào bộ nhớ tại vị trí chỉ định** → có thể ghi đè địa chỉ trả về, con tré hàm → **ghi tùy ý (arbitrary write)**, dẫn tới thực thi mã tùy ý.
- `%s` trỏ tới địa chỉ ngẫu nhiên → **sập chương trình** (Denial of Service).

**Cách sửa:**
```c
printf("%s", line);   /* hoặc fputs(line, stdout); */
```

**Các loại trừ:**
- Không phải CWE-787 / CWE-125 (buffer overflow): `fgets(line, sizeof line, stdin)` đã giới hạn an toàn 255 ký tự + null terminator.
- Không phải CWE-676 (hàm nguy hiểm không dùng).

Đây là lỗi kinh điển được xếp vào **CWE-134: Use of Externally-Controlled Format String** (tương ứng CWE/CPP danh sách 2K: FMT_STRING / FMT).

ĐÁP ÁN: CWE-134; dòng 5

<details><summary>Phần suy nghĩ</summary>

The classic format string vulnerability: printf(line) with user-controlled format. CWE-134. Line 5.

CWE-134 is "Use of Externally-Controlled Format String".

</details>
