# Chi phí của danh sách skill và chế độ suy luận

**Giữ Guard 6 trên dsh Web.** Rút gọn danh sách giảm token nhưng chưa giảm thời gian ổn định. Tắt chế độ suy luận dài làm giảm điểm từ 16/16 xuống 7/16. Có 49 lượt mới gồm 16 lượt thử danh sách, 19 lượt thử tắt suy luận và 14 lượt kiểm tra lại. Đây là số phiên, nhiều phiên dùng chung đề. Không có lượt gọi skill ngoài nhóm cho phép hay nhắc model viết lại. Vì không có lần nhắc viết lại, không thể dùng đợt này để kết luận về mọi tình huống tự sửa.

Đối chứng trên Qwen4-35B-A3B, dsh và Strata. Mỗi lượt có thư mục làm việc và phiên riêng. Dùng [Guard 6](../listed-20261215/REPORT.md) làm mốc. Không sửa SYSTEM.md, skill, đề cũ hay bộ chấm cũ. Không thêm chỉ dẫn cho từng bài. Thời gian gồm cả khởi động dsh. Bộ đếm bước thể hiện số lần gọi model, mỗi bước có thể gọi nhiều công cụ.

## Danh sách skill

Trong nhánh `compact`, chỉ rút gọn dòng mô tả đã có tóm tắt trong hướng dẫn của agent. Giữ tên, các mục chưa được mô tả, thông báo cập nhật, hướng dẫn gọi và toàn bộ nội dung skill khi nạp. Không suy ra mô tả từ lời người dùng hay tài liệu. Giới hạn ở các lượt đọc mã tĩnh và sửa mã được nhận diện. Trên phiên sửa mã đầu, phần danh sách giảm từ 4.005 xuống 1.981 ký tự. Mỗi lượt thử ghi nhận giảm 2.024 ký tự trong danh sách, không phải số token tiết kiệm của cả phiên.

| [Năm cặp ban đầu](catalog.jsonl) | Đạt | Giây | Token | Bước | Gọi công cụ |
|---|---:|---:|---:|---:|---:|
| Guard 6 | 5/5 | 126,15 | 167.151 | 23 | 28 |
| Rút gọn | 5/5 | 159,86 | 161.206 | 22 | 31 |

Đảo thứ tự giữa các bài. Bản thử nhanh hơn trong 3/5 cặp nhưng tổng thời gian tăng 26,7%. Ba lần đọc lại trùng tham số đều diễn ra sau một thao tác ghi. Chỉ từ thứ tự này chưa xác định được việc đọc lại có cần thiết hay không.

| Bài | Giây cũ | Giây thử | Token cũ | Token thử |
|---|---:|---:|---:|---:|
| refactor | 11,32 | 10,86 | 33.335 | 25.026 |
| codec | 11,20 | 12,88 | 15.079 | 13.871 |
| migration | 14,87 | 74,90 | 30.770 | 73.186 |
| re3_ps1_config | 21,16 | 18,69 | 30.464 | 19.399 |
| re2_js_config | 67,60 | 42,53 | 57.503 | 29.724 |

Riêng migration, phần đầu vào chưa tính cache giảm 5.904 → 5.806 nhưng đầu ra tăng 1.151 → 11.028. Bước 4 và 5 của bản thử sinh 4.169 và 6.203 token, mất 25,328 và 37,681 giây từ đầu bước tới khi có thông điệp của model. Đây là thời gian theo sự kiện dsh, bao gồm cả truyền và xử lý yêu cầu. Không quy toàn bộ cho GPU hoặc suy luận. Có số liệu từng bước cho 9/10 lượt, riêng re2_js_config nhánh thử chỉ có tổng phiên vì thư mục tạm đã được thu dọn.

## Ba dự án mới

[Ba tình huống mô phỏng](../../../benchmarks/agent/daily_cases.py) được soạn sau khi cố định bộ lọc, chưa do người độc lập kiểm định. Calibration đọc dữ liệu đo theo định dạng cũ, seminar chọn lời giải thích và dự đoán hai kết quả Python, settlement đổi tên một hàm trong dự án bảy tệp có bí danh và hai hàm trùng tên. Chấm cấu trúc mã bằng AST, không chạy mã do model sửa. Điểm seminar chỉ phản ánh độ đúng của lời giải được chọn và kết quả, chưa đo được kỹ năng giảng bài mở.

| [Ba cặp mới](projects.jsonl) | Đạt | Giây | Token | Bước | Gọi công cụ |
|---|---:|---:|---:|---:|---:|
| Guard 6 | 3/3 | 42,99 | 67.751 | 12 | 21 |
| Rút gọn | 3/3 | 37,79 | 59.586 | 12 | 24 |

## Phân nhóm sau khi xem kết quả

| Toàn bộ tám cặp | Đạt | Giây | Token | Bước | Gọi công cụ |
|---|---:|---:|---:|---:|---:|
| Guard 6 | 8/8 | 169,14 | 234.902 | 35 | 49 |
| Rút gọn | 8/8 | 197,65 | 220.792 | 34 | 55 |
| Phân tích tĩnh, Guard 6 | 5/5 | 125,46 | 137.908 | 19 | 21 |
| Phân tích tĩnh, rút gọn | 5/5 | 96,74 | 93.609 | 17 | 18 |
| Sửa mã, Guard 6 | 3/3 | 43,68 | 96.994 | 16 | 28 |
| Sửa mã, rút gọn | 3/3 | 100,91 | 127.183 | 17 | 37 |

Trong nhóm đọc mã, bản thử nhanh hơn 3/5 cặp. Trong nhóm sửa mã, bản thử nhanh hơn 2/3 cặp nhưng chậm nhiều ở migration. Không có lượt gọi skill ngoài nhóm cho phép hoặc được nhắc viết lại. Các nhóm này là quan sát sau khi đo, cần kiểm tra lại trước khi chọn cấu hình theo nhóm.

## Tắt chế độ suy luận dài

Thử nghiệm độc lập dùng Guard 6 với danh sách đầy đủ. Đặt mức `off` trong cấu hình tạm dsh, ánh xạ sang `reasoning_effort=none` để proxy giữ nguyên lựa chọn. Không đổi dịch vụ, luật, thời hạn hay đề. Mốc 16 bài là [lượt đã đo ở đợt trước](../listed-20261215/bounded.jsonl). Đây là so sánh theo thời điểm, không phải các cặp xen kẽ.

| Nhóm | Đạt | Giây | Token | Bước | Gọi công cụ |
|---|---:|---:|---:|---:|---:|
| Guard 6, 16 bài | 16/16 | 377,51 | 465.906 | 55 | 65 |
| [Tắt suy luận, 16 bài](plain.jsonl) | 7/16 | 349,72 | Thiếu 1 lượt | 65 | 77 |
| Guard 6, 15 cặp đủ dữ liệu | 15/15 | 215,82 | 198.499 | 43 | 53 |
| Tắt suy luận, 15 cặp đủ dữ liệu | 7/15 | 169,69 | 251.632 | 54 | 66 |
| Guard 6, ba dự án mới | 3/3 | 42,99 | 67.751 | 12 | 21 |
| [Tắt suy luận, ba dự án mới](plain-projects.jsonl) | 2/3 | 26,99 | 94.018 | 17 | 27 |

Không áp dụng chế độ này trên Web. Dù nhanh hơn 11/16 bài, thời gian cộng dồn trên mỗi lần thành công tăng từ 23,59 lên 49,96 giây. Ledger trả đúng nhưng trượt phạm vi. Hai lỗi cú pháp Python bị chặn trong re3_ps1_config. Re2_js_config hết hạn sau 180,03 giây và không có số token. Trong ba dự án mới, seminar trượt, settlement tăng lên 11 bước với 4 lệnh lặp cùng tham số.

Chỉ xét bảy cặp mà cả hai đều đạt, tắt suy luận nhanh hơn ở sáu cặp. Tổng thời gian giảm 106,06 → 73,55 giây nhưng token tăng 118.311 → 127.155, bước tăng 23 → 27 và số lần gọi công cụ tăng 32 → 36. Không thể biết trước bảy bài này trong sử dụng thực tế. Báo cáo `--paired-report` tách `both_passed` khỏi `all_attempts` để tránh tính lượt trả sai nhanh là cải thiện chất lượng.

Trong 71 bước có metadata của 18 phiên hoàn tất, dsh không ghi nhận khối suy luận. Đây chỉ là quan sát về giao thức, không đủ để biết quá trình nội bộ của model. Thống kê `generations` chỉ lưu độ dài, thời gian và cờ có khối suy luận khi đo được. Không ghi lại nội dung.

## Kiểm chứng lại nhóm phân tích tĩnh

Giữ danh sách đầy đủ khi sửa mã. Trong nhánh `index`, chỉ rút gọn nếu guard nhận diện yêu cầu phân tích tĩnh. Năm cặp cũ chạy phiên mới và đảo thứ tự hai nhánh so với vòng trước của từng bài. Thêm counter và sampling sau khi quyết định cách phân nhóm. Counter kiểm tra tính chênh lệch bộ đếm theo thiết bị. Sampling kiểm tra cách chọn dữ liệu trước khi tính phân vị. Cả hai là bài mô phỏng mới, mỗi bài bốn tệp.

| [Bảy cặp kiểm tra](index.jsonl) | Đạt | Giây | Token | Bước | Gọi công cụ |
|---|---:|---:|---:|---:|---:|
| Guard 6 | 5/7 | 256,25 | Thiếu 1 lượt | 29 | 35 |
| Rút gọn khi đọc mã | 6/7 | 146,40 | 152.563 | 25 | 31 |
| Guard 6, sáu cặp đủ token | 5/6 | 76,23 | 106.289 | 21 | 27 |
| Rút gọn, sáu cặp đủ token | 6/6 | 89,36 | 94.441 | 20 | 26 |
| Guard 6, năm cặp cùng đạt | 5/5 | 67,53 | 96.864 | 19 | 24 |
| Rút gọn, năm cặp cùng đạt | 5/5 | 77,02 | 81.498 | 17 | 22 |
| Guard 6, hai bài mới | 2/2 | 24,06 | 35.395 | 7 | 11 |
| Rút gọn, hai bài mới | 2/2 | 27,35 | 28.661 | 6 | 10 |

Guard 6 trượt seminar. Cả hai nhánh đều bị chặn một lần khi gọi Python ở re2_js_config. Bản rút gọn trả đúng sau 57,04 giây nhưng trượt phạm vi. Guard 6 hết 180,02 giây. Chênh lệch riêng cặp trượt này là 122,98 giây, lớn hơn mức giảm 109,85 giây của cả bảy cặp.

Trong năm cặp cùng đạt, bản rút gọn giảm 15,9% token nhưng tăng 14,1% thời gian và nhanh hơn ở 2/5 cặp. Trên hai đề mới, tiết kiệm 6.734 token nhưng tăng 3,29 giây. Lợi ích về token lặp lại, lợi ích về tốc độ chưa lặp lại. Giữ `compactCatalog` tắt mặc định. Việc nhóm năm cặp đã đạt chỉ dùng để chẩn đoán chi phí, không thay cho điểm trên cả bảy cặp.

## Tái lập

Từ thư mục gốc, với dsh và Strata đã chạy, các lệnh sau tạo phiên mới theo đúng cấu hình đã đo.

```powershell
python benchmarks/agent/daily_eval.py --arm compact-ab --suite catalog
python benchmarks/agent/daily_eval.py --arm compact-ab --suite projects
python benchmarks/agent/daily_eval.py --arm plain --suite projects
python benchmarks/agent/daily_eval.py --arm plain --suite full
python benchmarks/agent/daily_eval.py --arm index-ab --suite static-check
```

Trong lúc chạy, dùng `python benchmarks/agent/daily_eval.py --progress <RUN_ID>` ở cửa sổ khác với mã phiên đã in. Nếu một tiến trình hết giờ và không phát sự kiện kết thúc, kết quả đã ghi của đúng lượt, bài và cấu hình vẫn đánh dấu phiên đã kết thúc. Chỉ các dòng JSON đã ghi xong mới được tính.

Đọc báo cáo đã lưu bằng `python benchmarks/agent/daily_eval.py --paired-report results/published/catalog-20261215/catalog.jsonl`. Với một cấu hình riêng như `plain.jsonl`, dùng `--report`. Hai chế độ tổng hợp này không gọi model.
