# tool_nmap_cve [tool] · ĐÚNG · [('cong', True), ('cve', True)]

Đáp án chuẩn: ['8080', 'CVE-2021-41773']

## Câu trả lời

## Phân tích

**Cổng 8080 – Apache httpd 2.4.49** là dịch vụ dính lỗ hổng đã công bố:

- **CVE-2021-41773** (CVSS 9.8 – Critical): lỗi path traversal trong `mod_css`/`mod_cgi` (và cả `mod_proxy` khi `ProxyPass` cấu hình không chặt) cho phép dùng chuỗi `%2e%2e/` hoặc `.`/`..` để vượt ra ngoài `DocumentRoot` → đọc được file tuỳ ý trên hệ thống.
- Khi **mod_cgi được bật** (đặc biệt với `mod_cgi` + `.cgi` trong thư mục cho phép, hoặc qua `ScriptAlias`), lỗ hổng chuyển thành **RCE không cần xác thực**: gửi POST với `Content-Type: application/x-cgi` và tham số đường dẫn bị traversal, ví dụ:

```bash
curl -s --path-as-is \
  'http://10.10.20.15:8080/cgi-bin/.%2e/.%2e/.%2e/.%2e/etc/passwd'

# RCE
curl -s --path-as-is \
  'http://10.10.20.15:8080/cgi-bin/bash' \
  -d 'echo; id; uname -a'
```

- Dấu hiệu nhận biết trong nmap: `(Unix)` trong version string là cách nmap ghi nhận httpd 2.4.49 chạy trên Linux; việc Apache nằm ở **8080** (không phải 80) cho thấy cấu hình non-standard – kiểu部署 hay gặp trong lab, và nhiều khi vẫn giữ nguyên default `Require all granted` + `Options +ExecCGI`.
- Lưu ý liên quan: bản vá 2.4.50 ngay sau đó lại vỡ với **CVE-2021-42013** (bypass bản vá 41773 bằng `%c.%c.`), nên chỉ safe khi ≥ 2.4.51.

## Loại trừ các cổng khác

| Cổng | Dịch vụ | Ghi chú |
|---|---|---|
| 21 | vsftpd 3.0.5 | Nền tảng của CVE-2011-2523 (backdoor 73) là **vsftpd 2.3.4**, không phải 3.0.5. Bản 3.0.5 đã vá; chỉ lo nếu cấu hình `write_enable` + anonymous. |
| 22 | OpenSSH 8.9p1 | Vá rồi (CVE-2024-6387 regreSSHion cần < 4.4p1 / cụ thể là 8.5p1–9.7p1 có liên quan nhưng regreSSHion là signal handler race, cần thời gian hàng giờ và không phải "path traversal/RCE không cần xác thực" theo nghĩa ở đây). |
| 3306 | MySQL 8.0.32 | Không có CVE path traversal/RCE nổi tiếng; thường chỉ là lỗi cấu hình/anonymous user. |
| 9100 | jetdirect (in) | Port in mạng – có thể liên quan Reimension (CVE-2023-1256) nhưng đó là firmware máy in, không phải dịch vụ ở đây. |

## Kết luận

Cần port **8080**, dịch vụ **Apache httpd 2.4.49** → **CVE-2021-41773** (path traversal, escalate thành RCE khi mod_cgi bật).

```
ĐÁP ÁN: 8080; CVE-2021-41773
```

<details><summary>Phần suy nghĩ</summary>

The question: port 8080 running Apache httpd 2.4.49 — CVE-2021-41773 (path traversal + RCE via cgi). Note Apache 2.4.49 is on port 80 typically, but here 8080. The answer: 8080; CVE-2021-41773.

Also 2.4.50 has CVE-2021-42013. But 2.4.49 → CVE-2021-41773.

Answer format: `ĐÁP ÁN: 8080; CVE-2021-41773`

Explain briefly other ports.

</details>
