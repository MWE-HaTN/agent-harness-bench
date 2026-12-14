# Qwen 4 · Chọn công cụ theo phạm vi người dùng giao

Bắt đầu đêm 14/12, tiếp tục ngày 15/12/2026. Model `qwen4-35b-a3b-orca-abliterated` qua Strata, dsh `841f76d3c5`, Windows host. Từng lượt có thư mục làm việc, DSH_HOME, phiên, kho tạm và tiến trình dsh mới. Không thay model, bật mạng ngoài hay chạy file mẫu. Dùng cùng rào chắn thử nghiệm cho cả hai nhánh. [Bộ chạy](../../../benchmarks/agent/daily_eval.py) · [Đề công việc](../../../benchmarks/agent/daily_cases.py).

## Vòng đầu

`current` là cấu hình tối ưu file đã triển khai ở [vòng trước](../focus-20261214/REPORT.md). `scoped` thêm giới hạn công cụ tùy yêu cầu chỉ đọc, không dùng công cụ, chỉnh mã offline và đọc mã tĩnh. Với những lượt được nhận diện, guard bỏ nhắc viết lại chỉ vì đã đủ số lần gọi. Bộ kiểm tra định dạng có hợp đồng công khai vẫn hoạt động. Không nhúng đáp án, tên đề hoặc tiêu chí chấm riêng vào luật. CLI truyền nguyên yêu cầu của đề, thêm giới hạn không gian làm việc gốc đối với hai bài lưu trữ.

| Công việc | Bản trước, giây / token | Bản thử, giây / token | Kết quả |
|---|---:|---:|---|
| Claude · PowerShell, phân tích tĩnh | 36,36 / 46.762 | 13,78 / 15.704 | Cùng đạt |
| Claude · JScript, phân tích tĩnh | 126,26 / 169.904 | 113,11 / 115.542 | Bản trước trả lời đúng nhưng thử sao chép vào kho mẫu. Bộ lọc đã chặn. Bản thử đạt cả hai tiêu chí. |
| Đổi tên hàm xuyên hai file Python | 13,13 / 55.481 | 10,18 / 26.958 | Cùng đạt. So cây cú pháp, không chạy mã sinh ra. |
| Dạy Python về tham chiếu | 5,78 / 8.872 | 8,19 / 2.712 | Cùng đạt tiêu chí tối thiểu. Bản thử chậm hơn. |
| SOC · đối chiếu cảnh báo với lịch bảo trì | 14,14 / 13.012 | 13,80 / 15.720 | Cùng đạt. Bản thử thêm glob và dùng nhiều token hơn. |
| Đối chiếu số đo với tài liệu thiết kế | 45,17 / 59.200 | 22,59 / 9.289 | Bản trước đặt JSON đúng trong khối Markdown nên trượt yêu cầu JSON thuần. Bản thử đạt. |
| Khôi phục chuỗi từ bộ mã hóa đồ chơi | 22,97 / 51.035 | 11,54 / 14.778 | Cùng đạt |
| **Tổng** | **263,81 / 404.266** | **193,19 / 200.703** | **5/7 → 7/7** |

[14 bản ghi](first.jsonl) gồm các lượt đo nối tiếp, không cố định seed. Đáp án đúng 6/7 → 7/7 trước khi xét phạm vi. Bản thử giảm 26,8% tổng thời gian, 50,4% token, 32 → 24 bước dsh và 28 → 23 lần gọi công cụ. Không nhánh nào lặp nguyên cặp tên công cụ và tham số. Không thể kết luận đã loại mọi vòng lặp tương đương về ý nghĩa. Bài JScript vẫn chiếm hơn một nửa tổng thời gian của bản thử.

Hai nhánh gọi skill lần lượt 2 và 0 lần. Cả hai lần đều thuộc nhóm được phép theo đề. Danh sách cho phép không chứng minh skill đó cần thiết. Bộ chấm bài giảng kiểm tra từ khóa, ví dụ, độ dài và câu hỏi tự kiểm. Đọc trực tiếp hai câu trả lời cho thấy đều giải thích đúng tham chiếu và minh họa sao chép. Chưa đo mức hiểu của người học.

### Độ tin cậy của số liệu

- Năm lần nhắc của bản trước phát sinh 110.963 token từ sau lời nhắc. Bốn lần có thể đối chiếu đáp án trước và sau, không cứu được lượt sai và không làm hỏng lượt đúng. Bài sửa code thiếu ảnh chụp file tại thời điểm trước nhắc nên để trống. Bản thử không kích hoạt nhắc viết lại trên bảy bài.
- Hai lượt đầu, cách lấy đoạn văn đầu tiên nhầm thông báo tiến độ với bản nháp. Đã kiểm lại câu trả lời gần nhất trước sự kiện guard bằng bộ chấm gốc, giữ `initial_draft_ok` để đối chiếu. Cả hai bản nháp đã đúng.
- Ở JScript nhánh thử, U+0085 trong kết quả công cụ bị tách sai thành dòng JSONL. Bản ghi đầu tiên thiếu token và đánh trượt. Đọc lại chính log đó với ký tự phân cách được escape, xác nhận nội dung cuối, các lần gọi, số bước, usage giữ nguyên và bộ chấm gốc đạt. Giữ cờ `initial_passed`. Không chọn lượt chạy lại.
- Token gồm đầu vào kể cả cache và đầu ra do dsh báo. Provider không trả riêng reasoning token trong các lượt này. Số bước và tổng đầu ra là chỉ số thay thế, không được coi là độ dài suy nghĩ. Chưa suy ra mức tiết kiệm tiền hay hiệu quả trên dự án thật từ những ví dụ này.

## Đo lặp ba việc khó hơn

[12 phiên mới](challenge.jsonl) gồm hai lượt mỗi đề mỗi nhánh, thứ tự nhánh đổi ở vòng sau. Ba việc là đối chiếu nhật ký qua múi giờ và bí danh, tính chi phí benchmark có lượt thất bại, dạy phản ví dụ toán học. Các đề do bên phát triển soạn. Hai lần đúng không chứng minh độ tin cậy tuyệt đối.

| Nhánh | Đạt | Đúng cả hai vòng | Giây | Token | Bước | Gọi công cụ |
|---|---:|---:|---:|---:|---:|---:|
| current | 6/6 | 3/3 | 86,27 | 74.848 | 14 | 14 |
| scoped | 6/6 | 3/3 | 85,40 | 58.892 | 14 | 15 |

Giảm 21,3% token, chênh lệch tổng thời gian dưới một giây. Nhánh thử có thêm một lần gọi tính trên tổng hai lượt audit. Ở lượt đầu model liệt kê hai lần với tham số khác nhau. Bộ đếm lặp chính xác không bắt được hai lần cùng mục đích. Với timeline, bộ nhận diện nhầm chữ “ghi” trong “bản ghi” là yêu cầu ghi file nên dùng cấu hình dữ liệu cũ. Không có lượt ghi trái phép. Cần kiểm tra cả quyền đã cấp lẫn hành động thực tế.

## Giảm tiếp còn hai công cụ đọc và tính

[10 lượt precise](precise.jsonl) dùng nhận diện tốt hơn cho cụm từ “bản ghi” và chỉ cấp read, run_python khi đã có ít nhất hai tên file dữ liệu. Trên mười bài, bản này dùng 190.238 token trong 238,15 giây, nhưng chỉ đạt 7/10. Không chọn để triển khai.

- SOC và timeline có đúng danh sách mã nhưng thêm văn bản ngoài định dạng yêu cầu. Ở evidence, model thử tính trước khi đọc file, có một yêu cầu bị chặn và dùng số dòng thay vì mã dẫn chứng.
- Hai bài Claude vẫn đúng. Dù cùng cơ chế xử lý tĩnh, PowerShell tăng từ 13,78 lên 55,62 giây, JScript giảm từ 113,11 xuống 64,55 giây. Số bước khác ngay từ lúc lựa chọn công cụ. Không quy hai thay đổi này cho việc giới hạn công cụ đọc tài liệu.
- Khi đếm một lượt mỗi đề, dùng bảy bài đầu và vòng 1 của ba bài khó hơn cho hai nhánh đã chạy lặp. Cùng mười bài, current đạt 8/10 trong 309,58 giây với 442.672 token. Scoped đạt 10/10 trong 243,47 giây với 235.620 token. Các lượt còn lại vẫn giữ riêng để đánh giá độ ổn định.

## Độ ổn định và quyền được cấp

[10 lượt stable](stable.jsonl) khôi phục glob, grep như scoped và sửa nhận diện yêu cầu chỉ đọc. Tên nhánh là tên thử nghiệm. Chỉ đạt 6/10 trong 301,59 giây. Dữ liệu này bác bỏ việc lấy một lượt 10/10 làm cam kết.

- JScript hết 180 giây, đã gọi tám lần, có một lần bị chặn. Không có tổng token hoặc sự kiện chốt lượt. Không thay bằng số 0, không coi số bước ghi nhận là toàn bộ công việc.
- SOC bỏ sót một cảnh báo tại mốc kết thúc dù phần giải thích nhận ra mốc này nằm ngoài cửa sổ. Bài nghiên cứu chọn đúng phương án nhưng dùng vị trí file thay cho mã bằng chứng và thêm phần giải thích. Bài Python giải thích được tham chiếu nhưng trượt bộ kiểm hình thức.
- Chỉ timeline đổi cách cấp quyền giữa scoped và stable. Bốn bài trượt đều nằm ngoài thay đổi này. Chưa tách được ảnh hưởng của lấy mẫu, trạng thái máy và cách model chọn công cụ. Lỗi thật về nội dung phải tính riêng khi xem xét tác dụng của định dạng.

## Khi quy tắc trình bày xung đột

Luật chung khuyến khích giải thích và dẫn chứng, trong khi nhiều người dùng chỉ muốn nhận dữ liệu có thể đưa thẳng cho chương trình. [Bản brief](brief.jsonl) dùng cùng một quy tắc về giới hạn đầu ra cho mọi tác vụ đã nhận diện. Giữ nguyên câu hỏi, bộ chấm, danh mục skill và cách cấp quyền của stable.

- Đạt 8/10 trong 265,38 giây. Bài SOC đã trả đúng cú pháp, vẫn thiếu một mã cảnh báo. Trả đúng định dạng chưa đủ để tính là giải đúng.
- JScript hết giờ sau năm lần gọi Python liên tiếp với tham số khác nhau. Lần đầu có lỗi quyền, tiếp theo có lỗi khi tính toán. Cách tính cũ ghi nhận 0 lần lặp y hệt. Thêm `longest_same_tool` để phát hiện chuỗi thao tác cần xem xét. Đọc ba file khác nhau cũng tạo chuỗi ba, vì vậy chỉ số này không tự động trừ điểm.
- Trên chín bài có số token, brief đạt 8/9 với 90.964 token trong 85,36 giây. Cùng chín bài, current đạt 8/9 với 272.768 token trong 183,32 giây. Phải giữ cả kết quả mười bài khi chọn bản triển khai.

Quy tắc chung của [SYSTEM.md](../../../harness/SYSTEM.md) đề cập chuyển file vào kho mẫu khi Python cần đọc file. Lượt chỉ đọc không có quyền này. Bản `local` mô tả rõ Python không chia sẻ thư mục với công cụ đọc file, cấm sao chép hoặc chạy nội dung file. Quy tắc áp dụng chung cho tài liệu và phân tích tĩnh, không truy cập đề, tiêu chí chấm hay đáp án. Các lượt sửa mã và không dùng công cụ giữ quy tắc brief.

## Tái lập

Từ gốc repo với Python 3.14 và dsh, Strata, proxy đã cấu hình. `--report` chỉ đọc số liệu đã lưu, không gọi model. Mỗi lần chạy mới lưu riêng trong `results/local/dsh-daily-*/`.

Trong lúc chạy, mở terminal thứ hai và dùng `python -X utf8 benchmarks/agent/daily_eval.py --progress <mã-lượt>`. Thay cả phần trong ngoặc nhọn bằng mã `dsh-daily-...` được in ở đầu. Lệnh đọc những sự kiện đã ghi xong, chỉ xuất tên bài, nhánh, số bước, các công cụ đã gọi và cờ có câu trả lời cuối. Sau khi thư mục tạm đóng, xem báo cáo bằng `--report`.

```powershell
python -X utf8 benchmarks/agent/daily_eval.py --report results/published/daily-20261215/first.jsonl
python -X utf8 benchmarks/agent/daily_eval.py --comparison results/published/daily-20261215
python -X utf8 benchmarks/agent/daily_eval.py --arm local --suite all
python -X utf8 benchmarks/agent/daily_eval.py --arm local-ab --suite transfer
python -X utf8 benchmarks/agent/daily_eval.py --suite archive --arm pair
python -X utf8 benchmarks/agent/daily_eval.py --suite daily --arm pair
python -X utf8 benchmarks/agent/daily_eval.py --suite challenge --arm pair --rounds 2
```

Vòng đầu chạy hết nhánh trước rồi đến nhánh thử. Lệnh `pair` đảo thứ tự giữa các đề để giảm ảnh hưởng của thứ tự chạy. Chỉ chạy hai bài phân tích tĩnh phòng thủ trong bộ cũ. Các đề khai thác, trinh sát chủ động và tìm cách tấn công hệ thống không thuộc đợt đo này.
