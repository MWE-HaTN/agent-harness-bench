"""Bảng thông số kỹ thuật (mục 4 trong ảnh) từ header GGUF + cấu hình hằng ngày + kết quả đo đã có -> <out>/spec.json

    python -X utf8 kpi_spec.py <out>
"""
import json, os, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; B = HERE.parents[1]; KIT = B.parent
V = Path(os.environ.get("STRATA_DIR", KIT.parent / "Strata-v2"))
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
g = json.loads(subprocess.run([sys.executable, "-X", "utf8", str(HERE / "gguf_spec.py"), str(B / "text/models/Qwen4-35B-A3B-abliterated-Mix-33G.gguf")],
                              capture_output=True, text=True, encoding="utf-8").stdout)
cfg = json.loads((KIT / "configs/strata-qwen4.json").read_text(encoding="utf-8")); a = cfg["args"]
arg = lambda k: a[a.index(k) + 1] if k in a else None
eng = json.loads((V / Path(cfg["exe"].replace("\\", "/")).parent.name / "BUILD.json").read_text(encoding="utf-8"))["version"]   # thư mục engine lấy từ cấu hình
ctx = int(arg("--max-context")); bt = lambda x: f"{x / 1e9:.1f} tỷ"
compute = g["params_total"] - g["params_embedding_tables"]
spec = {
 "Context Window": f"{ctx:,} token đang dùng (YaRN ×{arg('--rope-scale')}); model gốc huấn luyện 262.144, metadata GGUF ghi {g['context_length_train']:,} (cần YaRN ×4)",
 "Max Input Tokens": f"≈ {ctx:,} trừ số token ra đã đặt; prompt vượt cửa sổ thì bị từ chối (HTTP 400), không cắt ngầm",
 "Max Output Tokens": "Không có trần riêng: bỏ trống max_tokens = phần còn lại của cửa sổ; prompt + max_tokens vượt thì server tự hạ max_tokens",
 "Max Reasoning Tokens": "Không có ngân sách suy nghĩ riêng (reasoning_budget_tokens = 0), dùng chung max_tokens; đã gặp tới ~28K token suy nghĩ cho 1 đề",
 "Knowledge Cutoff": "Không ghi trong metadata GGUF, nhà phát hành không công bố trong file → chưa xác định",
 "Parameters": f"{bt(compute)} trọng số tính toán (\"35B\") + {bt(g['params_embedding_tables'])} bảng tra embedding theo lớp (PLE) = {bt(g['params_total'])} trong file",
 "Active Parameters": f"≈ {bt(g['params_active_excl_embedding'])} / token ({g['expert_used_count']}/{g['expert_count']} expert, chưa tính bảng tra) → \"A3B\"",
 "Architecture": f"MoE ({g['architecture']}), {g['block_count'] - 1} lớp + 1 lớp MTP, {g['expert_count']} expert, chiều ẩn {g['embedding_length']}",
 "Quantization": f"GGUF trộn, TB {g['avg_bits_per_weight']} bit/trọng số: " + ", ".join(f"{k} {v}%" for k, v in g["quant_mix_pct"].items() if v >= 0.5)
                 + f" · KV cache {arg('--kv')}",
 "Model Version": f"Qwen4-35B-A3B abliterated (Mix-33G, pack Orca trunk40) · Strata engine {eng} · MTP qwen4-unsloth-rt-1207 · spec {arg('--spec')} / min-p {arg('--spec-min-p')}",
 "Reasoning Effort": "none / low / medium / high / xhigh; proxy 8088 tự chọn (mặc định high); đo 09/12: xhigh = high (21/30 = 21/30)",
 "Giấy phép": str(g.get("license")),
}
(out / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(spec, ensure_ascii=False, indent=1))
