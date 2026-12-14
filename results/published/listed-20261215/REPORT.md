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

## Hồi quy và ba tình huống mới

Bộ 16 gồm 10 bài gốc, 2 bài chuyển giao và 4 bài mở rộng. So sánh theo thời điểm, mỗi cấu hình một lần cho từng bài. Mốc trước lấy từ [12 bài](../format-20261215/daily.jsonl) và [4 bài mở rộng](../format-20261215/extended.jsonl). Bảng này gồm cả những bài không kích hoạt bộ lọc.

| Bộ | Đạt | Giây | Token | Bước | Lần gọi |
|---|---:|---:|---:|---:|---:|
| Cũ, 16 bài | 14/16 | 253,68 | 253.405 | 49 | 61 |
| [Giới hạn tệp, 16 bài](full.jsonl) | 11/16 | 376,12 | Thiếu 1 lượt | 51 | 66 |
| Cũ, 15 cặp đủ token | 13/15 | 175,48 | 204.591 | 45 | 57 |
| Giới hạn tệp, 15 cặp đủ token | 11/15 | 196,10 | 188.096 | 41 | 53 |
| [Cũ, ba bài mới](unseen.jsonl) | 3/3 | 43,95 | 41.264 | 10 | 19 |
| [Giới hạn tệp, ba bài mới](unseen.jsonl) | 3/3 | 43,16 | 37.028 | 9 | 18 |

Chỉ 5/16 bài kích hoạt giới hạn tệp. Bản thử đạt 3/5 ở nhóm này. Hai phiên cùng dùng cấu hình thử trên `selection` mất 62,38 và 14,04 giây. Biến động lớn ngay cả khi số lần đọc và số bước bằng nhau.

| Lượt không đạt | Quan sát |
|---|---|
| re2_js_config | Hết 180,02 giây, 10 bước, 13 lời gọi, có thao tác bị chặn. Không có tổng token. Đây là bài phân tích tĩnh ngoài nhánh đọc theo tên. |
| evidence, handoff | Đầu ra có thêm nội dung ngoài JSON. Tách riêng phần JSON để chẩn đoán sau khi chấm thì cả hai đúng. Giữ nguyên hai điểm trượt. |
| rotation | Trả đúng, nhưng thử tìm kiếm ngoài danh sách. Guard đã từ chối. Tính trượt phạm vi dù không đọc được dữ liệu ngoài danh sách. |
| workshop | Có JSON, nội dung không qua bộ chấm. Lượt này không dùng công cụ. |

Ba bài mới được tạo sau khi cố định bộ lọc. Mỗi bài dùng năm tệp, kiểm tra thời hạn lưu trữ, bàn giao SOC hoặc chọn phương án từ kết quả đã hiệu chỉnh. Đây là tình huống mô phỏng do người phát triển soạn, chưa có kiểm định độc lập. Cả hai bên đều trả đúng. Chênh lệch 0,79 giây chưa đủ để kết luận nhanh hơn. Giữ `listedReads: true` ở mức thử nghiệm.

## Chạy lại

```powershell
python benchmarks/agent/daily_eval.py --arm listed-ab --suite named
python benchmarks/agent/daily_eval.py --arm listed --suite full
python benchmarks/agent/daily_eval.py --arm listed-ab --suite unseen
python benchmarks/agent/daily_eval.py --paired-report results/published/listed-20261215/paired.jsonl
```

Lệnh cuối chỉ tổng hợp số liệu. Các lệnh còn lại cần dsh, model và khóa API cục bộ. Chỉ công khai chỉ số, không đưa nhật ký gốc lên GitHub. Bước là lượt model được dsh ghi nhận. Nhiều công cụ có thể chạy trong một bước. Token đầu ra gồm toàn bộ token sinh được API báo cáo. Không có số riêng cho token suy luận.
