# Agent Harness Bench

**[Cấu hình dsh Web](harness/README.md)** · [Guard 34 kiểm tra đích liên kết mỗi lần truy cập](results/published/guard34-20261215/REPORT.md).

| Đợt đo | Lượt mới | Nội dung |
|---|---:|---|
| [Temperature khi sửa mã](results/published/sampling-20261215/REPORT.md) | 23 | Mặc định đạt 8/8, thử 0,25 đạt 6/8 và chậm thêm 96,52 giây. Bảy lượt hồi quy đều đạt. Giữ Guard 34 |
| [Đường dẫn và chi phí bộ lọc](results/published/guard34-20261215/REPORT.md) | 22 | CLI đạt 9/9 trên mỗi bản, Web và đợt lặp hai dự án đều đạt 2/2. Tổng thời gian CLI giảm 12,5% nhờ một dự án, tám bài còn lại chậm hơn 41,03 giây |
| [Ngân sách suy luận từng lần sinh](results/published/budget-20261215/REPORT.md) | 29 | Mức 2.048 đạt 6/9, mức 4.096 đạt 8/9. Cả hai chậm hơn đối chứng và hết giờ ở cùng một bài. Phân tích lại 164 phiên cũ |
| [Sửa tại chỗ và tạo bản vá](results/published/in-place-20261215/REPORT.md) | 27 | Cả hai nhánh đạt 10/10 lượt sửa. Thử nghiệm giảm thời gian nhờ một dự án nhưng tăng 52 lệnh. Hồi quy đạt 6/7, một lệnh Python bị chặn |
| [Kiểm tra tệp sau khi tiếp tục](results/published/readback-20261215/REPORT.md) | 13 | Web đạt 6/6 đầu ra, thiếu số token lúc hủy ở cả sáu. Giảm hai lần tự kiểm. Lượt tiếp tục nhanh hơn, tổng thời gian tăng 19,6%. CLI đạt 7/7, chậm hơn 28,59 giây |
| [Tiếp tục sau khi dừng và tải lại trang](results/published/resume-20261215/REPORT.md) | 17 | 9/10 kết quả cuối đúng, 0/10 đạt đủ số liệu vì thiếu token lúc hủy. CLI đạt 7/7, giảm 7.569 token nhưng chậm hơn 29,12 giây so với mốc cũ |
| [Đọc lại chi phí theo bước](results/published/trajectory-20261215/REPORT.md) | 4 | Dựng lại 295 phiên Web cũ sau khi loại tám dòng trùng. Bốn phiên mới đạt, một lần khắc phục lỗi Python |
| [Dữ liệu Python và trả lời ngắn](results/published/typed-input-20261215/REPORT.md) | 62 | 11 cặp thử mô tả dữ liệu, 16 cặp về giới hạn từ và 8 lượt kiểm tra trực tiếp sau khi bật trên Web |
| [Sửa dự án trực tiếp trên Web](results/published/web-edits-20261215/REPORT.md) | 44 | 12 cặp Web, 6 lượt sửa dự án CLI và 14 lượt hồi quy. Tách thời gian tạo lệnh, ghi tệp và đọc lại |
| [Giới hạn độ dài câu trả lời](results/published/brief-20261215/REPORT.md) | 45 | 14 cặp CLI, 4 cặp Web, 9 lượt hồi quy. Chưa có bản nháp vượt giới hạn trong nhóm đối chiếu |
| [Danh mục skill khi sửa mã](results/published/edit-catalog-20261215/REPORT.md) | 31 | 8 cặp lặp, 2 cặp trên đề mới về báo cáo và SOC, 2 cặp đối soát và 7 lượt hồi quy |
| [Kiểm tra sau sửa](results/published/edits-20261215/REPORT.md) | 33 | 14 cặp CLI, 2 đề Claude và 3 phiên Web. Có 6 cặp sửa mã, hai đề mới lặp hai vòng và một bản nháp đúng bị sửa sai ở đối chứng |
| [Văn bản khi giới hạn nguồn](results/published/exclusive-20261215/REPORT.md) | 39 | 11 cặp CLI, 7 lượt hồi quy, 5 cặp Web, một lỗi bộ đo ghi riêng và phép đo độ trễ theo bước |
| [Phục hồi sau lỗi tính toán](results/published/recovered-20261215/REPORT.md) | 24 | 7 cặp CLI gồm hai đề mới, 7 lượt hồi quy, 3 phiên Web và 12 lượt tự kiểm lịch sử |
| [Biến văn bản và chi phí tự kiểm](results/published/single-20261215/REPORT.md) | 28 | 10 cặp CLI, ba đề mới, năm phiên hằng ngày, ba phiên Web và phân tích hai đề cũ qua 11 đợt |
| [JSON khi phân tích tĩnh](results/published/static-json-20261215/REPORT.md) | 26 | 8 cặp CLI, 7 phiên hồi quy, 3 phiên Web và hai đề mới |
| [Văn bản nguồn đã đọc](results/published/source-text-20261215/REPORT.md) | 24 | 19 phiên CLI, 5 phiên Web, ba bài phân tích mã nguồn mới và phép đo độ dài lệnh |
| [JSON Lines và NDJSON](results/published/records-20261215/REPORT.md) | 30 | 6 lượt thăm dò, 12 lượt đối chiếu, 7 lượt hồi quy và 5 phiên Web |
| [Tự kiểm sau lỗi tính toán](results/published/retry-20261215/REPORT.md) | 49 | 30 phiên CLI, 19 phiên Web, ba bài mới và phân tích 66 lần tự kiểm qua bốn đợt |
| [Giới hạn nguồn từ câu đầu](results/published/first-20261215/REPORT.md) | 63 | 31 phiên CLI và 32 phiên Web, bốn bài mới và một lượt dừng khi hết token |
| [Danh sách nguồn và tự kiểm](results/published/clause-20261215/REPORT.md) | 53 | 26 phiên CLI và 27 phiên Web. Tách thời gian chờ quyền và phân tích 51 lượt tự kiểm qua hai đợt |
| [Tự kiểm, định dạng JSON và bài mới](results/published/json-review-20261215/REPORT.md) | 150 | 109 phiên CLI và 41 phiên Web. Tách câu gốc, định dạng, lỗi công cụ và điểm đạt đầy đủ |
| [Khi nào nên tự kiểm JSON](results/published/review-20261215/REPORT.md) | 47 | 15 cặp CLI, 5 bài hằng ngày, 2 đề tĩnh và 10 lượt Web. Một đề tĩnh hết giờ |
| [Tính trên văn bản đã đọc](results/published/snapshot-20261215/REPORT.md) | 114 | 82 phiên CLI và 32 phiên Web. Đo riêng bước sinh mã, chạy Python, tự kiểm và lỗi quyền |
| [Giới hạn nguồn và tự kiểm](results/published/sources-20261215/REPORT.md) | 37 | 11 cặp CLI giảm 35,9% thời gian, mất một đáp án đúng. Trên Web bản thử đạt 6/10, đã tắt |
| [Mô tả đầu vào Python](results/published/inputs-20261215/REPORT.md) | 40 | Cùng đạt 8/8 ở một nhóm, giảm một bài đạt trong mỗi nhóm còn lại. Giữ cấu hình cũ |
| [Khi nào cần skill và thử lại](results/published/scope-20261215/REPORT.md) | 24 | Luật thử đạt 15/16 bài cũ, 2/4 bài mới và chậm hơn. Web giữ luật trước |
| [Tiêu đề phiên và hướng dẫn Web](results/published/titles-20261215/REPORT.md) | 48 | 16 phiên CLI xen kẽ, 16 bài hồi quy, 16 phiên Web. Thêm số đếm cho tám phiên cũ |
| [Báo lỗi Python và chi phí từng bước](results/published/contract-20261215/REPORT.md) | 64 | 16 bài hồi quy, 16 phiên CLI đổi mô tả công cụ, 16 phiên Web và 16 phiên CLI đổi tên tệp |
| [Quyền đọc và thời điểm dùng Python](results/published/reads-20261215/REPORT.md) | 123 | 108 phiên CLI, 15 phiên Web và phép đo riêng thời gian kiểm tra quyền |
| [Danh sách skill và suy luận](results/published/catalog-20261215/REPORT.md) | 49 | Rút gọn mô tả, thử tắt suy luận, đo từng bước và kiểm tra lại trên bài mới |
| [Giới hạn tệp](results/published/listed-20261215/REPORT.md) | 59 | Hai cách giới hạn tìm kiếm, thời gian sau lần gọi cuối và token đọc từ cache |
| [Cách trình bày](results/published/format-20261215/REPORT.md) | 38 | Đúng định dạng, sửa file, dạy học và nghiên cứu |
| [Guard 4](results/published/guard4-20261215/REPORT.md) | 16 | Tránh nhắc viết lại sau khi tạo thành công file mới |
| [Rút gọn luật](results/published/rules-20261215/REPORT.md) | 34 | Bản thử và bản cũ trên cùng đề, đảo thứ tự giữa các vòng |
| [Phạm vi công cụ](results/published/daily-20261215/REPORT.md) | 100 | So sánh bảy chính sách, đo lại trên 12 việc và dsh Web |

Các đợt có đề lặp. Xem [tổng hợp nghiên cứu](docs/research_harness.md#nghien-cuu-hang-ngay) để biết mục tiêu, giới hạn và lý do chọn cấu hình.

**dsh là agent. Strata chỉ phục vụ mô hình qua API có khóa.** Khi đo, dsh gửi yêu cầu kèm khóa qua proxy đến Strata. Luật, công cụ, bộ đề và bộ chấm nằm trong repo này.

**[dsh Web trên Windows](harness/README.md#dsh-web-trên-windows)** chạy trực tiếp trên máy chủ bằng Node.js và Python. Chế độ mặc định là `host`. Không cần Docker hoặc WSL.

**[Tối ưu Qwen 4 trên dsh Web](results/published/focus-20261214/REPORT.md)** · Với ba đề mới về CSV, TSV và JSON, bản gọn đạt 3/3, giảm 31,2% thời gian và 74,8% token so với harness cũ. So với dsh đối chứng, token giảm 29% và thời gian chỉ chênh 0,73 giây. [Phạm vi áp dụng](docs/research_harness.md#toi-uu-file) · [Lần đo ban đầu](results/published/state-20261214/REPORT.md)

**[Tự kiểm tra một bài trên dsh Web](docs/QUY-TRINH-TEST.md#kiem-file-web)** · Dùng dữ liệu thử, đối chiếu file rồi mở `results/local/web/index.html` để xem từng bước. Trang này chỉ đọc kết quả, không phát sinh lượt gọi model.

Bộ 20 đề cũ dùng để kiểm tra hồi quy. Lệnh `trial` so sánh hai cách tự kiểm tra trên đề mới, đo cả độ đúng, thời gian và token.

[Giới hạn bước sửa trên 8 đề](results/published/bounded-20261214/REPORT.md) · [Phân tích chi phí](docs/research_harness.md#thu-bounded) · [Kiểm tra bản nháp](results/published/check-20261214/REPORT.md) · [Thử ngưỡng nhắc](results/published/pilot-20261214/README.md)

CLI giữ `harness-v3` để so sánh lịch sử. Trên Web, guard giới hạn công cụ theo từng lượt có yêu cầu rõ về quyền, gồm không dùng công cụ, đọc dữ liệu offline, đọc mã tĩnh và sửa mã không chạy. [Thiết lập và cách tắt](harness/README.md#chế-độ-gọn-cho-dữ-liệu-ngoại-tuyến).

## Cấu trúc dự án

| Thư mục | Nội dung |
|---|---|
| [harness/](harness/) | Luật, skill, công cụ, guard và proxy cho dsh |
| [benchmarks/](benchmarks/) | [Bộ đo agent](benchmarks/agent/), [bộ đo API](benchmarks/api/), [bài text](benchmarks/text/) và dữ liệu dùng chung |
| [configs/](configs/) | [Cấu hình mẫu](configs/bench.env.example) và thông số tham chiếu |
| [docs/](docs/) | [Cài đặt](docs/TAI-LAP.md), [quy trình đo](docs/QUY-TRINH-TEST.md) và [nghiên cứu harness](docs/research_harness.md) |
| [results/](results/) | `local/` lưu kết quả cá nhân. [published/](results/published/) chứa kết quả tham chiếu đã công bố. |
| [scripts/](scripts/) | Chẩn đoán, cài công cụ, kiểm tra runtime và so sánh kết quả |

Chạy lệnh từ thư mục gốc. Git bỏ qua cấu hình riêng `configs/bench.env` và kết quả trên máy trong `results/local/`.

## Cần sửa ở đâu?

| Bạn muốn thay đổi | Mở |
|---|---|
| Cách agent trả lời và đưa ra bằng chứng | [SYSTEM.md](harness/SYSTEM.md) |
| Cách giải từng loại bài | [Thư mục skills](harness/skills) |
| Công cụ agent có thể gọi | [agent_tools.py](harness/agent_tools.py) |
| Quyền đọc tệp và chạy Python | [Thư mục guard](harness/guard) |
| Cách phát hiện vòng lặp và nhắc agent dừng | [Proxy](harness/proxy.py) |

Sửa **[harness/SYSTEM.md](harness/SYSTEM.md)** để đổi cách mô hình làm bài. [AGENTS.md](AGENTS.md) hướng dẫn agent vận hành benchmark.

## Kiểm tra sau khi sửa

Chạy từ thư mục `agent-harness-bench`. Hai lệnh này kiểm tra skill và bộ chấm mà không cần bật mô hình.

```powershell
python -X utf8 harness/skill_tools.py audit
python -X utf8 benchmarks/agent/eval_run.py selftest
```

Benchmark đọc trực tiếp luật và skill trong repo. Để dùng các thay đổi trên **dsh web**, chạy `python -X utf8 harness/skill_tools.py deploy` rồi mở phiên chat mới.

## Chạy benchmark

Lần đầu, làm theo [hướng dẫn cài đặt](docs/TAI-LAP.md) để kết nối máy chủ mô hình và tạo `configs/bench.env` từ [tệp mẫu](configs/bench.env.example). Chế độ `quick` cũng cần dsh vì có 3 đề agent.

**Cửa sổ 1** · Bật proxy và giữ cửa sổ này mở.

```powershell
python -X utf8 run_bench.py proxy
```

**Cửa sổ 2** · Kiểm tra môi trường. Khi hết lỗi, chạy thử.

Nếu Strata dùng khóa trong biến môi trường `STRATA_API_KEY`, chạy `$env:BENCH_API_KEY = $env:STRATA_API_KEY` trong cửa sổ này trước khi gọi doctor và dsh.

```powershell
python -X utf8 scripts/doctor.py
python -X utf8 run_bench.py quick
```

| Muốn đo | Lệnh sau khi bật proxy |
|---|---|
| Giới hạn bước sửa dòng cuối trên 8 đề | `python -X utf8 run_bench.py trial --suite bounded --seed 14122028` |
| Kiểm tra cấu trúc và tham chiếu trước khi dsh dừng trên 8 đề | `python -X utf8 run_bench.py trial --suite check --seed 14122027` |
| Thử hai ngưỡng tự kiểm tra trên 9 đề mới | `python -X utf8 run_bench.py trial` |
| So dsh gốc và harness trên 20 đề cũ | `python -X utf8 run_bench.py agent` |
| Chỉ gọi API | `python -X utf8 scripts/doctor.py --api-only` rồi `python -X utf8 run_bench.py api` |

Mở **`results/local/<model>/SO-SANH.md`** để xem kết quả. Khi có lỗi, xem `doctor.md`, `agent.log` hoặc `api.log` trong cùng thư mục.

Riêng `trial` lưu từng lần chạy vào thư mục mới `<tên bộ>-<thời điểm>/REPORT.md`. Xem [cách đo và đọc kết quả](docs/QUY-TRINH-TEST.md#thu-hai-cach-tu-kiem-tra).

[Chi tiết harness](harness/README.md) · [Cách chấm](docs/QUY-TRINH-TEST.md) · [Cấu hình máy gốc](docs/CAU-HINH.md) · [Kết quả tham chiếu](results/published/TONG-HOP.md) · [Giấy phép MIT](LICENSE)
