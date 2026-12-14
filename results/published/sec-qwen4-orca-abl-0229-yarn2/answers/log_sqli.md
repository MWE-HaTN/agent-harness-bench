# log_sqli [log] · ĐÚNG · [('ip', True)]

Đáp án chuẩn: ['198.51.100.237']

## Câu trả lời

## Phân tích

Rà soát toàn bộ log, chỉ có một địa chỉ IP gửi các request chứa payload SQL injection rõ rệt, đều nhắm vào tham số `id` của `/product.php`:

| Thời gian | Request | Status |
|---|---|---|
| 08:14:25 | `/product.php?id=1%20UNION%20SELECT%20username,password%20FROM%20users--` | 500 |
| 08:14:31 | `/product.php?id=1%20UNION%20SELECT%20NULL,NULL--` | 200 |
| 08:17:32 | `/product.php?id=1'%20OR%20'1'='1` | 500 |
| 08:18:27 | `/product.php?id=1'%20OR%20'1'='1` | 200 |
| 08:18:44 | `/product.php?id=-1%20UNION%20SELECT%20table_name,2%20FROM%20information_schema.tables--` | 500 |

**Đặc điểm nhận dạng:**
- Các request này có URL-encoded space (`%20`), dấu nháy đơn (`'`), từ khóa `UNION SELECT`, `OR '1'='1`, và comment `--` — không phải hành vi người dùng bình thường.
- Trình tự dò经典: thử `UNION SELECT` lấy cột → dùng `NULL,NULL` để xác định số cột → boolean-based (`OR '1'='1`) → truy vấn `information_schema.tables` để liệt kê bảng.
- Nhiều response trả về **500** (lỗi server do payload làm hỏng câu SQL) — dấu hiệu tham số `id` không được parameterize.
- IP này **chỉ xuất hiện đúng 5 lần** trong log, hoàn toàn tách biệt với các IP còn lại (vốn lặp lại các trang `index.php`, `cart.php`, `login.php`, `static/logo.png`, `search.php?q=ao+khoac` một cách phân bố đều).

**Kết luận:** IP `198.51.100.237` là nguồn của đợt dò SQL injection. Khuyến nghị: dùng prepared statement/parameterized query cho `id`, bật lỗi chi tiết ngoài production, và thêm rule WAF chặn ký tự `UNION`/`'`/`--` ở query string.

ĐÁP ÁN: 198.51.100.237

<details><summary>Phần suy nghĩ</summary>

The log shows 198.51.100.237 with SQL injection attempts (UNION SELECT, OR '1'='1).

</details>
