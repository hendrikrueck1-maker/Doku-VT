"""Doku VT 2.13.0 – echte Objektive statt Digitalzoom (Android-App, nachgebautes Kamera-Plugin).
Aufruf: python3 test_2130.py <ordner>
 1. Knöpfe nach den Linsen des Geräts (Pixel 6 Pro: 0,7/1/4, Pixel 8 Pro: 0,5/1/5), 2× als „digital“ gekennzeichnet
 2. Tele wird als Linse angesteuert (setLens), nicht als Zoom; Doku- und Cue-Kamera; Linse wird in der Cue-Kamera gemerkt
 3. Auslösen während des Wechsels wartet auf die neue Linse; Schließen während des Wechsels
 4. Gerät weicht auf Digitalzoom aus → Hinweis; Linse startet nicht → zurück auf 1×; Kamera tot → Neustart
 5. Diagnose nennt die Linsen. Ältere Plugin-Fassung ohne getLenses → wie bisher
Die Berechnung der Faktoren prüft LensCatalogTest.java (im Patch), das echte Umschalten nur ein echtes Gerät."""
import asyncio, sys, os, json
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else H)
src = open(os.path.join(H, 'test_2120.py'), encoding='utf-8').read().split('async def main')[0].replace('os.path.dirname(os.path.abspath(__file__))', repr(H))
sys.argv = [sys.argv[0], ROOT]; exec(src)
CAP0 = CAP
def lens_cap(lenses):
    return CAP0 + """(() => { const P = Capacitor.Plugins.CameraPreview, log = (n, a) => window.__calls.push([n, a]);
      window.__lens = { fail: {}, optical: true, delay: 80 };
      P.getLenses = async () => ({ model: 'Google Pixel', lenses: %s });
      P.setLens = async a => { log('lens', a); await new Promise(r => setTimeout(r, window.__lens.delay)); if (window.__lens.fail[a.id]) throw new Error('did not start'); log('lensok', a); return { mode: a.id === '4' ? 'physical' : 'zoom', optical: a.id === '4' ? window.__lens.optical : true, activeId: a.id }; };
    })();""" % json.dumps(lenses)
P6 = [{'id': '3', 'label': .7, 'ratio': .67, 'zoom': .67, 'main': False}, {'id': '2', 'label': 1, 'ratio': 1, 'zoom': 1, 'main': True}, {'id': '4', 'label': 4, 'ratio': 4.27, 'zoom': 4.36, 'main': False}]
P8 = [{'id': '3', 'label': .5, 'ratio': .45, 'zoom': .49, 'main': False}, {'id': '2', 'label': 1, 'ratio': 1, 'zoom': 1, 'main': True}, {'id': '4', 'label': 5, 'ratio': 4.57, 'zoom': 5, 'main': False}]
btns = "[...document.querySelectorAll('.cam .camlist button')].map(b => b.innerText.replace(/\\s+/g, ' ').trim())"
pressed = "(document.querySelector('.cam .camlist button[aria-pressed=true]') || {}).innerText"
async def calls(p, *n): return [x for x in await p.evaluate('window.__calls') if x[0] in n]
async def opencam(p):
    await p.evaluate("window.__shots = []; window.__cd = Camera.open({abt:'L',kat:'A',title:'T',onShot:q=>window.__shots.push(q.then(()=>'ok',()=>'err')),forceApp:true}); 1")
    await p.wait_for_function('window.__running === true', timeout=10000); await p.wait_for_timeout(250)
async def closecam(p): await p.click('.cam [data-a=close]'); await p.wait_for_function('window.__running === false', timeout=10000); await p.wait_for_timeout(250)
async def main():
    global CAP
    srv, URL = serve(ROOT)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])
        CAP = lens_cap(P8); ctx, A = await page(b, URL, True); await opencam(A)
        ok(await A.evaluate(btns) == ['0,5×', '1×', '2× digital', '5×'], f'Pixel 8 Pro: {await A.evaluate(btns)}'); await ctx.close()
        CAP = lens_cap(P6); ctx, A = await page(b, URL, True); await A.evaluate('Settings.set({burst:true})'); await opencam(A)
        ok(await A.evaluate(btns) == ['0,7×', '1×', '2× digital', '4×'], f'Pixel 6 Pro: {await A.evaluate(btns)}')
        await A.click('.camlist button:has-text("4×")'); await A.wait_for_timeout(300)
        c = await calls(A, 'lens', 'zoom'); ok(c == [['lens', {'id': '4'}]], f'Tele als Linse angesteuert, kein Zoom {c}')
        ok(await A.evaluate(pressed) == '4×', '4× markiert'); ok('Digitalzoom' not in await A.evaluate(toasts), 'kein Hinweis, wenn die Linse läuft')
        await A.click('.camlist button:has-text("2×")'); await A.wait_for_timeout(300)
        c = (await calls(A, 'lens', 'zoom'))[1:]; ok(c == [['lens', {'id': '2'}], ['zoom', {'level': 2}]], f'2× digital: erst Hauptkamera, dann Zoom {c}')
        n = len(await calls(A, 'lens')); await A.click('.camlist button:has-text("1×")'); await A.wait_for_timeout(250)
        ok((await calls(A, 'lens'))[n:] == [['lens', {'id': '2'}]], 'zurück auf 1× = Hauptkamera')
        await A.evaluate('window.__lens.delay = 500; window.__calls.length = 0'); await A.click('.camlist button:has-text("4×")'); await A.click('.cam .shutter'); await A.wait_for_timeout(1200)
        o = [x[0] for x in await calls(A, 'lens', 'lensok', 'capture')]; ok(o == ['lens', 'lensok', 'capture'], f'Auslösen wartet auf die neue Linse {o}')
        ok(await A.evaluate('Promise.all(window.__shots)') == ['ok'], 'Foto gespeichert')
        await A.evaluate('window.__lens.delay = 1500'); await A.click('.camlist button:has-text("1×")'); await A.click('.cam [data-a=close]'); await A.wait_for_timeout(500)
        r = await A.evaluate("[window.__running, document.documentElement.classList.contains('natcam'), !!document.querySelector('.cam')]"); ok(r == [False, False, False], f'Schließen mitten im Wechsel hängt nicht {r}'); await A.wait_for_timeout(1300)
        await A.evaluate('window.__lens.delay = 80; window.__lens.optical = false'); await opencam(A); await A.click('.camlist button:has-text("4×")'); await A.wait_for_timeout(300)
        ok('Digitalzoom' in await A.evaluate(toasts) and '<small>' not in await A.evaluate(toasts), f'Ausweichen wird gesagt („{(await A.evaluate(toasts)).strip()[:60]}“)')
        await A.evaluate("window.__lens.optical = true"); await A.click('.camlist button:has-text("1×")'); await A.wait_for_timeout(250)
        await A.evaluate("window.__lens.fail = {4:1}; window.__calls.length = 0"); await A.click('.camlist button:has-text("4×")'); await A.wait_for_timeout(450)
        ok(await A.evaluate(pressed) == '1×' and [x[1]['id'] for x in await calls(A, 'lens')] == ['4', '2'], 'Linse startet nicht → wieder 1×'); ok('nicht verfügbar' in await A.evaluate(toasts), 'mit Hinweis')
        await A.evaluate("window.__lens.fail = {4:1, 2:1}; window.__calls.length = 0"); await A.click('.camlist button:has-text("4×")'); await A.wait_for_timeout(900)
        ok(len(await calls(A, 'start')) == 1 and await A.evaluate('window.__running') is True, 'Kamera ganz ausgefallen → startet neu')
        await A.evaluate("window.__lens.fail = {}"); await closecam(A)
        lid = await A.evaluate("Cues.createList({titel:'HP'}).then(l => l.id)"); await A.evaluate(f"App.go('#/cue/{lid}')"); await A.wait_for_timeout(200); await A.evaluate('App.state.edit = true; App.render()')
        await A.click('[data-cact=cam]'); await A.wait_for_function('window.__running === true'); await A.wait_for_timeout(300)
        ok(await A.evaluate(btns) == ['0,7×', '1×', '2× digital', '4×'], 'Cue-Kamera: gleiche Objektive')
        await A.click('.camlist button:has-text("4×")'); await A.wait_for_timeout(300); await closecam(A); await A.evaluate('window.__calls.length = 0')
        await A.click('[data-cact=cam]'); await A.wait_for_function('window.__running === true'); await A.wait_for_timeout(400)
        ok((await calls(A, 'lens')) == [['lens', {'id': '4'}]] and await A.evaluate(pressed) == '4×', 'Cue-Kamera öffnet wieder mit dem Tele'); await closecam(A)
        await A.evaluate('DiagView.open()'); await A.wait_for_timeout(400); t = await A.inner_text('.sheet')
        ok('4× Tele' in t and 'direkt angesteuert · echte Linse aktiv' in t and 'Google Pixel' in t, 'Diagnose nennt die Objektive')
        await ctx.close()
        CAP = CAP0; ctx, A = await page(b, URL, True); await opencam(A); ok(await A.evaluate(btns) == ['0,5×', '1×', '2×'], 'ohne Linsenangaben wie bisher'); await closecam(A); await ctx.close(); await b.close()
    ok(not ERRS, f'keine Fehler in der Konsole {ERRS[:4]}')
    print('\nALLES OK – test_2130.py' if not fails else f'\n{len(fails)} FEHLER'); sys.exit(1 if fails else 0)
asyncio.run(main())
