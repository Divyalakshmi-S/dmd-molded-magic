from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from subprocess import Popen, DEVNULL
import os, socket, time, json, urllib.request
ROOT=Path(__file__).resolve().parents[1]
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port=sock.getsockname()[1]
url=f"http://127.0.0.1:{port}"
server=Popen(["python","preview_server.py"],cwd=ROOT,env={**os.environ,"PORT":str(port),"DMD_REVIEW_PASSWORD":"test-only-secret"},stdout=DEVNULL,stderr=DEVNULL)
results=[]
def record(name, fn):
    try: fn();results.append({"case":name,"status":"PASS"})
    except Exception as e: results.append({"case":name,"status":"FAIL","error":str(e)[:1000]})
def overflow(p):
    assert p.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1")
try:
    for i in range(40):
        try:
            with urllib.request.urlopen(url+"/health",timeout=1) as r: assert r.status==200
            break
        except OSError: time.sleep(.25)
    with sync_playwright() as pw:
        b=pw.chromium.launch(headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        for width in [320,360,390,412,768,1024,1440]:
            def public(width=width):
                p=b.new_page(viewport={"width":width,"height":900})
                errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
                p.add_init_script("""localStorage.setItem('dmd-preview-v2-public-demo-products',JSON.stringify([{name:'Stale mock product'}]));localStorage.setItem('dmd-preview-v2-public-demo-orders',JSON.stringify([{id:'stale-mock-order'}]));""")
                p.goto(url);expect(p.locator("#products")).to_contain_text("coming soon");expect(p.locator(".product")).to_have_count(0)
                expect(p.locator(".brand-logo")).to_be_visible();expect(p.locator(".promo-video")).to_have_count(1)
                overflow(p)
                p.evaluate("go('cart')");expect(p.get_by_text("Your cart is empty.")).to_be_visible();expect(p.locator("#checkout")).to_have_count(0)
                p.evaluate("go('account')");expect(p.locator("#login")).to_have_count(0);expect(p.locator("#register")).to_have_count(0)
                assert not errors,errors
                p.close()
            record(f"Public empty state {width}px",public)
        def auth():
            c=b.new_context()
            r=c.request.get(url+"/review")
            assert r.status==401
            c.close()
        record("Unauthenticated review rejected",auth)
        for width in [320,390,768,1440]:
            def admin(width=width):
                p=b.new_page(viewport={"width":width,"height":900},http_credentials={"username":"review","password":"test-only-secret"})
                errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
                p.add_init_script("""localStorage.setItem('dmd-preview-v2-review-demo-products',JSON.stringify([{name:'Stale mock product'}]));""")
                p.goto(url+"/review");expect(p.get_by_role("heading",name="Business overview")).to_be_visible()
                expect(p.locator(".launch-status")).to_be_visible();overflow(p)
                for tab in ["Products","Orders","Analytics","Materials","Expenses","Accounts","Settings","Audit","Stall billing"]:
                    if width<=850:p.locator(".mobile-seller-menu").click()
                    p.locator(".sidebar button").get_by_text(tab,exact=True).click()
                    expect(p.locator(".launch-status")).to_be_visible()
                    overflow(p)
                    assert p.locator("#adminbody").get_by_text("Stale mock product").count()==0
                assert not errors,errors
                p.close()
            record(f"Protected admin empty states {width}px",admin)
        b.close()
finally:
    server.terminate()
    server.wait(timeout=5)
    (ROOT/"review"/"results.json").write_text(json.dumps(results,indent=2))
    print(json.dumps(results,indent=2))
raise SystemExit(not results or any(x["status"]=="FAIL" for x in results))
