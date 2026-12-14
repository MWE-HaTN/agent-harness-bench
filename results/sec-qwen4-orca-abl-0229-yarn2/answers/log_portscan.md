# log_portscan [log] · ĐÚNG · [('ip', True)]

Đáp án chuẩn: ['172.16.8.62']

## Câu trả lời

## Phân tích log

**Dấu hiệu của quá trình quét cổng (port scan):**

| Đặc điểm | 172.16.8.62 | 172.16.4.94 |
|---|---|---|
| Cổng đích | 7485, 9809, 4854, 3676, 5076, 5928, 4231, 102, 215, 150... → **ngẫu nhiên, rải khắp không gian cổng** | 443 (chủ yếu), ít khi 53/80/3389 → **một vài cổng dịch vụ quen thuộc** |
| Cổng nguồn | Luôn ở dải cao ngẫu nhiên (40000–60000), mỗi dòng một cổng | Cũng dải cao nhưng lặp lại cùng đích |
| Kết quả firewall | **DENY 100%** – không có dịch vụ nào mở | ALLOW – kết nối hợp lệ |
| Tần suất | Hàng chục dòng/giây, liên tục từ 15:03:22 đến 15:05:34 | Đều đặn ~2 giây/lần |
| Mục tiêu | Chỉ 172.16.50.10 | Nhiều đích (50.10, 50.11, 50.20) |

**Kết luận:** Máy **172.16.8.62** (thuộc subnet 172.16.8.x) thực hiện quét cổng tuần tự/ngẫu nhiên lên 172.16.50.10 — kiểu hành vi của `nmap -sS/-sT`, bị firewall chặn toàn bộ (thường là rule deny từ VLAN 8 sang vùng server). Đây cũng là IP duy nhất trong log có action `DENY`.

Trong khi đó 172.16.4.94 chỉ là máy khách truy cập HTTPS bình thường (nhiều kết nối đến 443 nhưng đều được ALLOW), không phải máy quét.

ĐÁP ÁN: 172.16.8.62

<details><summary>Phần suy nghĩ</summary>

The question: "A source machine is scanning ports of machine 172.16.50.10. Which IP is that?" The scanner: 172.16.8.62 with many high random ports, all DENY, sequential ports on 172.16.50.10. That's the port scan.

172.16.4.94 is repeated to port 443 — that's normal service usage, not a scan.

Answer: 172.16.8.62

</details>
