"""Doku VT 2.10.1 – Live-Abgleich, wenn das andere Gerät den Antwort-Code spät scannt (Python + Playwright/Chromium).
Aufruf: python3 test_2101.py <ordner>
Nachgestellt wie im Theater (Android-App antwortet, iPad bietet an): Die Verbindungsversuche des antwortenden
Geräts laufen ins Leere, bis das anbietende Gerät den Antwort-Code übernimmt (Safari antwortet vorher nicht).
 1. Antwort-Code erst nach 25 s gescannt → Verbindung kommt trotzdem zustande (bis 2.10.0: Abbruch nach ~15 s)
 2. Antwort-Code wird nie gescannt → nach der Wartezeit klare Fehlermeldung mit Diagnose
 3. Abbrechen während des Wartens → kein späterer Fehler"""
import asyncio, sys, http.server, threading, functools, os, re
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

async def page(b, name):
    ctx = await b.new_context(service_workers='block', locale='de-DE')
    p = await ctx.new_page()
    p.on('pageerror', lambda e: ERRS.append((name, str(e)[:200])))
    await p.goto(URL); await p.wait_for_function('window.Boot && Boot.started', timeout=30000)
    await p.evaluate(f"Settings.set({{demoOnFirstStart:false}}); localStorage.setItem('x',1); window.__st=[]")
    return ctx, p

NEW = "(()=>{ window.S = new PeerSession(); S.onstate = (s, m) => __st.push([s, m || '']); return 1; })()"
# Safari antwortet erst nach dem Scannen: dem antwortenden Gerät eine Adresse geben, an der vorher niemand antwortet
def deaf(sdp): return re.sub(r'(a=candidate:\S+ 1 udp \d+ \S+ )(\d+)', lambda m: m.group(1) + str(int(m.group(2)) + 7), sdp)

async def pair(b):
    cA, A = await page(b, 'iPad'); cB, B = await page(b, 'Android')
    await A.evaluate(NEW); await B.evaluate(NEW)
    offer = await A.evaluate("(async()=>PeerAdapter.decodeSignal(await S.createOffer()))()")
    offer['sdp'] = deaf(offer['sdp'])
    ans = await B.evaluate("(async(o)=>PeerAdapter.decodeSignal(await S.acceptOffer(o)))", offer)
    return cA, A, cB, B, ans

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=['--disable-features=WebRtcHideLocalIpsWithMdns'])

        print('--- 1. Antwort-Code nach 25 s gescannt')
        cA, A, cB, B, ans = await pair(b)
        await asyncio.sleep(25)
        ev = await B.evaluate("S.events.join('|')")
        ok('failed' in ev and 'Warte, bis das andere Gerät' in ev, 'Android: Verbindungsversuche liefen ins Leere, App wartet')
        ok(await B.evaluate("__st.filter(x => x[0] === 'error' || x[0] === 'closed').length") == 0, 'Android: kein Fehler, kein Abbruch während des Wartens')
        await A.evaluate("(a)=>S.acceptAnswer(a)", ans)
        await A.wait_for_function("__st.some(x => x[0] === 'open')", timeout=30000)
        await B.wait_for_function("__st.some(x => x[0] === 'open')", timeout=30000)
        ok(True, 'Verbindung steht auf beiden Geräten')
        await B.wait_for_function("S.peerName && S.open", timeout=10000)
        ok(await B.evaluate("!!S.waitT && S.everOpen && S.pc.connectionState === 'connected'"), 'Android: verbunden, Warte-Zeitgeber erledigt')
        await asyncio.sleep(1)
        ok(await B.evaluate("__st.filter(x => x[0] === 'error').length") == 0, 'kein nachträglicher Fehler')
        await A.evaluate("S.close()"); await B.evaluate("S.close()")
        await cA.close(); await cB.close()

        print('--- 2. Antwort-Code wird nie gescannt')
        cA, A, cB, B, ans = await pair(b)
        await B.evaluate("PeerSession.ANSWER_WAIT = 22000")
        await B.wait_for_function("__st.some(x => x[0] === 'error')", timeout=40000)
        r = await B.evaluate("[__st.find(x => x[0] === 'error')[1], (Date.now() - S.answerAt) / 1000, S.report('x').includes('Warte, bis das andere Gerät')]")
        ok('nicht zustande' in r[0] and 21 <= r[1] <= 30 and r[2], f'nach der Wartezeit Fehler mit Diagnose ({r[1]:.0f} s)')
        await cA.close(); await cB.close()

        print('--- 3. Abbrechen während des Wartens')
        cA, A, cB, B, ans = await pair(b)
        await B.evaluate("PeerSession.ANSWER_WAIT = 22000")
        await asyncio.sleep(18)
        await B.evaluate("S.close()")
        await asyncio.sleep(8)
        ok(await B.evaluate("__st.filter(x => x[0] === 'error').length") == 0, 'kein Fehler nach dem Abbrechen')
        await cA.close(); await cB.close()
        await b.close()
    ok(not ERRS, f'keine Fehler in der Konsole {ERRS[:3]}')
    print('\nALLES OK – test_2101.py' if not fails else f'\n{len(fails)} FEHLER')
    sys.exit(1 if fails else 0)
asyncio.run(main())
