"""Doku VT 2.12.0 – Kamera aus dem Eintrag heraus (Android-App), Update-Knopf der Web-App, Ansichtsmodus nach dem Verlassen.
Aufruf: python3 test_2120.py <ordner>
 1. App: Doku-Kamera aus „Neuer Eintrag“ und aus der Requisite – der Sucher ist wirklich durchsichtig (Bildpunkte geprüft),
    danach ist der Editor samt Foto wieder da; Blätter ÜBER der Kamera (Cue-Nummer) bleiben sichtbar
 2. Web-App: „Nach Update suchen“ – aktuell / neue Version installieren / Server nicht erreichbar / defektes Update
 3. Zurück zu den Veranstaltungen, Abgespielt, Cue-Listen → Ansichtsmodus; neue Veranstaltung öffnet weiter zum Bearbeiten"""
import asyncio, sys, http.server, threading, functools, os, json, io, shutil, tempfile
from PIL import Image
from playwright.async_api import async_playwright
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__)))
sys.argv = sys.argv[:1] + [ROOT]
CAP = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_2110.py'), encoding='utf-8').read().split('CAP = """')[1].split('"""')[0]
fails = []; ERRS = []
def ok(c, m):
    print(('OK   ' if c else 'FAIL ') + m, flush=True)
    if not c: fails.append(m)

def serve(folder):
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
        def end_headers(self):
            self.send_header('Cache-Control', 'max-age=600')        # wie GitHub Pages
            super().end_headers()
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=folder))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, f'http://127.0.0.1:{s.server_address[1]}/index.html'

async def page(b, url, native=False, sw='block', theme=None):
    ctx = await b.new_context(viewport={'width': 412, 'height': 915}, service_workers=sw, permissions=['camera'], locale='de-DE', timezone_id='Europe/Berlin')
    if native: await ctx.add_init_script(CAP)
    await ctx.route('https://api.github.com/**', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps({'tag_name': 'v0.0.1', 'assets': []})))
    p = await ctx.new_page()
    p.on('pageerror', lambda e: ERRS.append(str(e)[:300]))
    p.on('console', lambda m: ERRS.append('console: ' + m.text[:300]) if m.type == 'error' else None)
    await p.goto(url); await started(p)
    await p.evaluate("Settings.set({demoOnFirstStart:false})")
    if theme: await p.evaluate(f"Settings.set({{theme:'{theme}'}})"); await p.reload(); await started(p)
    return ctx, p
async def started(p): await p.wait_for_function('window.Boot && Boot.started', timeout=30000)
toasts = "document.getElementById('toasts').innerText"

async def sucher(p):
    """Anteil durchsichtiger Bildpunkte im Sucher und außerhalb (nur dort, wo der Sucher ist, darf die native Kamera durchscheinen)"""
    r = await p.evaluate("(() => { const v = document.querySelector('.cam .vf'), r = v.getBoundingClientRect(); return [r.left + v.clientLeft, r.top + v.clientTop, v.clientWidth, v.clientHeight]; })()")
    im = Image.open(io.BytesIO(await p.screenshot(omit_background=True))).convert('RGBA').getchannel('A')
    x, y, w, h = [round(v) for v in r]
    inn = im.crop((x + 2, y + 2, x + w - 2, y + h - 2)); d = list(inn.getdata())
    W, H = im.size; out = list(im.crop((0, 0, W, y - 10)).getdata()) + list(im.crop((0, y + h + 10, W, H)).getdata())
    return sum(1 for a in d if a < 80) / len(d), sum(1 for a in out if a < 250) / len(out)

async def main():
    srv, URL = serve(ROOT)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])
        for theme in (None, 'light', 'red'):
            print(f'--- 1. App: Kamera aus „Neuer Eintrag“ (Thema {theme or "dunkel"})')
            ctx, A = await page(b, URL, True, theme=theme)
            sid = await A.evaluate("Repo.createShow('Kameratest', ['L','T','B','R'], '', {}).then(s => s.id)")
            await A.evaluate(f"Settings.set({{depts:['L','T','B','R'], burst:true}}); App.go('#/show/{sid}')"); await A.wait_for_timeout(300)
            await A.evaluate("App.state.edit = true; App.render()")
            for abt in ('L', 'R'):
                await A.evaluate(f"Editor.open({{showId:'{sid}', abt:'{abt}'}}); 1"); await A.wait_for_timeout(400)
                await A.evaluate("[...document.querySelectorAll('[data-editor] button')].find(x => /^Foto( 1)?$|Foto aufnehmen|Foto hinzu/.test(x.textContent.trim())).click()")
                await A.wait_for_function("window.__running === true", timeout=10000); await A.wait_for_timeout(500)
                i, o = await sucher(A)
                ok(i > .9, f'{abt}: Sucher frei, Kamerabild zu sehen ({i:.0%} durchsichtig)')
                ok(o == 0, f'{abt}: rundherum deckend ({o:.1%} durchsichtig)')
                await A.click('.cam .shutter'); await A.wait_for_timeout(900)
                if await A.evaluate("!!document.querySelector('.cam')"): await A.click('.cam [data-a=done]')
                await A.wait_for_function("window.__running === false", timeout=10000); await A.wait_for_timeout(500)
                r = await A.evaluate("(() => { const e = document.querySelector('[data-editor]'); return [!!e, e && getComputedStyle(e).visibility, e && e.querySelectorAll('img').length > 0]; })()")
                ok(r == [True, 'visible', True], f'{abt}: Editor mit Foto wieder da {r}')
                await A.evaluate("history.back()"); await A.wait_for_timeout(300)
                await A.evaluate("(() => { const x = [...document.querySelectorAll('.dialog button')].find(x => x.textContent.trim() === 'Verwerfen'); x && x.click(); })()"); await A.wait_for_timeout(400)
                ok(await A.evaluate("!document.querySelector('.scrim')"), f'{abt}: Editor geschlossen')
            if not theme:
                lid = await A.evaluate("Cues.createList({titel:'HP'}).then(l => l.id)")
                await A.evaluate(f"App.go('#/cue/{lid}')"); await A.wait_for_timeout(200); await A.evaluate("App.state.edit = true; App.render()")
                await A.click('[data-cact=cam]'); await A.wait_for_function("window.__running === true"); await A.wait_for_timeout(300)
                await A.click('.ccam .cnr'); await A.wait_for_timeout(300)
                r = await A.evaluate("(() => { const d = document.querySelector('.scrim.dlg'); return d && [getComputedStyle(d).visibility, document.elementFromPoint(206, d.querySelector('.dialog').getBoundingClientRect().top + 20).closest('.dialog') !== null]; })()")
                ok(r == ['visible', True], f'Dialog „Cue-Nummer“ über der Kamera bleibt sichtbar {r}')
            await ctx.close()

        print('--- 3. Ansichtsmodus nach dem Verlassen')
        ctx, W = await page(b, URL)
        ids = await W.evaluate("(async () => [(await Repo.createShow('Stück A', ['L'], '', {})).id, (await Repo.createShow('Stück B', ['L'], '', {})).id, (await Cues.createList({titel:'HP'})).id])()")
        ed = "[App.state.route, App.state.edit, document.documentElement.classList.contains('editing')]"
        for ziel in ('#/', '#/archiv', '#/cues'):
            await W.evaluate(f"App.go('#/show/{ids[0]}')"); await W.wait_for_timeout(250)
            await W.click('.modesw'); await W.wait_for_timeout(150)
            ok((await W.evaluate(ed))[1:] == [True, True], 'Stück A im Bearbeitungsmodus')
            await W.evaluate(f"App.go('{ziel}')"); await W.wait_for_timeout(250)
            await W.evaluate(f"App.go('#/show/{ids[1]}')"); await W.wait_for_timeout(250)
            r = await W.evaluate(ed); ok(r == ['show', False, False], f'über {ziel} zu Stück B → Ansicht {r}')
        await W.click('.modesw'); await W.go_back(); await W.wait_for_timeout(300)
        ok((await W.evaluate(ed))[1] is False, 'auch mit der Zurück-Geste')
        await W.evaluate(f"App.go('#/cue/{ids[2]}')"); await W.wait_for_timeout(200); await W.evaluate("App.state.edit = true; App.go('#/cues')"); await W.wait_for_timeout(200)
        await W.evaluate(f"App.go('#/cue/{ids[2]}')"); await W.wait_for_timeout(200)
        ok(await W.evaluate(ed) == ['cue', False, False], 'Cue-Liste öffnet ebenfalls in der Ansicht')
        # Abgleich/Neuzeichnen im Stück darf den Modus nicht zurücksetzen
        await W.evaluate(f"App.go('#/show/{ids[0]}')"); await W.wait_for_timeout(200); await W.click('.modesw'); await W.evaluate("App.render(true)")
        ok((await W.evaluate(ed))[1] is True, 'im selben Stück bleibt Bearbeiten an')
        await W.evaluate("App.go('#/')"); await W.wait_for_timeout(200)
        await W.click('.fab'); await W.wait_for_timeout(300); await W.locator('.scrim [placeholder*=Zauberfl]').fill('Stück C'); await W.click('.scrim [data-ok]'); await W.wait_for_timeout(900)
        r = await W.evaluate(ed); ok(r == ['show', True, True], f'neu angelegte Veranstaltung öffnet weiter zum Bearbeiten {r}')
        await ctx.close()

        print('--- 2. Web-App: Nach Update suchen')
        tmp = tempfile.mkdtemp(); names = ['index.html', 'sw.js', 'version.json', 'manifest.json', 'icon-192.png', 'icon-512.png', 'icon-maskable-512.png', 'apple-touch-icon.png']
        for f in names: shutil.copy(os.path.join(ROOT, f), tmp)
        cur = json.load(open(os.path.join(ROOT, 'version.json')))['version']
        def publish(v, kaputt=False):
            for f in ('index.html', 'sw.js', 'version.json'):
                t = open(os.path.join(ROOT, f), encoding='utf-8').read()
                t = t.replace(f"APP_VERSION = '{cur}'", f"APP_VERSION = '{v}'").replace(f"VERSION = '{cur}'", f"VERSION = '{v}'").replace(f'"version": "{cur}"', f'"version": "{v}"')
                if kaputt and f == 'sw.js': t = t.replace("'./manifest.json']", "'./gibtsnicht.json']")
                open(os.path.join(tmp, f), 'w', encoding='utf-8').write(t)
        srv2, U2 = serve(tmp)
        ctx, P = await page(b, U2, sw='allow')
        await P.evaluate("navigator.serviceWorker.ready.then(() => 1)"); await P.wait_for_timeout(500)
        await P.evaluate("Repo.createShow('Bleibt da', ['L'], '', {})")
        async def suche():
            await P.evaluate("document.getElementById('toasts').innerHTML = ''")
            if not await P.evaluate("!!document.querySelector('[data-act=pwaupd]')"): await P.click('[data-act=settings]'); await P.wait_for_timeout(300)
            await P.click('[data-act=pwaupd]'); await P.wait_for_timeout(700)
        await suche()
        t = await P.evaluate(toasts); ok(f'ist aktuell ({cur})' in t, f'gleiche Version → „{t.strip()}“')
        await P.route('**/version.json*', lambda r: r.abort()); await suche()
        t = await P.evaluate(toasts); ok('Internet' in t, f'Server nicht erreichbar → „{t.strip()[:70]}“'); await P.unroute('**/version.json*')
        publish('2.98.0', kaputt=True); await suche()
        ok('2.98.0' in await P.inner_text('.dialog'), 'neue Version → Rückfrage')
        await P.click('.dialog .btn.primary'); await P.wait_for_timeout(2500)
        t = await P.evaluate(toasts); ok('nicht geladen' in t and await P.evaluate('APP_VERSION') == cur, f'unvollständiges Update → App bleibt, Hinweis („{t.strip()[:50]}“)')
        publish('2.99.0'); await suche()
        ok('2.98.0' in await P.inner_text('[data-act=pwaupd]') or '2.99.0' in await P.inner_text('[data-act=pwaupd]'), 'Knopf nennt die verfügbare Version')
        await P.click('.dialog .btn.primary')
        await P.wait_for_function("typeof APP_VERSION !== 'undefined' && APP_VERSION === '2.99.0' && window.Boot && Boot.started", timeout=20000)
        ok(True, 'Update installiert: App läuft auf 2.99.0')
        ok(await P.evaluate("Repo.liveShows().some(s => s.f.titel === 'Bleibt da')"), 'Daten sind noch da')
        k = await P.evaluate("caches.keys()"); ok(k == ['dokuvt-2.99.0'], f'alter Cache entfernt {k}')
        await P.wait_for_timeout(500); srv2.shutdown(); srv2.server_close(); await P.reload(); await started(P)
        ok(await P.evaluate('APP_VERSION') == '2.99.0', 'startet danach offline mit der neuen Version')
        await ctx.close(); shutil.rmtree(tmp)
        ctx, N = await page(b, URL, True); await N.click('[data-act=settings]'); await N.wait_for_timeout(300)
        ok(await N.evaluate("[!!document.querySelector('[data-act=apkupd]'), !!document.querySelector('[data-act=pwaupd]')]") == [True, False], 'Android-App behält ihren eigenen Update-Knopf')
        await ctx.close(); await b.close()
    errs = [e for e in ERRS if 'Failed to load' not in e and 'ERR_' not in e and 'bad HTTP' not in e]
    ok(not errs, f'keine Fehler in der Konsole {errs[:5]}')
    print('\nALLES OK – test_2120.py' if not fails else f'\n{len(fails)} FEHLER: ' + ' | '.join(fails))
    sys.exit(1 if fails else 0)
asyncio.run(main())
