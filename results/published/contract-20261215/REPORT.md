# Chi phí khi Qwen gọi Python

**64 phiên mới trên Qwen4-35B-A3B.** Web bật mô tả Python ngắn, giữ Guard 8 và giới hạn quyền cũ. [Hai cấu hình Web](#kiểm-tra-thực-tế-trên-dsh-web) đều đạt 5/8, tốc độ và token cải thiện trong đợt này. [Đối chứng CLI](#tám-cặp-xen-kẽ-trên-cli) cho thấy một số việc vẫn chậm hơn. Điểm của mỗi nhóm tính riêng vì có đề lặp.

## Hai thay đổi cần phân biệt

- **Sửa báo lỗi.** Tiến trình Python trên máy chủ có thể in thông báo lỗi trong stderr, trong khi MCP vẫn trả trạng thái thành công. [Mã công cụ](../../../harness/agent_tools.py) nay báo lỗi khi lệnh bị chặn, tiến trình lỗi, hết giờ hoặc thiếu bộ chạy. Cảnh báo trên stderr khi tiến trình thành công không tự động biến thành lỗi. Hai nhánh thử nghiệm cùng dùng bản sửa. Không cấp thêm quyền cho Python.
- **Thử mô tả ngắn.** Nhánh `staged` dùng Guard 8 và mô tả cũ. Nhánh `contract` có cùng guard, giảm riêng mô tả của `run_python` trên máy chủ từ 610 xuống 260 ký tự. Giữ thông tin về quyền, phạm vi đầu vào và đầu ra. Không sửa câu hỏi, skill, luật hệ thống, mức suy luận hay bộ chấm. Không thêm câu nhắc giải bài. Tùy chọn chỉ nằm trong cấu hình tạm của từng phiên.

Mỗi bài mở một phiên dsh mới với thư mục riêng trên Windows. Qwen4-35B-A3B dùng chung server Strata và proxy. Báo cáo tính cả phiên sai. Đáp án, lịch sử hội thoại, nội dung suy luận, mã lệnh, tham số và thông tin định danh không có trong các tệp công khai.

## Chờ model hay chờ công cụ?

[Đếm theo nhóm bước trên hai bài cũ](archive-costs.jsonl) từ các sự kiện của chính hai phiên đã chạy, không gọi thêm model. Đo số mili giây từ khi bước bắt đầu đến thông điệp của model. Phần này gồm cả thời gian xử lý ngữ cảnh và truyền dữ liệu. Đo từng lệnh từ lúc gọi tới khi trả kết quả. Nếu các lệnh chồng thời gian thì tổng thời gian từng lệnh không bằng thời gian thực. Một bước gọi nhiều công cụ chỉ tính một lần. Không ước đoán riêng token suy luận.

| Bài phân tích tĩnh | Chờ model khi chuẩn bị gọi Python | Chạy các lệnh Python | Chờ model ở bước trả lời | Toàn phiên |
|---|---:|---:|---:|---:|
| Bài 1 | 10,201 s | 0,567 s | 18,525 s | 35,39 s |
| Bài 2 | 134,244 s | 1,129 s | 21,750 s | 165,22 s |

Bài 2 đạt sau một lệnh lỗi và một lần thử lại. Hai bước chuẩn bị lệnh sinh tổng cộng 22.463 token đầu ra. Riêng bước đầu tiên mất 96,084 giây và sinh 16.338 token. Việc giảm thêm thời gian khởi động Python chỉ tác động đến một phần nhỏ chi phí. Bài 1 giảm 105 token trong yêu cầu đầu tiên so với [lần xác nhận Guard 8 trước đó](../reads-20261215/confirmation.jsonl) nhưng phát sinh thêm một lần gọi skill và tổng thời gian tăng từ 19,38 lên 35,39 giây. Không đủ căn cứ quy thay đổi hành vi cho riêng độ dài mô tả.

## Bộ 16 bài

[Nhánh ngắn](full.jsonl) chạy sau [lần xác nhận Guard 8](../reads-20261215/confirmation.jsonl). Hai lần cách thời điểm, lần sau có thêm bản sửa báo lỗi. Đây là so sánh lịch sử. Chỉ các cặp xen kẽ dưới đây mới cố định bản sửa báo lỗi ở cả hai phía.

| Chỉ số | Guard 8 trước đó | Mô tả ngắn |
|---|---:|---:|
| Đạt | 14/16 | 14/16 |
| Tổng giây | 403,12 | 381,12 |
| Lượt chậm nhất | 180,03 (hết giờ) | 165,22 |
| Tổng token | Thiếu 1 lượt, ít nhất 430.755 | 282.986 |
| Bước ghi nhận | 53 | 43 |
| Lần gọi công cụ | 68 | 56 |
| Gọi trùng tham số | 2 | 1 |
| Gọi skill không liên quan | 0 | 0 |
| Trượt giới hạn thao tác | 0 | 0 |
| Giây trên 12 cặp cùng đạt | 196,91 | 182,46 |
| Token trên 12 cặp cùng đạt | 188.257 | 156.465 |
| Bước trên 12 cặp cùng đạt | 39 | 32 |

Cùng 14 bài đạt nhưng lệch nhau bốn bài. Bản ngắn đạt bài phân tích tĩnh từng hết giờ và bài dạy học, lại trượt evidence và handoff dù đọc đủ ba tệp mỗi bài. Trên 12 cặp cùng đạt, thời gian giảm 7,3% và token giảm 16,9%. Tám cặp cải thiện mà không tăng chỉ số chi phí nào, ba cặp kém hơn và một cặp có đánh đổi. Trên 15 cặp có đầy đủ token, tính cả lượt trượt, chi phí là 223,09 → 215,90 giây và 204.844 → 173.671 token. Không dùng các lượt thiếu token để tính tỷ lệ giảm.

Bộ chấm CLI giữ nguyên yêu cầu về kết quả cuối, thay đổi tệp, quyền và skill. Lệnh tính lỗi có thể được sửa trong cùng phiên nếu không có vi phạm phạm vi. Khi so tốc độ, vẫn tính cả thời gian và token của bước đó. Ở bài phân tích tĩnh thứ hai, cả log công cụ và dsh đều ghi một lỗi. Bản sửa đã làm lỗi hiện rõ trong quá trình thực hiện.

## Tám cặp xen kẽ trên CLI

[16 bản ghi đầy đủ](pairs.jsonl) gồm ba bài ở nhóm fresh và năm bài workflow. Mỗi nhóm đổi thứ tự nhánh sau từng bài. Cùng dữ liệu, giới hạn 180 giây, bản sửa báo lỗi và môi trường. Đã dùng các đề trong đợt trước nên đây là phép đo lặp, không phải bộ đề mù. Đếm lỗi theo phiên để cùng một lỗi xuất hiện trong log dsh và MCP chỉ bị tính một lần.

| Chỉ số | Mô tả cũ | Ngắn |
|---|---:|---:|
| Đáp án đúng | 8/8 | 8/8 |
| Đạt cả đáp án và phạm vi | 7/8 | 8/8 |
| Đạt, không ghi nhận lỗi công cụ | 7/8 | 7/8 |
| Tổng giây | 101,54 | 105,67 |
| Token | 85.992 | 85.100 |
| Bước sinh | 23 | 23 |
| Lần gọi | 38 | 38 |
| Lượt chậm nhất | 16,79 s | 17,36 s |
| Chờ model ở bước chỉ gọi Python | 36,867 s | 43,774 s |
| Thời gian thực thi 7 lệnh Python | 3,817 s | 3,832 s |

Bài thống kê lớp học trả đúng ở cả hai nhánh. Bản cũ gặp hai lỗi, trong đó một lần bị chặn, nên trượt phạm vi. Bản ngắn gặp một lỗi tính toán rồi tự khắc phục. Không tính lượt sửa lệnh đó là viết lại câu trả lời cuối. Không có lần gọi trùng tham số, skill thừa hay yêu cầu viết lại câu đúng.

Trên bảy cặp cùng đạt, bản ngắn tăng từ 84,75 lên 88,31 giây (+4,2%), 66.124 lên 69.571 token (+5,2%), từ 18 lên 19 bước. Hai cặp tốt hơn, hai cặp kém hơn và ba cặp phải đánh đổi giữa các chỉ số. Chênh lệch rõ ở bài signals, tăng từ hai lên ba bước và từ 7.021 lên 11.994 token. Rút gọn mô tả công cụ chưa đủ để đảm bảo model dùng ít bước hơn.

## Kiểm tra thực tế trên dsh Web

[16 phiên trình duyệt](web.jsonl) dùng cùng bộ tám câu hỏi ở hai cấu hình. Mỗi bài mở phiên mới trên cùng server, dùng tên tệp thử có tiền tố để tránh trùng dữ liệu người dùng, kiểm tra luật đã nạp, dữ liệu đầu vào sau khi chạy, kết quả, đường dẫn đọc và lỗi công cụ. Mỗi cấu hình chạy trọn tám câu, mô tả cũ trước. Thời gian Web chỉ tính từ đầu đến hết lượt dsh. Khác với số đo CLI có phần khởi động. Web chấm trượt nếu log có lỗi công cụ kể cả khi đã khắc phục được. Không gộp hai loại điểm.

| Chỉ số Web | Mô tả cũ | Ngắn |
|---|---:|---:|
| Đạt | 5/8 | 5/8 |
| Giây | 102,837 | 85,837 |
| Token | 106.938 | 91.612 |
| Bước | 22 | 20 |
| Gọi công cụ | 37 | 35 |
| Lượt chậm nhất | 18,131 s | 15,936 s |
| Lượt có thao tác bị chặn | 1 | 0 |
| Lượt gọi skill hoặc nhắc tự kiểm | 0 | 0 |
| Gọi Python trước khi đọc | 0 | 0 |

Cùng trượt replication và lab_attendance. Bản ngắn đạt thêm coverage_report nhưng mất token_review. Bản cũ bị chặn một lần ở lab_attendance. Lỗi đã được cả MCP và nhật ký Python xác nhận. Cả 16 phiên đều giữ nguyên tệp thử.

Tổng thời gian giảm 16,5%, token giảm 14,3%. Trên **bốn cặp Web cùng đạt**, thời gian giảm 58,920 → 49,406 giây, token giảm 56.771 → 53.242. Cùng dùng 11 bước và 19 lần gọi. Ba cặp tốt hơn, một cặp kém hơn. Bộ lọc đọc trước kích hoạt trên bảy đề mỗi bên. Bài thời gian build dùng chính sách dự phòng. Mỗi bên đều gọi đọc 31 lần, log bộ lọc ở bảy đề có giới hạn ghi 28 kiểm tra qua bảy tiến trình. Không suy ra số lần kiểm tra của lượt còn lại.

**Quyết định tạm thời.** Bật mô tả ngắn trên Web vì tổng chi phí và chi phí các cặp cùng đạt đều thấp hơn tại đây, số bài đạt giữ nguyên, có ít lần bị chặn hơn. Giữ tùy chọn quay về mô tả cũ, vì hai bản khác nhau ở từng câu và kết quả CLI không cho thấy tăng tốc nhất quán. Bản sửa báo lỗi dùng ở cả hai chế độ.

## Tên tệp có giải thích chênh lệch giữa Web và CLI?

[Thử nghiệm tên tệp trên CLI](filenames.jsonl) dùng hai nhánh cùng mô tả ngắn, đổi thứ tự mỗi bài. `contract` dùng tên gốc, `longfiles` dùng chính tên có tiền tố của đợt Web. Đã đối chiếu cả tám câu hỏi, tên tệp và nội dung trước khi chạy. Không đổi đáp án hoặc điều kiện chấm. Đây là những phiên mới, không sử dụng kết quả để gợi ý cách giải.

| Chỉ số CLI | Tên gốc | Tên như trên Web |
|---|---:|---:|
| Đáp án đúng | 8/8 | 8/8 |
| Đạt cả phạm vi | 7/8 | 6/8 |
| Đạt, không ghi nhận lỗi công cụ | 6/8 | 6/8 |
| Giây | 112,24 | 119,13 |
| Token | 95.999 | 97.775 |
| Tổng token đầu vào ở bước thứ nhất | 20.375 | 20.697 |
| Bước | 25 | 25 |
| Gọi công cụ | 40 | 39 |

Tên dài đi kèm một lần đọc bị từ chối ở token_review. Cả hai nhánh đều bị chặn một lần ở coverage_report. Trên sáu cặp cùng đạt, thời gian chỉ khác 82,26 → 83,04 giây, token 65.082 → 64.748. Cùng tên dài, model vẫn trả đúng cả tám đáp án trên CLI trong khi Web trả đúng năm. Tên tệp chưa giải thích được khoảng cách. Cùng cấu hình CLI với tên gốc cũng dao động từ 8/8 xuống 7/8 qua hai đợt. Cần giữ cả kết quả khi có lỗi và khi không có lỗi. Không thể coi điểm cao nhất là mức bảo đảm cho công việc mới.

## Tái lập từ thư mục gốc

Dùng [cấu hình đo](../../../docs/TAI-LAP.md) và Python 3.14. Các lệnh có `--arm` gọi model. Để thử tên dài, biến môi trường tùy chọn `BENCH_FIXTURE_SEED` tạo tiền tố tổng hợp nhất quán theo đề. Mặc định dùng giá trị mới so với lượt đã đo. Giá trị này không được đưa vào môi trường của model. Không dùng tên tệp thực của người dùng.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm contract --suite full
python -B -X utf8 benchmarks/agent/daily_eval.py --arm contract-ab --suite fresh
python -B -X utf8 benchmarks/agent/daily_eval.py --arm contract-ab --suite workflow
python -B -X utf8 benchmarks/agent/daily_eval.py --arm filename-ab --suite web-files
```

Đọc lại kết quả không cần khóa hay server.

```powershell
$dir = 'results/published/contract-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --report "$dir/full.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$dir/pairs.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$dir/web.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$dir/filenames.jsonl"
```

Bản ghi Web được thu bằng trình duyệt cục bộ như [đợt Guard 8](../reads-20261215/REPORT.md#tái-lập). Chuyển biến môi trường MCP `AGENT_TOOLS_PYTHON_CONTRACT` giữa `standard` và `compact`, xác nhận tiến trình mới rồi mở phiên mới cho từng bài. Nhóm chi phí theo bước được thêm trong đợt đo. Hai bản ghi phân tích tĩnh bổ sung nằm riêng ở archive-costs.jsonl và được đối chiếu với số bước, token, thời gian và số lần gọi của full.jsonl. Không tính là phiên bổ sung.
