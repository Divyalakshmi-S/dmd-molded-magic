"""DMD design review server. No real accounts, orders or payments."""
import base64
import hmac
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent / "review"
PASSWORD = os.environ.get("DMD_REVIEW_PASSWORD", "")

class Handler(BaseHTTPRequestHandler):
    def send_page(self, status, body, content_type="text/plain; charset=utf-8", authenticate=False):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: 'self' blob:; connect-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'")
        if authenticate:
            self.send_header("WWW-Authenticate", 'Basic realm="DMD private design review", charset="UTF-8"')
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def authorized(self):
        if not PASSWORD:
            return False
        expected = "Basic " + base64.b64encode(("review:" + PASSWORD).encode()).decode()
        return hmac.compare_digest(self.headers.get("Authorization", "").encode(), expected.encode())

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/health":
            return self.send_page(200, b"OK")
        if path in ("/review", "/review/"):
            if not self.authorized():
                return self.send_page(401, b"Private design review. Sign in with your review credentials.", authenticate=True)
            file = ROOT / "demo.html"
        elif path == "/":
            file = ROOT / "storefront.html"
        else:
            return self.send_page(404, b"Not found")
        html = file.read_text(encoding="utf-8")
        css = (ROOT / "responsive.css").read_text(encoding="utf-8")
        js = (ROOT / "review-fixes.js").read_text(encoding="utf-8")
        marker = "load().catch(x=>{main.textContent=x.message});\n</script>"
        if marker not in html or "</style></head>" not in html:
            return self.send_page(500, b"Preview template could not be loaded.")
        html = html.replace("</style></head>", css + "</style></head>", 1)
        html = html.replace(marker, js + "\n" + marker, 1)
        self.send_page(200, html.encode("utf-8"), "text/html; charset=utf-8")

    do_HEAD = do_GET

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "10000"))), Handler).serve_forever()
