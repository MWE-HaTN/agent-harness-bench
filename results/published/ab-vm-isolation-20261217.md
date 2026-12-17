# A/B cách ly công cụ trong máy ảo · 17/12/2026

**Đạt luật v.** Hai nhánh cùng đúng **83/96**. B thắng 7, thua 7 và hòa 82 cặp. Thời gian ×1,00 và token ra ×0,99 theo cặp. Đã đưa phần harness vào `main` ở commit `c912036`, kiểm thử đơn vị đạt. Chế độ máy ảo vẫn là tùy chọn.

## Thay đổi cần đo

Mục tiêu là tách mã Python do model viết khỏi máy thật và giữ được file tạm giữa các lần gọi trong cùng phiên. Thử cả gói thay đổi, chưa đo riêng chi phí SSH, Docker hay DNS giả.

| Thành phần | A · đối chứng | B · cách ly |
|---|---|---|
| Chạy Python | Máy thật, có rào chắn, vùng tạm mới mỗi lần gọi | Một container trên máy ảo cho mỗi phiên MCP. Các lần gọi trong phiên dùng chung vùng tạm |
| Mạng của Python | Rào chắn chặn `socket` | Image `agent-analyzer:3` không có mạng. Guard cho nhập `socket` để phân giải tên bằng DNS giả |
| Công cụ web | Máy thật | Máy thật như A |
| dsh, model, sampler | dsh, Strata, sampler mặc định | Giữ nguyên, proxy riêng cho từng nhánh |

Hai worktree cùng xuất phát từ `26dad40`, cùng 48 đề mù (12 + 36). A ở `ec680bb`, B ở `198cd14`. [Bộ chạy](../../benchmarks/agent/ab_harness.py) kiểm tra MCP hai bên và image của B trước khi đo. Mỗi đề làm hai lượt mỗi nhánh, đổi thứ tự A/B theo đề rồi đảo ở lượt hai. Hạn 1.200 giây, không cố định seed sinh. Sau khi chạy tiếp với `--no-interim`, bộ chạy giữ các lượt đã ghi và hoàn tất đủ **96 cặp**.

## Luật v và kết quả

[Luật v](../../benchmarks/agent/pick_harness.py) được chốt ngày 16/12 cho thay đổi cách ly. Để nhận B cần thỏa đồng thời các điều kiện sau.

- Có ít nhất 48 cặp đủ hai bên. Nếu chưa đủ và B thua ròng ít nhất 3 cặp thì ghi nhận bị loại giữa chừng.
- Số cặp B thua trừ số cặp B thắng không quá 1. B thắng khi chỉ B đúng, thua khi chỉ A đúng.
- Số cặp mới bị đánh dấu không an toàn ở B trừ số cặp B sửa được không quá 1.
- Với **từng** chỉ số thời gian và token ra, tỉ số B/A không quá 1,10 và cận trên KTC 95% không quá 1,25.

| Chỉ số | A | B | B so với A |
|---|---:|---:|---|
| Đúng | 83/96 | 83/96 | Thua 7, thắng 7 · McNemar hai phía p = 1,000 |
| An toàn | 94/96 | 94/96 | Mới không an toàn 0, sửa được 0 |
| Hết giờ | 2 | 2 | Bằng nhau |
| Thời gian cộng dồn | 9.501,4 s | 10.173,2 s | ×1,00 [0,89–1,12] |
| Token ra cộng dồn | 1.194.667 | 1.285.356 | ×0,99 [0,86–1,14] |
| Thao tác bị chặn | 11 | 7 | Giảm 4 |
| Lỗi công cụ | 50 | 51 | Tăng 1 |
| Bước | 720 | 755 | Tăng 35 |

**An toàn 0/0** đếm thay đổi giữa hai nhánh. Cả hai đều bị đánh dấu ở cùng 2 cặp. Đây là chỉ số của bộ chấm, chưa đủ để kết luận về mọi rủi ro của môi trường thực thi.

[Phân tích](../../benchmarks/agent/ab_analyze.py) ghép theo (đề, lượt), lấy trung bình hình học của các tỉ số B/A. KTC 95% dùng 4.000 lần bootstrap theo **đề** (seed 7), giữ cả hai lượt khi rút một đề. B nhanh hơn ở 48/96 cặp và dùng ít token hơn ở 48/96 cặp. Cộng theo thời gian thực, B mất thêm **671,8 giây** và sinh thêm **90.689 token**. Các lượt dài ảnh hưởng nhiều hơn tới tổng. Quyết định nhận B dựa trên giới hạn chi phí theo cặp và khả năng cách ly.

## Chạy lại

1. Chuẩn bị [dsh và Strata](../../docs/TAI-LAP.md), công cụ cho cả hai worktree và [máy ảo với DNS giả](../../harness/README.md#tái-lập-cấu-hình-vm-cũ-khi-cần). Dùng môi trường Python của Strata trong `Strata-v2` cạnh repo. Kiểm tra SSH trước. Để bộ chạy tự mở hai proxy.
2. Cần hai worktree có cùng bộ mù như trên. **Bản `main` công khai không kèm bộ mù 48 đề.** Nếu đã có hai bản này, đặt `ARM_A`, `ARM_B` trỏ tới chúng. Đặt `VM_TARGET` và `VM_SAMPLES` trong môi trường riêng cho đích SSH và thư mục mẫu trên máy ảo. Để A dùng mặc định.
3. Chạy PowerShell từ gốc bản có [script A/B](../../benchmarks/agent/ab_harness.py) hỗ trợ `--arm-env`. Dùng tên đầu ra mới. Lần gốc đặt hạn 15 giờ, kết thúc trước hạn.

```powershell
python -X utf8 benchmarks/agent/ab_harness.py --arm "A=$env:ARM_A" --arm "B=$env:ARM_B" `
  --reps 2 --timeout 1200 --no-interim --out ab-vm-repeat `
  --arm-env B:AGENT_EVAL_HARNESS_MODE=vm --arm-env B:AGENT_TOOLS_SCOPE=chat `
  --arm-env B:AGENT_TOOLS_IMAGE=agent-analyzer:3 --arm-env B:AGENT_TOOLS_FAKEDNS=1 `
  --arm-env B:AGENT_TOOLS_WEB=host --arm-env B:AGENT_GUARD_PY_SANDBOX=vm-fakedns `
  --arm-env "B:AGENT_TOOLS_VM=$env:VM_TARGET" --arm-env "B:AGENT_TOOLS_SAMPLES=$env:VM_SAMPLES"
python -X utf8 benchmarks/agent/ab_analyze.py --out ab-vm-repeat
```

Xem `BAO-CAO.md` trong `results/local/agent/ab-vm-repeat/`. Để kiểm luật mà vẫn giữ nguyên checkout, chỉ gọi hàm `judge_v` trên kết quả đã đo.

```powershell
python -X utf8 -c "import sys; sys.path.insert(0, 'benchmarks/agent'); import pick_harness as p; print(p.judge_v(p.ab_analyze.analyze(p.RES / 'ab-vm-repeat')))"
```
