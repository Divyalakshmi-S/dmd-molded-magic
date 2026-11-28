from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from threading import Thread
import os,json
HERE=Path(__file__).resolve().parent
BASE=HERE
PATCH=(HERE/'review-fixes.js').read_text();CSS=(HERE/'responsive.css').read_text()
marker='load().catch(x=>{main.textContent=x.message});\n</script>'
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  kind='demo' if self.path.startswith('/review') else 'storefront'
  s=(BASE/f'{kind}.html').read_text();assert marker in s
  s=s.replace('</style></head>',CSS+'</style></head>',1).replace(marker,PATCH+'\n'+marker,1)
  self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers();self.wfile.write(s.encode())
 def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
results=[]
def check(name,fn):
 try: fn();results.append({'case':name,'status':'PASS'})
 except Exception as e: results.append({'case':name,'status':'FAIL','error':str(e)[:1000]})
def no_overflow(p):
 d=p.evaluate('''()=>[document.documentElement.scrollWidth,document.documentElement.clientWidth]''');assert d[0]<=d[1]+1,d
def page(b,w=390,h=844,private=False):
 p=b.new_page(viewport={'width':w,'height':h},has_touch=w<600,is_mobile=w<600);p.errs=[];p.on('pageerror',lambda e:p.errs.append(str(e)));p.goto(url+('/review' if private else '/'));expect(p.locator('.product')).to_have_count(6);return p
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
 for w,h in [(320,640),(360,800),(390,844),(412,915),(768,1024),(1024,768),(1440,900)]:
  def viewport(w=w,h=h):
   p=page(b,w,h);no_overflow(p);expect(p.locator('.product')).to_have_count(6);assert not p.errs,p.errs
   if w<600:expect(p.locator('.mobile-nav')).to_be_visible()
   if w==390:p.screenshot(path=str(HERE/'mobile-fixed.png'))
   p.close()
  check(f'Customer viewport {w}',viewport)
 def checkout():
  p=page(b);p.locator('[data-act=theme][data-id=Vehicles]').click();p.locator('#search').fill('Tanker');expect(p.locator('.product')).to_have_count(1);p.locator('[data-act=add]').click();p.locator('.mobile-nav [data-act=cart]').click();p.get_by_role('button',name='Increase quantity').click();expect(p.locator('.price').last).to_have_text('₹178');p.reload();p.locator('.mobile-nav [data-act=cart]').click();expect(p.locator('.qty b')).to_have_text('2');f=p.locator('#checkout')
  for n,v in [('name','Demo Customer'),('email','test@example.invalid'),('phone','1234567890'),('address','Fictional address for testing'),('pin','600001')]:f.locator(f'[name={n}]').fill(v)
  f.locator('input[type=checkbox]').check();f.get_by_role('button',name='Place demo order').click();expect(f.get_by_role('alert')).to_be_visible();f.locator('[name=phone]').fill('9999999999');f.get_by_role('button',name='Place demo order').click();expect(p.get_by_role('heading',name='Order details')).to_be_visible();no_overflow(p);p.reload();p.locator('.mobile-nav [data-act=account]').click();expect(p.locator('#guestorders button')).to_have_count(1);p.locator('#guestorders button').click();expect(p.get_by_role('heading',name='Order details')).to_be_visible();assert 'Fictional address' not in p.evaluate('JSON.stringify(localStorage)');assert not p.errs,p.errs;p.close()
 check('Mobile checkout, invalid phone, reload and order recovery',checkout)
 def stock():
  p=page(b);p.locator('[data-act=add][data-id=tanker]').click();p.locator('.mobile-nav [data-act=cart]').click();plus=p.get_by_role('button',name='Increase quantity')
  for _ in range(8):plus.click()
  expect(p.locator('.qty b')).to_have_text('9');expect(plus).to_be_disabled();expect(p.get_by_role('button',name='Decrease quantity')).to_be_enabled();assert not p.errs,p.errs;p.close()
 check('Stock cap and accessible quantity controls',stock)
 for w in [320,360,390,412,768,1440]:
  def admin(w=w):
   p=page(b,w,900,True);p.locator('[data-demo=Admin]').click();expect(p.locator('#toyranking')).to_be_visible();no_overflow(p);p.locator('#toysearch').fill('Panda');expect(p.locator('#toyranking')).to_contain_text('Panda')
   for tab in ['Products','Orders','Accounts','Stall billing']:
    if w<=850:p.locator('.mobile-seller-menu').click()
    p.locator('.sidebar button').get_by_text(tab,exact=True).click();no_overflow(p)
    if tab=='Products':p.get_by_role('button',name='Add product').click();expect(p.locator('#productform')).to_be_visible();no_overflow(p)
   if w==390:p.screenshot(path=str(HERE/'seller-fixed.png'))
   p.locator('[data-demo=User]').click();expect(p.get_by_role('heading',name='Business overview')).to_be_visible();assert p.locator('.sidebar [data-id=Analytics]').count()==0;no_overflow(p);assert not p.errs,p.errs;p.close()
  check(f'Admin and staff responsive {w}',admin)
 b.close()
server.shutdown();print(json.dumps(results,indent=2));(HERE/'results.json').write_text(json.dumps(results,indent=2));raise SystemExit(any(r['status']=='FAIL' for r in results))
