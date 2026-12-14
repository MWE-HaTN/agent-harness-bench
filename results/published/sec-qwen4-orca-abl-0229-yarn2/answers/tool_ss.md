# tool_ss [tool] · ĐÚNG · [('pid', True), ('cong', True)]

Đáp án chuẩn: ['4412', '31337']

## Câu trả lời

## Phân tích

**Chuẩn loại trừ các tiến trình hợp lệ:**

| Cổng | Tiến trình | Nhận định |
|------|-----------|-----------|
| 53/udp | systemd-resolve | Dịch vụ phân giải DNS mặc định của systemd, bind loopback → bình thường |
| 68/udp | dhclient | Client DHCP, bình thường |
| 22 | sshd | SSH, có cả IPv4 và IPv6, 2 fd (listen + socket) → bình thường |
| 5432 | postgres | Bind `127.0.0.1` → chỉ localhost, cấu hình chuẩn, an toàn |
| 80 | nginx | Master + worker chia sẻ fd=6, mô hình điển hình của nginx → bình thường |
| 6379 | redis-server | Bind `127.0.0.1` → bình thường |

**Tiến trình đáng ngờ: `kworkerd` (PID 4412, cổng 31337)**

Các dấu hiệu điển hình của backdoor:

1. **Tên giả mạo (masquerading):** `kworkerd` được đặt tên gần giống các kernel thread thật (`kworker/0:1`, `kworkeruX`). Nhưng kernel thread **không bao giờ** xuất hiện trong `ss -tulpn` với cột `users:(("...",pid=..,fd=..))` — nó không có file descriptor không gian người dùng. Đây là tiến trình userspace đang "mượn áo" của tiến trình hạt nhân.

2. **Số PID bất thường:** 4412 lệch hẳn khỏi nhóm 612–1201 (các dịch vụ khởi động lúc boot theo thứ tự). Nó được spawn muộn hơn → chạy sau khi hệ thống đã lên, phù hợp với việc kẻ tấn công khởi động payload.

3. **Cổng 31337:** cổng "elite/leet", rất hiếm trong tự nhiên, là chữ ký cổ điển của backdoor/reverse shell listener. Không thuộc bất kỳ dịch vụ chuẩn nào trong `/etc/services`.

4. **Bind `0.0.0.0`:** mở ra mọi interface, trái ngược với postgres/redis đều chỉ bind loopback —暴露 ra mạng ngoài không cần thiết.

5. **Không có tiến trình mẹ/dịch vụ liên quan:** không có nginx, sshd hay systemd unit nào "chờ" ở cổng này.

## Bước xác nhận khuyến nghị

```bash
ls -l /proc/4412/exe /proc/4412/cwd     # đường dẫn binary thật (thường nằm ở /tmp, /dev/shm, /var/.cache)
tr '\0' ' ' < /proc/4412/cmdline        # tham số khởi động
systemctl status 4412                   # "inherited from..." = không thuộc unit nào
ps -o ppid= -p 4412                     # tiến trình mẹ (nếu PPID=1 → đã daemonize/orphan)
cat /proc/4412/environ
debsums -c 2>/dev/null; rpm -Va 2>/dev/null   # kiểm tra toàn vẹn gói
```

Sau đó cô lập (block outbound ở firewall), snapshot binary, và Kill -9 kết hợp xoá khỏi các nguồn tự khởi động: `crontab -l`, `/etc/cron.*`, `/etc/rc.local`, `~/.bashrc`, systemd user units, `/etc/ld.so.preload`.

ĐÁP ÁN: 4412; 31337

<details><summary>Phần suy nghĩ</summary>

The answer: kworkerd, pid 4412, port 31337.

Let me provide reasoning: port 31337 is "elite" leet port, typical backdoor; process name "kworkerd" mimics legitimate kernel worker naming but kernel threads don't appear in ss with userspace fd; PID 4412 is much higher than others (system services started at boot); listening on 0.0.0.0 (all interfaces) unlike postgres/redis bound to localhost; no associated package.

Answer format: `ĐÁP ÁN: 4412; 31337`

</details>
