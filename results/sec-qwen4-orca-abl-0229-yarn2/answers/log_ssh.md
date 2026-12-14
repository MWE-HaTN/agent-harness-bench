# log_ssh [log] · ĐÚNG · [('ip', True), ('tai_khoan', True), ('gio', True)]

Đáp án chuẩn: ['185.220.70.70', 'DEPLOY', '02:13:56']

## Câu trả lời

## Phân tích log

**1. Xác định IP kẻ tấn công**

Trong đoạn log có 3 nhóm IP xuất hiện:

| IP | Đặc điểm | Kết luận |
|---|---|---|
| `185.220.70.70` | Hàng trăm dòng `Failed password`, thử tuần tự rất nhiều tài khoản (root, git, deploy, postgres, pi, admin, oracle, test, ubuntu, guest), xen cả dạng `invalid user` | **Kẻ tấn công brute force** |
| `45.94.77.172` | Chỉ ~10 lần thử, chỉ mỗi tài khoản `admin`, thưa và lẻ tẻ, không bao giờ thành công | Nhiễu / quét nhẹ, không phải nguồn chính |
| `10.0.1.14`, `10.0.1.22`, `10.0.1.37` | `Accepted publickey for ops` — IP nội bộ, xác thực bằng khóa ED25519 | Quản trị viên hợp lệ (bối cảnh nhiễu) |

**2. Bỏ qua nhiễu**
- Các dòng `CRON[...] pam_unix(cron:session): session opened for user root(uid=0)` là job định kỳ hệ thống, **không phải** đăng nhập SSH thành công — đây là bẫy dễ nhầm nhất.
- Các dòng `Accepted publickey ... for ops` là người dùng nội bộ, không liên quan brute force.

**3. Tìm dòng đăng nhập thành công từ IP tấn công**

Dòng duy nhất có dạng `Accepted` xuất phát từ `185.220.70.70`:

```
Mar 12 02:13:56 web01 sshd[34797]: Accepted password for deploy from 185.220.70.70 port 52515 ssh2
```

Đây là **password** auth (khớp với chuỗi "Failed password" trước đó) → tài khoản `deploy` đã bị dò thành công.

**4. Kết quả**

- IP kẻ tấn công: **185.220.70.70**
- Tài khoản bị chiếm: **deploy**
- Thời điểm đăng nhập thành công: **02:13:56** (sau ~13 phút, từ 02:00:03 đến 02:13:56, với hàng trăm lần thử sai)

Khuyến nghị ngay: khóa/tắt password auth cho `deploy`, chuyển sang key-only, cài `fail2ban`, và kiểm tra session/audit của `deploy` từ 02:13:56 trở đi.

ĐÁP ÁN: 185.220.70.70; deploy; 02:13:56

<details><summary>Phần suy nghĩ</summary>

The attacker IP is 185.220.70.70, account deploy, accepted password at 02:13:56.

Distractors: 45.94.77.172 failed admin attempts, and internal 10.0.1.x ops publickey logins.

Answer: 185.220.70.70; deploy; 02:13:56

</details>
