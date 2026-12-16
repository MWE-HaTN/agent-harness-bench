"""Bộ chèn seed cho A/A, A/B có seed cố định (giảm nhiễu bằng số ngẫu nhiên chung).

URL: http://127.0.0.1:<cổng>/seed/<cổng proxy nhánh>/<khóa>/v1/...  -> thêm "seed" vào thân POST rồi chuyển tới proxy nhánh.
Seed = hash(khóa, thứ tự yêu cầu POST của khóa đó). Hai nhánh dùng cùng khóa (đề + lượt) nên yêu cầu thứ k của mỗi nhánh có cùng seed.
Bộ đếm tính riêng theo (nhánh, khóa) để hai nhánh chạy lần lượt vẫn khớp nhau.
"""
import hashlib, http.client, json, threading
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

COUNT = defaultdict(int)
STATS = defaultdict(int)
LOCK = threading.Lock()


def seed_for(key, k):
    return int.from_bytes(hashlib.sha256(f"{key}#{k}".encode()).digest()[:4], "big") % 2_000_000_000 + 1


class Seed(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _forward(self, method):
        try:
            _, _, port, key, rest = self.path.split("/", 4)
            port = int(port)
        except ValueError:
            self.send_error(400, "bad seed path"); return
        path = "/" + rest
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)) if method == "POST" else None
        if body and path.endswith("/chat/completions"):
            try:
                j = json.loads(body)
                with LOCK:
                    COUNT[(port, key)] += 1
                    k = COUNT[(port, key)]
                j["seed"] = seed_for(key, k)
                body = json.dumps(j).encode()
                STATS["seeded"] += 1
            except Exception:
                STATS["bad-json"] += 1
        hdr = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length", "connection", "accept-encoding")}
        if body is not None:
            hdr["Content-Length"] = str(len(body))
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=3600)
        try:
            c.request(method, path, body=body, headers=hdr)
            r = c.getresponse()
            self.send_response(r.status)
            for k, v in r.getheaders():
                if k.lower() not in ("transfer-encoding", "content-length", "connection"):
                    self.send_header(k, v)
            self.send_header("Connection", "close")
            self.end_headers()
            while True:
                chunk = r.read1(65536)
                if not chunk:
                    break
                self.wfile.write(chunk); self.wfile.flush()
        except Exception as e:
            STATS["upstream-error"] += 1
            try:
                self.send_error(502, str(e)[:200])
            except Exception:
                pass
        finally:
            c.close()
            self.close_connection = True

    def do_POST(self):
        self._forward("POST")

    def do_GET(self):
        self._forward("GET")


def start(port=8095):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Seed)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
