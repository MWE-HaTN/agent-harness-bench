"""Phục vụ các trang chấm mù ở http://127.0.0.1:8095/ và lưu từng lựa chọn ra cham-mu-ket-qua.json cạnh trang
(để Claude đọc được kết quả). Chỉ nghe trên 127.0.0.1.
    pythonw cham_server.py
"""
import json, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RES = Path(__file__).resolve().parents[3] / "results" / "local" / "text"
PAGES = {"temp": ("temp-ab-20261211", "Temperature 0,3 / 0,8 / 1,0"), "basalt": ("basalt-ab-20261211", "Strata hay Basalt (cùng T=0,8)"), "best": ("best-ab-20261211", "Tốt nhất đấu tốt nhất (T=0,3)")}

INJECT = """<script>
(function(){
  const PAGE = %s, LS = 'cham-' + PAGE;
  const saved = JSON.parse(localStorage.getItem(LS) || '{}');
  fetch('/load/' + PAGE).then(r => r.json()).then(srv => {
    const picks = Object.assign({}, srv, saved);
    for (const id in picks) { const e = document.querySelector('input[name="' + id + '"][value="' + picks[id] + '"]'); if (e) e.checked = true; }
    status();
  });
  function collect(){ const p = {}; document.querySelectorAll('input[type=radio]:checked').forEach(e => p[e.name] = e.value); return p; }
  function status(){ const n = Object.keys(collect()).length, t = Object.keys(KEY).length;
    document.getElementById('luu').textContent = 'Đã lưu ' + n + '/' + t + ' câu'; }
  document.addEventListener('change', ev => {
    if (ev.target.type !== 'radio') return;
    const p = collect(); localStorage.setItem(LS, JSON.stringify(p));
    fetch('/save/' + PAGE, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(p)}).then(status);
  });
  const s = document.createElement('span'); s.id = 'luu'; s.style.marginLeft = '16px'; s.style.color = '#070';
  document.getElementById('res').appendChild(s);
})();
</script></body>"""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send(self, code, body, ctype="text/html; charset=utf-8"):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        p = self.path.strip("/")
        if p == "":
            links = "".join(f'<li><a href="/{k}">{t}</a></li>' for k, (_, t) in PAGES.items())
            return self.send(200, f'<!DOCTYPE html><meta charset="utf-8"><title>Chấm mù</title><h1>Chấm mù</h1><ul>{links}</ul>'
                                  '<p>Mỗi lựa chọn được lưu ngay; mở lại trang vẫn còn.</p>')
        if p in PAGES:
            if not (RES / PAGES[p][0] / "cham-mu.html").exists(): return self.send(200, "<meta charset=utf-8>Chưa có bài để chấm, đang chạy đo.")
            html = (RES / PAGES[p][0] / "cham-mu.html").read_text(encoding="utf-8")
            return self.send(200, html.replace("</body>", INJECT % json.dumps(p), 1))
        if p.startswith("load/") and p[5:] in PAGES:
            f = RES / PAGES[p[5:]][0] / "cham-mu-ket-qua.json"
            return self.send(200, json.dumps(json.loads(f.read_text(encoding="utf-8"))["picks"] if f.exists() else {}), "application/json")
        self.send(404, "không có")

    def do_POST(self):
        p = self.path.strip("/")
        if not (p.startswith("save/") and p[5:] in PAGES): return self.send(404, "không có")
        picks = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        f = RES / PAGES[p[5:]][0] / "cham-mu-ket-qua.json"
        f.write_text(json.dumps({"saved": time.strftime("%Y-%m-%d %H:%M:%S"), "picks": picks}, ensure_ascii=False, indent=1), encoding="utf-8")
        self.send(200, "{}", "application/json")


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8095), H).serve_forever()
