# Doku VT 2.9.2 – Dokumentation

Die App ist eine Datei (`index.html`, ca. 820 KB), keine Abhängigkeiten, kein CDN, keine Webfonts. Läuft per Doppelklick oder über GitHub Pages. Für Kamera und Live-Abgleich ist **https** nötig (also GitHub Pages), denn Browser geben die Kamera nur in sicheren Kontexten frei.

---

## 1. Architektur

| Modul | Aufgabe |
|---|---|
| `DEPT` (+ `abtOf`, `katName`, `katHex`, `fieldLabel`, `tagHtml`) | **Zentrale Konfiguration der Abteilungen** (ab 2.0.0): je Abteilung Name, Kurzname, Phasennamen, Foto-Phasen, Hauptfeld, Chips, Felder (mit Optionen wie `main`, `plus`, `req`, `extra`, `bool`, `qkeys`), PDF-Spalten und Farben. Editor, Karten, Detail, Bildansicht, Kamera und PDF lesen nur hier. Eine neue Abteilung = ein Eintrag in `DEPT` + `DEPT_ORDER` + drei Farbvariablen im CSS. |
| `Utils`, `Clock`, `ICONS` | Helfer, monotone Uhr für Zeitstempel, Inline-SVG-Icons |
| `Store` | IndexedDB, Stores: `shows`, `entries`, `photos` (nur Metadaten), `fulls`/`thumbs` (Bilddaten als ArrayBuffer), `meta` (Einstellungen, Sync-Zustand, ab 2.4.1 die Durchgänge der Vorstellungs-Checkliste unter `run:<id>`, ab 2.5.0 die Haus-Daten unter `house:<id>`). **Ab 2.4.1 ohne Versionsnummer geöffnet – es gibt nie ein Datenbank-Update** (ein Update wartet auf iPad/iPhone endlos, wenn eine eingefrorene Instanz im Hintergrund die Datenbank offen hält; das war das schwarze Startbild in 2.3.0/2.4.0). Der Speicher `runs` aus 2.3.0/2.4.0 wird, falls vorhanden, weiter gelesen. Antwortet der Speicher nicht, zeigt `Boot.wait()` nach 5 s einen Hinweis; Startfehler zeigt `Boot.fail()`. Alle Schreibvorgänge laufen in **einer atomaren Transaktion**; schlägt ein einzelner Request fehl, bricht die ganze Transaktion ab (ab 2.4.3, vorher wurde der Rest still committet). Ist der Speicher voll, gibt es eine klare Meldung „Es wurde NICHTS gespeichert“. |
| `Rec` | Datensatzformat mit **Zeitstempel je Feld** (`f` = Werte, `t` = Zeiten). Beim Merge gewinnt pro Feld der jüngere Wert. Löschen setzt das Feld `del` (Tombstone). `Rec.patch` vergibt nie einen älteren Zeitstempel als den bisherigen des Felds (ab 2.4.3, Schutz gegen vorgehende Geräteuhren). `Rec.valid` prüft fremde Datensätze: Kennungen nur `[A-Za-z0-9_.:-]` (bis 200 Zeichen), keine Feldnamen `__proto__`/`constructor`/`prototype`, Zeitstempel endliche Zahlen von 0 bis 8,64·10¹⁵ (gültiges Datum; ab 2.8.3 auch nach oben begrenzt), höchstens 20 000 Felder (ab 2.8.3, vorher 2 000 – Geräte mit 2.8.2 oder älter lehnen ab 2 000 ab) und 100 000 Zeichen je Text, Listenfelder der Requisite (`zustand`, `abschnitte`, `personIds`, `art`) nur als Liste (ab 2.8.3); `Repo._write` speichert eigene Texte über 100 000 Zeichen gar nicht erst (Meldung „zu lang … NICHTS gespeichert“); `Rec.sanitize` entfernt verschachtelte `__proto__`-Schlüssel. Außerhalb von `f`/`t` trägt jeder Datensatz die lokale Eingangszeit `rx` (ab 2.4.3, von `Repo._write` gesetzt, kein Merge-Feld). **Züge feldweise (ab 2.8.3):** Ein Zug `z:<id>` ist ein Objekt; `Rec.stampSub` vergibt je Angabe einen Zeitstempel (`_t`, dazu `_ft` = Feldzeit, `_b` = Grundzeit für fehlende Angaben, `~` = Ordnungsschlüssel vorn), `Rec.mergeSub` führt Angabe für Angabe zusammen (jüngere Zeit gewinnt, bei Gleichstand fester Vergleich), `Rec.canonSub` bringt jedes Zug-Objekt in eine feste Schreibweise. Stimmt `_ft` nicht mit der Feldzeit überein, hat ein Gerät mit 2.8.2 oder älter das Objekt geändert – dann gelten alle seine Angaben (und das Fehlen anderer) mit der Feldzeit, also wie früher das Ganze. Kommutativ, idempotent und assoziativ (Test mit 3000 Dreiergruppen und einer Simulation mit fünf Geräten, teils 2.8.2). |
| Papierkorb (`Repo.deletedShows`, `restoreShow`, ab 2.4.2) | Gelöschte Veranstaltungen bleiben als Tombstone erhalten. Wiederherstellen setzt `del: false` mit neuem Zeitstempel für die Veranstaltung und alles, was zusammen mit ihr gelöscht wurde. Ab 2.4.3 trägt jeder Löschvorgang eine Kennung `delGrp` (gleicher Zeitstempel wie `del`); zurück kommt nur, was diese Kennung hat und seitdem nicht neu gelöscht wurde (`t.del ≤ t.delGrp`). Ab 2.8.3 tragen einzeln gelöschte Einträge, Fotos und Durchgänge zusätzlich `delSelf` – sie kommen auch dann nicht zurück, wenn ein anderes Gerät ohne Abgleich danach die ganze Veranstaltung gelöscht (und ihnen seine Kennung gegeben) hat. Ohne Kennung (gelöscht mit 2.4.2) gilt die alte Regel: Zeitstempel des Löschens ≥ dem der Veranstaltung. `Repo.cleanup` behält die Bilddaten aller Fotos von Veranstaltungen im Papierkorb (`usedBlobs`), die Diagnose fragt vor dem Aufräumen nach (`orphanBlobs`). Der Backup-Import meldet hier gelöschte, im Backup vorhandene Veranstaltungen (`restorable`) und bietet das Wiederherstellen an. |
| `Repo` | Datenzugriff mit RAM-Cache aller Metadaten, Index Eintrag → Fotos, `saveDraft` (nur übergebene Felder der Abteilung – der Editor übergibt ab 2.4.3 bei bestehenden Einträgen nur geänderte Felder und `initialPhotos`, damit live eingegangene Änderungen und Fotos stehen bleiben; zusammengeführt wird bei gleichem Hauptfeld **innerhalb** derselben Abteilung, Bühne nie), `showDepts` (Abteilungen einer Veranstaltung, mit Lese-Migration), `stats(showId, depts)`, `applyRemote` (Import/Sync; prüft mit `Rec.valid`, Bilddaten nur als JPEG), `duplicatesOf(showId, depts)` (nur sichtbare Abteilungen), Aufräumen |
| `Settings` | Geräte-Einstellungen (werden nicht synchronisiert): Theme, Dimmer, Fotoauflösung, **`depts`** (Abteilungen dieses Geräts, Standard `['L']`), **`allDeptShows`** (ab 2.9.0, Gastspiel-Schalter: Liste von Veranstaltungs-IDs, Standard `[]`), Filter- und Mikrofon-Schnelltasten … |
| `Photo`, `Thumbs` | 1:1-Zuschnitt, JPEG-Kompression (Standard 1600 px / 0,82), Vorschau 360 px; LRU-Cache für Object-URLs (max. 500, alte werden freigegeben), Lazy Loading per IntersectionObserver |
| `Camera` | Live-Vorschau 1:1, Auswahl der Rückkamera-Objektive 0,5×/1×/Tele ohne Selfie- und Kombi-Kameras, bei nur einer Rückkamera Zoomstufen (gemerkt in `Settings.cameraId`), Serienaufnahme, Umschalter Aufbau/Einleuchten mit farbigem Sucherrand, Taschenlampe, Fallback auf Mediathek/System-Kamera |
| `Annotator` | Pfeil, Kreis oder Freihand auf ein Foto zeichnen. Das Ergebnis wird als **neues** Foto gespeichert (Bilddaten bleiben unveränderlich und damit sync-sicher). |
| `Lightbox` | Vollbild: Pinch-Zoom, Doppeltipp, Wischen links/rechts (blättert über alle sichtbaren Karten), hoch/runter schließt, große Info-Einblendung |
| `QR`, `QrScan` | Eigener QR-**Generator** (Version 1–40, L/M) und eigener **Decoder** (Finder-Suche, perspektivische Entzerrung, Reed-Solomon-Korrektur). Der Scanner nutzt `BarcodeDetector`, wo vorhanden, sonst den eigenen Decoder. Auf iPad/iPhone gibt es keinen BarcodeDetector, dort ist der eigene Decoder also nötig. |
| `Pdf` | Eigener PDF-1.4-Generator: Helvetica mit WinAnsiEncoding (Umlaute), JPEG per DCTDecode. Aufbau ab 2.4.0, in jeder Abteilung gleich: Deckblatt mit einspaltigem Inhaltsverzeichnis (je Abteilung Kopfzeile mit Spaltennamen und Kapitelseite) → je Abteilung eine **Kapitelseite** (Farbband bei mehreren Abteilungen; Blöcke „Allgemein“, „Vor der Vorstellung“ mit Kästchen zum Abhaken, Bühne „Ablauf“ und „Positionen“ als Tabelle, Licht „Beleuchterzüge“) → Einträge mit Fotos (eine Seite je Eintrag und Phase, Infoblock unten) → **Einträge ohne Fotos kompakt** auf Sammelseiten (gleicher Infoblock, mehrere je Seite, Reihenfolge bleibt). `measure`/`drawBox` für den Infoblock, `paginate` hält Überschriften beim folgenden Block und wiederholt Tabellenköpfe. `buildRun` erzeugt das Protokoll eines Durchgangs. |
| `Legacy` | Import von JSON-Dateien der früheren Lichtdoku-App (`{show, entries}` mit `bilderAufbau`/`bilderEinleuchten` als Data-URLs). Feste IDs aus alten IDs (`lgs-`, `lge-`) und Bildinhalt (`lgb-` + Hash) → wiederholter Import idempotent. Original-JPEGs werden unverändert gespeichert, nur das Vorschaubild wird erzeugt. |
| `Sync` + Adapter | Kern: Pakete bauen und einspielen, Status, Protokoll. `collect({since, showIds, depts})` (ab 2.4.3 nach `rx`, sonst `mod`). `filterRecs()` gibt ab 2.8.3 Licht, Ton und Bühne **immer** weiter (auch Einträge, die das Gerät selbst nur von einem anderen bekommen hat – Abgleich in beliebiger Reihenfolge, nicht nur sternförmig); nur die Requisite bleibt auf Geräte mit Requisite beschränkt. Strenger Filter (`strict`, nur die genannten Abteilungen) nur noch für Live-Gegenstellen ohne Abteilungsangabe (vor 2.0.0). `pending()` zählt wie `collect` nach `rx` (ab 2.8.3; Datensätze eines Geräts mit vorgehender Uhr standen sonst bis zu einen Tag als „offen“ da). Abgelehnte Datensätze (`ungueltig`) stehen ab 2.8.3 im Import-Dialog und als Fehler im Protokoll/Status, auch beim Live-Abgleich. Paketformat 2 (Feld `depts` im Kopf). Adapter mit gleichem Interface (`id, name, available(), push(), pull()`): `FileAdapter`, `PeerAdapter`/`PeerSession` (WebRTC), `ServerAdapter` (vorbereitet für eine spätere Version) |
| `ToTop` (ab 2.9.1) | **Nach oben:** Knopf „Nach oben“ am Ende jeder langen Liste (`.totop-end`, hängt in `.listpane` bzw. der ersten `.wrap` von `#main`, ein MutationObserver hält ihn am Ende), schwebender Pfeil unten links (`.totop-fab`, ab etwa einem Bildschirm Scrollweg, bei offener Tastatur aus) und je Blatt (`Ui.sheet`) ein Pfeil, nicht in Editoren. `history.scrollRestoration = 'manual'`: Neu laden beginnt oben. Der Detailbereich rechts (iPad quer) beginnt beim Wechsel des Eintrags oben. |
| `Kb` | Bildschirmtastatur (ab 2.1.0): misst die Überdeckung über `visualViewport`, setzt `--kb` und `html.kb-open` (nur Innenabstand unten in `.sheet-b`, keine Größenänderung des Blatts), scrollt das aktive Feld samt Beschriftung in den sichtbaren Bereich, hebt kleine Blätter/Dialoge per `transform` an, lässt Textfelder mitwachsen. Android zusätzlich über `interactive-widget=resizes-content` im Viewport. |
| `Ui` | Ebenen mit History-Eintrag (Android-Zurück, Wischgeste und Esc schließen die oberste Ebene), eigene Dialoge, Toasts, Busy-Anzeige |
| `SetupView` | Über der Liste (ab 2.4.0 einheitlich): **„Vor der Vorstellung“** (heutiger Durchgang direkt abhaken; bei Ton/Bühne von selbst aufgeklappt), dann je Abteilung **„Einrichtung · Licht / Ton / Bühne“** mit den Abschnitten „Allgemein“ (`einrichtung`, `einrichtungT`, `einrichtungB`), Licht „Beleuchterzüge“ und Bühne „Ablauf“ und „Positionen“ als kompakte Tabelle (`ztab`, eingeklappt). Bearbeitungsblätter `editL`, `editT`, `editB` (Allgemein + Ablauf), `editP` (Züge & Positionen). Daten im Show-Datensatz: je Zug `z:<id>` = {name, typ licht/buehne, ebene, bereich, hoehe, bestueckung, last, bemerkung, ord, del}, je Ablauf-Schritt `b:<id>` = {abschnitt grund/pause/ende, text, entryId, ord, del} → feldweiser Merge je Zug und je Schritt. Gespeichert wird immer als Ergänzung des alten Werts (`Repo.zugValue`) und nur, was sich geändert hat. |
| `RunList` | Vorstellungs-Checkliste (ab 2.3.0). Punkte im Show-Datensatz als `ci:<id>` = {abt, text, ord, del}; bei Bühne kommen die Ablauf-Schritte (`b:<id>`) dazu. Ein Durchgang ist ein eigener Datensatz (ab 2.4.1 im Store `meta` unter `run:<id>`, davor im Store `runs`) (`showId`, Felder `datum`, `titel`, `seq`, `del` und je Haken `h:<Punkt>` = {ok, at, dev}) → feldweiser Merge, Haken mehrerer Geräte gehen nicht verloren. **Ab 2.8.3:** „Heute“ ist der **Spieltag** (`RunList.today()`, wechselt um 4 Uhr – `DAY_START_H`), `RunList.todayRun()` liefert den Durchgang dazu (bei „Neu beginnen“ den mit der höchsten Nummer `slot`). Neue Durchgänge haben eine **feste Kennung** `run-<show>-<datum>-<seq>`: Beginnen zwei Geräte unabhängig, entsteht derselbe Datensatz. `RunList.fold()` (nach jedem Abgleich und beim Start) führt ältere Doppel-Durchgänge desselben Spieltags und derselben Nummer zusammen (Haken mit Original-Zeitstempel, die übrigen gelöscht mit `mergedInto`; Haken, die ein älteres Gerät danach noch dort setzt, wandern nach). Das PDF-Protokoll nennt in der Nacht der Zeitumstellung die Zone (MESZ/MEZ). Hausvorlage in `Settings.ciTemplate`. Protokoll über `Pdf.buildRun` (kleiner Textseiten-Schreiber `Pdf._writer`). |
| `Req` (ab 2.5.0) | **Requisite – Daten und Bearbeitung.** Lese-Helfer (`persons`, `showOrts`, `houseOrts`, `vorlagen`, `ortByKey`, `ortOf`, `personNames`, `val`, `abschnitte` mit automatischen Namen, `steps`, `containerOf`/`contentsOf`, `cmp`/`personCmp`, `zeitShort/Long`, `auslText`, `stepSafety`, `dauerMin`), `blobRefs` (Fotoverweise aus Shows und Haus-Daten für Aufräumen, Pakete und Live), `copyShowFields`/`remapEntry` (Duplizieren), `ensureHouse` (Haus-Standard mit festen IDs), `addWeaponSteps`, `maybeDemo`/`demo`. Oberfläche: `formHtml`/`bindForm`/`readForm` (Requisite-Teil des Editors), `pickOrt` (Ort-Picker mit Suche und „+ Neuer Ort“), `pickEntry`, `form` (kleines Formularblatt), `takePhoto`, `listSheet` (Listen mit Pfeil-Knöpfen), `editGeneral`, `editPersons`, `editOrts` (mit `rasterDialog`, `numberedDialog`), `editHouse`, `editAbschnitt`, `addAbschnittMenu`/`addAbschnitt` (ab 2.6.0: Menü Vor · Teil · Pause · Nach · Abbau · Sonstiges, fügt nur den gewählten Abschnitt an der passenden Stelle ein; `addPause`/`addAbbau` sind Kurzformen), `deleteAbschnitt` (löscht die Schritte des Abschnitts, Gegenstände bleiben), `assignSheet` (Gegenstände einem Abschnitt zuordnen, Mehrfachauswahl, eine Transaktion), `vorKey`/`whenKeys`/`whenOf`/`needsSetup`/`gKey` (ab 2.6.0: „Wann gebraucht“), `editStep` (Zeit, Auslöser, Gegenstand, Ort, Sicherheit, Abschnitt), `moveStep`/`moveAbschnitt`. |
| `ReqView` (ab 2.5.0) | Ansichten, wenn nur Requisite angezeigt wird: „Einrichten“ (ab 2.6.0 = Checkliste „Vor der Vorstellung“: Kopf mit Fortschritt, „Vorbereiten“ aus festen Punkten und Schritten des Abschnitts „Vor der Vorstellung“, Verbrauch, Gegenstände nach Ort mit großem Haken `data-ract=g-chk`; Orte in Reihenfolge der Ortsliste, Requisitentisch nach Person, Behälter eingerückt, „Ohne Ort“ am Ende), „Ablauf“ (Abschnitte als `<details>`, Schritte mit Kürzel für Zeit/Auslöser, darunter die zugeordneten Gegenstände mit Haken, erster offener Abschnitt aufgeklappt, „+ Abschnitt“), „Personen“, Filter „Sicherheit“. `ReqView.tick` hakt im heutigen Durchgang ab und legt ihn bei Bedarf an. Karten sind normale `.card`-Elemente (`Views.cardHtmlR`) und laufen über `App.onClick`; Ablauf-Aktionen über `data-ract`. Gewählte Ansicht in `Settings.reqView`. |
| `Cues` (ab 2.8.0) | **Cue-Fotos – Daten.** Nummern (`norm` „12,50“ → „12.5“, `num`, `cmpNr` numerisch vor Text, `nextNr` = nächste ganze Cue, `letter` 0 → A … 26 → AA), Abfragen (`lists`, `cuesOf`, `imgsOf`, `cueByNr`, `orphansOf`, `dupNrs`, `stats`), Schreiben (`createList`, `addRange` in ganzzahliger Arithmetik, `patchImg`, `moveImg`, `mergeCue`, `swapImg`, `deleteCue`/`deleteImg`/`deleteList` mit `delGrp`, `restoreList`, `purgeList`), Bilddaten-Verweise `blobRefs(withTrash)` und `blobRefsOf(imgs)`. |
| `CueCam` (ab 2.8.0) | Eigene Kamera für Cue-Fotos (die Doku-Kamera `Camera` bleibt unverändert, nur `Camera.list`/`supported` werden mitbenutzt). Ziel = {nr, cueId}; neue Cues entstehen beim ersten Foto (`fresh`). Auslöser: Bild aus dem Video in ein Canvas (≤ 1200 px), Buchstabe = vorhandene + wartende Fotos der Cue. Warteschlange `CueCam.queue` modulweit, `pump()` komprimiert (`Photo.fromCanvas(c, CUE_Q)`) und speichert je Foto eine Transaktion (Foto + bei Bedarf die neue Cue + Bilddaten). Wake Lock, Taschenlampe startet aus, Belichtungskorrektur über `exposureCompensation`, Objektiv in `Settings.cueCamId`, Fallback Mediathek. **Ab 2.11.0 in der Android-App nativ** über `NatCam` (wie die Doku-Kamera): Objektiv-Knöpfe aus `NatCam.zooms()`, gewähltes Objektiv in `Settings.cueZoom`, Belichtung über `NatCam.ev()`/`setEv()`. Der Auslöser startet `NatCam.capture(CUE_PX)` sofort; der Auftrag in der Warteschlange trägt dann statt des Canvas `mk()`, das `pump()` erst beim Abarbeiten in einen Canvas wandelt (`CueCam.blobCanvas`). Fällt die native Kamera aus, übernimmt die Browser-Kamera. |
| `CueView` (ab 2.8.0) | Oberfläche: Übersicht (`#/cues`, `renderHome`, `listCard`), eine Liste (`#/cue/<id>`, `renderList`, `cueHtml`, `orphanHtml`), Bildansicht über `Lightbox` mit eigener Einblendung (`infoHtml`, `nextLabel`), `editCue`, `imgMenu`, `listSheet`, `listMenu`, `deleteList` (Papierkorb oder endgültig), `trash`, `pdf`. Klicks über `data-cact` (eigener Listener am `#app`). |
| `Pdf.buildCues` (ab 2.8.0) | PDF einer Cue-Liste: Deckblatt mit Übersicht (eine Zeile je Foto, Cues ohne Foto als „kein Foto“, Seitenzahl), dann je Foto eine A4-Seite (Kopf Stück · Spielstätte · Datum, Plakette „CUE 12 · A“, Foto so groß, wie der Text darunter zulässt). Eigener Schreiber nach dem Muster von `Pdf.build`; `build` und `buildRun` sind unverändert. |
| `Views`, `Editor`, `SyncView`, `PeerView`, `DiagView`, `SettingsView`, `App` | Oberfläche, Routing per Hash (`#/show/<id>`, ab 2.9.0 `#/archiv`), Ereignis-Delegation |
| `App.showForm` (ab 2.9.0) | **Ein Formular für Anlegen und Bearbeiten** (`newShow()` = `showForm(null)`, `editShow(id, {more, focus})` = `showForm(id, …)`): Titel · Spielstätte (`spChooser`) · Abteilungen (`deptToggles`/`bindToggles` mit Rückruf) · einklappbar „Mehr Angaben“ (Dauer, Besetzung, Zuständig je gewählter Abteilung, Notiz, beim Bearbeiten „Abgespielt“) · Kasten „Nur auf diesem Gerät“ (Gastspiel-Schalter). Anlegen: `Repo.createShow(titel, depts, sp, {dauer, notiz, zustL…zustR, persons})` – eine Transaktion. Bearbeiten: Vergleich mit dem **Stand beim Öffnen**, geschrieben werden nur geänderte Felder (`Repo.patchShow`). |
| `App.deviceDepts()` (ab 2.9.0) | Wirksame Abteilungen dieses Geräts = `Settings.v.depts` ∪ Abteilungen aller lebenden Stücke in `Settings.v.allDeptShows`. Ersetzt `Settings.v.depts` überall, wo über **Senden und Empfangen** entschieden wird: `FileAdapter.push` (Feld `depts`), `Sync.importPackage` (vor `dropReq`), `PeerSession` (`hello.d`, Schnittmenge, Blob-Prüfung bei `delta`, `_local`), `Repo.missingBlobs`, `SyncView.send`, `Sync.deptLabel`. Nicht für `Req.maybeDemo`/`maybeTest` (nur `Settings.v.depts`); `Req.ensureHouse` läuft, wenn die Requisite dadurch wirksam wird. Dazu `visibleDepts` (Gastspiel-Stück: alle Abteilungen), `allDept`, `setAllDept`, `gastShows`, `gastHint`, `isAbg`/`setAbg`, `abgBanner`, `renderArchiv`. |

**Bild-Abgleich (ab 2.9.1):**
- Kommen Bilddaten nach ihrem Datensatz an (`Repo._write` mit fremden `fulls`), bekommen alle Datensätze, die das Bild benutzen (Fotos, Cue-Fotos, Veranstaltungen/Haus-Daten mit Requisite-Fotos), eine neue Eingangszeit `rx` (`Repo._touchBlobUsers`, Inhalt und Merge-Zeiten unverändert). Dadurch gehen nachgeholte Bilder im nächsten „Nur Änderungen“-Paket mit. Vorher fehlten sie auf allen weiteren Geräten dauerhaft.
- `Sync.missingN` (über `Sync.refreshMissing`, entprellt nach jeder Änderung) zählt Fotos ohne Bilddaten in lebenden Veranstaltungen. Die Pille zeigt dann „n Bilder fehlen“ statt „Synchron“. Die Diagnose nennt Veranstaltung und Eintrag.
- `buildPackage` zählt Bilder, die dem sendenden Gerät selbst fehlen (`counts.missing`), und meldet sie beim Teilen und im Protokoll.
- Live: Nachrichten werden strikt nacheinander verarbeitet (`PeerSession._enqueue`). Antwortet die Gegenstelle auf „need“ ohne Bild, landet die Kennung in `lack` und im Protokoll, statt still als erledigt zu gelten. Trennt die Verbindung bei offenen Bildern, steht das im Protokoll; beim nächsten Abgleich fragt `meta` → `missingBlobs` sie wieder an.
- Kein Datenbank-Update, Paketformat unverändert: 2.9.1 und 2.9.0/2.8.x gleichen ohne Einschränkung ab.

**Fotos aus der Mediathek (ab 2.9.1):** `Photo.fromFile` liest die Bytes sofort (`Photo.snapshot`, höchstens 160 MB gleichzeitig), die Dekodierung bleibt nacheinander. Jede Auswahl kommt über ein frisches `<input>`, das alte wird nicht mehr geleert. `Camera.open({single:true})` (Requisite-Einzelfoto, „Ersetzen“) erlaubt nur ein Foto und schließt danach, auch bei Serienaufnahme. „Ersetzen“ behält das alte Foto, bis das neue fertig ist. Fehlschläge sammelt `Photo.report` und zeigt sie als Dialog, sobald die Auswahl verarbeitet und die Kamera zu ist. Der Dialog bleibt stehen und nennt Dateiname und Grund.

**Auslöse-Rückmeldung (ab 2.9.1):** `Camera.shotFx`: dunkler Verschluss im Sucher (kein heller Blitz im Saal), das Bild fliegt als Vorschau in die Leiste (`Camera.snapUrl`, sofort sichtbar), der Auslöser gibt nach, die Foto-Nummer springt. Bei „Bewegung reduzieren“ ein kräftiger Rahmen ohne Bewegung. Gilt für Doku- und Cue-Kamera. Ohne Serienaufnahme schließt die Kamera nach der Rückmeldung (260 ms, ein zweites Tippen löst nicht nochmal aus).

**Requisite – Datenmodell (ab 2.5.0):**
- *Gegenstand* = normaler Eintrag im Store `entries` mit `f.abt = 'R'` (Fotos, Papierkorb, Lightbox, Duplizieren und Abgleich wie bei den anderen Abteilungen). Felder: `was` (Hauptfeld, kein Pflichtfeld – Name **oder** Foto genügt), `menge`, `ortId` (`ro:<id>` Stück-Ort oder `ho:<id>` Haus-Ort) + `ort` (Name als Kopie), `stelle`, `personIds` (`[rp:<id>]`) + `zuWem` (Namen als Kopie), `inId` (Behälter, nur eine Ebene), `zustand` (Liste), `markierung`, `zustaendig` (Schlüssel oder Freitext bei „Andere“), `art` (Liste: verbrauch, reserve, defekt), `pflege`, `verbleib`, `sicherheit` (ein gesetzter Wert *ist* „sicherheitsrelevant“), `bemerkung`, `chkA` (Haken „Eingerichtet“). `mergeMain: false` – gleiche Namen werden nie zusammengeführt. Listenfelder (`arr` in `DEPT`) speichert `Repo.saveDraft` als Array. Fotos der Requisite können eine Bildunterschrift `cap` tragen (nur Requisite, damit Licht/Ton/Bühne unverändert bleiben).
- *Je Stück* im Veranstaltungs-Datensatz, je Objekt ein Feld mit eigenem Zeitstempel, Löschen per `del: true`: `rp:<id>` Person `{rolle, darsteller, ord}`, `ro:<id>` Ort `{name, notiz, foto, cap, gruppe, ord}`, `ra:<id>` Abschnitt `{typ vor|teil|pause|nach|abbau|sonst, name, notiz, ord}` (leerer Name = automatisch: ab 2.6.0 heißen Teile immer „Teil 1“, „Teil 2“ …, mehrere Pausen „Pause 1“, „Pause 2“; neue Stücke: Vor der Vorstellung · Teil 1 · Nach der Vorstellung), `rs:<id>` Schritt `{abschnitt, text, zeit, ausloeser, gegenstand, ortId, sicherheit, ord}`, dazu `dauer`, `fotoR` (Übersichtsfoto, Blob-ID) und `einrichtungR` (ab 2.6.0 angezeigt als „Allgemeine Infos“ → „Wichtig“). `zeit` = `{art: vor|im|ende, min, frist, wann, bezug: 'stueck'}`, `ausloeser` = Liste `[{typ: einruf|licht|stichwort|tuer|applaus, anzahl, wert}]`.
- *Haus-Daten* (für alle Stücke): neue Datensatzart, Store `meta` unter `house:requisite`, im RAM `Repo.house`, geschrieben über `Repo._write({house})` bzw. `Repo.patchHouse` – atomar mit allem anderen, Merge feldweise wie jeder Datensatz, Prüfung `Rec.valid(r, 'house')`. Felder `ho:<id>` Haus-Ort `{name, notiz, foto, cap, gruppe, ord}` und `hg:<id>` Vorlage `{was, ortName, zustand, sicherheit, bemerkung, foto, ord}`. Der Standard beim ersten Einschalten hat feste IDs (`ho:std-…`, `hg:std-…`, Datensatz-ID `requisite`), dadurch erzeugen zwei Geräte beim Zusammenführen keine Dubletten. Vorlagen werden beim Anlegen als **Kopie** übernommen.
- *Fotoverweise*: Übersichtsfoto, Ortsfotos (Stück und Haus) und Vorlagenfotos sind Blob-Verweise ohne Foto-Datensatz. `Req.blobRefs` liefert sie für `Repo.usedBlobs` (Aufräumen, inkl. Papierkorb), `Repo.missingBlobs` (nur auf Geräten mit Requisite), `Sync.buildPackage` und den Live-Abgleich.
- *Vorstellungs-Checkliste*: Schritte `rs:` sind Punkte des Durchgangs (Haken `h:rs:<id>`), `RunList.abtOfItem` liefert für `rs:`/`ra:` „R“. „Vor der Vorstellung“ über der Liste zeigt bei Requisite nur den Abschnitt „Vor der Vorstellung“, die Ansicht „Ablauf“ den ganzen Durchgang.
- Obergrenze `Rec.MAX_FIELDS` (2 000 Felder je Datensatz): Die Diagnose warnt ab 1 500 Feldern in einer Veranstaltung.

**Ab 2.6.0 – „Wann gebraucht“, Checkliste, Spielstätte:**
- Gegenstand: `abschnitte` = Liste von `ra:`-Schlüsseln (Feld fehlt = „Vor der Vorstellung“ des Stücks; leere Liste = in keinem Abschnitt), `wofuer` = Freitext. Beim Duplizieren werden die Schlüssel auf die Kopie umgebogen (`remapEntry`). Gelöschte Abschnitte bleiben als toter Schlüssel stehen und werden ignoriert.
- Checklisten-Punkt „Gegenstand in Abschnitt“: `RunList.items` liefert je Abschnitt erst die Schritte, dann die Gegenstände mit Schlüssel `rg:<Eintrag>:<Abschnitt>` (Haken im Durchgang als `h:rg:…`, `abtOfItem` → R). Die Punkte entstehen aus den Daten – es gibt nichts zusätzlich zu pflegen und nichts Neues abzugleichen.
- Spielstätte: das bestehende Feld `spielstaette` der Veranstaltung (Text). Feste Werte `SPIELSTAETTEN`, alles andere gilt als „Sonstiges“. Startseiten-Filter `App.state.homeSp` (nur Sitzung).

**Ab 2.9.0 – Stückdaten, Besetzung, Zuständige, Archiv, Gastspiel:**
- Kein neues Paketformat, keine neue Datensatzart, kein Datenbank-Update (`FORMAT_BASE` 2, `FORMAT_VERSION` 4, `DB_STORES` unverändert). Alles Neue sind Felder im Veranstaltungs-Datensatz bzw. eine Geräte-Einstellung; `Rec.valid` von 2.8.x nimmt sie an (geprüft im Test).
- Felder (abgeglichen, feldweiser Merge): `dauer` (bestehendes Requisite-Feld, jetzt für alle Abteilungen), `zustL`, `zustT`, `zustB`, `zustR` (Freitext, Konstanten `ZUST`/`ZUST_FIELDS` – je Abteilung ein Feld, damit zwei Geräte gleichzeitig ändern können), `abgespielt` (`true`/`false`, fehlt = `false`), `rp:<id>` (bestehende Personen der Requisite, im Formular „Besetzung“, Format unverändert). Leere Textfelder werden beim Anlegen nicht geschrieben; `notiz` wie bis 2.8.3 immer.
- Geräte-Einstellung (nicht abgeglichen): `Settings.v.allDeptShows`. `Repo.duplicateShow` übernimmt `dauer` (über `Req.copyShowFields`) und `zust*`, die Kopie ist nie abgespielt; steht das Original in `allDeptShows`, kommt die Kopie dazu. Löschen über das ⋯-Menü nimmt das Stück aus der Liste (Wirkung entfällt ohnehin, sobald das Stück nicht mehr lebt).
- Startseite: `renderHome` blendet abgespielte Stücke aus Liste, Zähler und Spielstätten-Filter aus; Knopf „Abgespielt (n)“ (`data-act="archiv"`) neben dem Papierkorb. Route `#/archiv` (`App.renderArchiv`, Karten nach letzter Änderung). In der Veranstaltung `abgBanner` mit „Wieder in den Spielplan“ (`data-act="unplay"`, über `needEdit`); ⋯-Menü „Als abgespielt markieren“ (eigene Rückfrage) bzw. „Wieder in den Spielplan“. Zurück aus einem abgespielten Stück führt ins Archiv.
- Zuständig-Zeile: `SetupView.zustText`/`zustHtml` ganz oben über den Kästen je angezeigter Abteilung („Zuständig: … · Dauer …“, Requisite ohne Dauer – die steht in „Allgemeine Infos“). Im Bearbeitungsmodus ein Knopf → `App.editShow(id, {more: true, focus: abt})`.
- PDF: `zustBlocks(d)` als erster Block der Kapitelseite (Licht/Ton/Bühne „Zuständig: …   ·   Dauer: …“); nur auf einer Kapitelseite, die es ohnehin gibt. Requisite: Dauer-Zeile in „Allgemeine Infos“ um „Zuständig: …“ ergänzt (ohne Dauer eigene Zeile, wenn die Seite existiert). `footer(c, n, kat, abt)` hängt bei Seiten einer Abteilung „· Zuständig <Name>“ an (über `fit` gekürzt). Deckblatt unverändert.
- `Req.editPersons(showId, {title})`: aus den Stückdaten als „Besetzung“; „x Gegenstände“ nur, wenn die Requisite in der Veranstaltung und auf dem Gerät sichtbar ist (`App.visibleDepts`).

**Abgleich ab 2.9.0 (Mischbetrieb mit 2.8.x):** Die neuen Felder laufen über den normalen feldweisen Merge – Geräte mit 2.8.x tragen sie unverändert weiter, zeigen sie aber nicht an und blenden Abgespieltes nicht aus. `Sync.filterRecs` ist unverändert; geändert ist nur, *welche* Abteilungen ein Gerät als seine meldet (`App.deviceDepts`). Folge des Gastspiel-Schalters (bewusst, in „Abgleich & Sicherung“ erklärt): Solange ein Gastspiel-Stück mit Requisite eingeschaltet ist, bekommt das Gerät die Requisite **aller** Stücke – angezeigt wird sie nur im Gastspiel-Stück. Wird der Schalter ausgeschaltet oder das Stück gelöscht, entfällt die Wirkung; Empfangenes bleibt gespeichert.

**Ab 2.8.2:**
- `Cues.quickNrs(listId)` → `{last, base, next, dots}`: Ausgangspunkt ist die zuletzt angelegte Cue mit Zahl (`c`, bei Gleichstand die höchste Nummer), `next` = die nächsten drei ganzen Nummern, `dots` = `base.1` … `base.9`, jeweils ohne vorhandene Nummern. `CueView.addCue` zeigt sie über die neue Feld-Option `pick` (`Req._fieldHtml`, Gruppen `{title, items}`; `Req.form` markiert den aktuellen Wert).
- `Cues.stepNr(nr, ±1)` zählt in Zehnteln (ganzzahlig gerechnet, Nachkommastellen bleiben erhalten), nie unter 0, Text → `null`. `CueCam`: Knöpfe `nr+`/`nr-` (`.cstep` über `.cnext`, in `.cnextw`), Tasten ↑/↓/+/−. Die Cue entsteht wie bisher erst beim ersten Foto (`fresh`).

**Ab 2.8.1:**
- `SetupView.render`: Hinweise (`hintHtml`, ohne Hinweis im Bearbeitungsmodus der Knopf `.hintadd`) → „Vor der Vorstellung“ (`htmlRun`, nur Punkte mit `vor`) → je Abteilung `htmlAbl` (Kasten „Ablauf“, `data-box="abl-<abt>"`, Abschnitte im/pause/ende, abhakbar über `runRowHtml`) und danach Licht „Beleuchterzüge“ (`data-box="L"`) bzw. Bühne „Positionen“ (`data-box="B"`). `frame(abt, title, sum, edit, btns, body, key, icon)` trennt Kennung und Abteilung. `editHint(showId, abt)` (Blatt über `Req.form`, Kürzel `LH`/`TH`/`BH`); `editAblauf` ohne Hinweisfeld. Abhaken ohne heutigen Durchgang legt ihn an.
- `RunList.items` setzt `vor` (feste Punkte, Ablauf „grund“, bei Requisite wie bisher). „Vor der Vorstellung“, Schnellzugriff und PDF-Kapitel filtern danach.
- Licht-Feld `sub` (`extra`, `beside`, `plus`): `infoKeys` lässt `beside`-Felder weg, `subOf`/`subHtml` zeigen es neben dem Hauptfeld (Karte `.krow`, Großbild `.bk`, Detail, Lightbox, PDF). `Repo.saveDraft` normalisiert jetzt alle `plus`-Felder.
- Editor: Foto-Menü „Zu … kopieren“ legt einen neuen Foto-Datensatz mit derselben Blob-ID an.
- `Settings.on(fn)`: Ereignis nach `Settings.set`; `Req.listSheet` zeichnet darauf neu (Ensemble).
- `Req.STD_ALIAS` hält die Kennung umbenannter Haus-Orte fest (`Hinterbühne` → `ho:std-buehne-hinten`); `Req.migrateHouse()` beim Start.
- `Photo.fromFile` ist eine Warteschlange (`Photo._q`); `Photo.decode(file)` → `{el, w, h, close}` über `<img>` (`_img` mit Zeitlimit, ohne endloses Warten auf `onload`) oder `createImageBitmap`; `isHeic`, `HEIC_MSG`, `report(err)`, `logFail` (Protokoll). Auch `CueCam` nutzt `Photo.decode`.

**Ab 2.8.0 – Cue-Fotos:**
- Datensätze im Speicher `meta` (kein Datenbank-Update): `cl:<id>` Liste `{titel, spielstaette, datum, notiz, del, delGrp, purged}` · `cq:<id>` Cue mit `listId` außerhalb von `f`, Felder `{nr, name, notiz, del, delGrp}` · `cb:<id>` Foto mit `listId`, Felder `{cueId, ord, b, o, w, h, notiz, hinweis, del, delGrp}`. `b` = angezeigtes Bild, `o` = Original (nur nach dem Markieren). Im RAM `Repo.cuelists`, `Repo.cues`, `Repo.cueimgs`; `CUE_KEYS` ordnet die Präfixe zu. `Repo._write`, `applyRemote`, `Rec.valid` (`cuelist`, `cue`, `cueimg`) kennen die drei Arten.
- Der Buchstabe eines Fotos ergibt sich aus seinem Platz (`ord`, dann Erstellzeit) – kein gespeichertes Feld, deshalb keine Konflikte beim Abgleich.
- Bilddaten: `Repo.usedBlobs` → `Cues.blobRefs(true)` (lebende Listen und Listen im Papierkorb, nicht endgültig gelöschte), `Repo.missingBlobs` → `Cues.blobRefs(false)`. „Endgültig löschen“ setzt `purged` und entfernt die nicht mehr gebrauchten Bilddaten sofort.
- Abgleich: `Sync.collect` liefert `cuelists`, `cues`, `cueimgs` immer (nicht bei Backups einzelner Veranstaltungen), `filterRecs` reicht sie ohne Abteilungsfilter durch, `Sync.dropReq` behält ihre Bilder. Paketformat 4 nur mit Cue-Inhalt (`Sync.hasCue`). Live: `hello.c = 1`; Gegenstellen ohne `c` bekommen keine Cue-Daten (`Sync.stripCues`).
- Kleine Erweiterungen bestehender Teile: `Photo.fromCanvas(c, q)` (Qualität wählbar), `Lightbox.open(items, start, {nextLabel})` und `item.infoHtml`, `Req._fieldHtml` Typ `dec` (Dezimal-Tastatur), `App.homeTabs`, Routen `cues`/`cue`.

**Ab 2.7.0:**
- Ablauf je Abteilung im Veranstaltungs-Datensatz: Licht `bl:<id>`, Ton `bt:<id>`, Bühne `b:<id>` = {abschnitt grund|im|pause|ende, text, entryId, ord, del}. `ABL_PRE`, `ablaufName(abt, k)`, `Repo.ablaufOf(showId, abt)` (Standard B). Eigene Präfixe, damit 2.6.5-Geräte Licht-/Ton-Schritte nicht als Bühnen-Schritte zeigen. Checklisten-Schlüssel = Feldname (`RunList.abtOfItem`: bl → L, bt → T, b → B). `Views.entrySteps(e)` liefert die mit einem Eintrag verknüpften Schritte (Zwischenspeicher je Veranstaltungsstand); `Editor.saveAbl` speichert die „Ablauf-Hinweise“ des Eintrags nach `Repo.saveDraft`.
- Neue Eintragsfelder: `lzug` (Licht, Zug), `warnung` (L/T/B). Feld-Optionen in `DEPT`: `full` (eigene Formularzeile), `warn`, `zkeys` (Schnelltasten aus den Beleuchterzügen), `legacy` (nicht im Formular, aber angezeigt, wenn ausgefüllt – Licht `dmx`), `headKeys` (Felder der fixierten Großbild-Leiste).
- `SetupView`: `hintHtml` (immer offener Hinweis aus `einrichtung`/`einrichtungT`/`einrichtungB`/`einrichtungR`), `editAblauf(showId, abt)` (Hinweis + Ablauf, ersetzt editT/editB), `editL` nur noch Beleuchterzüge. Alle Kästen tragen `data-box`; `App.renderQrow`/`App.jump` = Schnellzugriff in der Werkzeugleiste.
- `Thumbs.url`/`loadFull` speichern fehlende Bilder nicht mehr zwischen (vorher blieb ein beim Live-Abgleich später angekommenes Bild bis zum Neustart unsichtbar). `Sync.importPackage` spielt Bilder in Portionen zu 12 ein, danach die Datensätze.

**Ab 2.6.3:** Neues Feld `zuAndere` (Text, Teil von „Zu wem“). `ReqView.eRow`/`sRow` mit festen Spalten (`fx`). `SP_COLOR` = Farbe je Spielstätte. PDF: Zeilen mit `sub` (Unterzeile normal gesetzt unter fettem Namen, `boldN`).

**Ab 2.6.2:** Jeder Gegenstand ist Checklisten-Punkt „eingerichtet“ (`Req.setupKey` = `rg:<Eintrag>:<Vor-Abschnitt>`, ohne Vor-Abschnitt `…:vor`). Neue Felder am Gegenstand: `lichtzeichen` ('ja'|'nein'), `uebergabe` (Text) – nur gespeichert, wenn er in Teil/Pause/Sonstiges gebraucht wird. `Settings.reqQuick` = Ensemble `[{id, name}]`. `Req.personLabel` = „Person (Rolle)“. PDF: Block `pb` = Seitenumbruch, `thead.grpH` = Höhe der ganzen Tabelle (Umbruch davor, wenn sie auf eine Seite passt).

**Ab 2.6.1:**
- Reihenfolge im Ablauf: Stück-Feld `rv:<Abschnitt>` = Liste von Kennungen (`rs:…` Schritt, `g:<Eintrag>` Gegenstand). `Req.sectionItems` liefert je Abschnitt feste Punkte (`ci:`) zuerst, dann die gespeicherte Reihenfolge, dann alles Übrige (Schritte, dann Gegenstände nach Ort). `moveItem` tauscht Nachbarn, `moveItemTo` verschiebt in einen anderen Abschnitt (Schritt: `abschnitt` ändern; Gegenstand: Abschnitt in `abschnitte` ersetzen) in einer Transaktion. Checkliste (`RunList.items`), Ablauf-Ansicht und PDF nutzen dieselbe Funktion. `copyShowFields` biegt `rv:` beim Duplizieren auf die Kopien um.
- Schnellauswahl Personen: `Settings.reqQuick = [{id, rolle, darsteller}]` (gerätebezogen, wird nicht abgeglichen); `Req.quickList`/`quickAdd`/`editQuick`. Die Person wird erst beim Antippen als `rp:` im Stück angelegt.
- „Neu beginnen“ legt einen weiteren Durchgang für heute an; `ReqView.todayRun` nimmt den neuesten.

**Requisite – Abgleich (ab 2.5.0):** `FORMAT_VERSION = 3` ist das höchste lesbare Format. Ein Paket bekommt Format 3 nur, wenn es Requisite-Gegenstände, deren Fotos oder Haus-Daten enthält (`Sync.hasReq`), sonst `FORMAT_BASE = 2` – reine Licht-/Ton-/Bühnen-Pakete bleiben für 2.0.0–2.4.4 lesbar, und 2.4.4 lehnt Requisite-Pakete mit der vorhandenen Meldung ab (dort würde ein Gegenstand sonst als Licht-Eintrag ohne Kreis erscheinen). `Sync.filterRecs` schickt Gegenstände, ihre Fotos, Haken `h:rs:*` und Haus-Daten nur an Geräte mit Requisite (Datei: Abteilungen des Geräts; Live: Schnittmenge beider Geräte aus `hello.d` – ältere Gegenstellen kennen „R“ nicht). Ein Gerät **ohne** Requisite übernimmt aus einem Sync-Paket keine Requisite-Gegenstände, -Fotos oder Haus-Daten (`Sync.dropReq`); ein Backup übernimmt immer alles. Veranstaltungen gehen immer mit, inklusive `rp:`/`ro:`/`ra:`/`rs:` – ältere Geräte tragen diese Felder unverändert weiter. Backup einer einzelnen Veranstaltung ohne Requisite enthält keine Haus-Daten (bleibt Format 2).

**Farbsystem (ab 2.0.0):** `[data-abt]` setzt `--da` (Aufbau, dunkel), `--de` (2. Phase, hell), `--dei`/`--dai` (Schrift darauf); `[data-k="A|E|N"]` wählt daraus `--k`, `--ks`, `--ki`. Komponenten benutzen nur `--k`/`--ks`/`--ki` und erben die Abteilung vom nächsten Vorfahren mit `data-abt`. **Ab 2.4.4 liegen die Phasen deutlich weiter auseinander:** Aufbau kräftig und dunkel (Licht `#c62c22`, Ton `#2a62cc`, Bühne `#646d79`), 2. Phase hell und blass (`#ffc2b4`, `#a9e2ff`, `#dfe4ea`) – Kontrast zwischen den Phasen etwa 4 : 1 statt 2 : 1, Aufbau bleibt ≥ 3 : 1 zur Kartenfläche. Dazu: Karten der 2. Phase sind ganz hell hinterlegt und hell umrandet (`--e-tint`, dunkel 9 %, hell 16 %), der Farbstreifen ist 10 statt 7 px breit, der Großbild-Kopf ist bei Aufbau dunkel mit heller Schrift, bei der 2. Phase hell mit dunkler Schrift (86 % Deckkraft statt 50 %). Kamera und PDF nehmen für die 2. Phase einen etwas kräftigeren Ton (`DEPT[abt].col.E`), damit er auf Papier sichtbar bleibt. Rotlicht unverändert (Schraffur/Füllung), nur die Karten der 2. Phase sind leicht getönt. Ohne Abteilung (Leiste bei „Alle“) sind die Werte neutral. Kamera und PDF nehmen die Hex-Werte aus `DEPT[abt].col`.

**Migration (beim Lesen, nie als Massen-Schreibvorgang):** Eintrag ohne `abt` = Licht (`abtOf`). Veranstaltung ohne `abteilungen` = Licht + jede Abteilung, die Einträge hat (`Repo.showDepts`). Gerät ohne `depts` = Licht. Beim Speichern eines bestehenden Eintrags werden leere Felder, die es im Datensatz noch nicht gibt, nicht angelegt und `abt` wird nicht nachgetragen – ein unverändert gespeicherter 1.8.1-Eintrag bekommt keinen neuen Zeitstempel. `abteilungen` wird erst geschrieben, wenn jemand die Auswahl bewusst ändert.

**Bühne – Einrichte-Reihenfolge (ab 2.4.0):** „Von vorne nach hinten und von unten nach oben.“ `Repo.bposOf(e)` liefert die Position eines Bühnen-Eintrags (Zug aus der Zugliste über `zugId`, sonst freie Position mit `ebene`/`bereich`). `Repo.bcmp` sortiert: Bereich (Vorbühne → Portal → Haupt-/Seitenbühne → Hinterbühne), darin Ebene (Unterbühne → Boden → Oben), Platz in der Zugliste (`ord`), „Reihenfolge Umbau“, Name. Die Bühnen-Liste ist nach Bereich gegliedert; Ort einer Position = `ortText()` („Vorbühne · Boden“). Lese-Migration für 2.0/2.1-Einträge ohne `zugId`/`ebene`: „Zug …/OLZ/BGZ/PZ …“ = oben, sonst Boden. Hauptfeld-Sortierung aller Abteilungen über `mainCmp`: erst Nummern, dann Namen nach Wort und Nummer (Ton: 1, 2, 11 … Aux 1 … Video 1).

**Sichtbarkeit:** In einer Veranstaltung erscheinen nur die Abteilungen aus `Repo.showDepts(show) ∩ Settings.v.depts` (`App.visibleDepts`). `App.curAbt()` liefert die Abteilung, nach der sich Beschriftungen richten (gewählte, sonst die einzige sichtbare, sonst keine = „Alle“).

**Abgleich nach Abteilungen (ab 2.8.3):** Sync-Paket und Live geben Licht, Ton und Bühne immer weiter – alles, was das Gerät hat. So kommt auch bei Abgleich im Kreis (Licht → Ton → Bühne → Alle) alles überall an. Requisite nur zwischen Geräten mit Requisite (Live: beide müssen „R“ in `d` haben). Ältere Gegenstellen ohne `d` (vor 2.0.0) bekommen wie bisher nur Licht. Komplett-Backup: immer alles. Empfangen wird immer alles, was ankommt (Merge wie bisher). Die Option „Komplett, alle Abteilungen“ entfällt – „Komplett“ enthält das bereits.

**Datenfluss:** UI → `Repo.saveDraft/patch…` → Cache (ab 2.4.3 sofort, bei Fehler zurückgerollt) → eine IDB-Transaktion → `Repo.emit(change)` → (a) UI zeichnet die Liste debounced neu, **nie während ein Eingabefeld fokussiert ist**; (b) eine offene Live-Verbindung schickt die Änderung sofort als `delta` an das andere Gerät.

**Sync-Konzept:** Jedes Feld trägt seinen eigenen Zeitstempel, Löschungen sind Tombstones, Bilddaten sind unveränderlich (Blob-ID). Ein Merge ist dadurch kommutativ und idempotent: Egal in welcher Reihenfolge und wie oft Pakete eingespielt werden, das Ergebnis ist gleich. Getestet: Ein zweiter Import desselben Backups ergibt „0 neu, 0 geändert“, dazu 500 zufällige Paare auf Kommutativität und Idempotenz.

**Grenzen (ehrlich):** Ändern zwei Geräte *dasselbe* Feld, gewinnt die jüngere Änderung (gewollt). Ein Zug (`z:<id>`), ein Ablauf-Schritt (`b:<id>`), ein Checklisten-Punkt (`ci:<id>`) und bei der Requisite ein Schritt (`rs:`), ein Ort (`ro:`/`ho:`), eine Person (`rp:`) und eine Vorlage (`hg:`) ist je **ein** Feld: Züge werden ab 2.8.3 Angabe für Angabe zusammengeführt (Bestückung von Licht und Last von Bühne bleiben beide) – solange ein beteiligtes Gerät noch 2.8.2 oder älter hat, gewinnt dort weiter das ganze Objekt. Die übrigen Objekte werden weiterhin als Ganzes zusammengeführt. Ein inkrementelles Paket („Nur Änderungen“) gilt je Gerät, nicht je Empfänger: Wer an zwei verschiedene Geräte abwechselnd Pakete schickt, sendet besser „Komplett“.

**Ehrliche Einschätzung, was der Browser kann:**
- Direkter Zugriff auf SMB/FTP/USB-Speicher der Fritzbox ist aus dem Browser **nicht möglich**.
- WebRTC ohne Server klappt im selben WLAN mit lokalen Host-Kandidaten. Die Signalisierung läuft per QR-Code (je Gerät einmal scannen). **Grenzen:** Gast-WLANs mit Client-Isolation blockieren das. Safari gibt lokale Adressen erst frei, wenn die Kamera aktiv ist, deshalb startet die App die Kamera vor dem Angebot. Die Live-Verbindung hält nur, solange die App auf beiden Geräten im Vordergrund läuft (iOS pausiert Hintergrund-Tabs).
- Das **Sync-Paket** ist der robusteste Weg: AirDrop (iPad ↔ iPhone), Quick Share (Android), oder für iPad ↔ Android über die Dateien-App auf den **USB-Speicher der Fritzbox (SMB)**. Das funktioniert ohne Internet, aber das Ablegen und Öffnen machst du von Hand.

---

## 2. Testcheckliste (iPad = Hauptgerät, iPhone, Pixel 8)

Vorbereitung: Datei auf GitHub Pages legen (https) und jeweils in Safari bzw. Chrome öffnen. Optional „Zum Home-Bildschirm“.

**Start & Speichern**
- [ ] (2.9.2) Veranstaltung mit mehr als 60 Karten (z. B. „Tiere“) in der Großbild-Ansicht bis ganz unten scrollen: Auch die letzten Karten zeigen den Kopf mit Kreisnummer oben und die Fotos groß. Dasselbe in der Kachelansicht und unter „Aufbau“ bzw. „Einleuchten“.
- [ ] (2.9.1) Lange Kreisliste bis unten scrollen: Am Ende steht „Nach oben“, unten links erscheint ein runder Pfeil. Beide führen ganz nach oben. Auf dem iPhone verdeckt der Pfeil die „+“-Knöpfe nicht. Lange Blätter (Checkliste, Einstellungen) haben ebenfalls einen Pfeil.
- [ ] (2.9.1) App neu laden bzw. nach dem Beenden neu starten: Sie beginnt oben. iPad quer: Ein anderer Eintrag beginnt rechts oben.
- [ ] Erster Start: Die Demo-Veranstaltung „Der Haifisch“ erscheint.
- [ ] Neue Veranstaltung anlegen: Der Titel-Dialog lässt sich überspringen.
- [ ] Eintrag mit allen Feldern speichern, App schließen, neu öffnen: Alles ist noch da.
- [ ] Kreis „123 124“ eintippen → wird beim Verlassen zu „123+124“. Die „+“-Taste funktioniert, die Zahlentastatur erscheint.
- [ ] Doppelten Kreis anlegen: Hinweis „gab es schon – zusammengeführt“, Fotos ergänzt, Bemerkung verbunden.
- [ ] Mit ungespeicherten Änderungen „Abbrechen“ oder Zurück-Geste: Rückfrage erscheint.
- [ ] Während des Tippens erscheinen Änderungen (z. B. Live-Sync): Die Tastatur bleibt offen, nichts flackert.

**Kamera & Fotos**
- [ ] (2.9.1) Auslösen im dunklen Saal: Das Bild „schnappt“ und fliegt in die Leiste. Es blitzt nicht hell, auch nicht im Rotlicht. Mit „Bewegung reduzieren“ (iOS: Bedienungshilfen) leuchtet nur der Rahmen kurz auf.
- [ ] (2.9.1) Mehrere Fotos aus der Mediathek, darunter eines, das nicht lesbar ist (z. B. HEIF auf Samsung): Die übrigen kommen an. Nach dem Schließen der Kamera nennt ein Dialog die Datei, und er bleibt stehen.
- [ ] (2.9.1) Foto „Ersetzen“ mit einem unlesbaren Foto: Das alte Foto bleibt. Requisite-Übersichtsfoto mit Serienaufnahme: Die Kamera schließt nach dem ersten Foto.
- [ ] Kamera öffnet die Rückkamera mit quadratischer Vorschau. Raster und Foto-Nummer sind sichtbar.
- [ ] Serienaufnahme: mehrere Fotos, dann „Fertig“. Speichern ist gesperrt, bis „Fotos werden verarbeitet“ verschwindet.
- [ ] Kamera verweigern → Hinweis plus System-Kamera/Mediathek funktioniert.
- [ ] Taschenlampe (falls angeboten), Umschalter Aufbau/Einleuchten: Sucherrand wechselt zwischen dunkler und heller Abteilungsfarbe.
- [ ] Kameraleiste zeigt nur die Rückseite (iPhone: 0,5× Weitwinkel / 1× Normal / Tele, keine Selfie-Kamera); Pixel: Zoomstufen. Auswahl bleibt beim nächsten Öffnen erhalten.
- [ ] Filter-Schnelltasten: setzen, entfernen, kombinieren (L201+nc).
- [ ] Foto: markieren (Pfeil/Kreis), ersetzen, nach vorn/hinten, in andere Kategorie verschieben, entfernen.

**Ansicht**
- [ ] Ansichtsmodus: Antippen öffnet das Detail, nichts lässt sich versehentlich ändern.
- [ ] iPad quer: Liste links, Detail rechts. iPad hoch und iPhone: Detail als eigene Seite, Zurück-Geste schließt sie.
- [ ] Lightbox: Pinch-Zoom, Doppeltipp, Wischen zum nächsten Kreis, nach unten wischen schließt.
- [ ] Großbild-Ansicht: Fotos groß und scharf; Kreis-Kopfzeile bleibt beim Scrollen oben stehen; Detail öffnet als eigene Seite.
- [ ] Bildansicht: Pfeile links/rechts blättern (Pfeile bleiben an derselben Stelle), auch über Kreise hinweg; „Nächster Kreis“ springt zum nächsten Kreis.
- [ ] Filter Alle/Aufbau/Einleuchten bleibt beim Scrollen sichtbar. Sortierung immer Kreis aufsteigend.
- [ ] Lichtdoku-Datei (alte App) importieren: eigene Veranstaltung, Fotos vollständig; zweiter Import legt nichts doppelt an.
- [ ] Checkliste: abhaken, Fortschritt erscheint, Zurücksetzen funktioniert.
- [ ] Rotlicht, Hell, Dimmer im dunklen Saal ausprobieren.

**PDF & Teilen**
- [ ] PDF teilen: Das Teilen-Menü erscheint mit der Datei (AirDrop, Mail, Dateien).
- [ ] PDF herunterladen: Umlaute stimmen, eine Seite pro Kreis und Kategorie, Inhaltsverzeichnis mit korrekten Seitenzahlen.
- [ ] Kompakt-PDF ist deutlich kleiner.

**Abteilungen (ab 2.0.0)**
- [ ] Update 1.8.1 → 2.0.0 mit bestehenden Daten: Alles ist da, alles ist Licht, Farben sind rot, Sync-Status bleibt „Synchron“ (kein Eintrag gilt als geändert).
- [ ] Gerät nur Licht: Oberfläche wie 1.8.1, keine Abteilungsleiste, „Aufbau / Einleuchten“.
- [ ] Einstellungen → „Dieses Gerät dokumentiert“: alle drei an → Leiste Alle/Licht/Ton/Bühne, bei Alle „Aufbau / Einrichtung“, im Bearbeiten-Modus „+ Licht“, „+ Ton“, „+ Bühne“. Letzte Abteilung lässt sich nicht abschalten.
- [ ] iPhone und Pixel (auch mit großer Systemschrift): Leiste passt ohne waagrechtes Scrollen, Hinzufügen-Knöpfe gestapelt, letzte Karte erreichbar. Kamera-Knopf sitzt unten.
- [ ] Ton-Kanal „17 18“ wird zu „17+18“. Zweiter Eintrag „18+17“ wird zusammengeführt; Licht-Kreis „17+18“ bleibt eigener Eintrag.
- [ ] Bühne: ohne Zug/Position kein Speichern (Hinweis am Feld). Zwei Elemente am selben Zug bleiben getrennt. Checkliste: zwei Haken je Karte.
- [ ] Neue Veranstaltung: Abteilungen vorausgewählt wie das Gerät. „Titel & Details“: Abteilung abwählen → Rückfrage, Einträge nur ausgeblendet.
- [ ] Gerät „nur Bühne“, Veranstaltung „nur Licht“: Hinweis mit Knopf zu den Einstellungen.
- [ ] Sync-Paket von einem Ton-Gerät auf ein Licht-Gerät: Veranstaltung/Einrichtung kommt an, Ton-Einträge sind auf dem Licht-Gerät ausgeblendet; Licht-Einträge des Ton-Geräts wurden nicht übertragen.
- [ ] Sync-Paket 2.0.0 auf einem Gerät mit 1.8.1 einspielen → Meldung „bitte zuerst aktualisieren“.
- [ ] Rotlicht: Aufbau-Streifen schraffiert, 2. Phase gefüllt, Tag mit Abteilungsname.
- [ ] „Allgemeine Einrichtung“ ausgefüllt → pinker Rahmen mit Hinweis-Symbol.
- [ ] PDF „nur Ton“: nur Ton-Seiten, Spalten Kanal/Phase/Quelle/Mikrofon, Dateiname `…_Ton_Datum.pdf`.
- [ ] iPad: Tastatur im Ton- und Bühnen-Editor öffnen und schließen; Felder bleiben antippbar, Speichern oben und unten funktioniert.

**Tastatur (ab 2.1.0)**
- [ ] iPad hoch und quer, iPhone, Pixel: Eintrag öffnen, „Weitere Angaben“ aufklappen, das unterste Feld antippen → Feld und Beschriftung stehen über der Tastatur, das Getippte ist lesbar.
- [ ] Mit „Weiter“ durch alle Felder springen: jedes Feld wird sichtbar.
- [ ] Bemerkung mit mehreren Zeilen: Das Feld wächst mit, der ganze Text bleibt sichtbar.
- [ ] Neue Veranstaltung (Titel), Gerätename und Filter-Schnelltasten in den Einstellungen: Eingabefeld und Knöpfe über der Tastatur und antippbar.
- [ ] Tastatur schließen: Blatt, Kopfzeile, Speichern-Knöpfe, „+ Eintrag“ und Rahmen stehen wieder an ihrem Platz.

**PDF (ab 2.1.0)**
- [ ] Alle Abteilungen: Kapitelseite je Abteilung (Allgemein, Vor der Vorstellung, Ablauf/Positionen bzw. Beleuchterzüge), Inhaltsverzeichnis einspaltig und vollständig lesbar, Seitenzahlen stimmen. Einträge ohne Fotos stehen zu mehreren auf einer Seite.
- [ ] PDF „nur Ton“: kein Farbband, keine Licht-Einrichtung.

**Bühne (ab 2.2.0)**
- [ ] Bühnen-Liste: Abschnitte Vorbühne → Portal → Haupt-/Seitenbühne → Hinterbühne, darin unten → oben. Kein Merksatz mehr.
- [ ] Bühnen-Eintrag: Zug aus der Auswahl wählen; „+ Neuer Zug …“ legt ihn in der Zugliste an; „Freie Position …“ mit Ebene und Bereich. Ohne Auswahl kein Speichern.
- [ ] „Positionen“: Zug nach vorne/hinten schieben, Ebene/Bereich ändern → Reihenfolge der Bühnen-Karten passt sich an. Zug umbenennen → Karten zeigen den neuen Namen. Zug entfernen → „Zug entfernt“.
- [ ] Beleuchterzug auf dem Bühnen-Gerät ändern (z. B. Last) und auf dem Licht-Gerät in „Einrichtung · Licht“ speichern: Die Bühnen-Angaben bleiben erhalten. Per Sync-Paket kommt der Zug auf dem anderen Gerät an; ab 2.8.3 gehen auch Einträge fremder Abteilungen mit (gespeichert, aber nur sichtbar, wo die Abteilung eingestellt ist).
- [ ] „Ablauf“: Schritte in Grundeinrichtung, Pausenumbau, Ende anlegen, verschieben, verknüpfen; Antippen der Verknüpfung öffnet den Eintrag mit Fotos.
- [ ] Ton: „Einrichtung Ton“ eintragen → pinker Rahmen, eigene Seite im PDF.
- [ ] PDF alle Abteilungen: Einrichtungsseiten im jeweiligen Kapitel, Inhaltsverzeichnis mit allen drei.

**Vorstellungs-Checkliste (ab 2.3.0, in der Liste ab 2.4.0)**
- [ ] Veranstaltung mit Ton oder Bühne öffnen: „Vor der Vorstellung“ steht oben und ist aufgeklappt; „Vorstellung heute beginnen“ und direkt abhaken.
- [ ] Haken-Knopf in der Kopfzeile → „Neue Vorstellung“; im **Ansichtsmodus** Punkte abhaken: Uhrzeit und Gerät erscheinen, Fortschritt zählt mit.
- [ ] Bühne: Ablauf-Schritte erscheinen als Punkte in Grundeinrichtung / Pausenumbau / Ende.
- [ ] Licht-Punkte auf dem iPad, Ton-Punkte auf dem Pixel abhaken, Sync-Paket hin und zurück: Alle Haken sind auf beiden Geräten.
- [ ] Bearbeitungsmodus: Punkte bearbeiten, „Als Hausvorlage speichern“ → neue Veranstaltung hat diese Punkte.
- [ ] PDF-Protokoll herunterladen und teilen: offene Punkte pink und am Ende aufgelistet.
- [ ] Update auf 2.4.1 auf dem iPad (auch während Doku VT in Safari oder einem zweiten Fenster offen ist): Die App startet, alle Veranstaltungen, Fotos und Durchgänge sind da.

**Rotlicht (ab 2.4.0)**
- [ ] Liste und „Große Bilder“ in Dunkel und Hell (ab 2.4.4): Aufbau- und Einleuchten-/Soundcheck-Karten sind auf einen Blick zu unterscheiden (dunkler Kopf/Streifen ↔ heller Kopf/Streifen, helle Karte); im dunklen Saal blendet der helle Kopf nicht.
- [ ] Rotlicht, Ansicht „Große Bilder“: Kopf mit Kreis/Kanal/Position gut lesbar, Aufbau nur als schraffierte Linie darunter. Feldnamen, Hinweise und graue Texte im dunklen Saal lesbar.

**Papierkorb (ab 2.4.2)**
- [ ] Veranstaltung auf Gerät A löschen, mit B abgleichen: auf B weg. Auf B Backup dieser Veranstaltung importieren → „Wiederherstellen?“ → Ja: Veranstaltung mit allen Fotos zurück. Wieder mit A abgleichen: auch auf A zurück.
- [ ] Startseite → „Papierkorb“ → „Wiederherstellen“.

**Abgleich & Datensicherheit (ab 2.4.3)**
- [ ] Nach dem Update auf jedem Gerät einmal „Sync-Paket senden → Komplett“.
- [ ] Drei Geräte: Eintrag auf dem iPad anlegen, iPad → iPhone (Komplett), iPhone → Pixel („Nur Änderungen“): Der Eintrag ist auf dem Pixel.
- [ ] Veranstaltung löschen, Diagnose → „Speicher aufräumen“: Rückfrage erscheint; danach Papierkorb → Wiederherstellen: alle Fotos sind da.
- [ ] Live iPad ↔ iPhone: auf dem iPad einen Eintrag öffnen, auf dem iPhone denselben Eintrag ändern (Filter) und ein Foto hinzufügen, auf dem iPad die Bemerkung ändern und speichern → Filter und Foto vom iPhone bleiben, Bemerkung vom iPad ist da.
- [ ] „Vor der Vorstellung“: mehrere Punkte sehr schnell hintereinander abhaken, App neu laden → alle Haken sind gespeichert.
- [ ] Gerät mit Uhr auf +1 Tag (manuell gestellt): Titel ändern, Paket an das iPad; dort Titel ändern, Paket zurück → der spätere Titel vom iPad bleibt. Danach Uhr wieder auf automatisch!
- [ ] Live iPad ↔ Pixel mit vielen Fotos (Erstabgleich), währenddessen auf beiden Geräten Einträge speichern → Abgleich wird fertig.
- [ ] (2.9.1) Live iPad ↔ iPhone mit vielen Fotos, mitten in der Übertragung das iPhone sperren: Pille auf dem iPhone „n Bilder fehlen“ (nicht „Synchron“), Protokoll „getrennt, bevor alle Bilder da waren“. Neu verbinden: Die Bilder kommen nach.
- [ ] (2.9.1) Drei Geräte: Licht-iPad → Ton-iPad live (abbrechen, bevor alle Bilder da sind), Ton → Bühne per „Nur Änderungen“-Paket (Bühne: „Bilder fehlen“). Danach Licht → Ton erneut live, Ton → Bühne wieder „Nur Änderungen“: Jetzt sind alle Bilder auf der Bühne.

**Backup & Sync**
- [ ] Komplett-Backup erstellen, auf einem zweiten Gerät einspielen, dann ein zweites Mal einspielen: Es entsteht nichts doppelt.
- [ ] Sync-Paket iPad → iPhone per AirDrop: Änderungen kommen an, der Status wird „Synchron“.
- [ ] Sync-Paket iPad ↔ Pixel über den Fritzbox-Speicher (Dateien-App bzw. Dateimanager).
- [ ] Live: beide Geräte im Theater-WLAN, „Verbindung anbieten“ und „Code scannen“. Der Abgleich läuft durch, danach erscheint eine Änderung auf A sofort auf B.
- [ ] Live iPad ↔ iPad (beide ohne BarcodeDetector): Der eigene QR-Decoder erkennt den Code.
- [ ] Gleichzeitig auf zwei Geräten denselben Eintrag ändern, unterschiedliche Felder: Beide Änderungen bleiben erhalten.
- [ ] Auf A löschen, abgleichen: Der Eintrag ist auch auf B weg und taucht nicht wieder auf.

**2.11.0 – Cue-Kamera in der Android-App – Pixel (plus Gegenprobe iPad)**
- [ ] Pixel, Android-App: Cue-Liste → Kamera. Über dem Auslöser stehen 0,5× / 1× / 2×, das Bild liegt genau im quadratischen Sucher.
- [ ] 0,5× antippen → Weitwinkel, 2× → Ausschnitt. Kamera schließen und wieder öffnen → das zuletzt gewählte Objektiv ist wieder aktiv. Doku-Kamera startet trotzdem mit 1×.
- [ ] Taschenlampe, Belichtung − / + ändern sichtbar das Bild.
- [ ] Vom FOH: Auslöser, Auslöser, „Nächster Cue“, „Nächster Cue“ schnell hintereinander → Cue 1 A/B, 2 A, 3 A, alle mit Foto. Sofort „Fertig“ → nichts fehlt.
- [ ] App kurz in den Hintergrund und zurück → Kamera läuft wieder.
- [ ] iPad/iPhone (Web-App): Cue-Kamera wie bisher.

**2.8.2 – iPad, iPhone, Pixel**
- [ ] Cue-Liste mit 1–13 → „+ Cue“: Schnellauswahl 14 · 15 · 16 und 13.1 … 13.9; 13.4 antippen → Anlegen → beim nächsten „+ Cue“ fehlt 13.4.
- [ ] Kamera bei Cue 13: „+0.1“ dreimal → 13.3, Auslöser → Cue 13.3 · A; „−0.1“ → 13.2. Knöpfe im dunklen Saal mit dem Daumen treffbar, Sucher groß genug (auch iPhone SE).

**2.8.1 – iPad, iPhone, Pixel, Samsung-Tablet**
- [ ] Veranstaltung mit Licht: oben Hinweis Einrichten, dann Vor der Vorstellung, dann „Licht · Ablauf“, dann „Licht · Beleuchterzüge“. Bühne: Ablauf und Positionen getrennt.
- [ ] Vor der Vorstellung zeigt keine Pausen- oder Nachher-Schritte; im Ablauf einen Pausen-Schritt abhaken (auch ohne „Vorstellung heute beginnen“) → Haken bleibt, PDF-Protokoll zeigt ihn.
- [ ] Bearbeitungsmodus ohne Hinweis: Knopf „+ Hinweis Einrichten · …“; mit Hinweis: Stift im Kasten. Ablauf-Editor ohne Hinweisfeld.
- [ ] Licht-Eintrag → Weitere Angaben → Sub „3 7“ → Karte zeigt „SUB 3+7“ neben dem Kreis; ohne Sub nichts. PDF: neben dem Kreis.
- [ ] Foto im Eintrag antippen → „Zu Einleuchten kopieren“ → Foto in beiden Phasen; eine Kopie markieren ändert die andere nicht.
- [ ] Requisite: neuer Gegenstand → „Vor der Vorstellung“ unter „Wann gebraucht?“ sichtbar und gewählt.
- [ ] Requisite: Personen → Ensemble bearbeiten → Person hinzufügen → zurück: Person steht sofort unter „Aus dem Ensemble“.
- [ ] Haus-Ort „Hinterbühne“ statt „Bühne hinten“ (auch in bestehenden Stücken).
- [ ] **Samsung-Tablet:** Eintrag → Foto → Mediathek → mehrere Fotos aus der Galerie → alle erscheinen, Speichern wird frei. HEIF-Foto → Hinweis statt Hängen. Diagnose → Protokoll zeigt nicht übernommene Fotos.

**2.8.0 – Cue-Fotos – iPad, iPhone, Pixel**
- [ ] Startseite → Cue-Fotos → „+ Cue-Liste“ (Titel einer Veranstaltung antippen, Spielstätte, Datum) → Liste öffnet sich im Bearbeitungsmodus.
- [ ] Vom FOH im dunklen Saal: „Kamera“ → Auslöser dreimal schnell → Cue 1 A, B, C; „Nächster Cue“ → Cue 2 A. Kein weißes Aufblitzen, Taschenlampe aus, Bildschirm geht nicht aus. Knöpfe mit dem Daumen treffbar.
- [ ] Nummer oben antippen → „12,5“ → Auslöser → 12.5 A; „Nächster Cue“ → 13 A (bzw. die nächste vorbereitete Cue).
- [ ] Zehn Fotos schnell hintereinander: kein Warten, Zähler „✓ … gespeichert“ stimmt; Kamera schließen, während noch gespeichert wird → Hinweis, danach sind alle Fotos da.
- [ ] Objektiv (iPhone: Tele) wählen, Kamera schließen und wieder öffnen → gleiches Objektiv; die Doku-Kamera behält ihr eigenes.
- [ ] Pixel: Belichtung −/+ erscheint und dunkelt das Bild ab.
- [ ] Vorbereiten: „Mehrere“ 1–40 → 40 Cues; Kamera startet bei der ersten Cue ohne Foto.
- [ ] Cue antippen (Bearbeiten): Name, Notiz, je Bild Notiz und Hinweis; Nummer auf eine vorhandene ändern → Rückfrage „zusammenführen“.
- [ ] Foto antippen: Markieren → Stift-Symbol am Bild; „Original wiederherstellen“; „Zu anderer Cue …“; löschen.
- [ ] Ansichtsmodus: Foto antippen → Bildansicht mit Cue, Bild, Hinweis; „Nächster Cue“ springt weiter.
- [ ] PDF: Deckblatt mit allen Cues (auch „kein Foto“), je Foto eine Seite, Kopfzeile Stück · Spielstätte · Datum, sortiert nach Nummer. Danach Frage „Liste löschen?“ → „Endgültig“ → Diagnose zeigt weniger Speicher.
- [ ] Sync-Paket iPad → iPhone → Pixel und Live: Listen und Fotos kommen auf allen Geräten an, auch auf einem Gerät nur mit Ton. Paket an ein Gerät mit 2.7.0: „bitte zuerst aktualisieren“.
- [ ] Rotlicht: Liste und Kamera rot, lesbar.

**2.7.0 – iPad, iPhone, Pixel**
- [ ] Live Pixel → iPad: neuen Licht-Kreis mit Fotos auf dem Pixel anlegen → Fotos erscheinen auf dem iPad ohne Neustart (vorher erst „Bild fehlt“, dann das Bild).
- [ ] Großes Sync-Paket (100+ Fotos) auf dem iPad einspielen: läuft durch, Fortschritt zählt mit.
- [ ] Licht-Eintrag: Position und Zug getrennt, Zug-Schnelltasten = Beleuchterzüge, kein DMX-Feld; Warnhinweis erscheint auf Karte, Detail, Bildansicht, Großbild, PDF.
- [ ] „+ Hinweis“ im Eintrag (z. B. Pausenumbau) → steht auf der Karte, unter „Licht · Beleuchterzüge & Ablauf“ und in „Vor der Vorstellung“ zum Abhaken.
- [ ] „Hinweis Einrichten“ ausfüllen → eigener Kasten ganz oben, immer offen.
- [ ] Weit nach unten scrollen → Schnellzugriff in der Werkzeugleiste springt zu „Vor der Vorstellung“ bzw. „Beleuchterzüge“ und klappt auf.
- [ ] Großbild: Leiste mit Kreis, Gruppe, Filter, Adresse, Position, Zug und darunter die weiteren Angaben bleibt beim Scrollen oben stehen.
- [ ] Startseite: Demo und Testvorstellung stehen unten; Spielstätten-Rahmen nicht mit Abteilungsfarben verwechselbar.

**Requisite 2.6.1 – iPad, iPhone, Pixel**
- [ ] Gegenstand → „Zu wem“: Rolle und Darsteller/in getrennt eintragen; „Schnellauswahl bearbeiten“ aus dem Gegenstand heraus; Antippen eines Schnellauswahl-Namens fügt die Person hinzu. Dieselbe Liste unter Einstellungen → Requisite.
- [ ] Einrichten: Ortsbänder gut lesbar und beim Scrollen oben haftend; „Neu beginnen“ leert die Haken.
- [ ] Ablauf (Bearbeiten): Gegenstand nach oben/unten, in anderen Abschnitt verschieben; Checkliste und PDF zeigen dieselbe Reihenfolge.
- [ ] Neues Stück: keine festen Punkte vorbelegt.

**Requisite 2.6.0 – iPad, iPhone, Pixel**
- [ ] Neue Veranstaltung: Spielstätte antippen (oder „Sonstiges …“ mit Text); Plakette auf der Startseite, Ort in der Kopfzeile, PDF-Kopf „Titel · Spielstätte“. Filter auf der Startseite bei zwei Spielstätten.
- [ ] Neues Stück mit Requisite: Ablauf = Vor der Vorstellung · Teil 1 · Nach der Vorstellung. „+ Abschnitt → Pause“ legt nur die Pause an; „+ Abschnitt → Teil“ legt „Teil 2“ an.
- [ ] Einrichten: großer Kopf „Vor der Vorstellung“, ersten Haken antippen → Hinweis „Durchgang angelegt“, Fortschritt zählt; nach Neuladen noch abgehakt; auf dem zweiten Gerät nach Abgleich ebenfalls.
- [ ] Gegenstand anlegen: „Wann gebraucht?“ steht auf „Vor der Vorstellung“; „Teil 1“ dazu, „Wofür“ ausfüllen → Karte zeigt „Teil 1 – für …“, im Ablauf steht er unter Teil 1 mit Haken.
- [ ] Ablauf (Bearbeiten) → „Gegenstände zuordnen“ in der Pause: mehrere auswählen, Übernehmen → stehen in der Pause; „Vor der Vorstellung“ abwählen → kein Haken mehr in Einrichten.
- [ ] Mit Handschuhen: große Haken (76 px breit) treffen, ohne die Karte zu öffnen.

**Requisite (ab 2.5.0) – iPad, iPhone, Pixel**
- [ ] Einstellungen → Requisite einschalten: Hinweis „Haus-Orte, Vorlagen und Demo angelegt“, Demo „Einfache Leute“ erscheint. Gerät ohne Requisite sieht aus wie 2.4.4.
- [ ] Im dunklen Saal mit Handschuhen: „+ Gegenstand“ → Foto → Name (Vorschlag antippen) → Ort-Knopf → Speichern. Alle Knöpfe treffbar, Tastatur verdeckt kein Feld.
- [ ] Serie am Requisitentisch: „Speichern + nächster am selben Ort“ mehrmals, Person wechseln; Ansicht „Einrichten“ zeigt den Tisch nach Person gegliedert.
- [ ] Ort-Picker: Suche, Haus-Orte, „+ Neuer Ort“; Orte → „Raster anlegen“ A–F × 1–4; Ortsfoto aufnehmen und in der Liste antippen.
- [ ] Ablauf während einer Probe: „Vorstellung heute beginnen“, Schritte abhaken (Ansichtsmodus), erledigte Abschnitte werden blass, der nächste ist offen; Foto-Knopf am Schritt zeigt den Gegenstand groß.
- [ ] „+ Pause“ → Teil 1 / Pause / Teil 2; Pause entfernen → „Vorstellung“. Schritt in anderen Abschnitt verschieben.
- [ ] Gegenstand als Waffe markieren → Angebot der zwei Waffen-Schritte. Filter „Sicherheit“ zeigt Gegenstände und Schritte nach Kategorie.
- [ ] Rotlicht: Karten, Ablauf, Sicherheits- und Defekt-Hinweise (Symbol + Text) lesbar, erledigte Schritte zusätzlich durchgestrichen und „erledigt“.
- [ ] Sync-Paket Requisite-Tablet → iPad (iPad mit Requisite): alles kommt an. Requisite-Tablet → Gerät nur Licht: Veranstaltung kommt an, Gegenstände nicht. Paket an ein Gerät mit 2.4.4: „bitte zuerst aktualisieren“.
- [ ] Live Requisite-Tablet ↔ iPad: Gegenstand auf beiden ändern (verschiedene Felder) → beides bleibt; Haus-Ort-Notiz kommt an.
- [ ] PDF Requisite teilen: Kapitel mit Sicherheit, Personen, Ablauf mit Kästchen und Seitenverweis, Verbrauch, Gegenstände nach Ort bzw. Person; Dateiname `…_Requisite_Datum.pdf`.
- [ ] Smartphone: Leiste „Alle / L / T / B / R“ ohne waagrechtes Scrollen; „Ort · Ablauf · Personen“ passt.

**Korrekturen 2.8.3 (auf echten Geräten prüfen)**
- [ ] Abendvorstellung: nach Mitternacht weiter abhaken (Ablauf, Requisite „Einrichten“) → derselbe Durchgang, „Vorstellung heute beginnen“ erscheint erst nach 4 Uhr.
- [ ] Licht-iPad und Ton-Pixel beginnen beide „Vorstellung heute beginnen“ ohne Abgleich, haken ab, dann Abgleich → ein Durchgang mit allen Haken (auch im PDF-Protokoll).
- [ ] iPhone/Pixel quer: Doku- und Cue-Kamera mit Sucher links, Knöpfe rechts; alles erreichbar.
- [ ] Rotlicht, dunkler Saal: Doku-Kamera ohne weißen Knopf und ohne Aufblitzen; Fehlermeldung (z. B. Speicher voll) sieht anders aus als „Gespeichert“; Bildansicht rot.
- [ ] Smartphone quer, lange Liste: Werkzeugleiste klappt beim Runterscrollen weg und kommt beim Hochscrollen zurück.
- [ ] Großbild auf dem iPhone: „123+124“ bricht höchstens nach dem „+“ um.
- [ ] Ansichtsmodus: Titel antippen / ⋯ → Löschen fragt erst „Bearbeiten einschalten?“.
- [ ] Gleicher Beleuchterzug: Licht trägt Bestückung ein, Bühne (anderes Gerät) die Last, dann Abgleich → beides steht (alle Geräte auf 2.8.3).
- [ ] Pakete im Kreis (Licht → Ton → Bühne → iPad Alle, je „Nur Änderungen“) → das iPad hat alle Einträge.

**Stückdaten (ab 2.9.0)**
- [ ] iPad (Requisite-Tablet): „+ Veranstaltung“ → „Mehr Angaben“ → zwei Personen aus dem Ensemble antippen (Rolle eintippen), eine frei mit „+ Person“; Dauer, Zuständig Requisite, Notiz → „Anlegen“. Die Personen stehen in der Requisite unter „Personen“ in derselben Reihenfolge.
- [ ] Im Formular „Ensemble bearbeiten“ → Person ergänzen → zurück: neue Schnelltaste da, schon eingetippte Zeilen noch da.
- [ ] Abteilung im Formular an- und abwählen: das Zuständig-Feld erscheint bzw. verschwindet sofort.
- [ ] Zwei Geräte gleichzeitig (Live oder Paket): Licht-iPad trägt „Zuständig Licht“ ein, Ton-Pixel „Zuständig Ton“ → nach dem Abgleich stehen beide auf beiden Geräten.
- [ ] Ansichtsmodus: Titel antippen bzw. ⋯ → „Als abgespielt markieren“ fragt erst nach dem Bearbeitungsmodus.
- [ ] Stück abspielen (⋯ → „Als abgespielt markieren“): verschwindet von der Startseite, „Abgespielt (1)“ erscheint unten; dort öffnen, Hinweis oben, „Wieder in den Spielplan“ → zurück auf der Startseite. Nach dem Abgleich auf dem zweiten Gerät ebenso.
- [ ] In der Veranstaltung: je Abteilung „Zuständig: … · Dauer …“ über den Kästen; im Bearbeitungsmodus antippen öffnet die Stückdaten mit dem Zuständig-Feld.
- [ ] Gastspiel: Licht-iPhone, Stück mit Licht/Ton/Bühne/Requisite → Stückdaten → „Alle Abteilungen dieses Stücks hier anzeigen“ → alle vier Abteilungen sichtbar, Plakette „alle Abteilungen“ auf der Startseite. Sync-Paket vom Requisite-Tablet einspielen → Gegenstände und Fotos kommen an. Schalter aus → nur Licht, Daten bleiben.
- [ ] Stück einer fremden Abteilung öffnen → „Hier trotzdem anzeigen (nur dieses Stück)“.
- [ ] PDF teilen (iPad, iPhone, Pixel): Kapitelseiten mit „Zuständig: … · Dauer: …“, Fußzeile „Zuständig …“, Deckblatt wie bisher; Umlaute korrekt.
- [ ] Abgleich mit einem Gerät auf 2.8.3 (Paket und Live, beide Richtungen): keine Meldung, Zuständige und „abgespielt“ bleiben erhalten, wenn 2.8.3 den Titel ändert. 2.8.3 zeigt das abgespielte Stück weiter normal an.
- [ ] iPhone SE / kleines Android (320–375 px): Formular ohne waagrechtes Scrollen, Besetzungszeilen bedienbar, Tastatur verdeckt das aktive Feld nicht.

**Offline & Robustheit**
- [ ] App zum Home-Bildschirm hinzufügen, einmal öffnen, dann Flugmodus: Die App startet und alles funktioniert.
- [ ] Neue Version hochladen (`APP_VERSION`, `sw.js`, `version.json` erhöhen): Der Hinweis „Aktualisieren“ erscheint, danach ist die neue Version aktiv.
- [ ] 2.12.0: *Einstellungen → Gerät → Nach Update suchen* meldet „ist aktuell“ bzw. bietet die neue Version an (iPad und iPhone).
- [ ] 2.12.0 (Android-App): Neuer Eintrag → Foto: Der Sucher zeigt das Kamerabild, nach „Fertig“ ist der Eintrag mit Foto wieder da.
- [ ] 2.14.0: PDF mit einem langen Ablauf-Schritt (Requisite): steht vollständig da, Plakette „REQUISITE · ABLAUF“.
- [ ] 2.13.1 (Android-App): Kein schwarzer Balken im Sucher, auch nach Objektivwechsel und Drehen. Was am unteren Rand des Suchers liegt, liegt auch am unteren Rand des Fotos.
- [ ] 2.13.0 (Android-App): Pixel 6 Pro zeigt 0,7/1/4, Pixel 8 Pro 0,5/1/5. Auf Tele schalten und die Hauptlinse mit dem Finger abdecken: Das Bild bleibt frei. Foto auslösen, danach zurück auf 1×. In der Diagnose steht „echte Linse aktiv“.
- [ ] 2.12.0: Bearbeiten an → zurück zu den Veranstaltungen → andere Doku öffnen: Ansicht.
- [ ] Diagnose: Speicher, dauerhafter Speicher, offene Änderungen, Protokoll.

---

## 3. Bewusste Designentscheidungen und Abweichungen

49. **Ein Formular für Anlegen und Bearbeiten (ab 2.9.0):** `App.showForm` – beide sehen immer gleich aus. Die Feld-IDs `#ns-t` (Anlegen) und `#sh-t`/`#sh-n` (Bearbeiten) bleiben, damit bestehende Abläufe und Tests weiter passen. Die Titelleiste heißt beim Bearbeiten „Stückdaten“.
50. **„Nur geänderte Felder“ gegen den Stand beim Öffnen:** Verglichen wird mit dem Formularstand beim Öffnen, nicht mit dem aktuellen Datensatz. Kommt während des Bearbeitens eine Änderung eines anderen Geräts herein, wird sie so nicht mit dem alten Formularwert zurückgedreht.
51. **Besetzung beim Bearbeiten speichert sofort** (bestehendes `Req.editPersons`), unabhängig von „Speichern“ des Formulars – wie bisher in der Requisite. Beim Anlegen dagegen alles in einer Transaktion.
52. **Zuständig-Zeile auch bei Bühne mit nur Dauer:** „nur die vorhandenen Teile“ – fehlt der Zuständige, steht nur „Dauer …“. Die Zeilen stehen ganz oben, noch über „Hinweis Einrichten“, damit sie bei „Alle“ als kurzer Stückkopf zusammenstehen; mit Abteilungs-Plakette, sobald mehrere Abteilungen angezeigt werden.
53. **Abgespielt ist ein Feld, kein Papierkorb:** Ausblenden ist reversibel und wird abgeglichen; gelöscht wird nichts. Geräte mit 2.8.x zeigen das Stück weiter an (gewollt, siehe Prompt). Zurück aus einem abgespielten Stück führt ins Archiv statt auf die Startseite, wo es nicht steht.
54. **Gastspiel-Schalter je Stück und Gerät:** `Settings.v.depts` bleibt unberührt. Für den Abgleich zählt die Vereinigung (`App.deviceDepts`) – sonst würde ein Licht-Gerät die Requisite des Gastspiel-Stücks beim nächsten Import wieder verwerfen. Haus-Orte werden angelegt (feste IDs), Demo/Testvorstellung der Requisite nicht. Der Schalter wird im Formular erst mit „Speichern“/„Anlegen“ wirksam; „Hier trotzdem anzeigen“ setzt ihn sofort.
55. **PDF-Zeile nie allein auf einer neuen Seite:** Zuständig/Dauer wird nur einer Kapitelseite vorangestellt, die es ohnehin gibt; sonst steht der Zuständige nur in der Fußzeile. Requisite: Dauer-Zeile ergänzt, ohne Dauer eine eigene „Zuständig“-Zeile auf der vorhandenen Seite.
0h. **Nachladen langer Listen (ab 2.9.2):** `renderList` zeichnet je 60 Karten, der Rest folgt beim Scrollen (Platzhalter `.sentinel`). Jedes Stück öffnet seinen Karten-Container selbst; setzt es den laufenden Abschnitt fort, wandert der Inhalt in den letzten `.cards`-Container der Liste. Bis 2.9.1 fehlte dieser Container ab Karte 61 (die Karten hingen lose in der Liste, Großbild und Kachel ohne Layout). Test: `test_292.py`.
0g. **Automatischer Test (ab 2.9.0):** `test_290.py` (Stückdaten-Formular über die Oberfläche, Besetzung, nur geänderte Felder mit zweitem Gerät, Ansichtsmodus, Archiv, Zuständig-Zeile, Duplizieren, Gastspiel mit Paket und Live-Verbindung, PDF inkl. qpdf und Deckblatt-Vergleich, Merge-Eigenschaften, XSS, 320 px). Mit zweitem Ordner (2.8.3) zusätzlich Mischbetrieb in beide Richtungen, Paket und Live.

32. **Cue-Fotos als eigener Bereich (ab 2.8.0):** Cue-Listen sind keine Veranstaltung und keine Abteilung – sie werden pro Termin angelegt und nach dem PDF meist gelöscht. Deshalb eigene Datensätze statt Einträgen in `entries` (ältere Geräte würden unbekannte Abteilungen als Licht zeigen) und Abgleich ohne Abteilungsfilter.
33. **Ein Auslöser zählt die Bilder einer Cue hoch (A, B, C …),** „Nächster Cue“ springt weiter. Hochzählen immer zur nächsten ganzen Nummer (12.5 → 13), weil Punkt-Cues eingeschoben sind; vorbereitete Cues haben Vorrang.
34. **Eigene Kamera statt Umbau der Doku-Kamera:** Die Doku-Kamera sammelt Fotos für den Editor und speichert erst mit „Speichern“; die Cue-Kamera speichert jedes Foto sofort in einer Warteschlange. Ein gemeinsamer Umbau hätte die bewährte Kamera verändert.
35. **Kein echter Blitz:** Der Browser löst keinen Kamerablitz aus; angeboten wird nur die Taschenlampe (Dauerlicht), standardmäßig aus. Weißabgleich lässt sich im Browser nicht verlässlich festhalten – Farben der Stimmungen sind daher nur ungefähr (Gedächtnisstütze).
36. **„Endgültig löschen“ zusätzlich zum Papierkorb:** Der Papierkorb hält die Bilddaten (wie bei Veranstaltungen). Weil Cue-Fotos nach dem Export Speicher freigeben sollen, gibt es das endgültige Löschen; der Datensatz bleibt als Tombstone, damit der Abgleich die Liste nicht wieder auftauchen lässt.
37. **Vor der Vorstellung nur vorher (ab 2.8.1):** Der Kasten ist die Liste für den Gang vor Einlass. Während, Pause und danach brauchen eine eigene Reihenfolge und sind im Kasten „Ablauf“ abhakbar – derselbe Durchgang, damit das Protokoll vollständig bleibt.
38. **Sub als „Weitere Angabe“, aber neben dem Kreis:** Das Feld wird selten gebraucht und bleibt deshalb aus der Grundmaske; wenn eingetragen, gehört es zum Kreis und steht nicht zwischen den übrigen Angaben.
39. **Haus-Ort umbenennen ohne neue Kennung:** Feste Kennungen verhindern Dubletten beim Abgleich mit älteren Geräten; deshalb `STD_ALIAS` statt einer neuen Kennung.
40. **HEIF nicht selbst dekodieren:** Ein eigener HEVC-Decoder wäre groß und langsam. Der Hinweis auf die Kamera-Einstellung löst das Problem an der Quelle.
43. **Spieltag bis 4 Uhr (ab 2.8.3):** Abendvorstellungen enden nach Mitternacht, Abbau und „Nach der Vorstellung“ gehören zum Vorabend. Um 4 Uhr beginnt der neue Tag; eine Matinee am Folgetag bekommt damit ihren eigenen Durchgang.
44. **Feste Kennung statt Anzeige-Zusammenfassung:** Zwei Geräte, die unabhängig beginnen, erzeugen denselben Datensatz – der normale feldweise Merge erledigt den Rest, im PDF und in jeder Ansicht. Ältere Doppel-Durchgänge werden einmalig zusammengeführt; „Neu beginnen“ bleibt ein eigener Durchgang.
45. **Alles weitergeben statt sternförmig:** Jedes Gerät gibt beim Abgleich alles weiter, was es hat (außer Requisite an Geräte ohne Requisite). Pakete werden dadurch größer, dafür ist die Reihenfolge der Abgleiche egal. Die Geräte speicherten fremde Einträge ohnehin schon.
46. **Ansichtsmodus mit Rückfrage statt ausgeblendeter Menüpunkte:** Titel, ⋯-Menü und „Zurücksetzen“ bleiben sichtbar; wer im Ansichtsmodus ändern will, wird gefragt und kann den Bearbeitungsmodus direkt einschalten. Auf den Übersichten (ohne Umschalter) bleibt alles wie bisher.
47. **Werkzeugleiste einklappbar nur bei niedrigem Bildschirm** (Smartphone quer, Höhe ≤ 560 px): Beim Runterscrollen klappt sie weg, beim Hochscrollen kommt sie zurück. Hochformat und Tablets unverändert.
48. **Kein weißes Aufblitzen in der Doku-Kamera** im dunklen und im Rotlicht-Modus (wie bei der Cue-Kamera ein dezenter Rand); im hellen Modus bleibt es.
0f. **Automatischer Test (ab 2.8.3):** `test_283.py` (alle Korrekturen aus dem QA-Bericht zu 2.8.2, u. a. Mitternacht mit verstellter Uhr, zwei Geräte, Kameras quer, Rotlicht, Feldgrenzen, Zug-Simulation mit fünf Geräten, Kreis-Abgleich, Ansichtsmodus). `test_stress.py` aus der QA-Runde ist an 2.8.3 angepasst (geänderte Erwartungen mit „2.8.3:“ markiert).
0e. **Automatischer Test (ab 2.8.2):** `test_282.py` (Schnellauswahl beim Anlegen, ±0,1 in der Cue-Kamera, Smartphone-Breiten).
41. **Vorschläge nach der zuletzt angelegten Cue, nicht nach der höchsten:** Wer eine Liste 1–40 vorbereitet und dann bei 13 eine Punktstimmung einschiebt, bekommt die Vorschläge dort, wo er gerade arbeitet.
42. **±0,1 legt nichts an:** Durchzählen ist nur das Ziel der nächsten Aufnahme; sonst entstünden leere Cues 13.1, 13.2 … beim Weiterklicken.
0d. **Automatischer Test (ab 2.8.1):** `test_281.py` (Änderungen aus 2.8.1, simulierte Kamera, Galerie-Import über das Datei-Feld) und `test_basis.py` (bisher `test_280.py`). Den Samsung-Import bitte auf dem Tablet selbst prüfen – Galerie, Speicher und HEIF lassen sich im Test nur nachbilden.
0c. **Automatischer Test (ab 2.8.0):** `test_280.py` (heute `test_basis.py`; die Prüfungen aus 2.7.0, Version angepasst) und `test_cues.py` (Cue-Fotos, Chromium mit `--use-fake-device-for-media-stream`; mit zweitem Ordner zusätzlich die Ablehnung von Format 4 durch 2.7.0). Echte Geräte ersetzt das nicht: Wake Lock, Taschenlampe, Belichtung und Objektive bitte auf iPad/iPhone/Pixel prüfen.
0b. **Automatischer Test (ab 2.5.0 neu aufgebaut):** Die Testdatei aus 2.4.3/2.4.4 lag bei der Erweiterung nicht vor; `test/test_dokuvt.py` wurde deshalb neu geschrieben. Aufruf wie bisher (`python3 test/test_dokuvt.py`, `<ordner>`, `-k <teil>`), neu `--alt <ordner>` mit einer Fassung 2.4.4 für den Vergleich. Ab 2.6.1 37 Prüfungen, ab 2.6.0 34 (zusätzlich Einrichten als Checkliste, „Wann gebraucht“/Zuordnen, Spielstätte). Grundfunktionen (Start/Demo, Speichern und Neuladen mit Zusammenführen, Editor über die Oberfläche, Speichern ohne Änderung schreibt nichts, alle Ansichten, PDF mit qpdf, Backup zweimal, Papierkorb, Live-Abgleich per WebRTC, Smartphone-Breite) und die 21 Requisite-Prüfungen aus der Vorgabe plus Duplizieren (u. a. DOM- und PDF-Seitenvergleich mit 2.4.4 für Geräte ohne Requisite, Format 3 wird von echtem 2.4.4 abgelehnt, 2.4.4-Dateien zweimal einlesen, Live mit/ohne Requisite, Aufräumen, Merge-Eigenschaften mit Haus-Daten, PDF-Inhalt, Kontrast, XSS). Die Prüfungen T1–T17 der früheren Suite (Code-Review 2.4.2) sind darin nicht alle enthalten und sollten beim Zusammenführen mit der alten Datei übernommen werden.
22. **Requisite ohne Fachbegriffe:** In der Requisite-Oberfläche erscheinen keine Phasen, „Kreis“, „Zug“ oder „Abteilung“. Tag und PDF-Plakette heißen nur „REQUISITE“; intern bleibt die Foto-Kategorie „A“.
23. **Eigene Ansichten statt Darstellungs-Umschalter:** Bei Requisite ersetzen „Einrichten · Ablauf · Personen“ (bis 2.5.0 „Nach Ort“) die Liste/Kacheln/Großbild-Knöpfe – die Zettel der Requisite sind nach Ort und Person aufgebaut, nicht nach Fotos. Bei „Alle“ erscheint die Requisite als Abschnitt nach Bühne in der normalen Liste.
24. **Haus-Daten als eigener Datensatz** (nicht in den Einstellungen): Haus-Orte und Vorlagen sollen auf allen Requisite-Geräten gleich sein und werden deshalb abgeglichen; die Einstellungen sind gerätebezogen.
25. **Format 3 nur bei Requisite-Inhalt:** So bleibt der Austausch mit Licht-/Ton-/Bühnen-Geräten, die noch 2.4.4 haben, möglich, und kein Requisite-Gegenstand landet unbemerkt als Licht-Eintrag auf einem alten Gerät.
26. **Pause entfernen = Teile zusammenführen (nur 2.5.0, ab 2.6.0 ersetzt durch 30):** Sonst blieben „Teil 1“ und „Teil 2“ ohne Pause dazwischen stehen. Die Schritte der Pause und des folgenden Teils kommen mit Rückfrage an das Ende des Teils davor.
27. **Rotlicht-Hinweistext minimal heller** (`--muted` `#c43a2e` → `#c63c30`, 3,99 → 4,09 : 1), damit die in 2.4.0 zugesagten 4 : 1 wirklich erreicht werden. Betrifft auch Licht/Ton/Bühne – die einzige sichtbare Änderung für Geräte ohne Requisite.
28. **Einrichten ist die Checkliste (ab 2.6.0):** Statt einer separat gepflegten Liste „Vor der Vorstellung“ sind die Gegenstände selbst die Punkte. Der Haken sitzt links groß auf der Karte (Handschuhe, Halbdunkel); die Karte rechts davon öffnet weiter Fotos/Details. Der erste Haken legt den Tagesdurchgang an – „Vorstellung heute beginnen“ war ein überflüssiger Schritt. Der Kasten „Vor der Vorstellung“ über der Liste entfällt bei Requisite allein, weil er dieselben Punkte doppelt zeigen würde; bei „Alle“ bleibt er.
29. **„Wann gebraucht“ als Abschnitt-Liste statt Freitext:** Nur so lassen sich Gegenstände im Ablauf an der richtigen Stelle anzeigen und abhaken. Fehlt das Feld (alle Gegenstände aus 2.5.0), gilt „Vor der Vorstellung“ – das entspricht der bisherigen Arbeitsweise, ohne Daten umzuschreiben. Freitext dazu in „Wofür“.
30. **Pause ohne Automatik (ab 2.6.0):** Abschnitte werden einzeln angelegt; die Nummerierung der Teile und Pausen ergibt sich aus der Reihenfolge. Bestehende Stücke mit „Vorstellung“ heißen jetzt „Teil 1“ (nur Anzeige, kein Datenumbau).
31. **Spielstätte als vorhandenes Textfeld:** Kein neues Feld und kein Formatwechsel – ältere Geräte zeigen und gleichen die Spielstätte weiter als Text ab.
0a. **Automatischer Test (neu ab 2.4.3):** `test/test_dokuvt.py` – Python + Playwright (Chromium), ohne pytest lauffähig: `python3 test/test_dokuvt.py` (prüft die App im Ordner darüber), `python3 test/test_dokuvt.py <ordner>` (andere Fassung zum Vergleich), `-k <teil>` (nur passende Tests). Startet selbst einen lokalen Server; jedes Gerät ist ein eigener Browser-Kontext. 35 Prüfungen: Grundfunktionen (Start/Demo, Speichern und Neuladen, Zusammenführen gleicher Kreise, Editor über die Oberfläche, Speichern ohne Änderung schreibt nichts, alle Ansichten ohne Seitenfehler, PDF mit qpdf-Prüfung, Backup zweimal einspielen, Papierkorb, Live-Abgleich per WebRTC zwischen zwei Kontexten, Smartphone-Breite) und die Befunde der Code-Review 2.4.2 (T1–T17: Weitergabe über ein drittes Gerät, Aufräumen mit Papierkorb, gleichzeitige Schreibvorgänge, Editor bei Live-Änderung, falsche Uhr, XSS über Kennungen, einzeln Gelöschtes beim Wiederherstellen, Rückrollen bei Fehler, `__proto__`, defekte Bilder, QR-Fuzz, Merge-Eigenschaften, Duplikate fremder Abteilungen, Live-Senden unter Last, atomare Transaktion, Rückfrage beim Aufräumen). Gegen 2.4.2 schlagen 15 davon fehl. Die frühere Testsuite (bis 148 Prüfungen) ist nicht mehr vorhanden; Teile davon (Tastatur-Nachbildung, Kamera-Farben, Zug-Auswahl) fehlen im neuen Test und kommen in den nächsten Etappen dazu.
13. **Abteilung bestimmt den Farbton, Phase die Darstellung** (Aufbau umrandet/dunkel, 2. Phase gefüllt/hell) – so bleibt alles auch ohne Farbsehen und im Rotlicht über Form und Tag unterscheidbar.
14. **Rot = Licht, deshalb `--danger` Karminrosa** und der Einrichtungs-Rahmen pink mit Symbol. Gefahr ist zusätzlich immer über Symbol und Text erkennbar.
15. **Ton/Bühne schon in 2.0.0 bedienbar:** Der Editor baut sich aus `DEPT`; Licht ergibt dabei exakt das Layout aus 1.7.0. Die Bühnen-Zugauswahl aus der Zugliste und die PDF-Kapitel je Abteilung kommen in den nächsten Etappen.
15b. **Vorstellungs-Durchgänge als eigener Datensatz** (seit 2.3.0) statt im Show-Datensatz: Bei jeder Vorstellung entstehen neue Haken; im Show-Datensatz würde er stetig wachsen und bei jedem Abgleich mitgeschickt. Abhaken ist bewusst auch im Ansichtsmodus möglich – das ist der Zweck der Liste –, Löschen und Bearbeiten der Punkte nicht.
16. **Bühne: Zug/Position als Auswahl** (seit 2.2.0) mit „+ Neuer Zug“ und „Freie Position“; der Name wird als Kopie mitgespeichert, damit PDF und Abgleich auch ohne Zugliste lesbar bleiben.
19. **Bühne nach Bereich gegliedert (seit 2.4.0):** Bühne hat nur Aufbau-Fotos; die Gliederung nach Bereich (vorne → hinten, darin unten → oben) entspricht der Arbeitsweise der Bühnentechnik. Der Merksatz über der Liste ist entfallen – die Reihenfolge ergibt sich aus der Liste selbst.
20. **Ablauf statt Freitext für die Bühne:** Der Zettel der Bühnentechnik (Garland) beschreibt einen Ablauf in Abschnitten – deshalb Schritte statt eines Textfelds. Abhaken pro Vorstellung kommt mit der Vorstellungs-Checkliste (2.3.0), die die Ablauf-Schritte als Punkte nutzen kann.
21. **Bereich als grobe Tiefe:** Für freie Positionen gibt es keinen Zug mit Listenplatz; der Bereich (Vorbühne … Hinterbühne) ordnet sie trotzdem richtig ein. Züge haben zusätzlich ihren Platz in der Liste.
18. **Tastatur ohne Größenänderung des Blatts:** 1.8.0 hatte das Blatt auf die sichtbare Höhe verkleinert – auf dem iPad ließen sich danach keine Felder mehr antippen. Seit 2.1.0 bleibt die Geometrie des Blatts unverändert; nur Inhalt (Innenabstand, Scrollposition) und bei kleinen Blättern ein `transform` ändern sich. Die Gegenprobe im Test (ohne `Kb`) schlägt an, echte Geräte bitte trotzdem prüfen – die iOS-Tastatur lässt sich im Browser-Test nur nachbilden.
17. **Versionierung:** Etappe 1 erscheint als 2.0.0 (statt 1.9.0), weil sich Farbsystem und Paketformat ändern. Die weiteren Etappen: 2.1.0 (Ton/Bühne vollständig, Tastatur), 2.2.0 (Zugliste, Einrichtung je Abteilung, Bühnen-Reihenfolge und -Ablauf), 2.3.0 (Vorstellungs-Checkliste).
0. **Automatischer Test (ab 1.3.0, erweitert in 1.4.0):** 127 Prüfungen (inkl. Import der echten Garland-Datei) in Chromium mit simulierter Kamera – Start, Liste, Filter, Suche, Sortierung, Lightbox, Checkliste, Editor mit Kamera und Schnelltasten, Zusammenführen, Markieren, PDF (qpdf-Prüfung, Umlaute, Seitenzahl), Backup-Import auf zweitem Gerät, Sync-Paket, QR (auch gedreht), WebRTC-Live-Abgleich zwischen zwei Geräten, Einstellungen, iPad hoch und iPhone. Echte Geräte ersetzt das nicht: Safari-Teilen, mehrere Kameras und Taschenlampe bitte auf iPad/iPhone/Pixel prüfen.
12. **Farbiger Rand nur in der Anzeige**, nicht ins Foto eingebrannt. So bleibt ein Foto korrekt, wenn es später in die andere Kategorie verschoben wird, und das PDF zeigt saubere Bilder.

1. **Feld-Zeitstempel statt Eintrags-Zeitstempel.** Wenn zwei Leute denselben Eintrag ändern (einer die Bemerkung, einer den Filter), bleiben beide Änderungen erhalten. Das geht über die Vorgabe „Merge pro Eintrag“ hinaus.
2. **Fotos als eigene Datensätze** statt als Listen im Eintrag. Reihenfolge, Kategorie und Löschung sind einzeln zusammenführbar. Bilddaten sind unveränderlich, deshalb erzeugen Markieren und Ersetzen ein neues Foto. Beim Duplizieren einer Veranstaltung teilen sich die Fotos die Bilddaten und belegen keinen doppelten Speicher.
3. **Einträge ohne Fotos** erscheinen als gestrichelte Karte „Ohne Foto“ in der Abteilungsfarbe (bis 1.8.1 grau) (die Vorgabe sah nur Karten je Kategorie mit Fotos vor). Sonst wären reine Text-Einträge unsichtbar.
4. **Rotlicht-Modus**: Alle Abteilungen erscheinen rot. Unterschieden wird über das Tag (Abteilung · Phase) und die Darstellung: Aufbau schraffiert/umrandet, 2. Phase gefüllt. Fotos werden standardmäßig rot getönt (abschaltbar).
5. **Bearbeitungsmodus** ist durch einen orangen Rahmen um den ganzen Bildschirm deutlich erkennbar. Im Ansichtsmodus sind Anlegen-Knöpfe ausgeblendet, das Abhaken in der Checkliste ist aber erlaubt.
6. **Schnell-Erfassung**: Kamera-Knopf → Fotos (Kategorie direkt in der Kamera wählbar) → Kreis eintippen → Speichern.
7. **Zusammenführen gleicher Kreise** gilt für „123+124“ und „124+123“ gleichermaßen. Bei abweichenden Feldern gewinnt der neue Wert, alte Werte werden im Hinweis genannt, Bemerkungen werden verbunden. Doppelte Kreise, die erst beim Abgleich entstehen, werden markiert und lassen sich über „⋯ → zusammenführen“ bereinigen.
8. **PDF**: 1–2 Fotos groß untereinander, 3–4 Fotos im 2×2-Raster, mehr als 4 auf Fortsetzungsseiten. Fotos sind durchnummeriert (ohne Zusatz „Nah/Totale“). Das Inhaltsverzeichnis zeigt Kreis, Kategorie, Gruppe und Filter und fasst bis 100 Einträge auf einer Seite. Dateiname: Veranstaltung_Datum.pdf.
9. **PWA** (seit 1.2.0 aktiv): Manifest und Apple-Touch-Icon sind fest eingebunden. Der Service Worker liefert die App aus dem Cache und lädt neue Fassungen im Hintergrund nach (stale-while-revalidate). `version.json` wird immer frisch vom Server geholt.
10. **Kreis-Feld nutzt `inputmode="tel"`**, weil das die Zahlentastatur mit „+“ liefert. Zusätzlich gibt es eine große „+“-Taste (handschuhtauglich). Leerzeichen und Komma werden automatisch zu „+“.
11. **Demo**: Jedes Gerät legt beim ersten Start seine eigene Demo an. Nach einem Abgleich gibt es sie daher zweimal. Einfach eine löschen, oder in den Einstellungen „Demo beim ersten Start“ ausschalten.

---

## 4. Ausblick (nächste Versionen)

**PWA-Paket: in 1.2.0 umgesetzt.** Manifest, Icons, Service Worker und Update-Hinweis über `version.json` sind enthalten. Wichtig für die Datensicherheit auf dem iPad: die App über „Zum Home-Bildschirm“ installieren.

**Bester Sync-Weg fürs Theater-Netz:** ein kleiner Sync-Server auf einem Raspberry Pi oder NAS im Fritzbox-Netz.
- Der Server nimmt per `POST /api/sync` genau das heutige Paketformat an, speichert es, führt es mit derselben Logik zusammen und gibt die Änderungen der anderen Geräte zurück. Das ist der vorbereitete `ServerAdapter`.
- Damit wird Abgleich zu „App öffnen → automatisch“, ohne QR-Codes und ohne Handarbeit. Es funktioniert iPad ↔ Android gleichermaßen, im Theater ohne Internet.
- Hürde: Kamera und PWA brauchen https. Entweder läuft die App selbst vom Pi über https (eigenes Zertifikat auf jedem Gerät einmal vertrauen), oder die App kommt von GitHub Pages und der Pi spricht https mit einem gültigen Zertifikat (z. B. über eine eigene Domain mit DNS-Challenge). Ein reiner http-Server im LAN wird von einer https-Seite aus blockiert (Mixed Content).
- Optional als weiterer Adapter: **WebDAV** (z. B. auf einer NAS). Er braucht eine CORS-Konfiguration, die die Fritzbox selbst nicht bietet; ein NAS kann das. **Google Drive** würde ich nur noch als optionalen Backup-Adapter anbieten, nicht als Hauptweg.

**Requisite – nächste Schritte:** Zeitbezug „ab Teilbeginn“ als Option (`zeit.bezug` ist vorbereitet); feinere Aufteilung von Schritten/Orten im Abgleich (heute je ein Feld; Züge seit 2.8.3 feldweise – dasselbe Verfahren `Rec.mergeSub` ließe sich auf `rs:`/`ro:`/`rp:` übertragen); Inventar/Bestand des Hauses, falls gewünscht.

**Cue-Fotos – Ideen:** Weißabgleich festhalten (sobald Browser es verlässlich können); Cue-Liste als Vorlage für den nächsten Termin (nur Nummern und Namen).

**Offen aus dem QA-Bericht zu 2.8.2 (bewusst nicht in 2.8.3):** Cue-Fotos, die beim Beenden der App noch in der Warteschlange stehen, gehen verloren (am Computer/Android fragt der Browser nach, iOS nicht – auf dem Gerät prüfen); Kyrillisch, Chinesisch und Emojis im PDF als „?“ (Standardschrift Helvetica/WinAnsi); große Pakete werden ganz in den Speicher gelesen; Live-Erstverbindung gelegentlich erst im zweiten Versuch; waagrechtes Scrollen bei sehr großer Systemschrift (nur nachgebildet). Gelöschte Unterobjekte bleiben als Feld stehen (Grenze jetzt 20 000 Felder).

**Nächste Stufen (vereinbart):** 2.10.0 – Spielstätten-Profile (je Abteilung gepflegt), „Anlegen aus Vorlage“, Ensemble und Checklisten-Vorlage abgleichen. 2.11.0 – gemeinsame Stückstruktur mit Teilen und Pausen für alle Abteilungen, Besetzung im Ton, Funkplan. Die Felder aus 2.9.0 (`dauer`, `zust*`, `rp:`) sind dafür die Grundlage.

**Weitere Ideen:** Text-Inhalte im PDF komprimieren (Flate); QR-Signalisierung zusätzlich über NFC (Android); Mehrfachauswahl, um Einträge zu verschieben; Filter nach „noch nicht aufgebaut“.

---

## Hinweis zum Namen
Intern heißen Speicher und Paketformat weiterhin `lichtdoku`. Dadurch bleiben Backups, Sync-Pakete und Verbindungscodes aus Version 1.0.0 lesbar.

---

## Kamera-Objektive im Browser – was geht

Ob eine Web-App die einzelnen Objektive (Ultraweitwinkel, Normal, Tele) ansteuern kann, entscheidet der Gerätehersteller, nicht die App:
- **iPhone/iPad (Safari):** Die Objektive sind einzeln verfügbar → Auswahl direkt in der Doku-VT-Kamera.
- **Android mit einzeln freigegebenen Kameras (oft Samsung):** ebenfalls direkte Auswahl.
- **Android mit „logischer“ Kamera (z. B. Pixel):** Der Browser sieht nur eine Rückkamera. Nur wenn sie Zoom unter 1× meldet, schaltet Doku VT darüber auf Weitwinkel; sonst ist das Weitwinkel für Web-Apps nicht erreichbar.
- **Auf jedem Gerät:** „Geräte-Kamera“ (Kamera-App des Herstellers) – dort sind alle Objektive verfügbar.
