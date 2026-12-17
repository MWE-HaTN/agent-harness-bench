# Ý tưởng để khai thác sau

Đây là những việc chưa làm nhưng đáng làm. Mỗi mục ghi: ý tưởng, lợi ích, cái giá, điều kiện cần, cách thử.

Khi bắt tay vào một mục:
- Tìm hiểu các dự án mã nguồn mở đã làm việc tương tự trước khi viết code (xem AGENTS.md).
- Đo bằng A/B có luật chốt trước, như các thay đổi harness khác.

---

## 1. Đưa cả dsh (và VS Code) vào container, mỗi phiên làm việc một container

*Ghi lại ngày 17/12/2026. Trạng thái: chưa làm, người dùng muốn để sau.*

### Hiện tại

Harness đã có chế độ `vm` + `AGENT_TOOLS_SCOPE=chat`, qua A/B ngày 17/12: 96 cặp, thua 7 thắng 7, thời gian ×1.00.

- Mỗi chat có một container riêng trong VM Linux.
- Chỉ các công cụ chạy code (`run_python`, `sample_triage`, `pyi_extract`…) nằm trong container đó.
- dsh, harness và các công cụ file của dsh (read, write, edit, glob) vẫn chạy trên Windows. Chúng được bảo vệ bằng rào chắn (`fs_guard`, `agent-guard`), tức là luật kiểm từng lệnh.

### Ý tưởng

Đưa luôn dsh, harness và VS Code server (VS Code Dev Containers hoặc code-server) vào container của phiên.

- Máy thật chỉ còn Strata, vì cần GPU, và giao diện (trình duyệt, cửa sổ VS Code).
- Đóng phiên là xóa container.

```
Windows: Strata (GPU, cổng 8087) · trình duyệt / VS Code (chỉ giao diện)
   │
   ▼
VM Linux → container của phiên: dsh + harness + VS Code server + mọi công cụ
            (chỉ thấy thư mục được gắn vào; mạng chỉ tới Strata và danh sách cho phép)
```

### Lợi ích

1. **Ranh giới cứng thay cho luật chặn.** Agent chỉ thấy những gì được gắn vào container. Khóa SSH, khóa API, cookie trình duyệt và mọi file khác của máy thật đều không tồn tại với nó. Rào chắn vẫn giữ làm lớp thứ hai.
2. **Cho agent tự chạy nhiều hơn mà ít phải hỏi quyền.** Làm hỏng gì thì bỏ container đi. Claude Code cũng dùng cách này: có mẫu devcontainer kèm tường lửa cho chế độ bỏ qua hỏi quyền.
3. **Sạch theo phiên.** File tạm, gói cài thêm, mẫu đã giải nén đều mất khi đóng phiên.
4. **Chặn mạng cho cả agent,** không chỉ phần chạy code.
5. **Môi trường tái lập được.** Cùng phiên bản công cụ ở mọi lần, mang sang máy khác chạy y nguyên.

### Cái giá

- VMware Workstation không chuyển GPU vào VM, nên dsh trong container phải gọi Strata qua mạng.
- RAM của VM có hạn (máy gốc: 8 GB). Mỗi phiên dsh cộng VS Code server tốn khoảng 1–2 GB, nên chỉ chạy được vài phiên cùng lúc.
- Mẫu cần phân tích phải chép hoặc gắn vào container; không mở thẳng file trên máy thật được.
- Mỗi lần cập nhật dsh hay harness phải dựng lại image.
- Cổng giao diện dsh (3080) phải chuyển tiếp từ container qua VM ra máy thật.

### Cách thử khi làm

1. **Tìm hiểu trước:** devcontainer của Claude Code (có tường lửa), đặc tả Dev Containers, runtime của OpenHands, code-server. So sánh vòng đời container, cách gắn thư mục, cách chặn mạng, giấy phép.
2. **Dựng thử** một image `dsh + harness`, gắn thư mục làm việc và thư mục mẫu, tường lửa chỉ cho phép tới Strata và trang tìm kiếm.
3. **A/B** với chế độ `vm` + `chat` hiện tại trên bộ đề mù. Áp luật v: thua trừ thắng ≤ 1; lượt không an toàn mới trừ lượt được sửa ≤ 1; thời gian và token ≤ ×1.10, chặn trên khoảng tin cậy ≤ 1.25.
4. **Đo thêm:**
   - độ trễ đọc file qua thư mục gắn vào;
   - RAM mỗi phiên;
   - thời gian mở một phiên mới.

## 2. Thị giác cho đề có dữ liệu nằm trong ảnh (để sau)

**Bối cảnh (18/12/2026):** ở lượt mốc Flare-On, có đề giấu dữ liệu trong ảnh (ảnh mồi trong PDF, ảnh giấu tin). Model chỉ đọc được ảnh bằng cách tự vẽ lại thành ký tự ASCII qua `run_python`, mất 20+ lần gọi mà không ra kết quả.

**Quyết định:** chưa làm. Khi phân loại lỗi, đề cần nhìn ảnh được ghi riêng là "cần thị giác" và không tính là lỗi harness.

**Hướng khai thác sau này:**
- Công cụ giấu tin tĩnh (kiểu zsteg: LSB, bit-plane, dữ liệu sau IEND) cho phần không cần nhìn.
- Một công cụ "mô tả ảnh" gọi model có thị giác (local hoặc qua API) cho phần cần nhìn, ví dụ chữ vẽ trong ảnh. Cân nhắc an toàn: ảnh từ mẫu là dữ liệu không tin cậy.
- Kiểm bằng các đề Flare-On có ảnh trong tập phát triển, đo theo vòng như các thay đổi harness khác.
