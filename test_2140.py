"""Doku VT 2.14.0 – im PDF wird kein Text mehr gekürzt. Aufruf: python3 test_2140.py <ordner>
Überlange Texte in jedem Feld aller Abteilungen, jeder endet mit einem eindeutigen Wort (ZZ…). Geprüft wird im fertigen PDF
(pdftotext, qpdf): jedes Endwort da, kein „…“, nichts außerhalb der Seite, nichts übereinander, Seitenverweise stimmen,
Plakette nennt den Abschnitt. Dazu der Originalfall „Tiere im Hotel“, Cue-PDF und Protokoll der Checkliste."""
import asyncio, sys, os, re, subprocess
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else H)
src = open(os.path.join(H, 'test_2120.py'), encoding='utf-8').read().split('async def main')[0].replace('os.path.dirname(os.path.abspath(__file__))', repr(H))
sys.argv = [sys.argv[0], ROOT]; exec(src)
OUT = '/tmp/pdf2140'; os.makedirs(OUT, exist_ok=True)
HOTEL = """Bei Umzügen helfen:

Beim Werkzeugschrank:

Ulli Melone abnehmen



Beim Requisitentisch:

Valentin ( Waschbär auf Huhn): Brille, Catcher, Tasche, Gabel abnehmen

Alicia: Servierglocke anreichen

Ulli (Huhn auf Inspektor): Hemdgummibänder (bekommen wir vom Kostüm) über die arme ziehen (Metallverschluss soll nach Hinten / zum Körper schauen

Valentin (Huhn auf Waschbär): oberen Sachen anreichen

Ingo: Waschbärbrille abnehmen
"""
JS = """window.__tok = []; window.T = (name, words) => { const t = 'ZZ' + name.replace(/[^A-Za-z0-9]/g, '') + (window.__tok.length + 100) + 'Q'; window.__tok.push(t);
  const w = ['Kabel', 'gesichert,', 'erst', 'nach', 'Freigabe', 'der', 'Inspizienz', 'abnehmen', 'und', 'zurück', 'auf', 'den', 'Tisch.']; let s = ''; for (let i = 0; i < words; i++) s += w[i % w.length] + (i % 31 === 30 ? '\\n\\n' : ' '); return s + t; };
window.PH = async () => { const c = document.createElement('canvas'); c.width = c.height = 400; const x = c.getContext('2d'); x.fillStyle = '#468'; x.fillRect(0, 0, 400, 400); const r = await Photo.fromCanvas(c); return { photoId: null, b: r.b, w: 400, h: 400, full: r.full, thumb: r.thumb }; };
window.SHOW = async (K) => {                         // K = Faktor für die Textlänge
  window.__tok = []; const U = () => Utils.uuid(), s = await Repo.createShow('Alles ' + T('titel', 6), ['L', 'T', 'B', 'R'], 'Großes Haus', {}), id = s.id, f = {};
  ['notiz', 'einrichtung', 'einrichtungT', 'einrichtungB', 'einrichtungR'].forEach(k => f[k] = T(k, 60 * K));
  ['zustL', 'zustT', 'zustB', 'zustR'].forEach(k => f[k] = T(k, 12)); f.dauer = '95 min';
  for (const [pre, d] of [['bl:', 'L'], ['bt:', 'T'], ['b:', 'B']]) ['grund', 'im', 'pause', 'ende'].forEach((a, i) => { for (let n = 0; n < 2; n++) f[pre + U()] = { abschnitt: a, text: T('abl' + d + a, n ? 8 : 90 * K), ord: n, entryId: '', del: false }; });
  const ps = []; for (let i = 0; i < 14; i++) { const k = 'rp:' + U(); ps.push(k); f[k] = { rolle: T('rolle', 2), darsteller: T('person', 1), ord: i, del: false }; }
  const ort = 'ro:' + U(); f[ort] = { name: T('ort', 3), notiz: T('ortnotiz', 40 * K), foto: '', cap: '', ord: 1, del: false };
  const abs = {}; for (const [typ, o] of [['vor', 1], ['teil', 2], ['pause', 3], ['nach', 4]]) { const k = 'ra:' + U(); abs[typ] = k; f[k] = { typ, name: '', notiz: T('abnotiz' + typ, 30 * K), ord: o, del: false }; }
  await Repo.patchShow(id, f);
  const D = async (abt, fl, A = 0, E = 0) => { const a = [], e = []; for (let i = 0; i < A; i++) a.push(await PH()); for (let i = 0; i < E; i++) e.push(await PH()); return Repo.saveDraft({ id: null, showId: id, abt, f: fl, photos: { A: a, E: e } }); };
  for (const [a, e] of [[1, 2], [5, 0], [0, 0]]) {
    await D('L', { kreis: Array.from({ length: 30 }, (_, i) => 100 + i).join('+') + '+' + T('kreis', 0), gruppe: T('gruppe', 4), filter: T('filter', 4), adresse: T('adresse', 4), position: T('elem', 12), warnung: T('warn', 40 * K), bemerkung: T('bem', 120 * K) }, a, e);
    await D('T', { kanal: T('kanal', 3), bemerkung: T('bemT', 120 * K), warnung: T('warnT', 20) }, a, e);
    await D('B', { element: T('elemB', 10), bemerkung: T('bemB', 120 * K), warnung: T('warnB', 20) }, a, e);
    await D('R', { was: T('was', 8), ortId: ort, ort: 'x', stelle: T('stelle', 14), personIds: ps.slice(0, 5), zuAndere: T('zuand', 1), wofuer: T('wofuer', 14), uebergabe: T('ueb', 10), sicherheit: 'waffe', markierung: T('mark', 6), bemerkung: T('bemR', 120 * K), menge: '3', pflege: T('pflege', 20), verbleib: T('verbl', 20), abschnitte: [abs.teil], art: ['verbrauch'] }, a, 0);
  }
  const g = Repo.entriesOf(id).find(x => abtOf(x) === 'R'), l = Repo.entriesOf(id).find(x => abtOf(x) === 'L'), p = {};
  for (const typ of ['vor', 'teil', 'pause', 'nach']) for (let n = 0; n < 3; n++) p['rs:' + U()] = { text: T('step' + typ, [10, 70 * K, 500 * K][n]), abschnitt: abs[typ], zeit: { art: 'im', min: 45 }, ausloeser: [{ typ: 'stichwort', wert: T('stich', 14) }], gegenstand: n ? '' : g.id, ortId: ort, sicherheit: n ? '' : 'pyro', ord: n, del: false };
  p['bl:' + U()] = { abschnitt: 'im', text: T('mitverweis', 60), ord: 9, entryId: l.id, del: false };
  await Repo.patchShow(id, p); return id; };"""
def text(path, *a): return subprocess.run(['pdftotext', *a, path, '-'], capture_output=True, text=True).stdout
async def save(p, expr, name):
    path = f'{OUT}/{name}.pdf'
    await p.evaluate(f"(async()=>{{const b=await {expr}; window._pdf=Array.from(new Uint8Array(await b.arrayBuffer()))}})()")
    open(path, 'wb').write(bytes(await p.evaluate('window._pdf'))); return path
def check(path, tokens, name):
    ok(subprocess.run(['qpdf', '--check', path], capture_output=True).returncode == 0, f'{name}: gültiges PDF')
    raw = re.sub(r'\s+', '', text(path)); miss = [t for t in tokens if t not in raw]
    ok(not miss, f'{name}: alle {len(tokens)} Texte bis zum letzten Wort da {miss[:8]}')
    cut = [ln for ln in text(path, '-layout').splitlines() if '…' in ln and 'Doku VT 2' not in ln]
    ok(not cut, f'{name}: nirgends „…“ {cut[:3]}')
    pages = re.findall(r'<page [^>]*>(.*?)</page>', text(path, '-bbox'), re.S); bad, over = [], []
    for n, pg in enumerate(pages, 1):
        ws = [(float(a), float(b), float(c), float(d), t) for a, b, c, d, t in re.findall(r'<word xMin="([\d.-]+)" yMin="([\d.-]+)" xMax="([\d.-]+)" yMax="([\d.-]+)">(.*?)</word>', pg)]
        bad += [(n, w[4]) for w in ws if w[2] > 596 or w[0] < 0 or w[3] > 842 or w[1] < 0 or (w[3] > 812 and w[1] < 806 and not w[4].startswith('Seite'))]
        ws.sort(key=lambda w: w[1])
        for i, a in enumerate(ws):
            for b in ws[i + 1:]:
                if b[1] > a[3]: break
                ox, oy = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
                if ox > 1.5 and oy > .45 * min(a[3] - a[1], b[3] - b[1]): over.append((n, a[4], b[4]))
    ok(not bad, f'{name}: nichts außerhalb der {len(pages)} Seiten {bad[:4]}'); ok(not over, f'{name}: nichts übereinander {over[:4]}')
    lay = text(path, '-layout').split('\f')
    refs = [(i + 1, int(m)) for i, t in enumerate(lay) for m in re.findall(r'Text geht weiter auf Seite (\d+)', t)]
    ok(all('FORTSETZUNG' in lay[b - 1].upper() for _, b in refs), f'{name}: {len(refs)} Verweise „Text geht weiter auf Seite …“ stimmen')
    leer = [i + 1 for i, t in enumerate(lay[:-1]) if len(re.sub(r'\s+', '', t)) < 150 and 'ohneFotos' not in re.sub(r'\s+', '', t)]
    return lay, leer

async def main():
    srv, URL = serve(ROOT)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx, A = await page(b, URL); await A.evaluate(JS + ';1')
        print('--- Originalfall „Tiere im Hotel“')
        sid = await A.evaluate("""async txt => { const U = () => Utils.uuid(), s = await Repo.createShow('Tiere im Hotel', ['R'], 'Großes Haus', {}), a = 'ra:' + U(), o1 = 'ro:' + U(), o2 = 'ro:' + U(), f = {};
          f[a] = { typ: 'teil', name: '', notiz: '', ord: 1, del: false }; f[o1] = { name: 'Hinterbühne', ord: 1, del: false }; f[o2] = { name: 'Seitenbühne rechts', ord: 2, del: false };
          for (let i = 0; i < 9; i++) f['rs:' + U()] = { text: 'Schritt ' + (i + 1) + ' davor', abschnitt: a, zeit: { art: 'im', min: i * 5 }, ausloeser: [], ortId: o2, ord: i, del: false };
          f['rs:' + U()] = { text: txt, abschnitt: a, zeit: { art: 'im', min: 45 }, ausloeser: [], ortId: o1, ord: 20, del: false };
          f['rs:' + U()] = { text: 'Direkt danach Handpuppe nehmen, Michaela Handpuppe aufhalten, hinter Ingo die Bärentür schließen', abschnitt: a, zeit: null, ausloeser: [{ typ: 'stichwort', wert: 'Ingo nach Umzug (von Waschbär zu Bär) zur Bärentür folgen' }], ortId: o2, ord: 21, del: false };
          await Repo.patchShow(s.id, f); return s.id; }""", HOTEL)
        path = await save(A, f"Pdf.build('{sid}',{{kat:'all',depts:['R'],cover:false}})", 'hotel'); lay, _ = check(path, [], 'Hotel')
        flat = re.sub(r'\s+', ' ', ' '.join(lay)); want = [re.sub(r'\s+', ' ', x).strip() for x in HOTEL.split('\n') if x.strip()]
        ok(all(x in flat for x in want), f'alle {len(want)} Absätze gedruckt {[x for x in want if x not in flat]}')
        ok('REQUISITE · ABLAUF' in flat and '(F.)' not in flat and 'EINRICHTEN' not in flat, 'Plakette „REQUISITE · ABLAUF“, kein „(F.)“')
        ok(len(lay) == 3 and 'TEIL 1 (Fortsetzung)' in lay[1] and 'Fortsetzung' not in lay[0], 'Folgeseite nennt den Teil'); ok('Bei Umzügen' in lay[1] and 'Ingo: Waschbärbrille' in lay[1], 'der lange Schritt bleibt auf einer Seite zusammen')
        for K, nm in ((1, 'mittel'), (4, 'riesig')):
            print(f'--- Alle Felder überlang ({nm})')
            sid = await A.evaluate(f'SHOW({K})'); tok = await A.evaluate('__tok')
            for rs in ('ort', 'person'):
                path = await save(A, f"Pdf.build('{sid}',{{kat:'all',depts:['L','T','B','R'],cover:true,rsort:'{rs}'}})", f'alles_{nm}_{rs}')
                lay, leer = check(path, [t for t in tok if rs == 'ort' or 'ortnotiz' not in t], f'Gesamt-PDF {nm}/{rs}'); ok(not leer, f'keine fast leeren Seiten {leer}')
            toc = [(m.group(1), int(m.group(2))) for t in lay[:12] if 'Inhalt' in t or 'KAPITEL' not in t for m in re.finditer(r'^\s*(1\d\d\+1\d\d\+\S*).*?\s(\d+)\s*$', t, re.M)]
            ok(bool(toc) and all('KREIS' in lay[n - 1].upper() for _, n in toc), f'Inhaltsverzeichnis zeigt auf die richtigen Seiten ({len(toc)} geprüft)')
            for d in 'LTBR':
                path = await save(A, f"Pdf.build('{sid}',{{kat:'all',depts:['{d}'],cover:false}})", f'nur_{d}_{nm}'); lay, leer = check(path, [], f'nur {d} {nm}')
                ok('(F.)' not in ' '.join(lay), f'nur {d}: kein „(F.)“')
            # Überschrift nie allein am Seitenende
            lay = text(f'{OUT}/nur_L_{nm}.pdf', '-layout').split('\f')
            ok(not [i for i, t in enumerate(lay) if [x.strip() for x in t.splitlines() if x.strip() and 'Doku VT' not in x][-1:] in (['ABLAUF'], ['VOR DER VORSTELLUNG'])], 'keine Überschrift allein am Seitenende')
            rid = await A.evaluate(f"RunList.create('{sid}').then(r => r.id)"); tk = await A.evaluate(f"RunList.items('{sid}',['L','T','B','R']).map(i => (i.text.match(/ZZ\\w+Q/g) || []).pop()).filter(Boolean)")
            path = await save(A, f"Pdf.buildRun('{sid}','{rid}',['L','T','B','R'])", f'protokoll_{nm}'); raw = re.sub(r'\s+', '', text(path))
            ok(len(tk) > 20 and all(t in raw for t in tk), f'Protokoll der Checkliste: alle {len(tk)} Punkte vollständig {[t for t in tk if t not in raw][:5]}')
        print('--- Cue-PDF')
        lid = await A.evaluate("""async () => { __tok = []; const l = await Cues.createList({ titel: 'Cues ' + T('ctitel', 20) }); await Repo._write({ cuelists: [Rec.patch(Cues.list(l.id), { notiz: T('lnotiz', 900) })] });
          const cs = [], is = []; for (let i = 1; i < 5; i++) { const c = Cues.newCue(l.id, String(i), { name: T('cname', i * 8), notiz: T('cnotiz', [10, 120, 400, 1500][i - 1]) }); cs.push(c); if (i === 4) continue;
            const r = await PH(); await Repo._write({ fulls: [{ id: r.b, d: r.full }], thumbs: [{ id: r.b, d: r.thumb }] }); is.push(Rec.create({ listId: l.id }, { cueId: c.id, ord: 0, b: r.b, o: '', w: 400, h: 400, notiz: T('bnotiz', [10, 120, 900][i - 1]), hinweis: T('bhinw', [8, 90, 500][i - 1]), del: false })); }
          await Repo._write({ cues: cs, cueimgs: is }); return l.id; }""")
        for cov in ('true', 'false'):
            path = await save(A, f"Pdf.buildCues('{lid}',{{cover:{cov}}})", f'cues_{cov}'); tk = await A.evaluate('__tok')
            if cov == 'false': tk = [t for t in tk if not re.match(r'ZZ(lnotiz|ctitel)', t)][:]; tk = [t for t in tk if t not in (await A.evaluate("Cues.cueByNr('%s','4').f.name + ' ' + Cues.cueByNr('%s','4').f.notiz" % (lid, lid)))]
            lay, leer = check(path, tk, f'Cue-PDF Deckblatt={cov}') if cov == 'true' else check_cue(path, tk)
            ok(not leer, f'keine fast leeren Seiten {leer}')
        await ctx.close(); await b.close()
    ok(not ERRS, f'keine Fehler in der Konsole {ERRS[:4]}')
    print('\nALLES OK – test_2140.py' if not fails else f'\n{len(fails)} FEHLER'); sys.exit(1 if fails else 0)
def check_cue(path, tk): return check(path, tk, 'Cue-PDF ohne Deckblatt')
asyncio.run(main())
