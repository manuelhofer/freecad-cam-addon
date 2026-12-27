# Status-Snapshot

**Die einzige Stelle für den aktuellen Stand:** Projektstatus, nächster Schritt,
Wunschliste, offene Bugs und Tasks. Was fertig ist, steht nicht mehr hier, sondern im
Verlauf ([archiv/DEV_PROMPT_HISTORY.md](archiv/DEV_PROMPT_HISTORY.md), ein Eintrag je
Patch mit dem, was man sehen muss; der ausführliche Stand bis 2026-12-11 liegt in
[archiv/STATUS_SNAPSHOT_bis_2026-12-11.md](archiv/STATUS_SNAPSHOT_bis_2026-12-11.md) – nur gezielt
aufschlagen) und je Thema in seiner Spezifikation (Lesekarte in
`CHATSTART.md`). Fragen, die nur Manuel beantworten kann, stehen mit Grund in
[OFFENE_FRAGEN.md](OFFENE_FRAGEN.md).

## Projektstatus

- **Version:** 0.478.0 auf `main`. Was die letzten Versionen brachten, steht im Verlauf (neueste oben); seit 0.457.0 rechnet das Räumen mit dem Adaptiv-Kern im Rust-Rechenkern, FreeCADs Kern bleibt Rückfall.
- **Voller Lauf am 12.12. auf f4fcf40b** (Wochen-Build 27.1 dev vom 09.12.): 168 Prüfdateien grün, dazu
  `test_simultan_gesamt` und `test_simultan_folge` ohne Kern grün. Szenarien der Oberfläche liefen nur einzeln zu den
  geänderten Fenstern; die stabile Version 26.3 und Windows sind nicht gelaufen.
- **Eingang für Wünsche und Fehler:** die GitHub-Issues; Fragen und Wochen-Updates laufen über die
  Discussions („Announcements“). Das Forum ist aufgegeben (Manuel, 2026-11-02), dort wird nichts mehr gepostet.
- **Geprüft wird** gegen die stabile FreeCAD-Version – seit 2026-12-03 ist das **26.3** (Melder von
  Issues nutzen teils noch 1.1.4) – und den neuesten Wochen-Build (Arbeitsregeln, Abschnitt 9).
- **Gebaut** (Einzelheiten je Thema über die Lesekarte in `CHATSTART.md`): Maschine aus Baugruppe mit
  Prüfen, Abfahren und Kollision; Werkzeugverwaltung mit Haltern, Magazinen, Kühlart und Katalogen;
  Assistent „Bearbeitung“ in Schritten; 2,5D, 3D, 4 Achsen, 3+2 und 5 Achsen simultan; Hobeln;
  Messschritte; Einrichtblatt; Postprozessor für neun Steuerungsfamilien; Rechenkern in Rust.

## Nächster Schritt (konkret)

Neueste zuerst. Jeder Punkt ist offen oder angefangen.

- **Übergänge zwischen zwei Bearbeitungen** (Manuel, 2026-12-27: „ja wichtiges thema .. verketten ... das muss perfektioniert werden .. generell auch werkzeugwechsel wege usw“): Das geschriebene Programm ist seit 0.477.2 umgestellt ([spezifikation_steuerung.md](spezifikation_steuerung.md), 38). „Auf der Maschine prüfen“ fährt seit 0.478.0 dieselben Wege und prüft sie gegen das Rohteil, das noch steht ([spezifikation_simulation.md](spezifikation_simulation.md), 13). Offen in der Prüfung: der Anfang und das Ende des Programms (Wechselpunkt statt Home-Punkt, Hinabfahren zum ersten Punkt); zwei Bearbeitungen in derselben geschwenkten Ebene ohne Sprungmarken (die Prüfung fährt höher als das Programm); der Weg des Tasters; ein Stück, auf dem eine Rundachse dreht, gegen das Rohteil. Offen im Programm: Wer hinter der Marke einer Bearbeitung einsteigt, vor der eine geschwenkte Ebene lag, bekommt kein Zurückschwenken; vor der Stirn dreht C an der Drehmaschine viele Umdrehungen zurück; ohne Wechselpunkt schaltet der Revolver dort, wo er steht; G91 oder G18 aus einer eigenen Bahn bleibt bis in die nächste stehen.
- **Strategiesuche vom 25./26.12.** (Manuel, 2026-12-25: „die Optimierung muss weitergehen und auch das suchen nach besseren Strategien“): Was gefunden, gebaut, in Arbeit, verworfen und was Manuels Ja braucht, steht in [spezifikation_strategien.md](spezifikation_strategien.md) 13.11. Die bestätigten Fehler sind behoben (bis 0.477.1). Nichts ist in Arbeit: Manuel wollte danach anhalten (2026-12-26). Was übrig ist, steht dort unter „Gefunden, noch nicht behoben“ – zuerst „Rundum schruppen“ neben einem hohen Bund (Halter im Eilgang im stehenden Rohteil).
- **Wochen-Build vom 23.12.2026: kein voller Prüflauf** (Manuel, 2026-12-24: „jetzt keinen lauf“) – nur wenn er es sagt. Seither je Änderung die Prüfdateien zum geänderten Teil; die Anpassung an Untergruppen (P-2026-12-23-02) ist veröffentlicht.
- **Schrägen schruppen: „Entlang“ ist Standard** (Manuel, 2026-12-19; seit 0.461.0): Die Automatik des 3D-Schruppens nimmt „Entlang“ (gerade Zeilen längs der Schräge, Gleichlauf), wenn der Fräser ein Schaftfräser ohne Eckradius ist, die Schräge längs X oder Y durchläuft, davor nichts weggenommen wurde und das Rohteil höchstens 1 mm übersteht (`schruppen3d_bahn._entlang_von_selbst`; die 1 mm sind von mir gesetzt: bis dahin bleibt weniger Rest als bei Kontur) – sonst still wie bisher. Im Assistenten wählbar (Karte 3D-Schruppen, Zeile „Strategie“). Seit 0.461.1: lehnt ab, wenn eine Zeile steiler als der Eintauchwinkel hinabläuft und Material unter der Stirnmitte liegt; beginnt nach einem Planfräsen auf dessen Höhe; in Lagen nur, wenn nicht langsamer. Seit 0.462.3: auf Wahl rechnet „Entlang“ mit dem echten Materialstand (Zeilen ohne Material fallen weg); eine Kehle zwischen zwei Firsten wird abgelehnt (`Vollschnitt`), die Zeilen teilen sich am First. Manuel, 2026-12-19 (Frage beantwortet): „frage 1 denke ja … sinds 3 mm ists egal fürs schlichten ... sind 30 mm wirds schwirg“ – die Automatik nimmt „Entlang“ auch bei unebenem Stand, aber nur, wenn die Treppe zwischen den Zeilen (senkrecht zur Fläche, über dem Aufmaß, geschätzt aus der Hüllfläche: `stufe_dicke`) höchstens 3 mm dick ist (`ENTLANG_REST_HOECHSTENS`, auch am unberührten Rohteil); sonst das Bisherige, auf Wahl mit Hinweis (`r3.hinweis.entlang_dick`). Die Treppe wächst mit dem Zeilenabstand, nicht mit der Teilgröße. Offen: steigende Schräge an einer Wand wird abgelehnt, obwohl sie geeignet wäre (`laengsrichtung` teilt sich das Schlichten); Seit 0.462.6 greift die Vollschnitt-Sperre bei jedem Zeilenabstand, Zeilen auf schon fertiger Flanke fallen weg. Ungeprüft: Stand aus einem echten Job, Stand längs Y, der neue Ablehnungssatz im Fenster. Messung: `~/freecad_cam/wip/schraege_schruppen/`.
- **Speicher optimieren, was geht** (Manuel, 2026-12-19). Gemessen am 19.12. (`~/freecad_cam/wip/speicher_messung/`, RSS je Prozess, 6-GB-Deckel, 2 Arbeiter): Summe in der Spitze 2,5 GB am 3-Achs-Testteil, 5,5 GB am Geist. Groß: Werkzeugkataloge rund 1,2 GB je Prozess, der sie lädt (ein Arbeiter bereitet sie bei jedem Start vor, Spitze 1,5 GB); Arbeiter hält am Geist 1,5 GB Dokumentkopie über 510 s Leerlauf; Hauptprozess 1,0 GB. Klein, nicht anfassen: cam-kernel (< 100 MB), `hoehenfeld._ZWISCHEN`, `materialstand._GEMERKT`, `formteile._NETZE` (je ≤ 13 MB). Seit 0.461.3: Kataloge beim Vorbereiten 662 statt 1674 MB, geladen 504 statt 1258 MB (Dubletten-Vergleich in eigener Datei, nur beim Einlesen eigener Dateien), Werkzeugkiste gibt nach dem Schließen frei; Arbeiter schließt nach 120 s Leerlauf seine Kopien, wenn unter 4 GB frei sind; zweiter Arbeiter wird nur mit 2 GB Platz vorgewärmt. Seit 0.463.2: Katalog im Fenster (`werkzeugwahl._KATALOG`, das einzig Große im Hauptprozess) 202 → 120 MB (gleiche Zahlen nur einmal). Seit 0.463.3 kommt er spaltenweise aus dem Nebenrechner: Hauptprozess am Ende des Testteil-Szenarios 1003 → 854 MB. Offen: Leeren am Geist nachmessen; Reihen noch kompakter (≈ 450 MB, größerer Umbau); Hauptprozess 1,0 GB (beim Start des Szenarios 0,36 GB; am Ende hielt Python vor 0.463.2 0,31 GB, der Rest ist FreeCAD, OpenCascade, Qt und Coin – nicht aufgeteilt).
- **Rust-Kern, was noch geht** (Manuel, 2026-12-19; Plan mit Messwerten: `docs/rechenkern_plan.md` Abschnitt 7). Seit 0.462.0 liegen die Programme mit Rechnung 34 (Stempel ins Feld setzen, `raeumen_bahn._Feld.merke`) und 35 (Messung des Prüfstands) bei, seit 0.464.0 mit 36 bis 38 (4-Achs-Schlichten), seit 0.476.0 mit 39 bis 42 (doppelte Wege, freie Wege, Abstand flacher Zylinder in der Kollisionsprüfung, Punkte auf Flächen). Übrig: `kontur_bahn._abtasten` (eher numpy). Nicht in den Kern, weil OpenCascade: `tessellate`. Windows-Programm nur unter Wine angesprochen.
- **Wochen-Build vom 16.12. und stabile 26.3 (hier RC2):** Prüfdateien in beiden grün (Stand 19.12.); die Szenarien der Oberfläche liefen alle im Wochen-Build, in 26.3 keines. Offen: Dateien mit Bahnen, die der Wochen-Build speichert, liest 26.3 nicht mehr; der Build liefert die Ecken umgekehrter Kanten in anderer Reihenfolge – ob weitere Module sich auf die alte Reihenfolge verlassen, ist nur so weit geprüft, wie die Prüfdateien reichen; die 26.3-Endfassung ist nicht gelaufen; FreeCAD unter Windows mit dem Rust-Adaptiv-Kern ist ungeprüft.
- **Windows (Manuels Arbeitsrechner, 25 % CPU):** seit 0.446.0 Wecker statt 30-ms-Uhr und „Rechnen prüfen …“ –
  unter Windows ungeprüft; Manuel schickt den Bericht aus Menü CAM-Addon → Rechnen prüfen …
- **Beta seit 0.444.0:** CAM-Begleiter, Werkstatt, kompaktes Fenster zur Bearbeitung – Manuel probiert sie aus;
  offene Kleinigkeiten im Verlauf P-2026-12-11-03.
- **Simultan-Prüfungen mit Kern:** Keine vergleicht das Programm Zeichen für Zeichen – der volle Lauf (`voll_lauf.sh`) rechnet `test_simultan_gesamt` und `_folge` deshalb zusätzlich mit `CAMADDON_KERN=aus`. `freiform_simultan_gesamt_nc.json` ist veraltet (dort könnte auch die eine `M9`-Zeile aus P-2026-12-12-08 fehlen – ungeprüft).
- **Issues 6 und 12** sind seit 2026-12-09 beantwortet (0.440.2 bis 0.443.2) und warten auf den Melder;
  schließen lässt man ihm. Auch Kommentare auf geschlossenen Issues ansehen.
- **Kühlart:** Der Nebel-Befehl M7 an Haas ist ungeprüft; „innen“ und „Luft“ sind nur an Haas
  vorbelegt (Verlauf P-2026-12-09-04).
- **Hobeln an der iTNC 530 ruckelt** (ein Halt je Orientierung). Manuel probiert M19/M20 und fragt, ob
  die Spindel als C-Achse eingerichtet ist (Verlauf P-2026-12-04-01).
- **Fläche hobeln:** Liegt die Skizze nur auf einem Teil der Fläche, bleiben die 0,2 mm auf der ganzen
  Fläche stehen (Verlauf P-2026-12-01-05).
- **Rechenkern:** weiter nach [Rechenkern-Plan](rechenkern_plan.md), Abschnitt 7.
- **Workflow `pp-fehlerfrei`** (jede Steuerungsfamilie gegen das Handbuch prüfen) ist gestoppt und neu
  zu starten – ohne `siemens/alle_vergleich.py` in zwölf Prozessen. Skript und Regeln:
  `~/freecad_cam/wip/strategien/pp_fehlerfrei/`.
- **Geschlossene Tasche in Fräserbreite:** Die Kontur fräst sie mittig in einem Zug auf voller Tiefe
  und vor dem Messen schon auf Fertigmaß (Verlauf P-2026-11-28-23).
- **3+2-Kontur am Schwenkteil:** 30 % Luft, 1,7 mm senkrecht ins Volle (Verlauf P-2026-11-28-13).
- **Später, 5 Achsen:** Eine Schräge mit Rundung am Fuß (Pratze, 47,5°) so anstellen, dass ein Fräser
  mit Radius beides in einem Zug macht (Manuel, 2026-11-28).
- **Werkzeugantrieb:** Die Befehle für andere Steuerungen als Siemens fehlen (Hobeln an der
  Drehmaschine, 0.395.0).
- **Alltagsteile** (`~/freecad_cam/wip/strategien/av_teile/`): Am Freiformteil steht das Fenster 4 s
  (Entgraten 3D); Restmaterial sagt „kein Rest“ bei 7 mm Rest (Status unklar).
- **Schräge Bohrung:** Manuels Teil an der 5-Achs-Maschine durchspielen (Verlauf P-2026-11-27-10).
- **Stoßwerkzeug:** Ausführung und Freiwinkel trägt Manuel an seiner Klinge ein. TANG, Fanuc G41.1 und
  Heidenhain-Zyklus 291 sind nicht gebaut, weil nicht belegt (0.383.0).
- **Kurvennut:** Nuten mit Grund und schräg stehenden Wänden sind nicht ausführlich geprüft, ein
  Szenario im Repo fehlt (Erkundung: `~/freecad_cam/wip/strategien/kurvennut/`); „Leerdurchfahrten“
  wirkt nur dort.
- **Ringnut fräsen:** Radien im Grund, Außennuten, T-Nuten und rückwärts Senken fehlen
  ([Strategien](spezifikation_strategien.md), 13.8).
- **Fenster, „zeigen statt sagen“:** Offen sind Werkzeugverwaltung und Maschinen, die grauen Zeilen
  unter „Kollision“, „Schnittwerte“ als Tabelle, Maße im Werkzeugbild und abgeschnittene Spalten in
  „Spannmittel“ (Liste: `~/freecad_cam/wip/strategien/rangliste_2026-11-12.json`, „fenster“).
- **Neue Strategien, noch nicht gemessen:** Einfahren durch ein Loch, das das Teil ohnehin hat
  (dieselbe Datei; erst Bild mit Zahlen).
- **Luft im Arbeitsvorschub am Testteil:** Räumen T1 933 mm (messen mit
  `~/freecad_cam/wip/pruefhelfer/luft.py`).
- **Wegkippen als Vorschlag:** Weitere Auswege vor dem Bestellen (Flanke, andere Strategie) folgen
  nach Rücksprache (0.349.0).
- **Nase, Manuels Weg** (2026-10-12): mit dem Schaft im Bogen von der Seite an die Flosse und die
  Front quer mit dem Umfang – erst als Bild mit Zahlen.
- **Kontur, die eine Tasche allein räumt:** Der Weg von einer Helix in die erste Bahn fehlt; die
  Mantelnut (4 Achsen) fährt noch ihre eigene Rampe.
- **Kollision:** Die Bahn weicht dem Halter nicht aus, und die Maschine (Kopf, Revolver) zählt beim
  Rechnen der Bahn nicht mit.
- **Manuel sieht nach:** Tasche 8 × 8 mit dem Ø 6 räumen (0.369.1); „Räumen T3“ in den Ecken
  (0.369.0); „Zwischenlagen von unten“ (0.370.0); runde Ringe im 3D-Schruppen (0.368.0); seine
  gespeicherte „3-Achs-Fräse“ neu bauen (Z = 0 ist die Nase auf dem Tisch).
- **Nur mit Manuels Ja:** der Fehlerbericht an CAM (TestCAMGui scheitert am deutschen Dezimalkomma).

### Vorgaben, die hier wohnen

- **Das Fertigteil darf nie beschädigt werden** (Manuel, 2026-11-14): Lieber bleibt ein Rest stehen.
- **Kein Dreh-CAM:** Rundes dreht Manuel selbst; die runden Testteile bleiben Frästests.
- **Das Addon bleibt ein Addon** auf FreeCADs Job, keine eigene Workbench.
- **Postprozessoren müssen fehlerfrei sein** (Manuel, 2026-11-28).
- **Planfräsen** ist nur für Flächen, deren Rand rundum offen ist; ein Absatz geht an Räumen und Kontur.
- **Empfehlen:** erst mit dem Vorhandenen, dann Schwenken oder eine andere Strategie, zuletzt bestellen.
- **Kataloge:** Das Sammeln ruht (Manuel, 2026-11-06); der tägliche Hoffmann-Abruf ist seit
  2026-12-15 auf Manuels Wunsch gestoppt (584 von 1199 Gruppen). Mit Manuels Zugangsdaten meldet sich Claude nirgends an; vor jedem Download fragen.
- **Vertraulich:** Alltagsteile und ihre Quellen kommen nie ins Repo. Manuels Testteile unter
  `~/freecad_cam/testteile/` werden nur gelesen (Kopie); die 5-Achs-Testteile liegen nur bei ihm.
- **Nach außen:** Beitragstexte liegen nur bei Manuel, Bilder dazu im Zweig `forum`, dort auch das
  Archiv der Wochen-Updates. An CAM, Discord oder fremde Issues geht nichts ohne sein Ja.
- **Maschinendaten** werden nicht aus der Steuerung eingelesen (Manuel: zu viele Steuerungen).
- **Englische Begriffe** wie in FreeCAD CAM („stock to leave“, „stock“, „post-processor“).
- **Die Testkiste** ist die feste Vergleichsbasis; Beispiel-Werkzeuge der Nutzer sind die `starterkiste`.
- **Nur Kopien vernetzen**, nie das Original eines Teils.
- **FreeCADs Adaptiv-Kern streut** (±1,5 % Zeit): Vergleiche in Prüfungen mit Spielraum.
- **Nach einer neuen Werkzeugart** das Szenario der Werkzeugverwaltung laufen lassen.
- **Workflows** liegen unter `~/freecad_cam/wip/strategien/<thema>/` und werden nach einem Abbruch mit
  `Workflow({scriptPath, resumeFromRunId})` fortgesetzt.
- **GPU** ist verworfen (OpenCascade rechnet nur auf der CPU).
- **Nach jedem Lauf** ein kurzer Bericht: was Manuel klicken soll und was er dann sehen muss.

## Wunschliste

Ein Satz je Wunsch. Ohne eigene Spezifikation steht der Patch im Verlauf.

- **W-001 Maschine aus Baugruppe** – gebaut bis Stufe 4e, 4d ist Entwurf: [Maschine aus Baugruppe](spezifikation_maschine_aus_baugruppe.md), [Simulation](spezifikation_simulation.md).
- **W-002 Werkzeugverwaltung** – gebaut bis Stufe H mit Kühlart: [Werkzeugverwaltung](spezifikation_werkzeugverwaltung.md), [Werkzeugarten](spezifikation_werkzeugarten.md).
- **W-003 4-Achs-Bearbeitung** – gebaut; offen V6, V7 und Fahrten über die Mitte im Prüffenster: [Vierachs](spezifikation_vierachs.md).
- **W-004 Bedienung vereinfachen** – gebaut; offen der Rest von D-26 (Tischgröße): [Durchsicht](durchsicht_bedienbarkeit.md).
- **W-005 Programm für jede Steuerung** – gebaut; offen S2, S6, S7 (Status unklar) und das Zurückdrehen der Rundachse zwischen Operationen: [Steuerung](spezifikation_steuerung.md).
- **W-006 Frässtrategien** – 2,5D und 3D gebaut; Offenes unter „Nächster Schritt“: [Strategien](spezifikation_strategien.md), [Regelwerk](regelwerk_bahnen.md).
- **W-007 Werkzeugkiste vorgefüllt** – gebaut, Kataloge als eigener Download: [Werkzeugverwaltung](spezifikation_werkzeugverwaltung.md), 13 und 14.
- **W-008 Home- und Werkzeugwechselpunkt** – gebaut: [Simulation](spezifikation_simulation.md), 13.
- **W-009 Assistent „Bearbeitung“ in Schritten** – gebaut, seit 0.350.0 Standard: [Schritt-Assistent](konzept_schritt_assistent.md).
- **W-010 Schlichten nach dem Räumen mit Messstopp** – gebaut: [Strategien](spezifikation_strategien.md), 12.4.
- **W-011 Maschinen-Speicher und Maschinenzuweisung** – gebaut: [Maschine aus Baugruppe](spezifikation_maschine_aus_baugruppe.md), 12.
- **W-012 Materialstand** – gebaut: [Strategien](spezifikation_strategien.md), 12.7 und 12.8.
- **W-013 Testteil für die 3-Achs-Fräse** – gebaut (13,82 min durch den ganzen Weg); die Zielzeit für den ganzen Job ist nicht gemessen: [Strategien](spezifikation_strategien.md), 13.
- **W-014 5 Achsen, 3+2** – gebaut; D-3 (Status unklar): [Strategien](spezifikation_strategien.md), 15.
- **W-015 5 Achsen simultan** – gebaut (Anstellen, Flanke, Wegkippen, Entgraten 3D); offen die automatische Aufspannungswahl (16.12, erst Bild mit Zahlen) und die Varianten parallel (Hebel 3): [Strategien](spezifikation_strategien.md), 16.
- **W-016 Eckige Teile auf der Drehmaschine** – offen, nur aufgeschrieben (die Stirnseite geht über W-025): [Drehmaschine Quader](spezifikation_drehmaschine_quader.md).
- **W-017 STL als Teil** – gebaut; einmal gesehen: Absturz von 27.1 in `Control.closeDialog()`: [Vierachs](spezifikation_vierachs.md), 16.
- **W-018 STL aus der N-Eck-Stange im Schraubstock** – gebaut: [Vierachs](spezifikation_vierachs.md), 17.
- **W-019 Einrichtblatt für jede Bearbeitung** – gebaut: Verlauf P-2026-10-16-20.
- **W-020 Spannmittel, die am Rohteil anliegen** – teilweise (Status unklar): Backen liegen an Schraubstock und Dreibackenfutter an: [Spannmittel](konzept_spannmittel.md).
- **W-021 Runde Rohteile auf der Fräse (Dreibackenfutter)** – gebaut; offen, ob die Futtergröße wählbar sein soll: Verlauf P-2026-10-16-23.
- **W-022 Aufnahme in der Maschine, Halter in ihrer Größe** – gebaut; offen Capto- und KM-Flansche nach Zeichnung, VDI und Winkelkopf sind Beispielmaße: [Halter](spezifikation_halter.md).
- **W-023 Nut: Schlichten als eigener Schritt mit Messpause** – gebaut: Verlauf P-2026-10-17-41.
- **W-024 Halter am Magazinplatz** – gebaut: Verlauf P-2026-10-17-42.
- **W-025 „Bearbeitung“ von vorn auf der Drehmaschine** – gebaut, mit Y und polar: Verlauf P-2026-10-17-43, -50.
- **W-026 Sektorzeilen mit Y beim Rundum schruppen** – gebaut: [Vierachs](spezifikation_vierachs.md), V3j.
- **W-027 Nase: Plan indexiert und Kugel in Linien** – gebaut; offen Manuels Weg (siehe „Nächster Schritt“): Verlauf P-2026-10-17-47.
- **W-028 Rohteil-Maße statt Aufmaß** – gebaut: Verlauf P-2026-10-18-85.
- **W-029 Fertigteil einer Aufspannung als Rohteil der nächsten** – gebaut für 3 Achsen, Stange und 3+2: Verlauf P-2026-10-23-08, P-2026-10-24-09, -19.
- **W-030 Wendelnut entlang fahren** – gebaut: Verlauf P-2026-10-18-81 bis -83.
- **W-031 Vorschlichten als Haken** – gebaut: Verlauf P-2026-10-18-80.
- **W-032 Ring mit Y: Schlitze in Wellen** – gebaut; der Kern radial von außen ist verworfen (W-033): Verlauf P-2026-10-18-86.
- **W-033 Ring von vorn statt radial** – gebaut: Verlauf P-2026-10-18-96.
- **W-034 C-Ring aus Platte oder Rundmaterial** – gebaut; die Morph-Spirale in der Tasche ist gebaut, aber aus: Verlauf P-2026-10-18-97, P-2026-10-24-18.
- **W-035 Kein Zickzack-Einfahren** – gebaut; offen das schnellere Hinab an den Ecken der Querbahn (braucht einen 3D-Materialstand für 4 Achsen, vorerst nicht): [Strategien](spezifikation_strategien.md), 5.
- **W-036 Alle Kerne** – teilweise; weiter über den Rechenkern: [Rechenkern-Plan](rechenkern_plan.md).
- **W-037 Messspitzenhalter von vorn: Ringnut und Fase** – gebaut: Verlauf P-2026-10-23-01, P-2026-10-24-01.
- **W-038 5-Achs-Testteil „tief“** – gebaut; offen die engen Ecken (Radius kleiner als die Kugel) und ein 3D-Schlichten ganz ohne gekippte Achse (Status unklar): Verlauf P-2026-10-25-20, -21.
- **W-039 Der Assistent fragt das Vorgehen** – gebaut (je Weg Satz, Zeit, Vorschau); neue Wege nur nach Rücksprache: [Schritt-Assistent](konzept_schritt_assistent.md).
- **W-040 Werkzeugwechselzeit je Maschine** – gebaut (0.296.0).
- **W-041 Postprozessoren „perfekt“** – gebaut für neun Familien; offen Okuma und Brother (kein Handbuch), Haas G268, Fanuc G12.1/Haas G112 und der Workflow `pp-fehlerfrei`: [Steuerung](spezifikation_steuerung.md).
- **W-042 Halter und Spannmittel mit eigenem Knopf, Kataloge** – gebaut (0.320.0): [Spannmittel](konzept_spannmittel.md).

## Offene Bugs

Nächste freie Nummer: B-039.

- **Zu B-031:** Das Ein- und Ausfahren der Kontur darf weiter `WAND_SPIEL` 0,05 mm näher an eine Wand
  (`kontur_bahn._lauf`); Prüfdateien unter `~/freecad_cam/wip/pruefung_1113/kontur/`.

## Offene Tasks

- **T-004 Fehler an FreeCAD melden** (`Machine.from_dict` verdreht Linearachsen): Der Bericht
  [freecad_fehler_T-004.md](freecad_fehler_T-004.md) ist fertig; einreichen kann nur Manuel.
- **T-006 Alle Kerne nutzen:** Offen sind die Varianten des 5-Achs-Vergleichs parallel (Hebel 3,
  Spezifikation Strategien 16.5) sowie Reichweite-Prüfung und Abfahren auf einem Kern.
- **T-007b Weitere Hersteller-Reihen** in der Kiste – das Sammeln ruht (Status unklar).
- **T-010 Fehler an FreeCAD melden** (`Controller.Create` schließt die Undo-Transaktion): Der Bericht
  [freecad_fehler_T-010.md](freecad_fehler_T-010.md) ist fertig; es lohnt nur noch für 1.1.
- **T-011 Versionscheck:** Manuel klickt die sichtbaren Funktionen in seiner Version einmal durch
  (Arbeitsregeln, Abschnitt 9).
- **T-012 Schnittstellen zu FreeCAD CAM** (3+2 über TWP, Spannmittel-Bibliothek, Simulator): prüfen,
  sobald es im Wochen-Build steht, und erst an echten Fällen vergleichen; nichts ersetzen, ohne Manuel
  zu fragen. Für Siemens bleibt der eigene Postprozessor.
- **T-013 Herbert:** (a) Der Wortlaut seiner Fehlermeldungen fehlt (Status unklar, das Forum ist
  aufgegeben). Offen für Manuel: Soll die Wahl zwischen Bahnvarianten (`bahn.zeit`) mit der gewählten
  Maschine rechnen statt mit 10 m/min und 1 m/s²?
