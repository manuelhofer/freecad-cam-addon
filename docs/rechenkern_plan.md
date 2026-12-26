# Rechenkern: Plan und Übergabe

**Für wen:** für jede KI (Opus, Sonnet, …) und jeden Menschen, der am Rechenkern weiterbaut.
Wer am Kern arbeitet, liest diese Datei ganz, dann `kernel/README.md` (englisch: die
Begründung nach außen) und den Kopf von `kernel/src/wire.rs` (das Protokoll).

**Stand:** 2026-11-29, angelegt von Claude Fable 5.2 auf Manuels Anweisung („plan das mal so
das opus die arbeit weiter machen kann und das so macht wie du das willst“); weitergeführt von
Claude Opus 5.5 bis 0.436.0 (Rechnung 17). **Wo es heute steht: Abschnitt 7, die Nachträge oben.**

---

## 1. Worum es geht – in fünf Sätzen

Python rechnet auf einem Kern. Alle Kerne gab es bisher nur über viele FreeCAD-Prozesse
(`nebenrechner.py`), jeder mit eigener Kopie der Daten – langsam beim Verteilen und teuer im
Speicher. Der Rechenkern `cam-kernel` (Rust, Ordner `kernel/`) ist ein eigenes Programm: ein
Prozess, alle Kerne, die Daten einmal im Speicher. Das Addon ruft ihn über
`camaddon/kern.py` auf; fehlt er oder scheitert er, rechnet das Addon wie bisher in Python.
Manuel, 2026-11-29: „das ist unser neuer weg“.

Was Manuel dazu festgelegt hat (wörtlich, nicht neu verhandeln):

- „wir bauen in rust“ – englische Namen unter `kernel/` sind erlaubt und gewollt.
- „wir brauchen aber auch eine sehr gute dokumentation … und eine begründung warum wir das
  so machen die plausibel ist … das ist wichtig“ und „dokumentieren ist wichtig ! .. auch
  die möglichkeiten aufzeigen und möglichst so bauen das einfache erweiterungen möglich
  sind“.
- „achte darauf das wir es für vieles nutzen können … verschiedene schnittstellen … so vll
  freecad selbst auch damit arbeiten könnte“.
- „muss das jeder für sich bauen .. dann wäre es quatsch“ – das fertige Programm liegt bei.
- Mac muss nicht unterstützt werden.
- „es ist mir egal was die vom cam team geplant haben … wir machen unsere sachen wenn sie am
  ende dazu passen ok wenn nicht dann halt nicht“ – Überschneidung mit FreeCADs eigenen
  Plänen ist kein Grund zu zögern. Nach außen (Forum, Discord, fremde Issues) trotzdem nichts
  ohne Manuels ausdrückliches Ja.

---

## 2. Was es gibt

| Teil | Wo | Was |
|---|---|---|
| Bibliothek | `kernel/src/lib.rs` | `cam_kernel`: die Rechnungen, ohne Ein-/Ausgabe |
| Quaderbaum | `kernel/src/box_tree.rs` | ein Baum aus Quadern über den Stücken eines Netzes, höchste Schranke zuerst – der Index hinter Rechnung 4/12 und 5/14 (seit 2026-12-23) |
| Fräserprofil | `kernel/src/profile.rs` | die Stirn als Stücke (eben, gerade, Bogen, hohl) – wie `fraeserform.Form` |
| Rechnung 1 | `kernel/src/dropcutter.rs` | Hüllfläche über einem Dreiecksnetz, je Zeile parallel |
| Rechnung 2 | `kernel/src/stock.rs` | Restmaterial als Höhenfeld, Abtrag längs gerader Wege |
| Rechnung 3 | `kernel/src/raster.rs` | Höhen des Netzes im Raster (Oberseite des Teils je Zelle) |
| Rechnung 4 | `kernel/src/poses.rs` | Hüllfläche für freie Stellungen rund um die Rundachse (4-Achs) |
| Rechnung 5 | `kernel/src/capsules.rs` | Abstand von Kapseln und Zylindern (Halter, Schaft) zum Netz |
| Rechnung 6 | `kernel/src/section.rs` | Schnitt eines Netzes mit Ebenen (Strecken je Ebene) |
| Rechnung 7 | `kernel/src/voxelbar.rs` | Voxelstange: Abtrag der 4-Achs-Sätze der Reihe nach (Rest nach dem Schruppen) |
| Rechnung 8 | `kernel/src/stock.rs`, `cut_measured` | Abtrag Stück für Stück mit Volumen je Stück (Lastmessung des Räumens) |
| Rechnung 9, 10 | `kernel/src/service.rs` | Dauerläufer (`cam-kernel --serve`): Höhenfeld ablegen, daran Satz für Satz abtragen (Freiwege) |
| Rechnung 11, 12 | `kernel/src/service.rs`, `poses.rs` | Dauerläufer: Netz ablegen, Stellungen daran (4-Achs-Hüllflächen) |
| Rechnung 13, 14 | `kernel/src/service.rs`, `capsules.rs` | Dauerläufer: Netz ablegen, Kapselabstände daran (Kollision Werkzeug/Halter, 3+2) |
| Rechnung 15 | `kernel/src/coverage.rs` | Deckung der Flächenzellen durch die Kapseln einer Kugelbahn (Simultan-Vergleich) |
| Rechnung 16 | `kernel/src/sweep.rs` | genauer Abtrag einer Kugel/Schaftstirn längs Strecken im Höhenfeld (Simultan-Vergleich) |
| Rechnung 17 | `kernel/src/contour.rs` | Höhenlinien eines Rasterfelds (Räumen, Ringgrenze, 3D-Schruppen) – über den Dauerläufer, etwa doppelt so schnell |
| Rechnung 18 | `kernel/src/harmonic.rs` | Harmonisches Feld auf einem Raster (rot-schwarz, dieselbe Reihenfolge wie Python – bitgleich) – `raeumen_bahn._harmonisch` |
| Rechnung 19 | `kernel/src/distance.rs` | Abstand längs der Oberfläche im Raster (16 Richtungen) – `schlichten3d_bahn._abstandsfeld` |
| Rechnung 20 | `kernel/src/geodesic.rs` | Abstand in der Ebene um Hindernisse herum – `raeumen_bahn._geodaetisch` |
| Rechnung 21 | `kernel/src/tilted_stock.rs` | Abtrag mit schräg stehendem Werkzeug (Zylinder, Kugel) im Höhenfeld – `schraeg_abtrag._abtragen` |
| Rechnung 22 | `kernel/src/arcfit.rs` | Geraden und Bögen durch eine Punktfolge – `bogenfit.stuecke` (gleiche Stücke; Bogenmitte bis etwa 1e-7 mm neben Python) |
| Rechnung 23 | `kernel/src/height_mesh.rs` | Geschlossenes Dreiecksnetz aus einem Höhenfeld – `fertigteil.netz_aus_hoehen` |
| Rechnung 24 | `kernel/src/bar_stock.rs` | Rest an der Stange (Raster längs × Winkel), Abtrag längs 4-Achs-Wegen – `restmaterial.Stange.fahre_stuecke` |
| Rechnung 25 | `kernel/src/load_window.rs` | Last einer Bahn im gleitenden Fenster (größte Last, längste Strecke darüber, Stellen, Last je Satz) – `raeumen_bahn._last_auswerten`; Bit für Bit wie Python |
| Rechnung 26 | `kernel/src/stencil.rs` | Gesetzte Zellen einer Maske unter einem Stempel, viele Stellen in einer Frage – `raeumen_bahn._Feld.ungeschnitten` (was steht unter der Stirn noch); ganze Zahlen, Bit für Bit wie Python |
| Rechnung 27 | `kernel/src/envelope.rs` | Je Knoten das Kleinste von „Wert auf der Linie + Quadrat des Abstands zur Linie“ – die zweite Achse eines Abstandsfelds (`ringgrenze._quer`, `raeumen_bahn._Feld.abstand_zu`); dieselben Summen wie numpy, Bit für Bit das gleiche Kleinste |
| Rechnung 28 | `kernel/src/simplify.rs` | Welche Punkte eines Linienzugs beim Vereinfachen bleiben (Douglas–Peucker), in der Ebene und im Raum – `raeumen_bahn._vereinfacht`, `schlichten3d_bahn._vereinfacht`, `_vereinfacht3d`; dieselben Punkte wie Python: im Raum Schritt für Schritt wie numpy, in der Ebene nur, wo die Entscheidung nicht an der letzten Stelle von `math.hypot` hängt – sonst „unentschieden“, und Python rechnet |
| Rechnung 33 | `kernel/src/adaptive.rs`, `kernel/src/adaptive/` | Räumbahnen mit gleichbleibendem Eingriff: FreeCADs Adaptiv-Kern (`Adaptive2d`, libarea) nach Rust übertragen – dieselbe Rechnung, aber dieselbe Eingabe gibt jedes Mal dieselbe Bahn (die Zeitgrenze der Verbindungssuche ist durch gezählte Arbeit ersetzt), getrennte Gebiete rechnen nebeneinander. Polygonrechnung: `clipper2-rs` (reines Rust). Brücke `kern.adaptiv`; in `raeumen_bahn.adaptiv_kern` noch nicht eingehängt. Zahlen und Abweichungen: `kernel/README.md`, „Adaptive clearing“ |
| Rechnung 34 | `kernel/src/stencil.rs`, `set` | Den Stempel der Stirn an vielen Stellen in eine Maske setzen – `raeumen_bahn._Feld.merke` (ab `KERN_AB_MERKSTELLEN` = 40 Stellen, höchstens `KERN_MERKE_ZELLEN_JE_STELLE` Zellen Ausschnitt je Stelle); nur Wahrheitswerte, Zelle für Zelle gleich |
| Rechnung 35 | `kernel/src/stock.rs`, `cut_probed` | Abtrag der Reihe nach, in Gruppen gemessen (Summe der gesenkten Höhen, höchstes Material davor, tiefster Grund danach) – `pruefstand.messen` fährt und misst alle Sätze in einer Frage (ab `pruefstand.KERN_AB_STUECKE` = 32 Stücken) |
| Rechnung 36 | `kernel/src/bar_rest.rs`, `rest` | Was eine Schruppbahn rund um die Stange stehen lässt, je Strahl der kleinste Radius – `vierachs_schlichten.rest_nach` (immer, wenn der Kern sie kennt; Brücke `kern.stangenrest`) |
| Rechnung 37 | `kernel/src/cross_chain.rs` | Welche Punkte einer Spirale mit der Querachse bleiben – `vierachs_bahn._zusammen_quer` (Brücke `kern.quer_kette`); dieselben Punkte wie Python |
| Rechnung 38 | `kernel/src/bar_rest.rs`, `lowest` | Wie tief die Spitze über diesem Rest höchstens darf – `vierachs_bahn._tiefste` (Brücke `kern.tiefste`) |
| Rechnung 39 | `kernel/src/spare_passes.rs` | Welche Stücke einer Kugelbahn wegfallen können, weil andere Stücke dieselbe Fläche ohnehin fertig machen – `schlichten3d_bahn._ohne_entbehrliches` (Brücke `kern.entbehrlich`); ohne sie bleibt die Bahn, wie sie ist (in Python dauerte es Minuten) |
| Rechnung 40 | `kernel/src/free_moves.rs` | Freie Sehnen über ganze Strecken von Sätzen am abgelegten Höhenfeld: je Satz erst urteilen, dann abtragen – `freiwege._abfahren` über `_strecke_im_kern` (Brücke `kern.freie_wege`); hängt eine Antwort an der letzten Stelle von `hypot`, hört der Kern vor dem Satz auf, und Python beurteilt ihn. Ein älterer Kern: Rechnung 9/10, Satz für Satz |
| Rechnung 41 | `kernel/src/capsules.rs`, `cylinder_triangle` | Abstand flacher Zylinder zum abgelegten Netz selbst, wo Rechnung 14 nur eine Schranke gibt – `netzabstand.Netz.kapseln` mit `strecken` und `Netz.kapseln_weit` (beide nur in `kollision._netzschranke`); ein älterer Kern gibt die Schranke |
| Rechnung 42 | `kernel/src/surface_points.rs` | Punkte und Normalen einer B-Spline-Fläche an vielen Parametern auf einmal – `schlichten3d_bahn._FlussFlaeche` (Brücke `kern.flaechenpunkte`); auf 1e-13 mm wie OpenCascade; wo es keine Normale gibt oder sie genau an der Grenze „schaut nach oben“ liegt, entscheidet OpenCascade. Ohne sie: `valueAt`/`normalAt` Stelle für Stelle |
| Einhängung Adaptiv | `camaddon/raeumen_bahn.py`, `adaptiv_kern` → `_adaptiv_im_rechenkern` | immer, wenn der Kern Rechnung 33 kennt; sonst FreeCADs Kern (`_adaptiv_in_freecad`); `CAMADDON_ADAPTIV=freecad` erzwingt ihn (P-2026-12-19-03) |
| Protokoll | `kernel/src/wire.rs` | Anfrage/Antwort binär über stdin/stdout; Tabelle `OPERATIONS` |
| Programm | `kernel/src/main.rs` | `cam-kernel`; `--version`, `--operations` |
| C-Schnittstelle | `kernel/src/ffi.rs`, `kernel/include/cam_kernel.h` | für C, C++ (FreeCAD), Python/ctypes |
| Brücke | `camaddon/kern.py` | je Rechnung eine Funktion: `huellflaeche`, `abtragen`, `abtragen_gemessen`, `netzhoehen`, `huellflaeche_stellungen`, `kapsel_abstaende`, `kapsel_abstaende_abgelegt`, `schnitte`, `voxelstange`, `feld_ablegen`, `feld_abtragen`, `kapsel_deckung`, `strecken_abtragen`, `hoehenlinien`; dazu `an()`, `pfad()`, `bereit()`, der Dauerläufer (`_Dauerlaeufer`, `_dauerlaeufer()`); alles gibt None bei Fehlschlag; ab Rechnung 18: `harmonisch`, `abstandsfeld`, `geodaetisch`, `abtragen_schraeg`, `boegen_fassen`, `netz_aus_hoehen`, `stange_abtragen`, `lastfenster` (Rechnung 25), `stempel_zaehlen` (26), `linien_kleinstes` (27), `punkte_vereinfachen` (28), `adaptiv` (33) – sie fragen vorher mit `_dauer_fuer`, ob das Programm die Rechnung kennt (ein älteres beiliegendes Programm kostet dann nichts) |
| Einhängung 1 | `camaddon/hoehenfeld.py`, `_je_zeile` | ab `KERN_AB_STELLEN` Stellen oder `KERN_AB_ARBEIT` Stellen × Dreiecken |
| Einhängung 2 | `camaddon/restmaterial.py`, `Quader._im_kern_fahren` | ab `Quader._kern_ab()`: ein Teilschritt je 300 Zellen, mindestens 64, höchstens `KERN_AB_TEILSCHRITTE` |
| Einhängung 3 | `camaddon/hoehenfeld.py`, `hoehen` | ab `KERN_AB_DREIECKE` und `KERN_AB_ZELLEN` |
| Einhängung 4 | `camaddon/vierachs_huelle.py`, `je_stellung` | ab `KERN_AB_STELLUNGEN` Stellungen oder `KERN_AB_ARBEIT` Stellungen × Dreiecken; die Raster (`_raster_im_kern`) ab `KERN_AB_ARBEIT_RASTER` |
| Einhängung 5 | `camaddon/flanke_bahn.py`, `_stoesst_an_im_kern` (Rechnung 13/14: Netz einmal, Kapseln in Blöcken zu `KAPSELN_JE_FRAGE`); `vierachs_halter._verteilt` verteilt dann nicht | immer, wenn `kern.bereit()` |
| Weitere Einhängungen | `vierachs_huelle._raster_im_kern` (Schaft, je Winkel, je Versatz), `ringgrenze.Nachrechner.hoehe`, `rundgewinde.schnitte_im_kern`, `voxelstange._fahre_im_kern`, `raeumen_bahn._last_volumen_im_kern`, `freiwege._feld_im_kern`/`_im_kern_abtragen`, `netzabstand.Netz._kapseln_im_kern` (damit `kollision.py`, `hinterschnitt_bahn.py`), `simultan_abtrag._deckung_im_kern`/`_volumina_im_kern`, `raeumen_bahn._hoehenlinien` | je mit eigener Schwelle (`KERN_AB_…`) in der Datei; seit P-2026-12-11-02: `raeumen_bahn._harmonisch`/`_geodaetisch` (ab `KERN_AB_KNOTEN`), `schlichten3d_bahn._abstandsfeld` (ab `KERN_AB_ZELLEN`), `schraeg_abtrag._abtragen`, `bogenfit.stuecke` (ab `KERN_AB_PUNKTE`), `fertigteil.netz_aus_hoehen`, `restmaterial.Stange.fahre_stuecke` (ab `KERN_AB_TEILSCHRITTE_STANGE`), `simultan_restbild` (Rechnung 16, ab `KERN_AB_STRECKEN`), `netzabstand.Netz.abstand` (Rechnung 13/14); seit P-2026-12-12-01: `raeumen_bahn._last_auswerten` (Rechnung 25, ab `KERN_AB_LASTSTUECKE`), und `ringgrenze.Nachrechner.hoehe` fragt den Kern schon ab `ringgrenze.KERN_AB_ARBEIT` (20 000 statt 500 000; seit P-2026-12-12-04: jede Frage); seit P-2026-12-12-04: `schlichten3d_bahn._Genau._rechnen`/`_ganz` (Rechnung 11/12, ab `KERN_AB_STELLEN_GENAU`); seit P-2026-12-12-09: `ringgrenze._quer` (Rechnung 27, ab `ringgrenze.KERN_AB_SUMMEN`) und `raeumen_bahn._Feld.abstand_zu` (ab `KERN_AB_ABSTAND_SUMMEN`), und `ringgrenze.Nachrechner._im_kern` merkt je Teilnetz Punkte, Dreiecke und Fingerabdruck (`kern.netz_fuer_stellungen`); seit P-2026-12-12-13: `raeumen_bahn._vereinfacht` (Rechnung 28, ab `KERN_AB_ECKEN` = 32 Punkten), `schlichten3d_bahn._vereinfacht` (ab `KERN_AB_ECKEN` = 16) und `_vereinfacht3d` (ab `KERN_AB_ECKEN_RAUM` = 8) |
| Fertige Programme | `camaddon/bin/<system>-<maschine>/` | aus dem GitHub-Lauf, Herkunft in `camaddon/bin/README.md` |
| Bau | `.github/workflows/kernel.yml` | Linux (musl, statisch) und Windows, mit `cargo test` |
| Ausliefern | `scripts/kern_ausliefern.sh` | Programme aus dem GitHub-Lauf ins Addon legen (Abschnitt 5) |
| Prüfung | `tests/test_kern.py` | Kern gegen Python und gegen eine genaue Gegenprobe |

Abschalten: Parameter „Rechenkern“ (Bool, vorbelegt an) oder Umgebung `CAMADDON_KERN=aus`.
Zum Entwickeln einen anderen Kern nehmen: `CAMADDON_KERN=<Pfad zum Programm>`.

Gemessen (Geist, 68 242 Dreiecke, 647 592 Stellen): Schaft Ø 12 0,11 s statt 5,43 s mit 24
Nebenrechnern, Torus 0,29 statt 7,46 s, Kugel 0,27 statt 0,46 s; Speicher 0,10 GB statt 1,8 GB.

---

## 3. Die Grundsätze – so soll weitergebaut werden

1. **Der Kern ist ein Beschleuniger, keine Voraussetzung.** Jede Funktion in `kern.py` gibt
   bei jedem Problem `None` zurück, und der Aufrufer rechnet dann in Python. Der Python-Weg
   wird nie gelöscht. Ein alter beiliegender Kern, der eine neue Rechnung nicht kennt,
   antwortet mit einem Fehler → `None` → Python: Das ist gewollt und bleibt so.
2. **Gleiches Ergebnis wie Python, oder nachweislich genauer.** Eine Rechnung zieht erst um,
   wenn `tests/test_kern.py` sie gegen den Python-Weg vergleicht. Wo beide abweichen, wird
   mit einer unabhängigen Gegenprobe (stur und dicht abgetastet, ohne die zu prüfende
   Abkürzung) entschieden, wer recht hat – nie geraten. Liegt der Kern auf der unsicheren
   Seite (tiefer im Teil, mehr Material weg), ist der Kern falsch.
3. **Ein Gleichstand ist ein Treffer.** Steht die Achse genau einen Radius neben einer Wand,
   gilt die Wand als berührt (der Fräser ruht auf ihrer Oberkante). Die Bahnen des Addons
   verlassen sich darauf. Mit der strengeren Lesart tauchte die Kugel 12,5 µm ins Teil
   (test_schlichten3d, „Runde am Kamm“).
4. **Erst die Bibliothek, dann die Zugänge.** Eine Rechnung wird als Modul ohne Ein-/Ausgabe
   geschrieben und ist dann auf drei Wegen da: Rust, C-Schnittstelle, Programm. Nie Logik in
   `main.rs`, `wire.rs` oder `ffi.rs`.
5. **Das Protokoll wächst nur.** Nummern und Aufbau bestehender Rechnungen ändern sich nie.
   Ein neuer Bedarf bekommt eine neue Nummer. Alte Addons laufen mit neuen Kernen, neue
   Addons mit alten Kernen (über den Rückfall).
6. **Parallel ohne Sperren.** Arbeit so teilen, dass jeder Faden in seinen eigenen Teil
   schreibt (Zeilen, Bänder des Rasters) und alle dieselben Eingaben nur lesen. Kein `Mutex`
   um Rechendaten, kein `unsafe` außerhalb von `ffi.rs`.
7. **Nichts mit OpenCascade.** Körper schneiden, Flächen erkennen, Vernetzen bleibt bei
   FreeCAD. In den Kern gehören Netze, Punkte, Bahnen, Raster.
8. **Unter `kernel/` englisch, sonst deutsch.** Namen, Kommentare, `kernel/README.md`
   englisch (damit FreeCAD-Leute es lesen können); `camaddon/kern.py`, Prüfungen, Verlauf
   deutsch. Kommentare im Kern erklären das Warum und den Algorithmus in Worten – so, dass
   jemand ihn nach C++ übertragen kann, ohne Rust zu lesen.
9. **Niemand baut selbst.** Ausgeliefert werden nur Programme aus dem öffentlichen
   GitHub-Lauf, nie von einem Entwicklerrechner (Abschnitt 5).
10. **Klein anfangen, messen, dann einhängen.** Je Rechnung: Zeit und Speicher gegen den
    heutigen Weg an Manuels Teilen messen (Testteil 3-Achs, Geist) und die Zahlen in
    `kernel/README.md` und in den Verlaufseintrag schreiben.

---

## 4. Eine neue Rechnung in den Kern bringen – Schritt für Schritt

Vorlage sind die beiden vorhandenen Rechnungen. Reihenfolge einhalten.

1. **Den Python-Weg genau lesen**, den die Rechnung ersetzt: Raster, Rundung, Randfälle,
   Schwellen („≤“ oder „<“), was „kein Treffer“ heißt. Erst verstehen, dann schreiben.
   Der Abtrag z. B. drückt den Fräser in denselben Teilschritten in dieselben Zellen wie
   `Quader.schnitte` – deshalb stimmen beide auf 10⁻⁹ mm überein.
2. **Modul in der Bibliothek** (`kernel/src/<name>.rs`): öffentliche Struktur für die
   Aufgabe, eine Funktion, die sie rechnet. Kopfkommentar: die Frage in einem Satz, der
   Algorithmus in Worten, warum er parallel sicher ist. Eigenprüfungen (`#[cfg(test)]`) an
   Fällen, die man im Kopf nachrechnen kann.
3. **Anmelden in `wire.rs`:** nächste freie Nummer in `OPERATIONS`, Aufbau des Körpers im
   Kopfkommentar beschreiben, Variante in `Request`, Funktion `parse_…`. Eingaben prüfen
   (Längen, Indizes, endliche Zahlen) – eine kaputte Anfrage gibt eine Fehlermeldung, nie
   einen Absturz.
4. **Beantworten in `main.rs`:** ein `match`-Arm.
5. **C-Schnittstelle:** Funktion in `ffi.rs` (nur C-Typen, Speicher gehört dem Aufrufer,
   Statuscode, `catch_unwind`), Erklärung in `include/cam_kernel.h`.
6. **Brücke `camaddon/kern.py`:** eine kleine Funktion, die die Daten packt und `_rufen`
   aufruft. Nichts anderes.
7. **Vergleich in `tests/test_kern.py`:** Kern gegen Python an einem Körper/Weg mit allen
   Randfällen, für jede Fräserform; dazu Rückfall und kaputte Eingabe.
8. **Einhängen** an genau einer Stelle im Python-Weg, hinter `kern.an()` und einer Schwelle
   (kleine Aufgaben bleiben in Python: der Programmstart kostet rund 10 ms). Der Kern rechnet
   auch in einem Nebenrechner – viele Fenster (4-Achs-Assistent) rechnen ihre ganze Vorschau
   als einen Auftrag dort. Bis 0.420.0 war er dort aus; dann ging die Arbeit von dort wieder an
   alle 24 Nebenrechner, und der Kern kam im 4-Achs-Assistenten nie zum Zug.
9. **Prüfen:** `test_kern` und die Prüfdateien der Aufrufer (Abschnitt 6), ein Szenario an
   einem Teil, das die Rechnung wirklich braucht – einmal mit, einmal mit
   `CAMADDON_KERN=aus`; die Bahnen müssen gleich sein.
10. **Dokumentieren:** `kernel/README.md` (Tabelle der Rechnungen, Messwerte), diese Datei
    (Abschnitt 2 und 7), Verlaufseintrag.
11. **Ausliefern** nach Abschnitt 5.

---

## 5. Ausliefern: vom Quelltext zum beiliegenden Programm

1. Änderung unter `kernel/` einchecken und pushen. Solange der neue Kern noch nicht
   beiliegt, fällt das Addon für die neue Rechnung auf Python zurück – das ist in Ordnung.
2. Der Lauf `kernel` bei GitHub startet von selbst (rund drei Minuten). Einmal nachsehen:
   `gh run list -R manuelhofer/freecad-cam-addon --workflow kernel.yml --limit 1`.
3. **`sh scripts/kern_ausliefern.sh`** – holt die Programme des letzten Laufs, prüft, dass er
   grün ist und zum Quelltext im Baum gehört, legt sie nach `camaddon/bin/…`, trägt Lauf,
   Commit und Prüfsummen in `camaddon/bin/README.md` ein und fragt beide Programme nach
   ihren Rechnungen (Windows unter `wine`).
4. `tests/test_kern.py` **ohne** `CAMADDON_KERN` laufen lassen (also mit dem beiliegenden
   Kern) – grün.
5. Version in `package.xml` heben, Verlaufseintrag, einchecken, pushen.

Lokal bauen (nur zum Entwickeln): Rust liegt in `~/.cargo` (rustup, nicht im PATH der Shell)
– `~/.cargo/bin/cargo build --release --bin cam-kernel --target x86_64-unknown-linux-musl`
im Ordner `kernel/`, dann `CAMADDON_KERN=$PWD/target/x86_64-unknown-linux-musl/release/cam-kernel`.

---

## 6. Prüfen – was, womit, und was nie

- Immer: `tests/test_kern.py`, `cargo test --release` im Ordner `kernel/`.
- Hüllfläche geändert: `test_schlichten3d`, `test_schruppen3d`, `test_raeumen`,
  `test_planfraesen`, `test_kontur`, `test_testteil`, `test_goldene_bahnen`.
- Abtrag geändert: `test_materialstand`, `test_restmaterial`, `test_freiwege`,
  `test_pruefstand`, `test_raeumen`, `test_kontur`, `test_testteil`, `test_goldene_bahnen`.
- Läufe nur über die Helfer (`pruefe_ich.sh`, `szenario_w.sh`), höchstens zwei zugleich.
  Sie gehen durch die Wache (`~/freecad_cam/wip/pruefhelfer/wache.sh`).
- **Nie** ein eigenes Python-Skript mit `multiprocessing`/`Pool` oder vielen Prozessen, die
  jeweils alle Daten laden. Genau so ein Skript eines Agenten (zwölf Prozesse, 25 GB) hat am
  28.11.2026 viermal die ganze Sitzung beendet. Braucht eine Prüfung Rechenleistung, ist
  das ein Zeichen, dass sie in den Kern gehört – oder in einen Prozess mit numpy.
- Eine Prüfdatei, die `CAMADDON_KERN` umsetzt, stellt den alten Wert wieder her
  (`KERN_VORHER` in `test_kern.py`) – sonst prüft der Rest still den beiliegenden Kern.

---

## 7. Was als Nächstes in den Kern soll

**Nachtrag 2026-12-26: Rechnung 40, 41 und 42 neu – nur im Quelltext.** Sie wirken erst mit dem nächsten
Kern-Bau; mit dem beiliegenden Kern rechnet das Addon wie bisher. Gemessen in einem Prozess, ohne Profil.
- **Auf der Maschine prüfen (Rechnung 41, `NETZ_WEIT`)**: Neben einer Schräge gab die Netzschranke des
  flachen Fräsers bis zu 0, wo er 0,9 mm weg war; dann rechnete OpenCascade. Dazu suchte sie nur 2 mm
  über den Warnabstand hinaus, und für einen längeren Schritt rechnete wieder OpenCascade. Jetzt gibt der
  Kern den Abstand und sucht bis 50 mm. Freiform 160 × 110, 3D-Schruppen Ø 12, 27 665 Stationen: vorher
  in 70 s 2,5 % der Bahn (hochgerechnet 47 min), jetzt die ganze in 23 s. Die weite Suche wirkt schon mit
  dem beiliegenden Kern (16 % in 70 s). Acht Stücke der Bahn, bis 12 mm tiefer gelegt: dieselben Befunde.
  Nebenbei: Ein Paar, das sich berührt, ist fertig, auch wenn OpenCascade 6e-14 statt 0 sagt
  (`NICHT_SCHLIMMER`) – vorher rechnete es danach manchmal jede Stelle genau (22 statt 2 s).
  **Falle:** Stirn genau gegenüber einer Fläche sagte die Rechnung anfangs manchmal zu viel (Halter R 200 bis
  12 mm). Der Anteil der Suchrichtung quer zur Achse war dort nur Rundungsrest, auf den Radius gestreckt lag
  der Punkt neben der Stirnfläche. Er wird jetzt ein zweites Mal rechtwinklig zur Achse gemacht. Wer hier
  etwas ändert: `the_sharp_distance_opposite_the_end` und `test_kern` prüfen genau diese Lage.
- **Achtung beim Vergleichen**: Ein mit glibc gebauter Kern gibt beim 3D-Schruppen an einzelnen Stellen
  eine andere von gleich guten Anfahrseiten als der ausgelieferte (musl) – auch ohne jede Änderung im
  Quelltext. Bahnen alt gegen neu nur mit einem musl-Bau vergleichen; damit waren sie auf das Bit gleich.
- **Freie Wege (Rechnung 40)**: Schlichtbahn mit 50 000 Sätzen 3,96 → 0,46 s, Räumbahn mit 11 500 Sätzen
  1,76 → 0,19 s, Bahn und Feld auf das Bit gleich. Mit diesem Kern laufen dafür keine Nebenrechner mehr
  (mit ihnen waren es 2,3 und 0,8 s).
  **Falle:** Liegt eine Wand genau an der Grenze neben der Bahn (R + RAND) auf einer Schräge 3 : 4, hört der
  Kern fast bei jedem Satz auf. Mit immer 2000 Sätzen je Frage wurde die Bahn dabei tausende Male neu
  verpackt: 40 Durchgänge, 5602 Sätze, 31 s (der beiliegende Kern 0,6 s). Jetzt schrumpft die Frage nach
  einem Abbruch und wächst bei Erfolg wieder: 0,9 s, Bahn und Antworten gleich, Platte 300 × 200 gleich schnell.
- **3D-Schlichten entlang der Flächen (Rechnung 42)**: entlang der Fläche 12,6 → 3,3 s, automatische Wahl
  14,4 → 5,0 s, Restschlichten 16,3 → 3,1 s; dieselben Punkte auf 4e-12 mm, ausgegeben dieselben Zahlen.
- **Ohne Rust, nur geschickter in Python**: `raeumen_bahn._Naehe` (nahe an einer Überlaststelle? Kacheln
  statt jeder Punkt gegen jede Stelle) und `kontur_bahn._Strecken` (Abstand zu den Wänden: erst das nächste
  Stück, dann nur, was näher liegen kann). Beide auf das Bit gleich, sie wirken sofort. Platte 300 × 200
  mit beiliegendem Kern: Räumen 52 → 27 s (Spitze 1185 → 695 MB), Kontur-Restmaterial 9,2 → 6,5 s; mit
  dem neuen Kern 23 und 5,9 s, das Schnellfahren im Freien danach 11,4 → 1,4 s.
- **Was noch lohnt** (Messung 2026-12-26, je Stelle die heutigen Kosten): `flanke_bahn._schneidet` mit
  Rechnung 32 vorentscheiden (etwa 3 s je Planung), `schraege_bohrung_bahn._weitester`,
  `wegkippen.stoesst`, `raum_material.strahlen_stueck`, `vierachs_bahn._clear_of_rest` (1,5–2,5 s),
  `kontur_bahn._abstand_ohne_enden`; in der Kollision `_stelle` als Sammelfrage.

**Nachtrag 2026-12-26: Rechnung 39 neu – nur im Quelltext.** Der beiliegende Kern (`camaddon/bin`) kennt
sie noch nicht: Der Haken „Doppelte Wege auslassen“ erscheint erst mit dem nächsten Kern-Bau.
Zu große Anfragen lehnt sie ganz ab, und die Bahn bleibt, wie sie ist: mehr als 20 Mio. Proben, Stationen
oder Spalten, oder zu viele Paare davon. Vorher belegte ein Eilgang nach X = Y = 20 000 mm 18 GB, und schon ab
etwa 900 mm fielen die Proben neben dem Teil still weg. **Nie mit weniger Proben weiterrechnen:** Eine Probe
schützt die Bahn; fehlt sie, fällt ein nötiges Stück weg. Größter gemessener Fall (Platte 700 × 700): 1,8 GB.

**Nachtrag 2026-12-23: vorhandene Rechnungen schneller und sparsamer, Rechnung 36–38 neu** (Manuel:
„eigenen Rechenkern so weit wie möglich optimieren“; Speicher sparen). Gemessen an Mitschnitten echter
Anfragen (jede Antwort alt gegen neu verglichen) und an erfundenen Eingaben.
- **Rechnung 4/12 (Hüllfläche je Stellung) über einen Quaderbaum** (`box_tree.rs`) statt 60 Sektorgitter. Der
  Baum liegt einmal beim Netz und gilt für jede Richtung und jeden Fräser. Geist im 4-Achs-Assistenten, 234
  Anfragen: Rechenzeit 300 → 23 s, Wanduhr 15 → 1,5 s, Speicherspitze des Kerns 474 → 45 MB, alle Antworten
  bitgleich; test_schruppen3d (37 887 kleine Anfragen) Rechenzeit 193 → 83 s. An erfundenen Netzen
  höchstens 1,4e-14 mm Unterschied, nie „trifft / trifft nicht“ vertauscht. Die Stellungen gehen in festen
  Blöcken an die Fäden: gleiche Bits bei jeder Fadenzahl (im ersten Versuch hing die letzte Stelle davon ab,
  wie die Arbeit verteilt wurde – 28 von 433 Anfragen). Auf kleinen Netzen kostet der Baum etwas mehr
  Speicher als die Gitter (72 000 erfundene Dreiecke: 34 statt 18 MB).
- **Rechnung 36, 37, 38 (4-Achs rund um die Stange)**: Rest nach dem Schruppen, Zusammenfassen der Kette
  mit Y, tiefste Spitze. Sie liefen in Python auf den Nebenrechnern. Schlichten nach dem Schruppen an vier
  4-Achs-Teilen (zwölf Bahnen Kugel Ø 6: rund, mit Y, längs): zusammen 50,7 → 17,0 s Wanduhr, jede Bahn
  Satz für Satz gleich. An erfundenen Bahnen höchstens 6,5e-13 mm neben Python, Ketten Punkt für Punkt
  gleich. Der Prototyp hielt je Faden ein eigenes Raster; jetzt teilen sich die Fäden eines, in Bändern.
  Liegt ein Kern ohne diese Rechnungen bei, rechnet Python wie bisher.
- **Rechnung 5/14 (Halter gegen Teil) mit demselben Baum** statt eines 3D-Gitters: am Geist 14 Anfragen mit
  1,7 Mio. Körpern, Rechenzeit 53 → 0,9 s, Wanduhr 4,3 → 0,2 s, jede Entscheidung gleich. Die Halterprüfung
  legt das Netz einmal ab und schickt die Kapseln in Blöcken: Speicherspitze des Kerns 177 → 21 MB – das
  wirkt schon mit dem beiliegenden Kern.
- **Rechnung 7 (Voxelstange) auf allen Kernen**: jeder Faden fährt alle Sätze auf seinen eigenen Scheiben,
  gezählt wird in eine gemeinsame Liste. Geist, fünf Anfragen: 1,08 → 0,15 s Wanduhr, Spitze gleich (11 MB),
  Stange und Zahlen gleich. Dazu die Obergrenze für die Teilschritte: Ein Satz ohne Ende hielt den Kern fest.
- **Rechnung 17, 3 und 27 (Höhenlinien, Netzhöhen, zweite Achse des Abstandsfelds)**: Antworten Byte für
  Byte gleich, Rechenzeit an den Anfragen von test_schruppen3d 5,8 → 3,4 s, 7,3 → 0,4 s und 60 → 29 s.
  Höhenlinien überspringen acht gleiche Zellen auf einmal, und eine Tabelle in einem Stück ersetzt die
  Streutabelle mit einer Liste je Kante. Netzhöhen wecken nur so viele Fäden, wie die Arbeit trägt.
  Rechnung 27 beginnt mit der Linie, die am Knoten davor gewann, und nimmt die Linien in Achterblöcken.
- **Nicht gebaut**: das Dreiecksnetz der Hüllfläche über den Baum (Rechnung 1: eine Gegenprobe hat den
  gemeldeten Gewinn widerlegt) und eine andere Speicherverwaltung im Kern (schneller, braucht aber mehr
  Speicher).

**Nachtrag 2026-12-19: Rechnung 34 und 35 (Manuel: „schau, dass alles mit dem neuen Kern in Rust
verarbeitet wird, was geht“).** Die zwei Posten, die unten noch als „nicht gebaut“ stehen:
- **Rechnung 34 – `_Feld.merke`:** Gegenstück zu Rechnung 26, der Ausschnitt von `frei` um die Stellen
  geht hin und kommt gesetzt zurück (kein abgelegtes Feld, aus demselben Grund wie dort). Nur
  Wahrheitswerte: Zelle für Zelle gleich (`test_kern`: 25 Fälle, mit Kern gegen die Schleife). Gemessen
  über alle Rufe von test_raeumen in einem Prozess (8619 Rufe, 1,1 Mio. Stellen, 4275 Rufe ab der
  Schwelle): 2,25 → 0,74 s.
- **Rechnung 35 – `pruefstand.messen`:** alle Sätze aller Läufe in einer Frage, je Gruppe (Satz, bei
  Bögen je Sehne) die Summe der gesenkten Höhen und die Tiefe des Schnitts; die Auswertung (Fenster,
  Schwellen, Zähler) bleibt in Python und liest nur noch Zahlen. Die Bahnen davor (`vorher`) fahren in
  einem Zug statt Satz für Satz (das Minimum je Zelle hängt nicht an der Reihenfolge). Schaftfräser:
  Höhen und Tiefe Bit für Bit gleich, die Summen bis auf ihre Rundung (der Kern addiert zeilenweise,
  numpy paarweise – relativ 1e-13, geprüft auf 1e-9); geformte Fräser wie bei Rechnung 2 (Python liest
  die Stirn aus einer Tabelle: Kugel/Torus 1e-4 mm, Fase am Knick 5e-4 mm). test_pruefstand als ganze
  Prüfung 23 → 12 s; jede Zeile, die sie ausgibt (Zeit, Untergrenze, Luft, Halte, Eintauchen, Rampen,
  Kehren, Rest, Einschnitt, Eingriff, voll), ist mit altem und neuem Kern dieselbe.
- **Gegenprüfung (Zweifler, 2026-12-19), alter gegen neuen Kern:** 122 von 122 Räum-Bahnen identisch,
  970 von 970 Felder gleich, 79 von 79 Schaft-Messungen in der Grenze. Die bekannte Kippstelle bei
  geformten Fräsern (Tabelle der Stirn in Python gegen die genaue Rechnung im Kern) stammt aus
  Rechnung 2 und bestand schon vor Rechnung 35.
- **Ränder (2026-12-19):** Leere Eingaben (keine Stellen, leeres Feld, Stempel 0 × 0) fängt `kern.py`
  vor dem Verschicken ab; `pruefstand._im_kern_gefahren` fragt erst `kern.kennt_abtrag_gruppen()` und
  baut dann auf (mit dem älteren beiliegenden Kern keine doppelte Arbeit); `cut_probed` lehnt ab, wenn
  nicht je Stück ein Gruppenanfang kommt. Antwortet der Kern mit einem Fehler, bleiben `frei` und der
  Quader unverändert, Python rechnet (`test_kern`).
- **Nicht gebaut: `freiwege._frei` als Sammelfrage.** Hier müssen die Programme Byte für Byte gleich
  bleiben, und die Entscheidung hängt an `np.hypot(...) <= weite` – `hypot` kommt aus der C-Bibliothek
  des Systems (glibc, musl, Windows) und kann im letzten Bit anders runden als numpy; ein Gleichstand an
  der Grenze kippte dann einen Satz zwischen Freivorschub und Vorschub. Dazu fragt `_frei` neben dem
  Stand auch das Fertigteil (`q.soll`), das im abgelegten Feld (Rechnung 9/10) nicht liegt, und der Stand
  ändert sich zwischen den Fragen Satz für Satz. Erst mit einer Formel ohne `hypot` auf beiden Seiten
  (dx² + dy² ≤ weite²) wäre es beweisbar gleich – das änderte aber den Python-Weg und damit vielleicht
  die Referenzbahnen; nicht ohne eigenen Vergleichslauf.

**Plan 2026-12-12: Simultan-Planung an der Freiform schneller** (Manuel: „analysier das mal die zeit
bitte und schau das wir so viel wie möglich in das schnellere rust rein bekommen“). Stand vorher: Die
reine Bahnplanung der Freiform (`SIMULTAN_TEST_FORM=freiform`, `tests/test_simultan_planung.py`) rechnet
mit Kern 116–118 s (der Stand vom 13.11., noch ohne Kern, 177 s); der ganze Prüflauf mit Kern rund 270 s. Aufgeschlüsselt gemessen ist
bisher nur die Kuppel (Tabelle unten, 23 s: gut ein Drittel OpenCascade – `distToShape`, `tessellate` –,
3,5 s Kern, der Rest eigenes Python: `kollision._stelle`, `verfahren.bewegung`, `_netzschranke`,
`reichweite._glied_lage`).

1. **Messen** – die Freiform-Planung in einem Prozess unter cProfile (`CAMADDON_ARBEITER=1`), getrennt nach
   eigenem Python, Kern (Warten auf die Antwort) und Fremdem (OpenCascade, numpy). Skript und Protokolle:
   `~/freecad_cam/wip/freiform_zeit/` (`profil.py`, `vorher/log_profil.txt`, `vorher.prof`). Dazu die
   Laufzeit mit Nebenrechnern, weil nur sie bei Manuel ankommt.
2. **Reihenfolge nach Größe** – je Posten über etwa 3 % der Rechenzeit entscheiden: (a) eigenes Python mit
   Schleife je Stellung oder je Punkt → Sammelfrage an den Kern; (b) Abstandsfragen an OpenCascade
   (`distToShape`) → Abstand zum Dreiecksnetz im Kern (Rechnung 5/13/14/19 gibt es schon, `netzabstand.Netz`),
   nur wo die Netzgenauigkeit reicht und die Entscheidung mit Sicherheitsabstand fällt; (c) `tessellate` →
   einmal je Fläche rechnen und ablegen statt je Frage; (d) was der Kern schon rechnet, aber in vielen
   kleinen Fragen → bündeln.
3. **Je Posten wie in Abschnitt 4** – Python-Fassung bleibt als Rückfall, Schwelle `KERN_AB_…` gemessen,
   jeder Aufruf im Prüflauf doppelt gerechnet (Kern gegen Python), Prüfung in `test_kern.py`.
4. **Belegen** – Kuppel streng gegen die Referenz ohne Kern; Freiform mit Kern innerhalb der Grenzen aus
   `test_simultan_planung` (Rest, Deckung, Einschnitt, Zeit an der Maschine nicht schlechter). Vorher/nachher
   als Tabelle hier, Rechenzeit und Laufzeit.
5. **Ausliefern** nach Abschnitt 5, mittlere Versionsstelle.

Nicht Teil davon: die Bahn selbst ändern (Strategie, Punktzahl, Fahrzeit) – nur dieselbe Bahn schneller.

*Gemessen 2026-12-12* (Freiform, mit Kern, Hauptprozess unter cProfile; `vorher_echt.prof`): 108 s Rechenzeit.

*Nachgemessen 2026-12-12 nach P-2026-12-12-23* (Wanduhr im echten Betrieb, mit Nebenrechnern;
`~/freecad_cam/wip/freiform_zeit/p24/`, `test_profil_wand.py`, `test_netz.py`): 76 s Rechenzeit. Davon
Vernetzen für den `Pruefstand` 29 s (0,001 mm: 9 s, fällt durch; 0,0005 mm: 20 s – einmal je Teil und
Sitzung), Kugelschnitt 16 s (auch verteilt auf die Nebenrechner), 3D-Schlichten als Grundlage 10 s,
Kollision 9 s, Deckung 5 s, Normalen und Randzüge je unter 3 s. Der Abstand Punkt–Teil ist damit kein
großer Posten mehr. Entschieden (Manuel, 2026-12-12: „ich frage mich warum du mich das fragst arbeite durch“ –
also von mir): Das feine Netz des Prüfstands bleibt vorerst bei OpenCascade – es ist die eine Eingabe der
Gegenprobe, die nicht aus dem Kern kommt, und fällt nur einmal je Teil und Sitzung an. Zuerst der
Kugelschnitt (Rechnung 32), der bei jeder Planung anfällt.

| Posten | s | wem es gehört | was damit geschieht |
|---|---|---|---|
| Vernetzen (`tessellate`, 7 Netze, vier davon je 7,5 s im `Pruefstand`) | 30 | OpenCascade | erledigt zur Hälfte (P-2026-12-12-17: Netz gemerkt, 108 → 96 s); die zwei verbleibenden feinen Netze (0,001 und 0,0005 mm) bleiben |
| Normalen an den Kugelspitzen (`angestellt._normale`, 205 056 × `distToShape`, in den Nebenrechnern) | 16,5 | OpenCascade | erledigt (P-2026-12-12-21, 0.452.0): Rechnung 30 beantwortet 88 % in 0,13 s, der Rest (Kanten) bleibt bei OpenCascade; 95 → 84 s. Seit P-2026-12-12-23 (Rechnung 31, Kanten im Kern): 94 % der Fragen beantwortet (159 139 Fläche + 5 806 Kante von 176 278; 10 106 unentschieden) |
| Kugelschnitt (`simultan_abtrag.einschnitt_stueck`, 34 473 × `distToShape` Strecke–Teil) | 15,6 | OpenCascade | erledigt (P-2026-12-12-24): Rechnung 32, kleinster Abstand Strecke–Teil im Kern; 15,7 → 1,0 s, Planung 76 → 61 s |
| Kollision (`kollision._stelle`, in den Nebenrechnern) | 9,2 | Python + Kern + OpenCascade (`rechne_genau` 1503 ×) | Python-Schleife je Stellung als Sammelfrage |
| Randzüge (`schlicht_rand._zuege_rechnen`, 5537 × `isInside` + `distToShape`) | 10,2 | OpenCascade | `isInside` fast ganz gespart (P-2026-12-12-22, 84 → 78 s); die Abstände (2 s) kommen seit P-2026-12-12-23 gesammelt aus dem Kern (Rechnung 31: Fußpunkte auf Kanten), 78 → 76 s |
| Warten auf den Kern (Abtrag, Deckung, Kapseln) | 6 | Kern | bündeln, wo viele kleine Fragen (1274 Aufrufe) |
| Rest (Programm, Fahrzeit, Freiwege, 3D-Schlichten) | ~20 | Python | einzeln unter 5 s |

*Warum das Netz für die Abstände nicht reicht:* Der Kugelschnitt misst auf 0,00025 mm, die Bahn liegt überall
auf Berührung – fast jede Strecke liegt innerhalb der Netzgenauigkeit am kleinsten Abstand; eine Schranke aus dem
Netz sortiert also fast nichts aus. Es braucht den Abstand zur genauen Fläche. Weg dahin (**Rechnung 29,
Fußpunkt**): die Flächen als NURBS an den Kern geben (`face.toNurbs()`: Pole, Gewichte, Knoten), der Kern
sucht den Fußpunkt mit Newton, gestartet am nächsten Netzdreieck; er antwortet nur, wo der Fußpunkt im Inneren
einer Fläche liegt und zum Netzabstand passt, sonst „unentschieden“ → OpenCascade für diesen einen Punkt. Das
weicht Grundsatz 7 auf („nichts mit OpenCascade“ bleibt: der Kern schneidet und erkennt nichts, er wertet nur
Flächen aus, die FreeCAD ihm gibt). Nicht bitgleich (Abbruch der Iteration), also wie überall mit Kern: gleich
bis auf Toleranz, belegt durch Doppeltrechnen aller Aufrufe.

**Nachtrag 2026-12-12 (P-2026-12-12-13): Rechnung 28, Bahnpunkte vereinfachen.** Punkt 3 des Nachtrags
darunter. Skripte und Protokolle: `~/freecad_cam/wip/rust29_skripte/` (`r29_messen.py` hängt sich zum
Messen und Doppeltrechnen um die Funktionen, `nachspielen.py`, `hypot_probe.py`), `rust29_logs/`.

*Gemessen, wo die Zeit liegt.* Im Profil des Hauptprozesses tauchen die Funktionen an `test_raeumen` und
`test_schruppen3d` gar nicht auf – sie laufen dort in den Nebenrechnern. Deshalb je Prozess mit der Uhr
gemessen und addiert (Rechenzeit über alle Prozesse, nicht Laufzeit):

| Prüfung | `raeumen_bahn._vereinfacht` | `schlichten3d_bahn._vereinfacht` | `_vereinfacht3d` |
|---|---|---|---|
| `test_raeumen` | 4082 Rufe, 1,84 s | – | – |
| `test_schlichten3d` | 1090 Rufe, 0,62 s | 3353 Rufe, 2,11 s | 10 736 Rufe, 2,93 s |
| `test_schruppen3d` | 2737 Rufe, 1,92 s | – | – |
| `test_testteil` | 1488 Rufe, 0,82 s | – | – |

Alle drei lohnen. `bleistift_bahn._vereinfacht3d` bleibt in Python: nicht gemessen als Posten, und
seine Sehnenlänge geht über `np.linalg.norm` (BLAS) – nicht dieselben Schritte.

*Dieselben Punkte – wie.* Im Raum rechnet Python nur mit + − × ÷ und Wurzel; der Kern wiederholt die
Schritte in derselben Reihenfolge (Rust fasst nie ein Produkt und eine Summe zusammen), das ist überall
Bit für Bit gleich. In der Ebene nimmt Python die Sehnenlänge mit `math.hypot` (seit 3.10 ein eigener
Weg von CPython, je Version etwas anders; numpys `hypot` und Rusts `f64::hypot` gehen an die C-Bibliothek,
je System eine andere). Das wird **nicht** nachgebaut. Der Kern rechnet die Länge als Wurzel der
Quadratsumme (höchstens drei Nachbarzahlen neben jedem `hypot`, das auf eine Stelle genau ist; gemessen an
5,8 Millionen Sehnen in Python 3.13 und 3.14: nie mehr als eine) und entscheidet nur, was für alle diese
möglichen Längen gleich ausfällt: Die Zähler der Abstände sind dieselben Zahlen wie in Python, das Teilen
durch eine Länge erhält ihre Ordnung; nur ein Punkt, der auf 1e-14 an der Toleranz oder am größten Abstand
liegt, kann kippen – und der wird für jede mögliche Länge einzeln ausgerechnet (bei genauer Länge –
achsparallel, 3-4-5 auf dem Raster – nur für die eine). Fällt es verschieden aus oder hat die Sehne keine
Länge (dort nimmt Python numpys `hypot`), antwortet der Kern „unentschieden“, `kern.punkte_vereinfachen`
gibt None, und Python rechnet diesen einen Linienzug. Python selbst ist unverändert (`_vereinfacht_selbst`,
`_vereinfacht3d_selbst` sind die alten Funktionen). Unter Python vor 3.10 fragt die Brücke in der Ebene nicht.
Erwogen und verworfen: in Python `sqrt(dx² + dy²)` statt `hypot` – am Korpus änderte das keine Entscheidung,
kann es aber bei fast gleich weiten Punkten (die Länge weicht in jeder achten Sehne um eine Stelle ab).

*Beleg.* Jeder Aufruf im Prüflauf auf beiden Wegen (Schwellen dafür auf 3): `test_raeumen`,
`test_schlichten3d`, `test_schruppen3d`, `test_testteil`, `test_restschlichten` – 32 384 Aufrufe mit
5 752 378 Punkten (9732 + 6134 + 16 518), keiner anders. Von 30 697 Fragen beantwortete der Kern 30 645,
52 blieben unentschieden. `test_kern`: 414 Linienzüge (Bögen, Treppen auf dem Raster, 3-4-5, Rauschen,
Wendeln, Sehne ohne Länge), dazu Ablehnen (NaN, Toleranz 0, float32), Schwelle und Rückfall.

*Schwellen* (eine Frage 0,03–0,04 ms): Ebene/Räumen ab 32 Punkten (Python bis 24 gleich schnell, 33–64:
0,05 ms, 129–256: 0,32 ms, darüber 1,1 ms), Zeile des 3D-Schlichtens ab 16 (17–24: 0,09 ms), Raum ab 8
(4 Punkte: 0,06 ms). Alle 23 486 Linien der vier Prüfdateien nacheinander: Python 9,4 s, Kern 1,2 s.

*Laufzeiten der Prüfdateien* (s, je zweimal; die Vereinfachung läuft großenteils in Nebenrechnern
nebeneinander, deshalb kommt von der Rechenzeit nur ein Teil als Laufzeit an; Streuung rund ±1 s):

| Prüfung | beiliegender Kern (27 Rechnungen, Python vereinfacht) | Kern mit Rechnung 28 |
|---|---|---|
| `test_raeumen` | 26,6 / 25,8 | 24,6 / 24,3 |
| `test_schlichten3d` | 40,4 / 37,6 | 36,5 / 38,2 |
| `test_schruppen3d` | 25,5 / 23,6 | 22,9 / 23,0 |
| `test_testteil` | 15,6 / 15,0 | 15,0 / 15,8 |
| `test_restschlichten` | 12,4 / 12,3 | 11,8 / 12,5 |

**Ausgeliefert mit 0.451.0 (P-2026-12-12-16).** Davor galt: **Der beiliegende Kern (27 Rechnungen) kennt Rechnung 28 nicht – bis zum nächsten Bau nach Abschnitt 5
rechnet Python.** Nicht geprüft: Windows (weder das Windows-Programm noch Python unter Windows); der Weg
ist so gebaut, dass er von keinem `hypot` abhängt, belegt ist das nur unter Linux (glibc-Bau; der
ausgelieferte musl-Bau benutzt für Rechnung 28 keine Funktion der C-Bibliothek).

*Was als Nächstes lohnt* (Profil des Hauptprozesses; die Nebenrechner sind darin nicht zu sehen):
`restmaterial.Quader.schnitte`/`fahre_stuecke_schritte` unter `pruefstand.messen` – 60 656 kleine Rufe,
3,2 s Eigenzeit und 7 s gesamt an `test_schruppen3d`, 1,1/2,6 s an `test_raeumen`: viele Stücke unter der
Schwelle des Kerns, als Sammelfrage an Rechnung 8 denkbar. Am 3D-Schlichten bleiben `_fluss_kurve`/
`_fluss_gitter` (5,4 s, fast alles `valueAt`/`normalAt` in OpenCascade) und `bahn.satzzeiten`/`fahrzeit`
(3 s; `acos` und `sum()` – im Kern nicht Bit für Bit zu haben).

**Nachtrag 2026-12-12 (P-2026-12-12-09): neu gemessen, Aufweiten ohne FFT, Grenze mit gemerktem
Netz, Rechnung 27.** Skripte und Protokolle: `~/freecad_cam/wip/rust28_skripte/`, `rust28_logs/`.

*Gemessen* (cProfile, ein Prozess, beiliegender Kern, Stand 0.449.0; der Profiler bläht reine
Python-Schleifen auf das Zwei- bis Dreifache auf – die Zahlen ordnen, sie sind keine Laufzeiten).
Gesamt alle Kerne / auf sechs begrenzt, dann die größten Posten (Eigenzeit/Gesamtzeit in s):

| Prüfung | gesamt | eigener Python-Code | fremd (nur Zeit) |
|---|---|---|---|
| `test_schruppen3d` | 63,0 / 58,9 | `ringgrenze._quer` 3,3/5,6; `restmaterial.schnitte` 3,3/5,0 (nur das Messen der Prüfung); `raeumen_bahn._vereinfacht` 1,9/2,5; `_Feld.merke` 1,2/1,5; `_ueber_den_flaechen` 1,1/2,2 | Warten auf den Kern 8,9; FFT 7,7; `tessellate` 3,8 |
| `test_schlichten3d` | 62,6 / 61,0 | `_vereinfacht3d` 2,4/6,5; `_vereinfacht` 2,1/2,9; `_fluss_kurve` 2,0/5,5; `fahrzeit.winkel` 1,8/4,7; `bahn.satzzeiten` 1,5/10,8 | `distToShape` 14,9 (13,8 davon ruft die Prüfung selbst); `tessellate` 3,5; `valueAt` 3,3; Kern 2,6; `normalAt` 1,2 |
| `test_testteil` | 27,3 / 25,7 | `merke` 1,1/1,3; `restmaterial.schnitte` 0,9/1,5; `_vereinfacht` 0,9/1,1; `_last_stuecke` 0,5/1,1; `_mitten` 0,5/0,6 | FreeCADs Adaptiv 6,0; FFT 1,9; Kern 1,8 |
| `test_materialstand` | 43,7 / 41,2 | `_quer` 1,5/2,7; `merke` 1,5/1,9; `freiwege._frei` 1,2/2,8; `_vereinfacht` 1,1/1,4; `kontur_bahn._abtasten` 1,0/4,0 | Kern 5,6; Adaptiv 3,2; FFT 3,2 |
| `test_raeumen` | 47,2 / 46,6 | `merke` 2,3/2,9; `_vereinfacht` 1,9/2,4; `restmaterial.schnitte` 1,1/1,7; `freiwege._frei` 0,9/2,2; `_Feld.abstand_zu` 0,9/1,6 | Adaptiv 5,0; FFT 3,5; Kern 3,5 |
| `test_restschlichten` | 25,0 / 25,9 | `restmaterial.schnitte` 1,3/3,3; `_vereinfacht3d` 1,0/2,9; `restmaterial._hoehe` 1,0/1,3; `_fluss_kurve` 0,9/2,2; `_vereinfacht` 0,7/1,0 | `tessellate` 1,1; Kern 1,0; `valueAt` 0,8 |
| `test_vierachs_bahn` | 9,1 / 10,5 | `zwischen` 0,9; `leer` 0,4/0,5; `_zusammengefasst` 0,3; `passt` 0,2/1,2; `vierachs_quer._halten` 0,1 | Kern 4,1 |
| `test_simultan_planung` | 23,2 / 27,0 | `kollision._stelle` 1,0/6,6; `verfahren.bewegung` 0,6; `_netzschranke` 0,3/3,0; `reichweite._glied_lage` 0,2/0,9; `freiwege._frei` 0,2/0,3 | `distToShape` 4,7; Kern 3,5; `tessellate` 2,9 |

*Die Grenzfragen (`ringgrenze._verfeinern` und die anderen Rufer von `Nachrechner.hoehe`)*, ohne
Profiler an `test_schruppen3d`: 9021 Fragen, 6,4 s; davon die Frage an Rechnung 12 selbst 4,5 s
(Rechnen im Kern und Leitung, rund 70 %), der Weg: Fingerabdruck 0,65 s, Drehen der Punkte 0,57 s,
Netz ablegen 651-mal 0,29 s, Packen 0,12 s, `_ueber` 0,61 s. Der Weg ist jetzt weg, soweit er sich
wiederholt: `Nachrechner._im_kern` merkt je Punktefeld die gedrehten Punkte und je Teilnetz Dreiecke
und Fingerabdruck (`kern.netz_fuer_stellungen`, vier Netze). 13 462 Fragen aus vier Prüfdateien doppelt
gerechnet: Byte für Byte gleich; an `test_schruppen3d` 5,7 → 5,2 s. Mehr ist dort ohne den Kern nicht zu holen: die 0,5 ms
je Frage sind Rechnen (`pose_scan` baut die Elemente aus allen Punkten des Teilnetzes).

*Aufweiten ohne FFT* (`raeumen_bahn._aufgeweitet`, `AUFWEITEN_OHNE_FFT`): eine Maske um eine Scheibe
aufweiten war eine Faltung im Frequenzraum mit Schwelle 0,5. Jetzt ganzzahlig und genau: je Zeile der
Abstand zum nächsten wahren Knoten, je Zeile der Scheibe ein Vergleich. `_Lage._schneidet` fragt nur
noch die Zellen des einen Rings (`_Feld.trifft_scheibe`) statt die ganze Maske aufzuweiten. Doppelt
gerechnet an `test_schruppen3d` und `test_raeumen`: 6394 aufgeweitete Masken und 6564 Fragen von
`_schneidet`, keine anders als die FFT; 11,3 → 2,3 s. Die FFT bleibt für `eingriff()` (dort zählt
die Zahl, nicht die Schwelle) und als Rückfall.

*Rechnung 27* (`kernel/src/envelope.rs`, Brücke `kern.linien_kleinstes`): die zweite Achse des
Abstandsfelds – je Knoten das Kleinste von „Wert auf Linie j + Quadrat des Abstands zur Linie j“. In
numpy ein Block aus Knoten × Linien × Linien Summen; Linie für Linie (ohne Kern, `QUER_JE_LINIE`)
5,3 → 3,3 s, im Kern 1,05 s. Der Kern läuft von der eigenen Linie nach außen und hört auf, sobald der
Abstand quer allein nicht mehr kleiner ist; jede Summe ist dieselbe wie in numpy, also Bit für Bit
dasselbe Kleinste. Doppelt gerechnet an vier Prüfdateien: 1814 Felder von `_quer` und 782 von
`_Feld.abstand_zu`, keins anders. Obergrenze 8 · 10⁹ Summen; NaN lehnt der Kern ab, dann rechnet
Python. **Der beiliegende Kern (26 Rechnungen) kennt sie nicht – bis zum nächsten Bau nach Abschnitt 5
rechnet Python, Linie für Linie.**

*`_vereinfacht3d`*: Kreuzprodukt und Länge ausgeschrieben statt `np.cross`/`np.linalg.norm`, das Größte
je Stück mit `reduceat`. 16 626 Linien aus `test_schlichten3d` und `test_restschlichten` doppelt
gerechnet: dieselben Punkte bleiben; 6,1 → 3,8 s.

*Laufzeiten der Prüfdateien* (je zweimal, s; vorher = 0.449.0 mit beiliegendem Kern):

| Prüfung | vorher | nachher, beiliegender Kern | nachher, Kern mit Rechnung 27 | auf 6 Kerne: vorher | beiliegend | mit 27 |
|---|---|---|---|---|---|---|
| `test_schruppen3d` | 28,9 / 28,7 | 24,4 / 24,1 | 23,0 / 23,1 | 30,7 / 30,7 | 26,5 / 26,4 | 25,8 / 25,8 |
| `test_materialstand` | 18,2 / 18,2 | 16,4 / 16,3 | 16,0 / 16,1 | 19,1 / 19,2 | 17,4 / 17,5 | 17,5 / 17,5 |
| `test_raeumen` | 27,6 / 27,5 | 25,7 / 25,7 | 25,2 / 25,2 | 27,4 / 27,3 | 25,5 / 25,5 | 25,1 / 24,9 |
| `test_testteil` | 15,7 / 15,8 | 15,0 / 15,0 | 14,9 / 14,8 | 15,6 / 15,7 | 15,0 / 15,0 | 14,7 / 14,8 |
| `test_schlichten3d` | 37,9 / 38,0 | 36,9 / 37,0 | 36,9 / 37,0 | 39,0 / 39,6 | 38,2 / 38,1 | 38,2 / 38,2 |
| `test_restschlichten` | 12,3 / 12,2 | 11,8 / 11,8 | 11,9 / 11,9 | 12,7 / 12,6 | 12,3 / 12,3 | 12,3 / 12,4 |

*Nicht gemacht, mit Grund:* `bahn.satzzeiten`/`fahrzeit` in numpy (nicht beweisbar bitgleich: `sum()`
gleicht in Python aus, `**2` und `acos` gehen über andere Wege als numpy); `raeumen_bahn._vereinfacht`
(stufenweise in numpy an kurzen Linien und Treppen bis viermal langsamer – die meisten Linien sind
kurz); `_Feld.merke` (kleine Felder, viele Rufe; als Sammelfrage schon in P-2026-12-12-03 als zu wenig
bewertet); `_fluss_kurve`/`_fluss_gitter` (die Zeit sind `valueAt`/`normalAt` je Punkt – OpenCascade);
`restmaterial.schnitte` und `distToShape` in den Prüfungen (Messen der Prüfung, kein Bahnenrechnen).

*Was als Nächstes lohnt:* (1) den Kern mit Rechnung 27 ausliefern (Abschnitt 5) – 1 bis 1,4 s am
3D-Schruppen; (2) `_fluss_kurve`: Punkte und Normalen einer Kurve als ein Ruf an OpenCascade, falls
FreeCAD dafür einen Sammelruf bietet (nicht geprüft – erst nachsehen); (3) `raeumen_bahn._vereinfacht`
und `schlichten3d_bahn._vereinfacht` als eine Rechnung im Kern – zusammen 2 bis 5 s je Prüfung im
Profil, aber nur, wenn die Abstände dort mit denselben Schritten gerechnet werden (`hypot`).

**Nachtrag 2026-12-11 (P-2026-12-12-04): drei Schleifen je Stelle weniger – ohne neue Rechnung im
Kern.** Die drei Posten, die der Nachtrag darunter übrig ließ. Skripte und Protokolle:
`wip/rust27_skripte/` (`eingang.py`, `an.py`, `grenze.py`, `grenze_doppelt.py`), `wip/rust27_logs/`.
- **Wege der Eingangssuche in numpy** (`raeumen_bahn._Lage._wege_gesammelt`,
  `kontur_bahn._anfahrt_kandidaten_viele`, `_einheit_viele`, `_linspace_viele`): alle Wege der
  Stellen einer Frage auf einmal statt je Stelle bis zu acht in Python. **Bit für Bit gleich** – und
  das hängt an drei Dingen: (1) die Länge je Stelle rechnet weiter `math.hypot` (numpys `hypot` ist
  eine andere Funktion); (2) `np.linspace` mit Feldern rechnet anders als je Paar, sobald irgendeine
  Schrittweite 0 ist (dann für alle „Nummer ÷ Teile × Spanne“) – deshalb je Paar nachgebaut;
  (3) dieselbe Reihenfolge der Rechenschritte. test_kern vergleicht 24 602 Wege (375 449 Stellen)
  Byte für Byte mit `_anfahrt_kandidaten`/`_seitlich_kandidaten`; dazu vergleicht
  `_eingang_gesammelt` beim ersten Gebrauch je Prozess die echten Wege (`_wege_gleich`) und bleibt
  sonst bei Weg für Weg (`_wege_einzeln`) – falls eine andere numpy-Fassung anders rundet. Jede
  Eingangssuche von vier Prüfdateien doppelt gerechnet (848 Suchen, 89 525 Stellen): keine andere
  Stelle. Die Suche selbst (ein Prozess): test_schruppen3d 7,8 → 1,7 s, test_materialstand
  1,4 → 0,3 s, test_raeumen 0,8 → 0,3 s, test_testteil 0,17 → 0,02 s.
- **Genaue Höhen des 3D-Schlichtens** (`schlichten3d_bahn._Genau`): Warum die Stellen einzeln
  kamen – sie kamen gar nicht einzeln an. `vorrechnen` und `ganz` fragen gesammelt (in
  test_schlichten3d 31 Fragen mit 256 … 4096 Stellen, zusammen 60 739 Stellen), und die Stellen
  hängen nicht voneinander ab; einzeln war nur die Schleife darunter (`_an`: je Stelle ein Teilnetz
  aus den Dreiecken im Umkreis und ein Aufruf von `hoehenfeld._je_zeile` mit einer Stelle, 135 µs je
  Stelle und Netz; in einem Prozess 16,5 s, sonst verteilt auf die Nebenrechner). Jetzt ab
  `KERN_AB_STELLEN_GENAU` (16) je Netz eine Frage an Rechnung 11/12 (das ganze Netz im
  Dauerläufer, wie `ringgrenze.Nachrechner.hoehe`); erst der Kern, dann die Nebenrechner, dann die
  Schleife. Nicht Bit für Bit: gleich bis 1,4e-5 mm (Kugel; Schaft 2,6e-9), dieselben Stellen ohne
  Wert (test_kern, auch mit einem Netz unter 0). **Stolperstein dabei: Der Kern rechnet auch gegen
  Punkte, die kein Dreieck braucht** (wie die Hüllfläche in Python, `netze_ohne`), `_an` nahm nur
  die Punkte seiner Dreiecke – an einem Rest-Netz mit den Punkten der abgewählten Flächen
  entschieden 24 von 700 Stellen anders. `_im_kern` gibt deshalb nur benutzte Punkte hin.
- **Grenze des Räumens** (`ringgrenze.KERN_AB_ARBEIT` 20 000 → 1): Die Fragen mit 1 … 8 Stellen
  hängen voneinander ab (jede entscheidet, ob die nächste gestellt wird) – sammeln ginge nur auf
  Verdacht. Es braucht es nicht: Gemessen kostet eine solche Frage in Python 1,5 … 1,9 ms, im Kern
  0,3 ms (test_schruppen3d, ein Prozess: 1928 Fragen, 3,1 → 0,6 s). Doppelt gerechnet an vier
  Prüfdateien (2831 kleine Fragen): Höhen gleich bis 1,2e-6 mm, keine Entscheidung von
  `Grenze.erlaubt_an` anders.
- **Ganze Prüfungen** (Sekunden, vorher → nachher; die Streuung von Lauf zu Lauf liegt bei ±1,5 s):
  alle Kerne / auf sechs begrenzt (`taskset -c 0-5`): test_schlichten3d 49,5 → 39,8 / 47,6 → 40,0;
  test_schruppen3d 33,9 → 29,8 / 37,5 → 34,6; test_materialstand 19,6 → 19,1 / 21,9 → 20,9;
  test_raeumen 29,7 → 31,0 (ein zweiter Lauf: 27,7) / 29,2 → 29,0; test_testteil 16,0 → 17,7 (ein
  zweiter Lauf: 15,8) / 16,5 → 16,3. Mit dem beiliegenden Kern (kennt Rechnung 26 nicht):
  test_schlichten3d 39,5, test_schruppen3d 38,6. Ohne Kern unverändert (test_schlichten3d 61 s).
  Grün mit neuem und mit beiliegendem Kern: test_kern, test_goldene_bahnen, test_testteil,
  test_raeumen, test_schruppen3d, test_materialstand, test_schlichten3d, test_schlicht_anlauf,
  test_kontur, test_planfraesen, test_pruefstand; keine Referenz neu geschrieben.
- **Nicht gemacht:** `pruefstand.messen` als Sammelfrage (nur Prüfungen). **Was als Nächstes lohnt**
  (gemessen in einem Prozess, test_schruppen3d 51 s): `ringgrenze._verfeinern` – 4300 Fragen mit je
  rund 300 Stellen an den Kern, 5,2 s (1,2 ms je Frage). Noch nicht gemessen, wie viel davon das
  Rechnen ist und wie viel der Weg (Teilnetz `_ueber` drehen, Fingerabdruck, ablegen) – erst das
  messen.

**Nachtrag 2026-12-11 (P-2026-12-12-03): Rechnung 26, die Eingangssuche als Sammelfrage.** Punkt 1 der
Liste unten (`_Lage.frei` mit `ungeschnitten`/`bei`). Wo die Fragen herkommen: fast alle aus
`_eingang_irgendwo` – ein ganzer Ring, an dessen Anfang kein Eingang passt, probiert an jeder Stelle im
Abstand von 1 mm bis zu acht Wege (vier tangentiale, vier quer), und an einem Ring um eine Insel passt
oft nirgends einer.
- **Rechnung 26** (`stencil.rs`, `kern.stempel_zaehlen`): zählt für viele Stellen auf einmal die
  gesetzten Zellen der Maske „Rohteil und noch nicht gefahren“ unter dem Stempel der Stirn. Ganze
  Zahlen – das Teilen und der Vergleich mit der Schwelle bleiben in Python, die Entscheidung fällt
  deshalb Bit für Bit gleich. 200 Stellen 0,67 → 0,07 ms, 2000 Stellen 6,6 → 0,18 ms; ein einzelner Weg
  (13 Stellen) ist in Python gleich schnell und bleibt dort (`KERN_AB_STEMPELSTELLEN` 40, höchstens 600
  Zellen Ausschnitt je Stelle).
- **Kein abgelegtes Feld** (anders als bei Rechnung 9/10 und als zuerst geplant): `feld.frei` und
  `feld.rohteil_zellen` werden an rund 15 Stellen direkt geändert (`merke`, `material_setzen`,
  `ganzes_rohteil`, die Runden in `schruppen3d_bahn`, die Felder des adaptiven Räumens) – ein Feld im
  Kern müsste jede davon nachführen, und eine vergessene gäbe still falsche Bahnen. Stattdessen geht je
  Frage der Ausschnitt um die Stellen hin (1,7 µs je 1000 Zellen): immer der Stand von jetzt.
- **Sammelfrage** (`_Lage.frei_viele`, `_Lage._eingang_gesammelt`): die Wege vieler Stellen des Rings
  in einer Frage – erst 8 Stellen, dann je Frage doppelt so viele bis 256 (meist passt eine der
  nächsten). Im Raster, erlaubt und „unter der Stirn“ werden für alle zusammen gerechnet; die genaue
  Grenze (`_erlaubt_bei`, sie zählt mit und merkt sich Gerechnetes) wird wie bisher der Reihe nach und
  nur für die Wege gefragt, die bis zu ihr kommen. Die Wege selbst baut derselbe Code wie vorher
  (`kontur_bahn._anfahrt_kandidaten`, `_Lage._seitlich_kandidaten`). Ohne Kern läuft der alte Weg
  Stelle für Stelle (`_eingang_einzeln`); mit einem Kern ohne Rechnung 26 die Sammelfrage mit der
  Python-Schleife dahinter.
- **Gleich:** An vier ganzen Prüfungen jede Eingangssuche doppelt gerechnet (Sammelfrage mit Kern gegen
  Stelle für Stelle in Python, `wip/rust26_skripte/eingang.py`): test_materialstand 89 Suchen an
  11 818 Stellen, test_schruppen3d 532 an 68 702, test_raeumen 216 an 7382, test_testteil 11 an 1623 –
  keine einzige andere Stelle. Die Suche selbst: 6,5 → 1,4 s, 39,3 → 7,8 s, 2,9 → 0,8 s, 0,40 → 0,17 s
  (ein Prozess).
- **Ganze Prüfungen** (Sekunden, vorher → nachher, alle Kerne / auf sechs begrenzt): test_schruppen3d
  48,4 → 32,8 / 50,3 → 34,6; test_materialstand 21,0 → 19,2 / 21,6 → 20,0; test_raeumen 29,8 → 28,2 /
  29,7 → 28,0; test_testteil 16,4 → 16,0 / 16,1 → 15,9.
- **Was davon noch übrig ist:** In der Sammelfrage kostet jetzt das Bauen der Wege in Python am meisten
  (`_anfahrt_kandidaten`: `np.linspace` und `_einheit` je Weg, rund 110 µs je Stelle des Rings – die
  7,8 s in test_schruppen3d). Das ließe sich über alle Stellen eines Rings auf einmal in numpy rechnen
  (dieselben Formeln, Bit für Bit prüfbar gegen `_anfahrt_kandidaten`). `_Feld.merke` (1,4 von 58 s im
  Profil von test_materialstand) wäre eine „Rechnung 27: Stempel setzen“ – nicht gebaut, zu wenig.

**Nachtrag 2026-12-11 (P-2026-12-12-03): die übrigen Schwellen nachgemessen.** Je Einhängung Kern
gegen Python über die Größe der Frage (Skript und Protokolle: `wip/rust26_skripte/schwellen.py`,
`wip/rust26_logs/k24_kurz.txt` und `k6_kurz.txt`; 24 Fäden und mit `taskset -c 0-5` auf sechs Kerne
begrenzt), dazu an zehn Prüfdateien mitgeschrieben, welche Fragen wirklich wie groß sind und wohin sie
gehen (`auftr.py`). **Wichtigste Erkenntnis: Ein Aufruf über den Dauerläufer kostet 0,02–0,03 ms, nicht
1 ms – teuer ist nur, was jedes Mal über die Leitung geht** (das Netz, das Höhenfeld). Die alten
Schwellen maßen „Arbeit“ (Stellen × Dreiecke); der Schnittpunkt liegt aber dort, wo Python mehr kostet
als die Übertragung, und das hat oft eine andere Form. Auf sechs Kernen rechnet der Kern große Fragen
etwa halb so schnell; kein Schnittpunkt verschiebt sich dadurch nennenswert.

| Schwelle | alt | neu | Schnittpunkt (gemessen) |
|---|---|---|---|
| `hoehenfeld._je_zeile` (Rechnung 1) | Stellen × Dreiecke ≥ 2 000 000 | zusätzlich: Stellen ≥ 2000 (`KERN_AB_STELLEN`) | 200 Stellen (Schaft, Torus) bis 500 (Kugel, 71 442 Dreiecke); ab 2000 überall 3- bis 50-mal |
| `vierachs_huelle.je_stellung` (4, 11, 12) | Stellungen × Dreiecke ≥ 500 000 | zusätzlich: Stellungen ≥ 16 (`KERN_AB_STELLUNGEN`) | Python gewinnt nur bei 1–4 Stellungen an großen Netzen |
| `vierachs_huelle._raster_im_kern` | 500 000 | 50 000 (`KERN_AB_ARBEIT_RASTER`) | Kern ab 500 schneller, ab 40 000 mindestens 2,6-mal |
| `restmaterial.Quader` (2) | 2000 Teilschritte | 1 je 300 Zellen, mindestens 64, höchstens 2000 | 1 Teilschritt je 1000 Zellen (Kugel) |
| `restmaterial.Stange` (24) | 64 Teilschritte | 1 je 100 Zellen, mindestens 64 | je 150 Zellen (Kugel), je 500 (Schaft); 64 war an der Kugel bis sechsmal zu früh |
| `netzabstand.Netz.kapseln` (13, 14) | 2000 Dreiecke | 12 (`KERN_AB_DREIECKE_KAPSELN`) | Kern überall 2- bis 47-mal schneller |
| `netzabstand.Netz.abstand` | 2000 Dreiecke | bleibt | etwa gleich schnell (0,4- bis 3-mal) |
| `freiwege._feld_im_kern` (9, 10) | Feld ≥ 20 000 Zellen | Sätze × 3000 ≥ Zellen, mindestens 8 Sätze | 1 Satz je 8000 Zellen – die alte Regel schloss gerade die kleinen Felder aus, an denen es am meisten lohnt |
| `simultan_abtrag.deckung` (15) | 500 Zellen | 150 (Stückelung weiter je 500) | Kern schon bei 50 Zellen schneller |
| `simultan_restbild` (16) | 16 Strecken | 48 | 10 Strecken (14 641 Zellen) bis 25 (90 601) – 16 lag auf dem Schnittpunkt |
| `simultan_abtrag.fahren` (16) | 200 Segmente | bleibt | 1 Segment je 3600 Zellen; die Felder dort haben ≥ 100 000 Zellen |
| `hoehenfeld.hoehen` (3) | 1000 Dreiecke und 10 000 Zellen | bleibt | 10 000 Zellen (6 Kerne) bis 90 000 (24 Fäden: der Kern verteilt zu früh) |
| `bogenfit` (22) | 16 Punkte | bleibt | 4 Punkte |
| `raeumen_bahn.KERN_AB_KNOTEN` (17, 18, 20), `schlichten3d_bahn.KERN_AB_ZELLEN` (19) | 400 | bleibt | Kern schon ab 36 Knoten 2,5- bis 100-mal schneller – in den zehn Prüfdateien lag aber keine einzige Frage unter 400; ohne Wirkung kein Grund, an den nicht bitgleichen Rechnungen zu drehen |
| `raeumen_bahn.KERN_AB_LASTSTUECKE` (25), `ringgrenze.KERN_AB_ARBEIT`, `rundgewinde.KERN_AB_FLAECHEN` | 200 / 20 000 / 2000 | bleibt (`ringgrenze.KERN_AB_ARBEIT` seit P-2026-12-12-04: 1, siehe Nachtrag oben) | am 2026-12-11 gemessen bzw. keine Frage der Leitung (gegen OpenCascade) |

Wirkung an ganzen Prüfungen (Sekunden, vorher → nachher, alle Kerne / auf sechs begrenzt):
test_vierachs_bahn 10,9 → 8,1 / 12,2 → 9,5; test_raeumen 31,4 → 29,8 / 31,3 → 29,7; test_testteil,
test_pruefstand, test_schlichten3d, test_schruppen3d, test_materialstand, test_restmaterial,
test_kollision unverändert im Rahmen der Streuung (±0,5 s). **Die Schwellen waren also nicht der große
Hebel:** Was in diesen Prüfungen noch in Python rechnet, sind einzelne Fragen (`pruefstand.messen`:
316 410 Sätze einzeln, 20 s; `schlichten3d_bahn._Genau._an`: 61 611 Stellen einzeln, 13,6 s; die
Grenze mit 1–8 Stellen je Frage) – die brauchen eine Sammelfrage, keine Schwelle. Alle
Referenzprüfungen blieben grün, mit neuem und mit beiliegendem Kern; keine Referenz neu geschrieben.

**Nachtrag 2026-12-11 (P-2026-12-12-01): gemessen, Rechnung 25, Schwelle der Grenze.** Anlass: Auf
Manuels Arbeitsrechner (Windows, 6 Kerne) dauert alles lang. Gemessen mit cProfile in einem Prozess
(`CAMADDON_ARBEITER=1` in der Umgebung des Skripts: dann verteilt nichts, und der Profiler sieht alles)
mit dem Kern an: test_testteil 29,8 s, test_materialstand 58,1 s, test_pruefstand 60,9 s; dazu eine Last
für „Auf der Maschine prüfen“ (Testteil auf der Beispiel-Fräse, 12 002 Sätze).
- **Es gibt keinen einzelnen großen Posten mehr.** Die Bahnrechnung ist ein Geflecht vieler kleiner
  Funktionen; der größte reine Zahlen-Posten je Lauf liegt bei 5–18 %.
- **Rechnung 25** – `_last_auswerten` (Schleife je Stück, Fenster als Liste): am Testteil 2,54 → 0,29 s
  im Profil, die ganze Prüfung 16,7 → 16,2 s (ohne Profiler zählt die Schleife weniger). Bit für Bit
  gleich (400 Zufallsbahnen, test_kern).
- **Schwelle der Grenze** – `ringgrenze.Nachrechner.hoehe` rechnete 2560 von 4408 Fragen in Python
  (`je_stellung_stueck`, 7,5 s im Profil), weil sie unter `vierachs_huelle.KERN_AB_ARBEIT` lagen. Mit
  eigener Schwelle 20 000: test_materialstand in einem Prozess 42,3 → 37,4 s; als ganze Prüfung mit
  Nebenrechnern 22,5 → 21,0 s, test_schruppen3d 54,2 → 48,5 s (auf 6 Kerne begrenzt 55,2 → 50,2 s; ganz
  ohne Kern 82,2 s). Die Bahnen an Kuppel und Schale (Schaft Ø 12) sind mit alter und neuer Schwelle
  Punkt für Punkt gleich (Abweichung 0), gegen „Kern aus“ höchstens 6e-14 mm. **Lehre: die Schwellen
  stammen aus der Zeit vor dem Dauerläufer (Programmstart ~10 ms); über ihn kostet eine Frage ~1 ms.
  Die übrigen `KERN_AB_…` mit einer Messung nachziehen** (`hoehenfeld.KERN_AB_ARBEIT` 2 000 000,
  `vierachs_huelle.KERN_AB_ARBEIT` 500 000, `restmaterial.KERN_AB_TEILSCHRITTE` 2000).
- **Was danach am meisten bringt** (cProfile, ein Prozess; Python-Schleifen wiegen im Profil zwei- bis
  dreimal so schwer wie ohne):
  1. `raeumen_bahn._Lage.frei` mit `_Feld.ungeschnitten`/`bei` – 10,4 von 58 s in test_materialstand
     (108 513 kleine Fragen „darf das Ein-/Ausfahren hier hin“, aus `kontur_bahn._anfahrt` und
     `_seitlich`). Je Frage lohnt der Kern nicht (~95 µs in Python, ~50 µs die Leitung); es lohnt als
     Sammelfrage: alle Kandidaten eines Rings in einem Aufruf, das Feld (`frei`, `erlaubt`) im
     Dauerläufer abgelegt und mit `merke` nachgeführt. Mittlerer Umbau.
  2. `pruefstand.messen` – 33 von 61 s in test_pruefstand (316 410 Aufrufe von `Quader.schnitte`, je Satz
     einer). Nur Prüfungen, kein Fenster von Manuel; als „Rechnung 8 mit Schnitttiefe je Stück“ ein
     kleiner Umbau, der die Prüfläufe halbiert.
  3. `raeumen_bahn._last_stuecke` – 1,7 von 30 s am Testteil: Sätze in Stücke teilen, reine
     Python-Schleife. Die Sehnen der Bögen rechnen mit sin/cos (im Kern nicht Bit für Bit gleich);
     das Teilen selbst (`a + (b − a) · k / n`) ginge in numpy bitgleich – kein Kern nötig.
  4. `kollision._stelle` – 145 µs je Stelle (12 002 Sätze: 3,5 s; 100 000 Sätze: ~30 Rechensekunden,
     verteilt auf die Nebenrechner). Der Zahlenteil (Lagen der Glieder, Hüllquader, Lücken je Paar)
     ließe sich für alle Stationen vorab im Kern rechnen; die Schrittweite hängt aber an Schranken,
     die OpenCascade (`distToShape`) und die Netzschranke unterwegs setzen – das ganze Abfahren müsste
     umgebaut werden. Großer Umbau, wie schon am 2026-11-29 notiert.
  5. `einrichtblatt._minuten` (12 µs je Satz) und `reichweite`/`abfahren` (8 bzw. 32 µs je Satz):
     bei 100 000 Sätzen 1–3 s. Lohnt derzeit nicht.
- **Geht nicht in den Kern (OpenCascade):** FreeCADs Adaptiv-Kern (`_adaptiv_rechnen`, 5,8 von 30 s am
  Testteil – der größte Einzelposten), `raum_material.strahlen_stueck` (`Shape.common`, 19 von 23 s in
  test_raum_material), `tessellate`, `distToShape` in Kollision und Flanke.

**Nachtrag 2026-12-11 (P-2026-12-11-02):** Rechnung 18–24 sind dazugekommen (Tabelle in Abschnitt 2),
übernommen aus einer fremden Fassung und nachgeprüft: je Rechnung ein Vergleich gegen den Python-Weg in
`tests/test_kern.py`. Das beiliegende Programm kennt sie erst nach dem nächsten Ausliefern (Abschnitt 5);
bis dahin rechnet dort Python, ohne Startversuch. Zeiten sind dafür noch **nicht** an Manuels Abläufen
gemessen – vor jeder Aussage „x-mal schneller“ erst messen.

**Stand 0.436.0 (2026-11-29 abends) – Übergabe in Kürze.** 17 Rechnungen, alle mit Vergleich gegen den
Python-Weg in `tests/test_kern.py`, ausgeliefert für Linux und Windows. Gemessen gegen den Stand ohne Kern:
Geist 4-Achs 440 → 57 s, Geist 5-Achs 525 → 268 s, Simultan-Planung 298 → 75 s, Testteil im Assistenten
127 → 101 s, Schwenkteil 50 → 46 s. **Was übrig ist und warum es (noch) nicht im Kern ist:**
- FreeCADs Adaptiv-Kern (`raeumen_bahn.py:…weiter`) – in fast jedem Räumen der größte Posten (Testteil,
  C-Ring je ~25 Rechensekunden). Eigener Adaptiv-Kern: Manuel zweimal gefragt, „Später“ / „Noch später“.
- Kollision je Stelle (`kollision._stelle`, ~170 µs Python je Stelle): nur als ganzes Abfahren mit der
  Kinematik der Glieder im Kern sinnvoll – großer Umbau, 8–20 Rechensekunden je Lauf. Nachgemessen am
  2026-12-19 (unten, „Kollision je Stelle – gemessen, nicht in den Kern“): kein Posten für den Kern.
- `flanke_bahn._schneidet` (distToShape, 62 Rechensekunden an der Flanke): am Netz nicht entscheidbar
  (Toleranz 0,002 mm), siehe unten.
- `angestellt._normale` (distToShape je Spitze, ~14 s): am Netz facettiert, bis ~2,5° daneben –
  schlechter als heute; nicht in den Kern.
- Durchsicht (Punkt 7) gemessen: kostet kaum etwas – lohnt nicht.
- Werkzeugkataloge einlesen (erster Start, nach Code-Änderungen): Python, ein Drittel schneller gemacht
  (0.435.3), kein Kern nötig.
Neue Rechnungen nur nach einer Messung an Manuels Abläufen (Szenario + `CAMADDON_PROBEN`); vorher die
Liste oben gegenlesen.

**Erst messen, dann umziehen.** Nicht nach Gefühl ordnen: Die Messung am Geist vom 2026-10-25
(STATUS_SNAPSHOT, „Wo die Rechenzeit am Geist hingeht“) zeigt die Schrupp-Vorschau des
4-Achs-Assistenten mit gut 3100 CPU-Sekunden, davon `je_stellung_stueck` 2052 s, die
Schaftfräser-Hülle 722 s, die Halterprüfung 587 s. Was in Python nur ein paar Feld-Operationen
sind, lohnt nie (Beispiel: `restmaterial.vergleiche_quader` – gelesen, verworfen). Vor jeder
neuen Rechnung den Python-Weg lesen und mit `CAMADDON_AUFTRAEGE`/`CAMADDON_PROBEN` oder einer
Stoppuhr nachsehen, ob dort Zeit bleibt.

**Erledigt**
- Rechnung 1 – Hüllfläche je Zeile (`hoehenfeld.zeilen_stueck`).
- Rechnung 2 – Abtrag im Höhenfeld (`restmaterial.Quader.fahre_stuecke`).
- Rechnung 3 – Höhen des Netzes im Raster (`hoehenfeld.hoehen`; damit auch
  `restmaterial.teilhoehen`, `teilhoehen_kanten`).
- Rechnung 4 – Hüllfläche je Stellung, 4-Achs (`vierachs_huelle.je_stellung`): der größte
  gemessene Posten.
- Rechnung 5 – Halterprüfung (`flanke_bahn.stoesst_an`, damit `noetig_weiter`,
  `halter_an_stellen`, `vierachs_halter.pruefen`): am Geist 1,2 s statt 37,7 s, dieselben
  Stellen und Längen. Mit Kern verteilt `vierachs_halter` nicht mehr auf die Nebenrechner.

**Leitlinie (Manuel, 2026-11-29):** „es soll schon die maximale geschwindigkeit erreicht werden … wo es
sinn macht mehrere nebenrechner zu nutzen is ja gut .. nur wenn unser kern einfach effizienter ist muss
unser kern genutzt werden“. Also: Tempo zählt. Kern, wo er schneller ist; Nebenrechner, wo sie daneben
echt parallel arbeiten (OpenCascade, gleichzeitige Aufträge); nie mehr Nebenrechner, als Arbeit da ist.
Nächste Messung dazu: im Geist-Lauf je Nebenrechner mitschreiben, wie lange er arbeitet und wie viel
Speicher er braucht – dann den Pool so bauen, dass er nach Bedarf startet und wieder beendet.

**Messung am Geist (2026-11-29, `CAMADDON_AUFTRAEGE`, 4-Achs-Assistent bis „Anlegen“, 323 Rechen-
sekunden auf den Nebenrechnern):** Gewinde-Erkennung 140 s (OpenCascade schnitt den Körper aus 68 242
Dreiecksflächen, 17 s je Ebene – erledigt mit Rechnung 6), Schruppvorschau 63 s in einem einzigen
Nebenrechner, Rest nach dem Schruppen (`voxelstange.stueck`) 31 s, Werkzeugdaten vorbereiten 31 s.
Im Mittel arbeiten 3,3 Nebenrechner zugleich, höchstens 7.

**Nach Rechnung 6 und begrenztem Vorwärmen (0.424.0):** Geist 105 s (ohne Kern 440 s), höchstens 5,4 GB,
188 Rechensekunden auf den Nebenrechnern. Größte Posten jetzt: `vierachs_vorschau.schruppen` 63 s (ein
Auftrag, der längste Weg), `voxelstange.stueck` 32 s, `werkzeugkiste_datei.vorbereiten` 31 s (nur beim
ersten Start mit frischem Profil), `vierachs_bahn.zusammen_quer_kette` 11 s.

**Stand 0.425.0 (Rechnung 7, Schranke je Sektor in Rechnung 4):** Geist 82 s (ohne Kern 440 s), 5,3 GB,
119 Rechensekunden auf den Nebenrechnern. Größte Posten: `vierachs_vorschau.schruppen` 42 s (davon fast alles
Wartezeit auf Rechnung 4 – viele mittelgroße Aufrufe), `werkzeugkiste_datei.vorbereiten` 24 s (nur mit
frischem Profil, bei Nutzern zwischengespeichert), `vierachs_vorschau.schlichten` 11 s,
`vierachs_bahn.zusammen_quer_kette` 9 s.

**Stand 0.426.0:** Geist 69 s, Schruppvorschau 31 s (davon noch der größte Teil Rechnung 4 in vielen
Aufrufen), `werkzeugkiste_datei.vorbereiten` 24 s (frisches Profil), Schlichtvorschau 9 s,
`zusammen_quer_kette` 9 s. Den Kern als Dauerläufer mit zwischengespeicherten Gittern verworfen: ein Satz
Gitter braucht am Geist 275–475 MB je Prozess; stattdessen bekommen dünn besetzte Sektoren gar kein Gitter.

**Testteil 3-Achs im Assistenten „Bearbeitung“ (2026-11-29, `szenario_schritte_testteil`):** mit Kern 107 s,
ohne 127 s, längste Pause 1,4 statt 4,75 s. Rechenzeit der Nebenrechner: `raeumen_bahn.variante_rechnen` 56 s
(FreeCADs Adaptiv-Kern – nicht unser), `bearbeitung_vorschau.raeumen` 37 s, `raeumen_bahn.last_abschnitt` 37 s
(erledigt mit Rechnung 8), `freiwege.abfahren_stueck` 30 s, `raeumen_genau` 30 s. Nach Rechnung 8: 103 s.

**Simultan-Planung – erledigt mit Rechnung 15 (0.434.0):** `simultan_abtrag.deckung` (sind alle
Flächenzellen im Kugelschnitt?) kostete im Szenario `szenario_simultan_planung` rund 590 von 990
Rechensekunden in den Nebenrechnern. Jetzt im Kern, mit demselben Gitter der Kandidaten wie
`deckung_stueck` – je Zelle gleich (test_kern). Szenario 298 → 125 s, Rechensekunden 986 → 183;
test_simultan_planung 43 → 16 s, test_simultan_folge 125 → 72 s. Dabei gesehen: Die
Simultan-Referenzen (tests/golden/*simultan*) waren schon seit dem Kern in der Hüllfläche nur für
den Python-Weg gleich (Spitzen bis 0,021 mm längs, Höhe 0,0002 mm) – jetzt wie test_goldene_bahnen:
exakt ohne Kern, mit Kern gleich bis auf Toleranz. **Danach (0.435.0):** Rechnung 16 für `simultan_abtrag.fahren` (gleich bis 1 ulp) und – der größere
Posten – der Fortschritt des Planungsfensters: Er rief bei jedem Aufruf (je 256 Punkte, auch aus dem
Zwischenspeicher) `processEvents`, 22–24 Rechensekunden. Jetzt höchstens alle 0,1 s. Szenario
**298 → 75 s**, Varianten gleich, längste Fensterpause 0,78 s. **Lehre: auch Fortschritt und
processEvents in den Stichproben suchen – sie sehen aus wie Rechnen.** Übrig: `angestellt._normale`
(distToShape je Spitze, ~14 s, OpenCascade), Kollision (~20 s), Werkzeugkiste lesen nach Updates (~17 s
im Hintergrund).

**Ringgrenze mit dem ganzen Netz im Kern – verworfen (2026-11-29):** statt des Teilnetzes je Lage
(`_ueber`) das ganze, einmal abgelegte Netz – gleiche Programme, aber STL im Assistenten 122 statt 109 s:
Der Kern rechnet dann mehr Dreiecke, als das Neuablegen kostete.

**Flanke (`flanke_bahn._schneidet`) – gemessen, nicht in den Kern (2026-11-29):** 62 Rechensekunden in
`szenario_flanke_halter`, je Stelle ein distToShape gegen einen um TOLERANZ (0,002 mm) schmaleren
Zylinder. Am geflankten Wand liegt der Zylinder genau 0,002 mm weg – ein Netz entschiede nur mit einer
Toleranz darunter; sonst bliebe jede Stelle unentschieden und ginge doch an OpenCascade. Ginge nur mit
einem Abstand je Fläche (die geflankte Wand ausnehmen) – vorher prüfen, ob das die Entscheidung ändert.

**Kollision je Stelle – gemessen, offen (2026-11-29):** Am Schwenkteil 49 Paare, 14 Körper, aber
47 604 Stellen; je Stelle ~170 µs Python (Lagen der Glieder als FreeCAD-Placement, einsum über die
Paare), zusammen ~8 Rechensekunden in Nebenrechnern. Lohnt erst als ganzes Abfahren im Kern
(Kinematik der Glieder mitgeben) – großer Umbau, bisher nicht nötig.

**Kollision am Schwenkteil – erledigt mit dem Dauerläufer (0.433.0):** `netzabstand.Netz.kapseln` legt das Netz einmal im Kern ab (Rechnung 13) und fragt danach nur noch Kapseln an (Rechnung 14); vorher baute jeder Aufruf das Gitter neu. Szenario Schwenkteil 50 → 46 s, Rechensekunden 81,8 → 58,8, davon Kapseln 20,5 → 5,3 s. Gleich bis 1e-6 (test_kern).

**Kollision je Stelle – gemessen, nicht in den Kern; stattdessen Aufrufaufwand gesenkt (2026-12-19):**
Zwei Fälle mit je einer frischen `_Welt` in einem Prozess: „Kuppel“ (5-Achs simultan, G550, 14 639
Stellen, 43 Paare) und „Tasche“ (3-Achs, Beispiel-Fräse, 9929 Stellen, 37 Paare). `_stelle` geht nicht in
den Kern, weil (a) kein reiner Zahlenteil ≥ 40 % übrig ist – die Netzschranke rechnet schon in Rechnung
13/14, Hüllquader und Gliedlagen sind zusammen höchstens ~27 %, der Rest ist OpenCascade (`distToShape`,
23–30 %) und Verwaltung; (b) keine Sammelfrage möglich ist – 30–37 % der Stellen liegen zwischen den
Stationen und entstehen erst aus dem Abstand der Stelle davor; (c) eine Vorab-Schranke nur aus den
Hüllquadern 0,4–0,5 % der Stellen und 0,1 % der Zeit sparte. Teuer war der Weg zum Kern in Python, je
Kapselfrage (14 000–16 000 je Fall). Geändert, die Werte bitgleich (Prüfsumme über jede Antwort von
`_stelle`, `_netzschranke`, `_abstand` und die Befundliste vorher = nachher):

- `kern.an()` holt die Parametergruppe einmal und liest den Haken bei jedem Aufruf frisch aus ihr (vorher
  je Aufruf zwei Importe und `ParamGet`); `_im_fenster()` merkt sich die Qt-Module. Kuppel 0,26 → 0,07 s,
  Tasche 0,20 → 0,04 s. Der Haken und `CAMADDON_KERN=aus` wirken weiter beim nächsten Aufruf (test_kern).
- Die Kapseln eines Werkzeugteils liegen je Körper einmal als Felder vor (`Koerper.kapselfelder`), und
  die Netzschranke gibt sie als fertiges Feld (k, 8) durch (`Netz.kapseln(…, strecken)` →
  `kern.kapsel_strecken_abgelegt`): `Netz.kapseln` Kuppel 1,78 → 1,25 s, Tasche 0,83 → 0,42 s. Was bleibt,
  ist fast nur die Leitung zum Kern samt seiner Rechnung (Kuppel 0,84 s, Tasche 0,16 s).
- Die Lage eines Glieds wird nur neu gerechnet, wenn sich die Wege der Achsen auf seinem Pfad gegenüber
  der Stelle davor geändert haben: Kuppel 102 473 → 59 122 Lagen (0,34 → 0,24 s), Tasche 49 645 → 7490
  (0,10 → 0,03 s).

Zusammen: Kuppel 5,38 → 4,54 s (368 → 310 µs je Stelle), Tasche 2,78 → 2,26 s (280 → 227 µs). Ein Merker
für wiederholte Netzfragen ist nicht gebaut (bitgleich wiederholt: Kuppel 726 von 16 385, 0,1 s; Tasche
2623 von 11 944, 0,25 s). Messskript und Protokolle: `~/freecad_cam/wip/kern_umzug/kollision/` (nicht im Repo).

**Freiwege – erledigt mit dem Dauerläufer (0.429.0):** am Testteil 29,9 → 13,3 Rechensekunden, alle sieben
Programme Byte für Byte gleich. Der Dauerläufer hält je Python-Prozess einen Kern offen; das Feld im Kern ist
eine Kopie – wer es anders als über `feld_abtragen` ändert, muss neu ablegen (`freiwege._abfahren` lässt den
Kern fallen, sobald ein Satz in Python abgetragen wird). Das Netz für Rechnung 4 behält er seit 0.430.0 auch (nicht die Gitter): Geist 60 → 57 s, Programme gleich. Die Messung davor: 91 % davon
ist der Abtrag je Satz (`_abtragen` → `Quader.schnitte`). Ein Satz kostet in Python 0,2–2,5 ms, ein Aufruf
des Kerns schon 3,3 ms (Start, Höhenfeld 401 × 301 hin und zurück) – je Satz lohnt der Kern nicht. Zwei Wege:
(a) der Kern als Dauerläufer, der das Höhenfeld behält (Anfragen „abtragen“, „ist der Weg frei“ an das
gehaltene Feld; nur kleine Daten je Satz), oder (b) das ganze `_abfahren` samt `_unten_bleiben`,
`_tiefer_im_eilgang`, `_eilgang_nicht_hinein`, `_daneben_hinab` in den Kern – viel Logik, die die Bahn
ändert. (a) zuerst; dabei auch die Hüllfläche je Stellung prüfen (Netz behalten, nicht die Gitter – die
brauchen 275–475 MB).

**Stand 0.431.0 – was sich in Manuels Abläufen noch lohnt (Stichproben 2026-11-29, Geist im
4-Achs-Assistenten und Testteil im Assistenten „Bearbeitung“):** Kollision (`kollision.py`), Hinterschnitt
und Abstandsrechnung kommen nicht nennenswert vor (0,2 s), die Abfragen am Materialstand 2,5 s am Testteil.
Punkt 4 (Rest) und 6 lohnen derzeit nicht. Der größte verbleibende Posten ist FreeCADs Adaptiv-Kern
(Punkt 10, Manuel: „später“). Vor jedem weiteren Umzug an einem neuen Teil oder Ablauf messen
(`CAMADDON_PROBEN`, `CAMADDON_AUFTRAEGE`, `CAMADDON_KERN_MITSCHRIFT`) – etwa 3+2 (`raum_material.py`),
Simultan, Prüffenster (`restmaterial.teilradien`, braucht `nur_vorne`).

**Geist an der 5-Achs-Fräse (`szenario_geist_fuenfachs`, 2026-11-29):** 525 s → 268 s (0.432.0). Gefunden
mit Stichproben: `ringgrenze.Nachrechner.hoehe` rief `je_stellung_stueck` am Kern vorbei (über 700
Rechensekunden) – jetzt über `_je_stellung_im_kern`. Dazu Fensterpausen ohne Kern-Bezug behoben: Schleifen
über alle 68 242 Dreiecksflächen (`schlichten3d_bahn.laengsrichtung` mit getElement je Name: dreimal 19 s;
`hobeln_bahn._nuten`, `ringnut_bahn._waende`, `schraege_bohrung_bahn._erkennen`: 3–4 s je Vorschau) – bei
STL-Körpern sofort zurück, sonst `formteile.flaechen`. **Lehre: Aufrufe von `je_stellung_stueck`,
`zeilen_stueck` u. Ä. außerhalb von vierachs_huelle/hoehenfeld umgehen den Kern – mit grep suchen.**

**Als Nächstes, in dieser Reihenfolge**

   Gemessen an der Rechnung selbst (Geist, 200 000 Stellungen in 20 000 Richtungen – der Fall
   der Schrupp-Vorschau, wenige Stellungen je Richtung): Schaft Ø 12 2,0 s statt 20,6 s mit
   24 Nebenrechnern, Kugel 1,1 statt 9,2 s, Torus 1,9 statt 24,9 s. Bei nur 360 Richtungen
   2- bis 3-mal schneller. Der erste Wurf (Index nur längs) war bloß 1,7-mal schneller –
   erst der Index je Richtungssektor brachte es. **Lehre: nach dem Umzug immer messen.**

1. ~~**Rechnung 4 im Fenster messen**~~ – **erledigt 2026-11-29 (0.421.0):**
   `szenario_vierachs_stl` (Geist bis „Anlegen“) mit Kern 217 s, ohne 440 s; Schruppen Satz für
   Satz gleich, Schlichten 1–3 von 93 000 Sätzen anders. Dabei gefunden und behoben:
   (a) der Kern war in Nebenrechnern aus – der 4-Achs-Assistent rechnet seine Vorschau dort,
   also lief Rechnung 4 dort nie; (b) der Pool startete 24 Nebenrechner und sprengte 10 und
   14 GB (vier Meldungen bei Manuel) – jetzt höchstens so viele, wie mit je 2 GB in den freien
   Speicher passen (`nebenrechner.ARBEITER_PLATZ`); (c) der Aufruf des Kerns hielt das Fenster
   an (7 × 3,2 s) – jetzt liest ein Hilfsfaden, das Fenster zeichnet weiter (`kern._ausfuehren`).
   **Den Geist nur so laufen lassen:** allein, `SPEICHER=14G`, daneben
   `sh ~/freecad_cam/wip/pruefhelfer/aufpasser.sh 13000 &` (beendet den eigenen Lauf, bevor der
   Kernel es tut – sonst bekommt Manuel eine Meldung). Spitze zuletzt 8,6 GB.
2. ~~**Schaftfräser-Hülle rundum**~~ und 3. ~~**die übrigen Hüllflächen rundum**~~ – erledigt
   2026-11-29 (0.423.0): `schaftfraeser` (ohne `nur_vorne`), `je_winkel`, `je_versatz` gehen über
   `vierachs_huelle._raster_im_kern` an Rechnung 4. Geist bis „Anlegen“ 207 → 118 s (ohne Kern
   440 s). Schruppbahn mit und ohne Kern: gleich viele Sätze, gleicher Weg; übereinandergelegt
   99,9 % unter 0,6 µm, an 12 von 110 000 Sätzen bis 0,06 mm (11 davon mit Kern höher, einer
   0,011 mm tiefer – unter der Netztoleranz, im Aufmaß). Offen: `nur_vorne` (Prüffenster,
   `restmaterial.teilradien`) braucht im Kern einen Filter „nur Elemente vor der Achse“.
4. ~~**Halterprüfung**~~ – erledigt (Rechnung 5); die übrigen Aufrufer von
   `netzabstand.Netz.kapseln` (`kollision.py`, `hinterschnitt_bahn.py`) gehen seit 0.433.0 über
   Rechnung 13/14 im Dauerläufer (`Netz._kapseln_im_kern`, ab 2000 Dreiecken).
5. **Rest der Stange** – `restmaterial.Stange.schnitte` (Raster a × φ) und `raum_material.py`
   (räumlicher Rest für 3+2): das Gegenstück zu Rechnung 2 rundum. **Gemessen 2026-11-29: am Geist
   über alle Prozesse etwa 2,5 s – lohnt den Umzug derzeit nicht.** `raum_material.py` nicht gemessen
   (kein 3+2-Szenario im Zeitvergleich); vorher messen.
6. **Abfragen am Feld** – `materialstand.Materialstand.hoechste_bei`, `maske_um_punkte`,
   `trifft`: viele kleine Fragen je Bahnpunkt. Nur wenn die Messung zeigt, dass sie Zeit
   kosten; dann als eine Sammel-Rechnung („für diese Punkte und Radien: höchstes Material“),
   nie ein Programmstart je Frage.
7. ~~**Luft im Vorschub, Eilgang im Material**~~ – gemessen 2026-11-29 (`szenario_durchsicht` am
   Testteil): die Durchsicht selbst kostet kaum etwas, die Zeit liegt im Räumen davor. Lohnt nicht.

**Später, eigene Vorhaben**
8. *Höhenschnitt (Waterline)* aus der Hüllfläche – das Addon braucht ihn heute nicht; er
   wäre für FreeCAD selbst das Gegenstück zu „3D Surface/Waterline“.
9. *Programme nachrechnen* – was die Prüfer der Postprozessoren in Python taten (NC-Text →
   Bahn → Vergleich mit dem Job). Als Rechnung im Kern gäbe es das Speicherproblem nicht.
10. *Eigener Adaptiv-Kern* – am 11.11.2026 als mögliches späteres Vorhaben eingeordnet; am
    2026-11-29 gefragt (er bestimmt jetzt den Takt am Testteil), Antwort: **„Später“** – am 2026-11-29 abends erneut gefragt (er bestimmt jetzt den Takt an Testteil und C-Ring, je ~25 Rechensekunden): **„Noch später“** – erst die
    übrigen Rechnungen (Freiwege, 3D-Schlichten, Kollision). Nicht ohne ein neues Ja beginnen.

**Dazu, unabhängig von den Rechnungen**
- ~~Der Kern als **Dauerläufer**~~ – gebaut (0.429.0): `cam-kernel --serve`, je Python-Prozess einer;
  behält Felder (Rechnung 9/10) und Netze (11–14), beantwortet auch jede zustandslose Rechnung –
  für viele kleine Fragen (Rechnung 17) den Dauerläufer nehmen, nicht je Frage ein Programm starten.
- ~~Haken „Rechenkern benutzen“ im Einstellungsfenster~~ – erledigt (0.431.0): oben in der Gruppe
  „Rechnen“, vorbelegt an, Erklärung im Tooltip; `szenario_erster_start` und Bild angesehen.
- Die Nebenrechner bleiben für alles mit OpenCascade. Wo eine Rechnung ganz in den Kern
  gezogen ist und gemessen schneller läuft, darf der verteilte Python-Weg dahinter stehen
  bleiben (Rückfall) – nicht ausbauen.

---

## 8. Stolpersteine, die schon gefunden sind

- **Raster genau auf Kanten:** Liegt eine Station genau einen Radius neben einer Wand, sind
  sich sogar die Python-Wege untereinander nicht einig (Rundung). Vergleichsprüfungen legen
  ihr Raster deshalb schief zu den Kanten; für den Gleichstand selbst gilt Grundsatz 3.
- **Python liest die Stirn aus einer Tabelle** (`restmaterial._hoehe`, 4096 Stücke): an der
  hohlen Kehle des Radienfräsers bis 0,03 mm neben der genauen Form. Der Kern rechnet genau;
  die Prüfung vergleicht ihn dort gegen `Form.hoehe`, nicht gegen die Tabelle.
- **Hüllfläche braucht ein konvexes Profil** (`Form.aussen()`), der Abtrag die wahre Form
  (mit hohlen Stücken). `kern._profil(form, huelle=…)` unterscheidet das.
- **Die Hüllfläche des Kerns hebt das Netz nicht an.** Python hebt es über 0
  (`_UEBER_NULL`), weil seine Rechnung nur über 0 zählt; der Kern braucht das nicht.
- **Rechnung 4 und Python sind sich an Rändern nicht immer einig** (genau ein Radius neben einer
  Kante): Die Prüfung verlangt deshalb „kein Treffer nur in Python“ und lässt einzelne Treffer
  nur im Kern zu (Grundsatz 3) – nie umgekehrt.
- **Referenzbahnen gelten für den Python-Weg** (`tests/test_goldene_bahnen.py` schaltet den Kern
  aus): Rechnung 4 weicht höchstens 0,007 µm ab, aber schon das lässt beim Runden auf 1 µm
  einen Punkt kippen. Dahinter prüft die Datei „mit Kern ≈ ohne Kern“ (Punktzahl, Weg, Radien).
  So bei jeder neuen Rechnung vorgehen, die eine bitgenaue Referenz berührt – die Referenz
  nicht neu schreiben.
- **Fenster nie anhalten:** Ein Aufruf des Kerns aus dem Hauptfaden des Fensters wartet in
  `kern._ausfuehren` mit `ereignisse_ohne_eingaben` – neue Zugänge (Dauerläufer o. Ä.) müssen
  das genauso tun. Prüfen mit `pausen.txt` eines Szenarios.
- **Der Kern muss auch im Nebenrechner laufen:** Viele Fenster rechnen ihre Vorschau als Auftrag
  in einem Nebenrechner. Eine Einhängung, die dort abschaltet, wirkt dort nie.
- **Python gibt bei vielen Paaren auf:** `netzabstand.Netz.kapseln` sagt bei mehr als
  `PAARE_HOECHSTENS` Paaren „nichts entschieden“ (zählt als frei). Der Kern entscheidet dort
  wirklich – an großen Netzen kann er also mehr Anstöße finden als Python. Das ist gewollt
  (sichere Seite); in Vergleichsprüfungen kleine Körper nehmen, sonst passt der Vergleich nicht.
- **Prüfungen nach Kernänderungen:** Referenzen (`tests/golden/*`, auch die Simultan-Referenzen)
  gelten für den Python-Weg; mit Kern „gleich bis auf Toleranz“. Und am Tagesende ein voller
  Szenario-Lauf (`voll_szenarien_w.sh`, über die Wache) – drei Tage ohne ihn ließen am 29.11.
  15 Szenarien rot werden, darunter zwei Fehler am Teil.
- **Gleichstand an der Stange (Rechnung 24):** Berührt die Kugel einen Strahl gerade so, entscheidet
  die Reihenfolge der Rechnung (`r² − d² − quer²` gegen `r² − quer² − d²`) über „trifft“ oder „trifft
  nicht“ – das waren 3 mm Unterschied am Rest. Der Kern rechnet in der Reihenfolge von Python
  (`bar_stock.rs`, Prüfung `ball_that_only_touches_a_ray_leaves_it`). Ebenso beim Netz aus Höhen
  (Rechnung 23): Ebenen erst runden, dann vergleichen, wie `fertigteil.netz_aus_hoehen`.
- **Keine geschlossene Formel statt der Suche, ohne Beweis der Gleichheit:** Eine Abkürzung für die
  Kugel in Rechnung 4 wich an Gleichständen bis 0,008 mm von der bisherigen Suche ab und ist wieder
  heraus. Alt gegen neu muss für Rechnung 1 und 4 auf 1e-12 gleich bleiben.
- **Eine Anfrage darf den Kern nicht aufhängen:** Die Zahl der Teilschritte kommt aus der Anfrage.
  Rechnung 2, 7, 8, 10, 21, 24 und 36 zählen sie vorher und lehnen über `stock::MAX_SUBSTEPS` (1e8) mit
  einer Fehlerantwort ab; gerechnet wird in Blöcken, der Speicher wächst nicht mit der Anfrage.
  Neue Abtrag-Rechnungen genauso bauen. Rechnung 16 hat die Grenze noch nicht.
- **Pythons `sum()` ist seit 3.12 eine ausgeglichene Summe (Neumaier):** `sum([0.1] * 10)` ist dort
  genau 1,0, davor 0,9999999999999999. Wo eine Schwelle an einer solchen Summe hängt (das Fenster der
  Last: `weg − erstes >= LAST_FENSTER` bei gleich langen Stücken), entscheidet das letzte Bit über ein
  Stück mehr oder weniger. Rechnung 25 summiert deshalb genau wie das Python, das sie ruft
  (`kern.summe_gleicht_aus()` fragt es am Ergebnis, nicht an der Versionsnummer), und die Längen misst
  weiter `math.dist` in Python. Eine Rechnung mit solchen Gleichständen ohne Toleranz vergleichen.
- **Zahlen aus cProfile sind keine Uhrzeiten:** Reine Python-Schleifen wiegen unter dem Profiler zwei-
  bis dreimal so schwer (Rechnung 25: 2,25 s im Profil gespart, 0,5 s auf der Uhr). Den Gewinn an der
  ganzen Prüfung ohne Profiler messen.
- **Antwort ohne Kopie nur, wenn sie ausgerichtet liegt:** Die Zahlen beginnen 28 Bytes hinter dem
  Anfang der Antwort – das ist nie durch 8 teilbar. `kern._Dauerlaeufer._lesen` legt die Antwort
  deshalb mit `_VORLAUF` (4 Bytes) in den Puffer, und `kern._zahlen` kopiert, falls das Feld doch
  nicht ausgerichtet oder nicht beschreibbar ist.
- **Start scheitert → für die Sitzung abgemeldet:** Lässt sich das Programm nicht starten (OSError,
  Rückgabe ≠ 0, Ende vor der ersten Antwort – etwa ein Virenscanner), meldet `kern._abmelden` es
  ab: `bereit()` ist dann falsch, die Aufrufer verteilen wieder auf die Nebenrechner, eine Warnung
  nennt die Datei. Eine Fehlerantwort des Kerns (Status 1) ist **kein** gescheiterter Start.
- **SIGPIPE in FreeCAD:** FreeCADs Python lässt SIGPIPE auf „beenden“ – ein Schreiben an einen
  schon beendeten Kern beendete FreeCAD kommentarlos (Rückgabe 141, gemessen mit freecadcmd).
  `kern._leitung_darf_enden` stellt es vor dem ersten Start auf „überhören“.
- **Programmstart:** rund 10 ms – nur noch für Rechnungen mit eigener Fadenzahl. Über den Dauerläufer
  kostet ein Aufruf 0,02–0,03 ms **plus die Daten**, die hin- und zurückgehen (ein Netz 0,13 µs je
  Dreieck, ein Höhenfeld 7 µs je 1000 Zellen). Eine Schwelle gehört deshalb an das, was Python kostet,
  im Verhältnis zu dem, was jedes Mal über die Leitung muss (Nachtrag P-2026-12-12-03 in Abschnitt 7) –
  und weiter: nie in einer Schleife je Punkt aufrufen.
- **Ausführ-Recht:** aus einem Zip entpackt fehlt es unter Linux; `kern.pfad()` setzt es.
- **Windows:** bisher nur unter Wine gelaufen. Offen: echtes Windows, Virenscanner, Start
  aus FreeCAD heraus ohne aufblitzendes Fenster (`CREATE_NO_WINDOW` ist gesetzt).

---

## 9. Wie Manuel davon erfährt

- An kleinen Teilen merkt er nichts. Zeigen heißt: am Geist oder einem großen Teil die Zeit
  im Fenster messen (Szenario, `pausen.txt`) und ihm Zahl und Bild schicken.
- Keine Fragen zu Rechendetails. Fragen nur, wenn sich für ihn etwas ändert: ein neuer
  Haken, ein anderes Ergebnis, ein System, das nicht mehr geht.
- Nichts nach außen ohne sein Ja. Das gilt auch für Hinweise an FreeCAD, dass es den Kern
  gibt.
