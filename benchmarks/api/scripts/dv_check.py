import sys; sys.stdout.reconfigure(encoding="utf-8")
import sys
sys.modules["_wmi"] = None
sys.path.insert(0, __import__("os").environ.get("STRATA_TOOLS", "Strata/terminal/tools"))  # thư mục terminal/tools của Strata (có strata_tokenizer.py)
from array import array
import strata_tokenizer as ST
tok = ST.Tokenizer.from_gguf(sys.argv[1])
ids = array("i"); ids.frombytes(open(sys.argv[2], "rb").read())
print("subset", len(ids), "first:", [tok.token_bytes(i).decode("utf-8", "replace") for i in ids[:40]])
print("mid:", [tok.token_bytes(i).decode("utf-8", "replace") for i in ids[30000:30030]])
s = "Xin chào, tôi muốn học pentest. def main(): return 0"
e = tok.encode(s); have = set(ids)
print("vi test:", [(tok.token_bytes(i).decode('utf-8','replace'), i in have) for i in e])
