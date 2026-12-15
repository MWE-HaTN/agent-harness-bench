# Sửa dự án trên dsh Web và kiểm tra đường dẫn trước khi ghi

**Kết luận** · Qwen4-35B-A3B trên dsh Web qua Strata đạt 24/24 phiên sửa tệp ở hai vòng. Giữ kiểm tra đích ghi và kiểm tra sau sửa. Tắt thử nghiệm rút gọn hướng dẫn liên kết. Với 10 cặp thực sự thay đổi đầu vào, thử nghiệm chậm hơn 23,7% và dùng thêm 35 token. CLI đạt 18/20, bài JavaScript hết giờ và bài tổng hợp bằng chứng sai câu trả lời.

## Thay đổi

[Kiểm tra bản vá](https://github.com/MWE-HaTN/agent-harness-bench/commit/5c9aa4b) đọc các đường dẫn trong trường `input` mà dsh gửi khi gọi `apply_patch`. Phiên bản trước chỉ xem trường đường dẫn bên ngoài nội dung bản vá. Không có bằng chứng model đã ghi ra ngoài ở các lượt cũ. Thiếu kiểm tra trước lệnh là vấn đề cần sửa ngay cả khi có chốt khác trong dsh.

- Xét tệp thêm, cập nhật, xóa và cả hai tên khi di chuyển trước khi cho thực hiện. Từ chối bản vá thiếu đích, đích ngoài thư mục làm việc, tệp được bảo vệ và đường dẫn không xác minh được. Kiểm tra đích sau phân giải khi ghi và từ chối tệp có nhiều liên kết cứng. Ghi SHA-256 thay cho nội dung đầu vào bị chặn trong nhật ký cục bộ.
- [Kiểm thử](../../../benchmarks/agent/test_daily.py) dùng thư mục tạm và dữ liệu giả. Luật kiểm tra nằm trong ứng dụng, chưa cô lập tài khoản Windows hay loại trừ thay đổi đường dẫn đồng thời.
- [Bộ đo Web](https://github.com/MWE-HaTN/agent-harness-bench/commit/b9a474c) dùng trình duyệt thật điều khiển dsh đang chạy tại máy. Mỗi bài tạo thư mục trống mới, ghi tệp tổng hợp, đăng ký workspace bằng API cục bộ của dsh và chọn đúng workspace trước khi gửi đề. Chỉ nhận phiên dsh có đúng đường dẫn, yêu cầu, thời gian, nhà cung cấp và luật. Không cấp thêm quyền khi model yêu cầu.
- Hết phiên, gỡ đăng ký thư mục thử, chấm tệp thật theo bộ chấm CLI và đối chiếu danh sách tệp thay đổi. Dọn từng tệp trong thư mục tạm khi vẫn xác nhận được cấu trúc. Không xóa đệ quy workspace, không chạy mã đã sửa. Nhật ký phiên ở lại trên máy. Dữ liệu công khai không chứa văn bản đề, phản hồi, đường dẫn, đối số hay mã phiên.

## Đối chiếu CLI trước và sau kiểm tra đường dẫn

Cùng Qwen4-35B-A3B, Strata và chính sách `checked-edit` với `verifyEdits: true`, `staticText: json`, không rút gọn danh mục hay bật tự rút ngắn câu trả lời. Sáu bài có cùng băm yêu cầu và dữ liệu đầu vào. Mốc trước dùng vòng đầu tiên của nhóm [bốn đề](../edit-catalog-20261215/edit-focus.jsonl) và [hai đề chuyển giao](../edit-catalog-20261215/edit-holdout.jsonl) ở đợt Guard 28. Mốc mới gồm [bốn đề](edit-focus.jsonl) và [hai đề chuyển giao](edit-holdout.jsonl) trong các phiên mới.

| Chỉ số | Mốc trước | Mốc mới |
|---|---:|---:|
| Đạt | 6/6 | 6/6 |
| Giây | 107,74 | 133,95 |
| Bước | 32 | 31 |
| Gọi công cụ | 70 | 72 |
| Lệnh trùng | 1 | 5 |
| Tổng token | 213.080 | 220.751 |
| Đầu vào ngoài cache đọc | 36.575 | 38.398 |
| Đầu ra | 10.790 | 14.845 |
| Lần gọi apply_patch | 3 | 4 |

Bản mới kiểm tra 25 lượt nội dung tệp. Không có lỗi công cụ, yêu cầu quyền hay skill thừa trong sáu lượt này. Thời gian tăng 26,21 giây, riêng bài đổi tham số tăng 18,27 giây. Mã băm xác nhận đề giống nhau nhưng hai đợt khác thời điểm, số lệnh và lượng văn bản sinh khác nhau. Chưa thể quy mức tăng cho bộ lọc.

Số liệu thời gian theo bước cho thấy model tạo lệnh trong 81,866 → 105,686 giây trên cả sáu bài. Tổng thời lượng các lệnh thực thi là 5,112 → 4,734 giây, có thể gồm lệnh song song. Riêng bài đổi tham số, model chuẩn bị lệnh mất 14,881 → 31,502 giây, thực thi 0,872 → 1,347 giây và bước trả lời cuối 1,291 → 2,624 giây. Số token tạo lệnh tăng 1.875 → 4.326. Dữ liệu cho thấy phần lớn thời gian tăng ở bước tạo lệnh.

## Các lượt hồi quy CLI khác

- [Năm việc hằng ngày](daily.jsonl) đạt 5/5 trong 54,38 giây, 58.888 token và 13 bước. Có hai lệnh trùng.
- [Hai đề Claude đã chọn](archive.jsonl) đạt 2/2 trong 107,06 giây, 98.357 token và 9 bước. Một lỗi công cụ ở bài PowerShell trước khi hoàn thành. Cả hai bài gọi một skill liên quan. Không chạy đủ 20 đề, không chạy mẫu.


## Cùng dự án trên CLI và Web

[Web đối chứng](web.jsonl) dùng dsh Web với Guard 29. Cả sáu mã băm khớp với hai nhóm CLI ở trên. Mỗi phiên Web dùng thư mục tạm riêng. Bộ đo kiểm tra tệp được phép ghi, nội dung cuối, câu trả lời, lệnh đã gọi, yêu cầu quyền và nhật ký kiểm tra sau sửa. Chỉ dọn những tệp đã tạo khi xác nhận cấu trúc thư mục vẫn an toàn.

| Chỉ số chung của sáu phiên | CLI | Web |
|---|---:|---:|
| Đạt mọi điều kiện | 6/6 | 6/6 |
| Từ đầu đến cuối lượt dsh (giây) | 119,768 | 122,007 |
| Tổng token | 220.751 | 278.023 |
| Đọc cache | 167.508 | 219.515 |
| Đầu vào trừ phần đọc cache | 38.398 | 44.743 |
| Đầu ra | 14.845 | 13.765 |
| Bước / gọi công cụ | 31 / 72 | 34 / 78 |
| Lệnh trùng / đọc lại sau lệnh ghi | 5 / 5 | 6 / 5 |
| Trung vị tới phần sinh đầu của bước đầu (ms) | 1.904,5 | 2.200 |
| Ký tự hướng dẫn hệ thống / danh mục skill khi khởi tạo | 2.348 / 4.005 | 6.481 / 5.760 |

CLI mất 133,95 giây nếu tính cả khởi động tiến trình và các chi phí bên ngoài lượt. Không có số tương đương cho toàn bộ thao tác trình duyệt. 52.007 trong 57.272 token chênh lệch là phần đọc cache. Thứ tự hai bài đầu và môi trường chạy khác nhau. Để kiểm tra tác động của hướng dẫn giao diện, thí nghiệm bên dưới chỉ so Web với Web.

## Hướng dẫn liên kết tệp trên Web

[Guard 30](https://github.com/MWE-HaTN/agent-harness-bench/commit/9e6ccb4) thử bỏ đúng mục hướng dẫn trình bày liên kết tệp của dsh khi đang sửa mã có kiểm tra và người dùng yêu cầu chỉ trả JSON. Giữ nguyên quyền, danh mục skill, nội dung công việc và cách chấm. Bài refactor chỉ đề cập JSON, do đó giữ hướng dẫn để kiểm tra trường hợp cờ không can thiệp.

Đo hai vòng, đổi thứ tự nhánh. Vòng một chạy [tắt](web.jsonl) rồi [bật](web-trial.jsonl). Vòng hai chạy [bật](web-trial-repeat.jsonl) rồi [tắt](web-repeat.jsonl). Phiên tắt đầu dùng mã Guard 29. Ba nhóm sau dùng Guard 30. Ngay trong vòng hai cả hai nhánh cùng phiên bản. Mỗi lượt bắt đầu từ dự án mới, không kèm đáp án hay lời giải trước. Có 6 đề khác nhau, chưa có đề mù độc lập trong nhóm này.

| Vòng | Cờ | Đạt | Giây | Chậm nhất | Tổng token | Đầu vào trừ đọc cache | Bước | Lệnh trùng |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Tắt | 6/6 | 122,007 | 35,357 | 278.023 | 44.743 | 34 | 6 |
| 1 | Bật | 6/6 | 134,600 | 34,566 | 254.441 | 46.047 | 33 | 9 |
| 2 | Bật | 6/6 | 179,385 | 65,273 | 296.459 | 48.820 | 36 | 18 |
| 2 | Tắt | 6/6 | 140,838 | 38,420 | 276.202 | 44.494 | 34 | 3 |

24 phiên đều đúng nội dung và phạm vi, không gọi skill, không xin quyền, không có lượt tự kiểm sửa câu trả lời. Kiểm tra được 100 lượt tệp thay đổi, 101 lần kiểm tra sau ghi vì một tệp có thể được sửa nhiều lần. Mỗi phiên có nhật ký hoàn tất riêng. Đã xác nhận cả 24 thư mục tạm được dọn và Web trở về workspace mặc định.

### Tách các phiên thực sự thay đổi đầu vào

Trong mỗi vòng có 5 cặp giảm mục hướng dẫn từ 6.481 xuống 5.198 ký tự. Hai cặp refactor không đổi được tính trong bảng trên và loại khỏi riêng bảng này.

| Chỉ số trên 10 cặp có tác động | Tắt | Bật |
|---|---:|---:|
| Đạt | 10/10 | 10/10 |
| Thời gian (giây) | 238,275 | 294,747 |
| Tổng token | 482.800 | 482.835 |
| Đọc cache | 382.638 | 371.631 |
| Đầu vào trừ đọc cache | 75.864 | 81.495 |
| Đầu ra | 24.298 | 29.709 |
| Bước | 58 | 59 |
| Số lệnh | 145 | 154 |
| Lệnh trùng | 7 | 25 |
| Đọc lại sau lệnh ghi | 6 | 24 |
| Trung vị tới phần sinh đầu ở bước đầu (ms) | 2.417,5 | 2.433,5 |

Cờ bật nhanh hơn ở 5 cặp, chậm hơn ở 5 cặp. Tổng thời gian tăng 56,472 giây (+23,7%). Phần đọc cache giảm 11.007 token. Đầu vào còn lại tăng 5.631 và đầu ra tăng 5.411 token, bù hết phần tiết kiệm. Tính cả refactor, tổng token giảm 3.325 nhưng hai lượt không can thiệp đã giảm 3.360. Quy toàn bộ mức giảm cho cờ sẽ dẫn tới kết luận sai.

### Qwen mất thời gian ở đâu

[Chi phí từng bước](steps.jsonl) được tính lại từ nhật ký cục bộ sau khi chạy, lưu riêng để giữ nguyên các dòng đo gốc. Ghép theo đề và tất cả các bộ đếm chi phí theo nhóm, yêu cầu khớp duy nhất, đúng thứ tự công cụ, tổng token và số bước. Mỗi bước có số lệnh, thời gian từ đầu bước tới thông điệp của model, token vào và ra. Chia danh sách lệnh trong dòng gốc theo số lệnh ở từng bước. Nếu bước gọi công cụ ghi thì tính cả bước vào nhóm ghi. Thời gian này gồm cả chờ phản hồi và sinh văn bản, không đo riêng thời gian GPU.

| Thời gian model trên cả 12 cặp (giây) | Tắt | Bật |
|---|---:|---:|
| Gọi công cụ trước lần ghi đầu | 101,171 | 97,391 |
| Tạo lệnh ghi | 119,506 | 142,691 |
| Gọi công cụ khác sau lần ghi đầu | 10,974 | 32,283 |
| Trả lời không gọi công cụ | 19,243 | 29,628 |

- Ở vòng một, bài SOC tăng từ 17,317 lên 34,566 giây. Bước tạo lệnh cộng lại tăng 15 giây, tổng thời gian thực thi lệnh chỉ tăng 0,266 giây.
- Ở vòng hai, bài đổi cấu trúc báo cáo tăng từ 21,439 lên 65,273 giây. Qwen mất 29,511 giây tạo bản vá và 20,056 giây tạo 12 lệnh đọc lại sau đó. Phần thực thi cả 28 lệnh cộng lại mất 1,623 giây. Các lệnh có thể chạy song song. Bước đọc lại không phải yêu cầu viết lại của Guard.
- Một cặp trên chiếm 43,834 giây chênh lệch. Nếu bỏ cả hai lượt của cặp đó để kiểm tra độ nhạy, 9 cặp có tác động còn lại vẫn chậm hơn 5,8%. Bảng chính giữ đầy đủ các lượt.

**Quyết định** giữ `skipFileLinks: false`. Chưa có bằng chứng việc lược hướng dẫn giúp giảm chi phí trên Web. Không suy ra cờ là nguyên nhân duy nhất khiến Qwen đọc lại. Mới đo hai vòng, có biến động về cách tạo bản vá, độ dài đầu ra và thời gian chờ. Đọc lại có thể hữu ích để xác nhận nội dung. Không chặn đọc lại chỉ để giảm số lệnh.

## Hồi quy CLI sau khi thay đổi Guard

Cờ rút gọn chỉ thử trên Web. Hai nhóm CLI vẫn dùng `checked-edit`, không thử lược hướng dẫn giao diện. Kết quả CLI cho thấy biến động qua các thời điểm, không đo tác động của cờ.

[Đề Claude](archive-repeat.jsonl) đạt **1/2**. PowerShell đạt trong 29,11 giây với 20.088 token. JavaScript hết giờ sau 180,03 giây ở cùng giới hạn 180 giây, đã ghi nhận ít nhất 262.997 token qua 11 bước. Không có tổng token hoàn chỉnh cho hai phiên. Lượt đầu JavaScript đạt trong 76,14 giây với 71.204 token. Hai đề này không đại diện đủ 20 đề cũ.

- Lượt trượt có 8 lệnh Python, 4 lỗi công cụ, 0 lệnh trùng nguyên dạng. Riêng lúc tạo 8 lệnh Python đã mất 145,893 giây và 22.037 token đầu ra. Tổng thời gian thực thi 8 lệnh là 4,527 giây. Đếm lệnh giống hệt sẽ bỏ sót các lần thử khác tham số nhưng không đến được câu trả lời.
- Trong các tệp `archive*.jsonl` đã công bố, bốn lượt JavaScript khớp cùng mã băm đầu vào. Hai lượt dùng skill liên quan đều đạt trong [42,58](../brief-20261215/archive.jsonl) và [76,14 giây](archive.jsonl). Hai lượt không dùng skill gồm một lượt đạt trong [120,57 giây](../edit-catalog-20261215/archive.jsonl) và một lượt hết giờ. Mẫu nhỏ, khác phiên bản và model tự chọn skill. Không đủ căn cứ ép dùng skill.

[Năm việc hằng ngày](daily-repeat.jsonl) đạt **4/5** trong 97,23 giây, 74.994 token, 15 bước, hai lệnh trùng. Bài tổng hợp bằng chứng trượt dù đã đọc đủ ba tệp trong phạm vi, không lỗi công cụ hay tự kiểm. Cùng mã băm đầu vào, lần trước đạt trong 13,69 giây. Ở lần trượt mất 47,02 giây, riêng bước trả lời tốn 41,094 giây và 6.107 token đầu ra so với 8,878 giây và 1.135 token lần trước. Số này gồm phần sinh nội bộ. Bộ đếm chưa đủ xác định sai ở chi tiết nào.

**Tổng đợt đo** đạt 24/24 Web và 18/20 CLI. Có hai lượt trượt trong 44 phiên. Không có yêu cầu quyền, skill thừa hay lỗi phạm vi được ghi nhận. Không thử nghiệm nào trong đợt này kích hoạt bước viết lại câu trả lời. Đây là số lượt chạy lặp trên các nhóm khác nhau, không phải 44 đề độc lập.

## Tự đối chiếu

Có thể tính lại các cặp từ gốc repo mà không cần gọi Qwen. Tách hai vòng để cùng một đề chỉ xuất hiện một lần ở mỗi nhánh trong phép so sánh.

```powershell
$results = 'results/published/web-edits-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$results/web.jsonl" "$results/web-trial.jsonl"
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$results/web-repeat.jsonl" "$results/web-trial-repeat.jsonl"
```

Để chạy mới, dùng [cấu hình dsh Web](../../../harness/README.md), Python 3.14, Node, Playwright Core và Chromium. Đặt `DSH_WEB_URL` cục bộ trong môi trường riêng. Nếu cần, khai báo `CHROME_PATH` và `PLAYWRIGHT_CORE`. Biến PowerShell `$workspace` bên dưới trỏ tới thư mục `default-workspace` của dsh. Chạy riêng từng lệnh khi máy chủ rảnh, với trạng thái cờ tương ứng đã ghi trong `web-guard-ready`.

```powershell
# skipFileLinks: false
python -B -X utf8 benchmarks/agent/web_eval.py --workspace $workspace --arm checked-edit --edit-files
# skipFileLinks: edit
python -B -X utf8 benchmarks/agent/web_eval.py --workspace $workspace --arm checked-edit --edit-files --omit-edit-links
```

Bộ chạy lưu kết quả mới trong `results/local`. Nhật ký thô chỉ dùng tại máy. Bộ đo tính hết giờ là trượt kể cả khi sau đó có câu trả lời. Nếu lượt sửa hết giờ trước khi có nhật ký kiểm tra cuối, không xác nhận được phạm vi. Vẫn đối chiếu tệp và mã băm đề để nhận ra phần đã ghi.
