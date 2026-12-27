# Spezifikation W-005: Programm für jede Steuerung

Stand: P-2026-09-30-43. **Manuel hat am 2026-09-30 entschieden:** Option A –
„A sollte unsere option sein“. Davor: „Sollte keine Rolle spielen …. Es muss
ja für alle funktionieren“ (welche Steuerung er selbst hat), passend zur
Festlegung „keine bestimmte Maschine“ in `CHATSTART.md`. Danach (Abschnitte
6 und 7): **beide Wege** an der Drehmaschine – die Transformation der
Steuerung, wo die Maschine sie hat, sonst Punkt für Punkt fein und von der
Steuerung geglättet –, alle Optionen **als Haken, jede erklärt**, „so das man
es beim bedienen lernen kann“, die Einzelheiten hinter eigenen Fenstern oder
Hilfeseiten, damit nichts überladen wirkt. Die Einzelheiten sind Claudes
Vorschläge, zur Besprechung (Abschnitt 11).

**Entschieden am 2026-10-03** (Manuel: „das mit dem Postprozessor – ja, die Spezifikationen
nehmen“; dazu „ich möchte nicht den Postprozessor-Generator von FreeCAD nutzen … ich hätte gern
einen guten Postprozessor-Manager … außerdem funktioniert der mit 4 Achs nicht“ – FreeCADs
„Nachbearbeitung“ brach bei ihm in 1.1.4 mit „Post processor not identified“ ab): E1–E7 je die
Empfehlung (a). **Gebaut (P-2026-10-03-10):** S1 und S3 im eigenen Befehl „Programm schreiben …“
statt über FreeCADs Postprozessor-Liste (E3 entfällt damit vorerst) – Abschnitt 12.

Grundlage: [spezifikation_maschine_aus_baugruppe.md](spezifikation_maschine_aus_baugruppe.md)
(Maschine, Betriebsarten, Aufnahmen), [spezifikation_vierachs.md](spezifikation_vierachs.md)
(Rundum-Operationen, G93, Postprozessoren von FreeCAD geprüft: P-2026-09-30-36).

## 1. Wozu

Die Postprozessoren von FreeCAD sind für Fräsmaschinen gebaut. Unsere
Rundum-Operationen laufen aber auch an Drehmaschinen mit C-Achse und
angetriebenem Werkzeug, und dort erwartet jede Steuerung anderes:

- **X im Durchmesser** – Siemens, Fanuc und Haas zählen X an der
  Drehmaschine von Haus aus als Durchmesser; unsere Bahn rechnet den Radius.
- **Drehzahl des angetriebenen Werkzeugs** – `M3 S…` dreht an der
  Drehmaschine die Hauptspindel, also das Teil. Haas schreibt
  `M133 P<Drehzahl>` (aus: `M135`), Siemens spricht die Spindel mit ihrer
  Nummer an (`M3=3 S3=…` oder `SETMS(3)`), bei Fanuc legt der
  Maschinenhersteller die M-Befehle fest.
- **C-Achse ein und aus** – Haas `M154`/`M155`, Siemens positioniert die
  Hauptspindel (`SPOS`), Fanuc: M-Befehl des Herstellers.
- **Vorschub** – G93 (1 ÷ Zeit) gibt es an Fräsmaschinen fast überall, an
  Drehmaschinen nicht immer. Bei Fanuc-Drehmaschinen im G-Code-System A ist
  **G94 ein Plandrehzyklus**, Vorschub je Minute heißt dort **G98**.
- **Werkzeugwechsel** – an der Drehmaschine `T0101` (Fanuc) bzw. `T1 D1`
  (Siemens) statt `T1 M6`.

Mantel- und Stirnfräsen mit Transformation (Fanuc G07.1/G12.1, Siemens
TRACYL/TRANSMIT) gibt es auch; unsere Operationen fahren X, Z und C direkt
(Abschnitt 6).

## 2. Was es schon gibt

- **Unser Maschinenmodell** (W-001) kennt die Betriebsarten – Hauptspindel
  S1, C1 (Positionieren der Hauptspindel), Werkzeugantrieb S3 – und je
  Aufnahme die Spindel, die das Werkzeug dreht. Daraus weiß der
  Postprozessor, ob ein Werkzeug angetrieben ist, welche Nummer sein Antrieb
  hat (S3 → 3) und dass C die Hauptspindel positioniert.
- **Der Job merkt sich seine Maschine** (Pfad der Datei, D-20).
- **Wochen-Build:** Die CAM-Maschinendefinition hat einen Postprozessor mit
  eigenen Eigenschaften, Ausgabeoptionen und einen Umbruch für Rundachsen
  (fortlaufend, 0–360°, neu nullen). Addons melden Postprozessoren über
  `package.xml` (Inhalt „Postprocessor“) oder `Path.Preferences.addAddonPostPath`
  an. **1.1.x** kennt nur den Makro-Ordner und FreeCADs eigene Ordner.

## 3. Die Steuerung an der Maschine

In **„Maschine bearbeiten“** eine Zeile **Steuerung** mit Auswahl:
LinuxCNC, Siemens 840D, Fanuc, Haas, Mach3/Mach4, „Eigene“. Je Wahl sind die
**Befehle** vorbelegt; jeder lässt sich ändern, weil manches der
Maschinenhersteller festlegt. Ein gelber Satz sagt das dazu.

| Befehl | LinuxCNC | Siemens 840D | Fanuc | Haas |
|---|---|---|---|---|
| Werkzeugwechsel Fräsen | `T1 M6` | `T1 M6` | `T1 M6` | `T1 M6` |
| Werkzeugwechsel Drehen | `T1 M6` | `T1 D1` | `T0101` | `T101` |
| Hauptspindel | `M3 S…` | `M3 S…` | `M3 S…` | `M3 S…` |
| Angetriebenes Werkzeug | `M3 $1 S…` | `M3=3 S3=…` | vom Hersteller | `M133 P…` |
| … aus | `M5 $1` | `M5=3` | vom Hersteller | `M135` |
| C-Achse ein / aus | – | `SPOS=0` / `M5` | vom Hersteller | `M154` / `M155` |
| X an der Drehmaschine | Radius (`G8`) | Durchmesser | Durchmesser | Durchmesser |
| Vorschub 1 ÷ Zeit | `G93` | `G93` | `G93` | `G93` |
| Vorschub je Minute | `G94` | `G94` | `G94` (Fräsen), `G98` (Drehen) | `G94` (Fräsen), `G98` (Drehen) |

Die Nummer des Antriebs (hier 3) kommt aus der Maschine. Werte, die nicht
aus einer Herstelleranleitung nachgeprüft sind, stehen in der Tabelle der
Prüfungen als „vorbelegt, bitte vergleichen“ und im Fenster mit demselben
Hinweis.

**„Siemens 840D (alt)“** (`siemens_alt`, 2026-12-26) ist dieselbe Steuerung vor SINUMERIK Operate:
alles wie „Siemens 840D“, nur ohne das, was sie nicht kennt (`postprozessor.SIEMENS`):

| | Siemens 840D | Siemens 840D (alt) |
|---|---|---|
| Rohteil im Kopf | `WORKPIECE(…)` | keins |
| Toleranz | `CTOL=…` an | keine; `CYCLE832(…)` zur Wahl, aus (ab Software 6.3) |
| `G64`, `G642`, `SOFT` | an | an |
| Schwenken | `CYCLE800` mit 16 Werten | mit 15 Werten (Zyklenhandbuch 11/2006, S. 220) und Hinweis |
| Messzyklen | `CYCLE977(…)` | leer – Halt, von Hand messen |
| Kommentare | mit Umlauten | nur ASCII |

Zu viele Werte beantwortet sie mit Alarm 12340. Der Hinweis bei `CYCLE800` sagt, dass der Zyklus
einen Schwenkdatensatz und den passenden Softwarestand braucht. Der Eintrag „Siemens 840D“ und die
Vorwahl sind unverändert. An einer Maschine ist der neue Eintrag nicht gefahren.

## 4. Der Postprozessor des Addons

- Heißt **„camaddon“** und steht in der Liste der Postprozessoren des Jobs.
  Der Kern liegt in `camaddon/postprozessor.py` (ohne Oberfläche, prüfbar),
  eine dünne Datei `posts/camaddon_post.py` meldet ihn bei FreeCAD an.
- Er schreibt **alle** Operationen des Jobs, nicht nur unsere: G0, G1, G2,
  G3, Bohrzyklen, Werkzeugwechsel, Spindel, Kühlmittel, Kommentare – mit den
  Befehlen der Steuerung. Für jedes Werkzeug fragt er die Maschine, ob es
  angetrieben ist.
- Unsere Rundum-Bahnen: X als Durchmesser, wo die Steuerung es so zählt;
  vor der Bahn C-Achse ein, danach aus; G93 … Vorschub je Minute mit dem
  Befehl der Steuerung; F in jedem Satz.
- **Ohne Steuerung am Job** schreibt er wie LinuxCNC – dann ist nichts
  schlechter als heute.
- Programmkopf und -fuß bleiben frei eintragbar wie bei FreeCAD.

## 5. Vorschub ohne G93

Kennt eine Steuerung G93 in dieser Betriebsart nicht, rechnet der
Postprozessor F so, dass die Zeit stimmt: F = √(ΔX² + ΔZ² + ΔC²) ÷ Zeit, mit
C in Grad – so zählen Steuerungen wie Fanuc den Weg, wenn Linear- und
Rundachsen zusammen fahren. Die Zeit kommt aus unserer Bahn (dieselbe wie
für G93). Das ist E5 in Abschnitt 11.

Mit G93 (2026-12-26): F ist 1 ÷ Zeit mit fünf Stellen hinter dem Punkt – ab F1000 also neun Ziffern
und mehr, Fanuc und Mazak lesen acht (Alarm 003). `Steuerung.f_ziffern` (Fanuc, Mazak, Haas: 8)
kürzt die Stellen beim Schreiben (`_f_lesbar`: unter 1000 fünf, unter 10000 vier, darüber drei) und
hält F bei 99999.999 an; das ist ein Satz von 0,6 ms, ein kürzerer dauert entsprechend länger. Für
Haas gilt dieselbe Ziffernregel, eine eigene Grenze ist nicht belegt. Das Nachlesen meldet längere
F (`programm_pruefen.ZIFFERN`).

## 6. Zwei Wege an der Drehmaschine

Manuel (2026-09-30): „ob das irgendwie geht, dass man sagt, man hat ein
Werkzeug, das 90 Grad zur Maschinen-Z steht … und dreht dann die C-Achse …
oder ob das wirklich in Einzelsätzen mit C-Angabe gemacht werden muss … oder
eben beide Optionen“. Es gibt beide:

- **Transformation (die Steuerung rechnet C):** Das Programm beschreibt die
  Bahn, als wäre das Teil abgewickelt bzw. als gäbe es eine Y-Achse; die
  Steuerung macht daraus C-Bewegungen. Am Mantel die
  **Zylinder-Transformation** (Siemens `TRACYL`, Fanuc `G07.1`/`G107`,
  Haas `G107`), an der Stirn die **Polar-Transformation** (Siemens
  `TRANSMIT`, Fanuc `G12.1`/`G112`, Haas `G112`) – so fräst man mit C statt
  mit Y. Kurze Programme, die Steuerung führt den Vorschub selbst. Aber: Die
  Zylinder-Transformation rechnet auf **einem** Radius; sie passt zu Nuten,
  Taschen und Beschriftungen auf einem Zylinder, zu „Linien längs“ und „Plan
  indexiert“ (V4c) – nicht zu einer Fläche, deren Radius sich ständig ändert
  wie bei „Rundum schruppen“. Und sie ist bei vielen Maschinen eine Option,
  die gekauft sein muss.
- **Punkt für Punkt (heute):** Jeder Satz hat X, Z und C; der Punktabstand
  folgt der Toleranz (Schlichten 0,005 mm), der Vorschub steht mit G93 bzw.
  wie in Abschnitt 5. Das geht an jeder Maschine, die X, Z und C gemeinsam
  fahren kann – auch ohne Transformation. Damit die vielen kurzen Sätze nicht
  ruckeln, schaltet der Programmkopf die **Vorausschau und das Glätten** der
  Steuerung ein (Abschnitt 7).

An der Maschine sagt ein Haken je Transformation, ob sie da ist. Die Operation
nimmt die Transformation, wo sie passt und die Maschine sie hat, sonst Punkt
für Punkt – und sagt, was sie genommen hat („Deine Maschine hat keine
Zylinder-Transformation – gefräst wird Punkt für Punkt auf 0,005 mm, die
Steuerung glättet“).

## 7. Vorausschau und Glätten

Bei tausenden kurzen Sätzen bremst eine Steuerung ohne Vorausschau an jedem
Satzende. Jede Steuerung hat dafür Befehle; sie kommen als **Haken** an der
Maschine, **jeder mit einem Satz dazu, was er tut und wofür er gut ist**, und
einem „?“, das die Hilfeseite der Steuerung an dieser Stelle öffnet. Beispiel
Siemens 840D (Manuel, 2026-09-30, aus dem Programmierhandbuch
PGsl_1015_de_de-DE):

- ☑ **`G64` – Bahnsteuerbetrieb:** schaltet die Vorausschau (LookAhead) ein;
  die Steuerung plant Beschleunigen und Bremsen über mehrere Sätze, statt an
  jedem Satzübergang abzubremsen.
- ☑ **`G642` – Überschleifen mit Toleranz:** verschleift die Satzübergänge
  innerhalb einer Toleranz (Feld daneben, vorbelegt mit der Toleranz der
  Bahn); für CAM-Bahnen die übliche Wahl. (`G641` verschleift über einen Weg,
  `ADIS`.)
- ☐ **`COMPCAD` / `COMPSURF` / `COMPCURV` – Satzkompressor:** macht aus vielen
  kleinen G1-Sätzen intern glatte Bahnabschnitte; bei langen CAM-Programmen
  wichtig. Siemens empfiehlt dazu `G642` und `SOFT`.
- ☑ **`SOFT` – ruckbegrenzt beschleunigen:** Die Achsen werden bei
  Richtungswechseln nicht hart beschleunigt.

Vorbelegt ist, was bei der Steuerung üblich ist; was nicht jede Maschine hat
(Satzkompressor), ist aus und sagt, dass es eine Option sein kann. Für Fanuc
(etwa AI-Konturregelung `G05.1 Q1`, Vorausschau `G08 P1`), Haas (`G187`),
LinuxCNC (`G64 P… Q…`) und Mach3/4 folgt dasselbe, jeweils aus der Anleitung
der Steuerung nachgeprüft (Quelle im Hilfetext).

## 8. Einfach bedienen

- Im Fenster „Maschine bearbeiten“ steht nur **eine Zeile**: Steuerung
  (Auswahl) und daneben „Einstellungen …“. Alles Weitere öffnet sich in einem
  eigenen Fenster, in Gruppen: Programm (Kopf, Ende, Werkzeugwechsel),
  Spindeln (Haupt, angetrieben), C-Achse, Vorschub, Transformationen,
  Vorausschau und Glätten.
- Jede Zeile hat einen kurzen Namen, einen Satz Erklärung und ein „?“ zur
  Hilfeseite der Steuerung (`help/de/steuerung_siemens.html` …), die erklärt,
  **wann** man es braucht und was es kostet – so lernt man beim Bedienen.
- Die Vorbelegung ist so, dass man nichts ändern muss, um anzufangen; was
  der Maschinenhersteller festlegt, ist gelb markiert: „bitte mit der
  Anleitung deiner Maschine vergleichen“.
- Unten im Fenster eine Vorschau: die ersten Sätze des Programms mit diesen
  Einstellungen.

## 9. Prüfen

- Je Voreinstellung eine **Musterausgabe**: derselbe Job (Welle an der
  Beispiel-Drehmaschine, Rundum schruppen mit angetriebenem Werkzeug; eine
  Tasche an der 3-Achs-Fräse) ergibt Satz für Satz das erwartete Programm
  (`tests/daten/programm_*.nc`).
- Das Prüffenster sagt, welcher Postprozessor und welche Steuerung gelten,
  und warnt, wenn der Job einen anderen Postprozessor nimmt, obwohl die
  Maschine eine Steuerung hat.

## 10. Stufen

- **S1** – Postprozessor „camaddon“ mit dem Verhalten von LinuxCNC (Fräsen),
  angemeldet in 1.1.x und im Wochen-Build. Prüfung: gleiche Sätze wie
  `linuxcnc_post` für einen 3-Achs-Job und für Rundum schruppen.
- **S2** – Steuerung und Befehle an der Maschine („Maschine bearbeiten“),
  der Job bekommt sie beim Anlegen (4-Achs-Assistent) und beim Prüfen auf der
  Maschine. Szenario.
- **S3** – Drehmaschine: Durchmesser, angetriebenes Werkzeug, C-Achse ein
  und aus, Werkzeugwechsel, Vorschub je Minute je Steuerung; Musterausgaben
  für LinuxCNC, Siemens, Fanuc, Haas.
- **S4** – Vorausschau und Glätten als Haken mit Erklärung (Abschnitt 7),
  das Fenster „Einstellungen …“ mit Gruppen und Vorschau (Abschnitt 8),
  Hilfeseite je Steuerung.
- **S5** – Vorschub ohne G93 (Abschnitt 5).
- **S6** – Transformationen: Haken an der Maschine; Operationen, die auf
  einem Radius fräsen, schreiben dann `TRACYL`/`G07.1`/`G107` bzw.
  `TRANSMIT`/`G12.1`/`G112` (mit V4c).
- **S7** – Wochen-Build: „An CAM übergeben“ trägt Postprozessor und Steuerung
  in die CAM-Maschine ein.
- **S8** – Hilfe, Beispiel-Drehmaschine mit Steuerung, Szenario mit dem
  fertigen Programm; Manuels Testteil (Loft, D-Profil) als Prüfteil.

## 11. Entscheidungen (zur Besprechung)

- **E1 – Welche Steuerungen zuerst?**
  (a) LinuxCNC, Siemens 840D, Fanuc, Haas, Mach3/Mach4 und „Eigene“ –
  **Empfehlung**, die häufigsten, alles Weitere über „Eigene“;
  (b) dazu Heidenhain (DIN/ISO), Mazak, Okuma – mehr Arbeit, jede braucht
  Musterausgaben; (c) nur „Eigene“ mit leeren Feldern – schnell, aber jeder
  muss alles selbst wissen.
- **E2 – Wo steht die Steuerung?**
  (a) an der Maschine, der Job bekommt beim Verbinden eine Kopie –
  **Empfehlung**: Das Programm lässt sich auch schreiben, wenn die
  Maschinendatei gerade nicht offen ist; (b) nur am Job – jeder Job einzeln
  einstellen; (c) der Postprozessor öffnet jedes Mal die Maschinendatei –
  langsam, und ohne die Datei geht nichts.
- **E3 – Anmelden in FreeCAD 1.1.x:**
  (a) beim Start den Suchpfad von CAM um den Ordner des Addons erweitern –
  **Empfehlung**, es wird nichts kopiert; (b) die Datei in den Makro-Ordner
  kopieren – sichtbar für den Benutzer, bleibt beim Entfernen des Addons
  liegen.
- **E4 – X an der Drehmaschine:**
  (a) wie die Steuerung von Haus aus zählt (Siemens, Fanuc, Haas:
  Durchmesser; LinuxCNC: wie eingestellt) – **Empfehlung**, der Bediener
  liest, was er gewohnt ist; (b) immer Radius und im Programm umschalten
  (`DIAMOF`, `G8`) – ein Befehl mehr, der vergessen werden kann.
  Manuel (2026-09-30) zum Umschalter Ø/Radius an der Maschine: „Ja mit
  Umschalter wichtig ist ja nur was dann beim Postprozess raus kommt“. Die
  Maschine merkt es sich jetzt je Linearachse (P-2026-09-30-54,
  `maschine.x_im_durchmesser`); der Postprozessor schreibt X danach – das
  passt zu (a).
- **Achsnamen mit Nummer** (Manuel, 2026-09-30, an seiner Maschine: C4/S4 die
  Hauptspindel drehen und positionieren, C1/S1 die angetriebenen Werkzeuge): „es
  muss die zahl schon mit bei sonst weis die maschine ja nicht welches c
  verfahren wird“. Der Postprozessor schreibt also den ganzen NC-Namen aus
  „Maschine bearbeiten“ (C4, nicht C) – bei Siemens mit „=“ (`C4=90`), wie dort
  jede Adresse mit Zahl; an seiner Steuerung nachprüfen. Die Bahn aus CAM kennt
  nur A, B, C; welche C-Achse gemeint ist, sagt die Maschine (die Rundachse,
  die das Teil dreht). `maschine.programmname` lässt die Nummer weg – das bleibt
  für CAM so.
- **E5 – Steuerungen ohne G93:**
  (a) Vorschub wie in Abschnitt 5 – **Empfehlung**, dann geht es auch dort;
  (b) nur Steuerungen mit G93 – einfacher, aber nicht für alle.
- **E6 – Reihenfolge der zwei Wege (Abschnitt 6):**
  (a) erst Punkt für Punkt mit Vorausschau und Glätten (S1–S5), dann die
  Transformationen zusammen mit V4c (S6) – **Empfehlung**: Punkt für Punkt
  geht für jede Fläche und jede Maschine mit C, die Transformation nur für
  Flächen auf einem Radius; (b) erst die Transformationen – kürzere Programme,
  aber „Rundum schruppen“ bleibt ohne.
- **E7 – Glätten vorbelegen:**
  (a) was bei der Steuerung üblich ist, an (Siemens `G64`, `G642` mit der
  Toleranz der Bahn, `SOFT`), Optionen wie der Satzkompressor aus –
  **Empfehlung**; (b) alles aus, jeder schaltet selbst ein – nichts
  passiert ungefragt, aber ohne Glätten ruckelt es; (c) alles an – am
  schnellsten, aber eine Maschine ohne die Option bleibt mit Alarm stehen.
- **E8 – Bohrzyklen an Siemens (2026-10-03 Nacht):** Heute schreibt der
  Postprozessor für jede Steuerung FreeCADs Bohrzyklen als `G81`/`G82`/`G83`/`G73`/`G85` mit
  X, Y, Z, R (und Q, P). Eine 840D liest im SINUMERIK-Sprachmodus `G290` – dem Standard – keine
  G81 ff.; die gibt es nur im ISO-Sprachmodus `G291` (Grundlagen 03/2010, S. 535, Gruppe 47;
  in der Liste der G-Funktionen fehlt G81). Ein Siemens-Programm mit Bohren bliebe also mit
  Alarm stehen. Vorschlag – je Bohrung über dem Loch (`G0 X… Y…`), dann der Zyklus
  (Arbeitsvorbereitung 10/2015, S. 651–663):
  - `G81` → `CYCLE81(RTP, RFP, 0, DP)`, `G82` → `CYCLE82(RTP, RFP, 0, DP, , DTB)`;
  - `G83` → `CYCLE83(RTP, RFP, 0, DP, , FDEP, , 0, 0, 0, 1, 1)` – Entspanen (VARI 1), erste
    Tiefe FDEP = R − Q, gleiche Zustellung (Degression 0); `G73` ebenso mit VARI 0
    (Spänebrechen);
  - `G85` → `CYCLE85(RTP, RFP, 0, DP, , 0, F, F)` – hinein und heraus im Vorschub;
  - dabei RTP (Rückzugsebene) = die Höhe vor dem Zyklus bei G98, R bei G99; RFP (Bezugspunkt) = R;
    Sicherheitsabstand SDIS 0 (R enthält ihn schon); DP = Z absolut; F vorher im Satz `F…`.
  Die Befehle stehen unter „Befehle …“ zum Ändern wie die anderen. **Entschieden** durch
  Manuels Regel vom 2026-10-03 abends („Die Befehle bleiben nach dem Siemens-Handbuch; vor dem
  ersten Lauf das Programm in der Simulation der Steuerung ansehen“) – G81 ff. stehen dort nur im
  ISO-Teil. **Gebaut (P-2026-10-03-53):** `Steuerung.bohren`, `bohren_verweilen`, `tiefbohren`,
  `spaenebrechen`, `reiben` (leer: der G-Code bleibt – LinuxCNC, Fanuc, Haas, Mach); bei Siemens
  vorbelegt wie oben, G80/G98/G99 entfallen dort; an der Drehmaschine bleibt es bei G81 ff.
  (CYCLE83 bohrte ohne `_AXN` entlang Z). Gruppe „Bohrzyklen“ im Fenster, Hilfe „Programm
  schreiben“ (Anker `bohren`). Dazu: `G0 … F0` (aus FreeCADs Bohren) schreibt der Postprozessor
  ohne F – modal hielte F0 einen folgenden G1 ohne F an. Seit P-2026-10-04-15 schreibt er einen
  Eilgang, der wörtlich gleich dem Satz davor ist, nicht noch einmal (absolut: nichts zu fahren),
  und am Ende keinen Satz des Programmfußes, der gleich dem davor ist (`M5` nach `M5`).

## 12. Gebaut

- **P-2026-10-03-10 – „Programm schreiben …“ (S1, S3, Teile von S2 und S4):**
  `camaddon/postprozessor.py` (ohne Oberfläche: `Steuerung` je Steuerung mit allen Befehlen,
  `STEUERUNGEN` LinuxCNC, Siemens 840D, Fanuc, Haas, Mach3/Mach4; `Maschineninfo` – Drehmaschine,
  X im Durchmesser, NC-Name der Rundachse, angetriebene Plätze → Nummer des Antriebs – aus der
  Maschine, die sich der Job gemerkt hat; `programm()` aus `abschnitte(job)`), das Fenster
  `camaddon/gui_programm.py` (Job, Maschine, Steuerung, „Befehle …“ zum Ändern mit
  Zurücksetzen, gelb was der Hersteller festlegt, Vorschau der ersten 300 Sätze, Datei,
  Speichern), Befehl in Werkzeugleiste und Menü, Hilfe `programm.html`.
  - Die Steuerung merkt sich der Job (`CamAddonSteuerung`) und je Maschinendatei der
    Parameter – E2 (a) noch nicht an der Maschine selbst („Maschine bearbeiten“: S2).
  - Siemens: `M{n}={m} S{n}={s}` für den Antrieb (die Spindelnummer vorn: `M3=3` dreht Spindel
    3 rechts; die Tabelle in Abschnitt 3 hatte „M5=3“ fürs Ausschalten – richtig ist `M3=5`),
    C-Achse `SPOS=0` / `SPCOF`, Rundachse mit NC-Namen und „=“ (`C1=90.000`).
  - Fanuc: angetriebenes Werkzeug und C-Achse legt der Hersteller fest – vorbelegt `M3 S…`
    bzw. leer, im Fenster gelb, im Programm ein Kommentar.
  - Noch nicht: Vorausschau und Glätten als Haken (S4), Vorschub ohne G93 (S5),
    Transformationen (S6), Wochen-Build-Eintrag (S7), Musterausgaben als Dateien
    (`tests/daten/programm_*.nc`) – die Prüfung `tests/test_postprozessor.py` prüft die Sätze
    direkt.
- **P-2026-10-03-19 – zum Wechselpunkt:** Vor jedem Werkzeugwechsel und am Ende fährt das
  Programm zum Wechselpunkt der Maschine (Manuel, 2026-10-03: „der Werkzeugwechselpunkt sollte
  MKS, also nicht WKS sein … oder es sollte wechselbar sein“). Er steht je Linearachse an der
  Maschine (Home/Wechsel, Spezifikation Simulation 13; jetzt auch gesammelt unter „Home und
  Werkzeugwechsel“), der Bezug an der Maschine (`WechselBezug`: MKS ab Werk, oder WKS). Die
  Befehle `wechselpunkt_mks` (LinuxCNC, Fanuc, Haas, Mach `G53 G0 {achsen}`, Siemens
  `G0 SUPA D0 {achsen}` – D0: der Punkt gilt für den Werkzeugträger) und `wechselpunkt_wks`
  (`G0 {achsen}`) sind unter „Befehle …“ änderbar; zuerst allein die Achse, die das Werkzeug
  wegzieht (Drehmaschine X, sonst Z), X im Durchmesser wie im Programm. In WKS fahren nur die
  Achsen mit eigenem Wechselpunkt, in MKS gilt ohne ihn der Home-Punkt.
- **P-2026-10-03-25 – Hauptspindel und angetriebene Werkzeuge, die Maschine zur Wahl:** Manuel
  (2026-10-03): „ich habe eine Maschine erstellt, Drehmaschine mit Y-Achse … wenn angetriebene
  Werkzeuge, muss es ein S und ein C für die Hauptspindel geben und ein S und ein C für die
  angetriebenen Werkzeuge … dann muss natürlich der Postprozessor wissen, welche Achse was macht
  – in meinem Beispiel: C4 muss sich positionieren, das ist die Hauptspindel, und S1 muss die
  Drehzahl anmachen“ (seine Maschine: S4/C4 die Hauptspindel, S1/C1 die angetriebenen Werkzeuge,
  Abschnitt 11). Gebaut:
  - `maschine.spindeln()`: der Antrieb ist eine Spindel, an der eine Werkzeugaufnahme hängt
    („Angetrieben von“), die Hauptspindel die erste andere (lieber mit C-Achse am selben
    Gelenk); die C-Achse einer Spindel ist die Betriebsart „Positionieren“ an ihrem Gelenk.
  - `Maschineninfo.hauptspindel` (Nummer), `hauptspindel_name`, `antrieb_c`; die Rundachse der
    Bahn ist die C-Achse der Hauptspindel – die C-Achse eines Antriebs richtet nur das Werkzeug
    aus und ist nie die Rundachse (auch nicht in der Übergabe an FreeCADs Maschinendefinition:
    `export.antrieb_c`). In der Kinematik stört sie nicht: Ihr Gelenk liegt nicht auf dem Weg
    vom Werkzeug zum Teil.
  - Platzhalter `{h}` (Nummer der Hauptspindel, ohne bekannte 1): Siemens „C-Achse ein“
    `SPOS[{h}]=0`, „aus“ `SPCOF({h})` (bis -24 `SPOS=0` / `SPCOF`, die Masterspindel). Mit
    Manuels Maschine: `SPOS[4]=0`, `M1=3 S1=…`, `C4=…`, `M1=5`, `SPCOF(4)`.
  - Die Beispiel-Drehmaschine hat am Werkzeugantrieb jetzt auch die C-Achse (S3/C3); „Neue
    Maschine …“ fragt bei der Drehmaschine nach den Nummern der Spindeln (vorbelegt 1 und 3;
    Manuel trägt 4 und 1 ein).
  - „Programm schreiben“: die Maschine zur Wahl – jede offene, auch ungespeichert, und die
    gemerkten (`postprozessor.maschinen_zur_wahl`); vorgewählt die des Jobs, sonst die erste
    offene; gewählt mit Datei merkt sich der Job sie. Grund: Manuels neue Drehmaschine war
    offen, aber nicht gespeichert – das Fenster schrieb „Keine Maschine am Job“ und das
    Programm wie für eine Fräse (`M3 S5570`, `C-1.000`).
  - Hilfe „Programm schreiben“: Abschnitt „Hauptspindel und angetriebene Werkzeuge“, dazu „vor
    dem ersten Lauf in der Simulation der Steuerung ansehen“ (entschieden 2026-10-03, Abschnitt
    11 „Siemens-Befehle“).
  - Nicht nachgeprüft an einer echten Steuerung: `SPOS[n]`/`SPCOF(n)` nach dem
    Siemens-Programmierhandbuch; Manuel programmiert an der Maschine mit ShopTurn.
- **P-2026-10-03-26 – SUPA nachgeprüft, F_HOME und G75 als Weg zum Wechselpunkt:** Manuel
  (2026-10-03, mit dem Link auf das Programmierhandbuch Arbeitsvorbereitung 10/2015): „das mit
  dem SUPA … ist das noch aktuell?“ – und „aber was ist mit F_HOME?“. Nachgelesen:
  - Arbeitsvorbereitung 10/2015 (840D sl/828D), S. 109, Werkzeugwechselroutine:
    `G0 G40 G60 G90 SUPA X450 Y300 Z300 D0` – „Werkzeugwechselpunkt anfahren“; S. 766 SUPA in
    der Befehlsliste, nichts davon, dass es abgelöst wäre. Grundlagen 03/2010, S. 382: G53 <
    G153 (dazu Basisframe) < SUPA (dazu DRF, überlagerte Bewegung, externe NV, PRESET).
    Dazu S. 513: `SPCON(2)`, `SPOS[2]=…` – die Schreibweise aus P-2026-10-03-25 stimmt.
  - G75 „Festpunkt anfahren“ (Grundlagen 03/2010, S. 406–408): `G75 X0 Z0 FP=1` fährt auf
    Festpunkte aus MD30600 (MKS); die Werte hinter den Achsen zählen nicht; nicht mit
    Radiuskorrektur oder aktiver Transformation.
  - F_HOME steht in keinem der beiden Handbücher: der ShopTurn-Zyklus, der vor jedem
    Werkzeugwechsel zum Werkzeugwechselpunkt fährt (Forum Practical Machinist, 2023, eine
    Y-Drehmaschine mit ShopTurn: der Zyklus ist nicht einsehbar; die Hersteller-Haken in
    CUST_TECHCYC.SPF laufen nur in ShopTurn-Programmen, nicht in G-Code; der Fragende ruft
    F_HOME am Anfang eines G-Code-Programms aus Fusion 360 selbst auf und schreibt vor M6
    `G0 SUPA Y0 D0`). Ob F_HOME ohne ShopTurn-Programmkopf den eingestellten Punkt kennt, ist
    nicht nachgeprüft.
  - Gebaut: Ein Befehl „Zum Wechselpunkt“ ohne `{achsen}` (F_HOME, M-Befehle) steht einmal vor
    jedem Werkzeugwechsel und am Ende – auch ohne Wechselpunkt an der Maschine (bis -25 stand er
    zweimal da: erst X allein, dann alle). Vorbelegt bleibt `G0 SUPA D0 {achsen}`: Es geht an
    jeder 840D, auch ohne ShopTurn. Hilfe „Programm schreiben“ nennt beide anderen Wege.
- **P-2026-10-03-27 – die Einstellungen als Haken, Glätten (S4), Vorschub ohne G93 (S5):**
  Manuel (2026-10-03): „ja, mach das alles mal, vor allem die Optionen im Postprozessor besser
  beschreiben, darstellen, mit Haken machen“. Gebaut, nach Abschnitt 7 und 8 (aber im Fenster
  „Programm schreiben“, je Steuerung gemerkt – S2, an der Maschine, bleibt offen):
  - Links die Einstellungen in Gruppen (Programm, Werkzeugwechsel, Spindel und Kühlung, C-Achse,
    Vorschub, Vorausschau und Glätten), jede mit „?“ an ihre Stelle der Hilfe (`kopfzeile` mit
    Anker); jeder Haken und jeder Befehl mit einem Satz Erklärung, fett geändert, gelb vom
    Hersteller; gezeigt nur, was an der gewählten Maschine gilt; ist ein Haken aus, sind die
    Befehle darunter grau. Rechts die Vorschau. „Zum Wechselpunkt (MKS)“ als Auswahl mit
    freiem Text (Siemens: SUPA, F_HOME, G75).
  - Haken in `Steuerung`: `kommentare`, `satznummern` (N10 … nicht vor %, O-Nummer, Kommentar),
    `kuehlung`, `wechselpunkt`, `c_achse`, `g93`; dazu `glaetten` (Kennungen) und `toleranz`
    (0,001 … 1 mm). `gueltige_aenderungen` nimmt nur, was passt.
  - Glätten je Steuerung (`Glaetten`): Siemens G64, G642, CTOL={toleranz}, SOFT an, COMPCAD aus
    (Option – gelb im Fenster und als Hinweis über der Vorschau); LinuxCNC `G64 P Q` an;
    Mach `G64` an; Fanuc `G08 P1`, `G05.1 Q1` aus (Optionen, nicht nachgeprüft); Haas
    `G187 P3` aus. Siemens nachgelesen: Arbeitsvorbereitung 10/2015, S. 470–471 (CTOL), dazu die
    Befehlsliste. Das `G64` stand bis -26 fest im Siemens-Kopf.
  - S5: ohne G93 F in mm/min = Weg ÷ Zeit des Satzes, der Weg aus X, Y, Z, A, B, C (Rundachsen
    in Grad, X als Radius, ein Bogen als Sehne); G93 und G94 entfallen dann. Geprüft: X42 Z3 C0 →
    X38 Z0 C90 in ⅓ min gibt F270.416.
- **P-2026-10-04-38 – Sprungmarken und Kopf (D-4):** Manuel (2026-10-04): „um es später im
  Programm leichter zu finden … zumindest (für Siemens) Sprungpunkte setzen … die lassen sich ja
  bei Siemens immer mit GOTO anspringen … oben im Kommentar des Programms schon gut Infos, was man
  anspringen kann“; in den Kopf „Werkzeuge mit deren Ausspannlängen zum Halter, Halter … wenn's
  knapp wird, muss darauf hingewiesen werden“; jede Marke ein vollständiger Einstieg („Ja, jede
  Marke vollständig“).
  - Haken „Sprungmarke je Bearbeitung“ (`marken`, an) und der Befehl „Sprungmarke“ (`marke`):
    Siemens `{marke}:` (Name aus der Bearbeitung: groß, Umlaute ausgeschrieben, nur Buchstaben,
    Ziffern und „_“, zwei Buchstaben vorn, höchstens 32 Zeichen, eindeutig – `markenname`), Fanuc
    und Haas `N{n}` für die Satzsuche, LinuxCNC und Mach nur der Kommentar. Marken bekommen keine
    Satznummer, und kein Satz bekommt die Nummer einer Marke; über `satznummer_max` (fünf
    Stellen, Siemens acht) geht es wieder bei N10 los (P-2026-10-25-72).
  - Hinter jeder Marke ein vollständiger Einstieg: Spindel aus, zum Wechselpunkt, `T… M6`,
    Spindel, Kühlung, die Ebene (CYCLE800) neu – auch mit demselben Werkzeug wie davor; ein
    Messstopp nicht. „Auf der Maschine prüfen“ fährt ebenso vor jeder Bearbeitung zum
    Wechselpunkt (die Wechselzeit zählt nur, wo sich das Werkzeug ändert).
  - Der Kopf (mit „Kommentare“): die Marken mit ihrer Bearbeitung; je Werkzeug „T3 Kugel 6 –
    Auskragung 27 mm, Schrumpffutter Ø6 · SK40“ (wie „Auf der Maschine prüfen“ sie rechnet,
    `wegkippen.einspannung`; der vorgeschlagene Halter mit „vorgeschlagen, keiner gewählt“; ohne
    Werkzeug aus der Werkzeugverwaltung nur der Name); „ACHTUNG – knapp: T3 in „Tief“ fräst 26.0 mm
    tief und steht nur 27.0 mm heraus“, wenn eine Bearbeitung ohne Rundachse und Ebene tiefer
    fräst (Oberkante Rohteil bis zur tiefsten Stelle im Vorschub) als die Auskragung weniger 2 mm.
- **P-2026-10-04-51 – die Werkzeuglänge (G43):** Gefunden beim Durchsehen für TCPM: Der Kopf
  hebt die Längenkorrektur mit `G49` auf, der Wechsel schrieb nur `T1 M6` – an LinuxCNC, Fanuc,
  Haas und Mach stünde die Spitze danach um die ganze Werkzeuglänge tiefer als programmiert
  (FreeCADs `linuxcnc_post` schreibt `G43 H` nach dem Wechsel; im Programm des Testteils fehlte
  es). Jetzt der Befehl „Werkzeuglänge ein (Fräse)“ (`laenge_ein`, vorbelegt `G43 H{t}`, an
  Siemens leer: D1 kommt mit dem Wechsel) im ersten Satz nach dem Wechsel, der Z fährt – `G0 G43
  H1 Z15.000`; allein in einer Zeile führe eine Fanuc am Wechselpunkt oben um die Länge hinauf.
  Ist der erste Satz mit Z ein Bohrzyklus, steht die Länge in der Zeile davor. Nicht an der
  Drehmaschine (dort trägt T0101 die Korrektur).
  Ebenso an Siemens: Der Wechselpunkt `G0 SUPA D0 …` schaltet mit D0 die Korrektur ab – folgte
  kein Wechsel (Messstopp; eine andere Ebene ohne Zyklus; Sprungmarken aus), fräste das Programm
  ohne Länge weiter. Jetzt „Werkzeuglänge nach dem Wechselpunkt“ (`laenge_wieder`, an Siemens
  `D1`) im nächsten Satz mit Z (an der Drehmaschine im nächsten Fahrsatz).
- **P-2026-10-04-53 – das Programm nachlesen; die Drehmaschine an LinuxCNC, Fanuc und Haas:**
  - `camaddon/programm_pruefen.py`: liest den Text des Programms wie eine Steuerung – modal
    Bewegungsart, F, Spindel (auch `M1=3`, Haas `M133`), Werkzeug und seine Länge (G43/G49, M6,
    Siemens D0/D1, an der Drehmaschine T0101), Ebene, G93/G94 – und meldet: Bewegung in Z (an der
    Drehmaschine jede) ohne Länge, Vorschub bei stehender Spindel, ohne F oder F0, Kreise mit
    verschiedenen Radien am Anfang und Ende (über 0,002 mm), doppelte Sätze, kein M30.
    `postprozessor.nachlesen` und `nachgelesen_text`; „Programm schreiben“ zeigt es nach dem
    Speichern unter „Gespeichert …“ (rot mit Zeilen, wenn etwas gefunden ist). Am alten
    LinuxCNC-Programm des Testteils (vor -51): 12 271 Sätze ohne Länge; mit -51 bis -53 an
    Testteil, Platte und Schwenkteil (3+2) an allen fünf Steuerungen, mit und ohne Sprungmarken:
    nichts.
  - LinuxCNC übernimmt die Korrektur auch an der Drehmaschine erst mit G43:
    `laenge_ein_drehen` (vorbelegt `G43 H{t}` nur an LinuxCNC), im ersten Fahrsatz nach dem
    Wechsel.
  - An Fanuc (G-Code-System A) und Haas ist G90 an der Drehmaschine der Längsdrehzyklus, G49
    gibt es dort nicht – der Kopf der Fräse (`G17 G21 G40 G49 G80 G90`, seit P-2026-10-25-74 mit
    `G94`) stand bis hier auch an
    der Drehmaschine. Jetzt `kopf_drehmaschine` (statt `kopf` an der Drehmaschine), an Fanuc und
    Haas `G21 G40 G80 G97 G98`. Nicht an einer echten Steuerung nachgeprüft – vor dem ersten
    Lauf in der Simulation ansehen.
- **P-2026-10-04-54 – G93 in jedem Satz, G90 an der Fanuc-/Haas-Drehmaschine:** Der Prüfer
  verlangt in G93 F in jedem Satz im Vorschub (LinuxCNC und die meisten Steuerungen; die Bahnen
  des Addons schreiben es so). Die Flanke und der angestellte Kugelfräser (5 Achsen simultan, an
  allen Steuerungen, mit und ohne G93) und der echte 4-Achs-Job an der Drehmaschine lesen sich
  sauber (in `test_flanke`, `test_angestellt`, `test_postprozessor`). An Fanuc und Haas entfällt
  an der Drehmaschine ein G90 aus der Bahn (`g90_drehen`); G91 bleibt mit Hinweis – dort hieße es
  U und W, die Steuerung hält mit Alarm an, statt falsch zu fahren.
- **P-2026-10-04-55 – TCPM als Haken (5 Achsen simultan):** Manuel (2026-10-03, E-1): „TCPM
  bleibt aus. Es soll auf allen Maschinen gehen … TCPM später als Haken.“ Gebaut: der Haken
  „TCPM – die Steuerung führt die Spitze“ (`tcpm`, aus) in der Gruppe „5 Achsen simultan“, die
  Befehle `tcpm_ein`/`tcpm_aus` – Siemens `TRAORI`/`TRAFOOF`, Fanuc `G43.4 H{t}`/`G49`, Haas
  `G234 H{t}`/`G49`, LinuxCNC und Mach leer (dort hängt es an der Konfiguration). Mit dem Haken
  schreibt das Programm Bahnen mit Werkzeugachse je Satz (Kugel angestellt, Flanke, Wegkippen)
  über `simultan.befehle_mit_tcpm`: wie ohne TCPM auf die Schwenkhöhe und geschwenkt, dann TCPM
  ein, die Spitze im Werkstück (Grundjob) mit den Rundachsen je Punkt, F in mm/min (kein G93),
  TCPM aus, hinauf, Rundachsen in die Grundstellung. Verdichtet wird nur, wo der Punkt über der
  Spitze (Mitte der Kugel, oberes Ende der Schneide) zwischen zwei Sätzen weiter als 0,005 mm von
  seiner Geraden abwiche, wenn die Steuerung die Spitze gerade führt und die Rundachsen linear
  dreht (`abweichung(…, tcpm=True)`). Nach `G49` schaltet der nächste Satz mit Z die Länge wieder
  mit G43 ein. Gerechnet wird erst beim Schreiben (`Abschnitt.befehle_tcpm`); geht es nicht, ohne
  TCPM mit Hinweis. Gemessen: Flanke an der Tasche mit Formschräge 244 statt 245 Sätze (gerade
  Wände – ohne TCPM war kaum etwas zu verdichten), Kugel angestellt an der Kuppel 10 695 statt
  10 699 (Punkte ohnehin alle 0,5 mm); der Gewinn ist die Genauigkeit zwischen den Punkten und F
  in mm/min. Nicht an einer echten Steuerung geprüft – die Kinematik muss in der Steuerung
  eingerichtet sein; vor dem ersten Lauf in ihrer Simulation ansehen.
- **P-2026-10-04-56 – Drehzahl über der Höchstdrehzahl der Maschine:** Die Schnittwerte rechneten
  n aus vc und Ø ohne Grenze – ein Fräser Ø 2 mit vc 350 käme auf 55 700 U/min. Die Steuerung
  begrenzt nur S, F bleibt: an einer Spindel mit 8000 U/min das Siebenfache an fz, Bruchgefahr.
  Jetzt an zwei Stellen: `job_schnittwerte.werte_im_job` (die Höchstdrehzahl der gemerkten
  Maschine aus dem Maschinenspeicher, `drehzahl_grenze`) beim Setzen der Controller, beim
  Vergleich mit der Werkzeugverwaltung und in den Zeiten der Assistenten – n auf die Grenze, die
  Vorschübe im selben Maß; und im Programm als Absicherung (`Maschineninfo.drehzahl_max`): liegt S
  einer Bearbeitung darüber (ein älterer Job, ein Controller von Hand), schreibt es S auf die
  Grenze und alle F dieser Bearbeitung (auch G93 und die Bohrzyklen) im selben Maß, mit Hinweis
  und Kommentar.
- **P-2026-10-04-57 – wie X zu lesen ist:** E4 (a) schreibt X, wie die Maschine es zählt – das
  Programm sagte der Steuerung aber nicht, wie sie es lesen soll; eine LinuxCNC-Drehmaschine in G8
  (Radius) führe ein Durchmesser-X doppelt so weit. Jetzt steht im Kopf an der Drehmaschine
  `durchmesser_ein` bzw. `radius_ein` passend zu „X im Durchmesser“: LinuxCNC `G7`/`G8`,
  Siemens `DIAMON`/`DIAMOF`; Fanuc und Haas legen es per Parameter fest (leer).
- **P-2026-10-04-58 – große Programme:** Nach dem Speichern sagt das Fenster bei Siemens und Fanuc
  ab 2 MB, dass das Programm oft nicht in den NC-Speicher passt – von extern abarbeiten, EXTCALL
  bzw. DNC (`groesse_text`). An Manuels Welle mit 0,2 mm Schrittweite (263 679 Stationen) wird es
  mehrere MB groß.
- **P-2026-10-04-60 – Kommentare nur in ASCII:** Im Kopf und an den Bearbeitungen standen
  Umlaute und Zeichen wie Ø, –, · („Schaftfräser … – Auskragung 31 mm, ER25 · SK40“). Fanuc, Haas
  und Mach lesen ASCII und brechen bei anderen Zeichen ab. Haken `nur_ascii` (an; an Siemens aus):
  `ascii_text` ersetzt (ä → ae, Ø → D, – → -, ° → Grad …), der Rest wird „?“. Der Prüfer meldet
  mit dem Haken jedes Zeichen außerhalb von ASCII (`ZEICHEN`).
- **P-2026-10-04-62 – {werkzeug} im Wechsel; TRACYL nachgelesen:** Der Platzhalter `{werkzeug}` (der
  Name des Werkzeugs, ASCII, ohne Anführungszeichen) für Steuerungen, die Werkzeuge über Namen
  rufen – Siemens mit Werkzeugverwaltung `T="{werkzeug}" M6`; vorbelegt bleibt `T{t} M6`.
  S6 nachgelesen (SINUMERIK live 13, „Cylinder surface transformation“, Siemens 2021): an der
  Drehmaschine `TRACYL(d)` bzw. `TRACYL(d,2)` mit Nutwandkorrektur (braucht eine Y-Achse), Ebene
  G19, Y die Abwicklung auf dem Bezugsdurchmesser d, Z axial, X im Durchmesser; `OFFN` die halbe
  Nutbreite mit G41/G42, die Mittelbahn hin und zurück; `TRAFOOF` aus. Für die Bahnen des Addons
  (Punkt für Punkt, G93) bringt sie keine Genauigkeit – zwischen zwei Punkten fährt C wie Y
  linear; ihr Nutzen ist Handprogrammierung an der Maschine. Nicht gebaut.
- **P-2026-10-04-63 – TCPM nach der Haas-Anleitung (G234) nachgeschärft:** „The rotary axes must
  be at 0 before commanding G234“ und „Tool tip position is not maintained during rapid rotary
  moves. Do not program rapid moves while TCPC is active“ (haascnc.com, G234). Jetzt: Unter TCPM
  wird ein Eilgang mit drehender Rundachse G1 mit der Eilganggeschwindigkeit (an allen
  Steuerungen); `tcpm_bei_null` (Haas): auf der Schwenkhöhe die Rundachsen auf 0, über den ersten
  Punkt, G234, dann im G1 senkrecht auf ihn hinab und auf seine Stellung. G254 (DWO) gehört nicht
  dazu – „G234 cannot be used at the same time as G254“.
- **P-2026-10-04-64 – Haas: angetriebenes Werkzeug rückwärts:** Nachgelesen (haascnc.com, M133):
  M133 vorwärts, M134 rückwärts, M135 aus, P die Drehzahl; M154/M155 C-Achse ein/aus. Das Programm
  schrieb immer M133 – jetzt `M13{m} P{s}` (M133 bzw. M134 nach der Drehrichtung).
- **P-2026-10-05-01 – Heidenhain im Klartext (iTNC 530, TNC 640/620/320):** Manuel (2026-10-05):
  „Heidenhain muss mit rein, aber gibt ja verschiedene, vor allem iTNC 530“ – E1 um Heidenhain
  erweitert. Nachgelesen an einem Programm für die iTNC 530 (Nachwuchsstiftung Maschinenbau,
  „Fussteil Pos. 1“): Satznummern ab 0, `BEGIN PGM name MM`/`END PGM name MM`, `BLK FORM 0.1 Z …`/
  `0.2 …`, Kommentare `;…`, `TOOL CALL 10 Z S5000 F2000`, `M3` allein, `L X+55 Y+35 FMAX`,
  `CC X+39.5 Y+0`/`C X+34 Y-13.955 DR+`, `M30`. Die Drehzahl ändert TOOL CALL (iTNC-530-Handbuch:
  ohne Werkzeugnummer möglich – geschrieben wird mit Nummer, wie CAM-Postprozessoren es tun). Gebaut
  als Dialekt (`Steuerung.dialekt = "klartext"`): Der Postprozessor schreibt wie für jede
  Steuerung, `klartext.uebersetzen` macht am Schluss Klartext – G0 → `L … R0 FMAX`, G1 → `L … R0
  F…` (F nur bei Änderung), G2/G3 in XY → `CC` + `C … DR-`/`DR+` (Vollkreis in zwei Hälften),
  Schraube als `CC` + `CP IPA… IZ… DR±` (P-2026-10-25-73; nur mit gleichem Abstand von Anfang
  und Ende zur Mitte), XZ/YZ in Geraden (0,002 mm), `G53` → `M91`, Bohrzyklen G81/82/83/73/85
  ausgeschrieben (G98/G99), Verweilen mit Zyklus 9, die Drehzahl in den TOOL CALL, Satznummern,
  BEGIN/END PGM mit dem Dateinamen (nur Buchstaben, Ziffern, „_“), BLK FORM aus dem Rohteil des
  Jobs. Die Befehle der Steuerung schon als Klartext: Wechsel `TOOL CALL {t} Z`, Wechselpunkt
  `L {achsen} R0 FMAX M91` (M92 zur Wahl), Marken als Gliederung `* - {marke}`, Glätten Zyklus 32
  (`CYCL DEF 32.0 TOLERANZ`/`32.1 T…`, deutsche Texte), TCPM iTNC 530 `M128`/`M129`, TNC 640
  `FUNCTION TCPM F TCP AXIS POS PATHCTRL AXIS`/`FUNCTION RESET TCPM`. Kein G93 im Klartext: F in
  mm/min wie S5 (die Zeit des Satzes stimmt). 3+2 gerechnet (PLANE SPATIAL seit P-2026-10-05-24). Nachgelesen mit
  einem eigenen Prüfer (`klartext.pruefe`: Nummern, BEGIN/END, TOOL CALL vor dem ersten Weg,
  Drehzahl und M3, F, Kreise mit CC, M30). Im Fenster ohne die G-Code-Felder (G93, Satznummern,
  G43, Bohrzyklen, Schwenkzyklus); die Vorschau folgt dem Dateinamen. Nur für Fräsmaschinen – an
  einer Drehmaschine ein Hinweis (CNC PILOT spricht eine andere Sprache).
- **P-2026-10-05-11 – Moduloachse (Siemens ACP/ACN):** Manuel (2026-10-05) an seiner Siemens:
  „Fehler 16830 Kanal 1 Satz N170 falsche Position bei Achse/Spindel C4 programmiert“. Die Bahnen
  rundum zählen den Winkel fortlaufend (−90, −450 …); eine endlos drehende Achse ist an der
  Steuerung meist eine Moduloachse und nimmt absolut nur 0 … unter 360°. Jetzt: Die Maschine sagt,
  welche Rundachse endlos dreht („Endlos“ an der Betriebsart, die C-Achse der Hauptspindel immer –
  `Maschineninfo.modulo`); für sie schreibt das Programm die Position im Bereich mit der
  Drehrichtung der Bahn – die neuen Befehle `rundachse_plus`/`rundachse_minus` (Gruppe „Rundachse“,
  Siemens `ACP({wert})`/`ACN({wert})`, sonst leer: fortlaufend wie bisher): `C4=ACN(270.000)`.
  Dreht ein Vorschubsatz eine Umdrehung oder mehr, ein Hinweis (ACP/ACN fahren unter 360°; die
  Bahnen des Addons drehen je Satz höchstens 90°); im Eilgang nicht – dort ist die Richtung gleich.
  Das Nachlesen liest `C4=ACN(…)` mit. Andere Steuerungen (Fanuc „Rollover“, Heidenhain) bleiben,
  wie sie sind, bis jemand dort eine Moduloachse meldet.
- **P-2026-10-05-13 – Siemens WORKPIECE:** Manuel (2026-10-05): „WORKPIECE muss doch mit rein!“
  (am 2026-10-04 noch „lass es raus“). Im Kopf das Rohteil des Jobs (`programm(rohteil=…)`, der
  Quader um `job.Stock`): Fräse `WORKPIECE(,"",,"BOX",240,{z0},{z1},{zb},{x0},{y0},{x1},{y1})`,
  Drehmaschine (Stange längs Z, rund in X und Y) `WORKPIECE(,,,"CYLINDER",192,{z0},{z1},{zb},{d})`;
  an einer Fräse mit Bahnen um eine Rundachse keins. Haken „Rohteil für die Simulation“
  (vorbelegt an), die Befehle änderbar. Hergeleitet aus der Programmieranleitung 840D sl
  („Rohteil definieren“: WORKPIECE("<WP>","<RefP>","<NPV>","<Typ>",<Par5>…<Par12>), Par5
  bitcodiert – Bit 4/5 X/Y absolut, Bit 6 Länge Z absolut, Bit 7 Bearbeitungsmaß absolut, Bit 12
  Gegenspindel) und zwei Beispielen (828D `WORKPIECE(,,"","CYLINDER",192,2,-120,-100,90)`, 840D
  `WORKPIECE(,,,"CYLINDER",0,0,-200,-150,100)`: Z0, Länge, Bearbeitungsmaß, Ø). An einer echten
  Steuerung nicht geprüft – die Parameter änderten sich mit den Versionen von Operate; die Hilfe
  sagt, wie man sie mit der Zeile vergleicht, die die Steuerung selbst schreibt.
- **P-2026-10-05-24 – Heidenhain PLANE SPATIAL für 3+2:** Der Schwenkzyklus an Heidenhain (iTNC 530,
  TNC 640/620/320), vorbelegt an wie CYCLE800: `CYCL DEF 7.0 NULLPUNKT` mit `7.1 X…`/`7.2 Y…`/
  `7.3 Z…` auf den Ursprung der Ebene, dann `PLANE SPATIAL SPA… SPB… SPC… TURN MB MAX FMAX SEQ±` –
  die Raumwinkel um X, Y, Z der Maschine in dieser Reihenfolge, also Rz(SPC)·Ry(SPB)·Rx(SPA);
  gleich der Drehung von CYCLE800 achsweise Z, Y′, X″ (SPA = {c}, SPB = {b}, SPC = {a}). SEQ wie
  `_DIR` (+ die Stellung mit dem größeren Wert der ersten Rundachse). Zurück `PLANE RESET TURN MB
  MAX FMAX` und Zyklus 7 auf 0. Die Vorzeichen setzt `klartext.uebersetzen`. Nicht an einer
  Heidenhain-Steuerung ausprobiert – vor dem ersten Lauf in ihrer Simulation ansehen.
- **P-2026-10-25-52 – Homag und Weeke: woodWOP (MPR):** Manuel (2026-10-25), zu Herbert im Forum,
  der an einer Homag unter woodWOP fräst: „es gibt mit sicherheit unterlagen … mach das einfach
  .. generell ... finde ich du solltest auch für die bekantesten steuerungen einen post prozessor
  bauen der perfetkt ist“. woodWOP liest kein G-Code, sondern MPR: Konturen und Bearbeitungen.
  Steuerungen „Homag woodWOP (MPR)“ und „Weeke woodWOP (MPR)“ (Endung `.mpr`, nur `MAT` im Kopf
  verschieden). Der Postprozessor schreibt die Bahn wie sonst, `mpr.uebersetzen` macht daraus:
  - Kopf `[H` (VERSION 4.0, MAT, INCH 0), Variablen L, B, D aus dem Rohteil, `<100 \Werkstck\`.
  - Je Zug im Vorschub eine Kontur `]n` – `$E0 KP` dort, wo der Eilgang endete, `KL` für G1,
    `KA` mit `R` und `DS` (0/1 bis 180° im/gegen den Uhrzeigersinn, 2/3 darüber) für Bögen in XY,
    seit P-2026-10-26-06 in Stücken bis 90° (ein Vollkreis in vier, also nur DS 0/1), R gerundet wie
    die Punkte; Schrauben und Bögen in XZ/YZ in Geraden (0,002 mm). Vorher ein Vollkreis in zwei
    Hälften mit R aufgerundet um 0,001–0,002: woodWOP rechnet die Mitte aus Anfang, Ende und R, und
    nahe 180° verschiebt die letzte Stelle von R sie weit – am Vollkreis Ø 100 lief die Bahn bis
    0,32 mm neben dem Kreis, an Ø 10 0,10 mm; in Stücken bis 90° unter 0,4 µm. X/Y ab der
    Ecke des Rohteils, Z vom Boden (woodWOP: Z = D ist oben).
  - Je Kontur `<105 \Konturfraesen\` mit `MDA="SEN"`/`MDE="SEN_AB"` (senkrecht an und ab),
    `RK="NOWRK"` (die Mittelbahn – so ist sie gerechnet), `ZA="@0"` (die Höhe aus der Kontur),
    `TNO`, `F_` in m/min, `SM="1"` und `S_A` (U/min). Eine Kontur hat nur einen Vorschub:
    Wechselt er (Eintauchen langsamer), gilt der kleinere, das Programm sagt, an wie vielen.
  - Bohrzyklen G81 ff. als `<102 \BohrVert\` (XA, YA, TI ab Oberseite, TNO, F_).
  - Erst alle Konturen, dann die Bearbeitungen in ihrer Folge; die Kommentare als
    `<101 \Kommentar\` (ASCII, je Zeile 80 Zeichen); `!` am Ende; CR LF.
  - Kein Wechselpunkt, keine Kühlung, keine Marken, kein G93 – woodWOP fährt selbst frei und kennt
    die Werkzeuge der Maschine. Rundachsen kann diese Ausgabe nicht (Hinweis).
  - Nachgelesen (`mpr.pruefe`): `[H` … `!`, Bögen mit Radius bis zur Sehne, Vorschub > 0, jede
    Kontur und jedes Element, auf das ein Konturfräsen zeigt, nur ASCII.
  Quellen: HOMAGs „woodWOP FILE-Description (MPR-Format)“ 4.x (eine Abschrift im Netz) und die
  Ausgabe eines WoodWOP-5-Postprozessors, die an einer Homag BOF 211 lief (nur das Format gelesen,
  kein Code übernommen). **Nicht an einer Homag ausprobiert** – Herbert ist gefragt, eine Datei in
  woodWOP zu öffnen.


## 13. Theme im Programmfenster (P-2026-10-08-13)

Manuel meldet im hellen FreeCAD-Theme einen dunklen linken Einstellungsbereich
mit schwarzer und grauer, kaum lesbarer Schrift. Qt füllt den in QScrollArea
eingesetzten QWidget selbstständig aus der Systempalette; FreeCAD färbt den
Dialog über sein eigenes Stylesheet. Der Rollinhalt soll den Dialoghintergrund
durchscheinen lassen, einschließlich leerer Ränder und nach Steuerungswechsel.
Das aktuelle FreeCAD-Theme bleibt maßgeblich, auch im dunklen Theme.
Die bisher fest grauen Erklärungstexte sind dort zu kontrastarm und übernehmen
ebenfalls die normale Theme-Schriftfarbe; Herstellerhinweise behalten ihre Kennzeichnung.

```text
Programm schreiben – aktives FreeCAD-Theme
+ Einstellungen (gleicher Hintergrund) + Vorschau +
| Kommentare / Erläuterungen lesbar    | NC      |
| Steuerung wechseln: weiterhin lesbar|         |
+-------------------------------------+---------+
```

Duplicate-Check: Im Git-Verlauf des Programmfensters gibt es keine entsprechende
Hintergrundkorrektur. FreeCADs installiertes FreeCAD.qss färbt QDialog, aber
absichtlich nicht jeden QWidget; ein Themewechsel allein behebt die zusätzliche
Qt-Hintergrundfüllung nicht. Verwendet werden die öffentlichen Qt-Eigenschaften
der Rollfläche und ihres Inhalts, keine FreeCAD-Datei oder Themevorgabe geändert.

**Akzeptanzkriterium:** Job öffnen und „Programm schreiben“ im hellen sowie dunklen
FreeCAD-Theme anzeigen und die Steuerung wechseln → der gesamte Einstellungsbereich
folgt dem Dialoghintergrund und Manuel kann Beschriftungen und Erklärungen ohne
zusätzliche Erklärung lesen.

**Gebaut und geprüft:** FreeCAD 1.1.4 mit echten FreeCAD-Light-/Dark-Themes auf DP-1.
LinuxCNC, Fanuc und Siemens jeweils neu aufgebaut: der alte Inhalt #202326 sticht
im hellen Dialog #fafafa dunkel heraus; jetzt derselbe gerenderte Hintergrund.
Im dunklen Dialog #2d2d2d ebenfalls identisch. Normale Erklärungen übernehmen
Schwarz bzw. Weiß; kontrastarme feste Grauschrift entfernt. Native NC-Vorschau
und D12-Controller erhalten. Screenshots angesehen, Manuels Sichtprüfung steht aus.

## 14. Gewindebohren (P-2026-10-25-64, W-041)

Manuel, 2026-10-25: „für die bekantesten steuerungen einen post prozessor bauen der perfetkt
ist“; abends: „alle !“. Beim Durchsehen gefunden: FreeCADs Gewinde (`tapping.generate`, 1.1 wie
Wochen-Build) schreibt `G84 X… Y… Z… R… S<Drehzahl> F<Steigung>` – F ist die Steigung in mm, nicht
der Vorschub (FreeCADs eigene Postprozessoren rechnen `F · S` in `_tapping_to_speed`). Unser
Postprozessor nahm F als mm/s: M10 × 1,5 bei 255 1/min stand als `F90` im Programm statt
`F382.5` – beim Gewindebohren muss der Vorschub genau Steigung · Drehzahl sein, sonst reißt das
Gewinde oder der Gewindebohrer. Im Klartext wurde G84 sogar zu `L Z… R0 FMAX` (im Eilgang ins
Loch). „Auf der Maschine prüfen“ zählte die Zeit fast viermal so lang.

**Gebaut:**
- G84 (rechts) und G74 (links) mit S: der Vorschub F = Steigung · Drehzahl (mit der Höchstdrehzahl
  begrenzt beide im selben Maß); im Abfahren ebenso, heraus im Vorschub bis R (wie G85, G89).
- `Steuerung.gewinde` – der Zyklus der Steuerung mit {pit} (Steigung mit Vorzeichen), {s}, {sdac}
  und den Platzhaltern der Bohrzyklen. Siemens: `CYCLE84(RTP, RFP, 0, DP, , DTB, SDAC, , PIT, 0,
  SST, SST1)` nach der Kurzanleitung Programmierung 10.00 (S. 6-65: Gewindebohren ohne
  Ausgleichsfutter); SDAC 3 bzw. 4, damit die Spindel danach läuft wie vorher.
- `Steuerung.gewinde_vorher` – vor dem ersten G84/G74 eines Zyklus. Fanuc: `M29 S…` (Gewinde-
  bohren ohne Ausgleichsfutter; ohne M29 hieße G84 mit Ausgleichsfutter). Haas: nichts (G84 ist
  dort ohne Ausgleichsfutter), LinuxCNC und Mach: G84 mit F = Steigung · Drehzahl.
- Heidenhain: Zyklus 207 „Gewindebohren GS“ (Zyklenhandbuch iTNC 530, 4.3): Q200 0 (R hat den
  Abstand schon), Q201 Tiefe ab R, Q239 Steigung (+ rechts, − links), Q203 = R, Q204 zurück auf die
  Höhe davor (G98) oder R (G99); die Q-Zeilen setzen den Satz fort (` ~`, ohne Nummer), über dem
  Loch `L X… Y… R0 FMAX M99`, schon darüber `CYCL CALL`. „Am Zyklusende steht die Spindel“ –
  danach wieder M3 bzw. M4. Das Nachlesen überspringt die Fortsetzungszeilen.
- Geprüft: `tests/test_postprozessor.py` (alle Steuerungen, rechts und links, begrenzte Drehzahl,
  Heidenhain nachgelesen). Ohne Maschine nicht gefahren – vor dem ersten Lauf in der Simulation
  der Steuerung ansehen (Manuels Regel vom 2026-10-03).

### 14.1 Bohrzyklen der TNC (P-2026-10-25-65)

Bis hierhin schrieb der Klartext G81 ff. als einzelne L-Sätze – lauffähig, aber wer an der TNC
steht, erwartet Zyklen und ändert Tiefe und Vorschub dort. Jetzt (Haken „Bohrzyklen der TNC“,
vorbelegt an – Manuel: „Neues als Haken, vorbelegt an“), nach dem Zyklenhandbuch iTNC 530,
Kapitel 3:
- G81, G82, G83 → `CYCL DEF 200 BOHREN` (Q202 die Zustellung: G83 Q, sonst die ganze Tiefe;
  Q211 das Verweilen von G82), G73 → `203 UNIVERSAL-BOHREN` (Q213 99 Spanbrüche, Q256 0,5 mm
  zurück, Q208 heraus so schnell es geht), G85 → `201 REIBEN` (Q208 = Q206: heraus im Vorschub).
- Wie beim Gewinde: Q200 0, Q203 = R, Q201 die Tiefe ab R, Q204 zurück auf die Höhe davor (G98)
  oder R (G99); neu definiert nur, wenn sich ein Wert ändert; je Loch `L X… Y… R0 FMAX M99`.
  Nur G83 mit mehreren Hüben (2026-12-26): Q200 0,5, Q203 = R − 0,5, Q201 und Q204 von dort. Q200 ist
  bei Zyklus 200 nämlich auch der Abstand, den der Bohrer nach dem Entspanen im Eilgang über der
  letzten Tiefe lässt – mit 0 setzte er im Eilgang auf Grund und Spänen auf. Der erste Eilgang endet
  weiter auf R, Grund und Rückzugshöhe bleiben; die Zwischentiefen liegen 0,5 mm tiefer.
- Die Zahlen wie im Handbuch („Q201=-15“, „Q211=0.1“), die Fortsetzungszeilen mit „~“.
- Aus: ausgeschrieben wie bisher. Gewindebohren bleibt Zyklus 207 (ausgeschrieben ginge es nicht).
- **Vollständiger Einstieg** (2026-12-26): Nach TOOL CALL, einer Marke, PLANE, einem Zyklus, der den
  Bezugspunkt verschiebt oder dreht (7, 247 …), und TCPM ein/aus schreibt der Klartext jede Achse
  und F wieder hin, auch mit derselben Zahl (`_neu_ansagen`; bis dahin nur, was sich änderte: Bei
  demselben Loch X0 Y0 auf zwei Seiten stand in der zweiten Ebene `CYCL CALL` ohne Position). Nennt
  die Bahn nur X oder nur Y, kommt die andere dazu – aber nur im selben Koordinatensystem. Nach dem
  Schwenken oder Verschieben nie: Die Zahl käme aus der alten Ebene. Dort meldet das Nachlesen, dass
  das Programm schneidet, bevor X, Y und Z dastehen (`programm_pruefen.EINSTIEG`).
- **Ein Merkfeld für den Zyklus** (2026-12-26): M99 und CYCL CALL fahren den zuletzt definierten
  Bearbeitungszyklus, gleich welcher Art (Zyklenhandbuch iTNC 530). Bohren und Gewinde merkte sich
  der Klartext getrennt: Bohren, Gewinde, dieselbe Bohrung noch einmal – der Bohrer rief Zyklus 207;
  dasselbe Gewinde um eine andere Bohrung herum – der Gewindebohrer rief Zyklus 200. Jetzt gibt es
  nur `zyklus_def`, und jeder TOOL CALL, jedes Schwenken und jede Marke löscht ihn. Zyklen, die
  sofort wirken (7, 9, 32, 247 …), ersetzen ihn nicht. Das Nachlesen meldet einen Ruf, dessen
  Zyklus vor dem letzten TOOL CALL definiert ist (`programm_pruefen.ZYKLUS`).

## 15. GRBL 1.1 (P-2026-10-25-66, W-041)

Nach dem README „List of Supported G-Codes in Grbl v1.1“: kein M6, keine Bohrzyklen G81–G89, kein
G98/G99, keine Länge je Werkzeug (nur G43.1), kein G64, keine Rundachsen; M7 ist meist nicht
einkompiliert.
- Werkzeugwechsel: `M0` (Halt) nach dem Kommentar mit dem Werkzeug – einsetzen, Z antasten,
  weiter. Kopf ohne `%` und ohne G49, Nebel als M8.
- Bohrzyklen ausgeschrieben (`Steuerung.zyklen_ausschreiben`, `_zyklus_ausgeschrieben`): über das
  Loch, im Eilgang auf R, im Vorschub hinein – G83 in Zustellungen mit Rückzug auf R (0,5 mm
  darüber wieder im Vorschub), G73 mit Spanbruch, G82 mit G4, G85 heraus im Vorschub –, zurück
  auf die Höhe davor (G98) oder R (G99).
- Gewindebohren geht nicht (kein Gleichlauf): Hinweis, keine Bewegung. Rundachsen im Programm:
  Hinweis (`Steuerung.rundachsen`).
- Marken als Namen im Kommentar ohne vollständigen Einstieg (`einstieg_je_marke` aus – sonst je
  Bearbeitung ein Halt).
- Geprüft: `tests/test_postprozessor_grbl.py`.

## 16. Der Programmkopf: Werkzeugliste, Sprungmarken, ANFANG (P-2026-10-25-66)

Manuel, 2026-10-25 nachts: „werkzeugliste am anfang mit ausspannlängen, durchmesser, und länge
von spindelnase … welches werkzeug für welche bearbeitung benutzt wird und eben auch die sprung
namen damit man danach suchen kann und bei einem 14834834 zeilen programm schnell von a nach b
kommt auch am anfang ein Anfang sprungpunkt“ – „und das bei jedem post prozessor !!!“.
- Sprungmarken: vorn `ANFANG – Programmanfang – hierher zurück`, dann je Bearbeitung ihr Suchtext
  (der Name; bei Fanuc/Haas „N3 = RAEUMEN_T1“), die Bearbeitung und ihr Werkzeug.
- Werkzeuge (Haken „Werkzeugliste im Kopf“, vorbelegt an): je Werkzeug „T3 Kugel 6“, darunter
  „Ø 6 mm · Auskragung 27 mm · ab Spindelnase 107 mm · Schrumpffutter …“ (aus der
  Werkzeugverwaltung und dem Magazin – `reichweite.werkzeuglaenge`; geschätzt mit „ca.“ und
  „Länge geschätzt – in der Werkzeugverwaltung eintragen“; ohne Werkzeugverwaltung nur der Ø),
  dann „für: FLACH, TIEF“ (je Zeile höchstens 4).
- Die Marke ANFANG im Programm: Siemens `ANFANG:`, Heidenhain `* - ANFANG`, sonst `(ANFANG)`;
  Steuerungen ohne Marken mit Namen (LinuxCNC, Mach, Fanuc, Haas, GRBL) schreiben je Bearbeitung
  „(RAEUMEN_T1 – Räumen T1)“ – so findet die Suche den Namen.
- Für jede Steuerung derselbe Kopf; woodWOP trägt ihn in den Kommentarblock (KM-Zeilen).
- Geprüft: `tests/test_programmkopf.py`, `test_postprozessor_grbl.py`, `test_mpr.py`.

## 17. Mazak EIA/ISO (P-2026-10-25-68, W-041)

Nach dem Programmierhandbuch MAZATROL MATRIX EIA/ISO (H740PB0030E), G-Code-Reihe M (Fräsen):
wie Fanuc (Programmnummer, G43 H, G81–G85 und G73 mit denselben Adressen, Satznummer als Marke),
dazu:
- Gewindebohren synchron als **G84.2** (rechts) und **G84.3** (links), **F ist die Steigung**
  (14-5-21: „f0 : Feed rate (in pitch)“) – `Steuerung.gewinde_g`, `gewinde_f_steigung`. Ohne die
  Option „synchronous tapping“ meldet die Steuerung Alarm 952.
- 5 Achsen mit TCPM: G43.4 H… / G49 (Tabelle der G-Codes: „Tool tip point control (Type 1) ON“).
- Endung `.eia`. Okuma (OSP) und Brother: die Handbücher waren nicht erreichbar (Seiten mit
  Bot-Prüfung bzw. abgelaufenem Zertifikat) – nicht gebaut, bis eins vorliegt.

### 14.2 Gewindebohren synchron oder mit Ausgleichsfutter (P-2026-10-25-69)

Haken „Gewindebohren synchron (ohne Ausgleichsfutter)“ (`Steuerung.gewinde_synchron`) – nur bei
Steuerungen, die beides verschieden schreiben (`gewinde_waehlbar`; Haas nicht: G84 ist dort immer
synchron):

| Steuerung | an | aus |
|---|---|---|
| Siemens | CYCLE84 | CYCLE840(…, SDR 0, SDAC, ENC 1, , PIT) – Kurzanleitung S. 6-66 |
| Heidenhain | Zyklus 207 (danach M3/M4) | Zyklus 206, Q206 = F (kehrt selbst um) |
| Fanuc | M29 S… vor G84 | G84 |
| Mazak | G84.2/G84.3, F = Steigung | `{g} Z… R… F… H0` (asynchron, Handbuch 14-5-21) |
| LinuxCNC | `G0 Z{rfp}` / `G33.1 Z{dp} K{pit_abs}` / `G0 Z{rtp}` (Drehgeber) | G84 – vorbelegt aus |

Dazu: G80/G98/G99 entfallen nur, wenn **alle** Bohrzyklen eine Vorlage haben – hat nur das
Gewinde eine (LinuxCNC G33.1), behalten G81 ff. ihre Rückzugsebene. Neue Platzhalter `{pit_abs}`,
`{g}`; `Steuerung.wirksam()` setzt bei „aus“ die Befehle mit Ausgleichsfutter ein.

## 18. Nächstes Werkzeug vorwählen; jede Bohrvorlage gilt (P-2026-10-25-70)

- Gleich nach dem Werkzeugwechsel das nächste andere Werkzeug der Folge vorwählen
  (`Steuerung.vorwahl` mit {t}, {werkzeug}; Haken `werkzeug_vorwahl`, vorbelegt an): LinuxCNC,
  Siemens, Fanuc, Mazak, Mach „T{t}“, Heidenhain „TOOL DEF {t}“; Haas, GRBL, woodWOP leer; an der
  Drehmaschine nie (T dreht dort den Revolver). Das Magazin holt es heran, während das jetzige
  fräst – Manuels Rechnung mit 10 s je Wechsel (W-040).
- Jede gesetzte Bohrzyklus-Vorlage gilt, auch wenn eine andere leer ist (bis hierhin: eine
  geleerte Vorlage schaltete bei Siemens alle CYCLE8x ab); G80/G98/G99 entfallen nur, wenn alle
  gesetzt sind.
- Warten, bis die Spindel läuft (Haken `hochlauf_warten`, Feld `verweilen` mit {sek}): nach
  M3/M4 die Hochlaufzeit der Spindel an der Maschine (`Maschineninfo.hochlauf` je Spindel – an der
  Fräse die mit der Werkzeugaufnahme). Vorbelegt an bei GRBL, LinuxCNC, Mach; LinuxCNC/GRBL/Haas
  `G4 P{sek}`, Siemens `G4 F{sek}`, Fanuc/Mazak `G4 X{sek}` (X mit Punkt: Sekunden – Mazak
  Handbuch 8-1), Heidenhain Zyklus 9. Ohne eingetragene Zeit an einer Spindel ein Hinweis.

## 19. Nullpunkt aus dem Job (P-2026-10-25-71)

- Haken `nullpunkt_setzen`, **vorbelegt an** (Manuel, 2026-10-26: „ja“; Heidenhain vorbelegt
  aus – welche Zeile der Preset-Tabelle G54 heißt, legt jede Werkstatt fest): der erste
  Nullpunkt des Jobs (`Job.Fixtures`; bei einer Ebene die des Grundjobs – dieselbe Aufspannung)
  am Anfang und in jedem Einstieg hinter einer Marke, vor dem Wechselpunkt (er kann in WKS
  zählen) und vor dem Schwenken (Heidenhain: Zyklus 247 setzt Zyklus 7 zurück, PLANE bleibt).
  Im Kopf „Nullpunkt: G54“, bei anderem Befehl „– im Programm G505“.
- Nummer aus FreeCADs Schreibweise (`Post/Processor.py`, `_FIXTURE_WORD`): G54 … G59 → 1 … 6,
  G59.1 … und G54.1 P1 … → 7 … (`nullpunkt_nummer`). Die ersten `nullpunkt_grund` mit
  `nullpunkt` ({g} G54 … G59, {nr}, {nn}), die übrigen mit `nullpunkt_weitere` ({e} = nr − 6):
  LinuxCNC G59.{e}, Siemens bis G57, dann G5{nn} (G505 …; G58/G59 sind dort axial), Fanuc und
  Mazak G54.1 P{e}, Haas G154 P{e}, Mach G59 P{nr}, Heidenhain `CYCL DEF 247 BEZUGSPUNKT SETZEN`
  mit Q339=+{nr}, GRBL nur G54 … G59, woodWOP keiner. Ohne Befehl und bei mehreren Nullpunkten
  ein Hinweis (das Programm wählt den ersten).

## 20. Meldung beim Messstopp (P-2026-10-25-76)

- Felder `meldung` ({text}) und `meldung_aus`: vor dem Halt (M0) des Messstopps eine Meldung für
  den Bediener, „Messstopp: messen, dann NC-Start“ (`pp.meldung.messstopp`), nach dem Start weg.
  Siemens `MSG("{text}")` / `MSG()` (Meldezeile), LinuxCNC `(MSG, {text})`; Fanuc, Haas, Mazak
  leer – mit Makro-Option ginge `#3006=1 ({text})` (hält selbst an, steht im Tooltip).
- Reihenfolge am Halt: Tür auf, Meldung, M0, Meldung weg, Tür zu.

## 21. Fanuc G68.2 (P-2026-10-25-77; W-041)

- `schwenken` „G68.2 X{x0} Y{y0} Z{z0} I{i} J{j} K{k}“ + „G53.1“, `schwenken_aus` „G69“, Haken
  `schwenkzyklus` an Fanuc **vorbelegt aus** („Tilted Working Plane“ ist eine Option; ohne sie
  rechnet das Programm die Rundachsen wie bisher). {i} {j} {k}: Eulerwinkel mit
  R = Rz(i) · Rx(j) · Rz(k) (`schwenken.euler_zxz`; β 0 oder 180°: α allein).
- `Steuerung.schwenken_aus_zuerst` (Fanuc): G69 vor Nullpunkt, Wechselpunkt (G53), Messstopp,
  Programmende und jeder neuen Ebene; dann – G69 dreht nicht zurück, G53.1 fährt nicht frei – oben
  die Rundachsen auf 0 (`_schwenken_aus` ohne Zyklus), erst danach G68.2 der nächsten Ebene; ein
  Wechsel der Ebene ohne Werkzeugwechsel fährt dafür zum Wechselpunkt.
- Mazak (EIA) kennt laut Handbuch kein G68.2 (dort G68 mit Achse und Winkel): ohne Zyklus.
- Haas G268/G269 (haascnc.com, „Feature Coordinate System“, nachgelesen 2026-10-25): G268 fährt
  nichts – die Rundachsen (B, C) müssen vorher stehen, G43 vorher aktiv sein, danach die Lage neu
  anfahren; I, J, K drehen um X, Y, Z des Werkstücks, Q die Reihenfolge (Q123 vorgegeben, Q321).
  Ohne gesicherte Vorzeichen der B/C-Achsen an der UMC nicht gebaut: Haas schreibt ohne Zyklus. `programm_pruefen` zählt G4, G10, G52, G68, G68.2, G68.5
  nicht als Bewegung.

## 22. Aus der Ebene: die Rundachsen auf 0 (P-2026-10-25-78)

- `CYCLE800()` löscht nur die Schwenkframes (Siemens: „Resets the swivelled plane (deletes the
  swivel frame)“); dass es die Rundachsen zurückdreht, steht nirgends. Ging es danach ohne Ebene
  weiter, lief die Bearbeitung mit schräg stehendem Werkzeug – ohne Werkzeugwechsel sogar ohne
  Freifahren. Jetzt (`Steuerung.schwenken_aus_dreht`, an nur bei Heidenhain „PLANE RESET TURN“):
  in eine Bearbeitung ohne Ebene und am Programmende erst zum Wechselpunkt, dann `CYCLE800()`,
  dann die Rundachsen auf 0 (ohne Wechselpunkt vorher auf die Schwenkhöhe).
- Die Rundachsen auf 0 stehen mit ihrem Namen an der Maschine (`_adresse`: Siemens „C4=0.000“) –
  auch ohne Zyklus; bis hier der bloße Buchstabe.
- Die Beispielmaschine GROB G550 hat 2 s Hochlaufzeit (bis hier 0: LinuxCNC wartete nicht, ein
  Hinweis bei jedem Programm).

- **Hinein am Schwenktisch: erst X/Y, dann Z (2026-12-26):** Nach dem Schwenkzyklus stehen X/Y noch
  über dem Ende der letzten Bearbeitung; dort steht nach dem Drehen vielleicht das Spannmittel. „Erst
  über den Punkt, dann hinab“ gilt deshalb auch in der Ebene, nach einem Werkzeugwechsel wie mit
  demselben Werkzeug, mit und ohne Sprungmarken – wenn Z oben steht (Wechselpunkt in Z an der
  Maschine, `CYCLE800` mit _FR 1, 2 oder 4, `PLANE … MB MAX`: `_faehrt_frei`) und das Werkzeug im
  Programm längs Z steht (`_laengs_z`). Am Schwenkkopf liegt X/Y der Ebene schräg im Raum: dort
  bleibt „erst Z, dann X/Y“. `MB MAX` und _FR 4 ziehen längs des Werkzeugs zurück, wie es gerade
  steht: Aus einer Ebene am Schwenkkopf heraus (bei 90° waagerecht) steht Z danach nicht oben – mit
  demselben Werkzeug weiter bleibt es dort bei „erst Z“ (`_faehrt_frei(…, laengs)`), außer es kommt
  vom Wechselpunkt. Ohne Zyklus unverändert (Schwenkhöhe, über den Punkt, hinunter).

- **Ohne Schwenkzyklus: wo der Nullpunkt liegen muss (`ebenen_lage.py`, 2026-12-26):** Die Punkte
  enthalten die Lage des Nullpunkts zu den Drehachsen des Tischs; 1 mm höher gespannt sitzt eine
  Fläche bei 90° 1,41 mm daneben. `ebenen_lage.lage` liest sie aus derselben Abbildung, die die
  Punkte rechnet (der Fixpunkt je gedrehter Rundachse), `Schwenkung.lage` trägt sie; Programmkopf und
  Einrichtblatt schreiben dieselben Sätze (`saetze`). Eine Achse am Kopf hat keinen Fixpunkt: dort
  zählt die Werkzeuglänge, sie steht je Werkzeug da. Hinweis mit Knopf „Nullpunkt eintragen …“ im
  Fenster, solange weder Spannmittel noch Nullpunkt eingetragen sind. Mit Zyklus nichts davon.
  Ist „Auf der Maschine prüfen“ schon offen, holt der Knopf es nach vorn; gehört es zu einem anderen
  Teil, schließt er es (sein Nullpunkt bleibt dort) und öffnet es für dieses. Das Einrichtblatt
  schließt eine nur dafür geöffnete Maschine wieder und lässt das aktive Dokument, wie es war.

## 23. Programmnummer je Job (P-2026-10-25-79)

- Fanuc und Mazak „O{nummer:04d}“, Haas „O{nummer:05d}“ im Kopf (auch an der Drehmaschine);
  `Steuerung.programmnummer_max` 9999 bzw. 99999 (0: keine). `pp.programm(…, nummer=1)`, am Job
  `CamAddonProgrammnummer` (ausgeblendet), im Fenster ein Feld neben der Datei – nur, wenn der
  Kopf `{nummer` enthält. Bis hier stand fest „O0001“: zwei Programme überschrieben sich an der
  Maschine.

## 24. Bohren an der Drehmaschine ausgeschrieben (P-2026-10-25-80)

- An jeder Drehmaschine `_zyklus_ausgeschrieben` (wie GRBL): Siemens kennt G81 ff. nur im
  ISO-Modus (bis hier stand „G81 …“ und „G98“ im Siemens-Programm – Alarm), CYCLE81 bohrt in G18
  längs Y; Fanuc-Drehmaschinen (System A) haben kein G81; LinuxCNC bohrt in G18 längs Y. X im
  Durchmesser (`x_durchmesser`), das Verweilen von G82 mit `Steuerung.verweilen` (Siemens G4 F,
  Fanuc G4 X; bis hier immer G4 P). Gewindebohren an der Drehmaschine: weggelassen mit Hinweis
  `pp.hinweis.gewinde_drehen`.
- Die Linearachsen der Maschine (`Maschineninfo.linear`, aus den NC-Namen der Betriebsarten
  „Linear“): Nur an einer Drehmaschine, deren Modell X und Z kennt, aber kein Y (`_ohne_y`), fällt
  „Y0“ weg – FreeCADs Bohren schreibt Y0 –; ein anderes Y bleibt (die Steuerung hält an, statt an
  der falschen Stelle zu bohren) mit Hinweis `pp.hinweis.achse_fehlt` (P-2026-10-25-81). Eine
  Fräse oder ein Modell mit anders benannten Achsen („Hub“) bleibt unberührt (P-2026-10-25-90:
  bis dahin fiele dort „Z0“ weg).

## 25. Winzige Bögen (P-2026-10-25-84)

- Ein Bogen, dessen Anfang und Ende auf die Stellen des Programms gerundet gleich stünden, liest
  jede Steuerung als Vollkreis (G2 X20.000 Y5.000 I5.000 J0.000 – eine ganze Runde statt
  0,005°). `_winziger_bogen`: ist er keiner über fast 360° (der Drehsinn entscheidet – das Ende
  liegt in Fahrtrichtung knapp hinter dem Anfang), wird er eine Gerade zum Ende (höchstens die
  Bogenhöhe daneben, unter der letzten Stelle). Fast volle Bögen und echte Vollkreise bleiben.
- Klartext: eine Schraube mit unter 0,01° Drehung als Gerade, kein „CP IPA+0“.
- An Manuels Taster-Teilen (3600 Bögen) kam keiner vor; FreeCADs eigene Operationen können solche
  Bögen aus der Geometrie erzeugen.

## 26. Wörter ohne Leerzeichen (P-2026-10-25-85)

- Haken `leerzeichen` (an): aus „G1X10.000Y5.000“ – C-Ring 10,9 %, 4-Achs-Nase 9,8 % kleiner.
  Nur mit `ohne_leerzeichen_moeglich` (LinuxCNC, Fanuc, Mazak, Haas, Mach, GRBL); Siemens nicht
  („SUPA D0“ → „SUPAD0“), Klartext und woodWOP nicht. Kommentare bleiben (`_ohne_leerzeichen`
  nach den Satznummern). `programm_pruefen` liest Wörter auch ohne Leerzeichen (`_zerlegen`,
  G53/G28/G75 aus den G-Codes).

## 27. Eigene Befehle vor und nach dem Werkzeugwechsel (P-2026-10-25-86)

- Felder `vor_wechsel` (nach dem Wechselpunkt, vor `T… M6`) und `nach_wechsel` (nach dem Wechsel
  und der Vorwahl), {t} und {werkzeug}, vorbelegt leer – etwa „M1“ davor, an GRBL das Antasten mit
  der Tastplatte danach (G38.2, G10 L20).

## 28. Kommentare in Großbuchstaben; Klartext ohne Sätze unter der letzten Stelle (P-2026-10-25-87)

- Haken `grossbuchstaben` (Fanuc, Mazak an): jeder Kommentar (`_kommentar`) groß – ältere
  Fanuc-Steuerungen nehmen in Kommentaren keine Kleinbuchstaben (andere CAM-Postprozessoren für
  Fanuc lassen ebenso nur Großbuchstaben zu).
- Klartext (`gerade`): eine Achse nur, wenn sich ihr gerundeter Wert ändert, sonst kein Satz –
  die Zufallsprobe fand „L Y+14.774 R0“ dreimal hintereinander (ein kleiner Bogen in YZ in
  Geraden).
- LinuxCNC mit „Gewindebohren synchron“ (`gewinde_drehen`): an der Drehmaschine G33.1 längs Z
  (die Vorlage gilt in jeder Ebene), X im Durchmesser (P-2026-10-25-88).

## 29. Operationen ohne Arbeit (P-2026-10-25-91)

- Eine Operation, deren Bahn nur Eilgänge und Kommentare hat (`_arbeitet`: kein Vorschub, kein
  Bohrzyklus, kein Antasten, kein M-Befehl), bekommt keinen Abschnitt mit Werkzeugwechsel, Spindel
  und Kühlung mehr, sondern einen ohne Werkzeug mit Hinweis `pp.hinweis.leer` (W-038: der
  Assistent legte am 5-Achs-Testteil „tief“ ein leeres „3D-Schruppen T1“ an – das Programm
  wechselte dafür das Werkzeug). Ein Messstopp (seine Zeilen: M5, M9, M0) und eigene Operationen
  mit M-Befehlen bleiben.
- Der Messstopp ist keine Bearbeitung (P-2026-12-12-11, -14): Sein Abschnitt schaltet weder die
  Spindel (auch nicht den Werkzeugantrieb der Drehmaschine) noch die Kühlung seines Werkzeugs ein.
  Vor dem Halt steht „Spindel aus“ immer – mit dem Befehl der Spindel, die läuft, sonst mit dem
  des Antriebs seines Werkzeugs (Siemens-Drehmaschine „M3=5“, nicht M5 der Hauptspindel).
  „Kühlung aus“ steht dort nur, wenn sie nicht schon aus ist: Hat die Bearbeitung davor sie
  ausgeschaltet, entfällt das rohe M9; hat das Programm sie noch nie geschaltet (auch Haken
  `kuehlung` aus), bleibt es. Nach dem Halt schaltet die nächste Bearbeitung beides selbst ein.

## 30. TRANSMIT an der Stirnseite (P-2026-10-26-03)

- Manuel, 2026-10-26: Die CLX550 hat die Option TRANSMIT/TRACYL. Haken `transmit` (Gruppe
  „C-Achse“, nur Drehmaschine, vorbelegt aus – ohne die Option hält die Steuerung mit Alarm),
  Befehle `transmit_ein`/`transmit_aus` (Siemens `TRANSMIT`/`TRAFOOF`; leer bei den anderen).
- Ein Stirnseiten-Abschnitt (`abschnitt.stirn`, `info.stirn`) mit Haken: die Bahn des Jobs um die
  Drehmitte verschoben (`_verschoben(-mx, -my)`), ohne X/Y/C-Umrechnung; Bögen bleiben Bögen.
  Davor C-Achse an (`c_ein`, SPOS), `DIAMOF` (wenn X im Durchmesser), `TRANSMIT`, `G17`; danach
  `TRAFOOF`, `kopf_drehen` (G18), `DIAMON`. X wird dazwischen nicht verdoppelt; keine C-Wörter.
- Am Prüfteil (Tasche an der Stirnseite, `tests/test_stirnseite.py`): 113 statt 865 Zeilen („C dreht
  mit“), 113 statt 135 („C in Schritten“); jeder Schnittpunkt liegt auf dem 72-Eck; nachgelesen
  ohne Befund.
- Mit TRANSMIT gilt X im Radius und Y gedacht, auch an einer Drehmaschine ohne Y (dafür ist
  TRANSMIT gemacht): Bohrungen ausgeschrieben ohne Verdoppeln, „Y0“ bleibt stehen, kein Hinweis
  „Achse fehlt“ (`info_zyklus`; P-2026-10-26-05 – vorher „G0 X20.000“ statt X10 und ein
  fehlendes Y0, das Werkzeug wäre bei Y20 geblieben).
- Der Haken steht nur, wo die Vorlage `transmit_ein` füllt (Siemens). Fanuc `G12.1`/`G112` und
  Haas `G112` nicht gebaut: Dort fahren X und C (Fanuc: C als gedachte Linearachse), und ob X im
  Radius oder Durchmesser zählt, legt ein Parameter fest (Haas Setting 285) – ohne Handbuch und
  Maschine nicht prüfbar (P-2026-10-26-04).
- **Werkzeug ohne bekannten Antrieb** (`_antrieb_fehlt`): An der Drehmaschine mit C-Achse bleibt eine
  Bearbeitung mit Drehzahl – an der Stirn, rundum, auch Bohren in der Mitte – aus dem Programm, wenn am
  Platz des Werkzeugs keine Spindel steht oder sie keine Nummer im NC-Namen hat
  (`Maschineninfo.antrieb_ohne_nummer`). Bis dahin stand dort das nackte M3: die Hauptspindel mit dem
  Teil, das als C-Achse stehen muss. Grund als Kommentar und Hinweis; `Programm.ohne_antrieb` nennt dem
  Fenster die Plätze, sein Knopf öffnet „Maschine bearbeiten“ am Platz oder an der Spindel. Ohne Maschine,
  an der Fräse und an der Drehmaschine ohne C-Achse bleibt M3.
- TRACYL nicht gebaut: Es rechnet auf einem einzigen Zylinderradius; die Mantelbahnen
  (4-Achs-Bearbeitung) wechseln den Radius. Gäbe es eine Operation auf festem Radius (Nut auf dem
  Mantel), käme `TRACYL(d)` dazu.
- **Ohne TRANSMIT stehen Bögen als kurze Geraden im Programm** (`stirnseite.ohne_boegen`, höchstens
  `BOGEN_TOLERANZ` = 0,002 mm neben dem Bogen). Bis dahin stand ein Kreis in X/Y unter dem G18 aus dem
  Kopf: ein Alarm, oder – mit J 0 – ein Bogen in Z ins Teil. G17 schreibt das Programm nicht, weil die
  Länge des Werkzeugs dabei die Achse wechseln kann: An Siemens legen das zwei Settingdaten fest (42940
  `TOOL_LENGTH_CONST`, 42950 `TOOL_LENGTH_TYPE`; mit 42950 = 2 und 42940 = 0 wirkt Länge 1 in G18 in X,
  in G17 in Y); Mazak nimmt G17 im Drehbetrieb nicht an; für Fanuc, Haas, LinuxCNC und Mach ließ es sich
  nicht belegen. Steht unter „Anfang an der Drehmaschine“ (`kopf_drehen`) G17, bleiben die Bögen.
  Ebenenbefehle aus der Bahn entfallen an der Stirn. Hobelbahnen haben nur Geraden.
- `programm_pruefen` meldet an der Drehmaschine einen Bogen mit Y oder J unter G18 (`EBENE`) und rechnet
  X im Durchmesser auf den Radius um (`x_durchmesser`, danach DIAMON/DIAMOF, G7/G8). G98/G99 beendet
  dort G93 (Fanuc, Haas).

## 31. Gegenprobe für woodWOP (P-2026-10-26-06)

- `test_postprozessor_nachfahren`: die MPR-Datei zurück in Koordinaten des Jobs (`mpr_lesen`: ab
  der Ecke des Rohteils, Z vom Boden; die Mitte jedes KA so, wie woodWOP sie aus Anfang, Ende, R
  und DS rechnet). Jeder Vorschubsatz des Jobs steht in derselben Folge als Element (`im_mpr`:
  ein Bogen darf in Stücke geteilt, eine Schraube in Geraden zerlegt sein), mit Werkzeug und
  Drehzahl; jeder Bogen mit dem Drehsinn des Jobs und an sieben Stellen höchstens 0,003 mm neben
  seinem Kreis; der Vorschub einer Kontur ist der kleinste ihrer Sätze; die Bohrungen
  (`<102 \BohrVert\`) mit Lage, Tiefe und Werkzeug wie die Zyklen im Job.
- Am C-Ring (Platte und Rundmaterial) und an der Platte mit Zapfen: 28 220, 24 004 und 6094
  Elemente ohne Befund. Gegenprobe der Gegenprobe: mit Bögen bis 180° in einem Stück meldet sie
  „0,010 mm neben dem Kreis“ an der Platte.- Klartext: Die Gegenprobe prüfte nur die Endpunkte. Jetzt auch jeden Bogen (C in Hälften, CP):
  der Pol (CC, modal) ist die Mitte des Jobs, DR wie G2/G3, eine Gerade nie als Bogen. An allen
  Beispielen ohne Befund; ein Pol 0,01 mm daneben und ein falscher Drehsinn werden gemeldet.- Drehmaschine: das Rundum-Programm der Nase (236 061 Vorschubsätze) an einer Drehmaschine wie
  Manuels CLX550 (X im Durchmesser, C4 der Hauptspindel) für Siemens, Fanuc, Haas, LinuxCNC und
  Mazak, gelesen, wie die Maschine es fährt (`an_der_drehmaschine`: X halbiert, „C4=ACP/ACN“ als
  Moduloachse fortlaufend) – Satz für Satz wie im Job, ohne Befund.- Dazu an der Drehmaschine jeder Haken jeder G-Code-Steuerung einzeln umgeschaltet (die ersten
  3000 Sätze je Operation der Nase): nachgelesen ohne Befund, Satz für Satz wie im Job; ohne G93
  nur die Lage (F in mm/min, S5). Gefunden: Ohne G93 sagte der Kommentar der Rundum-Bahn weiter
  „Vorschub G93“ – jetzt „Vorschub mm/min“ (P-2026-10-26-07).- 3+2 (`test_schwenken`): jeder Vorschubsatz der Operation auf der Schräge (4552) bei Siemens und
  Fanuc mit Zyklus (CYCLE800, G68.2) in Koordinaten der Ebene, ohne Zyklus (Siemens mit Haken aus,
  Fanuc, LinuxCNC, Haas, Mazak, Mach) mit der Drehung der Ebene gerechnet – in derselben Folge,
  höchstens 0,0015 mm daneben; 0,01 mm daneben wird gemeldet.

## 32. Messen statt Halt (Plan C3b, P-2026-10-31-19)

- Der Messstopp aus „Weiter bearbeiten“ trägt nach „(MESSSTOPP)“ die Zeile „(MESSEN {art} X… Y…
  LX… LY… | D… Z… OBEN… TOL…)“ (`messstopp.merkmal_zeile`; `messen.merkmal` + `soll`: Mitte, Soll
  nach dem Aufmaß der Operation davor, Messhöhe, in Koordinaten des Jobs).
- Felder `taster` (Werkzeugnummer), `taster_ein`, `taster_aus`, `messen_tasche`, `messen_zapfen`,
  `messen_bohrung`, `messen_welle` mit {t} {n} {x} {y} {z} {lx} {ly} {d} {tol} {oben} {sicher}
  {ueber} {absenken}, mit Vorzeichen {x_vz} … {sicher_vz}, Grenzen {lx_max} {lx_min} {ly_max}
  {ly_min} {d_max} {d_min}. Mit Taster und Vorlage der Art: am M0 des Messstopps der Wechsel auf
  den Taster (vor_wechsel, wechsel_fraesen, nach_wechsel), Taster ein, Zyklus, Taster aus – kein
  M0; danach wechselt die nächste Bearbeitung ihr Werkzeug neu ein. Sonst der Halt wie bisher.
- Vorbelegt (nur prüfen, keine Korrektur; Quellen im Kopf von `MESSEN_SIEMENS`):
  - **Siemens** (Operate): `CYCLE977(5|6|1|2,,,1,…)` in der Folge der PROC-Zeile, danach
    `IF (ABS(_OVR[16])>{tol}) …` → `MSG` + `M0`; die alte 840D („Siemens 840D (alt)“, GUD-Variablen
    und `_KNUM=0`) bitte selbst eintragen.
  - **Heidenhain** 423/424/421/422 mit Q309 = 1, Q330 = 0, Größt-/Kleinstmaß absolut; TNC 640 mit
    Q423/Q365/Q498/Q531, iTNC 530 ohne. `TCH PROBE` lässt klartext.py unverändert durch.
  - **Fanuc, Haas** (Renishaw Inspection Plus): `G65 P9832`, `P9810` auf Messhöhe (Zapfen und
    Welle: darüber, der Zyklus senkt mit Z ab), `P9812 X/Y … H{tol}` bzw. `P9814 D… H{tol}`,
    `P9833`.
  - LinuxCNC, GRBL, Mach, Mazak: leer (kein belegter Standard) – Halt.
- Offen (an der Maschine prüfen): Vorzeichen von _OVR[16] (darum ABS), ob P9812 nach X wieder
  auf der Mitte steht, Variablen an Haas NGC/WIPS.

## 33. Konturprogrammierung mit Radiuskorrektur (Plan C3b Stufe 2, P-2026-10-31-30)

- Kontur (`kontur.py`, Eigenschaft „Radiuskorrektur“; im Assistenten an „Kontur“ und „Schlichten
  danach“): Der Schlichtkreis (geschlossen, in der Luft eingefahren, beim Fräserradius) trägt je
  Satz eine Notiz „(KOMP …)“ mit der Kontur des Teils: „KOMP ANFANG G41|G42 X Y“ (erster
  Konturpunkt) vor dem Einfahren, „KOMP X Y [I J G2|G3]“ je Satz (I J absolut: die Mitte),
  „KOMP ENDE X Y“ vor dem Ausfahren (sein Ende). Die Bahn bleibt die Mitte.
- Felder `korrektur_links`, `korrektur_rechts`, `korrektur_aus` ({t}): Siemens, LinuxCNC „G41“,
  „G42“, „G40“; Fanuc, Haas „G41 D{t}“, „G42 D{t}“, „G40“; sonst leer. `_mit_korrektur`: Einfahren
  weg, Rohzeile G41/G42, G1 auf den ersten Konturpunkt, die Kontur (G1, G2/G3 um dieselbe Mitte;
  Punkte gleich dem vorigen entfallen), Rohzeile G40, G1 aufs Ende des Ausfahrens, das Ausfahren
  weg. Geht ein Kreis nicht auf (ein Satz ohne Notiz, kein Ende): die Mitte und ein Hinweis.
- Ein Schlichtzug, der mit Haken trotzdem nicht aufgeht (offen, im Material eingefahren), trägt
  „(KOMP OHNE)“ – dann korrigiert auch kein Messzyklus. Fährt eine Bearbeitung mit G41/G42, sagt der
  Kopf, von welchem Werkzeug der Radius in der Werkzeugtabelle stehen muss (`pp.kopf.korrektur`).
- Mit Korrektur (P-2026-10-31-34): Zeile „KORR{T}“ im Messstopp (`messstopp.korrektur_setzen`);
  Felder `korrigieren_tasche|zapfen|bohrung|welle` mit {t_korr} {name_korr}; Siemens
  `CYCLE977(203|204|201|202,,1,1,Soll,,,2,1,0,Absenken,,,MA,1,"Name",,0,0.5,Tol,-Tol,0,1,0,,1,1)`,
  Renishaw `G65 P9812 X… T{t_korr} U0.5` + `Y… H{tol}` bzw. `P9814 D… T{t_korr} U0.5`.

## 34. Kurze Geraden zu Bögen fassen (P-2026-11-12-02)

- **Befund** (gemessen am Testteil, 2026-11-12): Runde Bahnen kommen aus den Rastern und aus
  FreeCADs Adaptiv-Kern als Ketten kurzer Geraden – „Räumen T1“ 19 623 Sätze von im Mittel 0,51 mm
  (931 kB, 14 Bögen), „3D-Schlichten T5“ 3 040 Sätze von 0,25 mm. Bei kleinem Programmspeicher und
  über DNC ist das die Grenze; `groesse_text` warnt Siemens und Fanuc ab 2 MB.
- **Haken `boegen`** (an; Gruppe „Programm“, nur an der Fräse): `bogenfit.gefasst` legt in jede
  Kette von G1 mit gleichem Vorschub (nur X, Y, Z; der Ort davor bekannt) so wenige Geraden und
  Bögen (G2/G3 in XY, auf gleicher Höhe, Radius 0,2 … 1000 mm, höchstens 270°), dass die neue Bahn
  höchstens `bogenfit.TOLERANZ` = 0,005 mm neben der alten liegt. Eine Gerade ersetzt eine Folge
  nur, wenn die Kette nicht zurückläuft; ein Bogen mindestens drei Geraden. Treppen aus dem Raster
  (0,5 mm) und Ecken bleiben.
- **Kreisendpunkt:** Anfang und Ende eines Bogens sind Punkte der Kette; die Mitte liegt auf der
  Mittelsenkrechten der *gerundeten* Enden, I und J so gerundet, dass beide Abstände im Programm
  gleich sind (`mitte_gerundet`: bis 0,0009 mm; einzeln gerundet wären es bis 0,002 – die Grenze
  von `programm_pruefen.KREIS_TOLERANZ`).
- **Nicht gefasst** (`boegen_fassbar`): Drehmaschine, Messstopp, fein geprüfte Simultanbahnen
  (sechs Stellen), geschwenkte Ebene ohne Schwenkzyklus; in `gefasst` jede Operation mit
  Rundachsen, G91, G18/G19 oder G93; dazu eine Kontur mit Radiuskorrektur (Rohzeilen G41/G42).
  Nach einem Bohrzyklus gilt der Ort als unbekannt, bis ein Eilgang ihn wieder festlegt. Trägt
  ein Zyklus ein eigenes F (G81 … F2), gilt auch der Vorschub als unbekannt, bis ein Fahrbefehl
  wieder einen nennt: Die gefassten Sätze tragen dann kein F, wie die G1 ohne F davor (0.366.1;
  bis dahin bekamen sie das F von vor dem Zyklus – F900 statt F120, in der Gegenprüfung gefunden).
- **Vorschau:** `gefasst` ist ein Generator – die Vorschau im Fenster rechnet nur ihren Anfang.
- **Gemessen:** Räumen T1 19 623 → 4 616 Sätze (24 %), 3D-Schlichten T5 3 040 → 1 268 (42 %; seine
  Spirale sinkt, dort nur Geraden), C-Ring: Räumen T3 11 522 → 2 170, Nut T3 10 771 → 2 689, Nut
  schlichten 1 107 → 15. Rechenzeit 0,8 s für 19 600 Sätze.
- **Geprüft:** `test_bogenfit` (Abweichung unabhängig nachgemessen, Kreisendpunkt an 4 000
  Bögen, Befehlsketten, jede Steuerung, Klartext, Vorschau); `test_postprozessor_nachfahren`
  vergleicht das Programm mit den einmal gefassten Sätzen und, ohne den Haken, Satz für Satz mit
  der Bahn.
- **Offen:** Bögen, die dabei sinken (Wendel) – die Spirale des 3D-Schlichtens käme damit von
  1 268 auf etwa 540 Sätze; Klartext kennt die Schraubenlinie nur mit gleichem Abstand von Anfang
  und Ende. Die Zacken aus dem Raster an der Wand (3D-Schruppen, Räumen in engen Taschen) glättet
  das nicht – das gehört in die Bahn, nicht ins Programm.

## 35. Kühlart je Werkzeug (P-2026-12-09-04; Werkzeugverwaltung H5)

Manuel, 2026-12-09, nach GitHub-Issue 12: „Und im Postprozessor muss dann für die jeweilige
Kühlart ein M-Befehl einstellbar sein und die Standard-M-Befehle, die es so gibt, vorbelegt sein.“

- **Kühlart eines Abschnitts** (`Abschnitt.kuehlung`, `kuehlart`): die des Werkzeugs im Magazin der
  Maschine des Jobs (`MagazinEintrag.kuehlung`); ohne Magazin, ohne Eintrag oder mit „wie an der
  Bearbeitung“ aus FreeCADs `CoolantMode` der Operation (None → keine, Flood → außen, Mist →
  Nebel). Von Hand gebaute Abschnitte dürfen weiter die CAM-Werte tragen.
- **Befehle je Art** (`kuehlbefehle`, Gruppe „Spindel und Kühlung“, alle unter dem Haken
  „Kühlung“): außen `kuehlung_flut` (M8), Nebel `kuehlung_nebel` (M7), beide aus `kuehlung_aus`
  (M9); neu innen `kuehlung_innen`/`kuehlung_innen_aus` und Luft `kuehlung_luft`/`kuehlung_luft_aus`.
  Vorbelegt nur, wo es einen festen Befehl gibt: Haas innen M88/M89 (Through-Spindle Coolant), Luft
  M83/M84 (Auto Air Jet). Sonst leer – innen und Luft legt der Maschinenhersteller fest. Ein leerer
  Aus-Befehl heißt `kuehlung_aus`.
- **Fehlt der Befehl** für innen oder Luft: Das Programm schaltet diese Kühlung nicht, sagt es einmal
  im Fenster und als Kommentar (`pp.hinweis.kuehlung_fehlt`) – mit dem Feld, in das er gehört.
- **Ein, aus:** an wie bisher nach der Spindel, aus am Ende der Bearbeitung mit dem Aus-Befehl ihrer
  Art; das feste Ende „M5 M9 M30“ bleibt.
- **Geprüft:** `test_postprozessor` (Haas innen und Luft, LinuxCNC ohne Befehl mit Satz, eigener
  Befehl mit M9 als Aus, keine, ohne Haken, Kühlart aus dem Magazin und „wie an der Bearbeitung“
  am echten Job), `szenario_programm` (Felder bei Fanuc leer, Bild).


## 36. Sätze ohne Bewegung, größtes F (2026-12-23)

- **Ein Satz ohne Bewegung entfällt** (`_ohne_bewegung`): Steht in einem G0/G1 nach dem Runden
  derselbe Punkt wie im Satz davor, schreibt ihn keine Steuerung mehr – die Bahn hatte dort Schritte
  unter der letzten Nachkommastelle, in G93 mit F bis 4,8e8. Er bleibt, sobald noch etwas an ihm
  hängt (Werkzeuglänge, Spindelwinkel, ein anderes F als das geltende) oder eine andere Zeile
  dazwischen stand; ein Vollkreis und eine ganze Umdrehung einer Moduloachse sind Bewegungen.
- **F höchstens die größte Zahl der Steuerung** (`_f_zahl`, `Steuerung.zahl_max`): Fanuc und Mazak
  lesen acht Ziffern, also F99999.999. Der Satz dauert damit unter 1 ms länger. Für die anderen
  Steuerungen ist keine Grenze belegt – dort steht F, wie die Bahn es braucht.
- **Geprüft:** `test_postprozessor`, `test_postprozessor_nachfahren`.

## 37. Rundachse zählt über die Operationen weiter (2026-12-23)

- Jede Rundum-Bahn zählt ihren Winkel ab etwa 0. Endete die Operation davor bei C 44824, drehte
  „G0 C0“ die Achse 124 Umdrehungen leer zurück. Jetzt verschiebt das Programm die nächste
  Rundum-Operation um ganze Umdrehungen dorthin, wo die Achse steht (`_weiterzaehlen`): Der erste
  Eilgang dreht höchstens eine halbe Umdrehung, das Werkstück steht in jedem Satz gleich.
- **Nicht** an einer Moduloachse mit ACP/ACN (dort steht die Position, nichts dreht zurück), nicht,
  solange die Achse höchstens eine Umdrehung gemacht hat (sie könnte Anschläge haben), nicht nach
  einer geschwenkten Lage (danach steht die Achse auf 0).
- **Grenze** (`Steuerung.zahl_max`, Fanuc und Mazak ±99999,999): Die Operation wird nur so weit
  verschoben, dass alle ihre Winkel lesbar sind; dann dreht die Achse einmal so weit wie nötig
  zurück. Ist für die Steuerung keine größte Zahl belegt, zählt der Winkel ebenfalls höchstens bis
  ±99999,999 weiter (`WEITERZAEHLEN_MAX`) – sonst wüchse er mit jeder Operation. Eine Operation, die
  allein darüber hinausgeht, behält ihre Winkel. Die Bahn im Job bleibt, wie sie ist. Wer hinter
  einer Marke einsteigt, findet dort denselben Winkel – die Achse dreht vom Stand der Maschine
  dorthin.
- **Geprüft:** `test_postprozessor`, `test_postprozessor_nachfahren`.

## 38. Der Weg von einer Bearbeitung zur nächsten (P-2026-12-27-01)

Manuel, 2026-12-27: „Übergänge … verketten ... das muss perfektioniert werden .. generell auch
werkzeugwechsel wege usw das da nichts kaputt geht“. Die Regeln stehen an einer Stelle,
`camaddon/uebergang.py` – ohne FreeCAD, für das Programm und für „Auf der Maschine prüfen“.

An der Fräse, Werkzeug längs Z:

- **Quer nur auf der höheren der beiden Höhen** – dort, wo die letzte Bearbeitung endete, oder dort, wo
  die nächste beginnt. Geht es höher weiter: erst Z, dann X/Y. Geht es tiefer weiter: erst X/Y, dann Z.
  X, Y und Z zusammen in einem Eilgang teilt das Programm.
- **Vom Wechselpunkt oben immer erst X/Y, dann Z** – nach dem Werkzeugwechsel wie nach dem Messstopp, auch
  bei Waterline, PlanarSurface, Gewindebohren und einer Bahn, die mit einem Bohrzyklus anfängt.
- **Ohne Wechselpunkt mit Z** fährt das Programm vor dem Wechselsatz auf diese Höhe. Steht das neue Werkzeug
  weiter heraus, um den Unterschied höher. Ein Hinweis sagt, dass die Maschine keinen Wechselpunkt hat.
- **Ein Wechselpunkt nur aus X und Y** wird an der Fräse nicht angefahren (es ginge auf Arbeitshöhe quer) –
  mit Hinweis.
- **Ein Wechselpunkt in WKS** liegt nie tiefer als die höchste sichere Höhe des Programms. Vor dem ersten
  Werkzeug entfällt er: Dort gilt noch keine Werkzeuglänge.
- **Rundachse:** Eine Bearbeitung ohne eigenes Wort für sie ist für Winkel 0 gerechnet. Kommt die Achse im
  Programm vor, stellt es sie davor auf das nächste Vielfache von 360°, auf einer Höhe, auf der sich das
  Teil frei dreht. Hinter einer Sprungmarke steht das erste Wort jeder Rundachse immer.
- **Aus einer Ebene zurück:** erst X/Y nur, wenn Z sicher oben steht (Wechselpunkt oder geschriebene
  Schwenkhöhe). PLANE RESET … MB MAX an einem Schwenkkopf zählt nicht dazu.
- **Siemens, dasselbe Werkzeug noch einmal:** D1 steht im ersten Satz mit Z (der Wechselpunkt fährt mit D0).
- **Heidenhain, Taster:** erst über das Merkmal, dann hinab auf die sichere Höhe.
- **Messstopp gleich nach einem Wechsel, Wechselpunkt in WKS** (P-2026-12-27-02): Die Länge des neuen
  Werkzeugs gilt noch nicht. Es bleibt am Wechselpunkt stehen; als erstes Werkzeug fährt es mit seiner
  Länge auf die Höhe des Messstopps. Vorher ging es ohne Länge auf den Punkt, das Werkzeug lag tiefer.
- **Zurück auf 0 dreht die Rundachse vor dem Weg quer** (P-2026-12-27-02), nicht erst danach.

An der Drehmaschine: Vom Wechselpunkt außen erst Z, Y und C, dann X hinein, auch wenn die Bahn beides in
einem Satz hat (P-2026-12-27-02). Der Messstopp schaltet kein
TRANSMIT ein.

**Geprüft:** `test_uebergang` liest das fertige Programm Satz für Satz: 3600 Übergänge (fünf Steuerungen,
mit und ohne Sprungmarken, fünf Arten Wechselpunkt, dasselbe und neues Werkzeug, Messstopp).
`test_uebergang_pruefung` fährt dieselben Übergänge mit „Auf der Maschine prüfen“ und vergleicht Punkt für
Punkt mit dem Programm (636 Übergänge an der 3-Achs-Beispielfräse und der mit 4. Achse, Fanuc).
