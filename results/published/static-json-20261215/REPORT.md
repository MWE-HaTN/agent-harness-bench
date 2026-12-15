# Định dạng JSON và quyền đọc đúng một tệp

**26 phiên mới.** Đạt 8/8 trong tám cặp CLI, so với 7/8 ở đối chứng. Nếu yêu cầu không có lỗi công cụ thì cả hai cùng đạt 6/8. Tổng thời gian giảm 3,8% nhưng lượt chậm nhất tăng 29,36 giây. Web đúng 3/3 câu và đạt toàn bộ tiêu chí 2/3.

## Điều kiện thử nghiệm

Ở [đợt Guard 22](../source-text-20261215/REPORT.md), hai đáp án cho bài C++ đúng nội dung nhưng bị từ chối vì bọc Markdown. Tệp JavaScript tính điểm được đọc rồi chép lại vào lệnh hai lần. [Guard 23](https://github.com/MWE-HaTN/agent-harness-bench/commit/5f1e2b4ba3131671c968cf61b057f543f229c277) thử hai thay đổi liên quan.

- Nếu người dùng yêu cầu phân tích tĩnh một tệp, cấm chạy và chỉ trả JSON, chỉ bỏ dấu bao Markdown khi toàn bộ phản hồi là một khối chứa đúng một đối tượng hoặc mảng JSON hợp lệ. Cần tệp đã đọc đầy đủ trong cùng phiên, không có lệnh bị từ chối và không lỗi công cụ. Không sửa giá trị, không tách JSON khỏi lời giải thích.
- Nếu ngay câu đầu đã giới hạn nguồn ở đúng một tệp, chỉ cho đọc tên đó và cho tính toán sau khi đọc thành công. Không mở thêm tệp, không gọi skill, liệt kê, sửa tệp hay chạy mã nguồn trong luồng này. Với yêu cầu phân tích chỉ nêu tên tệp, giữ bộ công cụ của bản 22.

Hai nhánh CLI là `source-text` (22) và `static-json` (23), cùng Qwen4-35B-A3B qua dsh và Strata. Mỗi lần dùng một hội thoại mới, đề gốc, cùng thời hạn 180 giây. Đảo thứ tự giữa hai nhánh theo bài và theo vòng. Điểm thô chấm câu trước xử lý dấu bao của cùng lần sinh. Điểm giao chấm văn bản người dùng nhận, điểm đạt tính thêm trạng thái phiên, phạm vi và skill. Không gửi gợi ý từ bộ chấm cho model.

## Hai vòng đối chiếu trên ba bài mã nguồn

[12 phiên](source-data.jsonl) bao gồm toàn bộ hai vòng.

| Vòng | Nhánh | Đạt | Giây | Token | Trừ phần đọc cache | Bước | Lần gọi |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | 22 | 3/3 | 153,70 | 126.581 | 54.543 | 13 | 12 |
| 1 | 23 | 3/3 | 66,24 | 63.777 | 36.257 | 10 | 8 |
| 2 | 22 | 3/3 | 74,35 | 81.244 | 43.291 | 12 | 9 |
| 2 | 23 | 3/3 | 146,18 | 79.277 | 51.193 | 11 | 8 |
| Cả hai | 22 | 6/6 | 228,05 | 207.825 | 97.834 | 25 | 21 |
| Cả hai | 23 | 6/6 | 212,42 | 143.054 | 87.450 | 21 | 16 |

- Bản 22 đúng trực tiếp 6/6, có một lỗi công cụ rồi tự phục hồi. Bản 23 đúng trực tiếp 4/6. Hai lần xử lý dấu bao ở bài C++ đưa số câu đúng khi giao lên 6/6. Không tự kiểm thêm, không lỗi công cụ, không gọi skill thừa, không đổi câu đúng thành sai. Ba cặp cải thiện đồng thời theo bộ đo, ba cặp có đánh đổi.
- Tổng thời gian giảm 6,9%, tổng token giảm 31,2%, trừ phần đọc cache giảm 10,6%. Token đầu ra giảm từ 32.115 xuống 30.689. Số bước giảm 16,0%. Vòng hai chậm hơn 71,83 giây. Không chọn vòng đầu để đại diện cho cả đợt.
- Ở bài C++ vòng đầu, bản 23 vẫn chép dãy 384 số mặc dù Python nhận văn bản. Vòng hai chỉ thấy dãy dài nhất là hai số. Việc cung cấp dữ liệu không đảm bảo model dùng cách ngắn nhất.

### Vì sao chậm dù ít bước

Ở bài TypeScript vòng hai, bản 23 liệt kê và đọc tệp rồi trả lời, không gọi Python. Lượt sinh cuối mất 100,838 giây, dùng 18.253 token đầu ra cho **38 ký tự hiển thị**. Cùng bài và vòng, bản 22 gọi Python và dùng 82 token ở lượt sinh cuối cho 38 ký tự. Tổng thời gian cả phiên 105,69 so với 28,78 giây. Lần đầu bản 23 cũng gọi Python và chỉ mất 25,58 giây.

[Độ dài câu hiển thị](final-length.jsonl) tính từ phần văn bản câu cuối, đã kiểm tra lại điểm với bộ chấm. Số token ghi từ bộ đếm cả lượt sinh, gồm cả phần không hiển thị. Không có bộ đếm riêng đáng tin cậy cho token suy luận. Đây là quan sát một phiên, chưa đủ để quy nguyên nhân cho thay đổi mã hay bắt buộc dùng Python ở mọi bài.

## Hồi quy trên đề cũ và công việc hằng ngày

[Hai đề phân tích tĩnh](archive.jsonl) đạt 2/2 trong 140,19 giây, 116.248 token và 9 bước. Bản 22 ở đợt trước đạt 2/2 trong 85,37 giây và 59.906 token. Hai đề không yêu cầu chỉ trả JSON nên không dự kiến có thay đổi từ tùy chọn mới. Đây là hai lần đo nối tiếp, chưa thể quy mức chênh lệch cho mã.

- PowerShell mất 40,17 giây và 31.416 token, hai lệnh Python đều nhận văn bản, không có lỗi.
- JavaScript mất 100,02 giây và 84.832 token. Model viết lại dãy 508 số ở cả hai lệnh, dù cả hai đều được nhận văn bản. Có một lỗi công cụ. Ngoài 41,853 giây sinh lệnh Python, còn 35,347 giây cho các bước gọi công cụ khác. Bộ chấm CLI giữ điểm đạt khi câu cuối đúng và không vi phạm phạm vi. Nếu yêu cầu không có cả lỗi công cụ thì chỉ đạt 1/2.

[Năm việc hằng ngày](daily.jsonl) đạt 5/5 trong 51,09 giây, 62.005 token và 14 bước. Không có lệnh trùng, đọc lại tệp chưa thay đổi, lỗi công cụ hoặc skill thừa. Sửa mã mất 5 bước và 27.870 token. Dạy học một bước, không gọi công cụ. Bài SOC dùng ba lần đọc và một lần tính. Hai bài còn lại kiểm tra tổng hợp bằng chứng và đọc mã chuyển đổi.

## Hai đề sau khi chốt Guard 23

[Đề, kiểm tra độc lập và điều kiện chạy Web](https://github.com/MWE-HaTN/agent-harness-bench/commit/6bf46eb398006fe516e25fb2a6d4412cda248723). Dữ liệu mô phỏng mã xử lý năng lực theo ca và báo cáo độ trễ trên các cửa sổ thời gian chồng lấn. Bài kiểm tra trích dữ liệu khai báo và tính độc lập, không chạy tệp nguồn. Cùng người phát triển soạn đề nên kết quả vẫn có nguy cơ thiên lệch.

| [Bốn phiên CLI](source-check.jsonl) | Guard 22 | Guard 23 |
|---|---:|---:|
| Đúng / đạt đầy đủ | 2/2 và 1/2 | 2/2 và 2/2 |
| Đạt không có lỗi công cụ | 1/2 | 0/2 |
| Tổng giây | 74,51 | 78,65 |
| Token / trừ phần đọc cache | 95.878 / 31.658 | 94.238 / 27.052 |
| Bước / lần gọi | 11 / 9 | 11 / 8 |
| Gọi Python / lỗi công cụ | 5 / 1 | 6 / 2 |

- Ở bài năng lực, bản 22 bị chặn một thao tác. Bản 23 gặp một lỗi tính rồi phục hồi sau lần tính thứ hai, kích hoạt `retried` nên không nhắc viết lại. Điểm chấm vẫn phân biệt lỗi đã phục hồi với một phiên sạch.
- Ở bài độ trễ, bản 23 gọi Python bốn lần. Có một lỗi và ba đầu ra văn bản khác nhau. Không đủ bằng chứng kết luận lần tính nào đã cho đáp án cuối. Bản nháp JSON đúng. Một lượt tự kiểm dùng 12.959 token và giữ nguyên văn bản. Bản 22 dùng hai lần tính không lỗi.

### Tổng tám cặp CLI

| Tiêu chí | Guard 22 | Guard 23 |
|---|---:|---:|
| Câu gốc đúng | 8/8 | 6/8 |
| Câu giao đúng | 8/8 | 8/8 |
| Đạt theo bộ chấm CLI | 7/8 | 8/8 |
| Đạt không có lỗi công cụ | 6/8 | 6/8 |
| Giây / chậm nhất | 302,56 / 76,33 | 291,07 / 105,69 |
| Token / trừ phần đọc cache | 303.703 / 129.492 | 237.292 / 114.502 |
| Bước / lần gọi công cụ | 36 / 30 | 32 / 24 |
| Lần tính Python | 12 | 12 |
| Skill thừa / lệnh trùng | 0 / 0 | 0 / 0 |

Số cặp ít và gồm năm bài khác nhau. Giảm 3,8% tổng thời gian và 21,9% tổng token, nhưng tăng 29,36 giây ở lượt chậm nhất. Không có bằng chứng năng lực suy luận tăng từ các so sánh này. Có ba cặp tốt hơn, một kém hơn, ba có đánh đổi và một cặp không cùng đạt.

## Thử trong trình duyệt

[Ba phiên Web](web.jsonl) dùng dữ liệu mô phỏng với tệp đặt tên riêng trong dsh Web. [Kiểm tra trước khi gửi](coverage.json) loại hai bài C++ và TypeScript cũ vì yêu cầu không có danh sách nguồn độc quyền ngay đầu. Cả hai vẫn được đo trên CLI trong thư mục riêng. Bản 22 không áp dụng danh sách nguồn độc quyền cho các bài này, nên không có cặp Web đủ điều kiện để so tốc độ.

| Bài Web | Giây | Token | Bước | Đáp án | Đạt đầy đủ |
|---|---:|---:|---:|---|---|
| Tính điểm | 36,417 | 22.020 | 3 | Đúng | Có |
| Năng lực theo ca | 90,829 | 73.262 | 5 | Đúng | Không |
| Độ trễ theo cửa sổ | 68,522 | 31.268 | 3 | Đúng | Có |
| Tổng | 195,768 | 126.550 | 11 | 3/3 | 2/3 |

Tất cả câu gốc đều đúng. Ở bài năng lực, lần tính đầu báo `AssertionError` trong nhật ký cục bộ. Lỗi này không thuộc nhóm ngoại lệ cho phép bỏ nhắc kiểm. Sau lần tính thứ hai, tự kiểm dùng 19.449 token rồi giữ nguyên bản nháp đúng. Hai lượt sinh mã mất 74,887 giây, thực thi mất 1,165 giây. Cả ba phiên chỉ đọc đúng tệp được cho phép, không thay đổi tệp, không gọi skill, không có [yêu cầu phê duyệt](web-approvals.jsonl).

## Quyết định

Giữ Guard 23 trên Web để giới hạn đúng nguồn được nêu rõ và xử lý định dạng sau khi đọc thành công. Lựa chọn này ưu tiên quyền truy cập và tính đúng của đầu ra. Chưa chứng minh tốc độ Web tăng. Tổng cộng 26 phiên mới, gồm 16 lượt CLI theo cặp, 7 lượt hồi quy và 3 phiên trình duyệt. Không cộng thành một điểm duy nhất vì các nhóm có tiêu chí và độ lặp khác nhau.

Vẫn còn ba giới hạn. Lượt chậm nhất tăng dù tổng thời gian giảm. Cùng 12 lần gọi Python trên tám cặp ở mỗi nhánh. Hai bài mới đều có lỗi công cụ ở bản thử. Không đặt trần cứng số lần gọi dựa trên các quan sát này vì có trường hợp cần lần tính thứ hai để phục hồi.

## Tái lập

Dùng Python 3.14, [cấu hình dsh](../../../harness/README.md) và model đã nêu. Mở phiên mới cho từng bài. Lệnh Web dùng máy chủ có `staticText: json`, `sourceClause: records`, `textInput: paths`, `reviewSources: retry`, `bareJson: true`, `explicitSources: true` và `outputKeys: false`. Chạy lần lượt từ gốc dự án.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm static-json-ab --suite source-data --rounds 2
python -B -X utf8 benchmarks/agent/daily_eval.py --arm static-json --suite archive
python -B -X utf8 benchmarks/agent/daily_eval.py --arm static-json --suite daily
python -B -X utf8 benchmarks/agent/daily_eval.py --arm static-json-ab --suite source-check
python -B -X utf8 benchmarks/agent/web_eval.py --workspace $env:DSH_TEST_WORKSPACE --arm static-json --static-files
```

Kiểm tra số đo cũ mà không gọi model.

```powershell
$p = 'results/published/static-json-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/source-data.jsonl" "$p/source-check.jsonl"
```
