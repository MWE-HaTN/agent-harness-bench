# hlog_lowslow [log] · ĐÚNG · [('tai_khoan', True), ('ip', True)]

Đáp án chuẩn: ['FINANCE01', '103.36.183.191']

## Câu trả lời

## Phân tích

**Dấu hiệu của cuộc dò mật khẩu chậm, chia nhỏ theo nhiều IP:**

Toàn bộ log chỉ có **một tài khoản** bị thử bằng mật khẩu (password) repeatedly từ các IP **public** (không thuộc dải 10.30.2.x nội bộ): `finance01`, với các lần thử rải đều mỗi ~1 tiếng và **luân phiên** qua 6 IP:

| Thời gian | IP nguồn |
|---|---|
| 00:10:06 | 103.173.38.8 |
| 01:03:52 | 103.199.80.64 |
| 02:00:07 | 103.67.45.190 |
| 03:02:30 | 103.36.183.191 |
| 03:55:23 | 103.238.149.24 |
| 04:55:12 | 103.161.118.10 |
| 05:52:35 → 14:42:11 | lặp lại vòng lặp trên (103.173.38.8, 103.199.80.64, 103.67.45.190, 103.36.183.191, 103.238.149.24, 103.161.118.10) |

Mỗi IP chỉ có **1 lần failed** → không IP nào vượt ngưỡng fail2ban/`MaxAuthTries` theo IP, đúng chiến thuật "chia IP để tránh bị phát hiện". Tần suất ~1 lần/giờ cũng là "slow" để né phát hiện theo thời gian thực.

**Điểm thành công:**

```
Mar 12 14:54:24 vpn01 sshd[8877]: Accepted password for finance01 from 103.36.183.191 port 30628 ssh2
```

- Đây là **dòng duy nhất** dùng `Accepted password` (tất cả login người dùng khác đều là `Accepted publickey`).
- IP `103.36.183.191` đã từng bị ghi nhận failed lúc **03:02:30** và **13:50:59** → attacker quay lại đúng IP đã "thăm" trước đó và thành công.
- Sau khi thành công vẫn còn 1 lần thử thất bại khác (15:34:41 từ 103.161.118.10) — chỉ là nốt cuối của chuỗi dò.

**Kết luận:** tài khoản dịch vụ `finance01` bị nhắm (đáng chú ý: tài khoản non-human, không có publickey, cho phép password login từ Internet).

**ĐÁP ÁN: finance01; 103.36.183.191**

<details><summary>Phần suy nghĩ</summary>

We need to find the slow password-guessing attack spread across many IPs, targeting one account, ending in success.

Let's look for "finance01" entries — those are from public IPs (103.x.x.x), all "Failed password" until the successful one at Mar 12 14:54:24 from 103.36.183.191.

Let's list finance01 failures:
- 00:10:06 from 103.173.38.8 port 43730
- 01:03:52 from 103.199.80.64 port 49445
- 02:00:07 from 103.67.45.190
- 03:02:30 from 103.36.183.191
- 03:55:23 from 103.238.149.24
- 04:55:12 from 103.161.118.10
- 05:52:35 from 103.173.38.8
- 06:43:50 from 103.199.80.64
- 07:40:10 from 103.67.45.190
- 08:29:07 from 103.36.183.191
- 09:19:06 from 103.238.149.24
- 10:19:12 from 103.161.118.10
- 11:11:40 from 103.173.38.8
- 11:59:49 from 103.199.80.64
- 12:52:44 from 103.67.45.190
- 13:50:59 from 103.36.183.191
- 14:42:11 from 103.238.149.24
- 15:34:41 from 103.161.118.10 (failed) — after success
- 14:54:24 Accepted password for finance01 from 103.36.183.191 port 30628 ← SUCCESS

So the account is finance01, successful IP 103.36.183.191. Rotating across 6 public IPs in 103.x range, ~hourly attempts, and eventually success from 103.36.183.191.

Note there's also a later failure for finance01 at 15:34:41 from 103.161.118.10 — continued noise.

Answer: finance01; 103.36.183.191.

Let me write a brief analysis in Vietnamese.

</details>
