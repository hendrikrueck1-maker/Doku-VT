"""Doku VT 2.11.0 – Cue-Kamera mit allen Objektiven in der Android-App (Python + Playwright/Chromium).
Aufruf: python3 test_2110.py <ordner>
Capacitor wird wie in test_2100.py nachgebaut (Kamera-Plugin mit Objektiven, Taschenlampe, Belichtung) und geprüft:
 1. Web-App: Cue-Kamera unverändert (Browser-Kamera, kein „nat“, keine Plugin-Aufrufe)
 2. App: Cue-Kamera nativ – durchsichtiger Sucher, Objektive 0,5×/1×/2×, Taschenlampe, Belichtung
 3. App: Objektiv wird gemerkt und beim nächsten Öffnen wieder eingestellt
 4. App: Auslöser / „Nächster Cue“ in schneller Folge → Fotos in der richtigen Cue, quadratisch, Cue-Größe
 5. App: Schließen wartet auf laufende Aufnahmen, Kamera aus, App wieder sichtbar
 6. App: Plugin defekt → Browser-Kamera übernimmt; Kamera verweigert → Hinweis + Mediathek
 7. (2.11.1) Knöpfe sind im App-Modus SICHTBAR – vorher lag der abdeckende Schatten des Suchers darüber (bedienbar, aber schwarz)
 8. (2.11.1) Update: Hinweis kommt wieder, Installieren lädt in der App und öffnet den Installer, Erlaubnis fehlt → Einstellungen"""
import asyncio, sys, http.server, threading, functools, os, json, io
from PIL import Image
from playwright.async_api import async_playwright
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT))
threading.Thread(target=s.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{s.server_address[1]}/index.html'
fails = []; ERRS = []
def ok(c, m):
    print(('OK   ' if c else 'FAIL ') + m, flush=True)
    if not c: fails.append(m)
    return bool(c)

CAP = """(() => {
  const calls = window.__calls = [];
  const log = (n, a) => { calls.push([n, JSON.parse(JSON.stringify(a || {}))]); };
  window.__capFail = window.__capFail || {};
  const jpg = (w, h) => new Promise(r => { const c = document.createElement('canvas'); c.width = w; c.height = h;
    const g = c.getContext('2d'); g.fillStyle = '#a26'; g.fillRect(0, 0, w, h); g.fillStyle = '#fff'; g.fillRect(w / 4, h / 4, w / 2, h / 2);
    r(c.toDataURL('image/jpeg', 0.8).split(',')[1]); });
  window.Capacitor = { isNativePlatform: () => true, getPlatform: () => 'android', Plugins: {
    CameraPreview: {
      requestPermissions: async a => { log('perm', a); return { camera: window.__capFail.perm ? 'denied' : 'granted' }; },
      start: async a => { log('start', a); if (window.__capFail.start) throw new Error('kaputt'); window.__running = true; return { x: a.x, y: a.y, width: a.width, height: a.height }; },
      stop: async a => { log('stop', a); window.__running = false; },
      getZoomButtonValues: async () => ({ values: [1, 0.5, 2] }),
      getSupportedFlashModes: async () => ({ result: ['off', 'on', 'torch'] }),
      setZoom: async a => { log('zoom', a); },
      setFlashMode: async a => { log('flash', a); },
      setPreviewSize: async a => { log('size', a); return a; },
      getExposureCompensationRange: async () => ({ min: -2, max: 2, step: 0.5 }),
      getExposureCompensation: async () => ({ value: 0 }),
      setExposureCompensation: async a => { log('ev', a); },
      capture: async a => { log('capture', a); await new Promise(r => setTimeout(r, window.__capDelay || 60)); return { value: await jpg(1300, 1300), exif: {} }; }
    },
    ApkUpdate: {
      _l: [],
      canInstall: async () => { log('canInstall'); return { allowed: !window.__capFail.noInstall }; },
      openInstallSettings: async () => { log('installSettings'); },
      addListener: async (ev, fn) => { const h = { fn, remove: () => { window.Capacitor.Plugins.ApkUpdate._l = window.Capacitor.Plugins.ApkUpdate._l.filter(x => x !== h); } }; window.Capacitor.Plugins.ApkUpdate._l.push(h); return h; },
      install: async a => { log('install', a); const L = window.Capacitor.Plugins.ApkUpdate._l;
        for (const p of [25, 50, 100]) { await new Promise(r => setTimeout(r, 80)); L.forEach(h => h.fn({ loaded: p, total: 100 })); }
        if (window.__capFail.install) throw new Error('HTTP 404'); return { bytes: 5000000 }; }
    },
    Share: { share: async a => ({}) },
    Filesystem: { writeFile: async a => ({ uri: 'x' }), appendFile: async a => ({}), getUri: async a => ({ uri: 'x' }) }
  } };
})();"""

REL = [{'tag_name': 'v0.0.1', 'assets': []}]
NEW = {'tag_name': 'v2.99.0', 'assets': [{'name': 'DokuVT.apk', 'browser_download_url': 'https://github.com/hendrikrueck1-maker/doku-vt/releases/download/v2.99.0/DokuVT.apk'}]}

async def newpage(b, native, w=412, h=915):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, service_workers='block', permissions=['camera'], locale='de-DE', timezone_id='Europe/Berlin')
    if native: await ctx.add_init_script(CAP)
    await ctx.route('https://api.github.com/**', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps(REL[0])))
    p = await ctx.new_page(); p._name = 'app' if native else 'web'
    p.on('pageerror', lambda e: ERRS.append((p._name, str(e)[:300])))
    p.on('console', lambda m: ERRS.append((p._name, 'console: ' + m.text[:300])) if m.type == 'error' else None)
    await p.goto(URL); await p.wait_for_function('window.Boot && Boot.started', timeout=30000)
    await p.evaluate("Settings.set({demoOnFirstStart:false})")
    lid = await p.evaluate("Cues.createList({titel:'Test HP'}).then(l => l.id)")
    await p.evaluate(f"App.state.edit = true; App.go('#/cue/{lid}')"); await p.wait_for_timeout(300)
    return ctx, p, lid

async def calls(p, name=None):
    c = await p.evaluate("window.__calls || []")
    return [x for x in c if name is None or x[0] == name]

async def visible(p, sel):
    """Ist das Element wirklich gezeichnet? Ausschnitt fotografieren und auf helle Pixel prüfen (Treffertests übersehen Schatten)."""
    box = await p.evaluate(f"(() => {{ const e = document.querySelector({json.dumps(sel)}); if (!e || !e.offsetWidth) return null; const r = e.getBoundingClientRect(); return {{x:r.left, y:r.top, width:r.width, height:r.height}}; }})()")
    if not box: return False
    im = Image.open(io.BytesIO(await p.screenshot(clip=box))).convert('L')
    return max(im.getdata()) > 90

async def idle(p):
    await p.wait_for_function('CueCam.pending()===0 && !CueCam.busy', timeout=20000); await p.wait_for_timeout(200)

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])

        print('--- 1. Web-App: Cue-Kamera unverändert')
        ctx, W, lid = await newpage(b, False)
        await W.evaluate(f"window.__cc = CueCam.open({{listId:'{lid}'}}).then(()=>'zu'); 1")
        await W.wait_for_function("document.querySelector('.ccam video') && document.querySelector('.ccam video').videoWidth > 0", timeout=15000)
        r = await W.evaluate("[document.querySelector('.ccam').classList.contains('nat'), document.documentElement.classList.contains('natcam'), !!document.querySelector('.ccam video').srcObject, typeof window.__calls]")
        ok(r == [False, False, True, 'undefined'], f'Web: Browser-Kamera wie bisher {r}')
        await W.click('.ccam .shutter'); await W.click('.ccam [data-a=next]'); await idle(W)
        r = await W.evaluate(f"Cues.cuesOf('{lid}').map(c => c.f.nr + ':' + Cues.imgsOf(c.id).length).join(' ')")
        ok(r == '1:1 2:1', f'Web: Auslöser + „Nächster Cue“ speichern wie bisher ({r})')
        await W.click('.ccam [data-a=close]'); await W.wait_for_timeout(300)
        ok(await W.evaluate("!document.querySelector('.ccam')"), 'Web: Cue-Kamera geschlossen')
        await ctx.close()

        print('--- 2. App: native Cue-Kamera')
        ctx, A, lid = await newpage(b, True)
        await A.click('[data-cact=cam]')
        await A.wait_for_function("window.__running === true", timeout=10000); await A.wait_for_timeout(300)
        r = await A.evaluate("""(() => { const cam = document.querySelector('.ccam'), vf = cam.querySelector('.vf');
          const st = window.__calls.find(c => c[0] === 'start')[1], at = window.__calls.filter(c => c[0] === 'start' || c[0] === 'size').pop()[1];
          const r = vf.getBoundingClientRect();
          return { nat: cam.classList.contains('nat'), html: document.documentElement.classList.contains('natcam'),
            vfBg: getComputedStyle(vf).backgroundColor, appHidden: getComputedStyle(document.getElementById('main')).visibility,
            toBack: st.toBack, sq: st.width === st.height, audio: st.disableAudio,
            fits: Math.abs(at.x - (r.left + vf.clientLeft)) <= 1 && Math.abs(at.y - (r.top + vf.clientTop)) <= 1 && Math.abs(at.width - vf.clientWidth) <= 1,
            zooms: [...cam.querySelectorAll('.camlist button')].map(b => b.textContent),
            pressed: (cam.querySelector('.camlist button[aria-pressed=true]') || {}).textContent,
            torch: !cam.querySelector('[data-a=torch]').classList.contains('hidden'),
            flip: !cam.querySelector('[data-a=flip]').classList.contains('hidden'),
            ev: !cam.querySelector('.cexp').classList.contains('hidden'), evt: cam.querySelector('[data-ev]').textContent,
            video: !!cam.querySelector('video').srcObject, shutter: !cam.querySelector('.shutter').classList.contains('hidden') }; })()""")
        ok(r['nat'] and r['html'] and r['appHidden'] == 'hidden', f'Sucher im App-Modus, übrige App unsichtbar')
        ok(r['vfBg'] in ('rgba(0, 0, 0, 0)', 'transparent'), f'Sucher durchsichtig ({r["vfBg"]})')
        ok(r['toBack'] and r['sq'] and r['audio'] and r['fits'], 'Kamerabild quadratisch, ohne Mikrofon, genau unter dem Sucher')
        ok(r['zooms'] == ['0,5×', '1×', '2×'] and r['pressed'] == '1×', f'Objektive als Knöpfe, 1× aktiv {r["zooms"]} {r["pressed"]}')
        ok(r['torch'] and not r['flip'], 'Taschenlampe da, kein „Nächstes Objektiv“ (Knöpfe reichen)')
        ok(r['ev'] and '0' in r['evt'], f'Belichtung einstellbar ({r["evt"]})')
        ok(not r['video'] and r['shutter'], 'kein Browser-Video, Auslöser bereit')
        print('--- 7. Knöpfe sichtbar')
        for sel in ['.ccam .shutter', '.ccam .camlist', '.ccam .cnr', '.ccam [data-a=next]', '.ccam .cstep', '.ccam [data-a=torch]', '.ccam .cexp', '.ccam .cstat', '.ccam .top']:
            ok(await visible(A, sel), f'Cue-Kamera: {sel} sichtbar')
        await A.click('.ccam .camlist button:has-text("2×")'); await A.wait_for_timeout(200)
        z = await calls(A, 'zoom')
        ok(z and z[-1][1]['level'] == 2, f'2× schaltet um {z[-1:]}')
        ok(await A.evaluate("[document.querySelector('.ccam .camlist button[aria-pressed=true]').textContent, Settings.v.cueZoom]") == ['2×', 2], '2× markiert und gemerkt')
        await A.click('.ccam [data-a=torch]'); await A.wait_for_timeout(100)
        f = await calls(A, 'flash')
        ok(f and f[-1][1]['flashMode'] == 'torch', 'Taschenlampe an')
        await A.click('.ccam [data-a="ev-"]'); await A.wait_for_timeout(150)
        e = await calls(A, 'ev')
        ok(e and e[-1][1]['value'] == -0.5 and '−' not in await A.inner_text('.ccam [data-ev]') and '-0,5' in await A.inner_text('.ccam [data-ev]'), f'Belichtung −0,5 ({e[-1:]})')

        print('--- 4. Schnelle Folge')
        await A.evaluate("window.__capDelay = 250")
        await A.click('.ccam .shutter')                     # Cue 1 A
        await A.click('.ccam .shutter')                     # Cue 1 B
        await A.click('.ccam [data-a=next]')                # Cue 2 A
        await A.click('.ccam [data-a=next]')                # Cue 3 A
        lbl = await A.evaluate("[...document.querySelectorAll('.ccam .strip .cth span')].map(x=>x.textContent)")
        ok(lbl == ['1A', '1B', '2A', '3A'], f'Leiste sofort beschriftet {lbl}')
        ok(len(await calls(A, 'capture')) >= 1, 'erste Aufnahme sofort ausgelöst (weitere folgen nacheinander)')
        await idle(A)
        r = await A.evaluate(f"Cues.cuesOf('{lid}').map(c => c.f.nr + ':' + Cues.imgsOf(c.id).length).join(' ')")
        ok(r == '1:2 2:1 3:1', f'Fotos in der richtigen Cue ({r})')
        r = await A.evaluate(f"(() => {{ const ims = Cues.cuesOf('{lid}').flatMap(c => Cues.imgsOf(c.id)); return [ims.length, ims.every(i => i.f.w === i.f.h && i.f.w === CUE_PX)]; }})()")
        ok(r == [4, True], f'quadratisch in Cue-Größe {r}')
        cap = (await calls(A, 'capture'))[-1][1]
        ok(cap['width'] == cap['height'] == 1200 and cap['orientation'] == 'preview', f'Aufnahme in Cue-Größe {cap}')
        r = await A.evaluate("[...document.querySelectorAll('.ccam .strip .cth')].map(x => !!x.querySelector('img') && !x.querySelector('img.snap'))")
        ok(r == [True] * 4, f'Vorschaubilder in der Leiste {r}')
        ok('4 gespeichert' in await A.inner_text('.ccam .cstat'), 'Status: 4 gespeichert')

        print('--- 5. Schließen während der Aufnahme')
        await A.evaluate("window.__capDelay = 700")
        await A.click('.ccam [data-a=next]')               # Cue 4
        await A.click('.ccam [data-a=close]')
        await A.wait_for_function("window.__running === false", timeout=10000)
        order = [x[0] for x in await calls(A) if x[0] in ('capture', 'stop')][-2:]
        ok(order == ['capture', 'stop'], f'Kamera stoppt erst nach der laufenden Aufnahme {order}')
        await idle(A)
        r = await A.evaluate(f"Cues.cuesOf('{lid}').map(c => c.f.nr + ':' + Cues.imgsOf(c.id).length).join(' ')")
        ok(r == '1:2 2:1 3:1 4:1', f'letztes Foto trotzdem gespeichert ({r})')
        r = await A.evaluate("[document.documentElement.classList.contains('natcam'), getComputedStyle(document.getElementById('main')).visibility, !!document.querySelector('.ccam')]")
        ok(r == [False, 'visible', False], f'App wieder sichtbar {r}')

        print('--- 3. Objektiv gemerkt')
        n0 = len(await calls(A, 'zoom'))
        await A.evaluate("window.__capDelay = 60")
        await A.click('[data-cact=cam]')
        await A.wait_for_function("window.__running === true", timeout=10000); await A.wait_for_timeout(300)
        z = (await calls(A, 'zoom'))[n0:]
        ok(z and z[0][1]['level'] == 2, f'beim Öffnen wieder 2× {z}')
        ok(await A.evaluate("document.querySelector('.ccam .camlist button[aria-pressed=true]').textContent") == '2×', '2× markiert')
        ok(await A.evaluate("document.querySelector('.ccam [data-a=torch]').getAttribute('aria-pressed')") == 'false' and (await calls(A, 'flash'))[-1][1]['flashMode'] == 'torch', 'Taschenlampe beim Öffnen aus (Knopf)')
        # Doku-Kamera bleibt bei 1× (eigenes Objektiv)
        await A.click('.ccam [data-a=close]'); await A.wait_for_function("window.__running === false", timeout=10000)
        n1 = len(await calls(A, 'zoom'))
        await A.evaluate("window.__cd = Camera.open({abt:'L',kat:'A',title:'T',onShot:p=>{p.catch(()=>{})},forceApp:true}); 1")
        await A.wait_for_function("window.__running === true", timeout=10000); await A.wait_for_timeout(300)
        ok(len(await calls(A, 'zoom')) == n1 and await A.evaluate("document.querySelector('.cam .camlist button[aria-pressed=true]').textContent") == '1×', 'Doku-Kamera unabhängig davon bei 1×')
        for sel in ['.cam .shutter', '.cam .camlist', '.cam [data-a=torch]', '.cam [data-a=file]', '.cam .camsys .tbtn']:
            ok(await visible(A, sel), f'Doku-Kamera: {sel} sichtbar')
        await A.click('.cam [data-a=close]'); await A.wait_for_function("window.__running === false", timeout=10000)
        # Hintergrund: Kamera aus, beim Zurückkommen wieder an
        await A.click('[data-cact=cam]'); await A.wait_for_function("window.__running === true", timeout=10000); await A.wait_for_timeout(200)
        await A.evaluate("Object.defineProperty(document, 'hidden', {configurable:true, get:()=>true}); document.dispatchEvent(new Event('visibilitychange'))")
        await A.wait_for_function("window.__running === false", timeout=5000)
        await A.evaluate("Object.defineProperty(document, 'hidden', {configurable:true, get:()=>false}); document.dispatchEvent(new Event('visibilitychange'))")
        await A.wait_for_function("window.__running === true", timeout=5000); await A.wait_for_timeout(200)
        ok(await A.evaluate("document.documentElement.classList.contains('natcam') && !!document.querySelector('.ccam')"), 'nach dem Zurückholen läuft die Kamera wieder')
        await A.click('.ccam [data-a=close]'); await A.wait_for_function("window.__running === false", timeout=10000)
        await ctx.close()

        print('--- 8. Update')
        REL[0] = NEW
        ctx, U, lid = await newpage(b, True)
        await U.evaluate("Native._last = 0; Native._shown = 0; Native.checkUpdate()"); await U.wait_for_timeout(500)
        t = await U.inner_text('#toasts')
        ok('Neue Version 2.99.0' in t and 'Installieren' in t, f'Hinweis mit „Installieren“ ({t.strip()[:60]})')
        await U.evaluate("document.getElementById('toasts').innerHTML = ''")
        # bis 2.11.0 kam danach nie wieder ein Hinweis, solange die App im Speicher blieb
        await U.evaluate("Native._last = Date.now() - 3 * 60e3; Native._shown = Date.now() - 11 * 60e3; document.dispatchEvent(new Event('visibilitychange'))"); await U.wait_for_timeout(500)
        ok('Neue Version 2.99.0' in await U.inner_text('#toasts'), 'Hinweis kommt beim Zurückholen wieder (nach 10 Minuten)')
        await U.evaluate("document.getElementById('toasts').innerHTML = ''; document.dispatchEvent(new Event('visibilitychange'))"); await U.wait_for_timeout(300)
        ok('Neue Version' not in await U.inner_text('#toasts'), 'nicht bei jedem Zurückholen sofort wieder')
        await U.evaluate("SettingsView.open()"); await U.wait_for_timeout(300)
        ok('Update auf 2.99.0 installieren' in await U.evaluate("document.body.innerText"), 'Einstellungen: „Update auf 2.99.0 installieren“')
        # Erlaubnis fehlt → Dialog → Einstellungen, nichts geladen
        await U.evaluate("window.__capFail.noInstall = true")
        await U.click('[data-apkupd]'); await U.wait_for_timeout(500)
        ok('Einmalig erlauben' in await U.evaluate("document.body.innerText"), 'ohne Erlaubnis: Erklärung')
        await U.click('.scrim.dlg button:has-text("Einstellungen öffnen")'); await U.wait_for_timeout(300)
        ok(len(await calls(U, 'installSettings')) == 1 and not await calls(U, 'install'), 'Android-Einstellung geöffnet, nichts geladen')
        # Erlaubt → laden mit Fortschritt → Installer
        await U.evaluate("window.__capFail.noInstall = false; window.__pct = []; new MutationObserver(() => { const e = document.querySelector('.busyov .tx'); if (e) __pct.push(e.textContent); }).observe(document.body, {subtree:true, childList:true, characterData:true})")
        await U.click('[data-apkupd]'); await U.wait_for_timeout(900)
        ins = await calls(U, 'install')
        ok(len(ins) == 1 and ins[0][1]['url'].endswith('/v2.99.0/DokuVT.apk'), f'lädt die APK in der App {ins}')
        pct = await U.evaluate("window.__pct")
        ok(any('%' in x for x in pct) and not await U.query_selector('.busyov'), f'Fortschritt angezeigt, danach weg ({pct[-1:] if pct else pct})')
        ok('Aktualisieren' in await U.inner_text('#toasts'), 'Hinweis „Aktualisieren“ tippen')
        # Fehler → Dialog mit Alternative
        await U.evaluate("window.__capFail.install = true; Native.install(); 1"); await U.wait_for_timeout(700)
        t = await U.evaluate("document.body.innerText")
        ok('Update nicht geladen' in t and 'HTTP 404' in t and 'Über den Browser' in t, 'Fehler beim Laden → Meldung mit Browser-Alternative')
        await U.click('.scrim.dlg button:has-text("Abbrechen")'); await U.wait_for_timeout(200)
        await ctx.close()
        REL[0] = {'tag_name': 'v0.0.1', 'assets': []}

        print('--- 6. Fehlerfälle')
        ctx, F, lid = await newpage(b, True)
        await F.evaluate("window.__capFail.start = true")
        await F.click('[data-cact=cam]')
        await F.wait_for_function("document.querySelector('.ccam video') && document.querySelector('.ccam video').videoWidth > 0", timeout=15000)
        r = await F.evaluate("[document.querySelector('.ccam').classList.contains('nat'), document.documentElement.classList.contains('natcam')]")
        ok(r == [False, False], f'Plugin defekt → Browser-Kamera übernimmt {r}')
        await F.click('.ccam .shutter'); await idle(F)
        ok(await F.evaluate(f"Cues.cuesOf('{lid}').length") == 1, 'Browser-Kamera speichert')
        await F.click('.ccam [data-a=close]'); await F.wait_for_timeout(300)
        await F.evaluate("window.__capFail.start = false; window.__capFail.perm = true")
        await F.click('[data-cact=cam]'); await F.wait_for_timeout(600)
        r = await F.evaluate("[document.querySelector('.ccam .msg').innerText, document.documentElement.classList.contains('natcam'), document.querySelector('.ccam .shutter').classList.contains('hidden')]")
        ok('verweigert' in r[0] and 'Android' in r[0] and r[1] is False and r[2] is True, f'Kamera verweigert → Hinweis, Mediathek-Knopf {r[1:]}')
        ok(await F.evaluate("!!document.querySelector('.ccam .msg [data-a=file]')"), 'Mediathek angeboten')
        await F.click('.ccam [data-a=close]'); await F.wait_for_timeout(300)
        await ctx.close()
        await b.close()

    errs = [e for e in ERRS if 'kaputt' not in e[1] and 'Native Kamera' not in e[1]]
    ok(not errs, f'keine Fehler in der Konsole {errs[:5]}')
    print('\nALLES OK – test_2110.py' if not fails else f'\n{len(fails)} FEHLER')
    sys.exit(1 if fails else 0)

asyncio.run(main())
