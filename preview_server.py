"""DMD design review server. No real accounts, orders or payments."""
import base64
import hmac
import os
import re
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
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: 'self' blob:; media-src 'self'; connect-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'")
        if authenticate:
            self.send_header("WWW-Authenticate", 'Basic realm="DMD private design review", charset="UTF-8"')
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def serve_media(self, file, mime):
        if not file.is_file():
            return self.send_page(404, b"Not found")
        data = file.read_bytes()
        total = len(data)
        start, end = 0, total - 1
        status = 200
        header = self.headers.get("Range")
        if header:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
            valid = bool(match and (match[1] or match[2]))
            if valid:
                if not match[1]:
                    n = int(match[2])
                    start = max(0, total - n)
                    valid = n > 0
                else:
                    start = int(match[1])
                    end = min(end, int(match[2])) if match[2] else end
                valid = valid and 0 <= start <= end < total
            if not valid:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{total}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            status = 206
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "public, max-age=86400")
        self.send_header("X-Content-Type-Options", "nosniff")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data[start:end + 1])

    def authorized(self):
        if not PASSWORD:
            return False
        expected = "Basic " + base64.b64encode(("review:" + PASSWORD).encode()).decode()
        return hmac.compare_digest(self.headers.get("Authorization", "").encode(), expected.encode())

    def do_GET(self):
        path = urlsplit(self.path).path
        media = {
            "/media/logo.webp": ("logo.webp", "image/webp"),
            "/media/product.webp": ("product.webp", "image/webp"),
            "/media/promo.mp4": ("promo.mp4", "video/mp4"),
        }
        if path in media:
            filename, mime = media[path]
            return self.serve_media(ROOT / "media" / filename, mime)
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
        # Use the supplied brand artwork, not the temporary icon.
        html = html.replace('<span class="mark">✿</span>', '<img class="brand-logo" src="/media/logo.webp" alt="" width="64" height="64">', 1)
        html = html.replace("</title>", '</title><link rel="icon" type="image/webp" href="/media/logo.webp">', 1)
        html = html.replace('<div class="wrap support-footer"><div><strong>', '<div class="wrap support-footer"><div><img class="footer-logo" src="/media/logo.webp" alt="DMD Molded Magic teddy bear logo" width="80" height="80" loading="lazy"><strong>', 1)
        # Replace only the shop hero image; the rest of the catalogue stays intact.
        html = re.sub(r'(<div class="hero-img"><img src=")[^"]+(" alt=")[^"]+(")', r'\g<1>/media/product.webp\g<2>DMD dinosaur painting kit with two paint colours, brush and colouring ideas card\g<3>', html, count=1)
        html = html.replace('<section class="how">', '<section class="promo-section" aria-labelledby="promo-title"><div class="promo-copy"><span class="eyebrow">Meet our characters</span><h2 id="promo-title">Meet Bamboo Boo!</h2><p>Discover a little world of creativity. Pick your favourite figure, paint it your way and bring your own toys to life.</p><p class="sub">Watch our 15-second promotional reel.</p></div><video class="promo-video" controls playsinline preload="none" poster="/media/product.webp" aria-label="DMD Molded Magic promotional reel"><source src="/media/promo.mp4" type="video/mp4"><a href="/media/promo.mp4">Watch the promotional video</a></video></section><section class="how">', 1)
        brand_css = ".brand-logo{width:64px;height:64px;object-fit:contain;flex:none;border-radius:12px}.brand{gap:10px;min-width:0}.brand>span{min-width:0}.nav .wrap{min-height:82px}.footer-logo{display:block;width:80px;height:80px;object-fit:contain;margin-bottom:10px;border-radius:12px}.hero-img{background:#f2dfce;min-height:0;aspect-ratio:1/1}.hero-img img{object-fit:contain}.hero-img .tag{left:12px;bottom:12px;font-size:.8rem}.promo-section{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,280px);gap:30px;align-items:center;background:#f9ecec;border:1px solid #ecd6db;border-radius:24px;margin:32px 0;padding:clamp(18px,4vw,36px)}.promo-copy{display:grid;gap:12px;min-width:0}.promo-copy h2{color:#71364d}.promo-video{display:block;width:100%;max-width:280px;aspect-ratio:9/16;background:#30242a;border-radius:16px;object-fit:contain;justify-self:center}@media(max-width:600px){.brand-logo{width:52px;height:52px}.nav .wrap{min-height:64px}.brand{font-size:1rem;gap:8px}.brand small{font-size:.55rem;letter-spacing:.035em}.hero .hero-img{min-height:0;aspect-ratio:1/1}.promo-section{grid-template-columns:minmax(0,1fr);gap:16px}.promo-video{max-width:260px}.footer-logo{width:68px;height:68px}}"
        html = html.replace("</style></head>", brand_css + "</style></head>", 1)
        self.send_page(200, html.encode("utf-8"), "text/html; charset=utf-8")

    do_HEAD = do_GET

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "10000"))), Handler).serve_forever()
