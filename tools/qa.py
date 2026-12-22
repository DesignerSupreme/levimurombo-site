"""Smoke test for levimurombo.space. Run from the repo root before every push:

    python3 tools/qa.py

Checks: every image and film exists and has a size and a description, em dashes, house style
(no gradients, eyebrows, stray lines, banned fonts), contrast from the colour tokens,
no third-party requests, page errors, failed requests, horizontal overflow at 1440 / 768 / 390 px,
a small phone and a phone on its side, headline and buttons above the fold, all seven stage states,
every project name opens the right case study with working pictures and closes again,
list hover, films, the material switch, phone menu, 44 px tap targets, keyboard focus,
reduced motion, no WebGL, the support pages, and the project brief flow.
Exits with code 1 if anything fails. Screenshots go to tools/out/.
"""
import asyncio, json, os, re, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'tools', 'out')
os.makedirs(OUT, exist_ok=True)
PORT = 8791
fails = []


def check(ok, label):
    print(('PASS  ' if ok else 'FAIL  ') + label, flush=True)
    if not ok:
        fails.append(label)


# ---------- static checks ----------
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
refs = set(re.findall(r"""(?:src|href|poster)=["'](img/[^"']+)["']""", html))


def table(name):
    return json.JSONDecoder().raw_decode(html, re.search(r'var %s=' % name, html).end())[0]


cases, dims, alts, states = table('C'), table('DIM'), table('ALT'), table('S')
for c in cases.values():
    refs.add('img/%s.webp' % c['p'])
    for m in c['img']:
        refs |= {'img/%s.mp4' % m[0], 'img/%s.jpg' % m[1]} if len(m) > 1 else {'img/%s.webp' % m[0]}
refs |= {'img/%s.webp' % st[side][0] for st in states[1:] for side in ('d', 'm')}
missing = sorted(r for r in refs if not os.path.exists(os.path.join(ROOT, r)))
check(len(refs) > 100 and not missing, 'all %d image and film references resolve %s' % (len(refs), missing[:5] or ''))
nometa = [m[0] for c in cases.values() for m in c['img'] if m[0] not in dims or not alts.get(m[0])]
check(len(cases) == 22 and not nometa, '22 case studies, every picture has a size and a description %s' % (nometa[:5] or ''))
nosize = [t[:80] for t in re.findall(r'<img [^>]*>', re.sub(r'<dialog.*?</dialog>|<script>.*?</script>', '', html, flags=re.S)) if 'width=' not in t or 'alt=' not in t]
check(not nosize, 'every image tag has dimensions and alt text %s' % (nosize[:2] or ''))
STYLE = {'gradient': r'(?:linear|radial|conic)-gradient', 'uppercase text': r'text-transform:\s*uppercase', 'thick side line': r'border-(?:left|inline-start):\s*[3-9]px',
         'web font service': r'fonts\.googleapis|fonts\.gstatic', 'common font': r'"(?:Inter|Roboto|Poppins|Montserrat|Instrument Serif|Instrument Sans|Big Shoulders Display|JetBrains Mono)"', 'middot': '\u00b7'}
for extra in ('index.html', 'brief.html', 'cv.html', 'clients.html', '404.html', 'api/brief.js'):
    txt = open(os.path.join(ROOT, extra), encoding='utf-8').read()
    check(chr(0x2014) not in txt, 'no em dashes in %s' % extra)
    if extra.endswith('.html'):
        check(txt.lstrip().lower().startswith('<!doctype html>'), '%s is a full document' % extra)
        found = [k for k, r in STYLE.items() if re.search(r, txt)]
        check(not found, '%s follows the house style %s' % (extra, found or ''))
check('href="brief.html"' in html, 'contact section links to the project brief')


def lum(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]


def ratio(a, b):
    a, b = sorted((lum(a), lum(b)), reverse=True)
    return (a + .05) / (b + .05)


tok = dict(re.findall(r'--([a-z-]+):\s*(#[0-9A-Fa-f]{6})', html))
pairs = [('text', 'bg'), ('text', 'surface'), ('muted', 'bg'), ('muted', 'surface'), ('on-text', 'text')]
rat = {'%s on %s' % p: round(ratio(tok[p[0]], tok[p[1]]), 1) for p in pairs}
check(min(rat.values()) >= 4.5, 'every text colour passes WCAG AA %s' % rat)

# ---------- browser checks ----------
try:
    from playwright.async_api import async_playwright
except ImportError:
    print('Playwright not installed: pip install playwright && playwright install chromium')
    sys.exit(1)

srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '-d', ROOT],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
URL = 'http://localhost:%d/index.html' % PORT
GL = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']


async def launch(p):
    try:
        return await p.chromium.launch(args=GL)
    except Exception:
        return await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=GL)


GOTO = "k=>{const st=document.getElementById('top'),v=document.querySelector('.view');scrollTo(0,k*(st.offsetHeight-v.offsetHeight)/6)}"
FOLD = "[...document.querySelectorAll('.b-home .btns a,.b-home .lead')].filter(a=>a.offsetHeight).every(a=>{const r=a.getBoundingClientRect();return r.top>0&&r.bottom<=innerHeight&&r.right<=innerWidth&&r.left>=0})"
SMALL = """[...document.querySelectorAll('a,button')].filter(a=>a.offsetHeight&&getComputedStyle(a).visibility!=='hidden'&&!a.matches('.skip')&&!a.closest('dialog:not([open])')).map(a=>[a.textContent.trim().slice(0,20),Math.round(a.getBoundingClientRect().width),Math.round(a.getBoundingClientRect().height)]).filter(a=>a[2]<44||a[1]<44)"""


async def settle(pg, js, ms=25000):
    try:
        await pg.wait_for_function(js, timeout=ms)
        return True
    except Exception:
        return False


async def main():
    async with async_playwright() as p:
        b = await launch(p)
        for w, h, mob in [(1440, 900, False), (768, 1024, True), (390, 844, True), (360, 640, True), (844, 390, True)]:
            pg = await b.new_page(viewport={'width': w, 'height': h}, is_mobile=mob, has_touch=mob)
            size = '%dx%d' % (w, h)
            errs, bad, away = [], [], []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('response', lambda r: bad.append(r.url) if r.status >= 400 else None)
            pg.on('request', lambda r: away.append(r.url) if not r.url.startswith(('http://localhost', 'data:', 'blob:')) else None)
            await pg.goto(URL)
            up = await settle(pg, "LEVI.state().on[0]===1&&document.querySelector('.b-home').classList.contains('on')")
            await pg.wait_for_timeout(2500)
            await pg.screenshot(path=os.path.join(OUT, 'hero-%s.png' % size))
            check(up and await pg.evaluate(FOLD), '%s headline is painted, intro and buttons are above the fold' % size)
            if mob:
                small = await pg.evaluate(SMALL)
                check(not small, '%s every link and button is at least 44 by 44 px %s' % (size, small[:4] or ''))
            H = await pg.evaluate('document.documentElement.scrollHeight')
            sw = []
            for f in (.05, .3, .55, .75, .9, 1):
                await pg.evaluate('window.scrollTo(0,%d)' % int(f * H))
                await pg.wait_for_timeout(500)
                sw.append(await pg.evaluate('document.documentElement.scrollWidth'))
            check(max(sw) <= w, '%s no horizontal overflow (max scrollWidth %d)' % (size, max(sw)))
            out = await pg.evaluate("[...document.querySelectorAll('.reach a,.reach button,.foot a,.rows .n,.jobs td,.about h2,.end h2')].filter(e=>{const r=e.getBoundingClientRect();return r.right>innerWidth||r.left<0||e.scrollWidth>e.clientWidth+2&&e.clientWidth>0}).map(e=>e.textContent.slice(0,30))")
            check(not out, '%s no text runs off the screen %s' % (size, out[:3] or ''))
            if (w, h) in ((1440, 900), (390, 844)):
                turned = []
                for k in range(7):
                    await pg.evaluate(GOTO, k)
                    ok = await settle(pg, "LEVI.state().cur===%d&&LEVI.state().on[%d]===1&&document.querySelectorAll('.sl')[%d].classList.contains('on')" % (k, k, k))
                    if ok and k:
                        await pg.wait_for_timeout(700)
                        ok = await pg.evaluate("k=>{const r=document.querySelectorAll('.sl')[k].querySelector('.card').getBoundingClientRect();return r.top>60&&r.bottom<=innerHeight}", k)
                    turned.append(ok)
                    await pg.screenshot(path=os.path.join(OUT, 'stage-%s-%d.png' % (size, k)))
                check(all(turned), '%s all seven states load their picture and show their card %s' % (size, turned if not all(turned) else ''))
            if w == 390:
                await pg.evaluate('scrollTo(0,0)')
                await pg.wait_for_timeout(800)
                await pg.click('.menu-b')
                n = await pg.locator('#menu a:visible').count()
                await pg.screenshot(path=os.path.join(OUT, 'menu.png'))
                await pg.click('#menu a[href="#about"]')
                near = await settle(pg, "Math.abs(document.getElementById('about').getBoundingClientRect().top)<120", 9000)
                check(n == 6 and near, 'phone menu opens and takes you to a section')
            if w == 1440:
                for vw, vh in ((1440, 900), (1366, 660)):
                    await pg.set_viewport_size({'width': vw, 'height': vh})
                    await pg.evaluate('window.scrollTo(0,0)')
                    await settle(pg, "document.querySelector('.b-home').classList.contains('on')")
                    await pg.wait_for_timeout(900)
                    check(await pg.evaluate(FOLD), 'headline and buttons fit above the fold at %dx%d' % (vw, vh))
                await pg.set_viewport_size({'width': w, 'height': h})
                cta = await pg.evaluate("[...document.querySelectorAll('.b-home .btns a')].map(a=>a.getAttribute('href'))")
                check('#contact' in cta and 'cv.html' in cta, 'hero has Start a project and View CV %s' % cta)
                feat = await pg.evaluate("[...document.querySelectorAll('.card a')].map(a=>a.hash.slice(1))")
                check(len(feat) == 6 and feat[0] == states[1]['k'] and all(k in cases for k in feat), 'six featured projects, expo stands first %s' % feat)
                keys = await pg.evaluate("[...document.querySelectorAll('.rows a')].map(a=>a.hash.slice(1))")
                broke = []
                for k in keys:
                    await pg.evaluate("k=>document.querySelector('.rows a[href=\"#'+k+'\"]').click()", k)
                    ok = await settle(pg, "location.hash==='#%s'&&document.getElementById('case').classList.contains('set')" % k, 8000)
                    await pg.evaluate("document.querySelectorAll('.c-g img').forEach(i=>i.loading='eager')")
                    ok = ok and await settle(pg, "[...document.querySelectorAll('.c-g img')].every(i=>i.complete&&i.naturalWidth>0&&i.alt)", 12000)
                    ok = ok and await pg.evaluate("k=>document.getElementById('case-t').textContent.length>2&&document.querySelector('.doc').scrollWidth<=innerWidth", k)
                    await pg.keyboard.press('Escape')
                    ok = ok and await settle(pg, "!document.getElementById('case').open&&location.hash===''", 8000)
                    if not ok:
                        broke.append(k)
                check(len(keys) == 22 and not broke, 'all 22 names open their case study, load every picture and close on Escape %s' % (broke or ''))
                await pg.evaluate("document.querySelector('.rows').scrollIntoView()")
                await pg.wait_for_timeout(1200)
                await pg.hover('.rows a[href="#jaha"]')
                lit = await settle(pg, "LEVI.state().hot==='jaha'&&LEVI.state().po>.9", 15000)
                await pg.screenshot(path=os.path.join(OUT, 'list-hover.png'))
                check(lit, 'pointing at a project name shows its picture and the liquid reflects it')
                await pg.mouse.move(5, 5)
                await pg.evaluate("document.querySelector('.film button').scrollIntoView({block:'center'})")
                quiet = await pg.evaluate("[...document.querySelectorAll('.film video')].every(v=>v.preload==='none'&&v.networkState!==2)")
                nf = await pg.locator('.film video').count()
                await pg.wait_for_timeout(600)
                await pg.hover('.film button')
                played = await settle(pg, "document.querySelector('.film video').currentTime>.1", 9000)
                check(quiet and played and nf == 6, 'six films stay unloaded until you point at one, then it plays')
                await pg.evaluate('scrollTo(0,0)')
                await settle(pg, "LEVI.state().cur===0")
                got = []
                for m, js in (('glass', 'LEVI.state().fin[1]>.9'), ('chrome', 'LEVI.state().fin[0]>.85'), ('ink', 'LEVI.state().fin[0]<.12')):
                    await pg.click('.nav [data-m=%s]' % m)
                    got.append(await settle(pg, js, 15000) and await pg.get_attribute('.nav [data-m=%s]' % m, 'aria-pressed') == 'true')
                    await pg.screenshot(path=os.path.join(OUT, 'material-%s.png' % m))
                check(all(got), 'the material switch turns the liquid to glass, chrome and ink %s' % (got if not all(got) else ''))
                await pg.goto(URL)
                await pg.wait_for_timeout(1200)
                ring = []
                for _ in range(8):
                    await pg.keyboard.press('Tab')
                    ring.append(await pg.evaluate("(()=>{const e=document.activeElement,s=getComputedStyle(e);return s.outlineStyle!=='none'&&parseFloat(s.outlineWidth)>=2&&e.getBoundingClientRect().height>0})()"))
                check(all(ring), 'keyboard focus is visible on every stop %s' % (ring if not all(ring) else ''))
                await pg.goto('about:blank')
                await pg.goto(URL + '#nhaka')
                deep = await settle(pg, "document.getElementById('case').classList.contains('set')", 9000)
                await pg.evaluate("(()=>{const d=document.querySelector('.doc'),s=document.querySelector('.seq');d.scrollTo(0,s.offsetTop+s.offsetHeight*.3)})()")
                part = await settle(pg, "document.querySelector('.seq li.on')", 15000)
                await pg.wait_for_timeout(1500)
                await pg.screenshot(path=os.path.join(OUT, 'nhaka.png'))
                check(deep and part, 'a direct link opens NHAKA and scrolling takes the watch apart')
            check(not errs, '%s no page errors %s' % (size, errs[:2] or ''))
            check(not bad, '%s no failed requests %s' % (size, bad[:3] or ''))
            check(not away, '%s no third-party requests %s' % (size, away[:3] or ''))
            await pg.close()

        ctx = await b.new_context(viewport={'width': 1440, 'height': 900}, reduced_motion='reduce')
        pg = await ctx.new_page()
        await pg.goto(URL)
        ok = await settle(pg, "LEVI.state().on[0]===1")
        await pg.evaluate(GOTO, 2)
        ok = ok and await settle(pg, "LEVI.state().P===2&&LEVI.state().on[2]===1")
        await pg.wait_for_timeout(2500)
        one = await pg.evaluate("JSON.stringify(LEVI.state().pose)")
        await pg.wait_for_timeout(700)
        rest = one == await pg.evaluate("JSON.stringify(LEVI.state().pose)") and not await pg.evaluate("LEVI.state().run")
        await pg.screenshot(path=os.path.join(OUT, 'reduced-motion.png'))
        check(ok and rest, 'reduced motion: projects cut straight across and the liquid holds still')
        await ctx.close()

        ctx = await b.new_context(viewport={'width': 1440, 'height': 900})
        await ctx.add_init_script("const g=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t){return t==='webgl2'?null:g.apply(this,arguments)}")
        pg = await ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL)
        await pg.wait_for_timeout(1500)
        flat = await pg.evaluate("[document.documentElement.classList.contains('nogl'),document.querySelectorAll('.sl>img').length,document.querySelector('h1').offsetHeight>80,document.documentElement.scrollWidth<=innerWidth]")
        await pg.screenshot(path=os.path.join(OUT, 'no-webgl.png'))
        check(flat == [True, 6, True, True] and not errs, 'no WebGL: headline and all six featured pictures still show %s %s' % (flat, errs[:1] or ''))
        await ctx.close()

        for w, h, mob in [(1440, 900, False), (390, 844, True)]:
            res = []
            for f in ('cv.html', 'clients.html', '404.html'):
                pg = await b.new_page(viewport={'width': w, 'height': h}, is_mobile=mob, has_touch=mob)
                errs = []
                pg.on('pageerror', lambda e: errs.append(str(e)))
                pg.on('response', lambda r: errs.append(r.url) if r.status >= 400 else None)
                await pg.goto('http://localhost:%d/%s' % (PORT, f))
                await pg.wait_for_timeout(700)
                await pg.screenshot(path=os.path.join(OUT, '%s-%d.png' % (f[:-5], w)))
                await pg.mouse.wheel(4000, 0)
                await pg.wait_for_timeout(200)
                res.append(not errs and await pg.evaluate("scrollX===0&&document.fonts.check('430 20px Unbounded')"))
                await pg.close()
            check(all(res), '%dpx CV, client handover and 404 load clean with no sideways scroll %s' % (w, res if not all(res) else ''))

        # Project brief: loads clean, blocks an empty step, walks to review, posts a valid payload.
        for w, h, mob in [(1440, 900, False), (390, 844, True)]:
            pg = await b.new_page(viewport={'width': w, 'height': h}, is_mobile=mob, has_touch=mob)
            errs, got = [], {}
            pg.on('pageerror', lambda e: errs.append(str(e)))
            async def fake(route):
                got['body'] = route.request.post_data
                await route.fulfill(status=200, body='{"ok":true}', content_type='application/json')
            await pg.route('**/api/brief', fake)
            await pg.goto('http://localhost:%d/brief.html' % PORT)
            await pg.wait_for_timeout(500)
            await pg.click('#next')
            blocked = await pg.locator('.f.bad').count() >= 2
            await pg.fill('#f-name', 'QA Test'); await pg.fill('#f-email', 'qa@example.com'); await pg.click('#next')
            await pg.click('.card[data-o="logo"]'); await pg.fill('#f-brandName', 'QA Brand'); await pg.fill('#f-what', 'Testing'); await pg.click('#next')
            await pg.click('[data-r="logoKind"][data-o="Brand new"]'); await pg.click('#next')
            await pg.click('#next')
            on_review = (await pg.inner_text('#sh')).strip().lower() == 'review'
            sw = await pg.evaluate('document.documentElement.scrollWidth')
            await pg.wait_for_timeout(3600)
            await pg.click('#next'); await pg.wait_for_timeout(800)
            sent = '"QA Brand"' in got.get('body', '') and await pg.locator('.result').count() == 1
            check(blocked and on_review and sent, '%dpx brief: required fields enforced, reaches review, sends' % w)
            check(sw <= w and not errs, '%dpx brief: no overflow or page errors %s' % (w, errs[:2] or ''))
            await pg.evaluate('try{localStorage.clear()}catch(e){}')
            await pg.close()
        await b.close()

try:
    asyncio.run(main())
finally:
    srv.terminate()

print('\n%d check(s) failed' % len(fails) if fails else '\nAll checks passed')
sys.exit(1 if fails else 0)
