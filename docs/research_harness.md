# Nghiên cứu ba dự án harness và hướng cải tiến dsh

**Ngày 14/12/2026 · Phạm vi ứng dụng là `agent-harness-bench` trên máy local.**

**Khuyến nghị giữ dsh làm agent và Strata làm máy chủ API có khóa.** Việc đáng làm trước tiên là kiểm tra định dạng câu trả lời bằng mã, ghi nhận đầy đủ chi phí và thử từng thay đổi trên cùng đầu vào. Chỉ dành nhiều lượt suy luận cho những nhóm lỗi mà các biện pháp rẻ hơn chưa xử lý được.

| Câu hỏi | Dự án nên đọc trước | Điều nên áp dụng |
|---|---|---|
| Thành phần nào thực sự giúp giải đúng? | [Walkinglabs](#walkinglabs) | Tắt lần lượt từng thành phần tùy chọn, giữ cùng bộ chấm và cùng ngân sách. |
| Làm sao nhớ kinh nghiệm mà vẫn truy được nguồn? | [LearnHarness](#learnharness) | Lưu bài học kèm bằng chứng, phạm vi áp dụng và trường hợp phản ví dụ. |
| Có thể dùng model để cải tiến harness không? | [Harness²](#harness2) | Cho model đề xuất thay đổi, thử ở môi trường riêng, so hành vi và kiểm định trước khi triển khai. |
| Nhanh hơn có đồng nghĩa tiết kiệm hơn? | [Số liệu dsh](#dulieu) | Sáu cặp cùng đúng giảm 20,2% tổng token nhưng tăng 0,9% đầu vào chưa cache. Tính cả chín cặp thì bản thử còn tốn nhiều token hơn. |

[So sánh chi tiết](#sosanh) · [Kế hoạch thử nghiệm](#kehoach) · [Phiên bản và nguồn](#nguon)

<a id="nguon"></a>
## 1. Nguồn và phương pháp

Đã đọc tài liệu, mã triển khai và các kiểm thử liên quan ở những phiên bản dưới đây. Các liên kết trong từng mục trỏ tới tệp và đoạn mã cụ thể. Cột giấy phép ghi theo kho nguồn tại thời điểm khảo sát.

| Kho nguồn | Commit khảo sát | Giấy phép | Bằng chứng đã dùng |
|---|---|---|---|
| [walkinglabs/learn-harness-engineering](https://github.com/walkinglabs/learn-harness-engineering/tree/fe2c4ebd2010aa877b504e141437729296c934e8) | [fe2c4ebd2](https://github.com/walkinglabs/learn-harness-engineering/commit/fe2c4ebd2010aa877b504e141437729296c934e8) | [MIT](https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/LICENSE) | Giáo trình, bài thực hành, mã đo và audit |
| [amosblomqvist/learnharness](https://github.com/amosblomqvist/learnharness/tree/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f) | [91ebc9ff1](https://github.com/amosblomqvist/learnharness/commit/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f) | [AGPL-3.0](https://github.com/amosblomqvist/learnharness/blob/91ebc9ff1aadf5cef6881384fb18c98a513d0a2f/LICENSE) | Kiến trúc, công cụ luyện tập, đồ thị, nén và cache |
| [google-research/harness2](https://github.com/google-research/harness2/tree/6868817518876de8fd170c6a8354daca273b6191) | [686881751](https://github.com/google-research/harness2/commit/6868817518876de8fd170c6a8354daca273b6191) | [Apache-2.0](https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/LICENSE) | Bài báo, hướng dẫn, mã chọn phương án và kiểm thử |
| [MWE-HaTN/agent-harness-bench](../README.md) | 385f9fa9b (kho cũ) | [MIT](../LICENSE) | Luật, guard, proxy, bộ chấm và số đếm đã xuất |

Sau khi tạo lại kho GitHub, các liên kết nội bộ trỏ tới vị trí mới của tệp. Mã commit trong báo cáo là mốc lịch sử của kho cũ.

Đây là đối chiếu thiết kế và phân tích lại dữ liệu đã có. Chưa chạy ba dự án bên ngoài trên máy local. Các con số của Google do tác giả công bố. Số liệu dsh lấy từ các lượt đã lưu trong repo. Không có phép đo nào ở đây cho phép xếp hạng bốn hệ thống theo tốc độ hoặc độ đúng tuyệt đối.

<a id="sosanh"></a>
## 2. Bảng so sánh chi tiết

### 2.1. Mục tiêu và cách vận hành

| Tiêu chí | Walkinglabs | LearnHarness | Google Harness² | Harness hiện tại của dsh |
|---|---|---|---|---|
| Sản phẩm | Khóa học và ứng dụng mẫu | Gia sư AI có trạng thái | Khung nghiên cứu tự cải tiến harness | Công cụ, luật, lớp kiểm soát và bộ đo cho dsh |
| Đối tượng cải thiện | Cách giao việc và kiểm chứng trong repo | Hiểu biết và khả năng vận dụng của người học | Cấu hình agent cho bài hiện tại và cách cải tiến ở bài sau | Độ đúng, bằng chứng, an toàn, thời gian và token mỗi bài |
| Thành phần thực thi | Người học dùng agent như Claude Code hoặc Codex | Ứng dụng điều phối Pi và các kết nối được hỗ trợ | OpenCode hoặc Codex | dsh headless khi đo, dsh web khi dùng hằng ngày |
| Vai trò của model | Giải bài lập trình theo môi trường đã thiết kế | Thăm dò, dạy và tổ chức luyện tập | Thực thi, đề xuất, tổng hợp và rút kinh nghiệm | Trả lời, gọi công cụ, tự kiểm và có thể đề xuất sửa skill riêng |
| Đơn vị công việc | Tính năng qua một hoặc nhiều phiên | Câu hỏi, bước học, bài luyện tập | Một đề, nhiều phương án, một kết quả được chọn | Một lượt theo đề và nhánh, ghép cặp khi dùng `trial` |
| Bộ nhớ lâu dài | Tiến độ, danh sách tính năng, bàn giao | Đồ thị mệnh đề và quan hệ có nguồn | Thư viện harness và kinh nghiệm theo miền | Skill dùng chung, lịch sử sửa và nhật ký từng lượt |
| Quyết định bước tiếp | Tiêu chí nghiệm thu, vòng lặp hoặc tuyến trong đồ thị | Trạng thái buổi học và công cụ được phép theo vai trò | Thử các thay đổi rồi tổng hợp từ các lần thực thi | Luật hệ thống, công cụ, proxy và hook trước khi dừng |
| Ranh giới quyền | Đề xuất phân vai và bước phê duyệt | Mỗi vai trò có danh mục công cụ riêng | Cho thử sửa cả hướng dẫn, script và plugin | Guard kiểm soát truy cập, lệnh và Python, giữ cố định trong phép so sánh |
| Khả năng dùng với Strata | Phương pháp độc lập máy chủ | Có endpoint tương thích OpenAI, chưa thử với Strata | Cần tích hợp thêm dsh và cấu hình model, judge | Đã dùng dsh gửi key qua proxy đến Strata |
| Chi phí tích hợp ước tính | Thấp nếu chỉ lấy phương pháp thử | Thấp cho đo cache, cao nếu mang cả hệ thống đồ thị | Cao nếu thay toàn bộ quy trình | Thấp nhất cho thử nghiệm nhỏ dựa trên mã có sẵn |

Căn cứ cho các cột lần lượt là [Giáo trình và tám bài thực hành][W1], [P05 · tách vai trò][W2], [Vòng đời một lượt][L2], [Quyền theo vai trò][L3], [Kết nối mô hình cục bộ][L11], [Hai cấp cải tiến][G1], [Tám thành phần][G2], [Yêu cầu cài đặt][G11], [Kết nối Codex][G12], [Kiến trúc dsh và kết nối Strata][D1], [Quy tắc guard][D15] và [Cấu hình dsh][D19]. Chi phí tích hợp là nhận định kỹ thuật dựa trên số thành phần phải thay đổi, chưa đo bằng giờ công.

### 2.2. Đo lường và kiểm soát chất lượng

| Tiêu chí | Walkinglabs | LearnHarness | Google Harness² | Harness hiện tại của dsh |
|---|---|---|---|---|
| Điều kiện đánh giá | Kiểm thử, sản phẩm chạy được và tiêu chí nghiệm thu | Phản hồi của người học, kết quả luyện tập | Hành vi trong khi cải tiến, điểm benchmark khi đánh giá | Bộ chấm theo đề, trạng thái tiến trình và phạm vi truy cập |
| Ai kiểm tra? | Vai trò kiểm tra riêng trong bài thực hành | Logic ứng dụng kiểm tra trạng thái, agent hướng dẫn người học | Tách bước chọn phương án và bước chấm benchmark | Cùng agent tự kiểm trước khi chốt, Python chấm sau khi kết thúc |
| Phát hiện lỗi định dạng | Phụ thuộc điều kiện nghiệm thu đã viết | Kiểm dữ liệu công cụ trước khi hiển thị | Phụ thuộc hợp đồng đầu ra của benchmark | Bộ đề mới kiểm dòng cuối, tập mã và tham chiếu |
| Nhận biết thiếu dữ liệu | Phải thiết kế ca thử | Có thể hỏi tiếp người học | So sánh hành vi, vẫn có thể cùng sai | Có bài thiếu và mâu thuẫn, nhãn sai làm trượt dù phần giải thích đúng |
| Cách so hai phiên bản | Bỏ từng thành phần để đo đóng góp | Có kiểm thử nén trên cùng lịch sử đầu vào | Chạy bản gốc, phương án thử và bản tổng hợp | Đảo thứ tự hai nhánh theo cặp, có seed và số lượt lặp |
| Token và cache | Script mẫu chủ yếu đo ứng dụng | Tách dung lượng ngữ cảnh, tỷ lệ cache và chi phí phiên | Đếm lượt thực thi, phiên biên tập và ngân sách tính toán | Proxy ghi đầu vào, đầu ra, cache, suy luận và lượt phụ |
| Khi lỗi hoặc hết giờ | Giới hạn vòng, trả việc về bước sai | Có cơ chế khôi phục phiên và ngăn nén dang dở | Kiểm tra danh tính đầu vào và kết quả trước khi tiếp tục | Lưu lượt hỏng, ghi cận dưới khi thiếu token, `trial` yêu cầu thư mục mới |
| Khả năng suy rộng | Phải tự tạo bài độc lập | Kiểm tra khả năng vận dụng của người học | Ba benchmark, nhiều cặp model và agent | Có bộ để dành theo họ bài, còn chung trình sinh và tác giả |
| Bằng chứng còn thiếu | Mức tăng điểm cho dsh | Mức tăng độ đúng cho agent giải bài | Hiệu quả trên Qwen local với dsh và ngân sách nhỏ | Đề mù độc lập và số lần lặp đủ để tách biến động |

Nguồn đối chiếu gồm [P06 · loại lần lượt từng thành phần][W3], [Script đo ứng dụng][W5], [Ngữ cảnh và chi phí][L8], [Nén hội thoại][L9], [Giới hạn sửa lỗi hiển thị][L12], [Sổ chi phí][G4], [Kiểm tra trước khi tiếp tục][G8], [Tách chạy, chấm và báo cáo][G13], [Tự kiểm trước khi dừng][D4], [Kế hoạch và mã băm][D7], [Chấm mã và nguồn][D8], [Cách tính token][D9] và [Quy tắc báo cáo và xuất dữ liệu][D17].

<a id="walkinglabs"></a>
## 3. Walkinglabs · Thiết kế phép thử để biết thay đổi nào có ích

### Nội dung nghiên cứu

Khóa học gồm 14 bài lý thuyết và 8 bài thực hành xoay quanh ứng dụng quản lý tri thức. Trình tự đi từ đặt luật trong repo, tổ chức trạng thái giữa các phiên đến kiểm chứng sản phẩm, tự động hóa và quay lại bước gây lỗi. [Giáo trình và tám bài thực hành][W1]

| Bài | Cơ chế đáng chú ý | Chuyển sang dsh |
|---|---|---|
| P01–P04 | Giữ mốc ban đầu, lưu việc đã làm và giới hạn phạm vi | Đóng băng model, cấu hình và đầu vào trước khi so hai luật. |
| P05 | Giao cùng tính năng cho các cấu hình có thêm người kiểm tra hoặc người lập kế hoạch. [P05 · tách vai trò][W2] | Thử bộ kiểm tra độc lập bằng mã trước khi chi thêm một lượt model. |
| P06 | Gỡ từng thành phần để xem khi thiếu nó, kết quả đổi ra sao. [P06 · loại lần lượt từng thành phần][W3] | Đo riêng ảnh hưởng của nhắc tự kiểm, hướng dẫn dùng công cụ và giới hạn số lần thử. |
| P07–P08 | Lưu trạng thái vòng lặp, đặt điều kiện dừng, quay về đúng bước có vấn đề. [P07 · điều kiện dừng][W6] [P08 · quay lại đúng bước][W7] | Sai định dạng thì sửa phần xuất kết quả. Thiếu nguồn thì kiểm tra dữ liệu. Hết ngân sách thì dừng. |

**Điểm được.** Đây là tài liệu phù hợp nhất để thiết kế phép thử ít tốn công. Có thể bắt đầu bằng một giả thuyết cụ thể, chẳng hạn kiểm tra cú pháp bằng mã có giảm lượt trượt định dạng mà vẫn giữ đúng bằng chứng hay không.

**Điểm chưa được.** Có ba giới hạn khi dùng lại tài liệu này.

- Script P06 mô phỏng nhập tài liệu và ước lượng số đoạn. Hướng dẫn cho phép ghi baseline thủ công trong khi bản đầy đủ có script. Khi chuyển sang benchmark, cần một bộ đo dùng chung cho cả hai nhánh. [P06 · điều kiện so sánh][W4] [Script đo ứng dụng][W5]
- Công cụ audit tìm tệp và từ khóa bằng biểu thức chính quy, một số mẫu dựa vào tiếng Anh. Repo tiếng Việt có thể bị báo thiếu dù hướng dẫn đã có. Kết quả audit chỉ cho biết những mục cần rà lại. [Bộ kiểm tra cấu trúc][W8]
- Tài liệu P07 dẫn đến thư mục mẫu. Ở commit khảo sát, thư mục `projects/` chỉ có P01–P06 và `shared`. Có thể đọc P07–P08 trong giáo trình, cần tự dựng phần thực thi tương ứng. [Liên kết mẫu P07][W10] [Cây thư mục projects][W9]

**Áp dụng.** Dùng chung `trial.py` và bộ chấm của repo. Mỗi thí nghiệm chỉ đổi một chức năng tùy chọn. Giữ nguyên quyền truy cập, chính sách thực thi và điều kiện chấm trong cả hai nhánh. Dừng ở quy trình đơn giản nếu chưa có bằng chứng cho thấy thêm agent cải thiện kết quả.

<a id="learnharness"></a>
## 4. LearnHarness · Quản lý trạng thái, nguồn bằng chứng và chi phí

### Nội dung nghiên cứu

LearnHarness dùng phản hồi của người học để điều chỉnh lộ trình. Các vai trò thăm dò, giảng dạy và luyện tập có quyền gọi công cụ khác nhau. Ứng dụng lưu bản ghi của phiên, tách dữ liệu để tiếp tục chạy và dữ liệu để hiển thị. Đồ thị lưu mệnh đề, tiền đề và nguồn. Một điểm số năng lực tổng quát không thể suy ra trực tiếp từ đồ thị này. [Mục tiêu LearnHarness][L1] [Vòng đời một lượt][L2] [Quyền theo vai trò][L3] [Truy xuất nguồn và giới hạn của đồ thị][L5]

**Điểm được.** Ba cơ chế có thể dùng riêng lẻ.

| Cơ chế kiểm chứng trong mã | Ý nghĩa với harness hiện có |
|---|---|
| Trạng thái bài đang mở được suy ra từ bản ghi hợp lệ. [Trạng thái bài luyện tập][L4] | Đếm một bước hoàn tất khi có kết quả công cụ hợp lệ. Tách hành động được yêu cầu, bị chặn, bị lỗi và thành công. |
| Quan hệ được nhận diện từ tập tiền đề đã sắp xếp cùng kết luận. Nguồn được quản lý riêng. [Truy xuất nguồn và giới hạn của đồ thị][L5] [Cách hợp nhất quan hệ][L6] | Có thể gộp các đề xuất skill trùng nhau trong khi vẫn giữ danh sách lượt làm bằng chứng và phản ví dụ. |
| Tỷ lệ cache lấy tổng token đọc lại chia tổng đầu vào. Phép đo ngữ cảnh có quy tắc riêng khi nén. [Cách tính cache][L7] [Ngữ cảnh và chi phí][L8] | Phân biệt số token từng gửi qua API, phần đầu vào chưa cache và lượng ngữ cảnh đang dùng ở một thời điểm. |

**Điểm chưa được.** Mô hình gia sư có thể hỏi tiếp người học, còn một lượt benchmark phải tự kết thúc. Việc tách vai trò, trích xuất và hợp nhất tri thức có chi phí. Cơ chế nén dùng ước lượng kích thước và có thể cần thêm lần sinh tóm tắt. Tài liệu ghi rõ phép thử tổng hợp chưa đo được đầu vào thực tế tại nhà cung cấp. [Nén hội thoại][L9] [Mã nén ngữ cảnh][L10]

Cấu hình endpoint tùy chỉnh có hỗ trợ máy chủ local. Muốn xác nhận dùng được với Strata vẫn phải thử truyền key, luồng phản hồi, gọi công cụ và số đếm sử dụng. Không cần đưa giao diện gia sư vào quy trình dsh để thử các ý tưởng trên. [Kết nối mô hình cục bộ][L11]

**Áp dụng.** Bắt đầu bằng một bản ghi nhỏ cho mỗi đề xuất, gồm loại lỗi, dấu hiệu quan sát, mã lượt, thay đổi dự kiến, phạm vi áp dụng, phản ví dụ và trạng thái duyệt. Ví dụ với lỗi ghi sai nhãn, bài học chung là kiểm tra nhãn theo tập giá trị mà đề công khai cho phép. Không lưu đáp án hoặc ánh xạ sửa riêng cho từng đề. Chỉ bổ sung đồ thị khi dữ liệu đủ lớn để việc tìm quan hệ giữa các lỗi mang lại lợi ích đo được.

<a id="harness2"></a>
## 5. Google Harness² · Cải tiến bằng cách thử và so sánh hành vi

### Hai cấp cải tiến

1. **Trong một đề**, chạy cấu hình gốc, đề xuất thay đổi chung và theo miền, chạy thử các phương án rồi tổng hợp dựa trên khác biệt quan sát được. Bước cải tiến không cần đáp án chuẩn. Việc chấm benchmark vẫn được thực hiện riêng. [Hai cấp cải tiến][G1] [Mã chạy song song][G5] [Tách chạy, chấm và báo cáo][G13]
2. **Giữa các đề**, lưu cấu hình được chọn và kinh nghiệm có bằng chứng vào thư viện theo miền. Thứ tự xử lý có ý nghĩa vì đề sau có thể đọc kinh nghiệm từ đề trước. Seed điều khiển thứ tự và không cố định cách model sinh câu trả lời. [Thứ tự và ngân sách][G3] [Thư viện kinh nghiệm][G10] [Ghi nhận sau khi chọn][G14]

Các thành phần có thể sửa gồm prompt hệ thống, quy tắc, bộ nhớ, hướng dẫn dùng công cụ, agent phụ, skill, script và plugin. Với dsh, phạm vi thử đầu tiên nên giới hạn ở văn bản hướng dẫn và skill đã qua kiểm tra. [Tám thành phần][G2]

### Kết quả do tác giả công bố

Các hàng sau lấy từ [Bài báo của Xu và cộng sự][P1], so cấu hình ban đầu với một bước cải tiến ở `k = 1`. Cột số bước cho thấy điểm có thể tăng ngay cả khi cần thêm bước thực hiện.

| Bộ đo và chỉ số | Model / agent | Điểm gốc → Harness² | Mức tăng | Số bước TB gốc → mới | Nguồn |
|---|---|---:|---:|---:|---|
| WorkBuddy-Bench, trung bình ba miền | GLM-5 / OpenCode | 64,2 → 75,7 | +11,5 điểm | 13,5 → 13,7 | [Bảng 1, tr. 8][P2] |
| WorkBuddy-Bench, trung bình ba miền | Gemini 3.5 Flash / OpenCode | 72,4 → 77,5 | +5,1 điểm | 25,4 → 21,9 | [Bảng 1, tr. 8][P2] |
| JobBench | Gemini 3.5 Flash / OpenCode | 31,5 → 36,0 | +4,5 điểm | 63,6 → 69,3 | [Bảng 2, tr. 9][P3] |
| JobBench | Gemini 3.5 Flash / Codex | 33,9 → 35,3 | +1,4 điểm | 53,6 → 54,5 | [Bảng 2, tr. 9][P3] |
| LAB, tỷ lệ tiêu chí đạt | GLM-5 / OpenCode | 59,6% → 71,4% | +11,8 điểm phần trăm | 13,6 → 15,8 | [Bảng 2, tr. 9][P3] |

Cùng model và JobBench, đổi agent làm mức tăng quan sát được thay đổi từ 4,5 xuống 1,4 điểm. LAB chấm từng tiêu chí nên 71,4% không có nghĩa 71,4% bài đạt toàn bộ yêu cầu. Số bước của phương án được báo cáo cũng không đại diện cho tổng token của cả quá trình tìm phương án. [Bảng 2, tr. 9][P3] [Hình về chi phí, tr. 10][P4]

### Điểm được và giới hạn khi chuyển sang dsh

**Điểm được.** Việc thử một thay đổi buộc người phát triển đối chiếu hành vi trước và sau. Thư viện giữ cả cấu hình lẫn lý do chọn. Khi tiếp tục một đợt chạy, mã kiểm tra đầu vào và các tệp kết quả giúp phát hiện dữ liệu đã đổi. Kiểm thử bao gồm đổi prompt, thay nội dung và thay tập tệp. [Kiểm tra trước khi tiếp tục][G8] [Kiểm thử nhận diện đầu vào][G9] [Thư viện kinh nghiệm][G10]

**Điểm chưa được.** Ba vấn đề sau ảnh hưởng trực tiếp đến việc áp dụng trên máy local.

- **Chi phí tìm phương án.** Mã dự trù `4k` lượt giải và `3k` phiên biên tập. Với `k = 1`, đã có 1 lượt gốc, 2 lượt thử và 1 lượt tổng hợp, cộng 3 phiên biên tập. Đây là số lượt logic. Mỗi lượt có thể gọi model nhiều lần. Cần tính riêng chi phí rút kinh nghiệm, chấm, thử lại và chọn khi có phát sinh. Chạy song song có thể rút ngắn thời gian chờ nếu đủ tài nguyên. [Sổ chi phí][G4] [Ghi nhận sau khi chọn][G14] [Giới hạn và hướng mở, tr. 29][P5]
- **Rủi ro mất lời giải tốt.** Hàm `selection_pool` chỉ nhận các bản cuối. Bản gốc không được tham gia. Với `k = 1`, bản cuối hợp lệ được chuyển tiếp mà không có phiên chọn riêng. Khi áp dụng vào dsh, nên giữ bản gốc làm phương án dự phòng nếu bản mới thiếu bằng chứng hoặc vi phạm hợp đồng đầu ra. [Tập phương án được chọn][G6] [Cách chọn khi k = 1][G7]
- **Môi trường và độ tin cậy.** Hướng dẫn chạy benchmark dùng Linux, cấu hình mẫu dựa vào Vertex và có thành phần cần Docker. Phần Codex dùng Responses API. dsh hiện gọi API qua cấu hình `openai-completions`. Việc ghép trực tiếp chưa được kiểm chứng. Tác giả cũng lưu ý sai lệch chung giữa các lượt và chi phí suy luận tăng. [Yêu cầu cài đặt][G11] [Kết nối Codex][G12] [Cấu hình dsh][D19] [Giới hạn và hướng mở, tr. 29][P5]

**Áp dụng.** Chạy quá trình đề xuất và thử thay đổi ngoài phiên sử dụng hằng ngày. Đóng băng phiên bản được chọn trước khi đánh giá mù. Nếu muốn nghiên cứu khả năng học liên tục, tạo phép đo riêng có quy định về thứ tự và bộ nhớ. Không trộn kết quả của hai chế độ.

<a id="dulieu"></a>
## 6. Đối chiếu với dữ liệu của harness hiện tại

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

<a id="kehoach"></a>
## 7. Đề xuất thử nghiệm theo thứ tự ưu tiên

Các mục dưới đây là đề xuất nghiên cứu tiếp theo. Chưa thay đổi cơ chế chạy của dsh.

| Ưu tiên | Thay đổi cụ thể | Nơi thử trong repo | Đo để quyết định |
|---|---|---|---|
| 1 | Kiểm tra cấu trúc đầu ra trước khi chốt, tùy chọn cho sửa một lần | Hook dừng và bộ phân tích cú pháp tách khỏi `cases.score` | Tỷ lệ đúng định dạng ngay lần đầu, đúng sau sửa, số bài từ đúng thành sai, tổng chi phí |
| 2 | Ghi nhận mã băm đầu vào, phiên bản dsh, cấu hình model và nguyên nhân dừng | `trial.py`, `trial_report.py` | Hai nhánh phải nhận cùng dữ liệu, thử thay một tệp phải phát hiện được sai khác |
| 3 | Báo cáo token chưa cache, tỷ lệ cache có trọng số và chi phí theo công đoạn | `metrics.py`, `trial_report.py` | Tổng các phần khớp số đếm, tách lượt thiếu dữ liệu, báo riêng thời gian tới kết quả hợp lệ |
| 4 | Đo từng thay đổi trước khi đưa skill vào dùng | `skill_tools.py`, bản sao skill trong thư mục thử | So với bản chuẩn theo từng họ bài, ghi lý do giữ hoặc bỏ và chi phí phát triển |
| 5 | Chỉ thử nhiều phương án trên nhóm lỗi còn lặp lại | Bộ chạy thử riêng dựa trên `trial.py` | So với giải lại bằng harness cũ ở cùng ngân sách, tính luôn chi phí lựa chọn và tổng hợp |

### Thử nghiệm đầu tiên nên làm

1. **Chốt tiêu chí trước khi chạy.** Nhánh A giữ nguyên v3. B thêm kiểm tra cú pháp chỉ để ghi nhận. C dùng cùng kiểm tra và cho sửa tối đa một lần khi sai. So A–B để đo chi phí kiểm tra, B–C để đo lợi ích của sửa. Bộ chạy hiện có hai nhánh cố định. Cần bổ sung cấu hình trước khi thực hiện phép thử này. [Kế hoạch và mã băm][D7] [Lệnh đo từng bộ][D20]
2. **Chặn rò đáp án.** Bộ kiểm tra chỉ đọc quy tắc công khai của đề, ví dụ mẫu dòng cuối, nhãn cho phép và tham chiếu bị lặp. Không truyền `expected`, lời giải mẫu, điểm hoặc tọa độ dòng đúng cho model. Giữ cả đầu ra ban đầu và đầu ra sau sửa, không tự thay nhãn gần giống.
3. **Đo trên dữ liệu phát triển.** Dùng 30 đề phát triển và 15 đề dữ liệu bất thường. Chạy thêm 10 tình huống mô phỏng để kiểm tra ngoài CSV. Chín đề pilot là tập con của các họ bài trên. Nếu dùng lại cùng seed, không cộng chúng thành chín đề độc lập. Giữ nguyên thời hạn cho cả lượt kể cả lần sửa. [Kiến trúc dsh và kết nối Strata][D1] [Kế hoạch và mã băm][D7]
4. **Kiểm định trên đề chưa dùng để chỉnh.** Chọn một ứng viên và khóa cấu hình. So với bản chuẩn trên 30 đề để dành, một lần mỗi nhánh theo thứ tự cân bằng. Khóa thư viện kinh nghiệm trong lượt đo này. Có thể dùng 20 đề cũ để kiểm tra hồi quy riêng. Đề do người độc lập cung cấp sẽ giúp kiểm tra những giả định chung của trình sinh.
5. **Ra quyết định.** Báo số cặp cùng đúng, cùng sai, thắng, thua và hết giờ. Giữ bản chuẩn nếu có vi phạm quyền mới hoặc bằng chứng còn bất định. Nếu chất lượng tương đương theo tiêu chí đặt trước, ưu tiên phương án giảm giây và token trên mỗi bài đúng. Khi một chỉ số tăng còn chỉ số kia giảm, công bố cả hai và chọn theo giới hạn sử dụng thực tế.

### Khi nào đáng đầu tư vào tự cải tiến?

Tách **chi phí nghiên cứu** khỏi **chi phí mỗi lần dùng**. Ví dụ giả định một đợt thử tốn 500.000 token và phiên bản được chọn tiết kiệm 5.000 token mỗi bài đúng ở cùng chất lượng. Cần 100 bài đúng để bù chi phí token. Nếu phải chạy lại quá trình tìm phương án trên từng đề, toàn bộ chi phí đó thuộc từng lượt dùng. Tính thời gian riêng theo cùng nguyên tắc.

**Kết luận.** Ưu tiên phương pháp thử của Walkinglabs, cách phân biệt số liệu và nguồn của LearnHarness, rồi mới thử cơ chế đề xuất nhiều phương án của Harness². Với dữ liệu hiện có, giữ `harness-v3` làm mặc định cho dsh. Bằng chứng cần bổ sung nhất là hiệu quả trên đề độc lập với cùng ngân sách và cùng tiêu chí chấm.

[W1]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/README.md#L445-L478
[W2]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/docs/en/projects/project-05-grounded-qa-verification/index.md#L8-L22
[W3]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/docs/en/projects/project-06-runtime-observability-and-debugging/index.md#L8-L25
[W4]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/projects/project-06/README.md#L43-L58
[W5]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/projects/project-06/solution/scripts/benchmark.sh#L1-L86
[W6]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/docs/en/projects/project-07-loop-engineering-first-loop/index.md#L84-L130
[W7]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/docs/en/projects/project-08-graph-engineering-first-graph/index.md#L60-L73
[W8]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/tools/audit-harness.sh#L115-L147
[W9]: https://github.com/walkinglabs/learn-harness-engineering/tree/fe2c4ebd2010aa877b504e141437729296c934e8/projects
[W10]: https://github.com/walkinglabs/learn-harness-engineering/blob/fe2c4ebd2010aa877b504e141437729296c934e8/docs/en/projects/project-07-loop-engineering-first-loop/index.md#L11-L18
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
[G1]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/README.md#L21-L48
[G2]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/README.md#L68-L79
[G3]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/docs/EXPERIMENTS.md#L6-L30
[G4]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/ledger.py#L26-L86
[G5]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/recursion.py#L354-L461
[G6]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/selection.py#L93-L112
[G7]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/selection.py#L360-L380
[G8]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/schedule.py#L380-L455
[G9]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/tests/test_task_input_identity.py#L58-L182
[G10]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/library.py#L90-L181
[G11]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/docs/SETUP.md#L7-L58
[G12]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/docs/SETUP.md#L112-L149
[G13]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/docs/EXPERIMENTS.md#L87-L122
[G14]: https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/schedule.py#L551-L595
[D1]: ../docs/QUY-TRINH-TEST.md#L161-L188
[D2]: ../harness/README.md#L14-L28
[D3]: ../benchmarks/agent/KET-QUA-CHAY-LAP-20261214.md#L1-L24
[D4]: ../harness/guard/agent-guard.mjs#L44-L67
[D5]: ../harness/proxy.py#L292-L344
[D6]: ../harness/skill_tools.py#L184-L255
[D7]: ../benchmarks/agent/trial.py#L30-L94
[D8]: ../benchmarks/agent/cases.py#L114-L153
[D9]: ../benchmarks/agent/metrics.py#L33-L76
[D10]: ../benchmarks/agent/trial_report.py#L29-L63
[D11]: ../results/published/pilot-20261214/trial.jsonl
[D12]: ../results/published/pilot-20261214/REPORT.md
[D13]: ../results/published/pilot-20261214/workflows/REPORT.md
[D14]: ../results/published/pilot-20261214/README.md
[D15]: ../benchmarks/agent/overlay-guard.yml
[D16]: ../benchmarks/agent/eval_run.py#L462-L514
[D17]: ../benchmarks/agent/trial_report.py#L148-L183
[D18]: ../harness/SYSTEM.md
[D19]: ../benchmarks/agent/overlay-base.yml
[D20]: ../run_bench.py#L99-L124
[P1]: https://arxiv.org/abs/2610.14224
[P2]: https://arxiv.org/pdf/2610.14224#page=8
[P3]: https://arxiv.org/pdf/2610.14224#page=9
[P4]: https://arxiv.org/pdf/2610.14224#page=10
[P5]: https://arxiv.org/pdf/2610.14224#page=29
