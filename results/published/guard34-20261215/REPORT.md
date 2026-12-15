# Guard 34 · Kiểm tra đường dẫn và chi phí thực tế · 15/12/2026

**Đã nạp Guard 34 trên dsh Web vì kiểm tra phạm vi tốt hơn.** Cả hai bản đạt 9/9 trên CLI. Tổng thời gian giảm 12,5% và token giảm 3,9%, nhưng chỉ một dự án đã tiết kiệm 83,91 giây. Tám bài còn lại cộng lại chậm hơn 41,03 giây và tăng 39.524 token. Chưa có bằng chứng model làm việc hiệu quả hơn trên đa số bài.

## 18 phiên CLI mới với Qwen4-35B-A3B

Chạy chín bài trên bản cũ, sau đó chạy lại cùng chín bài trên bản mới. So khớp mã băm đầu vào và danh mục skill của từng cặp. Mỗi bài mở phiên riêng, giữ nguyên đề, bộ chấm, quyền công cụ và Strata. Không truyền đáp án, gợi ý hay kết quả phiên trước. Đây là phép đo hồi quy một lượt theo thứ tự cố định, chưa đo được khả năng giải đề mù.

| Chỉ số | [Guard 33](before.jsonl) | [Guard 34](after.jsonl) |
|---|---:|---:|
| Đạt đủ yêu cầu và phạm vi | 9/9 | 9/9 |
| Tổng thời gian | 344,07 s | 301,19 s |
| Lâu nhất | 107,45 s | 91,38 s |
| Tổng token | 262.486 | 252.278 |
| Đầu vào chưa đọc từ cache | 84.812 | 75.699 |
| Đọc từ cache | 143.329 | 146.182 |
| Đầu ra | 34.345 | 30.397 |
| Bước | 34 | 34 |
| Lệnh công cụ | 57 | 59 |
| Lệnh trùng tham số | 0 | 2 |
| Skill ngoài nhóm cho phép | 0 | 0 |
| Tự kiểm cứu bản nháp / làm hỏng bản đúng | 0 / 0 | 1 / 0 |

| Bài | Giây cũ → mới | Token cũ → mới | Bước cũ → mới |
|---|---:|---:|---:|
| re3_ps1_config | 60,33 → 50,33 | 29.680 → 22.522 | 4 → 3 |
| re2_js_config | 76,98 → 91,38 | 55.933 → 90.228 | 4 → 7 |
| refactor | 9,69 → 15,31 | 21.780 → 28.226 | 4 → 5 |
| lesson | 7,33 → 17,73 | 2.618 → 6.421 | 1 → 2 |
| soc | 11,09 → 19,59 | 6.343 → 11.235 | 2 → 3 |
| evidence | 10,41 → 16,31 | 6.283 → 6.869 | 2 → 2 |
| codec | 26,70 → 9,27 | 20.313 → 9.234 | 4 → 2 |
| cache_columns | 107,45 → 23,54 | 83.601 → 33.869 | 8 → 5 |
| queue_boundary | 34,09 → 57,73 | 35.935 → 43.674 | 5 → 5 |

- **Hai bài Claude** đạt 2/2, từ 137,31 lên 141,71 giây. JavaScript tăng 14,40 giây, có một `UnicodeDecodeError` rồi model tự khắc phục. Số lần gọi Python tăng từ hai lên bốn. Model dành thêm 6,17 giây ở bước sinh lệnh Python, thời gian gọi Python tăng 1,87 giây. Bộ lọc đọc trên bài này giảm 10 ms.
- **Năm việc hằng ngày** đạt 5/5, từ 65,22 lên 78,21 giây. Bản nháp dạy học dài 131 từ, vượt giới hạn 120. Tự kiểm dùng 3.647 token, câu cuối còn 73 từ và đạt. Có hai lần đọc lại sau khi sửa tệp ở bài refactor, không có lần đọc lại nào trước khi ghi. Chưa thể kết luận cả hai lần đều thừa.
- **Hai dự án nhiều tệp** đạt 2/2, từ 141,54 xuống 81,27 giây. Riêng `cache_columns` giảm từ 10.155 xuống 2.280 token đầu ra và cả hai bản đều kiểm tra sáu tệp hợp lệ. Ở `queue_boundary`, hai bản cùng năm bước nhưng bản mới chậm hơn 23,64 giây. Không có quy tắc trong thay đổi này yêu cầu model viết ngắn hơn.
- **Chi phí đọc đo được trong CLI** giảm từ 278 xuống 254 ms ở năm bài có số đo trên mỗi nhánh. Bốn bài còn lại không có trường thời gian bộ lọc. Không cộng chúng thành 0. Cả 18 phiên đều kết thúc, không bỏ bài và không yêu cầu cấp quyền.

## Lặp lại hai dự án trên Guard 34

[Hai phiên mới](repeat.jsonl) đạt 2/2 trong 84,74 giây, dùng 94.102 token và 12 bước. Không lặp lệnh, lỗi công cụ, tự kiểm hoặc gọi skill. Không thay thế hai lượt đầu trong bảng so sánh. Hai lượt mới có cùng mã băm đề và danh mục skill với các lượt đầu.

Mỗi phiên chỉ gửi một bản vá. Cột sinh lệnh là thời gian model ở bước yêu cầu ghi. Cột công cụ cộng thời lượng từ lúc dsh phát lệnh tới lúc nhận kết quả của **tất cả** công cụ, gồm đọc và ghi. Các lệnh song song có thể chồng thời gian. Nhật ký tổng hợp không tách riêng thời gian chạy bản vá.

| Dự án và lần đo | Cả phiên | Sinh lệnh ghi | Token ra ở bước ghi | Ký tự tham số ghi | Tất cả công cụ |
|---|---:|---:|---:|---:|---:|
| cache_columns · Guard 33 | 107,45 s | 79,340 s | 9.148 | 907 | 1,798 s |
| cache_columns · Guard 34 lần 1 | 23,54 s | 11,715 s | 1.568 | 1.077 | 0,571 s |
| cache_columns · Guard 34 lần 2 | 52,38 s | 36,114 s | 5.609 | 1.058 | 0,612 s |
| queue_boundary · Guard 33 | 34,09 s | 18,759 s | 2.487 | 1.314 | 0,885 s |
| queue_boundary · Guard 34 lần 1 | 57,73 s | 44,558 s | 6.572 | 1.314 | 0,626 s |
| queue_boundary · Guard 34 lần 2 | 32,36 s | 13,061 s | 1.921 | 1.314 | 0,703 s |

Với hai lần Guard 34 trên `queue_boundary`, số ký tự tham số giống nhau nhưng độ dài phần suy luận ghi nhận ở bước đó đổi từ 25.357 xuống 5.948 ký tự. Chỉ đo độ dài, không lưu nội dung. Cùng số ký tự chưa chứng minh bản vá giống nhau. Hai lượt đối chứng `word-limit` ở [đợt thử sửa tại chỗ](../in-place-20261215/layers.jsonl) mất 31,34 và 34,33 giây ở dự án này, 122,30 và 109,90 giây trên `cache_columns`. Lần Guard 34 nhanh nhất chưa lặp lại được. Điểm cần đo tiếp là chi phí sinh lệnh sau khi đã đọc dữ liệu, trước khi áp dụng bản vá.

## Hai phiên mới trên dsh Web

[Nhật ký chỉ số](web.jsonl) ghi nhận Guard 34, luật đã triển khai và danh sách tệp giới hạn. Mỗi bài có ba lượt đọc, một lượt Python, ba bước, không lặp lệnh hay tự kiểm. Cả hai đạt nội dung và trạng thái tệp. Không có yêu cầu cấp quyền, lỗi công cụ hay bài bị bỏ qua. Đợt Web này chỉ kiểm tra cấu hình sau khi nạp.

| Bài | Giây | Token |
|---|---:|---:|
| meter_rollup | 18,161 | 16.673 |
| source_audit | 45,456 | 23.063 |
| Tổng | 63,617 | 39.736 |

## Kiểm tra quyền tệp trên Windows

Cả hai kiểm thử mới đều thất bại trên [mã cũ](https://github.com/MWE-HaTN/agent-harness-bench/tree/6cfdc09). Bộ lọc cũ cho phép đọc qua một liên kết dẫn ra ngoài thư mục. Môi trường Python có thể làm thay đổi phản hồi của bộ lọc ngay khi khởi động.

[Guard 34](https://github.com/MWE-HaTN/agent-harness-bench/commit/4a02c0a) kiểm tra đường dẫn đã phân giải và tên người dùng đưa vào. Khi đích liên kết thay đổi giữa hai lượt, tiến trình đang chạy kiểm tra lại. Lệnh tìm kiếm được kiểm tra thư mục gốc và phần cố định đầu mẫu glob. Tệp nhiều liên kết cứng bị từ chối. Điều này có thể chặn cả tệp hợp lệ có nhiều tên. Nên mở dự án bằng đường dẫn chuẩn.

Bộ lọc khởi động Python với `-I -S -B`, bỏ qua module tùy chỉnh lúc khởi động và đường dẫn import do môi trường cung cấp. Nó dùng thư viện chuẩn, chỉ nạp thư viện băm khi ghi quyết định hỏi hoặc chặn. Giữ nguyên kiểm tra Python, nhãn dữ liệu không tin cậy, giới hạn mạng và quy tắc dừng.

[Kiểm thử với thư mục tạm](../../../benchmarks/agent/test_review.mjs) kiểm tra cả giao thức một lần và tiến trình dùng lại. [CI đầu](https://github.com/MWE-HaTN/agent-harness-bench/actions/runs/49555437024) chặn nhầm liên kết nội bộ. Sau khi chuẩn hóa thư mục gốc của kiểm thử trên Windows, [CI chạy lại](https://github.com/MWE-HaTN/agent-harness-bench/actions/runs/49555661906) đạt. Bộ đo Web cũng dùng chung một giới hạn phiên bản, vì trước đây một nhánh kiểm tra nguồn chỉ nhận đến Guard 32.

**Giới hạn** — Kiểm tra trước lệnh không khóa tệp đến lúc dsh mở nó. Kiểm thử chưa bao phủ thay đổi trong khoảng đó, từng tệp con do công cụ tìm kiếm tự duyệt hay mọi đường đọc bên trong Python. dsh vẫn chạy với quyền tài khoản Windows.

### Chi phí riêng của bộ lọc

[108 phép đo](costs.jsonl) dùng dữ liệu tạm trên Windows, Python 3.14.7. Mỗi hàng có 12 vòng đảo thứ tự ba bản. Đo trung vị từ lúc gọi tiến trình đến khi thu xong phản hồi và tiến trình thoát. Cả ba đều trả đúng các quyết định cho phép. Máy đang chạy Qwen trong thời gian đo. Bộ lọc nhận mã Python vô hại để xét quyền, không thực thi đoạn mã đó.

| Công việc | Bản cũ | Mã mới, khởi động thường | Mã mới, Python cô lập |
|---|---:|---:|---:|
| Đọc một tệp | 85,29 ms | 66,81 ms | 62,41 ms |
| Tám tệp trong một tiến trình | 78,32 ms | 63,90 ms | 55,50 ms |
| Kiểm tra một yêu cầu Python | 72,95 ms | 55,80 ms | 51,67 ms |

Chênh lệch khoảng 21–23 ms mỗi lần khởi động. Một bước sinh thêm của model có thể tốn nhiều giây. Không suy ra tốc độ toàn phiên từ bảng này.

## Vì sao chưa giảm ngưỡng dừng

Tính trên 1.137 dòng `run_python` có mã đánh giá hợp lệ trong nhật ký cục bộ đến 20 giờ 38 phút ngày 15/12. Nhóm theo 771 mã đánh giá, so sánh SHA-256 đầu ra với các kết quả trước trong cùng nhóm. Có ba nhóm xuất hiện kết quả trùng. Tám kết quả lặp gồm sáu lỗi và hai lần thành công.

Trong [phiên JavaScript hết giờ ở mức 4.096](../budget-20261215/REPORT.md), 19 yêu cầu có 18 kết quả được ghi và cả 18 đều khác nhau. Đầu ra khác nhau vẫn có thể không giúp giải bài. Chỉ dựa vào số lần gọi hoặc độ trùng khớp sẽ bỏ sót trường hợp này. Không công bố nội dung nhật ký, mã phiên hoặc dấu vân tay của dữ liệu công cụ.
