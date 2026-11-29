# Arbeitsregeln

Wie in diesem Projekt gearbeitet wird – unabhängig davon, welches Werkzeug oder
Modell gerade eingesetzt wird. Diese Datei gilt für **jede** Änderung.

---

## 0. Verhandelbar ist alles davon

Jede Regel hier ist besprechbar – sie steht nicht da, weil sie unantastbar
wäre, sondern weil sie sich bewährt hat. Steht eine im Weg oder ist sie falsch:
**sagen**, mit Begründung. Was nicht geht, ist Stillschweigen in beide
Richtungen: eine Regel kommentarlos umgehen, oder ihr sehenden Auges in ein
schlechtes Ergebnis folgen. Geändert wird sie als eigener Patch mit Begründung
im Verlauf.

Das gilt für den ganzen Arbeitsweg, nicht nur für diese Liste: Was am Ablauf
stört, wird **angesprochen**, nicht ausgehalten.

**Entscheidungen kommen als Auswahl.** Was zu entscheiden ist – ein Umfang, ein
Standardwert, der Aufbau eines Dialogs, die Reihenfolge zweier Wege –, wird als
Frage mit **Optionen** gestellt, je mit einem Satz dazu, was die Option bedeutet
und was sie kostet, und mit einer Empfehlung. Nicht als Fließtext in einem Plan.
Die Freigabe eines Vorhabens ist **keine** Zustimmung zu einer Vorgabe, die
darin mitgelaufen ist.

**Fragen nur, wenn die Antwort etwas ändert.** Was durch die drei Festlegungen
in `CHATSTART.md` schon entschieden ist (stabile Version und Wochen-Build, jedes
Betriebssystem, keine bestimmte Maschine), wird nicht noch einmal gefragt.

**Offene Fragen stehen in [OFFENE_FRAGEN.md](OFFENE_FRAGEN.md)** (Manuel, 2026-10-10). Was
nur Manuel beantworten kann – eine Entscheidung, etwas, das nur sein FreeCAD oder seine Maschine
zeigt, der Stand eines Teils bei ihm –, kommt dort hinein: mit Datum, mit dem Grund, warum der
Assistent es nicht selbst beantwortet, und mit dem, was die Antwort ändert. Beantwortet: raus
aus der Datei, die Antwort in Verlauf oder Spezifikation. Keine Prüfläufe, um einer solchen
Frage auszuweichen: 13 Minuten Szenario für eine Komma-Frage waren Zeit, die eine Zeile in der
Datei gekostet hätte.

## 1. Wann überhaupt gearbeitet wird

Ob gerade gearbeitet wird, entscheidet der **Projektstatus** in
[STATUS_SNAPSHOT.md](STATUS_SNAPSHOT.md).

Ein Wunsch wird **zuerst beschrieben**, bevor er gebaut wird: was heute stört,
wie es sein soll, woran man erkennt, dass es fertig ist. Bei einer Änderung an
der Oberfläche gehört eine Skizze dazu – ein Screenshot mit Markierungen oder
ein ASCII-Entwurf des Dialogs reicht.

## 2. Vor der Änderung: Pre-Flight-Gate (Pflicht)

1. **Lesen:** die drei Immer-Zeilen und die passende Themenzeile aus der
   Lesekarte in `CHATSTART.md` – nicht mehr.
2. **Duplicate-Check:** Prüfen, ob das Ziel schon erledigt ist – im Verlauf
   **und** im Git-Verlauf (`git log --oneline`, `git log -S"<begriff>"`).
   Wenn ja: **nicht erneut bauen**, sondern nachfragen.
3. **FreeCAD-Check:** Prüfen, ob FreeCAD das schon kann – eine Einstellung, ein
   vorhandener Befehl, eine Vorlage. Dann ist die Antwort ein Hinweis, kein Code.
4. **Task-Disziplin:** Umgesetzt wird nur, was im Snapshot steht oder
   ausdrücklich beauftragt wurde.
5. **Alle Kerne, von Anfang an:** Jede neue Rechnung, die über unabhängige
   Stücke läuft – Bahnen, Lagen, Winkel, Flächen, Stationen –, wird **gleich**
   über `camaddon/nebenrechner.py` verteilt gebaut, nicht erst nachgerüstet; das
   Fenster wartet nie darauf. Geht es nicht (zu klein, voneinander abhängig),
   steht der Grund im Verlauf. Vor dem Push gezielt nachsehen: Rechnet die neue
   Schleife auf allen Kernen? (Manuel, 2026-10-18: „aber warum muss ich das
   jedesmal sagen ?? und warum baust du das nicht gleich richtig ??? … das wäre
   doch viel weniger aufwand“.)

## 3. Zuschnitt einer Änderung

- **1 Patch = 1 Thema = 1 sichtbarer Effekt.** Keine Misch-Patches.
- Jeder Patch braucht **ein Akzeptanzkriterium in genau einem Satz** – ein
  konkreter Klickweg mit Erwartung, den Manuel in FreeCAD nachmachen kann:
  „Job öffnen, auf *Tasche* klicken → der Dialog zeigt nur Werkzeug, Tiefe und
  Zustellung."
- **Keine Refactors nebenbei.** Fällt etwas auf, wird es notiert und als
  eigener Patch abgearbeitet, möglichst gleich danach.
- Kein hartes Dateilimit – aber viele Dateien in einem Patch sind ein
  Warnsignal für zwei vermischte Themen.

## 4. Ergebnis ist ein Commit

- Geändert wird **direkt in der Arbeitskopie**; das Repository ist die Quelle
  der Wahrheit. Keine ZIP-Pakete, keine Datei-Dumps im Chat.
- **Patch-ID** `P-YYYY-MM-DD-XX` (Datum Europe/Berlin, `XX` fortlaufend am Tag)
  im **Commit-Betreff**, gefolgt von einer kurzen Beschreibung in `kebab-case`:

  ```
  P-2026-09-25-01 projektregeln
  ```

- Zu jeder Patch-ID gehört ein Eintrag in `docs/archiv/DEV_PROMPT_HISTORY.md`
  – im **selben Commit**.
- **Gepusht wird nur auf ausdrückliche Ansage.**
- **Was auf `main` liegt, kommt als Update an.** Der Addon-Manager von
  FreeCAD bietet jeden neuen Stand auf `main` als Update an – gepusht wird
  deshalb nur, was alle Prüfungen bestanden hat. Ändert ein Push etwas
  Sichtbares, zählt er die Version in `package.xml` hoch (`<version>`, dazu
  `<date>`): neue Funktion → mittlere Stelle (0.3.0), Korrektur → letzte
  Stelle (0.2.1). Die Version steht **nur** dort; das Addon liest sie von
  da.
- Erklärungen im Chat: kurz, sachlich, deutsch – was geändert wurde, warum,
  was bewusst **nicht** gemacht wurde, und **wie Manuel es testet**.

## 5. Nach der Änderung: Pflichtprüfung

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

## 6. Zwei Dateien, zwei Aufgaben

Bei **jedem** Patch werden beide gepflegt, im selben Commit:

**`docs/STATUS_SNAPSHOT.md` – der Stand.** Die einzige Stelle für
Projektstatus, nächsten Schritt, Wunschliste (W-IDs), offene Bugs (B-IDs) und
Tasks (T-IDs). Erledigtes wird hier **entfernt**, nicht abgehakt.

**`docs/archiv/DEV_PROMPT_HISTORY.md` – der Verlauf.** Chronologisch
absteigend, ein Eintrag je Patch, **nie** gelöscht: Patch-ID, EINGELESEN,
DATEIEN, AKZEPTANZKRITERIUM, DONE, TEST, NEXT.

Was in den Eintrag gehört und oft vergessen wird:

- **Gefundene Fehler im eigenen Entwurf.**
- **Was bewusst nicht erreicht wurde**, mit Begründung.
- **Was tatsächlich getestet wurde** – und von wem (KI ohne GUI oder Manuel in
  FreeCAD) –, nicht was getestet werden könnte.

## 7. Technik und Stil

**Kein Lag** (Manuel, 2026-10-10: „generell sollte alles so gebaut werden das kein lag
entsteht !!! das find ich schon wichtig“): Nichts, was spürbar rechnet, läuft im Thread des
Fensters – weder in einem Dialog noch beim Ändern eines Felds. Rechnen über
`camaddon/nebenrechner.py` in Stücken, mit `bei_fertig` oder `warten(…, zwischendurch=
processEvents)`; die Felder reagieren sofort, das Ergebnis kommt nach. Das gilt für jeden
neuen Dialog und jede neue Rechnung, nicht nur für den 4-Achs-Assistenten (P-2026-10-09-09).

**Zielsystem:** die aktuelle **stabile Version** von FreeCAD (derzeit 1.1.4)
**und** der aktuelle **Wochen-Build** (derzeit 26.3 RC1), auf jedem Betriebssystem. Fehlt in der
stabilen Version etwas, fragt der Code danach (z. B. `export.verfuegbar()`)
statt nach Versionsnummern – so wird eine Funktion von selbst frei, sobald
die stabile Version sie bekommt. Die mitgelieferten Python- und Qt-Versionen von FreeCAD sind
die Baseline – keine zusätzlichen Pakete, die man mit `pip` nachinstallieren
müsste.

**Plattformneutral:**

- Pfade über `os.path` / `pathlib` und die FreeCAD-Funktionen
  (`FreeCAD.getUserAppDataDir()` u. ä.), nie fest verdrahtet.
- Keine Shell-Aufrufe, keine systemabhängigen Bibliotheken. **Drei
  Ausnahmen:** Git für die Update-Suche in `camaddon/aktualisierung.py`
  (Manuels Entscheidung, P-2026-09-25-24) – nie mit Rückfrage, immer mit
  Zeitlimit, Ausgabe als UTF-8 – und FreeCADCmd als Nebenrechner
  (`camaddon/nebenrechner.py`, P-2026-10-09-07): eigene Prozesse sind der
  einzige Weg, alle Kerne zu nutzen und das Fenster beim Rechnen bedienbar
  zu halten (Manuel, 2026-10-09). FreeCADCmd liegt auf jedem System neben
  FreeCAD (`FreeCAD.ConfigGet("BinPath")`); fehlt es, rechnet das Addon wie
  bisher im eigenen Prozess – ohne Fehler, nur langsamer. Und curl als
  letzter Weg zum Download in `installieren.py` (`hole()`) und in der
  dritten Installationszeile im README (Manuel, 2026-10-10: „Extra für
  Windows eine Zeile einfügen so dass es auf jeden Fall funktioniert für
  alle“): Manchem FreeCAD fehlen Pythons ssl und Qts Download zugleich
  (B-017, FreeCAD 26.3.0RC1 unter Windows); curl bringen Windows 10/11,
  macOS und die meisten Linux mit. Nur, wenn urllib und Qt beide nicht
  laden, ohne Fenster und mit Zeitlimit; fehlt curl, bleibt der Fehler wie
  bisher.
- Qt-Import über `from PySide import QtCore, QtGui` – den Shim, den FreeCAD
  selbst mitbringt –, nicht direkt PySide2/PySide6.

**Maschinenneutral:** Keine Annahmen über eine bestimmte Fräse oder einen
Postprozessor. Wo ein Wert maschinenabhängig ist, ist er eine Einstellung mit
vernünftigem Standard.

**Nicht in FreeCAD hineinpfuschen:** Das Addon benutzt die öffentliche
Python-API von FreeCAD und der CAM-Workbench. Kein Überschreiben von
FreeCAD-Dateien, kein Monkey-Patching. Geht etwas nur über interne Funktionen,
wird das **angesprochen** und im Code begründet.

**Strg+Z muss gehen:** Jede Aktion des Addons, die das Dokument ändert, läuft
in **einer** Transaktion (`doc.openTransaction(...)` / `commitTransaction()`,
im Fehlerfall `abortTransaction()`). Ein Klick im Addon = ein Schritt
Rückgängig, nie ein halb geänderter Job.

**Einstellungen in FreeCAD:** Standardwerte und Vorlagen des Addons liegen im
Parameter-System von FreeCAD (`FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Mod/<Addon>")`),
nicht in eigenen Dateien. So überleben sie Updates und brauchen keinen Pfad.
Nur was dafür zu groß ist (z. B. ganze Vorlagensätze), kommt als Datei unter
`FreeCAD.getUserAppDataDir()`.

**Installierbar wie jedes Addon:** Aufbau so, dass der Ordner in `Mod/` bzw.
über den Addon-Manager geladen wird (`package.xml`, `InitGui.py`).

**Stil:**

- Klein und lesbar, sinnvolles OOP ohne Vererbungsbäume. Geschrieben für
  einen Menschen, der den Code zum ersten Mal liest: jedes Modul beginnt mit
  einem Docstring, was es tut und wie es in das Ganze passt; jede
  öffentliche Funktion und Klasse hat einen Docstring. Lieber eine kleine
  Hilfsfunktion mit gutem Namen als dieselben drei Zeilen an drei Stellen.
- **Deutsch:** eigene Bezeichner, Kommentare, Dokumentation. Namen aus
  FreeCAD und Qt bleiben, wie sie sind. Texte der Oberfläche stehen **nie** im
  Code, sondern in den Sprachdateien (Abschnitt 8).
- **Ausnahme Rechenkern (Manuel, 2026-11-29):** Alles unter `kernel/` (der Rechenkern
  `cam-kernel`, Rust) ist englisch – Namen, Kommentare, `kernel/README.md` –, damit Leute aus dem
  FreeCAD-Projekt es lesen und übernehmen können („dann muss sich wenn die was übernehmen wollen
  die freecad jungs halt einlesen“). Die Begründung, warum es den Kern gibt, steht dort und muss
  mit jeder neuen Rechnung im Kern aktuell bleiben. Deutsch bleibt die Brücke `camaddon/kern.py`.
- **Umlaute schreiben, nicht umschreiben:** `ä ö ü ß` überall, wo Text für
  Menschen steht – Oberfläche, Kommentare, Dokumentation, Verlauf. Nie
  `ae oe ue ss`. Ausgenommen bleiben Bezeichner, Dateinamen,
  Einstellungsschlüssel und Commit-Betreffe – dort gilt ASCII, auch wenn sie
  zitiert werden. Im Commit: **Betreff ASCII**, **Text darunter mit Umlauten**.
- Kommentare erklären vor allem das **Warum**.
- Fehler landen im Report-Fenster (`FreeCAD.Console.PrintError` /
  `PrintWarning`), nicht still im Nichts.

## 8. Bedienbarkeit und Sprache

**Der nächste Schritt ist ein Knopf** (Manuel, 2026-10-10: „hier wäre schön wenn man einfach
einen knopf einbaut ‚anlegen‘ oder ‚jetzt starten‘ so das der benutzer einfach im flow weiter
machen kann“): Eine Meldung „zuerst X anlegen“ bietet X als Knopf an (`gui_teile.weiter`), ein
Befehl ist nicht grau, weil etwas fehlt – er sagt, was fehlt, und führt hin (P-2026-10-10-05).
Fehlt eine Datei, stehen „Suchen …“ und „Aus der Liste nehmen“ an Ort und Stelle (P-2026-10-10-04).

**Bedienbarkeit ist das oberste Ziel** – vor Funktionsumfang und vor
Eleganz im Code. Der Maßstab: Wer den Bildschirm sieht, hat keine Frage.

- **Selbsterklärend:** Jedes Feld hat eine Beschriftung in Worten (nicht nur
  ein Kürzel), die Einheit steht daneben, sinnvolle Standardwerte sind
  vorbelegt. Ungültiges wird sofort am Feld gezeigt, mit einem Satz, was
  stattdessen gilt – nicht erst beim Speichern.
- **Zeigen statt beschreiben:** Wo ein Begriff ein Bild braucht (welche
  Achse, welche Richtung, was ein Glied ist), erklärt es eine kleine
  Animation – am besten direkt in der 3D-Ansicht (das betroffene Teil wird
  hervorgehoben und bewegt sich kurz), sonst als kurze Animation im Dialog.
  Animationen enthalten **keinen Text**, damit sie in jeder Sprache passen.
- **Zeigen statt sagen – wenig Text im Fenster** (Manuel, 2026-11-11: „in den fenstern ist auch immer
  viel text … ohh man muss ich das jetzt alles wirklich lesen ich will doch nur das das teil bearbeitet
  wird“; „kürzerer text ist ja nicht besser gibts vll einfach ne andere möglichkeit das gesagte
  umzusetzten oder zu zeigen“): Was sich zeigen lässt, wird gezeigt – Flächen als Farbe im Teil statt
  „Face1, Face2“, Zeiten als Balken statt „319 % langsamer“, Wege im Teil in der Farbe ihrer Zeile, was
  eine Einstellung bewirkt, gelb in der Vorschau. Was fehlt, ist ein Knopf. Nennt ein Satz doch eine
  Fläche, geht er durch `gui_bearbeitung.mit_flaechen`: Die Maus darüber lässt sie im Teil aufleuchten. Erklärsätze stehen als
  Tooltip und in der Hilfe, nicht als Absatz unter jedem Feld. Die Szenarien zählen die Wörter je
  Fenster (`woerter.txt`, `szenario_lauf.lesemenge`) – ein Fenster mit einigen hundert Wörtern ist
  ein Fund.
- **Drei Stufen Hilfe:** (1) die Beschriftung selbst, (2) ein Tooltip mit einem
  Satz, (3) ein Hilfe-Knopf (?) je Bereich, der einen ausführlichen Text mit
  Beispielen öffnet. Stufe 3 darf lang sein, Stufe 1 und 2 nicht.
- **Jede Abweichung von FreeCAD-Gewohnheiten** (Knopfreihenfolge, Farben,
  Begriffe) braucht einen Grund im Verlauf.
- Das Akzeptanzkriterium einer Oberfläche enthält immer auch: „Manuel versteht
  den Dialog ohne Erklärung“ – das prüft nur er.

**Sprache:**

- Arbeitssprache (Code, Kommentare, Doku, Verlauf) ist **Deutsch**. Die
  deutsche Sprachdatei ist die **führende**: Neue Texte entstehen zuerst dort.
- Die Oberfläche gibt es mindestens auf **Deutsch und Englisch**; jeder Patch,
  der einen Text anlegt oder ändert, pflegt beide.
- **Neu installiert startet das Addon auf Englisch.** Beim ersten Start fragt
  es einmal nach der Sprache; die Wahl lässt sich in den Einstellungen des
  Addons jederzeit ändern (gespeichert im Parameter-System von FreeCAD).
- **Übersetzungen** liegen als eine JSON-Datei je Sprache in
  `translations/` (`de.json`, `en.json`, …): ein fester Schlüssel je Text, der
  Wert ist der Text. Eine neue Sprache heißt: `en.json` kopieren, umbenennen
  (z. B. `it.json`), Werte übersetzen – das Addon bietet sie dann in der
  Auswahl an. Fehlt ein Text in einer Sprache, erscheint der englische.
- Lange Hilfetexte liegen je Sprache als eigene Datei in `help/<sprache>/`.
- Eine automatische Prüfung stellt sicher, dass `de.json` und `en.json`
  dieselben Schlüssel haben und kein Schlüssel im Code fehlt.

## 9. Neue FreeCAD-Version

Zu jedem Wechsel auf eine neuere Version – eine neue stabile Version
(1.1.4, 1.2 …) oder ein neuerer Wochen-Build – gehört ein **Versionscheck**
als eigener Patch, sobald Manuel aktualisiert oder die Testumgebung eine
neuere zieht: Testumgebung heben (`scripts/testumgebung_einrichten.sh`),
`scripts/alle_tests.sh` laufen lassen, im Report-Fenster auf Meldungen achten,
und Manuel klickt die Akzeptanzkriterien der sichtbaren Funktionen einmal
durch. Bricht etwas, wird es angepasst. Ist eine neue stabile Version da,
fällt die vorige heraus (unterstützt werden immer genau die aktuelle stabile
und der Wochen-Build). Welche Versionen zuletzt geprüft wurden, steht im
Snapshot.

**Immer wieder nachsehen** (Manuel, 2026-10-12: „wir beziehen uns nur auf den neusten weekly build
… und auf die offizielle release, die aktuell ist … wir nehmen nicht noch andere weekly builds“;
„kannst du das festhalten, dass wir immer mal wieder prüfen sollten, was ist aktueller weekly
build und was ist aktuelles release“): zu Beginn einer Arbeitssitzung und vor einem Forum-Update
in den Releases von FreeCAD nachsehen –
`curl -s "https://api.github.com/repos/FreeCAD/FreeCAD/releases?per_page=8"`. Der neueste Eintrag
(„weekly-…“ oder ein Release Candidate) ist der Wochen-Build, der neueste ohne „prerelease“ die
stabile Version. Ist einer neuer als der in der Testumgebung, wird er geholt und der alte nicht
mehr geprüft; ältere Wochen-Builds werden nie geprüft.

## 10. Am Ende: Kaltstart klein halten

Jeder neue Chat liest `CLAUDE.md`, `CHATSTART.md`, diese Datei und den
Snapshot, **bevor** er irgendetwas tun kann. **So kurz wie möglich, aber nicht
kürzer.** Neue Erklärungen gehören in Dateien, die nur bei Bedarf gelesen
werden (Spezifikationen unter `docs/`); der Snapshot bekommt **einen Satz je
Wunsch, Bug und Task**, die Begründung steht im Verlauf.

Zum Abschluss einer Sitzung: Erledigtes aus dem Snapshot **entfernen**, keine
ableitbaren Zahlen pflegen, Links gegenprüfen.
