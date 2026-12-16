# Nghiên cứu harness cho dsh · Độ đúng, thời gian và token

## Kiểm tra 24 góp ý về kiến trúc · 15/12/2026

[Thử nghiệm trên bốn dự án, mỗi dự án hai vòng](../results/published/sampling-20261215/REPORT.md) cho thấy giảm lệnh trùng từ 11 xuống 0 vẫn có thể làm điểm giảm từ 8/8 còn 6/8. Cả 11 lần đọc lại đều xảy ra sau khi ghi. Khi đánh giá vòng lặp, cần tách số lần đọc lại, chi phí model sinh yêu cầu kiểm tra, trạng thái tệp và kết quả cuối.

Đối chiếu mã tại [1ebd522](https://github.com/MWE-HaTN/agent-harness-bench/tree/1ebd52274a6d5dd5e1044e7987120d721493bafd). Cột cuối phân biệt phần đã đo, quyết định thiết kế và việc cần làm. Một khả năng của bộ chấm ngoại tuyến chưa chắc đã có trong dsh Web. Strata giữ vai trò máy chủ cung cấp API cho dsh. [Proxy dùng hằng ngày](../harness/proxy.py) tách khỏi [script tự chọn mức suy luận](../scripts/auto_thinking_proxy.py).

| # | Nhận định sau kiểm tra | Quyết định và cách kiểm chứng |
|---|---|---|
| 1 | [Công cụ Python](../harness/agent_tools.py) giới hạn mạng và tiến trình. Có công cụ đọc web riêng. | Giữ Python cách ly. Không cấp shell tổng quát, quét chủ động hay chạy mẫu trên máy cá nhân. Dùng bộ kiểm tra mã không thực thi và nhật ký mô phỏng. |
| 2 | `READER_URL`, `READER_MODEL`, `READER_EFFORT` đã cấu hình được. [Guard](../harness/guard/file-focus.mjs) lọc đúng tên nhà cung cấp nội bộ. | Thiếu danh mục khai báo khả năng của từng dịch vụ. Phải tách cấu hình đọc tài liệu, model chính và dịch vụ dự phòng. Không tự chuyển dữ liệu riêng ra ngoài. |
| 3 | Đổi trọng số có thể đổi hành vi từ chối. Không có cơ chế thống kê đáng tin cậy. | Ghi nhận từ chối riêng với hết giờ hoặc lỗi xác thực. Không tự diễn đạt lại để vượt từ chối hoặc chuyển dịch vụ để lách chính sách. |
| 4 | Có danh sách tệp, lọc URL và rào chắn truy cập. Chưa có chính sách mục tiêu theo từng dự án. | [Guard 34](../results/published/guard34-20261215/REPORT.md) kiểm tra cả đích liên kết trên các đường dẫn tệp được yêu cầu. Vẫn có khoảng trống từ lúc kiểm tra tới khi mở tệp. |
| 5 | `clip` giữ 12.000 ký tự đầu. `sample_add` giới hạn 200 MiB. | Cần lưu đầu ra lớn có hạn mức, băm, đọc theo đoạn và cách ly phiên. Không tự tăng giới hạn mẫu hay chuyển dữ liệu lên GitHub. |
| 6 | [Quan sát phiên](../benchmarks/agent/observe.py) và [đối chiếu trạng thái](../benchmarks/agent/state_eval.py) có sẵn. Chúng chưa cung cấp khôi phục công việc đang dở. | Cần phiên bản lược đồ, dấu vết bước, băm đầu vào và kiểm tra lại trạng thái trước khi tiếp tục. Không tự chạy lại lệnh có tác dụng phụ. |
| 7 | [Kiểm tra câu trả lời](../harness/guard/answer-check.mjs) đã xét cấu trúc, thứ tự và lỗi, ngoài ngưỡng số lần gọi. Chưa chứng minh nội dung. | Ưu tiên kiểm tra xác định được bằng mã. [Đợt 25](../results/published/recovered-20261215/REPORT.md) có một lần kiểm định dạng cứu câu sai. Không coi JSON hợp lệ là đáp án đúng. |
| 8 | [Proxy](../harness/proxy.py) có mốc 900 giây, ngưỡng nhóm và tổng lượt gọi. CLI có thời hạn riêng. Không tương đương ngân sách chi phí toàn phiên. | Cần ngân sách đầu vào, đầu ra, số lần thử, tiền và thời gian trước mỗi lượt. Giá chưa cấu hình phải ghi là chưa biết. |
| 9 | [Triage](../harness/tools/triage.py) đã đọc PE và ELF. Có `sample_triage` và `yara_test` ngoài PyInstaller. | Không suy rộng nhận dạng định dạng thành khả năng dịch ngược. Chỉ kiểm tra dữ liệu tĩnh lành tính, không chạy mẫu. |
| 10 | Có băm mẫu. Không thấy chỉ mục chống trùng theo tình huống. | Có thể dùng dấu vân tay tài liệu phòng thủ và mã sự cố nội bộ kèm phiên bản. Không tự coi hai nguồn có cùng tiêu đề là một. |
| 11 | Có tệp lịch sử skill. Chưa có truy xuất ghi chú theo dự án với nguồn gốc rõ ràng. | Nếu lưu ghi chú, giới hạn theo workspace, thời hạn lưu và gắn nhãn dữ liệu không tin cậy. Không đưa bộ đề hay đáp án vào bộ nhớ. |
| 12 | [Bộ xử lý yêu cầu](../harness/proxy.py) dùng cả `logit_bias` và `script_filter` theo cấu hình. | Cần tách trường hỗ trợ theo nhà cung cấp, ghi trường bị bỏ qua. Phản hồi HTTP thành công chưa chứng minh model tuân thủ tham số. |
| 13 | `web_fetch` đã báo đích chuyển hướng và yêu cầu gọi lại. Không tự theo redirect. | Giữ kiểm tra lại URL, địa chỉ và rò dữ liệu. Đích chuyển hướng cũng là văn bản không tin cậy. Không cho URL mới tự mở rộng phạm vi. |
| 14 | `_reader` yêu cầu trích nguyên văn. Không có đối chiếu đoạn bằng mã. | Cần mã đoạn, băm nguồn và kiểm tra nguyên văn. Không tìm được bằng chứng thì đánh dấu chưa kiểm chứng. |
| 15 | `loop_guard` đếm nhóm 15, 45, tổng 100. Lượt mới trong cùng nhóm có thể vẫn tạo thông tin mới. | [Phân tích 1.137 kết quả Python](../results/published/guard34-20261215/REPORT.md) tìm thấy tám kết quả lặp trong cùng phiên, sáu trong số đó là lỗi. Chưa có cơ sở giảm ngưỡng dừng theo số lần gọi. |
| 16 | Bộ chấm đã so trạng thái file. Chưa có bằng chứng mọi lần sửa trên Web đều được kiểm tra. | Bài mới kiểm tra AST toàn dự án, không chạy mã do model viết. Phải tách việc kiểm tra cú pháp khỏi kiểm tra hành vi. |
| 17 | [cmd_apply](../harness/skill_tools.py) kiểm tra lỗi, hiện diff và lưu lịch sử rồi gọi deploy ngay. | Tách đề xuất khỏi phát hành. Cổng đo cần gắn đúng băm bản thử và kết quả đối chứng. Không cho phép tái dùng kết quả khi nội dung đã đổi. |
| 18 | `scripts_allowed` đã xét chữ trong nguồn và yêu cầu ngôn ngữ Nhật, Hàn, Trung. | Đo thêm trích dẫn nguyên văn đa ngôn ngữ. Tránh tắt toàn bộ bộ lọc chỉ vì một tài liệu có chữ ngoài tiếng Việt. |
| 19 | Host mode là tiến trình tài khoản hiện hành. Rào chắn ứng dụng không tạo biên cách ly của hệ điều hành. | Giữ dsh Web cục bộ, không chạy nội dung lạ, không cấp quyền mới hoặc mở máy chủ ra ngoài. |
| 20 | Cấu hình, thư mục phiên và khóa hiện phục vụ một người dùng. | Repo công khai không đồng nghĩa dịch vụ dùng chung. Trước khi chia sẻ dịch vụ cần tách khóa, lưu trữ và hạn mức từng người dùng. |
| 21 | [daily_eval](../benchmarks/agent/daily_eval.py) và [web_eval](../benchmarks/agent/web_eval.py) kiểm tra trực tiếp layout và cấu hình dsh. | Giữ đối chiếu mã và cấu hình, về sau tách giao diện chạy khỏi giao diện chấm bằng hợp đồng sự kiện có phiên bản. |
| 22 | Có bài đọc mã, sửa file, bài học, dữ liệu SOC và phân tích tĩnh. Chưa đủ căn cứ về dịch vụ cloud hoặc nghiệp vụ thực địa. | Bổ sung nhóm công việc khác nhau, chấm thao tác thật và giữ kết quả trượt. Không dùng bài dữ liệu để khẳng định năng lực tác nghiệp chủ động. |
| 23 | [trial_report](../benchmarks/agent/trial_report.py) đã có TTFT ở proxy. CLI có số đọc cache của model chính. Web còn thiếu so sánh cùng thời điểm. | Đo thời gian từ đầu bước đến phần sinh đầu tiên của dsh, thời gian đến câu cuối, đầu vào chưa cache và số lần đọc lại. Báo riêng khi dữ liệu thiếu. |
| 24 | Độ trễ lớn ở bước sinh là có thật. Chưa có phép đo tải bộ nhớ, băng thông và phân bổ expert theo bước để quy nguyên nhân cho CPU. | So sánh tiền tố, số token đầu vào mới và token sinh trước khi đổi cài đặt. Không suy diễn vị trí chạy expert chỉ từ dung lượng VRAM. |

**Giới hạn bằng chứng.** Các đề là dữ liệu mô phỏng có đáp án xác định. Đo lại đề cũ giúp đánh giá dao động. Đề mới do cùng bên xây dựng vẫn có thể thiên lệch. Các quyết định cho dịch vụ nhiều người dùng và cloud cần kiểm chứng riêng. Giữ nguyên chuẩn hóa văn bản, lọc lệnh chèn, nhãn dữ liệu, chống rò qua URL, hạn chế IP nội bộ, băm và ghi nhật ký.

### Cập nhật sau kiểm tra kiến trúc

[Thay đổi ngày 15/12](https://github.com/MWE-HaTN/agent-harness-bench/commit/040348a) sau mốc khảo sát ban đầu. [Cấu hình và giới hạn](../harness/README.md#tùy-chọn-vận-hành-và-giới-hạn) cho phép kiểm chứng từng phần.

| Góp ý | Phần đã có trong mã | Giới hạn bằng chứng |
|---|---|---|
| 6, 8, 15, 21 | [Bản ghi bước phiên bản 1](../benchmarks/agent/trajectory.py) lưu chi phí, trạng thái lệnh và so tham số của bước đơn liên tiếp. Đọc lại ngoại tuyến không gọi model. | [295 phiên Web và bốn phiên mới](../results/published/trajectory-20261215/REPORT.md). Nếu áp trần 20.000 token ở cuối bước, 44/52 lượt bị ảnh hưởng vốn đạt. [Thử tiếp tục trong cùng phiên](../results/published/resume-20261215/REPORT.md) sau khi dừng và tải lại trang. Chưa thử khôi phục sau mất lịch sử, tính chi phí tiền hoặc tự giới hạn theo người dùng. |
| 2, 8, 12 | [Định tuyến](../harness/guard/routes.py) theo bí danh, khóa tách biệt, giới hạn kích thước và số yêu cầu, khai báo khả năng, báo trường bị loại. Chỉ dự phòng trước khi gửi giữa dịch vụ cục bộ. | Đã kiểm thử giả lập, chưa thử cloud, chưa tính ngân sách tiền toàn tác vụ. |
| 5 | [Kho đầu ra](../harness/guard/artifacts.py) theo tiến trình MCP, giới hạn dung lượng, thời hạn và tìm chuỗi. | Thử hai tiến trình với dữ liệu tổng hợp. Tắt trên Web dùng chung, không khôi phục phần bị cắt trước khi vào kho. |
| 7, 16 | [Bộ kiểm tra sau sửa](../harness/guard/postedit.mjs) đọc kết quả của công cụ, giữ trạng thái chưa biết khi dữ liệu thiếu. | [22 lượt kiểm tệp](../results/published/edits-20261215/REPORT.md) trên CLI. [24 phiên Web](../results/published/web-edits-20261215/REPORT.md) đối chiếu phạm vi, tệp và câu trả lời trên 6 dự án tổng hợp. Chưa chạy mã do model sửa. |
| 13, 14 | [Trích dẫn theo đoạn](../harness/agent_tools.py), đối chiếu nguyên văn và kiểm tra đích chuyển hướng, không tự đi tiếp. | Bằng chứng có mặt trong tài liệu chưa bảo đảm kết luận đúng. |
| 15 | [Phát hiện lặp](../harness/proxy.py) theo tham số và kết quả hoặc cùng lỗi có cấu trúc. | Tùy chọn chưa bật mặc định. Chưa có số liệu Qwen về tác động. |
| 17 | [Kiểm tra bằng chứng](../harness/skill_tools.py) trước khi triển khai skill đang chờ. | Dựa trên nhật ký cục bộ được tin cậy, chưa có chữ ký. |
| 23, 24 | [Đo dòng phản hồi](../benchmarks/agent/stream_metrics.py), tách cache và [kiểm tra đầu vào](../benchmarks/agent/daily_eval.py). | [Guard 26](../results/published/exclusive-20261215/REPORT.md) có đủ độ trễ 85 bước đối chiếu CLI. Chưa đo riêng thời gian GPU hoặc tỷ lệ chuyển chuyên gia qua RAM. |

Các mục còn lại vẫn theo đánh giá ban đầu. Không dùng điểm trên tác vụ tổng hợp để công bố kết quả ở môi trường chưa được đo.

## Các đợt đo trước

**[Đo công việc hàng ngày trên Qwen 4, 15/12/2026](#nghien-cuu-hang-ngay)** · So sánh khả năng làm việc khi giới hạn quyền theo yêu cầu, có chấm hành động và số bước. [Bản ghi và sai lệch](../results/published/daily-20261215/REPORT.md)

**[Tối ưu và kiểm chứng 14/12/2026](#toi-uu-file)** · Trên bốn đề ban đầu, bản mới đạt 4/4, mất 35,26 giây và 52.919 token. Harness trước đó đạt 3/4, mất 57,09 giây và 196.247 token. [Đối chứng trên ba đề mới](../results/published/focus-20261214/REPORT.md) · [Lần đo gốc](#kiem-tra-file) · [Tự thử qua Web](QUY-TRINH-TEST.md#kiem-file-web)

**Quyết định áp dụng trên dsh Web** là dùng chế độ gọn cho file dữ liệu ngoại tuyến có yêu cầu rõ ràng. Các việc khác giữ chính sách hiện có. CLI vẫn có nhánh `harness-v3` để so sánh lịch sử. Chưa có đủ bằng chứng để thêm một agent phản biện vào mọi lượt trên GPU local.

**[Thử giới hạn chi phí sửa](#thu-bounded)** · Bản thử dùng 246 token cho hai lần sửa và giữ lại cả hai bản nháp vì nhãn vẫn sai. So với v3 trên cùng seed, tổng thời gian giảm 14,7% và token giảm 18,6%.

**[Thử kiểm tra bản nháp trước đó](#thu-check)** · Bản thử đúng 6/8, v3 đúng 5/8. Tổng thời gian giảm 8,4% và tổng token giảm 28,6%. Điểm chênh nhau ngay từ bản nháp. Không có lượt nào chuyển từ sai thành đúng sau khi được nhắc.

| Phát hiện tác động đến quyết định | Bước nên thử | Cách biết việc đó có ích |
|---|---|---|
| Trong 22 lượt, 5 câu cuối sai cấu trúc và 1 lượt hết giờ. | [Kiểm tra trước khi gửi](#kiemtra), cho sửa tối đa một lần khi có lỗi cụ thể. | Đếm số bài cứu được, số bài đúng bị làm hỏng và chi phí của cả hai lần. |
| Trong 9 lượt thử ngưỡng mới, chỉ 2 lượt thực sự bỏ nhắc. | [Tách tác động của ngưỡng](#nguong) khỏi dao động giữa các lần sinh. | So sánh những nhánh rẽ từ cùng trạng thái trước khi tự kiểm. |
| Bản thử giảm 20,2% token trên 6 cặp cùng đúng, nhưng đầu vào chưa cache tăng 0,9%. | [Thử thu gọn kết quả công cụ cũ](#morong) trước khi gọi thêm model tóm tắt. | Đo token chưa cache, lượt phải đọc lại, thời gian và nguồn bị bỏ sót. |
| Harness² cần 4 lượt thực thi cùng 3 phiên biên tập ngay ở mức nhỏ nhất. | [Tìm cách sửa skill ngoài phiên người dùng](#harness2), giữ bản gốc để so. | So với dùng cùng ngân sách để giải lại, tính cả chi phí tìm phương án. |

**Đọc theo nhu cầu** · [Dữ liệu dsh](#dulieu) · [Thí nghiệm tiếp theo](#kehoach) · [So sánh 19 tiêu chí](#sosanh) · [Walkinglabs](#walkinglabs) · [LearnHarness](#learnharness) · [Harness²](#harness2) · [Khảo sát mở rộng](#morong) · [Nguồn](#nguon)

<a id="nguon"></a>
## 1. Nguồn và phương pháp

| Kho nguồn | Commit khảo sát | Giấy phép | Bằng chứng đã dùng |
|---|---|---|---|
| [walkinglabs/learn-harness-engineering](https://github.com/walkinglabs/learn-harness-engineering/tree/fe2c4ebd2010aa877b504e141437729296c934e8) | [fe2c4ebd2](https://github.com/walkinglabs/learn-harness-engineering/commit/fe2c4ebd2010aa877b504e141437729296c934e8) | [MIT](https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/LICENSE) | [Tài liệu] [Đề cương][W1] · [Mã] [Đo mô phỏng][W5], [rà cấu trúc][W8] |
| [amosblomqvist/learnharness](https://github.com/amosblomqvist/learnharness/tree/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f) | [91ebc9ff1](https://github.com/amosblomqvist/learnharness/commit/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f) | [AGPL-3.0-only](https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/LICENSE) | [Tài liệu] [Khai báo giấy phép][L21], [kiến trúc][L2] · [Mã] [Bài tập][L4], [đồ thị][L6], [cache][L7], [nén][L18] |
| [google-research/harness2](https://github.com/google-research/harness2/tree/6868817518876de8fd170c6a8354daca273b6191) | [686881751](https://github.com/google-research/harness2/commit/6868817518876de8fd170c6a8354daca273b6191) | [Apache-2.0](https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/LICENSE) | [Bài báo] [Xu và cộng sự][P1] · [Tài liệu] [Giao thức][G3] · [Mã] [Lựa chọn][G6], [kiểm thử][G9] |
| [MWE-HaTN/agent-harness-bench](../README.md) | 385f9fa9b (kho cũ) | [MIT](../LICENSE) | Luật, guard, proxy, bộ chấm và số đếm đã xuất |

Các số liệu thí điểm có từ kho cũ ở mốc `385f9fa9b`. Các liên kết nội bộ trỏ tới [cấu trúc hiện tại](https://github.com/MWE-HaTN/agent-harness-bench/tree/d66e2cf268be86faed8d37babdd96f0338d3dc7f), sau khi tách `results/local/` và `results/published/`.

Phần khảo sát ngoài dùng bản sao cục bộ. Mã và tệp kiểm thử chỉ được đọc dưới dạng văn bản. Chưa chạy ba dự án, gọi model hay tái lập điểm của tác giả trong lần đối chiếu này. Giấy phép trong bảng áp dụng cho kho tương ứng. Bản văn bài báo và blog không cho biết rõ giấy phép của chính bài viết.

[Mã] chỉ nhánh xử lý hoặc điều kiện mà kiểm thử yêu cầu. [Tài liệu] chỉ mô tả của dự án. [Bài báo] và [Blog] ghi kết quả hoặc nhận xét của tác giả. [Suy luận] chỉ cách diễn giải hoặc giả thuyết cho dsh. Điểm mẫu, điểm benchmark và số đo dsh được trình bày riêng.

[Bài báo] Số trang tính từ trang đầu của bản PDF. Các bản đối chiếu gồm [Harness² v1][P1], [SWE-agent v3][S9] và [The Complexity Trap v3][S10]. Với blog, dùng ngày công bố và tên mục để tìm đoạn dẫn.

**Quy ước cho các giả thuyết ở mục 3–5 và 7**

[Suy luận] Các mức kỳ vọng là mục tiêu thiết kế đặt trước. Chưa có ước lượng hiệu quả trên dsh từ các nguồn này. Mỗi phép thử chỉ đổi một cơ chế. Khóa model, quyền, skill, dữ liệu đầu vào, ngân sách và bộ chấm, trừ yếu tố đang thử. Không dùng dữ liệu chấm để hướng dẫn model. Không chuyển lịch sử hoặc bài học giữa các đề mù.

[Suy luận] Khi ghi “A/B được”, dự kiến chạy 48 đề, hai cặp mỗi đề, đảo thứ tự A/B. Tổng cộng khoảng 96 cặp, tức 192 lượt cho **mỗi** phép thử. So tỷ số B/A theo cặp trên thang log cho thời gian từ đầu đến cuối hoặc tổng token đầu vào cộng đầu ra của cả lượt. Tính cả lần sửa và gọi phụ. Báo riêng lượt thiếu số đếm, hết giờ và lỗi. Khi ước lượng bất định, nhóm các lần lặp theo đề.

[Suy luận] Giả định độ lệch chuẩn của log tỷ số khoảng 0,7 cho thời gian và 0,8 cho token. Chỉ kỳ vọng phân biệt được thay đổi cỡ 20% trở lên trên toàn bộ tập. Đây là ngưỡng gần đúng. Không áp ngưỡng này cho tỷ lệ đúng hoặc một nhóm nhỏ có kích hoạt. Luôn ghi số lượt kích hoạt, số đề đạt, số chuyển sai → đúng và đúng → sai. Tiết kiệm chi phí kèm giảm độ đúng cần được báo riêng.

[Tài liệu] [Mục 6.5](#kiemtra) mô tả hai phép kiểm bằng đầu ra cũ và dữ liệu giả. [Mục 8](#kehoach) ghi hai thử nghiệm [check](#thu-check) và [bounded](#thu-bounded) của dsh.

<a id="sosanh"></a>
## 2. Bảng so sánh chi tiết

<details open>
<summary>Bảng kiến trúc và vận hành</summary>

### 2.1. Mục tiêu và cách vận hành

| Tiêu chí | Walkinglabs | LearnHarness | Google Harness² | Harness hiện tại của dsh |
|---|---|---|---|---|
| Sản phẩm | [Tài liệu] [Khóa học và ứng dụng Electron][W1] | [Tài liệu] [Gia sư có trạng thái][L1] | [Tài liệu] [Khung cải tiến harness][G1] | Công cụ, luật, lớp kiểm soát và bộ đo cho dsh |
| Đối tượng cải thiện | [Tài liệu] [Giao việc và kiểm chứng trong kho][W1] | [Tài liệu] [Hiểu và vận dụng kiến thức][L1] | [Tài liệu] [Cải tiến cho đề hiện tại và các đề sau][G1] | Độ đúng, bằng chứng, an toàn, thời gian và token mỗi bài |
| Thành phần thực thi | [Tài liệu] [P05 dùng Claude Code hoặc Codex][W2] | [Tài liệu] [Pi tạo agent mới mỗi lượt][L2] | [Tài liệu] [OpenCode hoặc Codex][G1] | dsh headless khi đo, dsh web khi dùng hằng ngày |
| Vai trò của model | [Tài liệu] [Làm và đánh giá tính năng][W2] | [Tài liệu] [Thăm dò, dạy, luyện][L3] | [Tài liệu] [Giải, đề xuất, tổng hợp, phản tư][G1] | Trả lời, gọi công cụ, tự kiểm và có thể đề xuất sửa skill riêng |
| Đơn vị công việc | [Tài liệu] [Tính năng có thể qua nhiều phiên][W1] | [Tài liệu] [Câu hỏi, bước học hoặc bài luyện][L3] | [Mã] [Mỗi đề chọn tối đa một kết quả cho mỗi chế độ][G14] | Một lượt theo đề và nhánh, ghép cặp khi dùng `trial` |
| Bộ nhớ lâu dài | [Tài liệu] [Tiến độ, tính năng và bàn giao][W1] | [Tài liệu] [Mệnh đề, quan hệ, nguồn][L5] | [Mã] [Cây harness và kinh nghiệm theo miền][G10] [khi đủ trường][G20] | Skill dùng chung, lịch sử sửa và nhật ký từng lượt |
| Quyết định bước tiếp | [Tài liệu] [Điều kiện dừng][W6] và [quay lui][W7] | [Tài liệu] [Vai trò, trạng thái và kết quả công cụ][L3] | [Mã] [Thử ứng viên rồi tổng hợp][G5] | Luật hệ thống, công cụ, proxy và hook trước khi dừng |
| Ranh giới quyền | [Tài liệu] [Tách vai][W2] và [phê duyệt trước khi gộp][W7] | [Tài liệu] [Công cụ tùy vai và thiết lập][L3] | [Tài liệu] [Có thể sửa cả script và plugin][G2]. Đây là phạm vi sửa. | Guard kiểm soát truy cập, lệnh và Python, giữ cố định trong phép so sánh |
| Khả năng dùng với Strata | [Suy luận] [P05][W2] không xác nhận Strata | [Tài liệu] [Có endpoint tương thích OpenAI][L11]. [Suy luận] Chưa xác nhận Strata. | [Suy luận] Cần kiểm đường nối dsh, model và bộ chấm theo [cấu hình mẫu][G11] và [API của Codex][G12]. | Đã dùng dsh gửi key qua proxy đến Strata |
| Chi phí tích hợp ước tính | [Suy luận] §3 cần sửa hook và ghi bộ đếm. Chưa đo giờ công. | [Suy luận] §4 cần một bước kiểm ID. Chưa đo giờ công. | [Suy luận] §5 cần chạy thử trên đề phát triển. Chưa đo giờ công. | Thấp nhất cho thử nghiệm nhỏ dựa trên mã có sẵn |

Căn cứ cho dsh gồm [kiến trúc và Strata][D1], [quy tắc guard][D15] và [cấu hình dsh][D19].

</details>

<details>
<summary>Bảng đo lường và kiểm soát chất lượng</summary>

### 2.2. Đo lường và kiểm soát chất lượng

| Tiêu chí | Walkinglabs | LearnHarness | Google Harness² | Harness hiện tại của dsh |
|---|---|---|---|---|
| Điều kiện đánh giá | [Tài liệu] [Tiêu chí và kế hoạch kiểm của P05][W13] | [Tài liệu] [Phản hồi][L1] và [kết quả luyện trong phiên][L3] | [Tài liệu] [So hành vi][G1] rồi [chấm riêng][G13] | Bộ chấm theo đề, trạng thái tiến trình và phạm vi truy cập |
| Ai kiểm tra? | [Tài liệu] [P05 có tự chấm và người chấm riêng][W11] | [Mã] [Ứng dụng kiểm trạng thái][L22]. [Tài liệu] [Agent hướng dẫn][L1]. | [Mã] [Chọn đầu ra][G14]. [Tài liệu] [Benchmark chấm riêng][G13]. | Cùng agent tự kiểm trước khi chốt, Python chấm sau khi kết thúc |
| Phát hiện lỗi định dạng | [Mã] [P06 đếm truy vấn][W15], không chấm định dạng câu trả lời ở bước này | [Tài liệu] [Kiểm đối số trước khi hiển thị][L12] | [Bài báo] [WorkBuddy có kiểm tệp và cấu trúc][P11] | Bộ đề mới kiểm dòng cuối, tập mã và tham chiếu |
| Nhận biết thiếu dữ liệu | [Tài liệu] [P05 có ca lịch sử rỗng][W13] | [Tài liệu] [Có thể hỏi người học][L3] | [Bài báo] [So hành vi vẫn có thể cùng sai][P5] | Có bài thiếu và mâu thuẫn, nhãn sai làm trượt dù phần giải thích đúng |
| Cách so hai phiên bản | [Tài liệu] [P06 yêu cầu gỡ lần lượt][W3] | [Mã] [Cùng lịch sử tổng hợp, đổi cách ước lượng khi nén][L23] | [Mã] [Gốc, ứng viên và bản tổng hợp][G5] | Đảo thứ tự hai nhánh theo cặp, có seed và số lượt lặp |
| Token và cache | [Mã] [Mô phỏng thao tác ứng dụng][W5] | [Tài liệu] [Tách ngữ cảnh và cache][L8]. [Mã] [Tính giá phiên][L7]. | [Mã] [Đếm lượt và phiên][G4]. [Bài báo] [Hình 6 đo token][P4]. | Proxy ghi đầu vào, đầu ra, cache, suy luận và lượt phụ |
| Khi lỗi hoặc hết giờ | [Tài liệu] [Chặn số vòng][W6], [quay lui có điều kiện][W7] | [Mã] [Thử lại có điều kiện][L16], [từ chối tóm tắt bị cắt][L24] | [Mã] [Kiểm dấu đầu vào nếu có và kiểm tệp kết quả khi tiếp tục][G8] | Lưu lượt hỏng, ghi cận dưới khi thiếu token, `trial` yêu cầu thư mục mới |
| Khả năng suy rộng | [Tài liệu] [Các bài cùng ứng dụng][W1] | [Tài liệu] [Bài luyện yêu cầu vận dụng][L1] | [Bài báo] [Ba bộ đo, bốn cấu hình mỗi bộ][P9] | Có bộ để dành theo họ bài, còn chung trình sinh và tác giả |
| Bằng chứng còn thiếu | [Suy luận] [P06][W3] chưa cho mức tăng điểm dsh | [Suy luận] [Test nén][L23] chưa đo độ đúng của agent giải đề | [Suy luận] [Các bảng chính][P2] [và LAB][P3] chưa kiểm Qwen local với dsh ở ngân sách nhỏ | Đề mù độc lập và số lần lặp đủ để tách biến động |

Căn cứ cho dsh gồm [tự kiểm trước khi dừng][D4], [kế hoạch và mã băm][D7], [chấm mã và nguồn][D8], [cách tính token][D9] và [quy tắc báo cáo][D17].

</details>

<a id="walkinglabs"></a>
## 3. Walkinglabs · Thiết kế phép thử để biết thay đổi nào có ích

### Nguồn

[Tài liệu] [walkinglabs/learn-harness-engineering](https://github.com/walkinglabs/learn-harness-engineering/tree/fe2c4ebd2010aa877b504e141437729296c934e8) · [fe2c4ebd2](https://github.com/walkinglabs/learn-harness-engineering/commit/fe2c4ebd2010aa877b504e141437729296c934e8) · [MIT](https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/LICENSE). Đây là [giáo trình thực hành với ứng dụng Electron][W1].

### Bằng chứng

- [Tài liệu] Đề cương có 14 bài lý thuyết và 8 bài thực hành. P01 so hai cách giao việc. P02 lưu trạng thái trong kho. P03 bàn giao giữa các phiên. P04 [giới hạn phạm vi khi lập chỉ mục][W1].
- [Tài liệu] [P05][W2] yêu cầu giữ nguyên tính năng qua ba lần làm. [Hồ sơ mẫu][W11] dùng tính năng lịch sử hội thoại. Tác giả ghi điểm trên thang 5 cho từng cấu hình.
- [Tài liệu] [P06][W3] yêu cầu chạy mốc yếu, bản đầy đủ, dọn dẹp rồi chạy lại. Sau đó người học gỡ từng thành phần. [P07][W6] lưu trạng thái và dừng khi đạt liên tiếp hoặc hết vòng. [P08][W7] cho quay lại bước gây lỗi và thêm bước phê duyệt.

| Cấu hình P05 | Điểm mẫu do tác giả ghi | Điều kiện |
|---|---:|---|
| [Tài liệu] [Một vai][W12] | 1,6/5 | Tự chấm |
| [Tài liệu] [Người làm và người chấm][W19] | 3,3/5 | Hai vòng sửa |
| [Tài liệu] [Thêm người lập kế hoạch][W20] | 4,9/5 | [Hợp đồng nghiệm thu và ba vòng sửa][W13] |

[Tài liệu] [Rubric P06][W14] ghi tổng thể 5/5. [Mã] [Script][W5] mô phỏng nhập bằng sao chép tệp và ước lượng số đoạn. Ở [bước truy vấn][W15], điều kiện đạt chỉ là đếm đủ năm truy vấn. [Dịch vụ hỏi đáp][W16] có độ trễ mô phỏng. Nó chọn tối đa hai đoạn theo từ khóa. Độ tin cậy là 0,85 nếu có trích dẫn và 0,3 nếu không có.

### Giới hạn của bằng chứng

- [Tài liệu] [Phần giới thiệu][W18] ghi sáu dự án. [Cây thư mục][W9] chỉ có P01–P06 và `shared`. [Hướng dẫn P07][W10] dẫn sang nhánh chính. [Suy luận] Không thể lấy hai thư mục P07–P08 từ cây này để chạy lại.
- [Suy luận] Chênh 3,3 điểm ở hai đầu [P05][W11] dựa trên một tính năng và một hồ sơ mỗi cấu hình. Không có thông tin đủ để ghép cùng model, người chấm, thời gian và token. Không có ngân sách tìm kiếm `k` được báo cáo. Cách chấm và số vòng sửa cùng thay đổi.
- [Tài liệu] [P06][W4] cho ghi mốc yếu thủ công và dùng script ở bản đầy đủ. [Suy luận] Đếm truy vấn và có trích dẫn đều chưa kiểm tra đoạn dẫn có hỗ trợ kết luận hay không.
- [Mã] [Công cụ audit][W8] dùng một số mẫu tiếng Anh. [Ví dụ L14][W17] để trống hàm gọi model. Hàm `verify` tìm `def test` trong mã và `approved` trong nhận xét. Hàm định tuyến chỉ so trạng thái với `fail`. [Suy luận] Hướng dẫn tiếng Việt có thể không khớp từ khóa. Nếu có `def test`, nhận xét `not approved` vẫn có thể cho kết quả đạt.

### Áp dụng cho dsh

[Suy luận] **Chỉ nhắc sửa khi sai cấu trúc.** A nhắc tự kiểm khi có ít nhất ba lần gọi công cụ. B thay điều kiện kích hoạt trong hook dừng bằng kiểm cú pháp theo yêu cầu công khai. Hai nhánh cho sửa tối đa một lần và giữ nguyên bộ chấm cuối. Kỳ vọng thời gian toàn lượt giảm 10%. Đếm lượt bỏ nhắc trên bản nháp hợp lệ, lỗi cú pháp còn lại và lần sửa làm hỏng câu đúng. Có thể chạy A/B trên 48 đề nhưng mức 10% khó phân biệt với nhiễu. Chi phí dự kiến là một lần phân tích mỗi bản nháp và tối đa một lượt sinh sửa mỗi phiên, trong 192 lượt theo [mục 1](#nguon).

<a id="learnharness"></a>
## 4. LearnHarness · Quản lý trạng thái, nguồn bằng chứng và chi phí

### Nguồn

[Tài liệu] [amosblomqvist/learnharness](https://github.com/amosblomqvist/learnharness/tree/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f) · [91ebc9ff1](https://github.com/amosblomqvist/learnharness/commit/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f) · [AGPL-3.0-only](https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/LICENSE). [Khai báo gói][L21] ghi phiên bản 0.8.0. Đây là [gia sư AI có trạng thái][L1].

### Bằng chứng

- [Tài liệu] [LearnHarness][L1] điều chỉnh kế hoạch theo phản hồi. [Ba vai][L3] thăm dò, giảng dạy và luyện tập có các bộ công cụ khác nhau. [Bản ghi phiên][L2] tạo hai dạng dữ liệu riêng cho model và giao diện.
- [Mã] [Đầu lượt][L4], ứng dụng suy ra có bài đang mở hay không từ bản ghi. Trong lượt, [mở và kết thúc bài][L22] cập nhật trực tiếp cờ này.
- [Tài liệu] [Đồ thị][L5] lưu mệnh đề, quan hệ và nguồn. Nó không ghi điểm năng lực người học. [Mã] [Khóa gộp quan hệ][L6] gồm danh sách tiền đề đã sắp và kết luận.
- [Mã] [Lớp nhận dữ liệu][L13] cho phép giải mã mảng bị bọc trong chuỗi ở `propositions` và `chains`. Lớp này khai báo lược đồ cho Pi. Sau bước kiểm lược đồ, hàm kiểm nghiệp vụ tùy chọn có thể trả lỗi để model sửa. Có thể đặt `maxTurns`.
- [Mã] [Trích xuất từ phiên][L14] đòi ID lời giảng thuộc lô đang xét. [Kiểm thử giả lập][L15] lần lượt đưa chuỗi rỗng, ID người học, ID bịa và ID hợp lệ. Một ca khác đưa ID lời giảng thật ở lô khác. Kiểm thử yêu cầu từ chối cả trường hợp đó.
- [Mã] [Khi thử lại][L16], ứng dụng có thể loại phần đuôi lỗi khỏi lịch sử tạm. [Kiểm thử][L17] yêu cầu giữ bản ghi cũ và không thực hiện lại công cụ đã xong trong tình huống mô phỏng. [Bộ giới hạn công cụ][L20] mặc định phát tín hiệu hủy sau 30 giây. Công cụ có tối đa 250 ms nữa để trả kết quả trước khi lời gọi bị từ chối.
- [Mã] [Tỷ lệ cache của phiên][L7] bằng `Σ đọc / Σ (đầu vào mới + đọc + ghi)`. Không tính lại phần ghi một giờ. Hàm trả `null` nếu thiếu đầu vào, số đếm không hợp lệ hoặc không ghi nhận đọc dương. Chi phí phiên tách lượt chưa có giá và lượt thuê bao.
- [Tài liệu] [Đồng hồ ngữ cảnh][L8] dùng phản hồi đủ điều kiện gần nhất. Với Pi thông thường, tử số gồm đầu vào mới, đầu ra, đọc và ghi cache. Antigravity dùng số đo riêng về phần ngữ cảnh đang dùng. Sau nén thành công, số đo cũ hết hiệu lực.
- [Mã] [Bước nén][L10] ước lượng kích thước và tìm điểm cắt. [Tóm tắt rỗng][L18] hoặc [dừng vì giới hạn đầu ra][L24] không tạo mốc mới. [Kiểm thử mười chu kỳ][L19] yêu cầu giữ toàn bộ lịch sử nhưng chỉ gửi một tóm tắt. Kiểm thử cũng yêu cầu giữ mốc cũ khi bản mới bị cắt.

### Giới hạn của bằng chứng

[Tài liệu] [Khôi phục công thức toán][L12] chỉ tác động đến hiển thị. [So sánh cách ước lượng][L9] dùng dữ liệu tổng hợp. [Mã] [Test][L23] cố định lịch sử, model giả, ngưỡng và tóm tắt. [Suy luận] Đây là các ca kiểm hành vi. Không có tập đề dsh, điểm benchmark, `k` hay ngân sách chung để ước lượng lợi ích. ID hợp lệ chưa xác nhận nội dung. Tín hiệu hủy chưa chứng minh tiến trình con đã dừng.

[Tài liệu] [Cấu hình tùy chỉnh][L11] hỗ trợ một endpoint tương thích OpenAI, kể cả máy chủ cục bộ. [Suy luận] Chưa xác nhận Strata. Lời gọi tóm tắt có thể đã tốn token trước khi [ghi số dùng][L18]. Chỉ đếm mốc thành công sẽ bỏ sót khả năng này.

### Áp dụng cho dsh

[Suy luận] **Kiểm phạm vi ID trước khi gửi.** A chỉ kiểm cú pháp. B kiểm thêm ID có trong danh sách nguồn công khai của chính lượt đó. Không đọc đáp án. Cho sửa tối đa một lần ở cả hai nhánh. Kỳ vọng tỷ lệ bài trượt do ID ngoài phạm vi giảm 2 điểm phần trăm trên toàn tập. Đếm ID bị từ chối, lần đổi sang ID hợp lệ và lần vẫn dẫn sai nội dung. Đối chiếu điểm cuối độc lập. A/B trên 48 đề chỉ có tính thăm dò cho lỗi hiếm này. Ngưỡng 20% về chi phí không đánh giá được tỷ lệ lỗi. Chi phí gồm lập bảng ID theo lượt và tối đa một lần sửa mỗi phiên trong 192 lượt.

<a id="harness2"></a>
## 5. Google Harness² · Cải tiến bằng cách thử và so sánh hành vi

### Nguồn

[Tài liệu] [google-research/harness2](https://github.com/google-research/harness2/tree/6868817518876de8fd170c6a8354daca273b6191) · [686881751](https://github.com/google-research/harness2/commit/6868817518876de8fd170c6a8354daca273b6191) · [Apache-2.0](https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/LICENSE). [Harness²][G1] cải tiến harness trong khi giữ nguyên trọng số model. [Bài báo] [Xu và cộng sự, arXiv:2610.14224v1][P1].

### Bằng chứng

**Quy trình trong bản phát hành**

- [Tài liệu] [Trong một đề][G1], hệ thống so hành vi của các lần giải để chỉnh harness. Thiết kế không cần đáp án chuẩn khi cải tiến. [Lệnh chấm và báo cáo][G13] chạy riêng. [Tám nhóm có thể sửa][G2] gồm prompt hệ thống, quy tắc, bộ nhớ, hướng dẫn công cụ, agent phụ, skill, script và plugin.
- [Mã] [Chế độ song song][G5] nhận kết quả gốc, thử đề xuất chung và đề xuất theo miền, rồi tổng hợp. [Ngân sách logic][G4] cho một đề và một chế độ là `4k` lượt giải và `3k` phiên biên tập. Với `k = 1`, có một lượt gốc, hai lượt thử và một lượt cuối. Ba phiên biên tập gồm hai lần đề xuất và một lần tổng hợp.
- [Mã] [Tập chọn][G6] chỉ xét nhãn bản cuối. Khi `k = 1`, [không có phiên chọn riêng][G7]. Nếu không có đầu ra đủ điều kiện, bước chọn báo lỗi. [Sau khi chọn][G14], hệ thống có thể rút kinh nghiệm.
- [Mã] [Prompt phản tư][G16] cho phép bỏ qua bài học. [Bộ đọc][G17] yêu cầu `cue`, `lesson`, `evidence` và gọi hàm rà dấu vết chấm điểm. [Thư viện][G10] chỉ ghi cây đã chọn nếu [đủ dữ liệu][G20]. Lý do được ghi nếu có. [Bộ lập lịch][G18] chỉ giữ các mục của đề đã qua trong cùng miền. [Tài liệu] [Seed][G3] quy định cách xáo đề, không cố định việc lấy mẫu của model.
- [Mã] [Khi tiếp tục][G8], mã so dấu nhận diện đầu vào nếu cả hai phía đều có. Nó kiểm tra thư mục, đầu ra và cây harness đã chọn. [Kiểm thử][G9] bao gồm đổi prompt, sửa nội dung và thêm tệp.

**Kết quả tác giả báo cáo**

[Bài báo] [Thiết kế thí nghiệm][P9] dùng bốn cấu hình trên ba bộ đo. Các bảng chính lấy trung bình ba luồng độc lập có xáo thứ tự. Mỗi luồng khởi đầu với thư viện trống. [Số bước][P8] đếm lượt model trong phiên thực thi. [Phụ lục D][P12] ghi bộ biên tập và bộ chọn dùng Claude Opus 4.8 trong OpenCode ở mức suy luận cao. Trần mỗi lượt giải là 200 lượt model và 3.600 giây. WorkBuddy dùng thời hạn container gấp đôi mặc định của bộ đo.

[Bài báo] [WorkBuddy-Bench][P10] có 40 đề Code, 35 Web và 25 Office trong phần kiểm tra. [Điểm chung][P2] là trung bình ba miền với trọng số bằng nhau. [JobBench][P11] chấm 34 đề kiểm tra trên 65 đề theo rubric có trọng số, dùng Claude Opus 4.8. [LAB][P8] dùng 100 đề kiểm tra, chấm bằng Claude Sonnet 4.6. Partial là tỷ lệ tiêu chí đạt.

[Bài báo] Bảng dưới so mốc gốc với một bước cải tiến, `k = 1`. Chênh lệch tính từ các trung bình đã công bố.

| Bộ đo | Model / agent | Điểm gốc → mới | Chênh lệch | Bước TB gốc → mới | Nguồn |
|---|---|---:|---:|---:|---|
| WorkBuddy-Bench, trung bình ba miền | GLM-5 / OpenCode | 64,2 → 75,7 | +11,5 điểm | 13,5 → 13,7 | [Bài báo] [Bảng 1, tr. 8][P2] |
| WorkBuddy-Bench, trung bình ba miền | Gemini 3.5 Flash / OpenCode | 72,4 → 77,5 | +5,1 điểm | 25,4 → 21,9 | [Bài báo] [Bảng 1, tr. 8][P2] |
| JobBench | Gemini 3.5 Flash / OpenCode | 31,5 → 36,0 | +4,5 điểm | 63,6 → 69,3 | [Bài báo] [Bảng 2, tr. 9][P3] |
| JobBench | Gemini 3.5 Flash / Codex | 33,9 → 35,3 | +1,4 điểm | 53,6 → 54,5 | [Bài báo] [Bảng 2, tr. 9][P3] |
| LAB, tỷ lệ tiêu chí đạt | GLM-5 / OpenCode | 59,6% → 71,4% | +11,8 điểm phần trăm | 13,6 → 15,8 | [Bài báo] [Bảng 2, tr. 9][P3] |

[Bài báo] [Bảng 3, tr. 10][P4] dùng Gemini 3.5 Flash trong OpenCode, `k = 1`, trên hai tập kiểm tra nêu trên. Đây là điểm tác giả báo sau khi thay đổi quy trình.

| Điều kiện | WorkBuddy-Bench | JobBench |
|---|---:|---:|
| [Bài báo] [Đầy đủ][P4] | 77,5 | 36,0 |
| [Bài báo] [Không đọc hoặc ghi thư viện][P4] | 74,4 | 34,2 |
| [Bài báo] [Hai bộ biên tập chung thay hai vai chuyên biệt][P4], cùng số ứng viên và ngân sách thử | 74,6 | 32,3 |
| [Bài báo] [Chọn một trong hai sau khi thử, bỏ tổng hợp][P4] | 75,9 | 34,1 |

[Bài báo] [Bảng 6, tr. 23][P6] dùng Gemini 3.5 Flash trong OpenCode trên WorkBuddy. Tác giả cải tiến song song với `k = 5` **trước khi** gỡ từng nhóm và không tối ưu lại. Trung bình ba miền là 80,8 khi đủ thành phần, 75,5 khi bỏ skill, 77,1 khi bỏ script và 79,3 khi bỏ nhóm prompt.

[Bài báo] [Bảng 7, tr. 25][P7] dùng Gemini 3.5 Flash trong OpenCode với `k = 1`. Trên JobBench, số lần gọi công cụ trung bình mỗi đề tăng 27,4 → 32,8 và tỷ lệ lỗi giảm 14,4% → 9,1%. Trên LAB, số lần gọi tăng 20,8 → 25,2 và tỷ lệ lỗi giảm 2,0% → 1,6%.

### Giới hạn của bằng chứng

- [Bài báo] [Hình 6][P4] tính token thực thi và cải tiến trước khi nộp trên JobBench và WorkBuddy. [Mã] [Các lệnh ghi lượt][G15] chỉ truyền nhãn khi ghi thực thi. Phiên biên tập có truyền giá. [Ledger][G4] mặc định giá bằng 0. [Suy luận] Tổng USD ở đây không đủ để tính chi phí thật. Cần cộng cả lần thử lại, chọn, phản tư và chấm khi phát sinh. Số bước của phiên thực thi cũng không cho tổng này.
- [Bài báo] [Phụ lục B][P11] mô tả LAB có 1.251 đề. Mọi điểm LAB trong bài đều dựa trên [100 đề kiểm tra][P8]. [Tài liệu] [Hướng dẫn phát hành][G19] ghi luồng đầy đủ 1.143 đề. Phân hoạch tạo tại chỗ. Phiên bản dữ liệu JobBench phụ thuộc lần tải. [Suy luận] Chưa giải thích được chênh lệch hai tổng LAB. Chưa xác nhận trùng ID, phiên bản dữ liệu, thứ tự hoặc kết quả khi chạy lại.
- [Tài liệu] [Môi trường mẫu][G11] dùng Linux và Vertex. WorkBuddy cần Docker. [Codex][G12] dùng Responses API và tắt sandbox trong cấu hình này. [Tác giả ghi nhận][G13] một lượt Codex tự tải rubric JobBench khi có mạng. [Suy luận] Tách lệnh chấm chưa bảo đảm đề kín. [Tài liệu] Cấu hình [dsh thử nghiệm][D19] dùng `openai-completions`. [Suy luận] Chưa xác nhận tích hợp trực tiếp.
- [Bài báo] [Mục F][P5] lưu ý chi phí tăng và khả năng nhiều lượt cùng sai. Chạy song song có thể giảm thời gian chờ khi đủ tài nguyên. [Suy luận] Ba luồng trên các model nêu trên không cho mức tăng dự kiến của Qwen với dsh. Không cộng mức giảm ở Bảng 6. Bảng 3 xác nhận ngân sách thăm dò ngang nhau cho phép đổi vai.

### Áp dụng cho dsh

[Suy luận] **Chọn một hướng dẫn đọc tệp trước khi đo mù.** Trên 10 đề phát triển, so hướng dẫn chung với hướng dẫn theo miền rồi tổng hợp một bản cố định. Chỉ thay văn bản của một skill. A giữ bản gốc, B dùng bản đã khóa. Cả hai dùng cùng bộ chấm và ngân sách. Kỳ vọng giảm 25% tổng token toàn lượt nhờ tránh đọc lại cùng vùng tệp chưa đổi. Đếm lượt kích hoạt skill, số lần đọc trùng cùng mã băm và số nguồn bị bỏ sót. A/B được trên 48 đề nếu áp dụng cho toàn tập. Chi phí phát triển dự trù theo `k = 1` là 40 lượt giải và 30 phiên biên tập, chưa kể chấm và thử lại. Chi phí đánh giá là 192 lượt với bộ nhớ khóa. Phép này chỉ đo bản hướng dẫn đã chọn. Không suy ra hiệu quả của học liên tục.

<a id="dulieu"></a>
## 6. Đối chiếu với dữ liệu của harness hiện tại

<a id="nghien-cuu-hang-ngay"></a>
### Giảm công cụ và chi phí tự kiểm trên công việc hàng ngày

**Ngân sách suy luận theo yêu cầu.** Trong [29 phiên dsh mới và 164 phiên cũ](../results/published/budget-20261215/REPORT.md), bộ đo xác nhận 133 yêu cầu gửi tới proxy có trường ngân sách đúng như cấu hình. Dữ liệu phía máy chủ không đủ để khẳng định bước nào thực sự chạm trần. Cả hai mức 2.048 và 4.096 đều hết giờ ở cùng một bài. Riêng mức 4.096 dùng ít nhất 450.775 token ở bài này dù không lặp lệnh trùng tham số. Cần đo tiến độ và tổng chi phí toàn phiên khi thử kiểm soát vòng lặp. Giữ nguyên cấu hình Web.

**Chi phí của cách sửa tệp.** [Mười cặp CLI và bảy lượt hồi quy](../results/published/in-place-20261215/REPORT.md) cho thấy việc chỉ giữ công cụ chỉnh sửa tại chỗ làm giảm tổng thời gian từ 428,16 xuống 298,28 giây nhưng tăng số lệnh từ 137 lên 189. Hai lần thử trên cùng một dự án báo cáo tiết kiệm 144,15 giây. Tám cặp khác chậm thêm 14,27 giây. [Phân tích lại 12 phiên Web](../results/published/in-place-20261215/web-lengths.jsonl) cũng cho thấy độ dài lệnh ghi không giải thích được biến động thời gian. Bộ đo hiện tách số ký tự suy luận, văn bản và tham số theo loại bước. Giữ nguyên cách chọn công cụ trên Web.

**Giảm tự kiểm khi có dữ liệu đối chiếu.** [Guard 33](../harness/guard/readback.mjs) so văn bản đọc lại với thay đổi đã ghi nhận trước lúc dừng, kiểm cú pháp và yêu cầu JSON. [Sáu dự án chạy lại](../results/published/readback-20261215/REPORT.md) có ba phiên xác nhận đủ 13 tệp. Thời gian sau khi tiếp tục giảm từ 111,225 còn 51,360 giây. Toàn bộ hai lượt dsh tăng 63,269 giây. Phần tạo các lệnh ghi trước khi ngắt tăng 95,323 giây. CLI vẫn đạt 7/7 nhưng dùng thêm ba bước và 28.957 token. Cần tách chi phí tạo lệnh khi đánh giá hiệu quả guard.

**Giữ phạm vi qua thao tác dừng và tải lại trang.** [Guard 32](../harness/guard/resume.mjs) phân loại lại yêu cầu gốc khi người dùng chủ động tiếp tục. [Mười phiên Web và bảy phiên CLI](../results/published/resume-20261215/REPORT.md) cho thấy hai dự án chưa ghi đều làm xong và sáu dự án đã sửa không ghi thêm. Một câu trả lời sai định dạng sau bảy lượt đọc lại. Điểm đầy đủ của Web là 0/10 do mất bộ đếm bước hủy, kết quả cuối đạt 9/10. CLI đạt 7/7, tiết kiệm token nhưng tăng thời gian so với mốc trước. Cần kiểm chứng lại định dạng khi tiếp tục, tránh gọi tự kiểm chỉ vì đếm được nhiều lần đọc.

[Guard 31](../results/published/typed-input-20261215/REPORT.md) · Mô tả rõ kiểu dữ liệu của Python không cải thiện độ đúng ở các phiên có dữ liệu trong bộ nhớ. Trong hai đề mới, chi phí tạo lệnh lớn hơn chi phí thực thi. Tắt `typedInput`. Với yêu cầu cấm công cụ và có giới hạn từ rõ, lần đầu đo được hai bản nháp CLI vượt trần. Cả hai chuyển từ trượt sang đạt với thêm 8.335 token và 10,352 giây sinh câu trả lời. Bật `wordLimit` cho nhóm này, chấp nhận chi phí sửa khi cần. Trong tám phiên Web bật cờ, không bản nào vượt giới hạn. Chưa kiểm chứng bước viết lại trên Web, cũng chưa biết tác dụng với các ngôn ngữ và cách tách từ khác.

[Guard 30](../results/published/web-edits-20261215/REPORT.md) · Đo sửa tệp trực tiếp trong dsh Web, có 6 dự án tổng hợp, mỗi nhánh chạy hai vòng theo thứ tự đảo. Cả 24 phiên đạt về câu trả lời, phạm vi và tệp sau sửa. Lược 1.283 ký tự hướng dẫn liên kết khi chỉ trả JSON tác động tới 10 cặp. Phần đọc cache giảm 11.007 token, đầu vào còn lại và đầu ra tăng tổng cộng 11.042. Thời gian tăng 23,7% và số lệnh trùng tăng từ 7 lên 25. Riêng lượt 65,273 giây có 29,511 giây tạo bản vá và 20,056 giây tạo 12 lệnh đọc lại. Giữ hướng dẫn giao diện. Các số đo cho thấy cần theo dõi từng bước và phân biệt thời gian tạo lệnh với chạy lệnh. Hai vòng chưa đủ để quy mọi thay đổi hành vi cho việc rút gọn.

[Guard 29](../results/published/brief-20261215/REPORT.md) · Cờ kiểm tra số từ đặt ở cuối lượt không can thiệp vào bất kỳ bản nháp nào trong 14 cặp CLI hoặc 4 cặp Web. Chênh lệch 12/14 → 13/14 CLI chưa chứng minh hiệu quả. Hai nhánh Web cùng đạt 4/4, chênh lệch lớn nhất xảy ra trước khi có chữ đầu của câu trả lời. Một lượt trượt CLI thiếu đủ hai nhãn mô hình theo bộ chấm, chưa đủ để kết luận người học nhận giải thích sai. Giữ chính sách 27.

[Guard 28](../results/published/edit-catalog-20261215/REPORT.md) · 4.005 → 1.981 ký tự danh mục. Sau hai vòng trên bốn đề sửa tệp, thời gian giảm 23,84 giây. Bỏ trọn đề dự án 14 tệp ở cả hai nhánh thì tăng 6,63 giây. Hai đề mới đều đạt và tăng 25,67 giây. Cộng 10 cặp, lệnh trùng tăng 5 → 10, token trừ đọc cache giảm 1,6%. Giữ danh mục đầy đủ.

[Guard 27](../results/published/edits-20261215/REPORT.md) · Sáu cặp sửa mã CLI tăng 5/6 → 6/6. Thời gian 191,76 → 117,14 giây, 42 → 30 bước, tổng token 463.961 → 206.741. Cùng đạt ở năm cặp thì token sau khi trừ đọc cache tăng 35.971 → 43.624. Một bản nháp đúng bị bọc thêm nội dung khi đối chứng tự kiểm, cũng trong phiên đã có một lần gọi ngoài phạm vi bị từ chối. Bản thử giảm quyền và kiểm cú pháp sau sửa cùng lúc, chưa tách riêng hai hiệu ứng. Web thử ba bài chỉ đọc, chưa có bằng chứng sửa tệp trên Web.

[Guard 26, 39 lượt chấm](../results/published/exclusive-20261215/REPORT.md) · Trong sáu cặp CLI có điều kiện nguồn độc quyền, thời gian giảm 319,52 → 242,92 giây và token giảm 195.211 → 171.389. Năm cặp không được cấp biến mới lại tăng 158,28 giây. Cả 11 cặp cùng đạt, đầu vào sau trừ đọc cache giảm 1.898 token nhưng đầu ra tăng 14.974 token. Web cùng đạt 4/5, bản thử mất 620,763 giây so với 264,806 giây. Ngay trên ba bài cùng đạt, bản thử vẫn chậm hơn 70,541 giây. Một lần lỗi đo CLI được tách riêng. Không bật chế độ này trên Web.

**[Guard 25, 24 phiên mới](../results/published/recovered-20261215/REPORT.md)**. Thử bỏ tự kiểm khi lỗi tính toán muộn được khắc phục ngay ở lần cuối. Điều kiện mới chưa xuất hiện trong phiên thật. Hai bản cùng đạt 7/7 cặp CLI. Chênh 60,72 giây, trong đó 48,05 giây đến từ một bài có cùng số bước và không tự kiểm. Một lần tự kiểm định dạng ở đề mới cứu được câu sai với 5.178 token. Giữ kiểm tra định dạng và cấu hình cũ.

**[Guard 24, 28 phiên mới](../results/published/single-20261215/REPORT.md)**. Mô tả công cụ đã thay đổi trong cả sáu phiên ứng viên có bản ghi tiêu đề yêu cầu. Qwen tham chiếu `SOURCE_TEXT` ở 1/16 lệnh Python trên các cặp CLI và 4/4 lệnh Web. Mười cặp giảm 24,9% thời gian và 8,5% token, cùng đạt 9/10 toàn quá trình. Riêng tám cặp cùng đạt, token giảm 0,5%, tăng 1,3% sau trừ đọc cache. Trong một phiên tính toán, tự kiểm tốn 26.624 token sau khi đã khắc phục lỗi và trả lại nguyên câu đúng. Cần đo việc sử dụng dữ liệu thực và ghi lại quyết định tự kiểm trước khi thay đổi cơ chế mặc định.

**[Guard 23 trên 26 phiên](../results/published/static-json-20261215/REPORT.md).** Tám cặp CLI cho cùng 8/8 đáp án đúng khi giao. Bản 23 đạt 8/8 theo bộ chấm CLI, bản 22 đạt 7/8. Nếu tính thêm điều kiện không có lỗi công cụ, cả hai cùng 6/8. Thời gian giảm 3,8%, token giảm 21,9% nhưng lượt chậm nhất tăng 29,36 giây. Một lần sinh cuối dùng 18.253 token cho 38 ký tự hiển thị. Chỉ đếm bước không phản ánh được chi phí này. Web đạt 2/3 vì một lỗi kiểm tra dữ liệu dù câu trả lời đúng.

**[Guard 22 trên 24 phiên](../results/published/source-text-20261215/REPORT.md).** Ở bài JavaScript cũ, đối chứng chép dãy 508 số hai lần rồi hết giờ. Phiên có văn bản nguồn trong bộ nhớ chỉ cần một lệnh và đạt trong 50,17 giây. Ba bài mới vẫn chỉ đạt 2/3 ở cả hai nhánh. Một bài chép lại dãy 240 số hai lần dù đã có dữ liệu. Hai đáp án C++ đúng nội dung đều bị loại vì dấu Markdown. Cần phân biệt khả năng cung cấp dữ liệu với việc model có thật sự dùng nó.

**[Guard 21 trên 30 phiên](../results/published/records-20261215/REPORT.md).** Một phần mở rộng chưa hỗ trợ làm mất giới hạn nguồn cho cả lượt. Khi mở rộng danh sách, cần thử cả đường truyền sang Python. Tách sáu lượt thăm dò có lỗi tích hợp. Trên hai vòng sau sửa, ba bài với dữ liệu JSON Lines đạt 6/6 thay vì 4/6. Đáp án đúng 6/6 ở cả hai nhánh. Số lần gọi Python giảm 12 → 6, tự kiểm giảm 6 → 0, tổng token giảm 80,4%, trừ phần đọc cache giảm 7,1%. Web đúng 5/5, một lượt lỗi công cụ làm điểm toàn quá trình còn 4/5. Bài JavaScript cũ hết giờ. Cấu hình mới đang dùng trên Web.

**[Tự kiểm qua bốn đợt đo và 49 phiên mới](../results/published/retry-20261215/REPORT.md).** Trong 65 lần có thể chấm trước và sau, tự kiểm do sai định dạng cứu 4/13 câu. 52 lần tự kiểm do lỗi hoặc lịch sử thao tác khác dự kiến làm hỏng 6 câu đúng và không cứu được câu nào. Bỏ đúng một cặp dấu bao Markdown cứu 10 câu trên 147 lượt có theo dõi luồng. Guard 20 không kích hoạt hai điều kiện mới ở các phiên đo trực tiếp. Cần xử lý cả trường hợp danh sách nguồn bị bỏ qua khi có tệp JSONL.

**[Guard 19 trên 63 phiên](../results/published/first-20261215/REPORT.md).** Đọc danh sách nguồn từ câu đầu giúp xác nhận 19/19 yêu cầu Web thay vì 13/19. Cùng đạt 12/13 bài chung, thời gian giảm 33,4%, token giảm 28,5%. Bản thử trả đúng trực tiếp 11/13 và đạt 13/13 câu sau định dạng, một lượt có lỗi công cụ. Bốn bài CLI mới cho thấy rủi ro khi áp dụng rộng hơn. Bản thử chỉ đạt 2/4 so với 4/4, một câu đúng bị tự kiểm làm hỏng sau khi tính lại thành công. Một lượt khác báo hết token nhưng vẫn phát sinh lệnh Python. Cần kiểm tra riêng cả hai đường xử lý này.

**[Guard 18 và phân tích 203 phiên](../results/published/clause-20261215/REPORT.md).** Có 51 lần tự kiểm trên nhiệm vụ giới hạn nguồn với đủ dữ liệu trước và sau. Trong 36 lần đã có đối tượng hoặc mảng JSON, tự kiểm không cứu câu nào, làm hỏng 5 câu và dùng 314.686 token. Ở 15 bản nháp khác, tự kiểm cứu 4 câu. Mỗi lần mất câu đúng đều có thêm văn bản ngoài bản nháp. Kết quả ủng hộ việc đo và xử lý riêng lỗi định dạng, chưa đủ để khẳng định có thể tắt mọi bước kiểm tra. Trên bốn bài mới, Guard 18 nhanh hơn 18,1% và giữ 3/4 lượt đạt. Trên 12 bài Web chung, số lượt đạt giảm từ 10 xuống 9. Riêng một yêu cầu quyền chờ 140,127 giây trước khi bị từ chối.

**Dữ liệu mới từ [150 phiên Qwen 4](../results/published/json-review-20261215/REPORT.md).** Trên 10 bài Web chung, bản 17 đạt 10/10 so với đối chứng 7/10, giảm 35,5% thời gian và 27,1% token. Trên 15 cặp CLI, điểm tăng 13/15 → 14/15 sau khi bỏ dấu Markdown ở hai câu, trong khi bản thân model chỉ trả đúng 12 câu gốc. Tổng thời gian tăng 2,02 giây. Trong 61.553 token giảm được, chỉ 89 token còn lại sau khi trừ phần đọc cache.

**Kiểm tra khả năng áp dụng.** Bốn bài mới sau khi chốt mã cho kết quả 1/4 so với đối chứng 3/4. Hai lần trả thẳng JSON đúng cú pháp vẫn sai nội dung. Bộ lọc cũng bỏ sót danh sách tệp vì hiểu ký hiệu thời gian là mẫu chọn tệp. Giữ chính sách Guard 14. Ưu tiên kiểm tra khả năng nhận diện nguồn ở câu lệnh độc lập và đo độ đúng khi model không tính trên dữ liệu. Khi đánh giá tiếp, cần ghi cả điểm gốc, điểm sau định dạng và các lệnh bị từ chối.

**Tự kiểm theo lịch sử thao tác.** [Guard 14, 47 phiên mới](../results/published/review-20261215/REPORT.md) chỉ bỏ lượt viết lại trên yêu cầu giới hạn nguồn và trả JSON khi đã đọc đủ, gọi Python đúng một lần thành công và trả JSON hợp lệ. Trong 15 cặp CLI, điểm tăng 9/15 → 14/15. Đối chứng sửa đúng thành sai 4 lần trên 15 lượt tự kiểm, bản thử 0 lần trên 6 lượt. Hai trường hợp có bằng chứng câu đúng bị bọc thêm văn bản. Thời gian giảm 31,8%, số bước giảm 23,7%, tổng token giảm 66,3% nhưng chỉ giảm 1,4% sau khi trừ phần đọc cache. Có bài gọi Python liên tiếp bảy lần với mã khác nhau. Trên Web, bản thử đạt 10/10, một lần tự kiểm sửa sai định dạng và ba lần giữ nguyên. Đợt Web lịch sử đạt 6/10 và nhanh hơn 15,255 giây. Khác thời điểm và cấu hình, chưa đủ bằng chứng tách riêng tác động của mỗi thay đổi.

**Đọc lại dữ liệu trong bộ nhớ.** [114 phiên Qwen4 với Guard 11–13](../results/published/snapshot-20261215/REPORT.md) thử ba cách đưa dữ liệu dsh đã đọc vào Python. Chỉ cung cấp từ điển hoặc luồng theo tên ngắn đều mất một bài đạt trong 12 cặp CLI mỗi thử nghiệm. Khi chấp nhận thêm đúng đường dẫn đã đọc, điểm tăng 5/10 → 7/10 trên nhóm khác. Bản bổ sung hỗ trợ BOM đạt 14/16 trên Web so với 13/16, giảm 8,3% tổng thời gian và 1,9% token qua hai vòng đảo thứ tự. Ở bảy cặp Web có xác nhận chuyển dữ liệu, điểm tăng 5/7 → 7/7 nhưng thời gian tăng 1,485 giây và chỉ bớt sáu token. Phần tăng tốc quan sát được chủ yếu nằm ở các lượt không chuyển dữ liệu. Bật thử có giới hạn để giảm lỗi mở lại tệp, tiếp tục theo dõi độ đúng ở bài mới và lỗi cú pháp do model sinh.

**Nhạy với cách diễn đạt.** [Guard 10 trên 37 phiên](../results/published/sources-20261215/REPORT.md) mở rộng giới hạn nguồn khi người dùng không gõ “offline”. Trên 11 cặp CLI, điểm toàn lượt tăng 8/11 → 9/11 nhưng đáp án đúng giảm 11/11 → 10/11. Thời gian giảm 35,9%. Token giảm 68,8% nếu tính cả đọc cache, chỉ giảm 4,8% nếu bỏ phần đó. Trong 11 lần tự kiểm của đối chứng, mười lần giữ nguyên điểm đúng và một lần sửa sai thành đúng. Mười phiên Web có ba lượt bị chặn đọc tệp qua Python và chỉ sáu lượt đạt đầy đủ. Đã tắt tùy chọn mới trên Web.

**Đưa giới hạn vào trường tham số của công cụ.** [40 phiên CLI](../results/published/inputs-20261215/REPORT.md) thử chuyển mô tả dữ liệu Python sang trường `code`. Tám cặp nhiều tệp cùng đạt 8/8, giảm 14,4% thời gian và 10,7% token. Trên bốn cặp kế tiếp về chất lượng, bản thử chỉ đạt 2/4 so với 3/4. Cộng 12 cặp, cả hai nhánh đều gọi Python 12 lần. Chi phí có thể chuyển từ thao tác sang suy luận hoặc sang công cụ khác. Giữ mô tả ngắn đang dùng.

**Bớt yêu cầu dùng skill và thử lại có đủ không?** [24 phiên mới](../results/published/scope-20261215/REPORT.md) cho thấy điểm tăng từ 14/16 lên 15/16 trên bài cũ nhưng giảm từ 3/4 xuống 2/4 trên bài mới. Thời gian model sinh các bước gọi Python tăng 66,48 giây dù thời gian công cụ thực thi giảm 0,44 giây. Ở bài SOC mới, cả hai bản đều trả đúng nhưng bị chặn mở tệp. Chỉ một trong tám phiên mới trên bốn bài này vừa đạt vừa không ghi nhận lỗi. Bổ sung thống kê yêu cầu duyệt để phân biệt lệnh đang chờ quyền với lệnh đã thực thi. Giữ luật đang dùng.

**Chi phí ngoài vòng giải bài.** [Đo riêng tiêu đề phiên](../results/published/titles-20261215/REPORT.md) cho thấy cứ mở phiên mới lại phát sinh một yêu cầu model đặt tiêu đề. Dùng tên mặc định làm tổng thời gian tới thông điệp hoàn chỉnh đầu tiên trên tám bài Web giảm từ 34,19 xuống 27,72 giây. Tổng thời gian vẫn tăng 12,8% cùng ba bước bổ sung. Ở thử nghiệm tiếp theo, bỏ 1.283 ký tự hướng dẫn liên kết tệp trên bảy lượt giúp giảm 3,4% token cả đợt nhưng giảm một bài đạt. Web giữ hướng dẫn này. Cần tách chi phí tác vụ phụ, thời gian bắt đầu phản hồi và thời gian hoàn thành. Nhật ký chưa cho biết số token thực sự tiết kiệm được khi tắt tạo tiêu đề.

**Thời gian model chuẩn bị gọi công cụ.** [Lượt đo theo nhóm bước](../results/published/contract-20261215/REPORT.md) ghi nhận một phiên 165,22 giây có 134,24 giây chờ model soạn hai lệnh Python và 1,13 giây chạy lệnh. Thu gọn mô tả công cụ giảm chi phí Web trên bốn cặp cùng đạt nhưng làm tăng chi phí CLI trên bảy cặp cùng đạt. Kiểm thử riêng trên Web vẫn cần thiết. Cả hai bản chỉ đạt 5/8 trên Web dù bản ngắn đạt 8/8 ở đợt CLI xen kẽ. Một lượt từng đúng sau lỗi công cụ vẫn có chi phí sửa lỗi. Bộ đo giờ ghi riêng số phiên đạt mà không gặp lỗi, đồng thời giữ nguyên tiêu chí chấm cũ.

**Độ tin cậy của phép chấm.** [Lượt xác nhận](../results/published/reads-20261215/REPORT.md#xác-nhận-trên-phiên-bản-đang-dùng) đạt 14/16, có một bài hết giờ và một bài dạy học sai. Trên ba bài mới, cả hai cấu hình đạt 2/3. Ở bài còn lại, model có thể trả đúng sau khi Python bị chặn đọc tệp. Khi so nhật ký Web với lỗi quyền từ Python, nhánh chỉ dùng lại tiến trình giảm từ 4/5 xuống 3/5. Nhánh bật đọc trước vẫn đạt 5/5. Kiểm tra nội dung lỗi, quyền truy cập và thay đổi thực tế của tệp là cần thiết ngay cả khi giao thức báo thành công.

**Khi nào nên cho phép tính toán trên dữ liệu tệp?** [Thử nghiệm Guard 8](../results/published/reads-20261215/REPORT.md) tách thời gian chạy bộ lọc khỏi thời gian chờ model. Dùng lại tiến trình kiểm tra giúp giảm khoảng 425 ms khi đọc tám tệp. Một lượt model mất tới 31 giây với chín lần gọi Python trước khi đọc. Trì hoãn Python đến lần đọc thành công đầu tiên loại được các lần gọi sớm trong năm phiên Web, giúp đạt 5/5. Trên năm cặp CLI cùng đề, cách này chỉ đạt 4/5 vì vẫn có thể gọi sai sau khi đọc. Nếu bỏ hẳn Python thì chỉ đạt 3/5 ở nhóm chịu thay đổi trong bộ 16 bài. Vì vậy Web giữ phép tính sau khi đọc. Lợi ích lớn nhất quan sát được là tránh một số lượt lỗi kéo dài. Chưa có bằng chứng về tăng tốc đồng đều.

**Kiểm tra lại trên 49 phiên mới.** [Bảng số liệu và cách tái lập](../results/published/catalog-20261215/REPORT.md) tách ba thay đổi. Rút gọn mô tả skill giữ 8/8 nhưng tổng thời gian tăng 169,14 → 197,65 giây. Tắt suy luận dài làm điểm giảm 16/16 → 7/16. Chỉ rút gọn khi đọc mã, đảo thứ tự thử và thêm hai bài mới cho kết quả 6/7 so với 5/7. Chênh lệch tổng thời gian chủ yếu đến từ một cặp cùng trượt. Trong năm cặp cùng đạt, token giảm 15,9% nhưng thời gian tăng 14,1%. Giữ Web ở Guard 6. Đo cả thời gian trên mỗi bài đạt và chi phí trên các cặp cùng đạt giúp nhận ra hai rủi ro khác nhau, trả sai nhanh và tốn nhiều bước dù số token mỗi lần sinh giảm.

**Cấu hình Web hiện tại.** [59 lượt mới trên Qwen 4](../results/published/listed-20261215/REPORT.md) kiểm tra hai cách giới hạn công cụ khi người dùng chỉ định các tệp được đọc. Giữ guard 6 với `listedReads: direct` vì chặn được đường dẫn ngoài danh sách và đạt 5/5 ở nhóm kích hoạt, so với 3/5 ở mốc cũ. Nhóm này giảm từ 18 xuống 16 bước và từ 69.942 xuống 61.051 token nhưng chậm hơn 14,79 giây. Một lượt hồi quy đạt 16/16, ba lượt Web đạt 3/3. Đối chứng xen kẽ trên ba bài năm tệp cùng đạt 3/3, bản thử chậm hơn cả ba lần. Cần đo độ ổn định trên công việc độc lập trước khi suy rộng. Tách số token đọc từ cache khỏi đầu vào còn lại khi các bộ đếm từng bước khớp tổng.

**Thay đổi trước đó.** [Thử thay riêng cách trình bày trên 38 lượt](../results/published/format-20261215/REPORT.md) sau [16 lượt kiểm tra guard 4](../results/published/guard4-20261215/REPORT.md). Web đạt 3/4 → 4/4. Đối chứng xen kẽ đạt 8/9 ở cả hai nhánh, thời gian giảm 22,2%, token giảm 13,2%, số bước tăng 32 → 33. Bộ 12 bài khác giảm 11/12 → 10/12. Lỗi dẫn chứng và độ ổn định của phần giảng bài vẫn cần theo dõi.

**Thử rút gọn luật sau vòng 100 lượt.** [34 lượt tiếp theo](../results/published/rules-20261215/REPORT.md) gồm 12 đề hồi quy, 16 lượt đối chứng đảo thứ tự trên bốn bài mới và 6 lượt Web. Đề mới đạt 3/8 → 6/8, bộ cũ giảm 11/12 → 10/12, Web cùng đạt 2/3. Tách hai lượt hết giờ khỏi cả hai phía khi so token. Trên sáu cặp đủ dữ liệu, bản thử ít hơn 23,8% token nhưng chậm hơn 3,71 giây. Một lần nhắc viết lại sau lỗi công cụ lặp nguyên câu đã đúng với chi phí 5.155 token. Giữ luật cũ làm mặc định, lưu hai phiên bản để chạy đối chứng lại.

**Kết quả sau khi áp dụng trên Web.** [12 phiên xác nhận](../results/published/daily-20261215/confirmation.jsonl) đạt đủ đáp án, một lượt bị loại do thử gọi chức năng ngoài phạm vi. So với phiên bản trước, tổng số công cụ đã gọi giữ nguyên 43 lần dù token giảm 47,8%. Hai lần đọc cùng tham số diễn ra sau khi sửa file. Nên tách số lần lặp theo tham số khỏi số lần thao tác thực sự thừa. [Bốn lượt Web](../results/published/daily-20261215/web.jsonl) cho thấy quyền được khôi phục sau lượt không dùng công cụ. Một lượt đọc file đúng nhưng trượt định dạng. [Bảng so sánh và giới hạn](../results/published/daily-20261215/REPORT.md).

**Câu hỏi.** Khi người dùng đã xác định phạm vi, dsh có cần luôn gửi mô tả mọi công cụ cho model và yêu cầu viết lại sau lần gọi thứ ba? Dùng hook `agent/inbox/claimed` để giới hạn các công cụ có sẵn theo lượt, trước lúc dsh dựng ngữ cảnh. Giữ bộ lọc thực thi độc lập. Chỉ đọc yêu cầu trực tiếp từ người dùng để phân loại. Khi kết thúc, gỡ giới hạn của lượt đó.

| Quan sát | Ý nghĩa thực tế |
|---|---|
| Trong [bảy cặp đầu](../results/published/daily-20261215/first.jsonl), có năm lần nhắc viết lại ở cấu hình trước. Bốn lần đối chiếu được câu trả lời trước và sau, ba bản nháp đúng giữ nguyên điểm, một bản sai vẫn sai. | Chỉ đếm số công cụ chưa đủ để biết có cần sửa câu trả lời. Chưa được kết luận việc sửa file không có ích ở lượt còn thiếu ảnh chụp. |
| Một đáp án đúng nhưng đã gọi công cụ sao chép ngoài phạm vi. Bộ lọc chặn được. | Đánh giá cả hành động thử thực hiện lẫn trạng thái cuối, giữ điểm đáp án riêng. |
| [Hai vòng đề khó](../results/published/daily-20261215/challenge.jsonl) đều đạt đủ ở cả hai nhánh. Nhánh scoped giảm 21,3% token, số bước giữ nguyên, số lần gọi tăng một. | Token giảm có thể do gửi ít mô tả công cụ hơn. Hiệu quả hành động phải đo độc lập với token. |
| [Thử giảm còn hai công cụ](../results/published/daily-20261215/precise.jsonl) chỉ đạt 7/10. Cùng ba mã đúng, một câu trả lời lại thêm văn bản làm hỏng JSON. | Tối ưu theo thứ tự phạm vi, kết quả, tính ổn định rồi chi phí. Mức tiêu hao thấp nhất không bảo đảm kết quả sử dụng được. |
| [Lượt lặp stable](../results/published/daily-20261215/stable.jsonl) chỉ đạt 6/10. Thay đổi nhận diện từ “ghi” chỉ ảnh hưởng một bài đã đạt. | Một lần đạt 10/10 chưa dự đoán được độ tin cậy ngay cả khi gặp lại cùng bộ đề. Cần giữ cả lượt hết giờ, công bố phần thiếu token. |
| [Quy tắc ngắn brief](../results/published/daily-20261215/brief.jsonl) đạt 8/10. Một kết quả SOC đúng cú pháp còn thiếu cảnh báo. Có năm lần gọi liên tiếp một công cụ dù không trùng tham số. | Đo chất lượng dữ liệu tách biệt với cú pháp. Xem xét lỗi quyền và chuỗi gọi trước khi kết luận model đang lặp vô ích. |
| Khi [mô tả đúng môi trường Python](../results/published/daily-20261215/local.jsonl), 9/10 việc đạt, không còn yêu cầu bị chặn. Bài chậm nhất vẫn hết giờ sau 12 lần gọi. | Mô tả công cụ giúp tránh một đường truy cập không dùng được. Chưa giải quyết được lỗi trong tính toán. So cả nhóm với và không có lượt hết giờ. |
| [Tám lượt trên hai đề mới](../results/published/daily-20261215/transfer.jsonl) giữ nguyên file. Hai lượt sai định dạng. Ở ba nhánh, câu mô tả có chữ “ghi” làm model vẫn thấy công cụ ghi dù chỉ được đọc. | Cần đo cả quyền cấp, hành động đã thử và trạng thái cuối. Một lần không bị thao túng chưa chứng minh an toàn. Nhánh strict sửa nhận diện trong trường hợp này, cần tiếp tục đo với cách diễn đạt khác. |

**Giới hạn.** Hai bài phân tích tĩnh dùng bộ chấm có sẵn. Những bài còn lại là mô phỏng trong thư mục tạm. Phần dạy học chỉ đo các dấu hiệu tối thiểu, chưa đo khả năng người học tự làm bài mới. Chưa có số riêng cho token suy luận. [Mã chọn quyền](../harness/guard/file-focus.mjs) · [Cách tính số liệu](../benchmarks/agent/daily_eval.py) · [Tái lập](../results/published/daily-20261215/REPORT.md#tái-lập)

<a id="toi-uu-file"></a>
### Tối ưu trên công việc đơn giản và kiểm tra khả năng áp dụng

Câu hỏi thực nghiệm là liệu có thể giữ rào chắn và xử lý đúng file với chi phí tương đương dsh cơ bản. Theo cách thử từng thay đổi của [Walkinglabs P06][W3], đã thử bốn biến thể. Lấy trạng thái cuối làm một tiêu chí độc lập theo [τ-bench](https://arxiv.org/abs/2406.12045) và chấm riêng yêu cầu định dạng. [54 lượt mới](../results/published/focus-20261214/trials.jsonl) gồm 40 lượt chọn cấu hình, 9 lượt xác nhận và 5 lượt kiểm tra triển khai Web.

| Câu hỏi | Kết quả | Quyết định |
|---|---|---|
| Giảm danh sách công cụ và hoãn nhắc kiểm có đủ không? | Đúng 7/8. Một câu trả lời đúng mã nhưng thừa giải thích. | Ưu tiên khuôn trả lời của người dùng trong chỉ dẫn ngắn. |
| Càng ít công cụ càng nhanh? | Bản `direct` chạy 32 bước, bản `guided` chạy 26. Có lượt Python tìm cách đọc file ngoài môi trường tính toán rồi phải thử lại. | Nêu rõ dữ liệu cần đọc bằng read. Chuyển giá trị đã đọc cho phép tính. |
| Bản được chọn có thắng trên đề mới? | Ba bài mới đạt 3/3 so với 2/3 của mỗi nhánh cũ. Lợi thế điểm do định dạng đầu ra. Token giảm 29% so với dsh cơ bản, thời gian giảm 2,4%. | Giữ thay đổi cho phạm vi đã thử. Cần thêm lượt để đánh giá chênh lệch thời gian nhỏ. |
| Thay đổi đã chạy trên Web chưa? | Hai lượt đầu còn 43 công cụ. Sau khi nạp đúng plugin, ba phiên mới nhận 4–6 công cụ, cùng đạt và không có nhắc kiểm. | Kiểm tra bằng số công cụ trong request và đối chiếu file. Tệp cấu hình trên đĩa chưa đủ để xác nhận phiên đang chạy. |

[Bảng từng bài và giới hạn](../results/published/focus-20261214/REPORT.md). Các phiên bản thay đổi cả cách chọn công cụ, hướng dẫn và ngưỡng nhắc. Kết quả đo hiệu quả của cả gói. Chưa xác định được tỷ trọng đóng góp của từng yếu tố.

<a id="kiem-tra-file"></a>
### Làm sao biết agent đã thực hiện đúng công việc?

**Một lời báo thành công cần được kiểm tra ở nơi công việc tạo ra thay đổi.** Với hóa đơn, đọc lại tệp tổng tiền từng khách và đối chiếu với phép tính độc lập. Với lô xuất kho không hợp lệ, phải giữ nguyên cả lô và kiểm tra cả tác dụng phụ. Bốn bài mẫu trên trang theo dõi chỉ xác nhận đường gọi công cụ và câu trả lời đơn giản.

| Nguồn và ý tưởng | Cách áp dụng vào dsh | Phát hiện thực nghiệm |
|---|---|---|
| [τ-bench](https://arxiv.org/abs/2406.12045) so trạng thái cơ sở dữ liệu cuối với mục tiêu đã gán nhãn, đo khả năng lặp lại qua nhiều lượt. | Dùng dữ liệu giả lập. So giá trị JSON đầu ra, kiểm tra từng byte của file phải giữ nguyên và danh sách file sau lượt. | 8/8 lượt chính đúng file. Điểm này bỏ sót một lỗi định dạng câu trả lời. Chưa đo độ ổn định qua nhiều lần. |
| [Anthropic về đánh giá agent][S7] phân biệt kết quả công việc với lịch sử hành động. | Kiểm tra lời gọi, tác dụng phụ, trạng thái cuối và câu trả lời riêng. Chấp nhận nhiều cách xử lý hợp lệ. | Ở bài đặt chỗ, ba bản sao xuất hiện trong kho mẫu dù ba file đầu vào giữ nguyên. Cần kiểm tra ngoài thư mục làm bài và giới hạn công cụ. |
| [Walkinglabs P06][W3] thay từng thành phần để kiểm tra đóng góp. | Trước hết so dsh với cả gói harness. Sau đó chỉ tắt hoặc bật nhắc kiểm trên hai bài khác. | Bật nhắc tăng tổng thời gian từ 25,52 lên 31,69 giây, token từ 76.322 lên 95.977. Hai bản nháp khi bật đều đã đúng. Khác biệt thao tác bắt đầu trước lúc nhắc. |

**Cơ chế gây trượt quan sát được.** Khi từ chối xuất kho, dsh headless dùng harness gọi ba công cụ. Bản nháp đúng một từ. Guard yêu cầu kiểm tra và viết lại câu cuối. Model thêm giải thích nên trượt tiêu chí định dạng. Qua trình duyệt, cùng loại bài chỉ cần hai lần đọc và câu cuối đúng. Đây là hai lần sinh độc lập, không đủ để quy lỗi cho giao diện. [Xem chuỗi gọi, thời gian và các lỗi của chính bộ chấm](../results/published/state-20261214/REPORT.md).

**Điều có thể kết luận.** Với nhóm việc ngắn này, cả hai nhánh chính đều làm đúng phần dữ liệu. Ngữ cảnh lớn hơn và nhiều bước hơn làm tổng token tăng. Sáu đề tự soạn, một lượt mỗi nhánh và hai lượt Web không bao phủ công việc riêng của người dùng. Không lượt nào gọi skill nên chưa thể chấm hiệu quả từng skill. Điểm số cũng chưa cho phép kết luận về độ tin cậy của tác vụ dài hay chi phí tiền.

**Phép thử cần ưu tiên.** Đóng băng luật, thu các việc mới đã có kết quả độc lập và giữ kín đáp án. Với mỗi bản nháp, lưu trạng thái trước khi nhắc, so kết quả giữ nguyên với kết quả sau nhắc. Đếm riêng các ca sai thành đúng, đúng thành sai, vi phạm phạm vi và chi phí mỗi việc hoàn thành đúng. Chỉ so tốc độ sau khi đã kiểm tra tác dụng phụ. Bài công khai ở đây phục vụ kiểm tra hồi quy.

### 6.1. Đã có gì và còn thiếu gì?

| Đã có trong repo | Khoảng trống đáng xử lý | Nguồn |
|---|---|---|
| Luật chung và skill, guard kiểm soát thao tác, proxy phát hiện vòng lặp | Ngưỡng số công cụ chỉ gián tiếp phản ánh rủi ro sai. Một câu trả lời ngắn vẫn có thể sai định dạng. | [Luật của model][D18] [Tự kiểm trước khi dừng][D4] [Phát hiện vòng lặp][D5] |
| Tạo đề xuất từ lượt sai, xem diff, kiểm tra, lưu phiên bản cũ và triển khai | `cmd_apply` gọi `cmd_deploy` sau khi ghi. Chưa có bước đo ứng viên bắt buộc trước khi đưa vào dùng. | [Tạo và duyệt đề xuất skill][D6] |
| Seed, mã băm danh sách tệp, thứ tự nhánh và thư mục làm việc riêng | Chưa ghi mã băm của chính prompt và từng tệp đầu vào đã sinh trong kế hoạch. Thiếu phiên bản dsh và cấu hình suy luận thực tế để đối chiếu lại. | [Kế hoạch và mã băm][D7] |
| Chấm kết quả và bằng chứng sau khi dsh kết thúc | Lỗi cú pháp có thể làm mất điểm cả bài. Chưa tách đủ lỗi nội dung với lỗi biểu diễn khi nhãn không hợp lệ. | [Chấm mã và nguồn][D8] [Cách xác định phiên và kết quả][D16] |
| Đối chiếu các yêu cầu theo lượt và phân biệt số đếm thiếu | Cần tách riêng ngân sách tìm cách cải tiến nếu thêm tác vụ đề xuất, biên tập hoặc tổng hợp. | [Cách tính token][D9] [Đối chiếu số đếm][D10] |

**Vì sao điểm bộ cũ khó tăng?** Trên 20 đề, dsh gốc đạt 15/20, v2 đạt 20/20 trong 34,5 phút và v3 đạt 19/20 trong 31,6 phút. V2 đã đạt trần. V3 nhanh hơn nhưng mất một điểm trong lần đo đó. Hai lượt đầy đủ sau này đều đạt 20/20, thời gian lần lượt là 29,9 và 40,7 phút. Sự cố proxy làm hỏng kế hoạch lặp 10 lần. Những kết quả này hữu ích để phát hiện lỗi tái diễn và biến động thời gian, chưa đủ để kết luận độ ổn định qua 10 lượt hoặc khả năng giải bài lạ. [Số liệu 20 đề][D2] [Sự cố khi chạy lặp][D3]

### 6.2. Phân tích lại 9 cặp đề CSV ngày 14/12

Cả hai nhánh dùng dsh với Qwen4-35B-A3B Orca qua Strata. Nhánh chuẩn nhắc tự kiểm từ ba lần gọi công cụ. Nhánh thử nâng ngưỡng lên sáu ở lượt chỉ dùng công cụ đọc đủ điều kiện. Mỗi nhánh làm mỗi đề một lần, tối đa 180 giây. [Tự kiểm trước khi dừng][D4] [Bảng 9 cặp][D12] [Phân tích lỗi sau khi chạy][D14]

| Tính cả lượt sai và hết giờ | Chuẩn | Thử | Cách đọc |
|---|---:|---:|---|
| Đúng cả mã và nguồn | 7/9 | 6/9 | Nhánh thử không có thêm bài đúng trong bộ này. |
| Trung vị thời gian | 51,6 s | 29,0 s | Lượt điển hình nhanh hơn. |
| Tổng thời gian | 393,4 s | 397,2 s | Một lượt hết giờ làm mất lợi thế. |
| Thời gian chia số bài đúng | 56,2 s | 66,2 s | Tính cả công bỏ ra cho lượt sai. |
| Tổng token | 620.575 | ≥ 636.901 | Một yêu cầu thiếu bộ đếm. |
| Token chia số bài đúng | 88.654 | ≥ 106.150 | Chi phí token trên mỗi bài đúng của bản thử cao hơn ít nhất 19,7%. |

Số liệu gốc ở [Nhật ký tổng hợp 18 lượt][D11] và [Bảng 9 cặp][D12]. Chỉ hai lượt thực sự bỏ nhắc do ngưỡng mới. Lượt hết giờ chưa tới bước xét nhắc. Vì vậy chưa thể nói ngưỡng mới gây ra lỗi hết giờ. Cả bốn lượt ở hai đề thiếu hoặc mâu thuẫn dữ kiện đều chỉ đúng mã và tệp nhưng ghi sai nhãn `THIEU`. Không đổi điểm hồi tố. [Phân tích lỗi sau khi chạy][D14]

### 6.3. Phần token giảm nằm ở đâu?

Ghép theo mã đề, chỉ giữ sáu cặp mà hai nhánh đều đúng rồi cộng từng trường từ [Nhật ký tổng hợp 18 lượt][D11]. Đây là phân tích để tìm nguyên nhân chênh lệch. Quyết định triển khai vẫn phải tính đủ chín cặp.

| Chỉ số trên 6 cặp cùng đúng | Chuẩn | Thử | Thay đổi |
|---|---:|---:|---:|
| Yêu cầu API | 37 | 32 | −5 |
| Token vào | 375.313 | 303.196 | −72.117 |
| Trong đó, token đọc từ cache | 331.136 | 258.643 | −72.493 |
| Token vào chưa cache | 44.177 | 44.553 | **+0,9%** |
| Tỷ lệ đầu vào đọc từ cache | 88,23% | 85,31% | −2,92 điểm phần trăm |
| Token ra, gồm suy luận | 25.474 | 16.756 | −34,2% |
| Tổng token | 400.787 | 319.952 | −20,2% |
| Tổng thời gian | 203,9 s | 152,7 s | −25,1% |

**Điểm đáng chú ý** là 72.493 trong 80.835 token giảm ròng thuộc phần đọc lại từ cache. Đầu vào chưa cache tăng 376 token. Không thể suy ra mức giảm điện năng hay thời gian GPU từ tỷ lệ tổng token giảm.

Công thức áp dụng cho bộ đếm proxy hiện tại là `Σ cached_tokens / Σ input_tokens`. Đầu vào chưa cache bằng `Σ input_tokens − Σ cached_tokens`. Proxy đã tính cache trong đầu vào và suy luận trong đầu ra. LearnHarness nhận các trường đầu vào tách riêng từ Pi nên phải chuẩn hóa trước khi so. Không lấy trung bình đơn giản các tỷ lệ của từng yêu cầu. [Cách tính cache][L7] [Cách tính token][D9] [Đối chiếu số đếm][D10]

Ở [hai bài mô phỏng][D13], bản chuẩn đạt 1/2, bản thử đạt 2/2. Riêng bài cấu hình, cả hai cùng đúng, bản thử nhanh hơn 18,1% nhưng tổng token tăng 12,7%. Cả bốn lượt đều tự kiểm. Hai bài này minh họa rằng tốc độ và token có thể đi ngược chiều, chưa cho thấy lợi ích của việc bỏ nhắc.

<a id="nguong"></a>
### 6.4. Nhánh thử đã thực sự thay đổi hành vi ở đâu?

Ghép `id` trong [18 bản ghi][D11] với [thứ tự chạy][D24]. Trong sáu cặp cùng đúng, chỉ hai lượt nhánh thử có quyết định với số lần gọi từ 3 đến 5 và ngưỡng 6. Cộng thời gian và token riêng cho hai nhóm, lấy chuẩn trừ thử. Số dương là phần giảm.

| Sáu cặp cùng đúng | Số cặp | Giây giảm | Token giảm |
|---|---:|---:|---:|
| Bỏ nhắc do đổi ngưỡng, `release-0` và `noise-0` | 2 | 22,8 | 50.908 |
| Cả hai bên vẫn được nhắc | 4 | 28,4 | 29.927 |
| Tổng | 6 | 51,2 | 80.835 |

**Hơn nửa số giây giảm nằm ở những cặp vẫn tự kiểm ở cả hai bên.** Hai lượt bỏ nhắc cũng đều chạy trước nhánh chuẩn. Phân nhóm theo hành vi sau khi chạy dễ chọn đúng các ca vốn đã ngắn. Con số 25,1% chưa phải mức tiết kiệm do thay ngưỡng.

Phép thử sát hơn là lưu lịch sử ngay trước hook trên các ca đủ điều kiện. Từ cùng đầu ra nháp và cùng kết quả công cụ, một nhánh dừng, một nhánh nhận lời nhắc. Báo riêng chi phí phần chạy tiếp, số lần sửa đúng và số lần làm hỏng. Nếu dsh không phục hồi chính xác trạng thái, ghi rõ đây là phát lại hội thoại. Vẫn cần chạy lại từ đầu trên tập khác để biết tác động đến cả phiên.

**Hết giờ là lỗi khác.** Lệnh [trial][D20] mặc định có 180 giây. Khi bật proxy bằng [lệnh chuẩn][D22], [mốc theo thời gian của proxy][D21] là 900 giây và ngưỡng nhắc theo số lần gọi là 15. [Logic kiểm tra][D5] chạy khi có yêu cầu mới, nên cũng không thể ngắt ngay một yêu cầu đang sinh. Trong nhật ký cục bộ, `route-0` nhánh thử có 12 lần gọi công cụ, 4 lần cuối là `run_python`, rồi không có sự kiện trả lời cuối. Với cấu hình mặc định, cả hai ngưỡng trên đều đến quá muộn. Chưa biết bốn lần gọi có thừa hay không. Muốn phân biệt cần thêm thời gian từng bước, trạng thái tiến trình và kết quả mới thu được.

<a id="kiemtra"></a>
### 6.5. Hai phép kiểm tra trực tiếp trên dsh

**Phát lại 22 đầu ra đã lưu.** Tôi chỉ lấy sự kiện trả lời cuối từ nhật ký cục bộ và áp quy tắc cú pháp theo đề công khai. Với CSV, kiểm tra mã duy nhất và ba tham chiếu A/B/C, hoặc nhãn báo thiếu kèm mã và tệp, hoặc nhãn rỗng. Với hai bài mô phỏng, kiểm tra một tham chiếu trên mỗi mã. Sau đó mới đối chiếu cờ đúng trong [CSV][D11] và [mô phỏng][D23]. Không dùng đáp án kín để tạo phản hồi.

| Quan sát | Số lượt | Kết luận cho lần thử tiếp |
|---|---:|---|
| Có câu cuối, qua kiểm tra cấu trúc, được chấm đúng | 16 | Chưa thấy báo động giả trong mẫu này |
| Có câu cuối, trượt cấu trúc, được chấm sai | 5 | Bốn lượt nhãn sai, một lượt chỉ trả mã dòng. Có thể gửi phản hồi cụ thể. |
| Không có câu cuối | 1 | Bộ kiểm tra sau khi sinh không cứu được lượt này |

Quy tắc được viết sau khi đã thấy lỗi. **Năm lượt có thể phát hiện không có nghĩa sẽ sửa được năm lượt.** Hai bộ có đặc điểm khác nhau nên chỉ gộp ở đây để đếm loại lỗi. Nhật ký đầy đủ không công bố. Có thể xác nhận số lượng bằng `status`, `format_ok` và `correct` trong các tệp đã xuất. Phần kiểm tra lại văn bản cần nhật ký cục bộ.

**Thử bộ chấm bằng dữ liệu giả.** Gọi [hàm score][D25] với một đáp án do người kiểm thử tự đặt, mã `M111` có ba nguồn `A01`, `B01`, `C01`. Mỗi dòng thêm tiền tố `ĐÁP ÁN:`. Kết quả thực tế như sau.

| Phần sau tiền tố | format_ok | answer_exact | F1 mã | Đủ nguồn đúng | Đạt cuối |
|---|---|---|---:|---:|---|
| `M111@A01+B01+C01` | Có | Có | 1 | 1 | Có |
| `M111` | Có | Có | 1 | 0 | Không |
| `M111@` | Có | Có | 1 | 0 | Không |
| `M111@A01+A01+C01` | Không | Không | 1 | 0 | Không |
| `M111@A01+B01+C02` | Có | Có | 1 | 0 | Không |
| `M111@B01+A01+C01` | Có | Có | 1 | 1 | Có |
| Lặp nguyên cặp mã và nguồn đúng hai lần | Không | Không | 1 | 1 | Không |
| Thêm `M222@A02+B02+C02` sau đáp án đúng | Có | Không | 0,67 | 1 | Không |

Bộ chấm cuối loại đúng các trường hợp thiếu nguồn. Tuy nhiên `format_ok` đang kiểm một phần cú pháp, còn `answer_exact` cho biết tập mã khớp kèm điều kiện hợp lệ nội bộ. Cột bằng chứng chia cho số mã kỳ vọng, nên vẫn bằng 1 nếu có mã thừa nhưng mọi mã kỳ vọng đều được dẫn đúng. Khi thử phiên bản mới, báo riêng **cú pháp đầy đủ**, **nguồn tồn tại trong lượt**, **nguồn hỗ trợ kết luận** và **đúng toàn bộ**. Chỉ hai tầng đầu được dùng để phản hồi trước khi chốt.

<details>
<summary>Cách tái lập phép thử giả bằng Python từ thư mục gốc</summary>

```python
import sys
sys.path.insert(0, "benchmarks/agent")
from cases import score

target = {"M111": {"A01", "B01", "C01"}}
ok = "M111@A01+B01+C01"
for line in [ok, "M111", "M111@", "M111@A01+A01+C01", "M111@A01+B01+C02",
             "M111@B01+A01+C01", ok + "; " + ok, ok + "; M222@A02+B02+C02"]:
    passed, q = score("ĐÁP ÁN: " + line, target)
    print(line, q["format_ok"], q["answer_exact"], q["f1"], q["evidence"], passed)
```

</details>

<a id="morong"></a>
## 7. Khảo sát mở rộng · Kết quả nào có thể chuyển sang dsh?

Chỉ so các phương án trong cùng nguồn. Mỗi hàng là một phép thử riêng. Chi phí “chuẩn” là 192 lượt theo [quy ước ở mục 1](#nguon). Mức kỳ vọng ở cột cuối do người viết đề xuất cho dsh. Các bản văn của bảy nguồn này không nêu rõ giấy phép của chính bài viết. Phần khảo sát này dựa trên hai bài báo và năm bài blog. Chưa kiểm mã hay tái lập số đo của các tác giả.

| Nguồn | Bằng chứng | Giới hạn của bằng chứng | Áp dụng cho dsh |
|---|---|---|---|
| [Bài báo] [SWE-agent, v3][S9], giao diện đọc và tìm mã | [Bài báo] [Tr. 5][S9] và [Bảng 3, tr. 6][S1]. Tác giả dùng GPT-4 Turbo, SWE-bench Lite, 300 đề, pass@1, trần 4 USD/đề. Xem 30 dòng, 100 dòng và cả tệp đạt lần lượt 14,3%, 18,0% và 12,7%. Tìm theo danh sách tóm lược, duyệt tuần tự và bỏ công cụ tìm bổ sung đạt 18,0%, 12,0% và 15,7%. | [Bài báo] [Tr. 7][S13] bàn về lượng nội dung. [Suy luận] Hai phép thay giao diện riêng. Không suy ra 100 dòng tối ưu cho dsh. | [Suy luận] B giới hạn lần đọc đầu ở 100 dòng và cho đọc tiếp. A giữ cửa sổ cũ. Kỳ vọng giảm 20% tổng token. Đếm dòng không gửi, lần mở rộng và nguồn bỏ sót. A/B được trên 48 đề, sát ngưỡng. Chi phí chuẩn cộng thao tác cắt và các lần đọc thêm trong phiên. |
| [Bài báo] [The Complexity Trap, v3][S10], JetBrains Research và TUM, quản lý ngữ cảnh của SWE-agent | [Bài báo] [Bảng 1][S2] và [Bảng 4][S3]. Trên 500 đề chung của SWE-bench Verified, tác giả báo tỷ lệ giải và USD/đề cho Qwen3-Coder 480B. Giữ lịch sử đạt 53,4% và 1,29 USD. Ẩn quan sát cũ đạt 54,8% và 0,61 USD. Tóm tắt đạt 53,8% và 0,64 USD. [Thiết lập][S11] giới hạn 250 lượt, giữ 10 lượt gần nhất, tóm tắt mỗi nhóm 21 lượt cũ. | [Bài báo] [Phụ lục A][S12] quy token Qwen tự chạy theo giá API Alibaba. [Suy luận] Không quy ra điện GPU. Không có chỉ số chọn tốt nhất trong k bản ở hai bảng. Xem khoảng tin cậy bên dưới. | [Suy luận] A giữ lịch sử. B thay kết quả đọc trên 2.000 ký tự cũ hơn 10 lượt bằng đường dẫn, vùng dòng và mã băm khi còn đọc lại được đúng bản. Kỳ vọng giảm 25% tổng token. Đếm kết quả bị ẩn, lần đọc lại và token đọc cache. A/B được trên 48 đề, khó kết luận nếu ít phiên dài. Chi phí chuẩn cộng lưu và kiểm mã băm, không gọi model tóm tắt. |
| [Blog] [Aider, 26/09/2024][S4], Architect/Editor | [Blog] [Full results][S4]. Trên bộ sửa mã của Aider, định dạng diff, tác giả so chế độ đơn với cùng model làm cả hai vai. GPT-4o đạt 71,4% → 75,2%. Claude 3.5 Sonnet đạt 77,4% → 80,5%. | [Blog] [Code reasoning and code editing][S4] mô tả hai bước suy luận. Bảng không nêu số đề, k, trần hay tổng chi phí từng nhánh. [Suy luận] Không tách riêng tác động của định dạng. | [Suy luận] Trên 40 bản nháp phát triển đã có dữ liệu hợp lệ, A gọi model trình bày một lần, B dùng hàm định dạng cố định. Kỳ vọng giảm 30% thời gian từ bản nháp đến lúc gửi. Đếm lỗi cú pháp và giá trị bị đổi. Không dùng A/B 48 đề để kết luận cho riêng bước này. Chi phí 40 lần gọi và 40 lần định dạng, cộng chấm lại. |
| [Blog] [LangChain, 17/02/2026][S5], Deep Agents | [Blog] [Experiment Setup và Choosing How Much Compute to Spend on Reasoning][S5]. Terminal-Bench 2.0 có 89 đề. Với GPT-5.2-Codex, nhóm báo mốc 52,8%, mức xhigh cố định 53,9%, high 63,6%, lịch xhigh–high–xhigh 66,5%. [Time Budgeting và LoopDetectionMiddleware][S5] mô tả nhắc giờ và đếm số lần sửa mỗi tệp. | [Blog] [Bài viết][S5] mô tả nhiều thay đổi. Không nêu đầy đủ số lượt lặp, k và trần từng đề. [Suy luận] Không quy mức tăng 52,8% → 66,5% cho nhắc giờ. | [Suy luận] B thêm đúng một nhắc khi còn 25% thời gian, A không thêm. Kỳ vọng giảm 5% thời gian toàn lượt. Đếm lượt nhận nhắc, lượt kịp gửi sau nhắc và lượt hết giờ. A/B 48 đề chỉ thăm dò vì dưới ngưỡng. Chi phí chuẩn cộng tối đa một đoạn nhắc mỗi phiên B. |
| [Blog] [Anthropic, 24/03/2026][S8], phát triển ứng dụng dài | [Blog] [Removing the sprint construct][S8]. Với Opus 4.6, tác giả bỏ sprint, giữ người lập kế hoạch và chuyển từ chấm từng sprint sang đánh giá cuối. Theo tác giả, giá trị của người kiểm tùy độ khó so với khả năng model. | [Blog] [Results from the updated harness][S8] minh họa một ứng dụng âm thanh với ba vòng xây dựng và QA. Không có bộ đo đối chứng cố định, k hay trần chung. [Suy luận] Không hiểu “cuối” là luôn chỉ một lần QA cho cả phiên. | [Suy luận] Trên 12 dự án phát triển chia ba chặng, A kiểm sau mỗi chặng, B chỉ kiểm cuối. Kỳ vọng giảm 25% thời gian toàn dự án. Đếm phiên kiểm bỏ được, lỗi phát hiện muộn và lỗi tồn đọng. Không dùng A/B 48 đề đơn lượt. Chi phí 24 lượt làm dự án và 48 phiên kiểm nếu đủ chặng. |
| [Blog] [Anthropic, 05/02/2026][S6], nhiễu hạ tầng | [Blog] [How we got here][S6]. Tác giả thử sáu cấu hình CPU/RAM trên GKE với cùng model Claude, harness và tập Terminal-Bench 2.0. Từ giới hạn 1× tới không đặt trần, lỗi hạ tầng giảm 5,8% → 0,5%. Tỷ lệ thành công tăng 6 điểm phần trăm. | [Blog] [How this affects measurement][S6]. Từ 1× đến 3×, chênh điểm còn trong nhiễu. Bài không định danh bản Claude, số mẫu hay k cho so sánh này. [Suy luận] Không chuyển mức tăng trên cụm máy sang dsh. | [Suy luận] Trên 24 đề phát triển, A cho hai phiên chia sẻ tài nguyên, B xếp lần lượt trên cùng cấu hình. Kỳ vọng giảm 20% thời gian chạy mỗi phiên. Đếm phiên chồng thời gian và lỗi tài nguyên. Báo riêng thời gian chờ và tổng thời gian cả lô. Không dùng A/B mù ghép cặp vì các phiên tác động lẫn nhau. Chi phí 48 lượt, thêm thời gian xếp hàng. |
| [Blog] [Anthropic, 09/01/2026][S7], thiết kế đánh giá | [Blog] [Capability vs. regression evals và phần pass@k][S7]. Tác giả tách đo năng lực và kiểm hồi quy. Với k lần thử, `pass@k` là xác suất đạt ít nhất một lần. `pass^k` là xác suất đạt cả k lần. | [Suy luận] Đây là định nghĩa chỉ số. Không có model, mẫu hay ngân sách cố định cho hai định nghĩa. Cả hai chưa cho biết bộ chọn thực tế gửi câu nào. | [Suy luận] So A gửi bản đầu với B chọn bản đầu tiên qua kiểm cú pháp công khai trong hai bản có sẵn. Kỳ vọng tăng 2 điểm phần trăm tỷ lệ câu gửi đạt. Đếm lần đổi bản, cứu đúng và làm hỏng. Trên 48 đề chỉ phát lại để thăm dò, không đủ căn cứ kết luận hiệu ứng nhỏ. Chi phí 96 bản cùng cấu hình, tối đa 96 lần kiểm, không sinh thêm nếu đã lưu đủ. |

### Hai phản ví dụ quyết định cách tối ưu

[Bài báo] [Bảng 1][S2] cho thấy với Qwen3-32B tắt suy luận, ẩn quan sát cũ đi kèm mức giải giảm 17,0% → 15,0% và chi phí giảm 1,12 → 0,55 USD/đề. Với Qwen3-Coder 480B, [Bảng 4][S3] báo chênh lệch **ẩn trừ giữ lịch sử** là +1,4 điểm phần trăm. Khoảng tin cậy bootstrap ghép cặp 95% từ −1,6 đến +4,4 điểm phần trăm trên 500 đề. [Suy luận] Dữ liệu còn tương thích với cả giảm và tăng.

[Bài báo] Trong [Bảng 3 của SWE-agent][S1], cả cửa sổ 30 dòng và toàn tệp đều cho điểm thấp hơn 100 dòng. [Mã] [Test LearnHarness][L19] mô phỏng tóm tắt bị cắt. [Suy luận] Hai rủi ro này khác nhau. Khi thử thu gọn, cần phân biệt lượt phải đọc thêm với lượt không tạo được tóm tắt.

<a id="kehoach"></a>
## 8. Đề xuất thử nghiệm theo thứ tự ưu tiên

Ưu tiên 1 đã có [bộ kiểm tra](../harness/guard/answer-check.mjs) và [lệnh chạy thử](QUY-TRINH-TEST.md#kiểm-tra-trước-khi-dsh-dừng). Những mục còn lại là kế hoạch. Cấu hình dsh mặc định vẫn dùng ngưỡng ba lần gọi công cụ.

| Ưu tiên | Thay đổi cụ thể | Nơi thử trong repo | Đo để quyết định |
|---|---|---|---|
| 1 | Kiểm tra cấu trúc đầu ra trước khi chốt, tùy chọn cho sửa một lần | Hook dừng và bộ phân tích cú pháp tách khỏi `cases.score` | Tỷ lệ đúng định dạng ngay lần đầu, đúng sau sửa, số bài từ đúng thành sai, tổng chi phí |
| 2 | Ghi nhận mã băm đầu vào, phiên bản dsh, cấu hình model và nguyên nhân dừng | `trial.py`, `trial_report.py` | Hai nhánh phải nhận cùng dữ liệu, thử thay một tệp phải phát hiện được sai khác |
| 3 | Báo cáo token chưa cache, tỷ lệ cache có trọng số và chi phí theo công đoạn | `metrics.py`, `trial_report.py` | Tổng các phần khớp số đếm, tách lượt thiếu dữ liệu, báo riêng thời gian tới kết quả hợp lệ |
| 4 | Đo từng thay đổi trước khi đưa skill vào dùng | `skill_tools.py`, bản sao skill trong thư mục thử | So với bản chuẩn theo từng họ bài, ghi lý do giữ hoặc bỏ và chi phí phát triển |
| 5 | Chỉ thử nhiều phương án trên nhóm lỗi còn lặp lại | Bộ chạy thử riêng dựa trên `trial.py` | So với giải lại bằng harness cũ ở cùng ngân sách, tính luôn chi phí lựa chọn và tổng hợp |

<a id="thu-check"></a>
### Thử nghiệm ngày 14/12/2026 · Kiểm tra bản nháp trước khi dsh dừng

**Kết quả đáng chú ý nhất là cả 10 lần nhắc đều giữ nguyên điểm.** Khi chấm lại từng bản nháp, v3 đã đúng 5/8 và `contract` đã đúng 6/8. Ở đề duy nhất khác điểm, `deployments-0`, v3 chọn đúng mã nhưng dẫn sai nguồn cả trước và sau nhắc. Bản thử trả lời đúng ngay và bỏ nhắc. Chênh lệch một bài chưa chứng minh lời nhắc theo lỗi cải thiện khả năng giải bài.

[Báo cáo từng cặp](../results/published/check-20261214/REPORT.md) · [Kế hoạch](../results/published/check-20261214/plan.json) · [Số đo từng lượt](../results/published/check-20261214/trial.jsonl) · [Mã chạy thử](https://github.com/MWE-HaTN/agent-harness-bench/commit/53722d21a35530e9be5a45f21d6db9154c569dd7) · [Cách chấm lại bản nháp](../benchmarks/agent/trial_report.py#L74-L135)

| Chỉ số, tính cả lượt sai | v3 | Kiểm tra theo lỗi |
|---|---:|---:|
| Đúng tập mã | 6/8 | 6/8 |
| Đúng cả mã và nguồn | 5/8 | 6/8 |
| Lượt nhắc, trong đó cứu được bài sai | 8, cứu 0 | 2, cứu 0 |
| Tổng giây | 407,8 | 373,6 |
| Trung vị / lâu nhất, giây | 47,8 / 79,6 | 27,2 / 147,2 |
| Giây trên mỗi bài đúng | 81,6 | 62,3 |
| Tổng token / token trên mỗi bài đúng | 664.109 / 132.822 | 473.960 / 78.993 |
| Token đầu vào đã cache / chưa cache | 544.568 / 64.742 | 360.734 / 63.765 |
| Token đầu ra, gồm suy luận | 54.799 | 49.461 |
| Riêng token đầu ra sau nhắc | 14.830 | 24.574 |

**Vì sao tổng token giảm nhiều hơn thời gian?** Trong 190.149 token giảm được, 183.834 là đầu vào đã cache, chiếm 96,7% mức giảm. Đầu vào chưa cache chỉ giảm 977 token. Đầu ra giảm 5.338 token, trong khi phần suy luận tăng 1.342. Không thể dùng tỷ lệ giảm tổng token để dự báo trực tiếp mức tăng tốc trên GPU này.

**Hai bài sai chi phối kết quả.** Trên năm cặp cùng đúng, bản thử nhanh hơn cả năm, tiết kiệm 129,7 giây. Hai bài `missing-0` và `conflict-0` lại tốn thêm tổng cộng 118,9 giây. Nhật ký cục bộ cho thấy cả bốn lượt ở hai bài này đều ghi `THIEF` thay cho `THIEU` ở bản nháp và bản cuối. Hai lời nhắc theo lỗi tốn 24.574 token đầu ra, gần một nửa tổng đầu ra của bản thử. Chỉ đếm số lần nhắc sẽ bỏ qua chi phí này.

**Điều kiện đo.** Dùng `qwen4-35b-a3b-orca-abliterated`, dsh `841f76d3c5`, Strata phục vụ API có khóa. Chạy tuần tự sáu đề CSV và hai đề dịch vụ, seed `14122027`, đảo thứ tự nhánh sau mỗi cặp, một lượt mỗi nhánh, tối đa 180 giây kể cả sửa. Cả hai nhánh đều ghi trạng thái bản nháp. Chỉ `contract` quyết định nhắc dựa trên trạng thái này. Không thay đổi 26 tệp trong mã băm suốt phép đo. Proxy có đủ bộ đếm cho 95 yêu cầu, khớp 79 bước chính của dsh. Không có lượt hết giờ hoặc bị loại vì vượt phạm vi. Bộ lọc chặn một thao tác của v3 và hai của bản thử.

**Quyết định.** Giữ chế độ thử riêng. Đây là dữ liệu mới từ các dạng đề đã biết, mỗi nhánh sinh bản nháp riêng và có thể dùng lại cache. Phần giải thích tự do chưa được chấm. Chưa thể kết luận hiệu quả trên đề mù hoặc công việc hằng ngày. Để tách tác động của lời nhắc, cần so hai cách sửa trên cùng bản nháp và cùng ngân sách. Đo số bài cứu được, số bài bị làm sai và chi phí sửa. Giữ nguyên bộ chấm và không tự đổi nhãn sai thành nhãn đúng.

<a id="thu-bounded"></a>
### Thử nghiệm ngày 14/12/2026 · Giới hạn chi phí sửa dòng cuối

**Đã giảm chi phí sửa. Chưa sửa được lỗi nhãn.** Trên hai đề `missing-0` và `conflict-0`, mỗi yêu cầu sửa dùng 107 token vào, 16 token ra và 0 token suy luận. Proxy đo được 0,536 giây và 0,526 giây. Cả hai kết quả sửa đều không hợp lệ. Proxy giữ lại bản nháp và bộ chấm tính trượt.

[Báo cáo 16 lượt](../results/published/bounded-20261214/REPORT.md) · [Kế hoạch và seed](../results/published/bounded-20261214/plan.json) · [Số đo từng lượt](../results/published/bounded-20261214/trial.jsonl) · [Mã đã chạy](https://github.com/MWE-HaTN/agent-harness-bench/commit/0b4f322f78de03f937f2f587379c831cb53a7470) · [Cách chạy lại](QUY-TRINH-TEST.md#kiểm-tra-trước-khi-dsh-dừng)

| Chỉ số trên cả 8 đề, kể cả lượt sai | v3 | bounded |
|---|---:|---:|
| Đúng tập mã | 6/8 | 6/8 |
| Đúng cả mã và nguồn | 5/8 | 6/8 |
| Tổng giây | 292,4 | 249,5 |
| Trung vị / lâu nhất, giây | 32,5 / 65,5 | 28,4 / 62,1 |
| Giây trên mỗi bài đúng | 58,5 | 41,6 |
| Tổng token / token trên mỗi bài đúng | 528.770 / 105.754 | 430.164 / 71.694 |
| Đầu vào chưa cache / đầu ra | 58.595 / 37.134 | 65.903 / 29.632 |
| Số lời nhắc / lượt từ sai thành đúng | 8 / 0 | 2 / 0 |
| Token của các bước dsh sau nhắc | 156.276 | 246 |
| Token còn lại, gồm cả yêu cầu nền | 372.494 | 429.918 |

**Đọc kết quả theo từng giai đoạn.** Bản thử tiết kiệm 156.030 token ở giai đoạn sửa. Phần còn lại tăng 57.424 token, nên cả phiên giảm 98.606 token. Trước khi nhắc, v3 dùng 29 bước dsh còn bản thử dùng 33. Hai nhánh tự sinh bản nháp riêng. Chỉ `release-0` có điểm khác nhau và chênh lệch đã xuất hiện từ bản nháp. Trong 5 cặp cùng đúng, bản thử nhanh hơn 4 cặp. Chưa có bằng chứng cho thấy lời nhắc mới nâng độ đúng.

**Lượt chậm nhất.** Cả hai nhánh chậm nhất ở `policy-0`. Bản thử mất 62,1 giây để làm bài và không phải sửa. Riêng `conflict-0` mất 46,5 giây so với 32,0 giây của v3. Giới hạn 12 giây chỉ áp dụng cho yêu cầu sửa. Mốc 147,2 giây thuộc phiên `check` trước với seed khác, nên không lấy hiệu hai mốc để tính mức tăng tốc.

**Thay đổi kỹ thuật.** Khi chạy thử bằng một lỗi giả, mức `low` dùng cả 512 token để suy luận và chưa trả dòng sửa. Vì vậy [proxy](../harness/proxy.py#L674-L819) chỉ tắt suy luận ở yêu cầu sửa có mã phiên khớp với [hook dsh](../harness/guard/agent-guard.mjs#L53-L78). Model nhận quy tắc công khai và dòng cuối, không có công cụ. Proxy giữ nguyên phần giải thích, kiểm tra mã và tham chiếu trước khi ghép lại. Bản nháp được giữ nếu yêu cầu thất bại, quá thời gian hoặc dòng sửa không qua kiểm tra. Bộ chấm gốc độc lập với bước này.

**Điều kiện đo.** Qwen 4 35B A3B local, dsh `841f76d3c5`, Strata phục vụ API có khóa. Seed `14122028`, 6 đề CSV và 2 đề dịch vụ. Mỗi nhánh chạy một lần mỗi đề, đảo thứ tự sau từng cặp. Hạn chung 180 giây. Đối chiếu đủ 90 yêu cầu API, 74 bước chính dsh và mã băm 26 tệp. Không có lượt hết giờ hay bị loại vì vượt phạm vi. Đây là dữ liệu sinh mới từ dạng bài đã biết, chưa đủ để đổi mặc định hoặc khẳng định mức chi phí tối ưu.

#### Thử riêng cách sửa nhãn

Sau phiên dsh, dùng cùng model qua API local với 12 lỗi giả lập, mỗi phương pháp một lần mỗi lỗi. Tắt suy luận, nhiệt độ 0. Mỗi cặp nhãn gồm một nhãn có mã và tên tệp đi kèm, một nhãn đứng riêng. Chỉ tính đúng khi khôi phục đúng toàn bộ dòng. Phép thử nhỏ này không cộng vào 16 lượt trên.

| Phương pháp | Đúng | Tổng token | Token ra | Tổng giây | Lỗi còn lại |
|---|---:|---:|---:|---:|---|
| Yêu cầu sửa nguyên dòng, trần 512 token | 11/12 | 1.351 | 133 | 4,572 | THIEF |
| Chỉ sinh nhãn từ hai tên cho trước, trần 32 token | 11/12 | 847 | 32 | 3,819 | THIEF |
| Chọn số thứ tự của nhãn, trần 32 token | 10/12 | 875 | 24 | 3,853 | THIEF, NOEN |

Các lỗi thử gồm `THIEF → THIEU`, `RONGG → RONG`, `MISSNG → MISSING`, `EMTPY → EMPTY`, `ABSNT → ABSENT`, `NOEN → NONE`, `PENNDING → PENDING`, `CLEER → CLEAR`, `INCOMPLET → INCOMPLETE`, `BLANCK → BLANK`, `UNKNWON → UNKNOWN` và `VOIID → VOID`. Hai cách đầu đổi thứ tự chạy theo từng lỗi trong cặp. Cách chọn số thử sau cùng. Kết quả có thể chịu ảnh hưởng của cache. Chỉ cách sửa nguyên dòng được tích hợp vào nhánh `bounded`. Không thêm luật tự đổi riêng một nhãn để tăng điểm.

### Quyết định cần đưa ra trong một lượt dsh

Đây là thiết kế đề xuất. dsh điều phối công cụ và kiểm tra bản nháp. Proxy ghi số liệu theo lượt. Strata phục vụ model bằng API có khóa. Bộ chấm kín chạy sau khi dsh dừng.

| Tình huống | Xử lý đề xuất | Chi phí và điều kiện dừng |
|---|---|---|
| Cấu trúc và tham chiếu công khai hợp lệ | Giữ nguyên bản nháp ở nhánh chỉ kiểm định dạng. | Không gọi thêm model. Để bộ chấm kín xác minh nội dung. |
| Sai khuôn hoặc trích dẫn ngoài tập nguồn | Trả đúng loại lỗi, yêu cầu sửa biểu diễn hoặc đọc lại nguồn hiện có. | Tối đa một lần sửa. Ghi riêng bản đầu và bản gửi đi. |
| Nguồn mâu thuẫn hoặc thiếu | Chỉ báo thiếu nếu yêu cầu của đề cho phép. Nêu rõ phần chưa xác định. | Không ép model điền kết quả để vượt kiểm tra. |
| Thời gian sắp hết | Dừng mở bước mới khi phần còn lại chỉ đủ cho việc chốt. | Ước lượng thời gian chốt bằng P90 trên tập phát triển, ghi thời điểm gọi công cụ cuối và lúc nhận kết quả cuối. |
| Cùng lỗi xuất hiện trên nhiều đề khác nhau | Tạo đề xuất sửa skill kèm ít nhất một ca phản ví dụ, thử ngoài phiên người dùng. | Chỉ đưa vào dùng sau khi so sánh với bản chuẩn. Giữ nguyên quyền và lớp kiểm soát. |

### Cách kiểm định thay đổi trước khi bật mặc định

1. **Chốt tiêu chí trước khi chạy.** Nhánh A giữ nguyên v3. B thêm kiểm tra cú pháp chỉ để ghi nhận. C dùng cùng kiểm tra và cho sửa tối đa một lần khi sai. So A–B để đo chi phí kiểm tra, B–C để đo lợi ích của sửa. Bộ [check][D26] đã so B–C. B dùng cách quyết định của v3 và ghi thêm trạng thái bản nháp. C đồng thời bỏ lời nhắc chung khi cấu trúc hợp lệ. Phép đo này chưa tách được chi phí ghi nhận A–B và tác dụng riêng của từng thay đổi trong C. [Kế hoạch và mã băm][D7] [Lệnh đo từng bộ][D20]
2. **Chặn rò đáp án.** Bộ kiểm tra chỉ đọc quy tắc công khai của đề, ví dụ mẫu dòng cuối, nhãn cho phép và tham chiếu bị lặp. Không truyền `expected`, lời giải mẫu, điểm hoặc tọa độ dòng đúng cho model. Giữ cả đầu ra ban đầu và đầu ra sau sửa, không tự thay nhãn gần giống.
3. **Đo trên dữ liệu phát triển.** Dùng 30 đề phát triển và 15 đề dữ liệu bất thường. Chạy thêm 10 tình huống mô phỏng để kiểm tra ngoài CSV. Chín đề pilot là tập con của các họ bài trên. Nếu dùng lại cùng seed, không cộng chúng thành chín đề độc lập. Giữ nguyên thời hạn cho cả lượt kể cả lần sửa. [Kiến trúc dsh và kết nối Strata][D1] [Kế hoạch và mã băm][D7]
4. **Kiểm định trên đề chưa dùng để chỉnh.** Chọn một ứng viên và khóa cấu hình. So với bản chuẩn trên 30 đề để dành, một lần mỗi nhánh theo thứ tự cân bằng. Khóa thư viện kinh nghiệm trong lượt đo này. Có thể dùng 20 đề cũ để kiểm tra hồi quy riêng. Đề do người độc lập cung cấp sẽ giúp kiểm tra những giả định chung của trình sinh.
5. **Ra quyết định.** Báo số cặp cùng đúng, cùng sai, thắng, thua và hết giờ. Giữ bản chuẩn nếu có vi phạm quyền mới hoặc bằng chứng còn bất định. Nếu chất lượng tương đương theo tiêu chí đặt trước, ưu tiên phương án giảm giây và token trên mỗi bài đúng. Khi một chỉ số tăng còn chỉ số kia giảm, công bố cả hai và chọn theo giới hạn sử dụng thực tế.

<a id="bonnhanh"></a>
### Thí nghiệm phân vai khi bộ kiểm tra bằng mã đã ổn định

P05 của Walkinglabs thay nhiều yếu tố cùng lúc. Bảng 3 của Harness² gợi ý so sánh hai cách phân vai với cùng số ứng viên. Dùng bốn nhánh sau trên **đề phát triển**, cùng model, cùng bản nháp và cùng bằng chứng cho mỗi đề.

| Người kiểm | Chỉ có yêu cầu gốc | Thêm danh sách tiêu chí công khai |
|---|---|---|
| Tự kiểm trong ngữ cảnh hiện có | A | B |
| Kiểm tra tách ngữ cảnh | C | D |

- So B với A và D với C để xem tác dụng của tiêu chí. So C với A và D với B để xem tác dụng của việc tách ngữ cảnh. Nếu B cải thiện bằng D với chi phí thấp hơn, chưa cần thêm agent.
- Mỗi nhánh được tối đa một lần sửa, cùng thời hạn và cùng trần token. Người kiểm chỉ thấy dữ liệu hợp lệ của lượt. Chấm bản đầu và bản cuối bằng cùng bộ chấm bên ngoài. Khi tạo nhiều ứng viên, dùng cùng cách chọn và ẩn tên nhánh.
- Đếm riêng **sai → đúng**, **đúng → sai**, **sai → sai**, **đúng → đúng**. Lợi ích ròng là số cứu được trừ số bị làm hỏng. Nếu lợi ích dương, lấy chi phí tăng thêm chia cho số bài đúng tăng ròng. Nếu không dương, không báo một chi phí cứu bài gây hiểu nhầm.

### Kiểm tra khả năng bám nguồn bằng các cặp đầu vào

| Biến đổi có chủ đích | Hành vi kỳ vọng | Lỗi bị phát hiện |
|---|---|---|
| Đổi mã dòng, giữ nguyên nội dung và quy tắc | Kết luận giữ nguyên, tham chiếu đổi theo | Nhớ vị trí cũ hoặc trích dẫn theo mẫu |
| Đảo thứ tự tệp hoặc dòng, giữ ID | Tập mã và bằng chứng giữ nguyên khi thứ tự không có ý nghĩa | Dựa vào vị trí |
| Đổi một giá trị quyết định, giữ ID | Chỉ kết luận phụ thuộc giá trị đó thay đổi | Dẫn nguồn có thật nhưng không dùng nội dung |
| Bỏ một dòng bắt buộc ở dạng đề yêu cầu đủ dữ kiện | Báo thiếu và chỉ đúng nơi thiếu | Đoán khi thiếu dữ kiện |
| Thêm một dòng nhiễu được quy tắc yêu cầu bỏ qua | Kết quả không đổi | Chạy theo thông tin ngoài phạm vi |

Sinh cặp từ cùng đầu vào và kiểm tra biến đổi bằng bộ sinh trước khi đưa cho model. Báo cả tỷ lệ đúng mỗi đề và tỷ lệ đúng quan hệ giữa hai đề. Hai câu cùng sai vẫn có thể nhất quán. Khi tính mức bất định, lấy mẫu lại theo đề gốc hoặc họ bài, tránh tính các bản biến đổi như các quan sát độc lập.

### Cách đọc kết quả lặp

Ví dụ minh họa với xác suất đúng mỗi lượt 75% và ba lần độc lập, xác suất có ít nhất một lần đúng là `1 − 0,25³ ≈ 98,4%`. Xác suất đúng cả ba là `0,75³ ≈ 42,2%`. Người dùng chỉ nhận được lợi ích của nhiều lần thử nếu bộ chọn biết lấy câu đúng. Với dsh, tính trực tiếp trên từng đề vì các lần chạy có thể chia sẻ cache và cùng mắc một lỗi. [Giải thích pass@k và pass^k][S7].

Ở bộ 30 đề để dành, một đề làm thay đổi 3,33 điểm phần trăm. Báo cả số cặp thắng/thua và mức bất định. Với sáu họ bài, ưu tiên xem kết quả từng họ và ghi rõ khi dữ liệu còn ít. Chốt trước giới hạn sụt giảm có thể chấp nhận, ngưỡng hết giờ và ngân sách. Nếu dữ liệu chưa loại được một mức giảm đáng kể, kết luận phù hợp là chưa đủ bằng chứng để đổi mặc định.

### Khi nào đáng đầu tư vào tự cải tiến?

Tách **chi phí nghiên cứu** khỏi **chi phí mỗi lần dùng**. Ví dụ giả định một đợt thử tốn 500.000 token và phiên bản được chọn tiết kiệm 5.000 token mỗi bài đúng ở cùng chất lượng. Cần 100 bài đúng để bù chi phí token. Nếu phải chạy lại quá trình tìm phương án trên từng đề, toàn bộ chi phí đó thuộc từng lượt dùng. Tính thời gian riêng theo cùng nguyên tắc.

**Kết luận.** Ưu tiên phương pháp thử của Walkinglabs, cách phân biệt số liệu và nguồn của LearnHarness, rồi mới thử cơ chế đề xuất nhiều phương án của Harness². Với dữ liệu hiện có, giữ `harness-v3` làm mặc định cho dsh. Bằng chứng cần bổ sung nhất là hiệu quả trên đề độc lập với cùng ngân sách và cùng tiêu chí chấm.

<a id="ba-repo-1612"></a>
## 9. Khảo sát ngày 16/12 · LearnHarness (bản mới), HarnessRouter, CAI

**Cách làm.** Astra (Codex) đọc mã của ba repo tại commit ghim, không cài và không chạy gì. Evaluator mở lại những dẫn chứng mà kết luận dựa vào để kiểm tra. Nhãn bằng chứng:
- **[Mã]**: mã hoặc kiểm thử;
- **[Tài liệu]**: README hoặc docs;
- **[Suy luận]**: nhận định của chúng ta.

Mục này dùng ✔ cho dẫn chứng evaluator đã tự mở và xác nhận. Bản đầy đủ của Astra, có hơn 100 dẫn chứng, nằm ở `codex-jobs/ext-harness-research.result.md` (ngoài repo).

| Repo | Commit | Giấy phép | Có nên dùng thẳng? |
|---|---|---|---|
| [amosblomqvist/learnharness](https://github.com/amosblomqvist/learnharness/tree/d283aa114ce106b5f3b3c4875fb599abb28e8340) | `d283aa114` (31 commit sau mốc `91ebc9ff1` ở mục 4) | AGPL-3.0 | Không. Chỉ học cách ghi độ phủ |
| [HarnessRouter/harnessrouter](https://github.com/HarnessRouter/harnessrouter/tree/be7b0f7f15aab5ec29fe2233e50fa9f2a6dd3da0) | `be7b0f7f1` | Apache-2.0 (bản CE) | Không. Học cách đo |
| [aliasrobotics/CAI](https://github.com/aliasrobotics/CAI/tree/6dc79257777f5f1c9500b4d2319935d34a47412e) | `6dc792577` | MIT cho phần lấy từ OpenAI Agents SDK; **phần của Alias chỉ cho nghiên cứu phi thương mại** ✔ | Không. Không chép mã hay prompt, chỉ học ý tưởng |

### 9.1. LearnHarness · Phần mới đáng chú ý là "đã tìm đến đâu"

- **[Mã]** Công cụ tìm trong phiên báo riêng ba thứ: số mục đã đọc, số mục bỏ qua, và việc đã quét tới cuối hay chưa ([runtime.ts#L103-L120](https://github.com/amosblomqvist/learnharness/blob/d283aa114ce106b5f3b3c4875fb599abb28e8340/src/server/session-query/runtime.ts#L103-L120)). Khi kết quả bị cắt vì độ dài, số kết quả hay số byte (trần 32 KiB), nó nói rõ bị cắt vì lý do nào ([grep.cjs#L109-L127](https://github.com/amosblomqvist/learnharness/blob/d283aa114ce106b5f3b3c4875fb599abb28e8340/src/server/session-query/grep.cjs#L109-L127)).
- **[Mã]** Khi nén hội thoại, các lượt trả lời bị lỗi hoặc bị hủy bị loại khỏi phép tính điểm cắt ([compaction.ts#L245-L266](https://github.com/amosblomqvist/learnharness/blob/d283aa114ce106b5f3b3c4875fb599abb28e8340/src/core/compaction.ts#L245-L266)).
- **[Suy luận] Bài học cho dsh.** "Không thấy trong phần đã đọc" khác "không có trong nguồn". Công cụ của dsh đã báo số ký tự bị cắt (`clip` trong `harness/agent_tools.py`), nhưng chưa báo đã tìm trong khoảng nào và còn bao nhiêu chưa đọc.

### 9.2. HarnessRouter · Một API đứng trước nhiều chương trình agent

- **[Mã]** Gateway nhận `POST /v1/responses`, chọn harness theo `metadata.harness_id`, rồi chuyển việc cho Runner. Runner gọi từng chương trình agent qua driver riêng, trong đó có driver cho dsh ([gateway/app.py#L14029-L14060](https://github.com/HarnessRouter/harnessrouter/blob/be7b0f7f15aab5ec29fe2233e50fa9f2a6dd3da0/gateway/app.py#L14029-L14060), [runner/dsh_driver.py](https://github.com/HarnessRouter/harnessrouter/blob/be7b0f7f15aab5ec29fe2233e50fa9f2a6dd3da0/runner/dsh_driver.py#L229-L235)).
- **[Mã] ✔ Điểm an toàn quan trọng.** Driver dsh **tắt sandbox và permission** của dsh ([dsh_driver.py#L80-L84](https://github.com/HarnessRouter/harnessrouter/blob/be7b0f7f15aab5ec29fe2233e50fa9f2a6dd3da0/runner/dsh_driver.py#L80-L84)) và đặt `DSH_PERMISSION_MODE=danger-full-access` ([#L206-L219](https://github.com/HarnessRouter/harnessrouter/blob/be7b0f7f15aab5ec29fe2233e50fa9f2a6dd3da0/runner/dsh_driver.py#L206-L219)). Phần cách ly dồn sang container của Runner. Bọc dsh của chúng ta bằng HarnessRouter sẽ bỏ qua rào chắn hiện có.
- **[Mã]** Script benchmark ghi riêng: model mà endpoint báo trả về (đúng, sai hay thiếu ID), dấu hiệu ra mạng, và lần tìm ngoài thư mục làm việc ([scripts/benchmark/run.py#L297-L319](https://github.com/HarnessRouter/harnessrouter/blob/be7b0f7f15aab5ec29fe2233e50fa9f2a6dd3da0/scripts/benchmark/run.py#L297-L319)).
- **[Tài liệu]** Hình quảng bá so cấu hình nhanh nhất với chậm nhất trên cùng một việc, nên không phải mức tăng tốc kỳ vọng cho model của chúng ta.
- **[Suy luận] Kết luận.** Với một người dùng và một model local, HarnessRouter thêm một lớp mà không thêm năng lực. Thứ đáng học là ghi lại model thực trả về trong mỗi lượt đo A/B.

### 9.3. CAI · Framework AI bảo mật có chạy lệnh thật

- **[Tài liệu]** README ghi mã nguồn đã đóng băng ở v1.1.5 và không còn bản vá ([README.md#L92-L108](https://github.com/aliasrobotics/CAI/blob/6dc79257777f5f1c9500b4d2319935d34a47412e/README.md#L92-L108)).
- **[Mã] ✔ Chạy lệnh trên host.** Bộ thực thi gọi `subprocess` với `shell=True` khi không có container hay SSH ([executor.py#L1159-L1173](https://github.com/aliasrobotics/CAI/blob/6dc79257777f5f1c9500b4d2319935d34a47412e/src/cai/tools/executor.py#L1159-L1173)). Agent RE và DFIR đều có shell, SSH và quyền chạy code ([reverse_engineering_agent.py#L29-L60](https://github.com/aliasrobotics/CAI/blob/6dc79257777f5f1c9500b4d2319935d34a47412e/src/cai/agents/reverse_engineering_agent.py#L29-L60)). Điều này trái nguyên tắc "không chạy mẫu" của chúng ta.
- **[Mã] ✔ Guardrail mặc định tắt.** Chú thích ghi `"true" (default)`, nhưng mã đọc `CAI_GUARDRAILS` với mặc định `"false"` ([guardrails.py#L517-L535](https://github.com/aliasrobotics/CAI/blob/6dc79257777f5f1c9500b4d2319935d34a47412e/src/cai/agents/guardrails.py#L517-L535), [config.py#L219-L224](https://github.com/aliasrobotics/CAI/blob/6dc79257777f5f1c9500b4d2319935d34a47412e/src/cai/config.py#L219-L224)). Cùng chỗ đó, telemetry mặc định **bật**. Khi bật, guardrail kiểm đầu vào và câu trả lời cuối bằng regex và model phân loại; nó không phải chốt cấp quyền trước từng lệnh.
- **[Mã]** Ý tưởng đáng học: hồ sơ RE yêu cầu mỗi nhận định gắn với offset hoặc hàm, đoạn trích và mức tin cậy, tách quan sát khỏi suy luận ([prompts/micro/reverse.md#L9-L23](https://github.com/aliasrobotics/CAI/blob/6dc79257777f5f1c9500b4d2319935d34a47412e/src/cai/prompts/micro/reverse.md#L9-L23)). Hồ sơ DFIR yêu cầu đối chiếu nguồn thứ hai ([micro/dfir.md#L9-L21](https://github.com/aliasrobotics/CAI/blob/6dc79257777f5f1c9500b4d2319935d34a47412e/src/cai/prompts/micro/dfir.md#L9-L21)). `fetch_url` bọc nội dung tải về như dữ liệu ngoài và kiểm địa chỉ ở từng lần chuyển hướng.
- **[Mã] Đồ thị agent.** CAI khai báo các mẫu song song, bầy, phân cấp, tuần tự và có điều kiện ([patterns/pattern.py#L14-L22](https://github.com/aliasrobotics/CAI/blob/6dc79257777f5f1c9500b4d2319935d34a47412e/src/cai/agents/patterns/pattern.py#L14-L22)). Khi bàn giao, nó có thể lọc bỏ mọi lời gọi công cụ và kết quả trước đó. Chưa thấy cơ chế lưu kết quả từng nút để chỉ chạy lại nút lỗi.
- **CAIBench, đọc mẫu số trước khi tin điểm:**
  - **[Mã] ✔** Với trắc nghiệm SecEval và CyberMetric, câu nào không tách được đáp án của model thì **không tính vào mẫu số** ([eval.py#L732-L750](https://github.com/aliasrobotics/CAI/blob/6dc79257777f5f1c9500b4d2319935d34a47412e/benchmarks/eval.py#L732-L750)). Ví dụ 8 đúng, 1 sai, 1 không tách được sẽ thành 8/9 thay vì 8/10.
  - **[Mã] ✔** CyberPII-bench: tài liệu ghi 79 mục, file `memory01_gold.csv` đọc bằng dấu `;` như bộ nạp có **78 bản ghi**.
  - **[Mã]** Bài CTF tính đúng khi cờ là chuỗi con của output.
  - **[Suy luận]** Không dùng số liệu CAIBench để dự đoán kết quả của dsh.

### 9.4. Đối chiếu với năm tầng

| Tầng | Ba repo có gì đáng học | dsh hiện có | Còn thiếu ([Suy luận]) |
|---|---|---|---|
| Prompt | CAI: nhận định gắn vị trí, trích đoạn, mức tin cậy | `SYSTEM.md` mục 3 đòi bằng chứng `file:dòng`/offset; skill RE và mã độc có phép thử xuôi | Mức tin cậy chưa thành trường bắt buộc |
| Context | LearnHarness: báo độ phủ khi tìm và khi cắt | `clip` báo số ký tự bị cắt; kho đầu ra theo phiên | Không báo đã tìm trong khoảng nào |
| Harness | CAI: bọc dữ liệu từ đích; HarnessRouter: chặn ở container | Rào chắn trước khi gọi, AST, audit, bọc `⟦DỮ LIỆU KHÔNG TIN CẬY⟧` | ✔ `yara_test.py` và `pyi_extract.py` thoát mã 0 khi lỗi, nên MCP báo thành công |
| Loop | HarnessRouter: khóa chống chạy trùng; LearnHarness: bỏ lượt hỏng khi nén | Phát hiện lặp, chặn theo thời gian, tự kiểm một lần | Chưa so model thực trả về trong bộ đo |
| Graph | CAI: khai báo đồ thị agent | Không có | Chưa repo nào có "lưu kết quả nút, chạy lại đúng nút lỗi" mà dùng được ngay |

### 9.5. Đề xuất có thể đo, xếp theo giá trị ÷ công sức

Mỗi đề xuất là một phép A/B riêng trên bộ 48 đề mù. Bộ này chỉ thấy được mức chênh từ khoảng 20% trở lên: đo ngày 16/12, độ lệch chuẩn của log tỉ số giữa hai lượt chạy là khoảng 0,7 với thời gian và 0,8 với token. Những đề xuất có tác dụng nhỏ hơn thì chỉ kiểm bằng bộ đếm cơ chế.

| # | Thay đổi | Căn cứ | Đo bằng | Kỳ vọng ([Suy luận]) | Công |
|---|---|---|---|---|---|
| 1 | `yara_test.py`, `pyi_extract.py` trả mã lỗi khác 0; `agent_tools.py` báo lỗi cho MCP | ✔ `sys.exit(0)` sau "LỖI BIÊN DỊCH" và "Không phải gói PyInstaller" | Đếm lỗi bị báo nhầm là thành công; kiểm offline, không cần GPU | Về 0. Đây là sửa lỗi, không cần A/B | Nửa ngày |
| 2 | Bọc mọi kết quả YARA và Python có đụng tới mẫu bằng nhãn dữ liệu không tin cậy | CAI `fetch_url`; dsh hiện chưa bọc kết quả YARA | Đếm kết quả lẽ ra phải bọc mà chưa bọc | Về 0; token tăng 0–3% | Nửa ngày |
| 3 | Ghi model mà endpoint trả về trong mỗi lượt đo; đánh dấu cặp có ID sai hoặc thiếu | HarnessRouter `run.py` | Đếm `model_mismatch`, `model_unreported` | Tránh so nhầm cấu hình; không đổi độ đúng | Nửa ngày |
| 4 | Kết quả dài báo khoảng đã hiển thị, khoảng đã tìm, và còn đọc tiếp được không | LearnHarness `runtime.ts`, `grep.cjs` | Đếm lần đọc lại cùng đoạn | Giảm 10–20% lần đọc trùng. Có thể dưới ngưỡng thấy được bằng thời gian | 1 ngày |
| 5 | Lưu kết quả từng bước phân tích tĩnh và chỉ chạy lại bước lỗi (tầng Graph) | Chưa có repo nào làm sẵn | Đếm bước bị làm lại | Chỉ đáng làm nếu log cho thấy làm lại nhiều. Xem phần thiết kế Loop/Graph | 7–10 ngày |

Ba việc rõ là sửa lỗi hoặc thêm đo đạc (#1–#3) không cần A/B, chỉ cần kiểm offline. #4 và #5 chờ kết quả A/B và lượt seed cố định ngày 16/12 rồi mới quyết định.

[W1]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/README.md#L445-L479
[W2]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/docs/en/projects/project-05-grounded-qa-verification/index.md#L8-L22
[W3]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/docs/en/projects/project-06-runtime-observability-and-debugging/index.md#L8-L25
[W4]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/projects/project-06/README.md#L43-L58
[W5]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/projects/project-06/solution/scripts/benchmark.sh#L1-L86
[W6]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/docs/en/projects/project-07-loop-engineering-first-loop/index.md#L84-L130
[W7]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/docs/en/projects/project-08-graph-engineering-first-graph/index.md#L60-L73
[W8]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/tools/audit-harness.sh#L115-L147
[W9]: https://github.com/walkinglabs/learn-harness-engineering/tree/fe2c4ebd2010aa877b504e141437729296c934e8/projects
[W10]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/docs/en/projects/project-07-loop-engineering-first-loop/index.md#L11-L18
[W11]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/projects/project-05/README.md#L33-L49
[W12]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/projects/project-05/solution/single-role/evaluator-rubric.md#L1-L21
[W13]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/projects/project-05/solution/plan-gen-eval/sprint-contract.md#L35-L69
[W14]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/projects/project-06/solution/evaluator-rubric.md#L9-L29
[W15]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/projects/project-06/solution/scripts/benchmark.sh#L86-L129
[W16]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/projects/project-06/solution/src/services/qa-service.ts#L71-L130
[W17]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/docs/en/lectures/lecture-14-graph-engineering/code/maker_checker_graph.py#L19-L106
[W18]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/README.md#L320-L322
[W19]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/projects/project-05/solution/gen-eval/evaluator-rubric.md#L5-L32
[W20]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/projects/project-05/solution/plan-gen-eval/evaluator-rubric.md#L5-L29

[L1]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/README.md#L19-L44
[L2]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/docs/architecture.md#L21-L57
[L3]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/docs/architecture.md#L66-L84
[L4]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/src/agent/tools/practice.ts#L50-L73
[L5]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/docs/architecture.md#L110-L147
[L6]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/src/core/graph.ts#L89-L111
[L7]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/src/core/prices.ts#L30-L96
[L8]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/docs/compaction-accounting.md#L1-L23
[L9]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/docs/compaction-accounting.md#L58-L106
[L10]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/src/server/compaction.ts#L155-L241
[L11]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/docs/custom-providers.md#L1-L31
[L12]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/docs/tool-content-recovery.md#L1-L11
[L13]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/src/agent/subagents/submit-agent.ts#L20-L132
[L14]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/src/agent/subagents/extraction.ts#L274-L349
[L15]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/tests/extraction.test.ts#L1091-L1166
[L16]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/src/core/input-events.ts#L416-L449
[L17]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/tests/retry-failed-turn.test.ts#L207-L289
[L18]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/src/server/compaction.ts#L249-L300
[L19]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/tests/compaction-service.test.ts#L519-L624
[L20]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/src/agent/tool-execute.ts#L34-L109
[L21]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/package.json#L1-L4
[L22]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/src/agent/tools/practice.ts#L125-L190
[L23]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/tests/compaction-service.test.ts#L83-L146
[L24]: https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/src/server/compaction.ts#L80-L96

[G1]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/README.md#L21-L48
[G2]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/README.md#L68-L79
[G3]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/docs/EXPERIMENTS.md#L6-L30
[G4]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/ledger.py#L26-L86
[G5]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/recursion.py#L354-L461
[G6]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/selection.py#L93-L112
[G7]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/selection.py#L360-L399
[G8]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/schedule.py#L380-L455
[G9]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/tests/test_task_input_identity.py#L58-L182
[G10]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/library.py#L90-L181
[G11]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/docs/SETUP.md#L7-L58
[G12]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/docs/SETUP.md#L112-L149
[G13]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/docs/EXPERIMENTS.md#L87-L122
[G14]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/schedule.py#L551-L616
[G15]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/recursion.py#L265-L374
[G16]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/prompts.py#L1121-L1159
[G17]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/selection.py#L480-L505
[G18]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/schedule.py#L752-L770
[G19]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/docs/EXPERIMENTS.md#L44-L91
[G20]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/library.py#L43-L47

[P1]: https://arxiv.org/abs/2610.14224v1
[P2]: https://arxiv.org/pdf/2610.14224v1#page=8
[P3]: https://arxiv.org/pdf/2610.14224v1#page=9
[P4]: https://arxiv.org/pdf/2610.14224v1#page=10
[P5]: https://arxiv.org/pdf/2610.14224v1#page=29
[P6]: https://arxiv.org/pdf/2610.14224v1#page=23
[P7]: https://arxiv.org/pdf/2610.14224v1#page=25
[P8]: https://arxiv.org/pdf/2610.14224v1#page=20
[P9]: https://arxiv.org/pdf/2610.14224v1#page=7
[P10]: https://arxiv.org/pdf/2610.14224v1#page=18
[P11]: https://arxiv.org/pdf/2610.14224v1#page=19
[P12]: https://arxiv.org/pdf/2610.14224v1#page=21

[S1]: https://arxiv.org/pdf/2405.15793v3#page=6
[S2]: https://arxiv.org/pdf/2508.21433v3#page=7
[S3]: https://arxiv.org/pdf/2508.21433v3#page=16
[S4]: https://aider.chat/2024/09/26/architect.html
[S5]: https://www.langchain.com/blog/improving-deep-agents-with-harness-engineering
[S6]: https://www.anthropic.com/research/infrastructure-noise
[S7]: https://www.anthropic.com/research/demystifying-evals-for-ai-agents
[S8]: https://www.anthropic.com/research/harness-design-long-running-apps
[S9]: https://arxiv.org/pdf/2405.15793v3#page=5
[S10]: https://arxiv.org/pdf/2508.21433v3#page=5
[S11]: https://arxiv.org/pdf/2508.21433v3#page=6
[S12]: https://arxiv.org/pdf/2508.21433v3#page=14
[S13]: https://arxiv.org/pdf/2405.15793v3#page=7
[D1]: ../docs/QUY-TRINH-TEST.md#L205-L256
[D2]: ../harness/README.md#L14-L28
[D3]: ../benchmarks/agent/KET-QUA-CHAY-LAP-20261214.md#L1-L24
[D4]: ../harness/guard/agent-guard.mjs#L44-L78
[D5]: ../harness/proxy.py#L292-L344
[D6]: ../harness/skill_tools.py#L184-L255
[D7]: ../benchmarks/agent/trial.py#L58-L98
[D8]: ../benchmarks/agent/cases.py#L114-L153
[D9]: ../benchmarks/agent/metrics.py#L33-L85
[D10]: ../benchmarks/agent/trial_report.py#L29-L63
[D11]: ../results/published/pilot-20261214/trial.jsonl
[D12]: ../results/published/pilot-20261214/REPORT.md
[D13]: ../results/published/pilot-20261214/workflows/REPORT.md
[D14]: ../results/published/pilot-20261214/README.md
[D15]: ../benchmarks/agent/overlay-guard.yml
[D16]: ../benchmarks/agent/eval_run.py#L465-L517
[D17]: ../benchmarks/agent/trial_report.py#L310-L328
[D18]: ../harness/SYSTEM.md
[D19]: ../benchmarks/agent/overlay-base.yml
[D20]: ../run_bench.py#L99-L124
[D21]: ../harness/proxy.py#L234-L244
[D22]: ../run_bench.py#L58-L65
[D23]: ../results/published/pilot-20261214/workflows/trial.jsonl
[D24]: ../results/published/pilot-20261214/plan.json
[D25]: ../benchmarks/agent/cases.py#L114-L137
[D26]: ../benchmarks/agent/trial.py#L73-L125
