# Chỉ đọc tệp được nêu tên

**Giữ guard 6 trên Web với `listedReads: direct`.** Ưu tiên đúng phạm vi và kết quả. Một lượt 16/16, chậm hơn và tốn nhiều token hơn mốc 14/16. Chưa đạt mục tiêu tối ưu đồng thời. Đợt này gồm 34 lượt với bản đầu và đối chứng, 22 lượt CLI tiếp theo và 3 lượt Web. Có nhiều lần đo trên cùng đề.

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

## Lần thử thứ hai

Sau khi một lượt `rotation` bị chặn, thêm `listedReads: direct` (nhánh `bounded`). Trong cùng điều kiện, ẩn thêm `grep` trừ khi phát hiện yêu cầu tìm hoặc lọc nội dung. Cả hai nhánh giữ nguyên công cụ tính toán cách ly. Không thêm lời nhắc. Lưu ý cách nhận diện chỉ dựa vào câu chữ và không hiểu mọi yêu cầu.

| Cấu hình | Đạt | Giây | Token | Bước | Lần gọi |
|---|---:|---:|---:|---:|---:|
| Cũ, 16 bài | 14/16 | 253,68 | 253.405 | 49 | 61 |
| [Đọc trực tiếp, 16 bài](bounded.jsonl) | 16/16 | 377,51 | 465.906 | 55 | 65 |
| Cũ, 5 bài được lọc | 3/5 | 65,82 | 69.942 | 18 | 25 |
| Giữ grep, 5 bài được lọc | 3/5 | 65,13 | 57.070 | 15 | 21 |
| Đọc trực tiếp, 5 bài được lọc | 5/5 | 80,61 | 61.051 | 16 | 22 |

Năm bài là soc, evidence, ledger, rotation và selection. So với mốc cũ, đọc trực tiếp giảm 12,7% token và bớt hai bước trong nhóm này nhưng chậm hơn 22,5%. Riêng selection gọi Python hai lần trước khi đọc bốn tệp, tốn 25,70 giây. Không có lượt bị chặn, gọi skill không liên quan hay nhắc viết lại trong 16 phiên. Một lệnh tìm kiếm cùng tham số lặp lại sau khi sửa mã ở migration. Không ghi nhận lần đọc trùng tham số. Có một kết quả công cụ báo lỗi ở bài phân tích tĩnh đã hoàn thành.

**Vì sao tổng token tăng mạnh?** Riêng re2_js_config tăng từ 48.814 lên 267.407 token, thời gian từ 78,20 lên 161,69 giây. Bài này không dùng bộ lọc mới. Loại cùng bài ấy ở cả hai phía để chẩn đoán, 15 bài còn lại giảm từ 204.591 xuống 198.499 token nhưng tăng từ 175,48 lên 215,82 giây. Giữ nguyên toàn bộ 16 lượt khi kết luận.

| Thành phần trên 12 bước của re2_js_config | Token |
|---|---:|
| Đọc lại từ cache theo bộ đếm dsh | 227.821 |
| Đầu vào còn lại | 15.246 |
| Sinh đầu ra | 24.340 |
| Tổng | 267.407 |

Đây là lượng token cộng dồn qua mọi lần gọi, không thể quy thẳng ra chi phí tiền hay lượng tính toán mới. Các trường `main_cache_read`, `main_input_excluding_cache_reads`, `main_total` chỉ có khi từng bước đủ bộ đếm và cộng khớp tổng. Lấy được cho 15/16 phiên, riêng selection thiếu dữ liệu chi tiết trước khi xóa workspace tạm. Giữ nguyên tổng token chuẩn của cả 16. Không coi thiếu dữ liệu là 0.

### Đối chứng lại trên ba bài năm tệp

| [Sáu phiên xen kẽ](bounded-pairs.jsonl) | Đạt | Giây | Token | Bước | Lần gọi |
|---|---:|---:|---:|---:|---:|
| Cũ | 3/3 | 33,05 | 26.862 | 7 | 16 |
| Đọc trực tiếp | 3/3 | 46,08 | 28.067 | 7 | 16 |

Bản đọc trực tiếp chậm hơn ở cả ba cặp, tăng 4,5% token. Cùng số bước và lần gọi. Ba tình huống này đã dùng khi kiểm tra bản đầu, nên đây là phép đo lặp. Không lấy lượt tốt nhất của mỗi cấu hình rồi ghép thành một kết quả.

### Kiểm tra trên dsh Web

[Ba phiên Web mới](web.jsonl) đạt 3/3 trong 31,753 giây với 32.978 token, 7 bước và 16 lần gọi công cụ. Trên trình duyệt, chọn phiên mới cho từng tình huống trong [listed_case](../../../benchmarks/agent/daily_cases.py). Tên tệp được thêm tiền tố ngẫu nhiên riêng mỗi phiên để tránh trùng dữ liệu trong workspace. Đối chiếu phiên với câu hỏi, bản SYSTEM và sự kiện nhận diện danh sách tệp. Kiểm tra đường dẫn từng lượt đọc, nội dung đầu vào giữ nguyên và chấm nguyên văn câu trả lời. Không có skill, nhắc viết lại hay lỗi công cụ. Đo từ đầu đến cuối lượt trên Web, không cộng thời gian mở trình duyệt. CLI bao gồm khởi động dsh nên không so trực tiếp hai số thời gian.

Lựa chọn này đánh đổi thời gian lấy giới hạn đọc rõ ràng hơn và kết quả tốt ở năm bài có tác động. Các bài phân tích tĩnh, dạy học, sửa mã không kích hoạt giới hạn mới. Không quy mọi thay đổi trên 16 bài cho thử nghiệm này. Chưa có chứng cứ về độ chính xác tuyệt đối hoặc hiệu quả trên dự án thực tế ngoài mẫu.

## Chạy lại

```powershell
python benchmarks/agent/daily_eval.py --arm listed-ab --suite named
python benchmarks/agent/daily_eval.py --arm listed --suite full
python benchmarks/agent/daily_eval.py --arm listed-ab --suite unseen
python benchmarks/agent/daily_eval.py --arm bounded --suite full
python benchmarks/agent/daily_eval.py --arm bounded-ab --suite unseen
python benchmarks/agent/daily_eval.py --paired-report results/published/listed-20261215/paired.jsonl
```

Lệnh cuối chỉ tổng hợp số liệu. Các lệnh còn lại cần dsh, model và khóa API cục bộ. Chỉ công khai chỉ số, không đưa nhật ký gốc lên GitHub. Bước là lượt model được dsh ghi nhận. Nhiều công cụ có thể chạy trong một bước. Token đầu ra gồm toàn bộ token sinh được API báo cáo. Không có số riêng cho token suy luận.
