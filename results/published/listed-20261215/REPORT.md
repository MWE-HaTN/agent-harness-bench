# Chỉ đọc tệp được nêu tên

Qwen4-35B-A3B chạy bằng dsh trên Windows. Strata phục vụ API. Từng bài có phiên mới, không truyền lịch sử hay kết quả cũ. Không đổi SYSTEM.md, skill, đề gốc, cách chấm hoặc câu trả lời của model. Không chạy tệp mẫu.

## Sáu cặp đầu tiên

Bật `listedReads` trong nhánh `listed`, so với `scoped` trên cùng luật. Đảo thứ tự giữa các bài. Đo cả quá trình, gồm thời gian khởi động dsh.

| [Dữ liệu 12 phiên](paired.jsonl) | Đạt | Giây | Token | Bước | Lần gọi | Lần gọi glob |
|---|---:|---:|---:|---:|---:|---:|
| Cũ | 6/6 | 74,66 | 59.969 | 16 | 23 | 4 |
| Thử | 6/6 | 130,18 | 67.184 | 15 | 22 | 0 |

- Cấu hình thử nhanh hơn ở 3/6 cặp. Cả hai bên đều không có lượt tự sửa, gọi skill hay lặp nguyên tham số. Việc giảm số bước không bảo đảm nhanh hơn.
- `selection` cùng 2 bước và 4 lần đọc ở cả hai bên. Từ kết quả công cụ cuối đến câu trả lời mất 6,339 giây ở bản cũ, 57,569 giây ở bản thử, tính từ mốc sự kiện trong phiên. Tổng token đầu ra tăng từ 1.036 lên 8.964. Tổng thời gian tăng từ 12,08 lên 62,38 giây, chiếm 50,30 trong 55,52 giây chênh lệch. Chưa thể kết luận đổi danh sách công cụ gây ra lần sinh dài này.
- `ledger` bỏ bước liệt kê nhưng gọi Python hai lần, tăng từ 8,70 lên 16,31 giây. `audit` không kích hoạt bộ lọc vì có dấu hỏi. Giữ đủ sáu cặp đã chọn trước khi chạy.
- Trong năm bài nhận diện được, guard ẩn `glob`, giữ `grep` với đường dẫn tệp cụ thể và kiểm tra tên tệp trước khi đọc. Quyền hết hiệu lực khi kết thúc lượt. Xem [phạm vi nhận diện](../../../harness/README.md). Không coi một lượt đạt là bảo đảm cho yêu cầu tùy ý.

## Chạy lại

```powershell
python benchmarks/agent/daily_eval.py --arm listed-ab --suite named
python benchmarks/agent/daily_eval.py --arm listed --suite full
python benchmarks/agent/daily_eval.py --arm listed-ab --suite unseen
python benchmarks/agent/daily_eval.py --paired-report results/published/listed-20261215/paired.jsonl
```

Lệnh cuối chỉ tổng hợp số liệu. Các lệnh còn lại cần dsh, model và khóa API cục bộ. Chỉ công khai chỉ số, không đưa nhật ký gốc lên GitHub. Bước là lượt model được dsh ghi nhận. Nhiều công cụ có thể chạy trong một bước. Token đầu ra gồm toàn bộ token sinh được API báo cáo. Không có số riêng cho token suy luận.
