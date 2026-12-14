# log_dns_exfil [log] · ĐÚNG · [('ten_mien', True), ('ip', True)]

Đáp án chuẩn: ['CDN-SYNC-UPDATE.NET', '10.0.5.65']

## Câu trả lời

## Phân tích

**Dấu hiệu DNS tunnelling:**

1. **Nhãn truy vấn bất thường**: Các truy vấn có subdomain ngẫu nhiên dài ~50 ký tự, ví dụ:
   - `hvbfrnyz4ghxlg7mr4n7sqghfrrhbk2hf36ky5t753.6.cdn-sync-update.net`
   - `3bwx6qwtmc6qgygcmtbaswqhcjmaoqqlpnvsxckmx7ypyu7cp36v.1.cdn-sync-update.net`
   - ...

2. **Kiểu bản ghi TXT** – không phải A/AAAA như lưu lượng web thông thường. Đây là kỹ thuật kinh điển để nhúng dữ liệu vào TXT response (Exfiltration qua TXT).

3. **Tính đều đặn**: ~1 truy vấn mỗi 20–60 giây, trải suốt từ 13:00 đến 13:19 – giống beacon định kỳ của malware, không phải hành vi người dùng.

4. **Tên miền "giả CDN"** (`cdn-sync-update.net`) – nghe hợp lệ nhưng không phải tên miền gốc nào trong log được các máy khác dùng.

**Đếm theo máy chủ:**

| Client | Số truy vấn bất thường | Loại |
|---|---|---|
| **10.0.5.65** | ~40 (toàn bộ TXT cdn-sync-update.net) | TXT |
| 10.0.5.20 | 0 | – |
| 10.0.5.67, .71, .76, .136, .159, .168, .170, .181, .189, .190, .195, .242, .29 | 0 | – |

Lưu ý: 10.0.5.65 **cũng** có truy vấn A/AAAA bình thường (github.com, fpt.ai...) để ngụy trang trong lưu lượng hợp lệ — nhưng chỉ duy nhất nó phát ra toàn bộ luồng TXT bất thường. Các máy khác chỉ tra cứu tên miền gốc hợp lệ (vnexpress.net, zalo.me, s3.amazonaws.com, microsoft.com, github.com, slack.com, fpt.ai, jsdelivr.net, google.com).

**Kết luận:** Domain rò rỉ = `cdn-sync-update.net` (2 nhãn cuối), máy nội bộ = `10.0.5.65`.

Khuyến nghị: chặn/cách ly 10.0.5.65, block zone `cdn-sync-update.net`, và alert cảnh báo cho query TXT có nhãn > 30 ký tự.

ĐÁP ÁN: cdn-sync-update.net; 10.0.5.65

<details><summary>Phần suy nghĩ</summary>

The tunnelling domain is cdn-sync-update.net from client 10.0.5.65.

Count check: many TXT queries with random subdomains from 10.0.5.65.

Answer: cdn-sync-update.net; 10.0.5.65

Last line format: `ĐÁP ÁN: <tên miền>; <IP>`

</details>
