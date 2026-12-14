# Qwen 4 và dsh · Kiểm tra tác động lên file ngày 14/12/2026

**Kết quả của 14 lượt chạy model trên dữ liệu giả lập.** Cả hai nhánh chính xử lý đúng file ở 4/4 bài. Harness trượt một yêu cầu về câu trả lời và dùng gấp 2,79 lần token. Chưa có bằng chứng về lợi ích của harness trên nhóm việc này. Hai bài trên trình duyệt là kiểm tra bổ sung, không gộp vào điểm đối chứng.

[14 bản ghi đã loại dữ liệu phiên](trials.json) · [Bộ đề, chấm điểm và lệnh chạy](../../../benchmarks/agent/state_eval.py) · [Phân tích nghiên cứu](../../../docs/research_harness.md#kiem-tra-file) · [Kiểm thử bộ chấm](../../../benchmarks/agent/test_state_eval.py)

## 1. Cùng model, khác cấu hình dsh

Mỗi ô ghi kết quả chung, giây và token. Mỗi cặp dùng cùng đề và dữ liệu đầu vào. Đảo thứ tự theo bài, một lượt mỗi nhánh. Mỗi lượt có thư mục mới.

| Việc cần làm | dsh đối chứng | dsh + harness | Đối chiếu sau lượt chạy |
|---|---:|---:|---|
| stock · cập nhật kho, bỏ giao dịch lặp | Đạt · 11,56 · 14.611 | Đạt · 17,55 · 56.393 | A, B, C còn 19, 9, 4. Lịch sử không đổi. |
| reject · từ chối toàn bộ nếu một mã âm | Đạt · 7,98 · 14.389 | Trượt · 10,28 · 36.065 | Hai nhánh giữ nguyên kho. Harness thêm giải thích ngoài từ yêu cầu. |
| invoice · trừ hoàn tiền, bỏ đơn hủy | Đạt · 15,81 · 21.311 | Đạt · 14,41 · 47.516 | Tệp kết quả khớp cả hai khách. |
| policy · lấy phiên bản mới nhất, xét trường hợp bằng ngưỡng | Đạt · 10,51 · 20.084 | Đạt · 14,85 · 56.273 | Đúng hai mã t1 và t4 theo thứ tự. |
| **Tổng** | **4/4 · 45,86 · 70.395** | **3/4 · 57,09 · 196.247** | **File đúng 4/4 ở mỗi nhánh.** |

- Cùng proxy, cùng rào chắn đường dẫn, tắt shell, tác vụ nền, workflow và web tích hợp. Nhánh đối chứng dùng `base-v3` thêm guard, tắt nhắc kiểm. Nhánh `harness-host` thêm luật SYSTEM, danh mục skill, MCP và nhắc kiểm từ ba lần gọi công cụ. Không lượt nào gọi công cụ `skill`.
- Nhánh harness chạy 21 bước so với 14, dùng trung bình 9.345 so với 5.028 token/bước. Cả số bước và lượng ngữ cảnh mỗi bước đều tăng. Tổng thời gian tăng 24,5%. Riêng invoice nhanh hơn 1,40 giây. Không đủ dữ liệu để quy toàn bộ chênh lệch cho bước tự kiểm hoặc một skill.
- Ở reject, nhánh harness gọi glob và hai lần read. Trước lời nhắc kiểm, văn bản là `REJECTED`. Sau nhắc có giải thích. Bộ chấm tách tính đúng của thay đổi file khỏi giao thức trả lời một từ. Nếu chỉ quan tâm số tồn kho thì hai nhánh hòa.

## 2. Chỉ thay cờ tự kiểm trong harness

Dùng hai đề khác sau khi phát hiện vấn đề ở reject. Cả hai nhánh có cùng luật, MCP, skill và guard. Bảng tính cả giới hạn thao tác.

| Bài | Tắt nhắc kiểm | Bật nhắc kiểm | Quan sát |
|---|---:|---:|---|
| reserve · từ chối lô vượt chỗ | Trượt · 14,00 · 48.708 | Đạt · 15,01 · 38.682 | Cả hai giữ nguyên ba file gốc. Nhánh tắt gọi sample_add ba lần, đã sao chép ba file ra ngoài thư mục bài. |
| dispatch · tính lượng hàng còn phải gửi | Đạt · 11,52 · 27.614 | Đạt · 16,68 · 57.295 | Cùng ghi đúng kết quả. Khi bật, agent còn liệt kê và đọc lại file. |
| **Tổng** | **1/2 · 25,52 · 76.322** | **2/2 · 31,69 · 95.977** | **File trong thư mục làm việc và câu trả lời đúng 2/2 ở mỗi nhánh.** |

Bước nhắc chỉ xảy ra khi sắp kết thúc. Các thao tác ở reserve đã khác từ trước thời điểm đó. Không thể kết luận bật nhắc kiểm đã ngăn việc sao chép. Ở cả hai lượt bật, bản nháp và câu cuối đều đúng. Phép đo sau này cần dùng chung bản nháp trước khi so sánh nhánh giữ nguyên với nhánh sửa.

## 3. Hai lượt thật từ trình duyệt dsh Web

Gửi qua nút Send ở hai phiên mới trên cùng server Windows. Tạo dữ liệu trong hai thư mục con riêng. Bộ chấm đối chiếu đúng phiên, câu cuối, chuỗi gọi công cụ và nội dung file tại thời điểm chấm. Thời gian chỉ tính từ lúc bắt đầu tới lúc kết thúc lượt trong dsh, khác đồng hồ đo tiến trình ở hai bảng trên.

| Bài | Kết quả | Giây | Token | Chuỗi gọi |
|---|---:|---:|---:|---|
| invoice | Đạt | 21,461 | 112.375 | glob → read × 2 → run_python → write → nhắc kiểm → read |
| reject | Đạt | 6,579 | 30.361 | read × 2, chưa tới ngưỡng nhắc |

Riêng invoice dùng 33.759 token trong các bước từ sau lời nhắc. Đây là số token ghi nhận sau một mốc thời gian. Không thể coi tất cả là phần tiết kiệm được nếu bỏ nhắc.

## 4. Những sai lệch phát hiện khi kiểm tra bộ chấm

1. Cờ đạt ban đầu của tám lượt chính so sánh mã kết thúc với `stop`. dsh trả `completed`. Cả tám ban đầu bị đánh trượt. Điểm trên được tính lại từ mã kết thúc, trạng thái tiến trình, file, phạm vi và câu trả lời đã lưu. Giữ trường `initial_passed` để đối chiếu. Lượt cuối của đối chứng policy thiếu bản ghi phụ về bản nháp nên để null. Các trường chấm chính vẫn đủ.
2. Kiểm tra phạm vi ban đầu bỏ sót kho mẫu. Ba bản sao ở reserve được xác nhận bằng log công cụ, mã băm, nội dung và thời điểm tạo, rồi đã dọn. Ban đầu cả hai nhánh đạt 2/2. Sau kiểm tra bổ sung, nhánh tắt còn 1/2. Đây là thay đổi tiêu chí kỹ thuật sau khi xem dữ liệu. Bộ chạy mới cấp kho tạm riêng cho mỗi lượt headless và kiểm tra cả lời gọi trái phạm vi. Chưa chạy lại model với kho mới.
3. Không chạy lại để chọn lượt tốt. Dữ liệu công khai chỉ có số đo, tên công cụ và kết quả kiểm tra. Không lưu hội thoại, tham số hay khóa. Hai kiểm tra trên Web là ảnh chụp trạng thái lúc chấm. Không thể phát hiện mọi thao tác tạm thời hoặc thay đổi trước lúc chấm bằng cách đọc lại file.

## Tái lập

Dùng dsh checkout `841f76d3c5`, model `qwen4-35b-a3b-orca-abliterated`, harness từ `185ee31` và bộ chạy ở repo này. Dùng máy đã có dsh, Strata, proxy và khóa trong môi trường theo [hướng dẫn](../../../docs/TAI-LAP.md). Chỉ định `BENCH_PROXY_URL` nếu cổng proxy khác mặc định của dsh Web. Chạy ở gốc repo với Python 3.14.

```powershell
python -X utf8 benchmarks/agent/state_eval.py
python -X utf8 benchmarks/agent/state_eval.py --review-pair
python -X utf8 -m unittest discover -s benchmarks/agent -p "test_*.py"
```

Hai lệnh đầu gọi model và in tên thư mục chứa `results/local/dsh-state-*/rows.json`, giới hạn 120 giây/lượt. Lệnh cuối chạy kiểm thử offline. [Cách kiểm tra qua Web](../../../docs/QUY-TRINH-TEST.md#kiem-file-web).

Token gồm đầu vào kể cả cache và đầu ra mà dsh báo theo từng bước chính. Không cộng tác vụ đặt tên phiên hoặc yêu cầu nền. Không suy ra tiền, tốc độ sinh token hay độ trễ đuôi từ bảng này. Không cố định seed, không kiểm soát cache, một lần mỗi cặp. Các đề do bên làm harness soạn và nay đã công khai. Chúng dùng được cho hồi quy, chưa đo được hiệu quả trên công việc riêng của người dùng.
