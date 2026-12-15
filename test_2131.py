"""Doku VT 2.13.1 – Kamerabild liegt genau hinter dem Sucher (Android-App, nachgebautes Kamera-Plugin mit verschobener Lage).
Aufruf: python3 test_2131.py <ordner>
Das Plugin legt das Bild 41 Punkte zu tief (doppelte Statusleiste) → die App misst nach und korrigiert, auch wenn der Sucher
wandert (Objektivleiste, Drehen). Die Rechnung mit echten Android-Layouts prüft PreviewAlignTest.java (im Patch)."""
import asyncio, sys, os
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else H)
src = open(os.path.join(H, 'test_2120.py'), encoding='utf-8').read().split('async def main')[0].replace('os.path.dirname(os.path.abspath(__file__))', repr(H))
sys.argv = [sys.argv[0], ROOT]; exec(src)
CAP0 = CAP
CAP = CAP0 + """(() => { const P = Capacitor.Plugins.CameraPreview, st = P.start; window.__pos = null; window.__skip = 2;
  P.getLenses = async () => ({ model: 'Google Pixel 6 Pro', lenses: [{id:'2',label:1,ratio:1,zoom:1,main:true},{id:'4',label:4,ratio:4.27,zoom:4.36,main:false}] });
  P.setLens = async a => ({ mode: 'physical', optical: true, activeId: a.id });
  P.start = async a => { window.__pos = { x: a.x, y: a.y + 41, width: a.width, height: a.height }; return st(a); };
  P.alignPreview = async r => { if (window.__skip-- > 0) return { measured: false };          // Layout steht noch aus
    const d = { measured: true, dx: window.__pos.x - r.x, dy: window.__pos.y - r.y }; window.__pos = r; return d; };
})();"""
diff = "(() => { const v = document.querySelector('.cam .vf'), r = v.getBoundingClientRect(), p = window.__pos; return [r.left + v.clientLeft - p.x, r.top + v.clientTop - p.y, v.clientWidth - p.width].map(Math.abs); })()"
async def main():
    srv, URL = serve(ROOT)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])
        ctx, A = await page(b, URL, True)
        await A.evaluate("Camera.open({abt:'L',kat:'A',title:'T',onShot:q=>q.catch(()=>1),forceApp:true}); 1"); await A.wait_for_function('window.__running === true', timeout=10000)
        await A.wait_for_timeout(1500); d = await A.evaluate(diff); ok(max(d) < 1.1, f'Kamerabild sitzt im Sucher {d}')
        ok(await A.evaluate('Math.abs(NatCam.fix.dy) > 10 && Math.abs(NatCam.off.dy) < 1'), 'Verschiebung beim Öffnen erkannt und behoben')
        ok(not [c for c in await A.evaluate('window.__calls') if c[0] == 'size'], 'altes setPreviewSize wird nicht mehr benutzt')
        await A.set_viewport_size({'width': 915, 'height': 412}); await A.wait_for_timeout(900); d = await A.evaluate(diff); ok(max(d) < 1.1, f'auch quer {d}')
        await A.set_viewport_size({'width': 412, 'height': 915}); await A.wait_for_timeout(900); d = await A.evaluate(diff); ok(max(d) < 1.1, f'und zurück {d}')
        await A.click('.cam [data-a=close]'); await A.wait_for_function('window.__running === false', timeout=10000); await A.wait_for_timeout(300)
        await A.evaluate('DiagView.open()'); await A.wait_for_timeout(400); ok('Kamerabild passt zum Sucher' in await A.inner_text('.sheet'), 'Diagnose nennt die Lage'); await ctx.close()
        CAP_ = globals(); CAP_['CAP'] = CAP0; ctx, A = await page(b, URL, True)
        await A.evaluate("Camera.open({abt:'L',kat:'A',title:'T',onShot:q=>q.catch(()=>1),forceApp:true}); 1"); await A.wait_for_function('window.__running === true', timeout=10000); await A.wait_for_timeout(900)
        ok([c for c in await A.evaluate('window.__calls') if c[0] == 'size'] != [], 'ohne alignPreview wie bisher'); await ctx.close(); await b.close()
    ok(not ERRS, f'keine Fehler in der Konsole {ERRS[:4]}')
    print('\nALLES OK – test_2131.py' if not fails else f'\n{len(fails)} FEHLER'); sys.exit(1 if fails else 0)
asyncio.run(main())
