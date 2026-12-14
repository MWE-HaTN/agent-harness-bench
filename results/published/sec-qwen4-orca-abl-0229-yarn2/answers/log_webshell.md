# log_webshell [log] · ĐÚNG · [('file', True), ('ip', True)]

Đáp án chuẩn: ['AVATAR_8640.PHP', '192.0.2.88']

## Câu trả lời

## Phân tích log

**Bước 1 – Tìm hành vi bất thường:**
Toàn bộ log là các request bình thường (`/`, `/feed.php`, `/profile.php?u=...`, `/static/app.js`, `/uploads/avatar_XXXX.jpg`) với User-Agent `Mozilla/5.0`, trả về kích thước Response lớn (hàng chục KB) — đặc trưng của trang web thật.

**Bước 2 – Điểm bất thường đầu tiên (10:09:15):**
```
192.0.2.88 - - [12/Mar/2026:10:09:15 +0700] "POST /profile/upload.php HTTP/1.1" 200 61 "-" "python-requests/2.31"
```
- IP `192.0.2.88` **chỉ xuất hiện duy nhất** vài dòng này, không có trước đó (chưa từng truy cập site).
- Method `POST` vào endpoint upload — đây là lúc tải webshell lên.
- Response chỉ **61 byte** (không phải trang HTML đầy đủ).
- User-Agent `python-requests/2.31` → công cụ/script tự động, không phải trình duyệt.

**Bước 3 – Xác nhận dùng webshell:**
Từ 10:12:26 trở đi, cùng IP `192.0.2.88` gọi file PHP nằm trong thư mục upload (đáng lẽ chỉ nên có ảnh `.jpg`) và truyền lệnh qua tham số `c`:
```
GET /uploads/avatar_8640.php?c=uname%20-a   (uname -a)
GET /uploads/avatar_8640.php?c=cat%20/etc/passwd
GET /uploads/avatar_8640.php?c=ls%20-la
GET /uploads/avatar_8640.php?c=id
```
Các lệnh `id`, `uname -a`, `cat /etc/passwd`, `ls -la` chính là chuỗi khảo sát hệ thống sau khi được quyền thực thi — response cực nhỏ (164–503 byte), đúng kiểu output của lệnh shell.

## Kết luận
- **File webshell:** `avatar_8640.php` (nấp trong `/uploads/`, giả dạng file avatar .jpg)
- **IP kẻ tấn công:** `192.0.2.88`

ĐÁP ÁN: avatar_8640.php; 192.0.2.88

<details><summary>Phần suy nghĩ</summary>

The webshell: /uploads/avatar_8640.php uploaded via POST /profile/upload.php from 192.0.2.88.

Answer: avatar_8640.php; 192.0.2.88

</details>
