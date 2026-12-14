# Chi phí của danh sách skill và chế độ suy luận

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
