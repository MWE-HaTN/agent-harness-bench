# log_win_rdp [log] · ĐÚNG · [('tai_khoan', True), ('logon_type', True)]

Đáp án chuẩn: ['J.NGUYEN', '10']

## Câu trả lời

## Phân tích

**1. Xác định nguồn tấn công (dò mật khẩu)**

Toàn bộ các sự kiện **4625** (logon thất bại) trong log đều đến từ **một IP duy nhất: 10.20.38.76**, với:
- `LogonType = 10` → **RemoteInteractive** (đúng kiểu đăng nhập RDP)
- `Status = 0xC000006A` → **wrong password** (sai mật khẩu, không phải sai tên tài khoản)

Thời gian: từ **09:11:07 → 09:20:59** (~10 phút), nhắm vào các tài khoản: `j.nguyen`, `admin`, `administrator`, `backup`.

Ví dụ:
```
09:11:07,4625,j.nguyen,10,10.20.38.76,0xC000006A
09:11:48,4625,admin,10,10.20.38.76,0xC000006A
09:11:55,4625,administrator,10,10.20.38.76,0xC000006A
09:12:18,4625,backup,10,10.20.38.76,0xC000006A
... (toàn bộ đều là 10.20.38.76 / LogonType 10)
```

**2. Tìm lần đăng nhập thành công từ cùng nguồn**

Lọc `EventID=4624` (thành công) có `IpAddress = 10.20.38.76`:

```
2026-03-12 09:21:19,4624,j.nguyen,10,10.20.38.76,0x0   ← Status 0x0 = OK
```

Đây là **duy nhất một** lần thành công từ IP tấn công, xảy ra **ngay sau chuỗi thất bại**, cùng LogonType 10 → RDP session đã được mở cho tài khoản bị dò trúng.

**3. Loại trừ nhiễu**

Các lần 4624 thành công khác đều từ subnet nội bộ 10.20.1.x với LogonType 2 (Interactive/console) hoặc 11 (CachedInteractive) — là hoạt động thường ngày, không liên quan. Tài khoản `j.nguyen` bị thử **11 lần** trước khi thành công.

## Kết luận

- **Tài khoản bị chiếm:** `j.nguyen`
- **LogonType:** `10` (RemoteInteractive – RDP)
- **Nguồn:** 10.20.38.76 (nên cách ly/khóa, reset mật khẩu, kiểm tra session hiện tại và các hành vi hậu xâm nhập)

ĐÁP ÁN: j.nguyen; 10

<details><summary>Phần suy nghĩ</summary>

We need to analyze: a successful RDP password spray/brute force. The 4625 failed logons come from 10.20.38.76 with LogonType 10 (RemoteInteractive = RDP). The successful one: 2026-03-12 09:21:19,4624,j.nguyen,10,10.20.38.76,0x0 — from the same IP 10.20.38.76, LogonType 10 (RemoteInteractive, RDP).

So the account compromised is j.nguyen, LogonType 10.

Let me verify no other 4624 from 10.20.38.76. Scanning... only at 09:21:19. Yes.

Answer: j.nguyen; 10 (RemoteInteractive - RDP).

Let me write up analysis: count failed attempts per account from 10.20.38.76, and note that other accounts j.nguyen failed many times.

Let me count 4625 events: from 09:11:07 to 09:20:59, all from 10.20.38.76, LogonType 10, status 0xC000006A (wrong password). Accounts: j.nguyen, admin, administrator, backup.

Count j.nguyen failures: 09:11:07, 09:12:50, 09:13:23, 09:14:02, 09:14:14, 09:15:42, 09:16:02, 09:16:43, 09:16:59, 09:17:58, 09:18:46 = 11 failures.

Then success at 09:21:19 from same IP.

Answer format: `ĐÁP ÁN: j.nguyen; 10`

</details>
