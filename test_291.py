"""Doku VT 2.9.1 – Rückmeldungen der Kollegen (Python + Playwright/Chromium).
Aufruf: python3 test_291.py <ordner> [<ordner mit 2.9.0>]   (mit zweitem Ordner zusätzlich der Mischbetrieb mit einem Gerät auf 2.9.0)
 1. Nach oben: Knopf am Listenende, schwebender Pfeil, Pfeil in langen Blättern, Start oben
 2. Bild-Abgleich: nachgeholte Bilder gehen weiter, fehlende Bilder sichtbar, Live-Buchführung, Abbruch im Protokoll
 3. Galerie: Einzelfoto-Modus, Ersetzen ohne Verlust, Fehlschläge als Dialog, Bytes sofort gesichert
 4. Auslöse-Animation (Verschluss, Flug in die Leiste, reduzierte Bewegung)"""
import asyncio, sys, http.server, threading, functools, os, json
from playwright.async_api import async_playwright
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
ALT = sys.argv[2] if len(sys.argv) > 2 else None
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
def serve(d):
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=d))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f'http://127.0.0.1:{s.server_address[1]}/index.html'
URL = serve(ROOT)
URL_ALT = serve(ALT) if ALT else None
fails = []; ERRS = []
def ok(c, m):
    print(('OK   ' if c else 'FAIL ') + m, flush=True)
    if not c: fails.append(m)
    return bool(c)

MK = """window.__mk = async (hue) => { const c = document.createElement('canvas'); c.width = c.height = 200;
  const g = c.getContext('2d'); g.fillStyle = `hsl(${hue || 200},60%,40%)`; g.fillRect(0, 0, 200, 200); return await Photo.fromCanvas(c, 0.6); };
window.__jpg = (w, h) => new Promise(r => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); g.fillStyle = '#3a7'; g.fillRect(0, 0, w, h);
  c.toBlob(async b => r(Array.from(new Uint8Array(await b.arrayBuffer()))), 'image/jpeg', 0.85) }); 1"""

async def newpage(b, w=1180, h=820, name='', url=None, demo=False, depts=None, reduced=False):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, service_workers='block', permissions=['camera'], timezone_id='Europe/Berlin', locale='de-DE',
                              reduced_motion='reduce' if reduced else 'no-preference')
    p = await ctx.new_page(); p._name = name or f'{w}x{h}'
    p.on('pageerror', lambda e: ERRS.append((p._name, str(e)[:300])))
    p.on('console', lambda m: ERRS.append((p._name, 'console: ' + m.text[:300])) if m.type == 'error' else None)
    await p.goto(url or URL); await p.wait_for_function('window.Boot && Boot.started', timeout=30000)
    if not demo:
        await p.evaluate("(async()=>{await Settings.set({demoOnFirstStart:false}); await Store.tx(['shows','entries','photos','fulls','thumbs','meta'],'readwrite',s=>{['shows','entries','photos','fulls','thumbs'].forEach(n=>s[n].clear())}); await Store.metaSet('demoDone',true);})()")
        await p.reload(); await p.wait_for_function('window.Boot && Boot.started', timeout=30000)
    if depts: await p.evaluate(f"Settings.set({{depts:{json.dumps(depts)}}})")
    await p.evaluate(MK)
    return ctx, p

async def pkg(p, since='0', blobs=True):
    return await p.evaluate(f"(async()=>{{const r=await Sync.buildPackage({{type:'sync',since:{since},withBlobs:{'true' if blobs else 'false'},depts:App.deviceDepts()}}); return [await r.blob.text(), r.counts]}})()")

async def imp(p, text):
    return await p.evaluate("async t=>{try{return await Sync.importPackage(new File([t],'x.json'))}catch(e){return {err:e.message}}}", text)

async def settle(p, ms=700):
    await p.wait_for_timeout(ms)

async def make_show(p, n=1, title='Abgleich', kreis0=100):
    """Veranstaltung mit n Licht-Einträgen, je ein Foto (Aufbau)"""
    return await p.evaluate(f"""(async()=>{{const s=await Repo.createShow('{title}',['L']);
      for (let i=0;i<{n};i++){{ const ph=await __mk(i*7%360); await Repo.saveDraft({{id:null,showId:s.id,abt:'L',f:{{kreis:String({kreis0}+i)}},photos:{{A:[{{photoId:null,b:ph.b,w:ph.w,h:ph.h,full:ph.full,thumb:ph.thumb}}],E:[]}}}}); }}
      return s.id}})()""")

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])
        VER = json.load(open(os.path.join(ROOT, 'version.json')))['version']
        sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
        ctx, p = await newpage(b, name='A')
        ok(await p.evaluate('APP_VERSION') == VER == '2.9.1' and f"VERSION = '{VER}'" in sw, f'Version {VER} in index.html, sw.js und version.json')

        # ================= 1. Nach oben =================
        print('--- 1. Nach oben')
        ok(await p.evaluate("history.scrollRestoration") == 'manual', '1. Browser stellt keine alte Scroll-Position her (scrollRestoration = manual)')
        sid = await make_show(p, 40, 'Lange Liste')
        await p.evaluate(f"location.hash='#/show/{sid}'"); await settle(p, 900)
        r = await p.evaluate("(()=>{const e=document.querySelector('.listpane > .totop-end'); return [!!e, e && e===e.parentElement.lastElementChild, e && !e.classList.contains('hidden')]})()")
        ok(r == [True, True, True], f'1. Kreisliste: Knopf „Nach oben“ am Ende der Liste, sichtbar ({r})')
        ok(await p.evaluate("!document.querySelector('.totop-fab:not(.insheet)').classList.contains('on')"), '1. Oben: schwebender Pfeil aus')
        await p.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)"); await settle(p, 500)
        r = await p.evaluate("(()=>{const f=document.querySelector('.totop-fab:not(.insheet)'); const s=getComputedStyle(f); const fb=document.querySelector('.fabbar .fab'); const a=f.getBoundingClientRect(), c=fb?fb.getBoundingClientRect():null; return [f.classList.contains('on'), s.pointerEvents, Math.round(a.width), c ? a.right < c.left : true]})()")
        ok(r[0] and r[1] == 'auto' and r[2] >= 48 and r[3], f'1. Unten: schwebender Pfeil sichtbar, ≥ 48 px, überdeckt „+“ nicht ({r})')
        await p.click('.listpane .totop-end [data-totop]'); await settle(p, 1200)
        ok(await p.evaluate("window.scrollY") < 5, '1. Knopf am Listenende führt ganz nach oben')
        await p.evaluate("window.scrollTo(0, 3000)"); await settle(p, 400)
        await p.click('.totop-fab:not(.insheet)'); await settle(p, 2000)
        y = await p.evaluate("window.scrollY")
        ok(y < 5, f'1. Schwebender Pfeil führt ganz nach oben ({y})')
        # Neu rendern / Filter: Knopf bleibt am Ende
        await p.evaluate("App.state.q='10'; App.renderList()"); await settle(p, 300)
        await p.evaluate("App.state.q=''; App.renderList()"); await settle(p, 300)
        ok(await p.evaluate("(()=>{const e=document.querySelector('.listpane > .totop-end'); return !!e && e===e.parentElement.lastElementChild})()"), '1. Nach Neuzeichnen der Liste bleibt der Knopf am Ende')
        # Detail rechts (iPad quer) beginnt beim Wechsel oben
        ids = await p.evaluate(f"Repo.entriesOf('{sid}').slice(0,2).map(e=>e.id)")
        await p.evaluate(f"App.selectEntry('{ids[0]}')"); await settle(p, 300)
        await p.evaluate("(()=>{const d=document.querySelector('[data-detail]'); d.style.maxHeight='200px'; d.scrollTop=500})()")
        await p.evaluate(f"App.selectEntry('{ids[1]}')"); await settle(p, 300)
        ok(await p.evaluate("document.querySelector('[data-detail]').scrollTop") == 0, '1. iPad quer: Detail eines anderen Eintrags beginnt oben')
        # Öffnen einer Veranstaltung beginnt oben, Startseite auch
        await p.evaluate("window.scrollTo(0, 2500)"); await p.evaluate("location.hash='#/'"); await settle(p, 400)
        await p.evaluate(f"location.hash='#/show/{sid}'"); await settle(p, 500)
        ok(await p.evaluate("window.scrollY") == 0, '1. Veranstaltung öffnen beginnt oben')
        await p.evaluate("window.scrollTo(0, 2500)"); await settle(p, 200)
        await p.reload(); await p.wait_for_function('window.Boot && Boot.started'); await settle(p, 800)
        ok(await p.evaluate("window.scrollY") == 0, '1. Neu laden beginnt oben (keine alte Position)')
        await p.evaluate(MK)
        # kurze Liste: kein Knopf
        sid2 = await make_show(p, 1, 'Kurz')
        await p.evaluate(f"location.hash='#/show/{sid2}'"); await settle(p, 600)
        ok(await p.evaluate("(()=>{const e=document.querySelector('.totop-end'); return !e || e.classList.contains('hidden')})()"), '1. Kurze Liste: kein Knopf')
        # Startseite mit vielen Veranstaltungen
        await p.evaluate("(async()=>{for(let i=0;i<25;i++) await Repo.createShow('Stück '+i,['L'])})()"); await p.evaluate("location.hash='#/'"); await settle(p, 800)
        ok(await p.evaluate("(()=>{const e=document.querySelector('#main .wrap > .totop-end'); return !!e && !e.classList.contains('hidden')})()"), '1. Startseite: Knopf am Ende der Liste')
        # Blatt (Einstellungen) mit Pfeil
        await p.click('[data-act=settings]'); await settle(p, 500)
        r = await p.evaluate("(async()=>{const sh=document.querySelector('.sheet'); const bd=sh.querySelector('.sheet-b'); const f=sh.querySelector('.totop-fab.insheet'); bd.scrollTop=bd.scrollHeight; await new Promise(r=>setTimeout(r,300)); const on=f&&f.classList.contains('on'); f&&f.click(); await new Promise(r=>setTimeout(r,900)); return [!!f, on, bd.scrollTop]})()")
        ok(r[0] and r[1] and r[2] < 5, f'1. Langes Blatt (Einstellungen): Pfeil erscheint unten und führt nach oben ({r})')
        await p.keyboard.press('Escape'); await settle(p, 300)
        # Smartphone
        cP, pP = await newpage(b, 390, 844, name='Phone')
        sp = await make_show(pP, 30, 'Phone')
        await pP.evaluate(f"location.hash='#/show/{sp}'"); await settle(pP, 700)
        await pP.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)"); await settle(pP, 400)
        r = await pP.evaluate("(()=>{const f=document.querySelector('.totop-fab:not(.insheet)'), e=document.querySelector('.totop-end .btn'); const a=f.getBoundingClientRect(); const fb=[...document.querySelectorAll('.fabbar .fab')].map(x=>x.getBoundingClientRect()); return [f.classList.contains('on'), fb.every(c=>a.right<=c.left||a.left>=c.right||a.bottom<=c.top), Math.round(e.getBoundingClientRect().height), document.documentElement.scrollWidth<=innerWidth]})()")
        ok(r[0] and r[1] and r[2] >= 48 and r[3], f'1. Smartphone: Pfeil frei von den „+“-Knöpfen, Knopf ≥ 48 px, kein waagrechtes Scrollen ({r})')
        await cP.close()

        # ================= 2. Bild-Abgleich =================
        print('--- 2. Bild-Abgleich')
        cA, A = await newpage(b, name='Licht A', depts=['L'])
        cB, B = await newpage(b, name='Ton B', depts=['T'])
        cC, C = await newpage(b, name='Bühne C', depts=['B'])
        await A.evaluate("Settings.set({deviceName:'Licht-iPad'})")
        s1 = await make_show(A, 3, 'Kette', 300)
        # A → B: Paket OHNE Bilder (wie ein abgebrochener Abgleich)
        txt, cnt = await pkg(A, blobs=False)
        st = await imp(B, txt)
        ok(st.get('missing') == 3, f'2. B hat die Einträge, aber 3 Bilder fehlen ({st.get("missing")})')
        await settle(B, 800)
        r = await B.evaluate("Sync.status()")
        ok(r['label'] == '3 Bilder fehlen' and r['state'] == 'pending', f'2. Pille zeigt „3 Bilder fehlen“ statt „Synchron“ ({r["label"]})')
        # B → C inkrementell: Paket meldet die fehlenden Bilder
        r = await B.evaluate("(async()=>{const r=await Sync.buildPackage({type:'sync',since:Sync.state.lastPackageAt||0,depts:App.deviceDepts()}); return [await r.blob.text(), r.counts]})()")
        ok(r[1]['missing'] == 3 and r[1]['blobs'] == 0, f'2. Paket von B zählt die 3 fehlenden Bilder ({r[1]})')
        await B.evaluate("Sync.state.lastPackageAt = Date.now()")
        st = await imp(C, r[0]); await settle(C, 800)
        ok(st.get('missing') == 3 and (await C.evaluate("Sync.status().label")) == '3 Bilder fehlen', '2. C: Einträge da, 3 Bilder fehlen – sichtbar')
        # A → B komplett mit Bildern: B holt nach
        await B.wait_for_timeout(20)
        txt, cnt = await pkg(A)
        st = await imp(B, txt); await settle(B, 800)
        ok(st.get('missing') == 0 and (await B.evaluate("Sync.status().label")) != '3 Bilder fehlen', f'2. B hat die Bilder nachgeholt ({await B.evaluate("Sync.status().label")})')
        # B → C NUR ÄNDERUNGEN: die nachgeholten Bilder gehen mit (Kern der Korrektur)
        r = await B.evaluate("(async()=>{const r=await Sync.buildPackage({type:'sync',since:Sync.state.lastPackageAt,depts:App.deviceDepts()}); return [await r.blob.text(), r.counts]})()")
        ok(r[1]['blobs'] == 3 and r[1]['missing'] == 0, f'2. „Nur Änderungen“-Paket von B enthält die nachgeholten Bilder ({r[1]})')
        st = await imp(C, r[0]); await settle(C, 800)
        ok(st.get('missing') == 0 and st.get('bilder') == 3, f'2. C hat danach alle Bilder ({st.get("bilder")}, fehlend {st.get("missing")})')
        ok(await C.evaluate("Sync.status().label") == 'Synchron', f'2. C: Pille wieder „Synchron“ ({await C.evaluate("Sync.status().label")})')
        # Inhalt unverändert: nur die Eingangszeit wurde neu gesetzt
        r = await B.evaluate(f"(()=>{{const p=[...Repo.photos.values()].filter(x=>x.showId==='{s1}'); return [p.length, p.every(x=>x.rx>=x.mod), JSON.stringify(p.map(x=>[x.f,x.t]))]}})()")
        r2 = await A.evaluate(f"(()=>{{const p=[...Repo.photos.values()].filter(x=>x.showId==='{s1}'); return JSON.stringify(p.map(x=>[x.f,x.t]))}})()")
        ok(r[0] == 3 and r[1] and sorted(json.loads(r[2]), key=str) == sorted(json.loads(r2), key=str), '2. Foto-Datensätze inhaltlich unverändert (nur die Eingangszeit neu)')
        ok(await B.evaluate("(async()=>{await new Promise(r=>setTimeout(r,500)); const rx=[...Repo.photos.values()].map(p=>p.rx); location.reload; return (await Store.getAll('photos')).every(p=>p.rx)})()"), '2. Eingangszeit auch in der Datenbank gespeichert')
        # Diagnose listet, wo Bilder fehlen
        txt, cnt = await pkg(A, blobs=False)
        cD, D = await newpage(b, name='D', depts=['L'])
        await imp(D, txt); await settle(D, 700)
        await D.evaluate("DiagView.open()"); await settle(D, 900)
        r = await D.evaluate("[...document.querySelectorAll('.misslist li')].map(l=>l.textContent)")
        ok(len(r) == 3 and all('Kette · Licht Kreis 30' in x for x in r), f'2. Diagnose nennt Veranstaltung und Kreis der fehlenden Bilder ({r[:2]})')
        await D.keyboard.press('Escape'); await settle(D, 300)

        # ---- Live-Buchführung (simulierte Gegenstelle) ----
        r = await D.evaluate("""(async()=>{const s=new PeerSession(); const out=[]; s.send=async m=>{out.push(m)}; s.peerName='Ton-iPad';
          const ids=await Repo.missingBlobs(); s.gotMeta=true; ids.forEach(b=>s.need.add(b)); s.needTotal=ids.length;
          // Gegenstelle hat ein Bild selbst nicht, zwei schon – in schneller Folge (Reihenfolge muss stimmen)
          s._enqueue({t:'blob', id:ids[0], full:null, thumb:null});
          await s._q; const synced0=Sync.state.log[0].msg;
          s.pc.close(); return [ids.length, s.need.size, s.lack.size, synced0]})()""")
        ok(r[0] == 3 and r[1] == 2 and r[2] == 1, f'2. Live: „habe ich nicht“ wird gemerkt, nicht still als erledigt gezählt ({r[:3]})')
        r = await D.evaluate("""(async()=>{const s=new PeerSession(); s.send=async()=>{}; s.peerName='Ton-iPad';
          const ids=await Repo.missingBlobs(); s.gotMeta=true; ids.forEach(b=>s.need.add(b)); s.needTotal=ids.length;
          ids.forEach(id=>s._enqueue({t:'blob', id, full:null, thumb:null})); await s._q; await new Promise(r=>setTimeout(r,600));
          const log=Sync.state.log.slice(0,3).map(l=>l.msg); s.pc.close(); return [log, Sync.status().label]})()""")
        ok(any('3 Bilder fehlen auch auf Ton-iPad' in x for x in r[0]) and r[1] == '3 Bilder fehlen', f'2. Live: fehlende Bilder der Gegenstelle im Protokoll, Pille bleibt ehrlich ({r})')
        r = await D.evaluate("""(async()=>{const s=new PeerSession(); s.send=async()=>{}; s.peerName='Ton-iPad'; s.need.add('abc'); s.need.add('def'); s._closed(); await new Promise(r=>setTimeout(r,200));
          return Sync.state.log[0].msg})()""")
        ok('getrennt, bevor alle Bilder da waren (2 Bilder fehlen)' in r, f'2. Abbruch mitten in der Bildübertragung steht im Protokoll ({r[:90]})')
        # Reihenfolge: Nachrichten werden nacheinander verarbeitet
        r = await D.evaluate("""(async()=>{const s=new PeerSession(); const seen=[]; const h=s._handle.bind(s); s._handle=async m=>{seen.push('start '+m.n); await new Promise(r=>setTimeout(r, m.n===1?120:5)); seen.push('end '+m.n)};
          s._enqueue({n:1}); s._enqueue({n:2}); s._enqueue({n:3}); await s._q; s.pc.close(); return seen.join(',')})()""")
        ok(r == 'start 1,end 1,start 2,end 2,start 3,end 3', f'2. Live-Nachrichten strikt nacheinander ({r})')
        # Live echt zwischen zwei Geräten (Datenkanal): D bekommt die Bilder von A
        try:
            o = await A.evaluate("(async()=>{window.__s=new PeerSession(); return await __s.createOffer()})()")
            a = await D.evaluate("async o=>{window.__s=new PeerSession(); return await __s.acceptOffer(await PeerAdapter.decodeSignal(o))}", o)
            await A.evaluate("async a=>{await __s.acceptAnswer(await PeerAdapter.decodeSignal(a))}", a)
            await D.wait_for_function("window.__s && __s.initialDone", timeout=20000); await settle(D, 900)
            ok((await D.evaluate("(async()=>(await Repo.missingBlobs()).length)()")) == 0 and (await D.evaluate("Sync.status().label")) == 'Live',
               '2. Live-Abgleich holt die fehlenden Bilder (Pille „Live“, nichts fehlt)')
            # Foto während Live auf A → kommt auf D an
            await A.evaluate(f"(async()=>{{const ph=await __mk(77); await Repo.saveDraft({{id:null,showId:'{s1}',abt:'L',f:{{kreis:'399'}},photos:{{A:[{{photoId:null,b:ph.b,w:ph.w,h:ph.h,full:ph.full,thumb:ph.thumb}}],E:[]}}}})}})()")
            await D.wait_for_function("[...Repo.entries.values()].some(e=>e.f.kreis==='399')", timeout=10000); await settle(D, 1200)
            ok((await D.evaluate("(async()=>(await Repo.missingBlobs()).length)()")) == 0, '2. Live: neues Foto samt Bild auf dem anderen Gerät')
            await A.evaluate("__s.close()"); await D.evaluate("__s.close()")
        except Exception as ex:
            ok(False, '2. Live-Abgleich: ' + str(ex)[:160])

        # ---- Mischbetrieb mit 2.9.0 ----
        if URL_ALT:
            cO, O = await newpage(b, name='2.9.0', url=URL_ALT, depts=['L'])
            ok(await O.evaluate('APP_VERSION') == '2.9.0', 'Zweiter Ordner ist 2.9.0')
            txt, cnt = await pkg(A)
            st = await imp(O, txt)
            ok(not st.get('err') and not st.get('ungueltig') and st.get('missing') == 0, f'2. Paket 2.9.1 → 2.9.0 ohne Meldung gelesen ({st})')
            await O.evaluate(MK)
            await O.evaluate(f"(async()=>{{const ph=await __mk(10); await Repo.saveDraft({{id:null,showId:'{s1}',abt:'L',f:{{kreis:'388'}},photos:{{A:[{{photoId:null,b:ph.b,w:ph.w,h:ph.h,full:ph.full,thumb:ph.thumb}}],E:[]}}}})}})()")
            txt = await O.evaluate("(async()=>{const r=await Sync.buildPackage({type:'sync',since:0,depts:null}); return await r.blob.text()})()")
            st = await imp(A, txt)
            ok(not st.get('err') and not st.get('ungueltig') and st.get('missing') == 0, f'2. Paket 2.9.0 → 2.9.1 ohne Meldung ({st})')
            await cO.close()
        for c_ in (cA, cB, cC, cD): await c_.close()

        # ================= 3. Galerie =================
        print('--- 3. Galerie')
        cG, G = await newpage(b, name='Galerie', depts=['L', 'R'])
        jpg = bytes(await G.evaluate("__jpg(1600, 1200)"))
        bad = b'\xff\xd8\xff\xe0' + os.urandom(1500)
        sg = await make_show(G, 1, 'Galerie', 500)
        # a) Einzelfoto-Modus: zwei Fotos ausgewählt → eines, mit Hinweis
        await G.evaluate("window.__shots=0; window.__camDone=Camera.open({abt:'R',kat:'A',title:'Einzeln',single:true,forceApp:true,onShot:p=>{__shots++; p.catch(()=>{})}}).then(()=>'zu'); 1")
        await settle(G, 600)
        ok(await G.evaluate("!document.querySelector('.cam input[type=file]:not([capture])').multiple"), '3. Einzelfoto: Mediathek erlaubt nur ein Foto')
        await G.set_input_files('.cam input[type=file]:not([capture])', files=[{'name': 'a.jpg', 'mimeType': 'image/jpeg', 'buffer': jpg}])
        await settle(G, 900)
        r = await G.evaluate("(async()=>[__shots, await Promise.race([__camDone, new Promise(r=>setTimeout(()=>r('offen'),500))])])()")
        ok(r == [1, 'zu'], f'3. Einzelfoto aus der Mediathek: genau ein Foto, Kamera zu ({r})')
        # b) Requisite: takePhoto über Kamera mit Serienaufnahme → genau ein Foto, Kamera schließt
        await G.evaluate("Settings.set({burst:true})")
        await G.evaluate("window.__tp=Req.takePhoto('Übersichtsfoto'); 1"); await settle(G, 1500)
        has_cam = await G.evaluate("!!(document.querySelector('.cam video') && document.querySelector('.cam video').videoWidth)")
        if has_cam:
            await G.click('.cam [data-a=shot]'); await settle(G, 900)
            r = await G.evaluate("(async()=>{const p=await Promise.race([__tp, new Promise(r=>setTimeout(()=>r('offen'),3000))]); return [p && p.b ? 'foto' : p, !!document.querySelector('.cam')]})()")
            ok(r == ['foto', False], f'3. Requisite-Einzelfoto mit Serienaufnahme: Kamera schließt nach dem Foto ({r})')
        else:
            ok(False, '3. Requisite-Einzelfoto: simulierte Kamera lief nicht')
        await G.evaluate("Settings.set({burst:false})")
        # c) Ersetzen mit unlesbarem Foto: das alte bleibt
        await G.evaluate(f"location.hash='#/show/{sg}'"); await settle(G, 500)
        await G.evaluate("App.state.edit=true; App.render()"); await settle(G, 300)
        eid = await G.evaluate(f"Repo.entriesOf('{sg}')[0].id")
        old = await G.evaluate(f"Repo.photosOf('{eid}','A')[0].id")
        await G.evaluate(f"Editor.open({{showId:'{sg}', entryId:'{eid}'}})"); await settle(G, 500)
        await G.click('[data-editor] .pgrid[data-k=A] .slot:not(.add) >> nth=0'); await settle(G, 300)
        await G.click('.dialog .btn:has-text("Ersetzen")'); await settle(G, 900)
        await G.set_input_files('.cam input[type=file]:not([capture])', files=[{'name': 'kaputt.jpg', 'mimeType': 'image/jpeg', 'buffer': bad}])
        await settle(G, 2500)
        dlg = await G.evaluate("[document.querySelector('.dialog h2')?.textContent||'', document.querySelector('.dialog p')?.textContent||'']")
        n = await G.evaluate("document.querySelectorAll('[data-editor] .pgrid[data-k=A] .slot:not(.add)').length")
        ok(n == 1 and 'nicht übernommen' in dlg[0] and 'kaputt.jpg' in dlg[1], f'3. Ersetzen mit unlesbarem Foto: altes Foto bleibt, Dialog nennt die Datei ({n}, {dlg[0]})')
        if dlg[0]: await G.click('.dialog .btn'); await settle(G, 300)
        await G.click('[data-editor] .sheet-h [data-act=save]'); await settle(G, 700)
        ok(await G.evaluate(f"Repo.photosOf('{eid}','A').map(p=>p.id).join()") == old, '3. Gespeichert: das ursprüngliche Foto ist noch da')
        # d) Mehrere aus der Galerie, eines kaputt: Dialog erst nach dem Schließen der Kamera, bleibt stehen
        await G.evaluate(f"Editor.open({{showId:'{sg}', abt:'L'}})"); await settle(G, 400)
        await G.fill('[data-editor] [name=kreis]', '555')
        await G.click('[data-editor] .pk[data-k=A] [data-act=cam]'); await settle(G, 800)
        await G.set_input_files('.cam input[type=file][multiple]', files=[{'name': 'g1.jpg', 'mimeType': 'image/jpeg', 'buffer': jpg}, {'name': 'kaputt2.jpg', 'mimeType': 'image/jpeg', 'buffer': bad}, {'name': 'g3.jpg', 'mimeType': 'image/jpeg', 'buffer': jpg}])
        await settle(G, 2500)
        if await G.evaluate("!!document.querySelector('.cam')"):
            ok(not await G.evaluate("!!document.querySelector('.scrim.dlg')"), '3. Kein Dialog unter der offenen Kamera')
            await G.click('.cam [data-a=done]'); await settle(G, 1200)
        await settle(G, 6500)        # länger als jeder Toast
        dlg = await G.evaluate("[document.querySelector('.dialog h2')?.textContent||'', document.querySelector('.dialog p')?.textContent||'']")
        n = await G.evaluate("document.querySelectorAll('[data-editor] .pgrid[data-k=A] .slot:not(.add)').length")
        ok(n == 2 and 'nicht übernommen' in dlg[0] and 'kaputt2.jpg' in dlg[1], f'3. Galerie: 2 von 3 übernommen, Dialog bleibt stehen und nennt die Datei ({n}, {dlg})')
        if dlg[0]: await G.click('.dialog .btn'); await settle(G, 300)
        ok(await G.evaluate("Photo._snapUsed") == 0, '3. Gesicherte Bytes wieder freigegeben')
        await G.click('[data-editor] .sheet-h [data-act=save]'); await settle(G, 700)
        ok(await G.evaluate(f"(()=>{{const e=Repo.entriesOf('{sg}').find(x=>x.f.kreis==='555'); return e && Repo.photosOf(e.id,'A').length===2}})()"), '3. Eintrag mit 2 Galerie-Fotos gespeichert')
        # e) Bytes werden sofort gelesen
        r = await G.evaluate("(async t=>{const f=new File([new Uint8Array(t)],'x.jpg',{type:'image/jpeg'}); const s=await Photo.snapshot(f); const same=s.file!==f && s.file.size===f.size; Photo._snapUsed-=s.bytes; return [same, s.bytes===f.size, Photo._snapUsed]})", list(jpg))
        ok(r == [True, True, 0], f'3. Datei wird sofort in den Speicher gelesen ({r})')
        await cG.close()

        # ================= 4. Auslöse-Animation =================
        print('--- 4. Animation')
        for reduced in (False, True):
            cK, K = await newpage(b, name='Kamera' + (' ruhig' if reduced else ''), reduced=reduced)
            await K.evaluate("Settings.set({burst:true})")
            await K.evaluate("window.__n=0; void Camera.open({abt:'L',kat:'A',title:'Test',onShot:p=>{__n++},allowKatSwitch:true,forceApp:true})")
            await K.wait_for_function("document.querySelector('.cam video') && document.querySelector('.cam video').videoWidth > 0", timeout=10000)
            await K.click('.cam [data-a=shot]'); await K.wait_for_timeout(90)
            r = await K.evaluate("[!!document.querySelector('.flyshot'), !!document.querySelector('.cam .vf .shut.go'), document.querySelector('.cam .shutter').classList.contains('press'), document.querySelector('.cam .vf').classList.contains('shotok'), (document.querySelector('.cam .strip img')||{}).src?.slice(0,10)]")
            if not reduced:
                ok(r[0] and r[1] and r[2] and r[4] in ('data:image', 'blob:http:'), f'4. Auslösen: Verschluss, Bild fliegt in die Leiste, Auslöser gibt nach, Vorschau sofort ({r})')
                await K.wait_for_timeout(1300)
                ok(not await K.evaluate("!!document.querySelector('.flyshot')"), '4. Flug-Bild danach entfernt')
                for th in ('dark', 'red'):
                    await K.evaluate(f"document.documentElement.dataset.theme='{th}'")
                    await K.click('.cam [data-a=shot]'); await K.wait_for_timeout(60)
                    bg = await K.evaluate("getComputedStyle(document.querySelector('.cam .vf .shut')).backgroundColor")
                    ok(bg in ('rgb(0, 0, 0)',), f'4. {th}: Verschluss dunkel, kein heller Blitz ({bg})')
                    await K.wait_for_timeout(1300)
            else:
                ok(not r[0] and r[3] and r[2], f'4. „Bewegung reduzieren“: keine Bewegung, dafür Rahmen ({r})')
            await K.evaluate("document.querySelector('.cam [data-a=done]').click()"); await K.wait_for_timeout(300)
            n = await K.evaluate("__n")
            ok(n >= 1 and not await K.evaluate("!!document.querySelector('.cam')"), f'4. Fotos übergeben, Kamera zu ({n})')
            await cK.close()
        # Einzel-Auslösung (ohne Serie) schließt kurz danach – zweites Tippen erzeugt kein zweites Foto
        cK, K = await newpage(b, name='Kamera einzeln')
        await K.evaluate("Settings.set({burst:false})")
        await K.evaluate("window.__n=0; window.__cd=Camera.open({abt:'L',kat:'A',title:'Test',onShot:p=>{__n++},forceApp:true}).then(()=>'zu'); 1")
        await K.wait_for_function("document.querySelector('.cam video') && document.querySelector('.cam video').videoWidth > 0", timeout=10000)
        await K.evaluate("document.querySelector('.cam [data-a=shot]').click(); document.querySelector('.cam [data-a=shot]').click()")
        r = await K.evaluate("(async()=>[await Promise.race([__cd, new Promise(r=>setTimeout(()=>r('offen'),1500))]), __n])()")
        ok(r == ['zu', 1], f'4. Ohne Serie: ein Foto, Kamera schließt nach der Rückmeldung ({r})')
        await cK.close()

        await b.close()
    errs = [e for e in ERRS if 'favicon' not in e[1]]
    ok(not errs, 'Keine Seitenfehler ' + ('' if not errs else str(errs[:4])))
    print('\nALLES OK' if not fails else f'\n{len(fails)} FEHLER:\n  ' + '\n  '.join(fails))
    sys.exit(1 if fails else 0)

asyncio.run(main())
