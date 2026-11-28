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
        # Confirmed public business support channels.
        old_footer = '<footer class="footer"><div class="wrap row between"><div><strong>DMD Molded Magic</strong><p class="sub">Pick. Paint. Play!</p></div><a href="#" data-act="account">My orders</a></div></footer>'
        new_footer = ('<footer class="footer"><div class="wrap support-footer">'
                      '<div><strong>DMD Molded Magic</strong><p class="sub">Bring your own toys to life!</p><a href="#" data-act="account">My orders</a></div>'
                      '<section class="support-block" id="contact" aria-label="Customer support"><strong>Contact &amp; support</strong>'
                      '<p class="sub">Questions about painting kits, orders or delivery? Get in touch.</p>'
                      '<div class="support-links"><a href="mailto:moldedmagic.dmd@gmail.com">Email: moldedmagic.dmd@gmail.com</a>'
                      '<a href="https://www.instagram.com/moldedmagic.dmd/" target="_blank" rel="noopener noreferrer">Instagram: @moldedmagic.dmd</a><a href="tel:+918344971599">Call: +91 83449 71599</a></div>'
                      '</section></div></footer>')
        html = html.replace(old_footer, new_footer, 1)
        support_css = ".support-footer{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.5fr);gap:24px;align-items:start}.support-links{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}.support-links a{display:inline-flex;align-items:center;min-height:44px;padding:8px 12px;border:1px solid #a9c8b8;border-radius:9px;color:#fff;text-decoration:none;overflow-wrap:anywhere;max-width:100%;min-width:0}.support-block{min-width:0}.support-footer>div>a{display:inline-flex;align-items:center;min-height:44px}.support-links a:hover,.support-links a:focus-visible{background:#386650}@media(max-width:600px){.support-footer{grid-template-columns:minmax(0,1fr);gap:18px}.support-links{flex-direction:column;align-items:flex-start}}"
        html = html.replace("</style></head>", support_css + "</style></head>", 1)
        self.send_page(200, html.encode("utf-8"), "text/html; charset=utf-8")

    do_HEAD = do_GET

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "10000"))), Handler).serve_forever()
