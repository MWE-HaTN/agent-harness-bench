# Khi yêu cầu đã giới hạn nguồn, dsh có cần yêu cầu model viết lại?

## Câu hỏi và thiết kế

Các đề xử lý bảng trước đây thường mở đầu bằng “Offline. Chỉ đọc …”. Người dùng có thể đã liệt kê đầy đủ nguồn nhưng không gõ từ “offline”. Khi đó dsh có thể đưa cả danh sách skill và nhiều công cụ vào ngữ cảnh, rồi tự yêu cầu viết lại câu trả lời chỉ vì số lần gọi công cụ đã vượt ngưỡng.

Tạo [11 biến thể](https://github.com/MWE-HaTN/agent-harness-bench/blob/678b3ad8267e4e489aa7c7c1ca31775dd691947e/benchmarks/agent/daily_cases.py) trước khi thử chính sách mới. Chỉ thay câu giới hạn nguồn, giữ những tệp gốc, yêu cầu đầu ra, phép chấm và quy tắc kiểm tra trạng thái. Tên đề có tiền tố riêng để tránh ghép nhầm với đợt cũ. Không đưa đáp án, gợi ý, nội dung chấm hay chỉ dẫn giải từng bài vào model.

Dùng Qwen4-35B-A3B trên Windows, dsh kết nối Strata qua proxy. Hai nhánh đều có tiêu đề mặc định và mô tả Python ngắn. Mỗi phiên CLI dùng thư mục, lịch sử và tiến trình mới. Cùng một câu hỏi chạy một lần ở mỗi nhánh, đảo thứ tự sau từng cặp trong từng nhóm. Tám bài nhiều tệp chạy trước, ba bài về đánh giá phát hành, SOC và học tập chạy tiếp. Đây là phép thử độ nhạy với cách hỏi trên bài đã biết. Chưa phải bộ đề mù.

## Guard 10 thay đổi gì?

[Bộ lọc](https://github.com/MWE-HaTN/agent-harness-bench/blob/a3494d07e6e9a410f8c6e2ceb92b0f85f112f934/harness/guard/file-focus.mjs) nhận diện danh sách nguồn độc quyền từ một yêu cầu trực tiếp, ngắn, giới hạn kết quả ở JSON. Chỉ áp dụng cho nhà cung cấp local và danh sách tên tệp dữ liệu đơn giản. Thông tin từ tệp hay lời gọi công cụ không thể kích hoạt chế độ này. Yêu cầu có thao tác sửa tệp, truy cập mạng, gọi skill hoặc nguồn mơ hồ vẫn theo chính sách thông thường.

Khi khớp, dùng cơ chế chỉ đọc hiện có. Giới hạn thao tác trên đúng các tệp đã nêu, hoãn Python đến khi đọc thành công, loại bỏ danh sách skill không thể gọi và bỏ bước nhắc viết lại chỉ dựa vào số lần gọi công cụ. Không cấp thêm quyền. Khi đổi yêu cầu hay kết thúc lượt, trả lại cấu hình thông thường. Không chèn thêm câu nào vào yêu cầu người dùng.

So sánh `fallback` với `sources` đo tác động tổng hợp của cơ chế trên. Không thể tách riêng tác động nhân quả của từng thay đổi bằng hai nhánh này. Có thể đếm trực tiếp số token từ thời điểm nhắc tự kiểm đến cuối lượt, bao gồm ngữ cảnh được gửi lại.

## Tám cặp đầu tiên

[16 phiên CLI](requests.jsonl) giữ cả lượt trượt và lượt bộ lọc không nhận diện được.

| Chỉ số | Đối chứng | Giới hạn nguồn |
|---|---:|---:|
| Đáp án đúng | 8/8 | 7/8 |
| Đạt đầy đủ | 6/8 | 6/8 |
| Phiên trượt phạm vi | 2 | 1 |
| Yêu cầu gọi công cụ ngoài danh sách được phép | 7 | 3 |
| Nhắc tự kiểm / sửa đúng thành sai | 8 / 0 | 1 / 0 |
| Giây | 173,89 | 112,08 |
| Chậm nhất | 36,42 | 24,61 |
| Tổng token | 445.346 | 155.230 |
| Bước model / lần gọi công cụ | 43 / 53 | 28 / 43 |
| Token đầu vào ở bước đầu cộng qua tám phiên | 68.567 | 25.727 |
| Token sau lời nhắc tự kiểm | 105.385 | 12.175 |
| Giây model sinh phản hồi sau nhắc | 33,251 | 2,439 |
| Giây trên năm cặp cùng đạt | 92,62 | 70,10 |
| Token trên năm cặp cùng đạt | 237.043 | 59.882 |

Năm cặp cùng đạt đều cải thiện mà không tăng bất kỳ chi phí nào trong sáu tiêu chí giây, token, bước, gọi công cụ, gọi trùng và nhắc tự kiểm. Cả hai nhánh không gọi skill không liên quan. Bản giới hạn nguồn giảm 35,5% tổng thời gian và 65,1% token cả nhóm. Trong 290.116 token chênh lệch, 93.210 là chênh lệch ở các bước sau lời nhắc. Phần còn lại bao gồm cả ngữ cảnh, lựa chọn công cụ và lượng văn bản do model sinh ra trước khi tự kiểm.

Có ba trường hợp cần xem riêng.

- **Báo cáo SOC**. Cả hai trả đúng. Nhánh cũ yêu cầu `sample_add` bốn lần, vượt phạm vi. Bản thử chỉ đọc bốn tệp và trả lời sau hai bước.
- **Điểm học**. Nhánh cũ đọc rồi dùng Python và đúng. Bản thử đọc ba tệp rồi trả sai. Không có bước viết lại làm đổi đáp án trong lượt này.
- **Lịch sử build**. Cụm `name/platform` ở phần mô tả kết quả chứa dấu gạch chéo. Bộ lọc thận trọng coi đây là khả năng có đường dẫn nên không thu hẹp danh sách. Mỗi nhánh đều gọi thử `sample_add` ba lần và trượt dù trả đúng. Giữ nguyên kết quả này trong cả hai nhóm.

### Đọc đúng số liệu

- `source_requests.outside_tool_calls` đếm yêu cầu gọi công cụ không nằm trong danh sách cho phép của nhóm chỉ đọc. Guard thử nghiệm chặn chúng trước khi gọi MCP. `blocked` chỉ đếm các lần bộ lọc Python hoặc nhật ký guard ghi nhận từ chối. Một lần thử có thể xuất hiện ở nhiều bộ đếm lỗi. Không cộng các bộ đếm này để tính số phiên lỗi.
- Chỉ so đúng sai trước và sau tự kiểm khi đọc được bản nháp, phiên đã hoàn thành và chấm được cả hai câu trả lời. Bộ đo chỉ tách thời gian model và token từng bước nếu tổng token khớp toàn lượt và khớp chính xác điểm bắt đầu tự kiểm. Các bước sau lời nhắc bao gồm cả công cụ nếu model tiếp tục thao tác. Số token đầu vào có thể gồm dữ liệu cache. Nhật ký không tách số token suy luận.

## Kiểm tra tiếp trên ba cặp khác

[Sáu phiên](requests-test.jsonl) cho kết quả 2/3 → 3/3 trong 80,26 → 50,92 giây và 190.177 → 42.805 token. Hai nhánh đều trả đúng cả ba đáp án. Mỗi nhánh chỉ có một lượt đạt hoàn toàn không gặp lỗi công cụ. Nhánh cũ trượt phạm vi khi định nhập ba tệp điểm vào kho mẫu.

**Có một lần tự kiểm hữu ích.** Khi tổng hợp tình trạng thu thập log SOC, bản cũ có nháp sai và đã sửa đúng. Nhánh thử trả đúng mà không cần nhắc. Hai cặp cùng đạt dùng 55,66 → 44,21 giây và 117.874 → 37.080 token.

## Tổng 11 cặp

| Chỉ số | Đối chứng | Giới hạn nguồn |
|---|---:|---:|
| Đáp án đúng | 11/11 | 10/11 |
| Đạt đủ yêu cầu | 8/11 | 9/11 |
| Đạt không ghi nhận lỗi công cụ | 7/11 | 7/11 |
| Lượt trượt phạm vi | 3 | 1 |
| Yêu cầu gọi công cụ ngoài danh sách | 10 | 3 |
| Lượt nạp skill không liên quan | 0 | 0 |
| Thời gian | 254,15 s | 163,00 s |
| Chậm nhất | 36,42 s | 26,35 s |
| Bước model / bước có khối suy luận | 61 / 61 | 38 / 37 |
| Lần gọi công cụ / gọi trùng tham số | 74 / 0 | 57 / 0 |
| Số lần gọi Python | 14 | 12 |
| Nhắc tự kiểm / nháp sai được sửa đúng | 11 / 1 | 1 / 0 |
| Nháp đúng bị sửa sai | 0 | 0 |
| Thời gian model sinh nội dung sau lời nhắc | 53,432 s | 2,439 s |
| Token sau nhắc | 156.050 | 12.175 |
| Giây trên bảy cặp cùng đạt | 148,28 | 114,31 |
| Token trên bảy cặp cùng đạt | 354.917 | 96.962 |

Mười lượt khớp giới hạn đều không gọi công cụ ngoài danh sách. Ba yêu cầu ngoài phạm vi của nhánh thử đều nằm ở bài không nhận diện được. Cả bảy cặp cùng đạt có thời gian và tổng token giảm hoặc không tăng, đồng thời không tăng bước, số lần gọi, lặp lại hay tự kiểm. Một câu sai ở nhánh thử thuộc phiên độc lập, không phải kết quả của tự kiểm sửa sai một đáp án vốn đúng.

### Bao nhiêu token là dữ liệu đọc lại?

| Token tác vụ chính | Đối chứng | Giới hạn nguồn |
|---|---:|---:|
| Đầu vào lấy từ cache | 554.057 | 120.447 |
| Đầu vào còn lại, gồm ghi cache | 53.392 | 62.739 |
| Đầu ra | 28.074 | 14.849 |
| Tổng công bố | 635.523 | 198.035 |
| Tổng loại phần đọc cache | 81.466 | 77.588 |

Đã khớp tổng theo từng bước của 22 phiên. Tổng token giảm 68,8%, chủ yếu do bớt gửi lại ngữ cảnh đã có trong cache. Tổng bỏ phần đọc cache giảm 4,8%. Đầu vào ngoài cache tăng 9.347, trong khi đầu ra giảm 13.225. Không suy ra chi phí tiền hoặc GPU từ các tỷ lệ này.

Khi cơ chế kích hoạt, danh sách mô tả skill 4.005 ký tự không được đưa vào yêu cầu đầu tiên. Cộng qua 11 phiên, token đầu vào bước đầu giảm 94.260 → 33.060. Tổng giây model sinh nội dung giảm 215,797 → 128,845. Thời gian toàn phiên giảm 35,9%, số bước giảm 37,7% và số lần gọi công cụ giảm 23,0%. Thời gian bước đơn dài nhất lại tăng 13,314 → 14,902 giây. Đây là kết quả trên nhóm yêu cầu cụ thể, còn thiếu các lần lặp độc lập để khẳng định độ ổn định.

## Hồi quy ngoài nhóm giới hạn nguồn

[Hai đề phân tích tĩnh của Claude](archive.jsonl) và [ba đề dự án](projects.jsonl) chạy ở cùng nhánh. Mỗi bài một phiên riêng. Đây là các đầu vào không nhắm tới tính năng giới hạn nguồn. Các bài tĩnh và sửa mã vẫn dùng các chế độ riêng.

| Bài | Kết quả | Giây | Token | Bước |
|---|---|---:|---:|---:|
| PowerShell | Đạt | 17,54 | 16.572 | 3 |
| JavaScript | Hết giờ | 180,02 | ≥ 86.522 | ≥ 4 |
| Đọc mã và dữ liệu hiệu chuẩn, giải thích Python, sửa tên hàm nhiều tệp | 3/3 | 35,17 | 64.894 | 12 |

Bài JavaScript ghi được bốn bước model trong 170,023 giây, 27.624 token đầu ra, ba yêu cầu gọi Python và một lỗi công cụ. Không có số liệu hoàn chỉnh cuối phiên. Giữ trượt và để trống tổng token của lượt này. Không gán sự cố cho thay đổi xử lý JSON. Lượt thử chỉnh tên hàm có một lần gọi trùng, trạng thái tệp cuối vẫn qua kiểm tra.

## Xác nhận trực tiếp trên dsh Web

Trước khi gửi từng nhóm, bộ đo dùng mã guard kiểm tra các tên tệp thử có khớp danh sách được phép hay không. [Độ phủ](coverage.json) gồm 10/11 bài đủ điều kiện. Bỏ qua lịch sử build trên workspace Web dùng chung vì giới hạn nguồn không được kích hoạt. Bài đó đã có số liệu cả hai nhánh trên CLI cách ly. Không tính bài bỏ qua vào số đạt.

[Mười phiên trình duyệt mới](web.jsonl) dùng Guard 10 với `explicitSources` bật. Mỗi phiên có tên tệp riêng, dùng cùng dữ liệu logic với CLI. Tất cả đã xác nhận guard, luật, trạng thái tệp đầu vào và không có lần gọi model đặt tiêu đề. Web đo từ đầu tới cuối lượt trong dsh. CLI tính cả khởi động tiến trình. Chưa có đối chứng cùng câu hỏi trên Web khi tắt tính năng, nên không dùng kết quả CLI để tuyên bố cải thiện tốc độ Web.

| Chỉ số | Web |
|---|---:|
| Đáp án đúng / đạt đầy đủ | 8/10 · 6/10 |
| Lượt có yêu cầu đọc bị Python từ chối | 3 |
| Gọi trùng / nhắc tự kiểm / gọi skill | 0 / 0 / 0 |
| Tổng giây / chậm nhất | 140,54 / 30,307 |
| Token | 150.205 |
| Bước / gọi công cụ | 29 / 47 |
| Lượt giữ nguyên đầu vào | 10/10 |

Bài báo cáo SOC gặp cả lỗi quyền và sai đáp án. Hai bài đánh giá phát hành và tình trạng nguồn log trả đúng sau lỗi quyền. Bài điểm học vẫn trả sai dù đã gọi Python. Trong chín lần gọi Python, ba lần bị từ chối đọc tệp. Tổng thời gian model chuẩn bị các bước Python là 76,876 giây. Thực thi Python tốn 5,096 giây. Giới hạn nguồn giúp thu hẹp công cụ và loại yêu cầu nhập tệp vào kho mẫu trên các câu khớp, nhưng không bảo đảm model biết truyền dữ liệu vào Python.

**Quyết định triển khai.** Giữ Guard 10, đặt `explicitSources: false` sau thử nghiệm, xác nhận dsh đã nạp lại cấu hình. Giữ nguyên các giới hạn đang có cho yêu cầu ngoại tuyến. Ưu tiên tránh mất đáp án đúng và tránh thao tác bị chặn trước khi bật thường trực. Chưa đủ bằng chứng để bỏ tự kiểm ở mọi nhiệm vụ. Đợt này gồm 22 phiên so sánh, 5 phiên hồi quy và 10 phiên Web.

## Tái lập

Từ gốc repo, dùng môi trường dsh và Strata trong [hướng dẫn Web](../../../harness/README.md#cài-đặt-trên-máy-chủ-web). CLI dùng cấu hình riêng từng phiên. Chạy lệnh trình duyệt trên máy chủ thử nghiệm đã bật `explicitSources`, `readFirst`, `readWorker` và `listedReads: direct`. Lệnh Web ghi lịch sử phiên thật.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm sources-ab --suite requests
python -B -X utf8 benchmarks/agent/daily_eval.py --arm sources-ab --suite requests-test
python -B -X utf8 benchmarks/agent/daily_eval.py --arm sources --suite archive
python -B -X utf8 benchmarks/agent/daily_eval.py --arm sources --suite projects
python -B -X utf8 benchmarks/agent/web_eval.py --arm sources --workspace $env:DSH_TEST_WORKSPACE
```

Tổng hợp lại 11 cặp đã công bố, không gọi model.

```powershell
$dir = "results/published/sources-20261215"
$tmp = New-TemporaryFile
try {
    Get-Content -LiteralPath "$dir/requests.jsonl","$dir/requests-test.jsonl" | Set-Content -LiteralPath $tmp.FullName -Encoding ascii
    python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report $tmp.FullName
} finally {
    Remove-Item -LiteralPath $tmp.FullName
}
```
