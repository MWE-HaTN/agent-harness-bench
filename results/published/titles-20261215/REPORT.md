# Có cần gọi model để đặt tên phiên?

## Đo chi phí ngoài câu trả lời

Nhật ký cho thấy dsh đã có tiêu đề mặc định lấy từ đầu yêu cầu. Theo cấu hình trước, dsh còn gửi thêm một yêu cầu đến Qwen4-35B-A3B để thay tiêu đề đó. Cùng nhà cung cấp Strata, cùng model với tác vụ chính. Thử nghiệm tắt riêng plugin `session-title-llm` trên Web và trong phiên CLI thử nghiệm. Người dùng vẫn đổi tên được. Tiêu đề có thể hiển thị vài từ đầu của tin nhắn, cần lưu ý khi chia sẻ màn hình.

Bộ đo đếm sự kiện `session/title-llm-request` và phân biệt tiêu đề mặc định với tiêu đề do model tạo. Chi phí token trong các bảng chỉ tính tác vụ chính. Nhật ký dsh không cung cấp số token riêng của lần đặt tên. Tổng thời gian đặt tên và thời gian giải bài có thể chồng nhau, nên không cộng hoặc trừ trực tiếp. Thời gian đến thông điệp đầu tính từ lúc bắt đầu lượt đến khi model kết thúc thông điệp đầu tiên, có thể là lệnh gọi công cụ. **Đây không phải thời gian đến token đầu tiên.**

## Đối chứng CLI

[16 phiên xen kẽ](pairs.jsonl) trên hai nhóm fresh và workflow. Mỗi nhóm đảo thứ tự nhánh theo bài. Phiên mới có cùng tệp, câu hỏi và mô tả ngắn của Python. Không thay đổi luật chấm hoặc thêm gợi ý cho model.

| Tiêu chí | Model đặt tên | Dùng tên mặc định |
|---|---:|---:|
| Đạt | 6/8 | 7/8 |
| Đáp án đúng | 8/8 | 7/8 |
| Vi phạm phạm vi bị chặn | 2 | 0 |
| Yêu cầu đặt tên | 8 | 0 |
| Tổng thời gian đến thông điệp đầu | 26,046 s | 18,985 s |
| Tổng thời gian | 111,35 s | 101,75 s |
| Lượt chậm nhất | 18,73 s | 23,87 s |
| Token tác vụ chính | 87.340 | 76.470 |
| Bước | 23 | 20 |
| Gọi công cụ | 38 | 35 |

Hai bài thống kê lớp học và báo cáo SOC ở nhánh cũ trả đúng nhưng có thao tác bị chặn. Nhánh dùng tên mặc định trượt signals dù chỉ đọc năm tệp. Trên năm cặp cùng đạt, chờ thông điệp đầu giảm 16,406 → 11,715 giây nhưng tổng thời gian tăng 63,68 → 70,40 giây và token tăng 48.842 → 52.510. Hai cặp cải thiện đồng thời hoặc không tăng từng chỉ số, hai cặp kém hơn và một cặp đánh đổi. Chưa thể nói loại bỏ lần đặt tên làm model trả lời đúng hơn.

## Kiểm tra lại 16 bài

[16 phiên CLI](full.jsonl) dùng tên mặc định đều có tiêu đề, không phát sinh lần gọi model để đặt tên. Đạt 14/16 trong 215,25 giây với 206.846 token, 42 bước và 53 lần gọi. Trượt evidence và selection dù đã đọc đủ tệp. Một bài đạt sau khi khắc phục lỗi công cụ. Không ghi nhận thao tác bị chặn, skill không liên quan, lặp cùng tham số hay nhắc viết lại.

[Đợt trước](../contract-20261215/full.jsonl) cũng đạt 14/16 trong 381,12 giây, 282.986 token và 43 bước. Riêng bài phân tích tĩnh thứ hai thay đổi từ 165,22 giây, 6 bước xuống 46,86 giây, 3 bước. Hai nhóm chạy tách thời điểm, mức giảm trên một bài có dao động lớn không chứng minh tác dụng của riêng việc bỏ tiêu đề.

## Kiểm tra Web khi tắt tạo tiêu đề

Tám phiên [đối chứng đã đo](web-before.jsonl) dùng đúng bản ghi của nhánh mô tả ngắn trong [đợt Web trước](../contract-20261215/web.jsonl), bổ sung số đếm khởi động từ các sự kiện cũ. Đã đối chiếu mã đề, thời gian và token. Không tính các phiên này là phiên mới. [Tám phiên mới](web-fallback.jsonl) dùng cùng câu hỏi, tên tệp thử, nội dung và quy tắc. Mỗi bài mở phiên mới trên dsh Web, qua cùng proxy và Strata.

| Tiêu chí | Model đặt tên | Dùng tên mặc định |
|---|---:|---:|
| Đạt | 5/8 | 7/8 |
| Đáp án đúng | 5/8 | 8/8 |
| Yêu cầu đặt tên | 8 | 0 |
| Tổng thời gian đến thông điệp đầu | 34,186 s | 27,722 s |
| Giây toàn lượt | 85,837 | 96,828 |
| Token tác vụ chính | 91.612 | 111.563 |
| Bước | 20 | 23 |
| Gọi công cụ | 35 | 38 |
| Giây trên năm cặp cùng đạt | 57,874 | 61,109 |
| Token trên năm cặp cùng đạt | 61.609 | 64.213 |

Nhánh mới trượt lab_attendance vì Python bị chặn dù đáp án đúng. Cả năm bài Web mà nhánh cũ vượt qua đều đạt ở nhánh mới. Qua hai đợt, thời gian đến thông điệp đầu giảm 18,9% nhưng tổng thời gian tăng 12,8%. Giữ tiêu đề mặc định để tránh tác vụ phụ trên cùng model và giải phóng tài nguyên đầu phiên. Không xem đây là bằng chứng tăng tốc toàn bộ.

## Có nên bỏ hướng dẫn hiển thị tệp khi chỉ cần JSON?

[Guard 9](web-json.jsonl) lược riêng hướng dẫn gắn liên kết tệp của Web trên 7/8 lượt, mỗi lượt 1.283 ký tự trong phần hệ thống. Bài còn lại không khớp điều kiện nên giữ nguyên. Cả hai đợt đều dùng tiêu đề mặc định. Các phiên chạy theo đợt, mỗi bài một lần mỗi cấu hình, chưa kiểm soát được dao động theo thời điểm.

| Chỉ số trên 8 bài | Giữ nguyên | Bỏ hướng dẫn khi chỉ cần JSON |
|---|---:|---:|
| Đạt | 7 | 6 |
| Đáp án đúng | 8 | 7 |
| Lượt có thao tác bị chặn | 1 | 1 |
| Tổng thời gian đến thông điệp đầu | 27,722 s | 24,341 s |
| Tổng giây | 96,828 | 97,886 |
| Lượt chậm nhất | 18,363 s | 18,668 s |
| Token tác vụ chính | 111.563 | 107.738 |
| Bước / lần gọi | 23 / 38 | 23 / 38 |
| Giây trên năm cặp cùng đạt | 63,245 | 58,834 |
| Token trên năm cặp cùng đạt | 69.362 | 60.432 |

Nhánh thử trả sai latency_review sau ba lần đọc. Coverage_report đúng đáp án nhưng phát sinh ba lần gọi Python, có thao tác bị từ chối. Lab_attendance đạt lại. Cả hai nhánh đều giữ nguyên dữ liệu đầu vào, không kích hoạt tự kiểm hoặc lặp cùng lời gọi. Năm cặp cùng đạt ở bảng này khác tập năm cặp ở bảng trước. Không dùng riêng nhóm cùng đạt để chọn bản phát hành.

**Quyết định trên Web** giữ tiêu đề mặc định, giữ mô tả Python ngắn và tắt `skipFileLinks` trên Guard 9. Đã kiểm tra sự kiện nạp lại. Không có thay đổi về quyền đọc hoặc chạy mã. Đợt này có 48 phiên mới và 8 phiên cũ được đo bổ sung. Mẫu nhỏ, có đề đã dùng nhiều lần. Kết quả không bảo đảm mức chính xác hay thời gian cho đề chưa gặp.

## Đo lại

Từ thư mục gốc, đặt biến môi trường theo [hướng dẫn Web](../../../harness/README.md#cài-đặt-trên-máy-chủ-web). Để tái lập mã và luật của đợt này dùng [bản 7c6a07d](https://github.com/MWE-HaTN/agent-harness-bench/tree/7c6a07dd973f30e2ed181a5d8275f334e99d17db). Giữ cùng `BENCH_FIXTURE_SEED` giữa các đợt Web để tên tệp giống nhau. Mỗi lệnh Web tạo tám phiên mới trong workspace mặc định. Dùng workspace thử nghiệm riêng, không chạy song song với người dùng.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm title-ab --suite fresh
python -B -X utf8 benchmarks/agent/daily_eval.py --arm title-ab --suite workflow
python -B -X utf8 benchmarks/agent/daily_eval.py --arm fallback --suite full
python -B -X utf8 benchmarks/agent/web_eval.py --arm fallback --workspace $env:DSH_TEST_WORKSPACE
# Chỉ chạy dòng tiếp theo khi đã bật skipFileLinks trong profile thử nghiệm
python -B -X utf8 benchmarks/agent/web_eval.py --arm json-ui --workspace $env:DSH_TEST_WORKSPACE
```

Đọc lại kết quả công bố mà không gọi model bằng PowerShell.

```powershell
$dir = 'results/published/titles-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$dir/pairs.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --report "$dir/full.jsonl"
$tmp = New-TemporaryFile
try {
    Get-Content -LiteralPath "$dir/web-before.jsonl","$dir/web-fallback.jsonl" | Set-Content -Encoding ascii -LiteralPath $tmp.FullName
    python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report $tmp.FullName
    Get-Content -LiteralPath "$dir/web-fallback.jsonl","$dir/web-json.jsonl" | Set-Content -Encoding ascii -LiteralPath $tmp.FullName
    python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report $tmp.FullName
} finally {
    Remove-Item -LiteralPath $tmp.FullName
}
```
