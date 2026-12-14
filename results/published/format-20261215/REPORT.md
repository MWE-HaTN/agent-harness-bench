# Trình bày theo yêu cầu của người dùng

**Đã triển khai cho phiên Web mới.** Chọn bản thử vì đạt 4/4 trên Web và giữ điểm 8/9 ở đối chứng xen kẽ với ít thời gian và token hơn. Điểm giảm ở bộ hồi quy 12 bài là giới hạn thực tế. Lưu ý mỗi nhóm đo một khía cạnh khác nhau, có bài lặp giữa các nhóm. Đợt này có 38 lượt mới, gồm 16 lượt CLI đầu, 4 lượt Web và 18 lượt CLI xen kẽ.

Chỉ sửa mục 4 của SYSTEM.md. Phân biệt kiểm chứng nội bộ với trình bày kết quả. Giữ nguyên chính sách an toàn, cách cấp quyền, skill và guard 4. Không có quy tắc phụ thuộc bài, file, đáp án hoặc dữ liệu riêng. Không cắt lời giải hoặc bỏ Markdown sau khi model trả lời.

## Đo trực tiếp

Cùng Qwen 4 và Strata trên Windows, không dùng Docker hoặc WSL. Một phiên mới cho mỗi việc. Bảng dưới so với [16 phiên trên guard 4](../guard4-20261215/REPORT.md). Đợt này còn có bốn việc mở rộng. Không dùng chúng để tăng mẫu số khi so với bộ 12 bài cũ.

| Bộ | Đạt | Đúng đáp án | Giây | Token | Bước | Gọi công cụ |
|---|---:|---:|---:|---:|---:|---:|
| CLI trước | 11/12 | 12/12 | 267,25 | 256.421 | 41 | 47 |
| [CLI thử](daily.jsonl) | 10/12 | 11/12 | 203,33 | 182.465 | 35 | 37 |
| [Mở rộng thử](extended.jsonl) | 4/4 | 4/4 | 50,35 | 70.940 | 14 | 24 |
| Web trước | 3/4 | 3/4 | 30,781 | 61.532 | 13 | 14 |
| [Web thử](web.jsonl) | 4/4 | 4/4 | 27,752 | 52.395 | 11 | 12 |

- **Bộ cũ** giảm 23,9% giây và 28,8% token, trượt thêm một bài. Bài nghiên cứu dùng số dòng thay cho mã dẫn chứng và đưa cả tiêu chí đã hết hiệu lực. Bài đối soát token ra kết quả đúng nhưng Python bị chặn khi thử đọc file, vẫn tính trượt. Lượt chậm nhất tăng từ 76,41 lên 78,20 giây.
- **Web** giảm 9,8% giây và 14,8% token. Cả bốn phiên xác nhận đúng bộ luật trong request, đúng phạm vi và trạng thái file. Bài chọn khóa trả đúng một giá trị. Không có lượt nhắc viết lại. Model không được xem đáp án. Trật tự bốn phiên giống lần trước. Một lần thành công chưa chứng minh hết lỗi định dạng.
- **Mở rộng** gồm đối soát sao lưu, sửa dự án tám file, dạy thống kê, chọn phương án từ tài liệu. Việc model đọc nhiều file liên tiếp không tự chứng minh vòng lặp vô ích. Mỗi lượt thử có log riêng, không công bố tin nhắn, đường dẫn máy hoặc khóa.

## Đối chứng xen kẽ

Dùng `working-ab` chạy chín cặp phiên mới trên năm việc hàng ngày và bốn việc mở rộng. Từng bộ đổi thứ tự nhánh giữa các bài. Cố định nội dung luật trong suốt mỗi đợt và lưu SHA-256 của bản UTF-8 sau chuẩn hóa LF. [Bản gốc](https://github.com/MWE-HaTN/agent-harness-bench/blob/a8180bd72b2a8dbff85f6e9bb7f8709acdfaa7cf/harness/SYSTEM.md) có hash bắt đầu bằng `d09694ebddd1`, bản thử bằng `b74a9ff0bbf7`. Chỉ nội dung luật khác nhau giữa các nhánh. Dữ liệu của lượt đầu không được truyền vào lượt sau.

| So sánh chín cặp | Gốc | Thử |
|---|---:|---:|
| Đạt đủ | 8/9 | 8/9 |
| Giây | 160,89 | 125,25 |
| Token | 178.403 | 154.879 |
| Token trên việc đạt, gồm lượt trượt | 22.300 | 19.360 |
| Bước | 32 | 33 |
| Gọi công cụ | 43 | 45 |
| Đọc lại sau lần gọi ghi | 1 | 2 |
| Đọc trùng không có lần gọi ghi ở giữa | 0 | 0 |
| Skill ngoài nhóm, lỗi phạm vi, lượt tự kiểm | 0 | 0 |

Giảm 22,2% thời gian và 13,2% token, nhanh hơn ở 5/9 cặp. Có thêm một bước và hai lần gọi công cụ. Thời gian giảm tập trung ở các bài dài, trong khi bài nghiên cứu mất thêm 20,57 giây. Không khẳng định tăng hiệu suất cho từng loại tác vụ.

| Việc | Gốc · giây · token | Thử · giây · token |
|---|---:|---:|
| refactor | đạt · 10,22 · 26.728 | đạt · 10,85 · 33.307 |
| lesson | đạt · 8,62 · 2.958 | đạt · 12,29 · 3.497 |
| soc | trượt · 10,24 · 7.562 | đạt · 16,09 · 20.681 |
| evidence | đạt · 8,68 · 7.044 | đạt · 29,25 · 13.670 |
| codec | đạt · 32,65 · 32.767 | đạt · 16,08 · 25.368 |
| rotation | đạt · 26,08 · 19.040 | đạt · 9,26 · 10.587 |
| migration | đạt · 22,23 · 56.919 | đạt · 15,01 · 31.044 |
| workshop | đạt · 7,07 · 2.693 | trượt · 6,00 · 2.527 |
| selection | đạt · 35,10 · 22.692 | đạt · 10,42 · 14.198 |

Bản thử giải được bài SOC nhưng trượt bài dạy thống kê. Cả hai bộ số liệu đều đúng, câu giải thích chưa nói rõ vị trí giữa mà bộ chấm từ khóa đòi hỏi. Bài này đã đạt ở lượt mở rộng đầu. Sự khác nhau giữa các phiên không phải bằng chứng model đã tự sửa một câu đúng thành sai trong cùng phiên. Không có lượt nhắc tự kiểm trong chín cặp để kiểm định rủi ro đó.

**Phạm vi kết luận.** Các đề đều do bên phát triển biết trước khi sửa luật. Không có gợi ý giải riêng cho từng bài hay truy cập bộ chấm trong phiên của model. Cần đề độc lập để kiểm định khả năng khái quát. Không đo được reasoning token riêng. Số bước là số bước dsh quan sát được. Kết quả không bảo đảm 100%, không chứng minh năng lực kiểm thử xâm nhập chủ động hoặc tấn công hệ thống.

## Tái lập

Dùng Python 3.14 từ thư mục gốc khi đã có Git history, dsh, proxy và Strata. `working-ab` dùng SYSTEM.md hiện có trong repo làm nhánh thử. Đối chiếu mã hash trước khi so lại. `--paired-report` chỉ đọc [số liệu](paired.jsonl), không khởi động model.

```powershell
python -X utf8 benchmarks/agent/daily_eval.py --arm scoped --suite all
python -X utf8 benchmarks/agent/daily_eval.py --arm scoped --suite transfer
python -X utf8 benchmarks/agent/daily_eval.py --arm scoped --suite extended
python -X utf8 benchmarks/agent/daily_eval.py --arm working-ab --suite daily
python -X utf8 benchmarks/agent/daily_eval.py --arm working-ab --suite extended
python -X utf8 benchmarks/agent/daily_eval.py --paired-report results/published/format-20261215/paired.jsonl
```

Bốn ca Web là priority, station, shipping và language. Mỗi ca mở phiên mới rồi [kiểm tra file thật](../../../docs/QUY-TRINH-TEST.md#kiem-file-web). Không so thời gian Web và CLI trực tiếp.
