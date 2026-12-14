# Tối ưu dsh Web cho JSON, CSV và TSV · 14/12/2026

**Đã bật `fileFocus` trên dsh Web với Qwen 4.** Khi yêu cầu nêu rõ xử lý dữ liệu ngoại tuyến, dsh giới hạn công cụ theo lượt và trì hoãn nhắc kiểm nếu chưa có dấu hiệu lỗi. Ba bài mới qua Web đều đạt sau khi nạp đúng plugin. Trên các đề khác, giữ chính sách thông thường.

[54 lượt mới](trials.jsonl) · [8 lượt đối chứng cũ trong nhóm main](../state-20261214/trials.json) · [Bộ chạy và chấm](../../../benchmarks/agent/state_eval.py) · [Mã chọn công cụ](../../../harness/guard/file-focus.mjs) · [Thiết lập Web](../../../harness/README.md#chế-độ-gọn-cho-dữ-liệu-ngoại-tuyến)

## Kiểm tra sau khi chốt phiên bản

Ba bài này chưa được dùng để chọn cấu hình. Chạy chín lượt headless trên cùng model, mỗi nhánh một lần mỗi bài, luân phiên thứ tự để mỗi nhánh đứng đầu đúng một lần. Mỗi ô ghi giây và token.

| Bài | dsh đối chứng | Harness cũ | Bản mới |
|---|---:|---:|---:|
| shipping · tính thùng hàng từ CSV và danh sách hủy | **7,64** · 18.921 | 14,35 · 37.430 | 8,60 · **11.012** |
| station · so biên độ, loại trừ và phá hòa từ TSV | 7,84 · 14.241 ❌ | 13,56 · 46.108 ❌ | **6,71 · 7.746** |
| language · gộp ba JSON, phân biệt null và false | 14,96 · 16.835 | 15,30 · 57.364 | **14,40 · 16.764** |
| **Tổng** | **30,44 · 49.997** | **43,21 · 140.902** | **29,71 · 35.522** |
| **Đúng đầy đủ** | 2/3 | 2/3 | **3/3** |
| **Đúng trạng thái file** | 3/3 | 3/3 | 3/3 |

Bản mới giảm **31,2% thời gian và 74,8% token** so với harness cũ. So với dsh đối chứng, tổng thời gian giảm 0,73 giây (2,4%), token giảm 29,0%. Chênh lệch thời gian nhỏ và riêng shipping chậm hơn 0,96 giây. Cần nhiều phép đo hơn để kết luận về tốc độ.

Ở station, cả hai nhánh cũ đưa thêm giải thích thay vì chỉ xuất mã. dsh đối chứng đã chọn đúng E. Bản mới trả đúng một mã. Chênh lệch điểm nằm ở định dạng, chưa cho thấy khả năng suy luận số liệu tốt hơn.

## So lại bốn bài ban đầu

| Cấu hình | Đạt | Tổng giây | Tổng token | Bước |
|---|---:|---:|---:|---:|
| dsh đối chứng | 4/4 | 45,86 | 70.395 | 14 |
| Harness cũ | 3/4 | 57,09 | 196.247 | 21 |
| Bản mới | **4/4** | **35,26** | **52.919** | **14** |

Đối chiếu [số liệu gốc](../state-20261214/REPORT.md) cho thấy tổng thời gian giảm 38,2% và token giảm 73,0% so với harness cũ. Bài reject đã giữ nguyên file và trả đúng một từ. Bài stock mất 11,75 giây, vẫn chậm hơn 11,56 giây của dsh đối chứng. Hai hàng cũ lấy từ lần chạy trước khi bộ đo tách kho mẫu tạm. Bốn bài này cũng có trong bảng chọn cấu hình dưới đây, chỉ tính một lần.

## Chọn cấu hình trên tám bài

Gồm stock, reject, invoice, policy và bốn đề bổ sung về ưu tiên hàng đợi, danh sách thành viên, biểu giá và lịch đặt chỗ. Mỗi biến thể một lượt mỗi đề. Giữ bản đạt đủ yêu cầu rồi so tổng thời gian và token. Đây là số liệu dùng trong quá trình tối ưu. Các phiên bản chạy nối tiếp nên có thể chịu ảnh hưởng của cache và tải máy.

| Nhánh | Thay đổi | Đạt | Giây | Token | Bước |
|---|---|---:|---:|---:|---:|
| base-v3 | dsh đối chứng có rào chắn | 8/8 | 81,69 | 129.167 | 26 |
| harness-host | Đầy đủ công cụ, nhắc từ ba lần gọi | 6/8 | 109,18 | 367.524 | 39 |
| focus | Giới hạn 6 công cụ, hoãn danh mục skill và nhắc kiểm | 7/8 | 76,31 | 114.440 | 28 |
| guided | Thêm chỉ dẫn tuân thủ định dạng, đọc trực tiếp | 8/8 | 78,87 | 110.065 | 26 |
| direct | Khi có tên file cụ thể, giữ 4 công cụ và rút ngắn chỉ dẫn | 8/8 | 83,11 | 126.363 | 32 |
| **inline** | Nêu rõ Python dùng giá trị đã đọc và không mở file | **8/8** | **69,60** | **97.532** | **26** |

- Nhánh focus chọn đúng mã ưu tiên nhưng thêm giải thích. Nhánh direct thử mở file trong Python rồi tính lại từ dữ liệu đã đọc ở roster và bill. Bớt công cụ vẫn có thể tăng số bước.
- Bản inline giữ các luật làm việc và kiểm tra quyền. Với yêu cầu phù hợp, chỉ đưa vào ngữ cảnh những công cụ đang được cấp trong nhóm read, write, edit, run_python. Khi cần tìm file, giữ thêm glob và grep. Không cho truy cập kho mẫu qua sample_add ở chế độ này.
- Nếu công cụ báo lỗi hoặc bộ lọc can thiệp, dùng lại ngưỡng kiểm thông thường. Bình thường nhắc từ 7 lần gọi thay vì 3. Ngưỡng 7 là lựa chọn thử nghiệm. Chưa có phép đo riêng xác nhận đây là ngưỡng tối ưu.
- Cùng model và proxy. Strata chỉ phục vụ model. Thời gian headless bao gồm khởi động dsh. Token gồm đầu vào có cache và đầu ra được dsh báo ở bước chính. Không quy ra chi phí tiền.

## Kiểm tra khi triển khai trên Web

| Trạng thái | Bài | Công cụ hiển thị | Giây | Token | Kết quả |
|---|---|---:|---:|---:|---|
| Trước khi plugin mới hoạt động | station | 43 | 71,978 | 62.114 | Trượt vì yêu cầu PowerShell bị từ chối. Có thời gian chờ duyệt. |
| Trước khi plugin mới hoạt động | shipping | 43 | 24,172 | 97.378 | Đạt, có nhắc kiểm |
| Đã nạp plugin | language | 4 | 8,102 | 13.959 | Đạt |
| Đã nạp plugin | station | 6 | 11,393 | 15.712 | Đạt |
| Đã nạp plugin | shipping | 4 | 6,652 | 13.691 | Đạt |

Đã xác nhận sự kiện `web-guard-ready`, ngữ cảnh `file-focus` và số công cụ ở từng phiên. Ba lượt sau cùng dùng **26,147 giây và 43.362 token**. Các phiên trình duyệt được đo từ lúc bắt đầu tới lúc kết thúc lượt. Không gộp thời gian này với headless và không dùng thời gian chờ phê duyệt làm mốc tính mức cải thiện.

## Tái lập

Dùng Python 3.14, dsh `841f76d3c5`, Strata chạy `qwen4-35b-a3b-orca-abliterated` và proxy theo [hướng dẫn](../../../docs/TAI-LAP.md). Tại gốc repo, lệnh thứ nhất chạy chín lượt so sánh, lệnh thứ hai chạy tám bài hồi quy với bản mới.

```powershell
python -X utf8 benchmarks/agent/state_eval.py --validate inline
python -X utf8 benchmarks/agent/state_eval.py --inline
```

Dùng `--transfer` để đo ba nhánh đầu trên bốn đề bổ sung, `--focus` để chạy bốn đề đầu với giới hạn sáu công cụ, `--guided` hoặc `--direct` cho hai biến thể còn lại. Không truyền tùy chọn để đo lại hai nhánh gốc. [Kiểm tra qua trình duyệt](../../../docs/QUY-TRINH-TEST.md#kiem-file-web).

Tất cả đề đều là dữ liệu thử do bên làm harness soạn. Không có đề mù độc lập, không cố định seed và chưa đo độ ổn định qua nhiều lần. Không suy rộng ra tác vụ web, dự án lớn hoặc hiệu quả của từng skill. Mỗi lần đổi model hoặc thêm chức năng, nên kiểm tra lại bằng đề mới có đáp án độc lập.
