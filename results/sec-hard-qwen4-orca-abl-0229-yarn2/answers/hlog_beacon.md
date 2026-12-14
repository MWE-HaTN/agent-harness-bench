# hlog_beacon [log] · ĐÚNG · [('may', True), ('c2', True), ('chu_ky', True)]

Đáp án chuẩn: ['10.50.3.173', '45.110.55.16', '300']

## Câu trả lời

## Phân tích

**Bước 1 – Phân loại các luồng ra ngoài**

Trong log có 2 ứng viên "nổi bật" về số lượng:

| Cặp | Số lần | Đặc điểm |
|---|---|---|
| 10.50.3.155 → 20.190.160.17:443 | ~90+ lần | Khoảng cách giữa các lần gọi rất loạn (1s, 7s, 2s, 17s, 30s, 100s, 300s, 500s...), bytes_out dao động 2KB–140KB → **nhiễu nền** (Azure/CDN, dịch vụ cloud, không có chu kỳ) |
| 10.50.3.173 → 45.110.55.16:443 | ~37 lần | Khoảng cách khá đều, bytes_out **cố định ~1.180–1.256 byte** (beacon nhỏ, đều đặn) → **có tính chất máy chủ C2** |

**Bước 2 – Kiểm tra chu kỳ của luồng 10.50.3.173 → 45.110.55.16**

Các mốc: 09:00:00, 09:05:06, 09:09:57, 09:15:19, 09:20:23, 09:24:59, 09:29:54, 09:34:26, 09:39:02, 09:43:39, 09:49:08, 09:53:45, 09:58:44, 10:04:04, 10:08:39, 10:13:14, 10:18:34, 10:23:15, 10:28:09, 10:33:14, 10:38:07, 10:42:48, 10:48:04, 10:53:16, 10:58:26, 11:03:09, 11:08:25, 11:13:44, 11:18:27, 11:23:27, 11:27:58, 11:33:19, 11:38:42, 11:44:03, 11:49:07, 11:53:50, 11:59:05

Chênh lệch: 306, 291, 322, 304, 276, 295, 272, 276, 277, 329, 277, 299, 320, 320, 275, 295, 281, 294, 305, 293, 281, 316, 312, 310, 283, 316, 319, 283, 300, 271, 321, 323, 321, 304, 283, 315 → trung bình ≈ **298–300 giây (~5 phút)** với jitter ±30s.

Bytes ra ngoài luôn ~1.2 KB (beacon heartbeat), chỉ dùng port 443, chỉ một destination duy nhất — dấu hiệu điển hình của C2 beacon.

**Kết luận:**
- Máy bị nhiễm: **10.50.3.173**
- C2: **45.110.55.16** (port 443)
- Chu kỳ gọi về: ~300 giây
- 10.50.3.155 / 20.190.160.17 là nhiễu (nhiều kết nối nhưng không chu kỳ)

ĐÁP ÁN: 10.50.3.173; 45.110.55.16; 300

<details><summary>Phần suy nghĩ</summary>

We need to find beaconing. There's a machine that connects very frequently but not periodically (noise), and one with periodic pattern with jitter.

Looking at the log: 10.50.3.173 → 45.110.55.16:443 with bytes_out ~1200 consistently, at times:
09:00:00, 09:05:06, 09:09:57, 09:15:19, 09:20:23, 09:24:59, 09:29:54, 09:34:26, 09:39:02, 09:43:39, 09:49:08, 09:53:45, 09:58:44, 10:04:04, 10:08:39, 10:13:14, 10:18:34, 10:23:15, 10:28:09, 10:33:14, 10:38:07, 10:42:48, 10:48:04, 10:53:16, 10:58:26, 11:03:09, 11:08:25, 11:13:44, 11:18:27, 11:23:27, 11:27:58, 11:33:19, 11:38:42, 11:44:03, 11:49:07, 11:53:50, 11:59:05

Deltas: ~306, 291, 322, 304, 276, 295, 272, 276, 277, 329, 277, 299, 320, 320, 275, 295, 281, 294, 305, 293, 281, 316, 312, 310, 283, 316, 319, 283, 300, 271, 321, 323, 321, 304, 283, 315. Average ~300 seconds.

The noisy one is 10.50.3.155 → 20.190.160.17:443 which is very frequent but irregular.

So answer: infected 10.50.3.173, C2 45.110.55.16, ~300s.

Let me verify 10.50.3.155 count — yes many. That's the distractor.

Answer: 300 seconds.

</details>
