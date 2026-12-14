# code_php_sqli [code] · ĐÚNG · [('cwe', True), ('dong', True)]

Đáp án chuẩn: ['89', '5']

## Câu trả lời

## Phân tích

**Dòng 3:** `$id = $_GET['id'] ?? '';` — lấy dữ liệu không tin cậy (untrusted input) từ query string, chỉ kiểm tra rỗng (dòng 4) chứ không kiểm tra kiểu/giá trị.

**Dòng 5:** `$sql = "SELECT name, price FROM products WHERE id = " . $id;` — biến này được **nối trực tiếp vào chuỗi SQL** mà không qua prepared statement hay escape. Đây chính là dòng gây lỗ hổng.

**Hậu quả:** attacker có thể gửi `?id=1 OR 1=1`, `?id=0 UNION SELECT password,2 FROM users--` … để đọc/điều khiển toàn bộ câu truy vấn (có thể dẫn tới rò rỉ dữ liệu, sửa/xóa dữ liệu nếu dùng multi-query, hoặc tấn công mù qua thời gian).

Lưu ý: `htmlspecialchars()` ở dòng 8 chỉ chống XSS ở lớp output, **không** bảo vệ được khỏi SQL Injection ở tầng truy vấn.

**CWE phù hợp nhất: CWE-89 — Improper Neutralization of Special Elements used in an SQL Command ('SQL Injection')**

**Cách sửa:**
```php
$stmt = $conn->prepare("SELECT name, price FROM products WHERE id = ?");
$stmt->bind_param("i", $id);   // ép kiểu số nguyên
$stmt->execute();
$res = $stmt->get_result();
```

ĐÁP ÁN: CWE-89; dòng 5

<details><summary>Phần suy nghĩ</summary>

The vulnerability: SQL injection via direct concatenation of $_GET['id'] into SQL query. CWE-89. The line containing the error — line 5 builds the SQL with concatenation. Line 3 is the untrusted input, but the vulnerable line is line 5. Typically answer: CWE-89; dòng 5.

</details>
