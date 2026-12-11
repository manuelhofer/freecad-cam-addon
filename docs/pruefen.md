# Prüfen – die Einzelheiten

Die Langfassung zu Abschnitt 5 der [Arbeitsregeln](arbeitsregeln.md): Zahlen, Befehle und die
Anlässe, aus denen jede Regel entstanden ist. **Keine Startlektüre** – aufschlagen, bevor du einen
Lauf startest, den du so noch nicht gestartet hast, eine Prüfung schreibst oder eine Referenz neu
schreibst. (Bis 2026-12-11 stand das alles in den Arbeitsregeln selbst; unverändert hierher
verschoben, P-2026-12-11-01.)

- **Eigene Testprofile:** Vor jedem FreeCAD-Test den Profilordner anlegen und mit
  `FREECAD_USER_HOME` übergeben. FreeCAD ignoriert einen fehlenden Ordner und verwendet
  dann das persönliche Profil. Vor Beispieldaten-Schreibvorgängen muss
  `FreeCAD.getUserAppDataDir()` mit dem Testordner übereinstimmen. Der Prüfläufer legt ein
  vorhandenes temporäres Profil an; persönliche Werkzeugbibliotheken sind keine Testdaten.
- **Einheitlich und ohne Befund:** `black .` formatiert, `ruff check .` meldet
  nichts (Einstellungen in `pyproject.toml`, wie bei FreeCAD: Zeilenlänge
  100). Ein `# noqa` braucht eine Begründung in derselben Zeile.
  `scripts/alle_tests.sh` prüft das als Erstes.
- **Nur prüfen, was nötig ist – und wenig.** Jeder Lauf kostet Rechenzeit
  und Strom (Manuel, P-2026-09-25-42), und das Warten auf den Push kostet
  Manuel Zeit. Welche Prüfungen nötig sind, entscheidet der Assistent (Manuel,
  2026-09-30: „wenn DU sie für nötig hältst … Ich persönlich benötige keine
  Tests solange alles funktioniert“; 2026-10-01: „Und weniger testest mehr
  Produktivität...“). Deshalb:
  - Vor einem Push läuft **die eine Prüfdatei zum geänderten Teil** und, wenn
    Manuel ein Bild sehen soll, **das eine Szenario** dazu – in Manuels
    FreeCAD-Version (derzeit der Wochen-Build 26.3 RC1), nicht noch einmal in der
    stabilen. Die stabile nur, wenn die Änderung eine FreeCAD-Schnittstelle trifft,
    die dort anders ist (Postprozessoren, CAM-Objekte, Assembly, OpenCascade). Minuten,
    nicht mehr; auf nichts warten, was im Hintergrund läuft – weiterbauen. Einen vollen
    Lauf nur in Manuels Version (Manuel, 2026-10-12: „warum denn schon wieder testen auf
    1.1.4, das machst du schon die ganze Zeit?“).
  - Der **volle Lauf** `scripts/alle_tests.sh` (beide Versionen) ist die
    Ausnahme: vor einem Stand, den Manuel ausprobieren soll, nach vielen
    Änderungen am gemeinsamen Kern (`maschine`, `kette`, `kinematik`,
    `reichweite`, `abfahren`, `kollision`, `werkzeuge`, `vierachs_huelle`,
    `vierachs_bahn`, `restmaterial`), bei einer neuen FreeCAD-Version – höchstens
    einmal am Tag, im Hintergrund, nach dem Push; was er findet, wird sofort
    behoben. Nicht nach jedem Patch. In einer frischen Cloud-Sitzung vorher
    einmal `scripts/testumgebung_einrichten.sh`.
  - Solange `scripts/alle_tests.sh` läuft, startet nichts anderes FreeCAD –
    auch kein kurzer Versuch mit `freecadcmd`. FreeCAD sperrt beim Schreiben
    von `user.cfg` eine Datei in `/tmp`, deren Name nur die Sekunde trägt
    (`user.<Unix-Zeit>.cfg.lock`). Starten zwei FreeCAD in derselben Sekunde,
    schreibt eines seine Einstellungen nicht („Failed to access file for
    writing“), und etwa `szenario_erster_start` scheitert – mit dem Code hat
    das nichts zu tun, der Lauf zählt trotzdem nicht (P-2026-09-27-33).
  - Reine Doku-Änderungen brauchen keinen Testlauf.
  - **So schlank wie möglich, so groß wie nötig** (Manuel, 2026-10-09: „generell
    hast du ja immer die Aufgabe die Tests so schlank wie möglich und so groß
    wie nötig zu halten“ – Anlass: ein Referenztest von Codex, der das ganze
    Freiformbeispiel nachrechnet, 30 bis 45 Minuten läuft und 7,5 GB braucht).
    Das gilt für jeden Assistenten, Claude wie Codex:
    - Eine Prüfdatei belegt **eine** Sache an der **kleinsten Geometrie, die sie
      zeigt** – eine Kuppel 20 × 16 statt des Freiformbeispiels, eine Variante
      statt 60, eine Ebene mit zwei Zeilen statt eines ganzen Teils. Richtwert:
      **fünf Minuten** auf Manuels Rechner, ein Szenario ebenso.
    - Ein Referenztest rechnet **nur die Gewinnervariante** nach und zählt die
      Abweisungen mit ihrem Grund; der volle Vergleich eines Beispiels ist
      `beispiele/<name>/pruefen.py`, von Hand gestartet, keine Prüfung.
    - Länger als der Richtwert nur mit Begründung im Docstring der Prüfung und
      im Verlaufseintrag – „damit alles geprüft ist“ ist keine. Lieber eine
      zweite kleine Prüfung als eine große.
    - So kamen `test_simultan_planung` (30 min) und `test_simultan_gesamt`
      (70 min) am 2026-10-09 auf die Kuppel 20 × 16 (je unter drei Minuten,
      P-2026-10-09-10); das Freiformbeispiel rechnet nur noch, wer es von Hand
      verlangt (`SIMULTAN_TEST_FORM=freiform`). Die Rechenzeit im Betrieb
      selbst gehört kleiner (Manuel, 2026-10-09: „Wir müssen auch noch schauen,
      dass die Rechenzeit im Betrieb weniger wird … oder eben mehr CPUs zum
      Rechnen verwendet werden“; Spezifikation Strategien, 16.5; seit
      P-2026-10-09-07 rechnen die Nebenrechner auf allen Kernen).
  - **So viel wie nötig – die Entscheidung liegt beim Assistenten** (Manuel,
    2026-10-03: „es schaut von hier aus nach SEHR viel Testen aus … ob das
    nötig ist oder nicht, musst dennoch du entscheiden, du bist ja derjenige,
    der eine Antwort auf eine Frage braucht … wenn es nötig ist, etwas zu
    testen, dann sollte das nicht verboten werden“): Kein Verbot, keine
    Obergrenze. Die Regel oben bleibt (die eine Prüfdatei, das eine Szenario,
    nichts Volles, nichts im Hintergrund); jeder weitere Lauf braucht eine
    Frage, die nur er beantwortet – eine Zahl für einen Bericht ist keine,
    ein Szenario zu einem nur nebenbei angepassten Teil meist auch nicht.
    Am 2026-10-03 früh waren es für einen Patch ein Messlauf, vier Prüfläufe
    und zwei Szenarien – das war Manuels Anlass, es anzusprechen.
  - **Am Bahn-Kern geändert: die Referenzprüfungen gehören zur „einen Prüfdatei“.** Wer
    `raeumen_bahn.py`, `schruppen3d_bahn.py`, `materialstand.py` oder `freiwege.py` ändert, lässt
    neben der Prüfdatei zum Teil auch `test_testteil`, `test_goldene_bahnen`, `test_pruefstand`,
    `test_simultan_planung` und `test_simultan_folge` laufen (zusammen etwa fünf Minuten) – an
    ihnen hängen Bahnen, die die eigene Prüfdatei nicht sieht. Zweimal blieb sonst eine
    Verschlechterung liegen: im Oktober acht rote Prüfdateien fünf Tage lang (P-2026-10-23-13),
    am 2026-11-13 die Folge Schruppen + Simultanschlichten mit 80 statt 49 s einen halben Tag
    (P-2026-11-13-13). **Vor dem Neuschreiben einer Referenz die Zeit im Diff ansehen:** Die
    Schalter (`GOLDENE_BAHNEN_SCHREIBEN`, `FOLGE_GOLDEN_SCHREIBEN`) überspringen die Zeitprüfung –
    wer blind schreibt, macht die Verschlechterung zur Referenz. Die Freiform-Varianten
    (`SIMULTAN_TEST_FORM=freiform`, je 4 bis 8 min, 12 GB) laufen nur von Hand; nach größeren
    Änderungen am 3D-Schlichten oder Simultan einmal nachziehen.
  - **Jeder Lauf mit Speicherdeckel** (Manuels Rechner, Linux mit systemd):
    `systemd-run --user --scope -q -p MemoryMax=16G -p MemorySwapMax=0 freecadcmd …`
    – so auch Szenarien und eigene Versuchsskripte. Wächst ein Lauf aus dem
    Ruder, beendet der Kernel nur ihn (exit 137). Ohne Deckel fraß am
    2026-10-02 ein Versuchsskript 32 GB RAM und 25 GB Swap, und `systemd-oomd`
    beendete die ganze Claude-Sitzung samt FreeCAD. Ein Lauf am Testteil
    braucht 222 MB, der Deckel bremst nichts.
  - **Nie viele Läufe zugleich – der Deckel je Lauf schützt die Summe nicht.** Am 2026-11-28
    startete ein Agent rund 57 Prüfläufe gleichzeitig (jeder mit 24 Nebenrechnern, 1419
    FreeCAD-Prozesse); jeder blieb unter seinem Deckel, zusammen liefen RAM und Auslagerung
    voll, und `systemd-oomd` beendete fünfmal die ganze Sitzung. Auf Manuels Rechner erzwingt
    das seitdem eine Wache (`~/freecad_cam/wip/pruefhelfer/wache.sh`, in die Starter des
    Wochen-Builds eingebaut): höchstens drei Läufe auf dem ganzen Rechner, weitere warten;
    alle zusammen in einer Gruppe mit 18 GB und ohne Auslagerung. Wer FreeCAD anders startet
    (Release in `/usr/bin`, selbst gebaut), stellt `sh …/wache.sh` davor. „Alle Kerne nutzen“
    heißt Nebenrechner je Lauf, nicht viele Läufe: in keinem Auftrag an Agenten
    „gleichzeitig starten“ fordern, sondern „höchstens zwei eigene Läufe zugleich, keine
    Schleife mit `&`“.
  - **Werkzeugwege mit Manuels Standardfräser** (Manuel, 2026-10-01: „generell
    sollte dann jede Strategie und Szenario mit diesem Fräser und den Werten
    gerechnet und geprüft werden, wenn es um Werkzeugwege geht“): Jede
    Strategie, jede Prüfung und jedes Szenario, das Werkzeugwege rechnet, nimmt
    `werkzeuge.standardwerkzeug()` – VHM Ø 12, ae 1,5 mm, ap 25, fz 0,1,
    vc 85 m/min, Rampe 3° (der Einsatz Schruppen; Planen seit P-2026-10-02-54 mit
    ae 8,4, ap 1,2, fz 0,07 – der Prüfstand fährt auch das Planfräsen mit
    Manuels Werten) – und die festen Vorgaben für die Zeit (Eilgang
    10 m/min, Beschleunigung 1 m/s², `export.VORGABE_…`). So sind die Zeiten
    aller Strategien vergleichbar (Spezifikation Strategien, Abschnitt 11),
    und was mit diesem Fräser nicht passt, fällt in der Prüfung auf (das
    Einfahren der Kontur, P-2026-10-01-23). Ein anderes Werkzeug nur, wo die
    Prüfung genau das braucht (Kugelfräser als falsches Werkzeug, Bohrer).
    Der Fräser ist dabei nur der Maßstab – das Ziel steht in der
    Spezifikation Strategien, Grundsatz 0: Für das gewählte Werkzeug den
    schnellsten Weg rechnen, zwischen den Strategien die schnellste nehmen.
  - **Der Prüfstand für Werkzeugwege** (`tests/test_pruefstand.py`,
    `camaddon/pruefstand.py`; Manuel, 2026-10-01: „die Werkzeugwege müssen
    sinnvoll sein und immer zum kürzesten Bearbeitungsergebnis führen, bei egal
    welcher Strategie … Finde einen Weg, das sicherzustellen“): Vor jedem Push,
    der eine Bahn ändert (`planfraesen_bahn`, `raeumen_bahn`, `kontur_bahn`,
    `bahn`, `hoehenfeld`, `fahrzeit`), läuft er zusätzlich zur Prüfdatei des
    Teils. Er rechnet jede 2,5D-Strategie in jeder Variante mit dem
    Standardfräser an den Maßstabsteilen und fährt sie im Quader ab: nirgends
    ins Teil, nichts stehen geblieben, im Eilgang nichts abgetragen, nicht zu
    viel Luft; jede Strategie nimmt ihre schnellste Variante; und keine Bahn
    wird langsamer als ihre Bestmarke (`tests/bestmarken.json`; mit dem
    Adaptiv-Kern von 26.3 `tests/bestmarken_26.json`, P-2026-10-10-43). Wird eine
    Bahn mit Absicht anders (schneller, oder ein Fehler behoben), schreibt
    `BESTMARKEN_SCHREIBEN=1` die Bestmarken neu, und der Verlauf sagt, warum.
    Eine neue Strategie bekommt ihre Zeilen im Prüfstand, bevor sie in den
    Vorschlag kommt.
- **Neue Prüfungen** gibt es für behobene Fehler, damit sie nicht
  wiederkommen, und für neue Funktionen. Reines Aufräumen braucht keine
  neuen, das decken die vorhandenen ab. Was sich ohne Oberfläche prüfen
  lässt, prüft eine Datei unter `tests/` mit `FreeCADCmd`. Bei einem
  behobenen Fehler zeigt eine Gegenprobe einmal, dass die Prüfung mit dem
  alten Code fehlschlägt.
- Gibt es eine Funktion in einer Version nicht, meldet die Prüfung
  `UEBERSPRUNGEN <datei>: Grund` statt `OK` – nur dafür, nie um einen Fehler
  zu verstecken. Das Szenario prüft in dieser Version stattdessen die
  Erklärung, die der Benutzer sieht.
- Eine **neue Oberfläche** bekommt ein **Szenario** unter `tests/gui/`, das
  sie in einer unsichtbaren FreeCAD-Oberfläche durchklickt und prüft
  (`scripts/oberflaeche_testen.sh`). Ändert sich eine Oberfläche sichtbar,
  gehört ein Screenshot in die Rückmeldung an Manuel. Ein Szenario scheitert
  auch an einer Ausnahme, die FreeCAD sonst nur in den Bericht druckt – etwa in
  einem Slot beim Umschalten eines Hakens (P-2026-09-30-17).
- **Im Chat** genügt „Tests grün“; Einzelheiten nur, wenn etwas auffällt.
- Die Oberfläche prüft **Manuel** in FreeCAD. Der Patch nennt ihm den Klickweg
  aus dem Akzeptanzkriterium. Gilt er erst nach seiner Rückmeldung als getestet,
  steht das so im Verlauf.
- Auf **Meldungsfreiheit** achten: keine Fehler oder Warnungen im
  Report-Fenster bzw. der Python-Konsole von FreeCAD beim Laden des Addons.


**Jede Bahn ansehen wie ein Fräser (seit 0.404.0).** Zahlen wie Rest, Kollision und Zeit reichen nicht
(Manuel, 2026-11-28: „muss ich das nun bei jedem teil … bei jedem generierten werkzeugweg … nachschauen????
… sowas habe ich gehofft das du direkt erkennst und behebst“). Bei jedem durchgespielten Teil läuft die
Durchsicht mit: `from camaddon import durchsicht; durchsicht.dokument_ansehen(doc, ordner)` im Szenario,
oder ohne Oberfläche `DS_JOB=<job.FCStd> DS_AUS=<ordner> freecadcmd scripts/durchsicht.py`, oder das
allgemeine `tests/gui/szenario_durchsicht.py` (TEIL=…). Sie schreibt je Operation Kennzahlen (unnötiges
Abheben, Luft im Vorschub, Eilgang oder Freivorschub im Material, Kehren, Gegenlauf, senkrecht ins Volle)
und ein Bild von oben, vorn und der Seite; „AUFFÄLLIG“ steht, wo eine Schwelle (`durchsicht.SCHWELLEN`)
überschritten ist. Die Bilder selbst ansehen – und was unnötig ist, gleich beheben, nicht zeigen und warten.
