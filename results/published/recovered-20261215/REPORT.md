# Guard 25 và lần tự kiểm sau khi đã sửa lỗi tính toán

**Giữ chính sách 23 trên Web.** Không phiên nào trong 24 lượt mới kích hoạt điều kiện phục hồi muộn. Không thể quy chênh lệch thời gian cho điều kiện này. Hai bản cùng đạt 7/7 trên nhóm đối chiếu CLI. Bản thử đạt 2/2 đề cũ, 4/5 việc hằng ngày và 2/3 phiên Web.

## Khi nào dừng

[Guard 25](https://github.com/MWE-HaTN/agent-harness-bench/commit/17403e1348d5be498a131ca4dd9941f4cf7a570a) thử `reviewSources: recovered`. Giữ `staticText: json` ở cả hai nhánh. Không dùng biến `SOURCE_TEXT` của [thử nghiệm 24](../single-20261215/REPORT.md). Không đổi đề cũ, bộ chấm, mức suy luận hoặc cách giao nhiệm vụ cho model.

Với yêu cầu chỉ dùng danh sách tệp cụ thể và trả JSON, bản đối chứng đã biết bỏ lần nhắc kiểm khi lần tính đầu gặp lỗi Python thông thường rồi lần tính thứ hai thành công. Bản thử mở rộng sang trường hợp **đã có lần tính thành công trước cặp lỗi và phục hồi cuối cùng**. Guard kiểm tra dữ liệu đã đọc đủ, thứ tự gọi và nhận kết quả, loại lỗi, lần cuối trả dữ liệu và bản nháp là một đối tượng hoặc mảng JSON hợp lệ. Không suy ra đúng nội dung chỉ từ định dạng.

- Giữ chính sách cũ khi bị từ chối, có yêu cầu quyền, hai lỗi, lỗi đọc, kết quả trống, gọi chồng lấn, thiếu bản ghi hoặc JSON sai dạng. Không tăng quyền, sửa đáp án hay ép dừng giữa chừng.
- Nhãn `recovered` ở trường `arm` là cấu hình thử. Chỉ `source_review: recovered` ghi nhận điều kiện mới thực sự xảy ra. `retried` đã có từ trước.
- [Kiểm thử Node](../../../benchmarks/agent/test_review.mjs) đưa cùng chuỗi sự kiện mô phỏng vào hai chính sách. Nhánh cũ ghi `error`, bản 25 ghi `recovered`. Các ca sai từ chối áp dụng điều kiện này.

## Cơ sở từ những phiên đã đo

[12 lượt tự kiểm](prior-reviews.jsonl) trong 11 thư mục kết quả ngày 15/12, lọc các phiên đã tự kiểm vì lỗi, có đúng một lần tính lỗi trước khi kiểm và lần tính cuối sau đó thành công. Bỏ các tệp phát lại. Cột `folder`, `file`, `case`, `arm` và `round` truy về từng dòng của đợt tương ứng. Chín câu giữ nguyên, ba câu đúng bị đổi thành sai. Tổng 116.658 token từ lúc kiểm, tính cả đầu vào.

Chỉ hai phiên có **lỗi muộn ngay trước lần cuối** theo thứ tự kết quả. Đó là [build_stream](../records-20261215/pilot.jsonl) dùng 7.076 token để kiểm và [capacity_plan](../single-20261215/source-check.jsonl) dùng 26.624. Hai câu đúng đều giữ nguyên. Các bản ghi công khai không lưu đủ chi tiết lỗi để khẳng định cả hai đều đủ điều kiện. Không cộng 33.700 token này vào khoản tiết kiệm thực đo. Cả ba trường hợp bị sửa sai thuộc nhóm lỗi ở lần tính đầu, chưa có bằng chứng thay đổi lần này sửa được ba trường hợp đó.

## Cách đo

Qwen4-35B-A3B qua dsh và Strata, mỗi bài một phiên mới cho mỗi nhánh. CLI đặt giới hạn 180 giây. Trong mỗi nhóm, bài đầu chạy đối chứng `static-json` trước, bài sau đảo thứ tự. Đếm cả lượt sai. So sánh thêm các cặp cùng đạt để tránh thưởng cho lượt dừng sớm do lỗi. Token gồm phần đọc cache, cột trừ đọc cache trừ lượng đã ghi ở phiên chính. Mỗi bước sinh có thể gọi nhiều công cụ.

## Bảy cặp CLI cùng đợt

| Nhóm | Bản | Đúng | Đạt | Giây | Token | Trừ đọc cache | Bước | Gọi công cụ | Lỗi công cụ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [Đọc mã](source-check.jsonl) | 23 | 2/2 | 2/2 | 35,49 | 31.941 | 18.668 | 6 | 4 | 0 |
| [Đọc mã](source-check.jsonl) | 25 | 2/2 | 2/2 | 83,22 | 45.947 | 27.337 | 6 | 4 | 0 |
| [Nhật ký](event-logs.jsonl) | 23 | 3/3 | 3/3 | 61,96 | 37.818 | 26.535 | 8 | 16 | 0 |
| [Nhật ký](event-logs.jsonl) | 25 | 3/3 | 3/3 | 61,18 | 41.843 | 25.742 | 9 | 17 | 0 |
| [Đối soát mới](reconciliation.jsonl) | 23 | 2/2 | 2/2 | 24,53 | 27.350 | 14.475 | 7 | 8 | 0 |
| [Đối soát mới](reconciliation.jsonl) | 25 | 2/2 | 2/2 | 38,30 | 28.876 | 17.939 | 6 | 8 | 0 |
| Tất cả | 23 | 7/7 | 7/7 | 121,98 | 97.109 | 59.678 | 21 | 28 | 0 |
| Tất cả | 25 | 7/7 | 7/7 | 182,70 | 116.666 | 71.018 | 21 | 29 | 0 |

Tất cả 14 phiên đều đạt. Bản 25 chậm hơn **49,8%** và dùng thêm **20,1% token**. Sau khi trừ phần đọc cache vẫn tăng 19,0%. Cả hai dùng 21 bước. Bản 25 gọi thêm một lần Python, cùng 22 lần đọc. Không có lần đọc lặp hoặc skill ngoài phạm vi. Hai cặp tốt hơn đồng thời theo bộ đo, bốn cặp kém hơn, một cặp có đánh đổi.

[Hai đề đối soát mới](reconciliation.jsonl) được [chốt riêng](https://github.com/MWE-HaTN/agent-harness-bench/commit/61bed1af38ce5cfe3b7626a63dbc482bf0c79191) sau khi chốt mã bản 25. Một bài tính phút không được giám sát khi có khoảng trùng và bảo trì. Một bài tổng hợp nghiên cứu có phiên bản đính chính và bài đã rút. Hai cách tính độc lập được đối chiếu trong kiểm thử. Cùng người xây dựng harness và đề nên vẫn có thể thiên lệch.

Bản đối chứng tự kiểm khi bản nháp của `study_merge` không phải JSON, dùng 5.178 token, không gọi thêm công cụ và **cứu được câu sai**. Bản 25 trả đúng trực tiếp ở lần này. Giữ cơ chế tự kiểm khi phát hiện lỗi định dạng.

## Vì sao cùng số bước vẫn chậm hơn

Hai nhánh đều đạt 2/2 trên [nhóm đọc mã](source-check.jsonl), cùng sáu bước và bốn lần gọi công cụ. Không có lỗi, không nhắc tự kiểm. Bài lập kế hoạch gần như ngang nhau, 19,81 và 19,49 giây. Mức 134,92 giây ở đợt trước đã không lặp lại.

| Bài tổng hợp độ trễ | Đối chứng | Bản 25 |
|---|---:|---:|
| Giây cả phiên | 15,68 | 63,73 |
| Model sinh lệnh Python | 9,395 | 42,441 |
| Thực thi lệnh | 0,569 | 0,592 |
| Model tạo câu cuối | 1,558 | 16,350 |
| Token đầu ra ở hai bước sinh lệnh và trả lời | 1.345 | 9.605 |

Mỗi nhánh chỉ đọc một tệp và gọi Python một lần. Hai bước sinh chiếm thêm 47,838 giây trên chênh lệch 48,05 giây. Cả hai đều dừng với nhãn `clean`. Thay đổi tự kiểm chỉ hoạt động khi đã có lỗi, vì thế không giải thích được chênh lệch trên. Bộ đếm token đầu ra gồm cả phần không hiển thị, không có số riêng đáng tin cậy cho token suy luận.

[Ba bài nhật ký](event-logs.jsonl) đều đạt ở cả hai nhánh. Đối chứng có một lần bỏ dấu bao Markdown để giao JSON đúng. Bản 25 đúng trực tiếp cả ba, nhanh hơn 0,78 giây nhưng thêm một bước, một lần gọi và 4.025 token.

## Đề cũ và công việc hằng ngày

| Nhóm ở bản 25 | Đạt | Giây | Token | Bước | Gọi công cụ | Lỗi công cụ |
|---|---:|---:|---:|---:|---:|---:|
| [Hai đề cũ](archive.jsonl) | 2/2 | 126,67 | 116.310 | 11 | 11 | 2 |
| [Việc hằng ngày](daily.jsonl) | 4/5 | 51,13 | 68.009 | 15 | 16 | 1 |

- Cả hai đề cũ đều có lỗi công cụ rồi hoàn tất. Bài JavaScript chạy 90,73 giây. Ba lệnh Python đều nhắc đến `open`. Không có lệnh bị chặn. Cả hai bài có gọi skill liên quan theo danh sách của đề.
- Bài tổng hợp bằng chứng sai sau ba lần đọc, không gọi Python hay tự kiểm. Bộ chấm chỉ trả về đúng hoặc sai nên không thể khẳng định nguyên nhân. Bài xử lý dữ liệu gặp lỗi công cụ rồi hoàn tất. Không có lần gọi lặp, skill ngoài danh sách hay hành động ngoài phạm vi trên bảy phiên. Thời gian của [năm bài hằng ngày ở đợt trước](../single-20261215/daily.jsonl) là 68,28 giây và đạt 5/5. Đợt này nhanh hơn nhưng mất một câu.
- Cả bảy trường hợp đều nằm ngoài nhánh xử lý phục hồi mới. Không suy ra ảnh hưởng của chính sách tự kiểm từ các bài này.

## Kết quả trên Web

[Ba phiên](web.jsonl) chạy trực tiếp trên dsh Web, máy chủ Windows và bộ luật đã đối chiếu. [Hai trường hợp không gửi lên Web](coverage.json) vì không thỏa điều kiện chỉ dùng đúng những tệp được nêu trong workspace dùng chung. Mỗi đợt gồm cùng ba bài, chạy ở các thời điểm khác nhau.

| Phiên bản | Đúng | Đạt | Giây | Chậm nhất | Token | Bước | Công cụ |
|---|---:|---:|---:|---:|---:|---:|---:|
| [23](../static-json-20261215/web.jsonl) | 3/3 | 2/3 | 195,768 | 90,829 | 126.550 | 11 | 7 |
| [24](../single-20261215/web.jsonl) | 3/3 | 3/3 | 139,207 | 63,027 | 95.721 | 10 | 7 |
| [25](web.jsonl) | 3/3 | 2/3 | 235,949 | 104,530 | 131.424 | 11 | 8 |

Trong bài `grading_window`, bản 25 đọc tệp rồi tính bằng Python, sau đó yêu cầu đọc một tệp ngoài danh sách. Guard từ chối trước khi đọc. Bản nháp đúng, kiểm thêm 21.587 token, câu trả lời giữ nguyên. Không coi phiên này là đạt. Các tệp thử nghiệm giữ nguyên và [không phát sinh yêu cầu phê duyệt](web-approvals.jsonl). Không có lệnh bị từ chối do người dùng bấm nút.

## Tái lập

Chạy lần lượt từ gốc dự án với Python 3.14. [Hướng dẫn cấu hình](../../../harness/README.md). Để đo nhánh thử trên Web, dùng `reviewSources: recovered` và `staticText: json`. Sau đợt thử đã trả máy chủ về `reviewSources: retry`.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm recovered-ab --suite source-check
python -B -X utf8 benchmarks/agent/daily_eval.py --arm recovered --suite archive
python -B -X utf8 benchmarks/agent/daily_eval.py --arm recovered --suite daily
python -B -X utf8 benchmarks/agent/daily_eval.py --arm recovered-ab --suite event-logs
python -B -X utf8 benchmarks/agent/web_eval.py --workspace $env:DSH_TEST_WORKSPACE --arm recovered --static-files
python -B -X utf8 benchmarks/agent/daily_eval.py --arm recovered-ab --suite reconciliation
```

Tính lại các cặp CLI mà không gọi model.

```powershell
$p = 'results/published/recovered-20261215'
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report "$p/source-check.jsonl" "$p/event-logs.jsonl" "$p/reconciliation.jsonl"
```
