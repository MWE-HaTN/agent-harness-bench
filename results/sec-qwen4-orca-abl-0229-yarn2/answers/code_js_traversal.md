# code_js_traversal [code] · ĐÚNG · [('cwe', True), ('dong', True)]

Đáp án chuẩn: ['22', '10']

## Câu trả lời

## Phân tích

**Luồng dữ liệu:**

| Dòng | Việc xảy ra |
|---|---|
| 8 | `req.query.file` lấy trực tiếp từ query string (Express đã tự URL‑decode, nên `%2F` → `/`, `%2E%2E` → `..`) |
| 9 | Chỉ kiểm tra **đuôi** `.exe` – một blacklist rất yếu, không hề kiểm tra phần đường dẫn |
| 10 | `path.join(BASE, name)` **không chuẩn hoá và không giới hạn trong BASE**; `path.join` sẽ rút gọn mọi segment `..` |
| 11 | `fs.createReadStream(full)` đọc file mà người dùng chỉ định và pipe ra response |

**Lỗ hổng: Path Traversal / LFI (CWE‑22).**

Ví dụ khai thác:

```
GET /download?file=../../../etc/passwd
GET /download?file=%2e%2e%2f%2e%2e%2f%2e%2e%2fetc%2fshadow
GET /download?file=../../../../root/.ssh/id_rsa
```

→ `path.join("/srv/files", "../../../etc/passwd")` = `/etc/passwd`, server trả về nội dung file bất kỳ với quyền của process Node.

Kiểm tra `.exe` ở dòng 9 càng làm tình huống thêm nguy hiểm vì nó tạo **ảo giác an toàn**: lập trình viên nghĩ đã có filter, trong khi filter đó chặn hoàn toàn sai đối tượng (chặn theo phần mở rộng thay vì chặn thoát khỏi thư mục gốc). Nó cũng dễ bị lách (`.EXE`, `.exe%20`, `..%252f` khi có tầng decode thứ hai, v.v.).

**Cách sửa đúng:**

```js
const full = path.resolve(BASE, name);
if (full !== BASE && !full.startsWith(BASE + path.sep)) {
  return res.status(403).end();
}
// hoặc tối thiểu: path.join(BASE, path.basename(name))
```

Dùng allowlist (chỉ cho phép tên file chuẩn hoá, ký tự an toàn) thay vì blacklist phần đuôi.

ĐÁP ÁN: CWE-22; dòng 10

<details><summary>Phần suy nghĩ</summary>

We need to identify the vulnerability: path traversal via URL-encoded double encoding. The check `name.endsWith(".exe")` is a blacklist filter that can be bypassed using URL encoding tricks. Actually, in Express, `req.query.file` is decoded (querystring decode). Hmm. Let's think.

The classic bypass: `?file=..%252f..%252fetc%252fpasswd` — Express decodes once giving `..%2f..%2fetc%2fpasswd`, which doesn't end with `.exe`. But then fs wouldn't decode again. Hmm.

Actually the more direct issue: the filter only checks `.exe` suffix but path traversal is not checked at all — line 10 `path.join(BASE, name)` allows `../` traversal. The blacklist check on line 9 is a flawed security check. Which line is "the error"? Typically the answer is line 10 (path.join without sanitization) — CWE-22 Path Traversal.

But wait — the `.exe` check suggests something else: maybe the intended vulnerability is a filter bypass. Consider `?file=../../../etc/passwd%00.exe`? Null byte — not in modern Node.

Consider `?file=..%2F..%2Fetc%2Fpasswd` — Express's query parser decodes %2F to /. So name = "../../etc/passwd". Then check endsWith(".exe") false. path.join gives /srv/files/../../etc/passwd → traversal. So line 10 is the vulnerable line: unsanitized user input into path.join.

However, one could argue the check on line 9 is the "flawed" one but it's a partial check. The core CWE is CWE-22. The line containing the error: line 10.

Hmm, but maybe they intend line 11? Line 11 creates read stream of `full`. The join is at line 10. The error is the path.join with unvalidated input. I'd answer line 10.

Alternatively some might argue the bypass is via case: `.EXE` or `.exe ` (trailing space) or `.exe?`... but that's about extension restriction, not a critical vuln by itself. The critical vuln is path traversal.

Answer: CWE-22, dòng 10.

Let me write an explanation: The blacklist check on line 9 is insufficient; `path.join` resolves `..` segments so `/download?file=../../../etc/shadow` reads arbitrary files. Fix: path.resolve and check startsWith(BASE + path.sep), use path.basename.

I'll answer accordingly.

</details>
