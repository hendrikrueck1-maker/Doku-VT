"""Doku VT 2.10.0 – Android-App (Python + Playwright/Chromium).
Aufruf: python3 test_2100.py <ordner>
Die Android-App lädt dieselbe index.html in einer WebView mit Capacitor. Hier wird Capacitor nachgebaut
(Kamera-Plugin, Teilen, Dateisystem) und geprüft:
 1. Web-App unverändert: kein „native“, Browser-Kamera, Service Worker-Weg
 2. App: native Kamera (durchsichtiger Sucher, Objektive 0,5×/1×/2×, Taschenlampe, Auslösen → quadratisches Foto, Stopp)
 3. App: Serienaufnahme, Fertig wartet auf die laufende Aufnahme
 4. App: Teilen und Speichern laufen über Share/Filesystem (in Stücken)
 5. App: Update-Hinweis aus dem GitHub-Release, Einstellungen zeigen „Android-App“
 6. Kamera verweigert → Hinweis, Plugin-Fehler → Browser-Kamera"""
import asyncio, sys, http.server, threading, functools, os, json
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

# Nachgebautes Capacitor: alle Aufrufe landen in window.__calls
CAP = """(() => {
  const calls = window.__calls = [];
  const log = (n, a) => { calls.push([n, JSON.parse(JSON.stringify(a || {}))]); };
  window.__capFail = window.__capFail || {};
  const jpg = (w, h) => new Promise(r => { const c = document.createElement('canvas'); c.width = w; c.height = h;
    const g = c.getContext('2d'); g.fillStyle = '#2a6'; g.fillRect(0, 0, w, h); g.fillStyle = '#fff'; g.fillRect(w / 4, h / 4, w / 2, h / 2);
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
      capture: async a => { log('capture', a); await new Promise(r => setTimeout(r, window.__capDelay || 50)); return { value: await jpg(900, 900), exif: {} }; }
    },
    Share: { share: async a => { log('share', a); if (window.__capFail.shareCancel) throw new Error('Share canceled'); return {}; } },
    Filesystem: {
      writeFile: async a => { log('write', { path: a.path, directory: a.directory, len: a.data.length }); return { uri: 'file:///data/' + a.directory + '/' + a.path }; },
      appendFile: async a => { log('append', { path: a.path, directory: a.directory, len: a.data.length }); return {}; },
      getUri: async a => ({ uri: 'file:///data/' + a.directory + '/' + a.path })
    }
  } };
})();"""

RELEASE = {'tag_name': 'v2.99.0', 'assets': [{'name': 'DokuVT.apk', 'browser_download_url': 'https://github.com/hendrikrueck1-maker/doku-vt/releases/download/v2.99.0/DokuVT.apk'}]}

async def newpage(b, native, w=412, h=915):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, service_workers='block', permissions=['camera'], locale='de-DE', timezone_id='Europe/Berlin')
    if native: await ctx.add_init_script(CAP)
    await ctx.route('https://api.github.com/**', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps(RELEASE)))
    p = await ctx.new_page(); p._name = 'app' if native else 'web'
    p.on('pageerror', lambda e: ERRS.append((p._name, str(e)[:300])))
    p.on('console', lambda m: ERRS.append((p._name, 'console: ' + m.text[:300])) if m.type == 'error' else None)
    await p.goto(URL); await p.wait_for_function('window.Boot && Boot.started', timeout=30000)
    await p.evaluate("Settings.set({demoOnFirstStart:false, burst:false, camMode:'app'})")
    return ctx, p

async def calls(p, name=None):
    c = await p.evaluate("window.__calls || []")
    return [x for x in c if name is None or x[0] == name]

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])

        print('--- 1. Web-App unverändert')
        ctx, W = await newpage(b, False)
        r = await W.evaluate("[Native.is(), document.documentElement.classList.contains('native'), typeof navigator.share, NatCam.available()]")
        ok(r[0] is False and r[1] is False and r[3] is False, f'Web: nicht als App erkannt {r}')
        await W.evaluate("window.__cd = Camera.open({abt:'L',kat:'A',title:'T',onShot:p=>{p.catch(()=>{})},forceApp:true}); 1")
        await W.wait_for_function("document.querySelector('.cam video') && document.querySelector('.cam video').videoWidth > 0", timeout=15000)
        r = await W.evaluate("[document.querySelector('.cam').classList.contains('nat'), document.documentElement.classList.contains('natcam')]")
        ok(r == [False, False], f'Web: Browser-Kamera wie bisher {r}')
        await W.click('.cam [data-a=close]'); await W.wait_for_timeout(300)
        await W.evaluate("SettingsView.open()"); await W.wait_for_timeout(300)
        t = await W.inner_text('.sheet') if await W.query_selector('.sheet') else await W.evaluate("document.body.innerText")
        ok('Web-App' in t and not await W.query_selector('[data-act=apkupd]') and await W.query_selector('[data-act=pwaupd]') is not None, 'Web: Einstellungen zeigen „Web-App“, eigener Update-Knopf (ab 2.12.0), kein APK-Update')
        await ctx.close()

        print('--- 2. App: native Kamera')
        ctx, A = await newpage(b, True)
        r = await A.evaluate("[Native.is(), document.documentElement.classList.contains('native'), NatCam.available()]")
        ok(r == [True, True, True], f'App erkannt {r}')
        await A.evaluate("window.__shots=[]; window.__cd = Camera.open({abt:'L',kat:'A',title:'T',onShot:(p,k)=>{__shots.push(k); p.then(x=>window.__ph=x, e=>window.__pe=e.message)},forceApp:true}).then(()=>'zu'); 1")
        await A.wait_for_function("window.__running === true", timeout=10000)
        await A.wait_for_timeout(300)
        r = await A.evaluate("""(() => { const cam = document.querySelector('.cam'), vf = cam.querySelector('.vf');
          const st = (calls => calls.find(c => c[0] === 'start'))(window.__calls)[1];
          const r = vf.getBoundingClientRect();
          return { nat: cam.classList.contains('nat'), html: document.documentElement.classList.contains('natcam'),
            bodyBg: getComputedStyle(document.body).backgroundColor, vfBg: getComputedStyle(vf).backgroundColor,
            appHidden: getComputedStyle(document.getElementById('main')).visibility,
            toBack: st.toBack, cover: st.aspectMode, audio: st.disableAudio, sq: st.width === st.height,
            fits: Math.abs(st.x - (r.left + vf.clientLeft)) <= 1 && Math.abs(st.width - vf.clientWidth) <= 1,
            zooms: [...cam.querySelectorAll('.camlist button')].map(b => b.textContent),
            torch: !cam.querySelector('[data-a=torch]').classList.contains('hidden'),
            hint: cam.querySelector('.camhint').textContent, video: !!cam.querySelector('video').srcObject }; })()""")
        ok(r['nat'] and r['html'], 'Sucher im App-Modus (Klassen gesetzt)')
        ok(r['bodyBg'] in ('rgba(0, 0, 0, 0)', 'transparent') and r['vfBg'] in ('rgba(0, 0, 0, 0)', 'transparent'), f'Sucher durchsichtig {r["bodyBg"]} {r["vfBg"]}')
        ok(r['appHidden'] == 'hidden', 'übrige App solange unsichtbar')
        ok(r['toBack'] and r['cover'] == 'cover' and r['audio'] and r['sq'], 'Plugin-Start: hinter der WebView, quadratisch, ohne Mikrofon')
        ok(r['fits'], 'Kamerabild genau unter der Sucher-Innenfläche')
        ok(r['zooms'] == ['0,5×', '1×', '2×'], f'Objektive als Knöpfe {r["zooms"]}')
        ok(r['torch'] and r['hint'] == '' and not r['video'], 'Taschenlampe da, kein „nicht freigegeben“-Hinweis, kein Browser-Video')
        await A.click('.cam .camlist button:has-text("0,5×")'); await A.wait_for_timeout(150)
        z = await calls(A, 'zoom')
        ok(z and z[-1][1]['level'] == 0.5, f'0,5× schaltet aufs Weitwinkel {z}')
        ok(await A.evaluate("document.querySelector('.cam .camlist button[aria-pressed=true]').textContent") == '0,5×', '0,5× markiert')
        await A.click('.cam [data-a=torch]'); await A.wait_for_timeout(100)
        f = await calls(A, 'flash')
        ok(f and f[-1][1]['flashMode'] == 'torch', 'Taschenlampe an')
        # Sucher verschiebt sich → Vorschau folgt
        await A.evaluate("document.querySelector('.cam .vf').style.marginTop = '40px'"); await A.wait_for_timeout(700)
        sz = await calls(A, 'size')
        ok(len(sz) >= 1, 'Vorschau folgt dem verschobenen Sucher')
        await A.evaluate("document.querySelector('.cam .vf').style.marginTop = ''")
        # Auslösen (keine Serie) → Kamera schließt nach der Aufnahme
        await A.click('.cam .shutter')
        r = await A.evaluate("window.__cd")
        ok(r == 'zu', 'Kamera schließt nach dem Foto')
        await A.wait_for_function("window.__ph || window.__pe", timeout=10000)
        r = await A.evaluate("[window.__shots, window.__ph && window.__ph.w, window.__ph && window.__ph.h, window.__pe || '', document.documentElement.classList.contains('natcam'), window.__running]")
        ok(r[0] == ['A'] and r[1] == r[2] and r[1] > 0 and not r[3], f'quadratisches Foto übernommen {r[:4]}')
        ok(r[4] is False and r[5] is False, 'Kamera gestoppt, App wieder sichtbar')
        cap = (await calls(A, 'capture'))[-1][1]
        ok(cap['orientation'] == 'preview' and cap['width'] == cap['height'], f'Aufnahme wie im Sucher, auf Fotogröße begrenzt {cap}')

        print('--- 3. Serienaufnahme')
        await A.evaluate("Settings.set({burst:true}); window.__n=0; window.__capDelay=600; window.__cd2 = Camera.open({abt:'L',kat:'A',title:'T',allowKatSwitch:true,onShot:(p,k)=>{__n++; p.then(()=>window.__ok2=(window.__ok2||0)+1)},forceApp:true}).then(()=>'zu'); 1")
        await A.wait_for_function("window.__running === true", timeout=10000); await A.wait_for_timeout(200)
        await A.click('.cam .shutter'); await A.wait_for_timeout(700)
        await A.click('.cam .shutter'); await A.wait_for_timeout(50)
        ok(await A.evaluate("!!document.querySelector('.cam')"), 'Serie: Kamera bleibt offen')
        await A.click('.cam [data-a=done]')
        await A.wait_for_function("window.__running === false", timeout=10000)
        await A.wait_for_function("window.__ok2 === 2", timeout=10000)
        order = [x[0] for x in await calls(A) if x[0] in ('capture', 'stop')][-3:]
        ok(order == ['capture', 'capture', 'stop'], f'„Fertig“ wartet auf die laufende Aufnahme {order}')
        ok(await A.evaluate("window.__n") == 2, 'beide Fotos übernommen')
        await A.evaluate("Settings.set({burst:false}); window.__capDelay=50")

        print('--- 4. Teilen und Speichern')
        r = await A.evaluate("""(async()=>{ const big = new Blob([new Uint8Array(7 * 1024 * 1024)], {type:'application/pdf'});
          return await Utils.shareFile(big, 'Tiere_2026-12-07.pdf', 'PDF'); })()""")
        ok(r == 'shared', f'Teilen über Android {r}')
        w = await calls(A, 'write'); ap = await calls(A, 'append'); sh = (await calls(A, 'share'))[-1][1]
        ok(w[-1][1]['directory'] == 'CACHE' and w[-1][1]['path'] == 'teilen/Tiere_2026-12-07.pdf', f'Datei im Cache {w[-1]}')
        ok(len(ap) == 2, f'7 MB in drei Stücken geschrieben ({len(ap) + 1})')
        ok(sh['files'] == ['file:///data/CACHE/teilen/Tiere_2026-12-07.pdf'] and sh['title'] == 'PDF', f'Teilen-Menü mit Datei {sh}')
        await A.evaluate("window.__capFail.shareCancel = true")
        r = await A.evaluate("Utils.shareFile(new Blob(['x']), 'a.json', 'x')")
        ok(r == 'abort', f'Abbrechen im Teilen-Menü = abort {r}')
        await A.evaluate("window.__capFail.shareCancel = false")
        await A.evaluate("Utils.download(new Blob(['{}'], {type:'application/json'}), 'Sicherung.json')"); await A.wait_for_timeout(300)
        w = await calls(A, 'write')
        ok(w[-1][1]['directory'] == 'DOCUMENTS' and w[-1][1]['path'] == 'Doku VT/Sicherung.json', f'Herunterladen speichert in Dokumente/Doku VT {w[-1]}')
        ok('Dokumente/Doku VT/Sicherung.json' in await A.evaluate("document.getElementById('toasts').innerText"), 'Hinweis mit Speicherort')
        r = await A.evaluate("navigator.canShare({files:[new File(['x'],'x.txt')]})")
        ok(r is True, 'Diagnose: Dateien teilen möglich')

        print('--- 5. Update und Einstellungen')
        await A.evaluate("Native._last = 0; Native._offered = false; Native.checkUpdate()"); await A.wait_for_timeout(500)
        t = await A.evaluate("document.getElementById('toasts').innerText")
        ok('Neue Version 2.99.0' in t, f'Update-Hinweis aus dem GitHub-Release ({t.strip()[:60]})')
        ok(await A.evaluate("navigator.serviceWorker ? navigator.serviceWorker.controller === null : true"), 'kein Service Worker in der App')
        await A.evaluate("Native._last = 0; Native._offered = false")
        await A.route('https://api.github.com/**', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps({'tag_name': 'v2.10.0', 'assets': RELEASE['assets']})))
        await A.evaluate("document.getElementById('toasts').innerHTML=''; SettingsView.open()"); await A.wait_for_timeout(300)
        t = await A.evaluate("document.body.innerText")
        ok('Android-App' in t and 'Nach Update suchen' in t, 'Einstellungen: „Android-App“ und „Nach Update suchen“')
        await A.click('text=Nach Update suchen'); await A.wait_for_timeout(500)
        ok('ist aktuell' in await A.evaluate("document.getElementById('toasts').innerText"), 'gleiche Version → „ist aktuell“')
        await ctx.close()

        print('--- 6. Fehlerfälle')
        ctx, F = await newpage(b, True)
        await F.evaluate("window.__capFail.perm = true; window.__cd = Camera.open({abt:'L',kat:'A',title:'T',onShot:p=>{},forceApp:true}); 1")
        await F.wait_for_timeout(600)
        r = await F.evaluate("[document.querySelector('.cam .msg').innerText, document.documentElement.classList.contains('natcam'), getComputedStyle(document.querySelector('.cam')).backgroundColor]")
        ok('verweigert' in r[0] and r[1] is False and r[2] == 'rgb(0, 0, 0)', f'Kamera verweigert → Hinweis, Kamera-Fläche deckend {r[1:]}')
        await F.click('.cam [data-a=close]'); await F.wait_for_timeout(300)
        await F.evaluate("window.__capFail.perm = false; window.__capFail.start = true; window.__cd = Camera.open({abt:'L',kat:'A',title:'T',onShot:p=>{},forceApp:true}); 1")
        await F.wait_for_function("document.querySelector('.cam video') && document.querySelector('.cam video').videoWidth > 0", timeout=15000)
        r = await F.evaluate("[document.querySelector('.cam').classList.contains('nat'), document.documentElement.classList.contains('natcam')]")
        ok(r == [False, False], f'Plugin defekt → Browser-Kamera übernimmt {r}')
        await F.click('.cam [data-a=close]'); await F.wait_for_timeout(300)
        await ctx.close()
        await b.close()

    errs = [e for e in ERRS if 'kaputt' not in e[1] and 'Native Kamera' not in e[1]]
    ok(not errs, f'keine Fehler in der Konsole {errs[:5]}')
    print('\nALLES OK – test_2100.py' if not fails else f'\n{len(fails)} FEHLER')
    sys.exit(1 if fails else 0)

asyncio.run(main())
