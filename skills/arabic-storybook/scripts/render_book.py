#!/usr/bin/env python3
'''Offline picture-book PDF: Python stdlib and a local Chromium.'''
import argparse
import base64
from hashlib import sha256
from html import escape
import json
import math
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata

ROOT = Path(__file__).resolve().parent.parent
LANG = 'arq-Arab-DZ'
MIB = 1024**2
DEFAULT_PAGE_SIZE = 'a4-portrait'
PAGE_SIZES = {
    'a4-portrait': (210, 297),
    'a4-landscape': (297, 210),
    'a5-portrait': (148, 210),
    'square': (200, 200),
}


def chrome_path(explicit=None):
    explicit = explicit or os.getenv('ARABIC_STORYBOOK_CHROME')
    if explicit:
        if not shutil.which(explicit):
            raise ValueError(f'Browser not executable: {explicit}')
        return shutil.which(explicit)
    for cmd in ('chromium','chromium-browser','google-chrome','google-chrome-stable'):
        if found := shutil.which(cmd):
            return found
    cache = Path(os.getenv('PLAYWRIGHT_BROWSERS_PATH', str(Path.home()/'.cache/ms-playwright')))
    candidates = [Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')]
    candidates += sorted(cache.glob('chromium-*/chrome-linux*/chrome'), reverse=True)
    candidates += sorted(cache.glob('chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'), reverse=True)
    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    raise ValueError('Install Chromium/Chrome or specify --chrome /absolute/path/to/chrome')


def text(x, field, arabic=False):
    if not isinstance(x, str) or not x.strip() or len(x) > 2000:
        raise ValueError(f'{field}: expected nonempty text (<= 2000 chars)')
    x = unicodedata.normalize('NFC', x.strip())
    for c in x:
        n = ord(c)
        if (unicodedata.category(c) in {'Cc','Cf','Cs'} and c not in '\t\n') or 0xFB50 <= n <= 0xFDFF or 0xFE70 <= n <= 0xFEFF or n == 0xFFFD:
            raise ValueError(f'{field}: unexpected formatting/presentation character U+{n:04X}')
    if arabic and not any('ARABIC LETTER' in unicodedata.name(c, '') for c in x):
        raise ValueError(f'{field}: expected Arabic-script Darija')
    return x


def load_book(path, draft):
    if path.stat().st_size > 2*MIB:
        raise ValueError('manifest size limit exceeded')
    book = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(book, dict):
        raise ValueError('book manifest must be an object')
    for key in ('title_ko','title_ar'):
        book[key] = text(book.get(key), key, key.endswith('_ar'))
    if 'trim_mm' in book:
        if 'page_size' in book:
            raise ValueError('choose one of page_size and trim_mm')
        trim = book['trim_mm']
        if not isinstance(trim, list) or len(trim) != 2 or any(type(x) not in (int,float) or not 100 <= x <= 400 for x in trim):
            raise ValueError('trim_mm: [width,height], each in 100–400 mm')
    else:
        preset = book.get('page_size', DEFAULT_PAGE_SIZE)
        if not isinstance(preset, str) or preset not in PAGE_SIZES:
            raise ValueError('page_size: choose ' + ', '.join(PAGE_SIZES))
        book['trim_mm'] = list(PAGE_SIZES[preset])
    review = book.get('review')
    if not isinstance(review, dict):
        raise ValueError('missing review object')
    issues = review.get('blocking_uncertainties')
    if not isinstance(issues, list) or not all(isinstance(x,str) and x.strip() for x in issues):
        raise ValueError('review.blocking_uncertainties must be a list of nonempty strings (or [])')
    if review.get('darija') not in ('pending','self-checked','native-reviewed') or review.get('visual') not in ('pending','checked'):
        raise ValueError('invalid review status')
    if not draft and (issues or review['darija'] == 'pending' or review['visual'] != 'checked'):
        raise ValueError('review incomplete; resolve uncertainties and inspect language/art or use --draft')
    pages = book.get('pages')
    if not isinstance(pages, list) or not 3 <= len(pages) <= 62:
        raise ValueError('expected front, 1–60 body pages, and back')
    total = 0
    for i,p in enumerate(pages):
        pid,kind = ('front','front') if i == 0 else ('back','back') if i == len(pages)-1 else (f'p{i:02}','body')
        if not isinstance(p,dict) or p.get('id') != pid or p.get('kind') != kind:
            raise ValueError(f'page {i+1}: expected {pid}/{kind}')
        for key in ('ko','ar','alt_ko'):
            p[key] = text(p.get(key), f'{pid}.{key}', key == 'ar')
        if not i and (p['ko'],p['ar']) != (book['title_ko'],book['title_ar']):
            raise ValueError('front titles must match title_ko/title_ar')
        p['fit'] = p.get('fit','contain')
        if p['fit'] not in ('contain','cover'):
            raise ValueError(f'{pid}: fit must be contain or cover')
        img = p.get('image')
        if img is None and draft:
            p['uri'],p['image_sha256'] = None,None
            continue
        if not isinstance(img,str) or not img or ':' in img or '\\' in img or Path(img).is_absolute() or '..' in Path(img).parts:
            raise ValueError(f'{pid}: image must be a project-relative path')
        file = (path.parent/img).resolve()
        if not file.is_relative_to(path.parent) or not file.is_file():
            raise ValueError(f'{pid}: image missing or outside project: {img}')
        size = file.stat().st_size
        total += size
        if size > 25*MIB or total > 150*MIB:
            raise ValueError(f'{pid}: image/book size limit exceeded')
        raw = file.read_bytes()
        ext = file.suffix.lower()
        if raw.startswith(b'\x89PNG\r\n\x1a\n') and ext == '.png':
            mime = 'png'
        elif raw.startswith(b'\xff\xd8\xff') and ext in ('.jpg','.jpeg'):
            mime = 'jpeg'
        elif raw[:4] == b'RIFF' and raw[8:12] == b'WEBP' and ext == '.webp':
            mime = 'webp'
        else:
            raise ValueError(f'{pid}: invalid or mismatched PNG/JPEG/WebP')
        p['uri'] = f'data:image/{mime};base64,' + base64.b64encode(raw).decode('ascii')
        p['image_sha256'] = sha256(raw).hexdigest()
    return book


def html_for(book,draft):
    w,h = book['trim_mm']
    font = min(22.0,max(13.0,min(w,h)*.09))
    css = (ROOT/'templates/book.css').read_text(encoding='utf-8')
    for key,val in dict(W=w,H=h,BAND=round(max(36,h*.29),2),KO=font,AR=round(font*1.22,2),KOTITLE=round(font*1.30,2),ARTITLE=round(font*1.52,2)).items():
        css = css.replace(f'__{key}__',str(val))
    sections = []
    for i,p in enumerate(book['pages']):
        art = f'''<img class="art {p['fit']}" src="{p['uri']}" alt="{escape(p['alt_ko'])}">''' if p['uri'] else '<div class="art placeholder">삽화 미제작</div>'
        folio = str(i) if p['kind'] == 'body' else ''
        mark = '<span class="draftmark">검토용 · DRAFT</span>' if draft else ''
        sections.append(f'''<section class="sheet {p['kind']}" id="{p['id']}">{art}
<div class="caption"><p class="line ko" lang="ko" dir="ltr">{escape(p['ko'])}</p>
<p class="line ar" lang="{LANG}" dir="rtl">{escape(p['ar'])}</p></div>
<div class="footer" lang="ko" dir="ltr">{folio}{mark}</div></section>''')
    return f'''<!doctype html><html lang="ko" dir="ltr"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
<title>{escape(book['title_ko'])} · {escape(book['title_ar'])}</title><style>{css}</style></head>
<body>{chr(10).join(sections)}</body></html>'''


class Chrome:
    '''A fresh, private Chromium profile and null-delimited CDP pipes (no port).'''
    def __init__(self,exe,job):
        a,self.tx = os.pipe()
        self.rx,b = os.pipe()
        self.buf,self.n = bytearray(),0
        env = {k:v for k,v in os.environ.items() if k in {'HOME','PATH','LANG','LC_ALL','TMPDIR','XDG_CACHE_HOME','XDG_CONFIG_HOME','XDG_RUNTIME_DIR','LD_LIBRARY_PATH','FONTCONFIG_PATH','FONTCONFIG_FILE'}}
        try:
            self.proc = subprocess.Popen(['bash','-c','i=$1; o=$2; shift 2; exec "$@" 3<&"$i" 4>&"$o"','storybook',str(a),str(b),exe,
                '--headless=new','--remote-debugging-pipe','--no-first-run','--no-default-browser-check',
                '--disable-background-networking','--disable-sync','--disable-gpu','--host-resolver-rules=MAP * ~NOTFOUND',
                f'--user-data-dir={job / "chrome"}','about:blank'], env=env, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, pass_fds=(a,b))
        except OSError:
            os.close(self.tx)
            os.close(self.rx)
            raise
        finally:
            os.close(a)
            os.close(b)
        try:
            target = self.call('Target.createTarget',{'url':'about:blank'})['targetId']
            self.session = self.call('Target.attachToTarget',{'targetId':target,'flatten':True})['sessionId']
        except Exception:
            self.close()
            raise

    def close(self):
        os.close(self.tx)
        os.close(self.rx)
        for action in (lambda: None,self.proc.terminate,self.proc.kill):
            if self.proc.poll() is not None:
                break
            action()
            try:
                self.proc.wait(timeout=4)
                break
            except subprocess.TimeoutExpired:
                pass

    def call(self,method,params=None,page=False,timeout=45):
        self.n += 1
        message = dict(id=self.n,method=method,params=params or {})
        if page:
            message['sessionId'] = self.session
        payload = memoryview(json.dumps(message).encode() + b'\0')
        while payload:
            payload = payload[os.write(self.tx,payload):]
        end = time.monotonic()+timeout
        while True:
            zero = self.buf.find(0)
            if zero >= 0:
                row = json.loads(self.buf[:zero])
                del self.buf[:zero+1]
                if row.get('id') == self.n:
                    if 'error' in row:
                        raise ValueError(f'Chromium {method}: {row["error"].get("message")}')
                    return row.get('result',{})
                continue
            left = end-time.monotonic()
            if left <= 0 or not select.select([self.rx],[],[],left)[0]:
                raise ValueError(f'Chromium timed out: {method}')
            chunk = os.read(self.rx,65536)
            if not chunk:
                raise ValueError(f'Chromium exited before {method}; check executable and browser sandbox')
            self.buf.extend(chunk)

    def page(self,method,params=None,timeout=45):
        return self.call(method,params,page=True,timeout=timeout)

    def js(self,expr,await_promise=False):
        result = self.page('Runtime.evaluate',dict(expression=expr,awaitPromise=await_promise,returnByValue=True))
        if 'exceptionDetails' in result:
            raise ValueError('Chromium layout inspection failed')
        return result['result'].get('value')


AUDIT = r'''
Array.from(document.querySelectorAll('.sheet')).map(s => {
  const a=s.querySelector('.art'), c=s.querySelector('.caption');
  const cb=c.getBoundingClientRect(), ab=a.getBoundingClientRect(), f=s.querySelector('.footer').getBoundingClientRect();
  return {id:s.id, image_ok:a.tagName!=='IMG'||(a.complete && a.naturalWidth>0),
    image_px:[a.naturalWidth||0,a.naturalHeight||0],
    overflow:c.scrollHeight>c.clientHeight+1||ab.bottom>cb.top+1||cb.bottom>f.top+1,
    blocks:Array.from(c.querySelectorAll('.line')).map(p=>{
      const r=new Range();r.selectNodeContents(p);
      const b=p.getBoundingClientRect(), rs=Array.from(r.getClientRects());
      return {lang:p.lang, dir:getComputedStyle(p).direction, text:p.textContent, line_rects:rs.length,
        overflow:p.scrollWidth>p.clientWidth+1||rs.some(x=>x.left<b.left-1||x.right>b.right+1||x.top<cb.top-1||x.bottom>cb.bottom+1)};
    })};
})
'''


def render(exe,book,job,draft):
    html = job/'book.html'
    html.write_text(html_for(book,draft),encoding='utf-8')
    proofs = job/'proofs'
    proofs.mkdir()
    c = Chrome(exe,job)
    try:
        w,h = book['trim_mm']
        c.page('Emulation.setDeviceMetricsOverride',dict(width=math.ceil(w*96/25.4)+4,height=math.ceil(h*96/25.4)+4,deviceScaleFactor=1,mobile=False))
        c.page('Emulation.setEmulatedMedia',{'media':'print'})
        c.page('Page.navigate',{'url':html.as_uri()})
        deadline = time.monotonic()+20
        while not c.js(f'location.href === {json.dumps(html.as_uri())} && document.readyState === "complete"'):
            if time.monotonic() >= deadline:
                raise ValueError('HTML failed to load')
            time.sleep(.05)
        c.js('document.fonts.ready.then(() => true)',True)
        audit = c.js(AUDIT)
        if len(audit) != len(book['pages']):
            raise ValueError('HTML page count differs from manifest')
        c.page('DOM.enable')
        c.page('CSS.enable')
        root = c.page('DOM.getDocument')['root']['nodeId']
        for got,p in zip(audit,book['pages']):
            pid = p['id']
            if got['id'] != pid or not got['image_ok'] or got['overflow'] or any(x['overflow'] or not x['line_rects'] for x in got['blocks']):
                raise ValueError(f'{pid}: image decode failure or text/layout overflow; review content/trim')
            if [(x['lang'],x['dir']) for x in got['blocks']] != [('ko','ltr'),(LANG,'rtl')] or [x.pop('text') for x in got['blocks']] != [p['ko'],p['ar']]:
                raise ValueError(f'{pid}: bidi/text validation failed')
            for block,cls in zip(got['blocks'],('ko','ar')):
                node = c.page('DOM.querySelector',dict(nodeId=root,selector=f'#{pid} .{cls}'))['nodeId']
                fonts = c.page('CSS.getPlatformFontsForNode',dict(nodeId=node))['fonts']
                if not fonts or any(re.search(r'LastResort|AdobeBlank',x['familyName'],re.I) for x in fonts):
                    raise ValueError(f'{pid}.{cls}: no usable fonts')
                block['fonts'] = [dict(family=x['familyName'],glyphs=x['glyphCount']) for x in fonts]
            got['image_sha256'] = p['image_sha256']
            got['text_sha256'] = {k:sha256(p[k].encode()).hexdigest() for k in ('ko','ar')}
            box = c.js(f'''(() => {{const b=document.getElementById('{pid}').getBoundingClientRect();return {{x:b.x+scrollX,y:b.y+scrollY,width:b.width,height:b.height,scale:1}}}})()''')
            snap = c.page('Page.captureScreenshot',dict(format='png',captureBeyondViewport=True,clip=box))
            (proofs/f'{pid}.png').write_bytes(base64.b64decode(snap['data']))
        result = c.page('Page.printToPDF',dict(printBackground=True,displayHeaderFooter=False,preferCSSPageSize=True,
            marginTop=0,marginBottom=0,marginLeft=0,marginRight=0),timeout=90)
    finally:
        c.close()
    pdf = base64.b64decode(result['data'])
    count = len(re.findall(rb'(?m)^\s*<<\s*/Type\s*/Page\b',pdf))
    if not pdf.startswith(b'%PDF-') or count != len(audit):
        raise ValueError(f'PDF page count invalid: expected {len(audit)}, found {count}')
    filename = 'book-draft.pdf' if draft else 'book.pdf'
    (job/filename).write_bytes(pdf)
    report = dict(mode='draft' if draft else 'production',trim_mm=book['trim_mm'],body_pages=count-2,pdf_pages=count,
        pdf_sha256=sha256(pdf).hexdigest(),review_as_declared=book['review'],pages=audit)
    (job/'preflight.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return filename


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('manifest',type=Path,nargs='?')
    cli.add_argument('-o','--output',type=Path,help='new output directory; never overwrites')
    cli.add_argument('--chrome')
    cli.add_argument('--doctor',action='store_true')
    cli.add_argument('--draft',action='store_true',help='watermark; null images and pending review allowed')
    args = cli.parse_args()
    try:
        exe = chrome_path(args.chrome)
        if args.doctor:
            print(exe,flush=True)
            subprocess.run([exe,'--version'],timeout=10,check=True)
            return 0
        if not args.manifest or not args.output:
            cli.error('manifest and --output required (unless --doctor)')
        target = args.output.absolute()
        if os.path.lexists(target):
            raise ValueError(f'output already exists; use a new version: {target}')
        book = load_book(args.manifest.resolve(strict=True),args.draft)
        target.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.storybook-',dir=target.parent) as scratch:
            job = Path(scratch)
            name = render(exe,book,job,args.draft)
            target.mkdir()
            for item in ('book.html','proofs','preflight.json',name):
                (job/item).rename(target/item)
        print(target/name)
        return 0
    except (OSError,ValueError,TypeError,subprocess.SubprocessError) as err:
        print(f'arabic-storybook: {err}',file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
