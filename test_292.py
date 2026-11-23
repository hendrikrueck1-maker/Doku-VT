"""Doku VT 2.9.2 – Anzeige ab Karte 61 (Python + Playwright/Chromium).
Aufruf: python3 test_292.py <ordner>
Lange Listen werden in Stücken zu je 60 Karten gezeichnet. Bis 2.9.1 hingen die nachgeladenen Karten (ab Karte 61) lose in der
Liste statt im Karten-Container: In Großbild und Kachelansicht stand der Kopf unten, das Foto klein am Rand.
Geprüft wird jede Karte in Großbild, Kachel und Liste, mit Abschnitten (Alle), ohne Abschnitte (nur Aufbau), mit einem Abschnittswechsel
mitten im 2. Stück und über drei Stücke, auf iPad hoch, iPad quer und Smartphone."""
import asyncio, sys, http.server, threading, functools, os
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

# 70 Kreise mit Aufbau-Foto, davon 70 auch mit Einleuchten-Foto → 140 Karten: Stück 1 = 60 Aufbau, Stück 2 = 10 Aufbau + 50 Einleuchten
# (Abschnittswechsel mitten im Stück), Stück 3 = 20 Einleuchten
SEED = """(async()=>{ const s = await Repo.createShow('Lange Liste', ['L'], 'Großes Haus'); const es = [], ps = [];
  const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d');
  for (let i = 1; i <= 70; i++) {
    const e = Rec.create({ showId: s.id }, { abt: 'L', kreis: String(i), gruppe: String(i % 7), chkA: false, chkE: false, del: false }); es.push(e);
    for (const k of ['A', 'E']) { g.fillStyle = `hsl(${i * 5},60%,${k === 'A' ? 35 : 55}%)`; g.fillRect(0, 0, 64, 64);
      const p = await Photo.fromCanvas(c, 0.6); ps.push(Rec.create({ showId: s.id, b: p.b, w: p.w, h: p.h }, { entryId: e.id, kat: k, ord: 0, label: '', del: false })); }
  }
  await Repo._write({ entries: es, photos: ps }); return s.id })()"""

CHECK = """((view) => { const cards = [...document.querySelectorAll('[data-key]')].filter(c => c.tagName === 'ARTICLE' && c.classList.contains('card'));
  const want = view === 'grid' ? 'grid' : view === 'big' ? 'big' : null;
  const lose = cards.filter(c => !c.parentElement.classList.contains('cards') || (want && !c.parentElement.classList.contains(want)));
  const conts = [...document.querySelectorAll('.cards')].map(c => c.children.length);
  const sects = [...document.querySelectorAll('.sect .n')].map(n => +n.textContent);
  const empty = [...document.querySelectorAll('.cards')].filter(c => !c.children.length).length;
  // Großbild: Kopf oben in der Karte, Foto in voller Breite
  let geo = true;
  if (view === 'big') for (const c of cards) { const h = c.querySelector('.bighead'), t = c.querySelector('.th'); if (!h || !t) { geo = false; break; }
    const hb = h.getBoundingClientRect(), cb = c.getBoundingClientRect(), tb = t.getBoundingClientRect();
    if (Math.abs(hb.top - cb.top) > 4 && getComputedStyle(c.querySelector('.bigsticky')).position !== 'sticky') { geo = false; break; }
    if (tb.width < Math.min(280, cb.width * 0.8)) { geo = false; break; } }   // Foto groß (mind. 280 px bzw. fast volle Breite), nicht 72-px-Vorschau
  return { n: cards.length, lose: lose.length, conts, sects, empty, geo, foot: !!document.querySelector('.listfoot') } })"""

async def all_loaded(p, n):
    for _ in range(40):
        got = await p.evaluate("document.querySelectorAll('article.card[data-key]').length")
        if got >= n and await p.evaluate("!!document.querySelector('.listfoot')"): return got
        await p.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)"); await p.wait_for_timeout(250)
    return await p.evaluate("document.querySelectorAll('article.card[data-key]').length")

async def run(b, w, h, name):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, service_workers='block', locale='de-DE', timezone_id='Europe/Berlin')
    p = await ctx.new_page()
    p.on('pageerror', lambda e: ERRS.append((name, str(e)[:300])))
    p.on('console', lambda m: ERRS.append((name, 'console: ' + m.text[:300])) if m.type == 'error' else None)
    await p.goto(URL); await p.wait_for_function('window.Boot && Boot.started', timeout=30000)
    await p.evaluate("(async()=>{await Settings.set({demoOnFirstStart:false}); await Store.tx(['shows','entries','photos','fulls','thumbs','meta'],'readwrite',s=>{['shows','entries','photos','fulls','thumbs'].forEach(n=>s[n].clear())}); await Store.metaSet('demoDone',true);})()")
    await p.reload(); await p.wait_for_function('window.Boot && Boot.started', timeout=30000)
    await p.evaluate("Settings.set({depts:['L']})")
    sid = await p.evaluate(SEED)
    for view in ('big', 'grid', 'list'):
        for kat, total, sects in (('all', 140, [70, 70]), ('A', 70, [])):
            await p.evaluate(f"Settings.set({{view:'{view}'}})")
            await p.evaluate(f"location.hash='#/show/{sid}'"); await p.wait_for_timeout(400)
            await p.evaluate("location.hash='#/'"); await p.wait_for_timeout(200)
            await p.evaluate(f"location.hash='#/show/{sid}'"); await p.wait_for_timeout(600)
            await p.click(f'[data-kat="{kat}"]'); await p.wait_for_timeout(400)
            await p.evaluate("window.scrollTo(0,0)")
            got = await all_loaded(p, total)
            r = await p.evaluate(CHECK + f"('{view}')")
            tag = f'{name} {view:4} {"Alle" if kat == "all" else "Aufbau"}'
            ok(got == total and r['n'] == total, f'{tag}: alle {total} Karten gezeichnet ({r["n"]})')
            ok(r['lose'] == 0, f'{tag}: jede Karte im Karten-Container (lose: {r["lose"]})')
            ok(r['empty'] == 0 and sum(r['conts']) == total, f'{tag}: keine leeren Container, Summe stimmt {r["conts"]}')
            if sects: ok(r['sects'] == sects and r['conts'] == sects, f'{tag}: Abschnitte Aufbau/Einleuchten vollständig {r["conts"]}')
            else: ok(r['conts'] == [total], f'{tag}: ohne Abschnitt ein einziger Container {r["conts"]}')
            if view == 'big': ok(r['geo'], f'{tag}: Großbild-Kopf oben, Fotos groß – auch ab Karte 61')
            ok(r['foot'], f'{tag}: Listenende mit Kartenzahl')
    await ctx.close()

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        await run(b, 820, 1180, 'iPad hoch')
        await run(b, 1180, 820, 'iPad quer')
        await run(b, 393, 852, 'iPhone')
        await b.close()
    ok(not ERRS, f'keine Fehler in der Konsole {ERRS[:3]}')
    print(f'\n{"ALLES OK" if not fails else str(len(fails)) + " FEHLER"} – test_292.py')
    sys.exit(1 if fails else 0)
asyncio.run(main())
