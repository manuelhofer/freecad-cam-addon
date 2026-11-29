# Status-Snapshot

**Die einzige Stelle für den aktuellen Stand:** Projektstatus, nächster Schritt,
Wunschliste, offene Bugs und Tasks. Was fertig ist, steht nicht mehr hier, sondern im
Verlauf ([archiv/DEV_PROMPT_HISTORY.md](archiv/DEV_PROMPT_HISTORY.md), ein Eintrag je
Patch mit dem, was man sehen muss) und je Thema in seiner Spezifikation (Lesekarte in
`CHATSTART.md`). Fragen, die nur Manuel beantworten kann, stehen mit Grund in
[OFFENE_FRAGEN.md](OFFENE_FRAGEN.md).

## Projektstatus

**Im FreeCAD-Forum vorgestellt (2026-10-10):** Unterforum „CAM“,
https://forum.freecad.org/viewtopic.php?t=107889 – am 2026-11-02 von Manuel geschlossen, dort nichts
mehr posten. Auch den deutschen Thread (t=107911) und sein Forenkonto gibt Manuel auf (2026-11-02:
„benötige ich das forum nicht“); README und Issue-Vorlage verweisen auf die GitHub-Issues (Fehler) und die Discussions (Fragen, Wochen-Updates unter „Announcements“, seit 2026-11-03).
Die Issues sind Eingang für Wünsche und Fehler – sie kommen hierher; die Beiträge selbst liegen nur bei Manuel (Manuel, 2026-10-11: „alles
was mit posts zutun hat … einfach nicht auf github … auser es werden bilder benötigt“; die Bilder
im Zweig „forum“ des Repos, je Beitrag ein Ordner – nicht in `main`; ältere in `docs/bilder/forum/`).
Dieselbe Vorstellung auf Deutsch im „Forum in Deutsch“: https://forum.freecad.org/viewtopic.php?t=107911.

**Manuels Antworten am 17.10. früh (auf die Fragen 1–9) – Aufträge:**
- Frage 1 (kleinerer Fräser, wenn der gewählte nicht hineinpasst): „ein hinweis an den anwender
  .. und dann mit einem klick kleinen fräser übernehmen klar !!“ – nicht mehr selbst tauschen,
  sondern rot melden, welcher passt, mit Knopf „übernehmen“.
- Frage 2 (privates Repository): „kann alles in der repo bleiben .. nur eben nicht verbreiten auf
  die pcs“ – so ist es seit P-2026-10-16-08 (das Update lädt `docs/`, `tests/`, `scripts/` nicht);
  erledigt.
- Frage 4 (C-Ring, Bohrung und Schlitz): „Ja, Räumen tritt an“ – an durchgehenden Wänden tritt
  Räumen bis durch gegen die Kontur an, die Zeit entscheidet; „Schlichten danach“ macht die Wände.
- Frage 5 (Boden eines Lochs bis Ø 40 → Bohrung fräsen): ja, bleibt.
- Frage 6 (3D-Schruppen nur über der Auswahl): „ja als hacken ist gut, aber vll auch so als
  vorschlag .. "hey schau mal du das rohteil ist dort noch komplett voll mit material .. wir
  müssen erst die schräge fläche wegplanen und dann können wir die tasche fräsen oder ist rohteil
  schon fertig so das nurnoch die tasche zu fräsen ist" … versuch mal dir da was auszudenken“.
- Frage 7 (G550 von oben): „das A=0 bedeutet das der tisch so steht das man von oben aufs teil
  schaut ... also das der tisch … zur spindel schaut und man das teil wenns flach auf dem tisch
  montiert ist von oben bearbeiten kann .. du kannst veruchen herrauszufinden wie es wirklich ist
  aber nur so machts sinn !!“ – die Beispiel-G550 steht bei A = 0 anders (Tisch waagerecht).
- Frage 8 (Wandfahrt des Planfräsens): (b) ein Zug an der Wand am Ende der Lage.
- Frage 9 (Rundachsen im Namen der Ebene): „Ja, wie an der Maschine“ – Name, „Ebene schwenken“
  und „Alles aus dieser Aufspannung“ zeigen die Werte der Steuerung (A−60), gerechnet wird weiter
  mit dem Gelenk.
- Frage 3 (später beantwortet): Planfräsen nur für Flächen, deren Rand rundum offen ist; ein Absatz
  geht an Räumen und Kontur (P-2026-10-17-18).
- Dazu: „Beispiele laden“ bekam „Öffnen“ (P-2026-10-17-16).

**Umgesetzt am 17.10. (0.260.80 → 0.260.89):**
- P-17 Frage 9: Name der Ebene wie an der Steuerung („A−60 B0“).
- P-18 Frage 3: Planfräsen nur offen; der Absatz → Räumen/Kontur.
- P-19 Frage 1: roter Satz, welcher Fräser passt, mit Knopf „„T3 …“ übernehmen“.
- P-20 Frage 8: Planfräsen mit einem Zug an der Wand am Ende (Absatz 14 → 0 Wendepunkte).
- P-21 Frage 7: An einer Maschine mit waagerechter Spindel (G550, `Eintrag.spindel_quer`) kommt auch
  „von oben“ in eine Ebene („… Ebene von oben (A−90 B0)“); das Programm schwenkt davor und am Ende
  zurück. Szenario `szenario_g550_von_oben`.
- P-22 Frage 6: 3D-Schruppen-Haken „Nur über den gewählten Flächen – drumherum ist schon gefräst“
  (nicht angehakt – angehakt führe der Fräser bei vollem Rohteil drumherum ins Volle) und der
  Satz „Rings um die gewählten Flächen steht laut Rohteil noch … cm³ …“. Kuppel 6,1 → 3,9 min.
- P-23 Frage 4: Räumen bis durch an Wänden, die durch das Teil gehen (nur Wände gewählt, das
  Gebiet nur von gewählten Wänden begrenzt, nicht ein einzelnes rundes Loch) – gegen die Kontur,
  ein Schlichtzug zählt beim Räumen dazu; gewinnt es, ist „Schlichten danach“ angehakt. C-Ring
  Ø 12: 2,7 statt 5,3 min. Szenario `szenario_raeumen_durch`.
- Damit sind alle neun Fragen vom 16./17.10. umgesetzt.
- **Fable, 17.10. ab 7 Uhr (P-2026-10-17-26 bis -30, 0.260.90 → 0.260.94),** nach
  `docs/auftraege_fable.md`: Auftrag 1 ohne Querachse gebaut (Rundum schruppen: Zeilen in den
  Sektoren, Manuels Ring 100 → 11 km; mit Querachse Frage 1 in OFFENE_FRAGEN), Auftrag 3
  gemessen (Zwickel verstanden, Materialstand-Ringe bringen nichts), Auftrag 4 gebaut (gerechnete
  Schlichtzeit), Auftrag 5: Vollnut-Rampe einweg, Flanke war ein Zählfehler.
- **Fable, nachmittags (P-2026-10-17-31 bis -38, → 0.260.102):** Durchsicht P-26 (Zusatzzeilen nur
  in den Sektoren), Zeilen unter der Achse, Stirnseite → Verweis in „Bearbeitung“, am Ring die
  Luftzeile vor der Stange weg (12,4 → 11 km, 10 % Luft), Gegenleser-Funde (RichText-Fehlertexte,
  `;` in NC-Kommentaren), der Zwickel am 3D-Schruppen ist der Biss jedes Ringschritts (nur der
  Prüfstand sieht ihn an einer Stelle), die übrigen Kehren nachgemessen mit Bildern – die Kontur
  wendelt nicht mehr auf einer Schleife kleiner als ein Zehntel des Fräserdurchmessers.
  Dazu (P-36 bis -38, → 0.260.102): das Volumen eines STL-Körpers aus dem Netz (am Geist 0,8 s →
  2 ms je Vorschau), „Seiten mit dem Schaft“ rechnen mit Schneide + Hals (Auskragung N), und die
  Einfahrten der Zeilen gehen für Hundertstel senkrecht statt in die Rampe – der Helix-Kreis darf
  neben der Zeile das Spiel beim Schruppen höher sehen (Passfedernut: Helix statt Rampe).
- **Fable, Mittag bis Nachmittag nach Manuels vier Punkten (P-2026-10-17-39 bis -43, → 0.260.109):**
  Abspieler-Abtrag (schräg und Stange) auf den Nebenrechnern (Manuel: „alle Rechenkerne“); Nut:
  Haken erklärt, Aufmaß bleibt, „Schlichten danach“ mit Messstopp (M5, M9, M0, dann Spindel und
  Kühlung wieder an) als eigene Operationen (W-023); Halter am Magazinplatz (W-024); „Bearbeitung“
  von vorn auf der Drehmaschine mit Y auf dem Stangen-Job, der Verweis aus dem 4-Achs-Assistenten
  behält die Stange (W-025, nur mit Y). Die Wendel-Grenze der Kontur auf 0,5 mm Schleifenradius
  korrigiert (der Prüfstand fand 12 statt 9 % Luft in Bohrungen). Danach 12 Szenarien quer durch
  die Bereiche grün. Fragen 3 und 4 in OFFENE_FRAGEN.
- Voller Szenario-Lauf auf 0.260.87 (Worktree, Wochen-Build): 152 von 154 grün. Rot waren
  `szenario_entgraten3d` – ein echter Fehler aus P-21 (die Variable `quer` von der inneren Funktion
  verdeckt; P-24) – und `szenario_rundum_drehmaschine` (das Szenario prüfte „Anlegen“, bevor die
  Anzeige „rechnet …“ ihren nächsten Takt hatte; jetzt wartet es darauf). Die Durchsicht durch
  einen zweiten Agenten fand drei weitere Fehler (P-25). Alle betroffenen Szenarien wieder grün.

**Die Nacht 16./17.10. (P-2026-10-16-48 bis P-2026-10-17-16, 0.260.45 → 0.260.80):** (dazu T-015: G550 ohne Grundstellung)
- Zickzack-Durchsicht (Manuel: „das auch wirklich alle zickzack fahrten weg sind“):
  - Der Prüfstand zählt Kehren; alle 2,5D-Strategien dort 0.
  - Die Kontur fährt geschlossene Umläufe als Wendel hinab (P-51).
  - Jedes Szenario schreibt `kehren.txt` (P-52, mit Ort und Programm, wo eine Kehre ist).
  - 4-Achs „Plan indexiert“ fährt über eine Helix hinein, 30 → 9 Kehren (P-53), an der schrägen
    Fläche senkrecht, wo kaum etwas darüber steht (→ 7, P-68). Übrig sind Nuten, die so breit
    sind wie der Fräser (wie die Vollnut in 3 Achsen), und eine Ecke neben einem Stift.
  - 4-Achs-Schruppen mit gewählten Flächen: in die erste Zeile einer Lage über eine Helix statt
    über die Rampe hin und her (P-2026-10-17-04; mit „nur Gleichlauf“ 2 → 0 Kehren). Grün auch
    `szenario_vierachs_flaechen`, `_nocke`, `_schruppen`, `_nut`, `_mantelnut`.
  - Im vollen Szenario-Lauf übrig:
    - Testteil, Kontur T1: in der dreieckigen Tasche passt Ø 12 gerade so; die Mittelbahn ist ein
      Dreieck von 1 mm Umfang, dort wendelt er eng hinab – kein Hin und Her.
    - Geist (STL), 3D-Schlichten: Die „Kehren“ sind winzige Schleifen in engen Mulden, kein
      Hin und Her. Dabei gefunden: Zwischen nahen Stücken hob es 394-mal senkrecht im Vorschub an
      (2,8 m) – jetzt im Eilgang, etwa 62 → 55 min (P-58).
- Schräge Flächen ohne Umweg (P-54, Manuel am Schwenkteil auf der G550):
  - An der 5-Achs-Fräse legt „Anlegen“ die Ebene selbst an und macht dort weiter.
  - An der 3-Achs-Fräse gibt es den Haken „Bahnen dafür anlegen und im Einrichtblatt notieren“
    (bis P-2026-10-17-08 „Schräg gespannt fräsen“): eine Aufspannung, das Teil
    gekippt; das Einrichtblatt nennt Winkel und Achse.
  - Der Taschenboden heißt „Boden einer Tasche – Räumen“.
  - Der Boden eines Lochs bis Ø 40 meint das Loch (Frage 5).
- Weiter:
  - Werkzeugkiste mit Hoffmann-Daten (77 Reihen, P-48).
  - Gleiche Rundungen und Fasen auf einmal anwählen (P-49).
  - Die Vorschau-Schruppbahn wird wiederverwendet (P-50; Geist 702 → 571 s).
  - „Beispiele laden“ beginnt leer, mit „Alle anhaken/abhaken“ (P-55).
- Rote Szenarien aus dem vollen Lauf:
  - Behoben: `szenario_loch_schraeg`, `szenario_lagerbock`, `szenario_platte` (seit P-12/-13, in
    P-54); `szenario_schwenkteil` (Wechselpunkt Z 150 lag seit P-01 im Teil, P-56).
  - B-026 (`szenario_vierachs_drehteil`) behoben in P-57.
  - `szenario_mausrad` prüft „mit Fokus“ nur noch, wenn die Rasten ankommen (P-62); grün. Das
    Mausrad-Szenario
    scheint am Prüfaufbau zu liegen: Rasten über XTest kommen in gamescope nicht an, die Nummer
    mit Fokus rollt nicht.
- 3D-Schruppen nur über den gewählten Flächen: gebaut und zurückgenommen (Frage 6, mit Bild).
- Nachgezogen (P-59 … P-66):
  - „Anlegen“ an der G550 nachgespielt (Ebene A60, keine Berührung, ohne falschen Hinweis
    „Werkzeug quer“).
  - Beim Anstellen sagt der Tooltip, warum es nur mit dem Kugelfräser geht.
  - Die Zeilen von „Alles aus dieser Aufspannung“ haben keinen Knopf „Ebene schwenken“ mehr.
  - Wände und Ecken einer Tasche in der Schräge kommen mit ihrem Boden in dieselbe Ebene.
  - In der Ebene eines Lochs hakt sich das Räumen nicht mehr an (es räumte die ganze Schräge).
  - B-026 (Drehteil) samt Folgefehler im Modell der Stange (P-61).
  - Formularzeilen werden erst später gelöscht (der Absatz in „Maschine bearbeiten“).
  - Im Freivorschub kein Ausflug hin und zurück mehr (P-67).
  - In einer gekippten Aufspannung zeigt das Fenster das gekippte Teil (P-69). Das Einrichtblatt
    nennt Winkel, Achse und den Nullpunkt dieser Aufspannung (P-70).
  - Manuels Klotz mit 45°-Fase (`schrägemitklotz.FCStd`, Kopie): 5 Achsen → Ebene A−45 → Räumen;
    3 Achsen → gekippt 45° → Räumen.
- Der zweite volle Lauf (nach P-62): 149 von 151 grün. `szenario_maschine_bearbeiten` stürzte ab
  (behoben in P-63, danach zweimal grün); `szenario_rundum_drehmaschine` lief allein grün – im Lauf
  rechneten nebenher weitere Szenarien.
- Die Patches der Nacht noch einmal am Code durchgesehen (P-2026-10-17-01 bis -03):
  - Ein Eilgang hinab endet nie im Material vor der Operation (das 3D-Schlichten fuhr bis 2 mm
    über das fertige Teil hinab – über Treppen vom Schruppen hinweg).
  - Die Helix im Planfräsen 4 Achsen drehte im Gleichlauf falsch herum; an einer schrägen Fläche
    keine Helix mehr, wo die Fläche höher liegt.
  - Schräge Flächen je Lage gemerkt („unten“ geändert); neue Ebenen und gekippte Aufspannungen
    kommen vorn in eine laufende Kette (N-Eck), statt sie zu ersetzen; mit einer Kante dazu kein
    Planfräsen der ganzen Oberseite; ein Zapfen im Lochboden macht eine Tasche; nur Wände über
    der Schräge gehen mit in ihre Ebene.
- Der dritte volle Lauf (Stand P-2026-10-17-03): 151 von 151 grün. In `kehren.txt` fiel das
  Planfräsen am Block auf (4 Kehren, seit P-67): Das Bügeln von Hin-und-zurück nahm Höhen bis
  0,05 mm als gleich und griff die flache Rampe an ihrer Wende an – behoben in P-2026-10-17-06,
  zusammen mit dem, was eine zweite Durchsicht fand (Eilgang-Schutz mit der Fräserform und am
  Rand, Helix im 4-Achs-Schruppen nur über Gefrästem, Taschenwände gegen jede angrenzende Fläche).
- Danach (Stand P-2026-10-17-07): alle 121 Prüfdateien im Wochen-Build grün; in der Release 1.1.4
  die Prüfdateien und Szenarien der Nacht (`test_freiwege`, `_vierachs_bahn`, `_vierachs_plan`,
  `_bohrung`, `_gleiche_flaechen`, `_schlichten3d`; `szenario_schraeg_anlegen`, `_schraeg_g550`,
  `_gleiche_flaechen`, `_beispiele`, `_loch_schraeg`, `_vierachs_plan`) grün. Geist, 3D-Schlichten:
  58,3 min (55,4 nach P-58) – der Eilgang-Schutz nimmt 42 Eilgänge hinab ins Treppen-Restmaterial
  am Rand des Rohteils (P-2026-10-17-07). Neu gefragt: Frage 8 (Wandfahrt des Planfräsens).
- Das Fenster steht nicht mehr (Pausen aus `pausen.txt` des vollen Laufs, P-2026-10-17-09/-10):
  Geist (STL) 21,9 → 1,0 s und N-Eck-Kette 15,4 → 1,2 s (die Lochboden-Erkennung von P-54 holte
  jedes Dreieck mit `getElement`; das STL-Modell wird beim Umschalten der Aufspannung als Netz
  gezeigt); Öffnen am Testteil 3,2 → 1,3 s, Zielzeit 3,0 → 0,5 s (Punkt-in-Fläche für alle Zellen
  auf einmal, dieselben Ergebnisse); „Anlegen“ mit Wegkippen 6,2 → 0,8 s (die Rechnung atmet,
  P-2026-10-17-11); Simultan-Planen je Schritt 1,7 → 0,9 s (P-2026-10-17-14). Übrig über 1,5 s:
  das Restbild im Prüffenster (5 Achsen simultan, ein Schritt 1,7 s), das Anlegen eines Jobs in
  FreeCAD (1,7 s).
- In der Flächenliste „(siehe unten)“ statt „(unten)“ (P-2026-10-17-13).
- Vierter voller Lauf (Stand P-2026-10-17-10): 150 von 151 grün; `szenario_vierachs_schruppen`
  fand „Anlegen“ unter Volllast noch gesperrt (die Vorschau rechnete) und lief allein grün. Kehren
  wie im Lauf davor, nur das Planfräsen am Block wieder 0.
- Dritte Durchsicht (P-2026-10-17-12): Eilgang-Schutz wieder mit der halben Zelle, ein leerer
  Schnitt und offene Drähte fallen in `eingeschlossen` auf die alte Rechnung zurück, die
  Netz-Eigenschaft der STL-Anzeige markiert nichts mehr als geändert. Alle 121 Prüfdateien auch
  in 1.1.4 grün.
- Der 3-Achs-Hinweis wie von Manuel vorgeschlagen (P-2026-10-17-08); neu gefragt: 8 (Wandfahrt),
  9 (Rundachsen im Namen der Ebene wie an der Steuerung?).
- Der Knopf „Ebene schwenken (3+2) …“ im Assistenten ist weg (war seit P-54 immer versteckt), die
  Hilfe beschreibt den neuen Weg (P-2026-10-17-05). Der Befehl in der Werkzeugleiste bleibt.

**Der 16.10. abends (P-2026-10-16-36 bis -47, 0.260.33 → 0.260.44):**
- Einrichtblatt: Das Fenster öffnet sofort, die Bilder kommen nach und nach; beim Halter ein Link
  „im Katalog“.
- B-025 (Querachse, Schaftgrenze auf dem falschen Strahl) behoben, danach beschleunigt.
- W-022 Punkt 3:
  - Die Halter sind nach den öffentlichen Katalogzeichnungen nachgebaut (SK40, BT40, HSK-A63,
    VDI30); gegen eine STEP-Datei geprüft: auf 0,1 mm gleich.
  - Jede Vorlage verlinkt ihr Vorbild; ohne Link sucht der Knopf im Katalog.
  - „Halter aus Datei (STEP, STL) …“ liest die Kontur des eigenen Halters.
- B-020: Ein Teil als Link in der Maschine landet jetzt im eigenen Dokument, in beiden Assistenten.
- Der volle Szenario-Lauf im Wochen-Build lief unterbrochen weiter. Rot waren nur
  `szenario_erster_start` (18 Menüeinträge, behoben) und `szenario_vierachs_stl` (702 s;
  `# ZEITLIMIT:` je Szenario).

**Der 11.10. ab Mittag (P-2026-10-11-42 bis -58, 0.213.48 → 0.213.64):** Manuels Antworten zu
Frage 10 und 11 gebaut („Plan indexiert“ rundum vorbelegt mit dem Schruppfräser, auch Face8 zur
Achse; Seiten mit dem Schaft als Haken; „C dreht nicht zurück“ beim Schruppen); der 4-Achs-
Assistent sagt vor dem Anlegen, mit wie viel ap × ae die Kugel nach dem Schruppen eingreift und ob
Halter oder Schaft anstoßen („bräuchte mindestens … mm“); „Folgelagen nur, wo nötig“ (Haken,
vorbelegt an): am Nasen-Testteil Schruppen 15,3 → 11,1 min, mit 5 mm Zustellung 64 → 37 min.
Kein Stehen: „Programm schreiben“ auf einem Nebenrechner (2,3 → 0,2 s), Flanke, Restschlichten und
3D-Schlichten mit Wegkippen im Hintergrund, Materialstand im Takt, die Kopie für die Arbeiter ohne
Vorschaubild (0,58 → 0,16 s). Das Voxelmodell (`camaddon/voxelstange.py`) rechnet auf allen Kernen
und füllt das Teil übers Netz in 0,1 s. Berichtigt: die „408 mm³ je mm“ vom Morgen (Messfehler).

**Der 11.10. nachmittags (P-2026-10-11-59 bis -72, 0.213.65 → 0.213.77):** Mit Flächen ist der
Haken „Querachse“ beim Schlichten grau und sagt warum (Frage 12 an Manuel). Der Abspieler im
Prüffenster rechnet weite Sprünge im Takt (ans Ende: 3 s → höchstens 0,19 s am Stück). **Die
Schlichtbahn mit der Querachse schnitt an der Nase bis 0,1 mm ins Teil** (nachgemessen: Kugelmitte
gegen ein feines Netz, die schlimmsten mit OpenCascade) – das Zusammenfassen maß seit „C dreht
nicht zurück“ gegen die falsche Normale, weite Sprünge fuhren schräg an Seitenflächen entlang.
Behoben (-61): höchstens 0,004 mm (die Vernetzung). Rundum ohne Querachse, mit Flächen und „Plan
indexiert“ nachgemessen: sauber. „Kollision prüfen“ mit der CLX550 156 s – der größere Teil ist
Python je Station, nicht OpenCascade; nicht weiter verfolgt. 3-Achs-Schlichten und Restmaterial am
3-Achs-Testteil nachgemessen: höchstens 0,003 mm ins Teil; die 5-Achs-Flanke an zwei Kegeln (auch
zwischen den Stellen): höchstens 0,007 mm. **Stößt ein Halter an, bieten die Assistenten
und das Prüffenster „T1 auf … mm ausspannen“ an** (-63 bis -65): ein Klick setzt die Länge ab Spindelnase in
der Werkzeugverwaltung; „bräuchte mindestens“ gilt im Prüffenster jetzt für die ganze Operation
(Nase: T1 49, T2 53 mm mit dem Kopf des gewinkelten Halters). **Lag-Sonde im Szenario-Lauf**
(-66): jedes Szenario schreibt `pausen.txt` – wo das Fenster wie lange stand und was dabei rechnete.
Damit gefunden und behoben (-66 bis -69): Fläche anklicken im Assistenten 7,3 → 2,0 s (passt je
Fläche gemerkt), „Anlegen“ bis 26 → 1,7–3,9 s (Abstandsfeld des Räumens bitgleich ~200× schneller,
das Fenster zeichnet beim Rechnen neu), der Materialstand-Beobachter am 5-Achs-Job 18 s → nichts
(5-Achs-Programm je Inhalt gemerkt), „Kollision prüfen“ an der Nocke 5,9 → 0,9 s (gemeinsame Daten
einmal gepickelt), Neu berechnen am Schwenkteil 84 → 44,5 s (Strahlenschnitt auf den Nebenrechnern).
Das erste 5-Achs-Programm rechnen beim Öffnen des Prüffensters jetzt die Nebenrechner (-70: 12 →
1,3 s am Stück; dabei zwei Fehler aus -60 im Abspieler behoben); beim Anlegen atmet die Oberfläche
auch im Materialstand und in den Hüllflächen, die Bleistift-Vorschau rechnet auf einem Nebenrechner
(-71: Platte 5,3 → 0,7 s, Bleistift 4,3 → 1,3 s), auch beim Ändern im Assistenten (-72: Entgraten 3D
3,5 → 0,7 s). Alle 131 Szenarien liefen mit der Sonde; fast alles bleibt unter 1 s.
3-Achs-Testteil nachgemessen (Luft im Vorschub je Satz im Materialstand, Zappler): keine Zappler;
echte Luft nur Räumen T1 7 s (ein Ring 1 mm vor einer schon freien Wand) und 3D-Schruppen 6 s (die
letzten 2 mm des Eintauchens) – nicht der Rede wert; was das 0,5-mm-Raster sonst als Luft zeigt, ist
die 0,3-mm-Haut an den Wänden, die es nicht auflöst (genau nachgerechnet: die Kontur nimmt sie).

**Der 11.10. abends (P-2026-10-11-73 bis -84, 0.213.77 → 0.213.88):** Hilfe zu den Neuerungen
nachgezogen. Bohrungen beim Anklicken je Form und Fläche gemerkt (Deckel 1102 → 8 Fragen, 3,4 →
1,6 s). Der räumliche Rest vor einer 3+2-Ebene trägt gesammelt ab und fängt beim Stand der vorigen
Ebene an (Schwenkteil, beide Ebenen 18,6 → 3,7 s, derselbe Rest); FreeCADs Adaptiv-Kern rechnet
mit Oberfläche auf einem Nebenrechner – Schwenkteil längste Pause 14,8 → 1,05 s. **Gefunden:
FreeCADs Adaptiv-Kern (libarea) liefert bei gleicher Eingabe nicht dieselbe Bahn** (sechs Aufrufe,
sechs Bahnen) – „Räumen“ mit Adaptiv hat darum je Sitzung ein paar Sätze mehr oder weniger; das
liegt in FreeCAD. Das Räumen rechnet ohne Vorgabe die Ringvarianten gleichzeitig auf den
Nebenrechnern, „adaptiv“ derweil im Hauptprozess (-77: Testteil 6,0 → 4,1 s mit warmen
Arbeitern). Alle Operationen atmen bei jedem Neuberechnen, nicht nur beim Anlegen; die übrigen
Uhren und die Rückrufe angeklickter Flächen laufen dafür nie mitten in einer Rechnung (-78:
3D-Schlichten umstellen 2,25 → 0,62 s). **In RC1 (Manuels Version) nachgeprüft:** P-74 bis -78
grün; Flächen anklicken stand dort doppelt so lange wie in 1.1.4 – `form.Faces` ist in 26.3
viermal so teuer, die Analyse einer Fläche holt jetzt nur diese (-79, `formteile.py`: RC1,
18 Klicks am Testteil 3,8 → 1,4 s). 29 bedienintensive Szenarien in RC1: sonst nahe an 1.1.4;
ein Absturz unter Volllast im Neuberechnen gleich nach dem Schließen des 4-Achs-Assistenten –
dort wird jetzt ohne Ereignisse gerechnet (-80, `uhren.still`). Die Wandhöhe über der Unterkante
ohne einen Schnitt je Millimeter (-81: RC1, Deckel anklicken 2,8 → 0,6 s, Testteil 4,7 → 1,3 s),
„Auf der Maschine prüfen“ atmet beim Rechnen am Stück (-82: RC1, Nocke 2,7 → 0,8 s). Danach alle
113 Prüfdateien in 1.1.4 und RC1: grün (in RC1 bis auf `test_goldene_bahnen` – Umgebung, eine
Koordinate in der sechsten Stelle; in 1.1.4 überspringt sich `test_export`). Das Räumen rechnet die
Hüllflächen einmal vor dem Verteilen (-83: Testteil 9,7 → 6,8 s, Rechenzeit 81 → 28 s). **B-019
gefunden und behoben (-84):** Der Adaptiv-Kern lässt an der Platte des Prüfstands in jedem Lauf eine
Nadel stehen (bis 0,04 mm², 20 mm hoch), die das Raster nicht sah – jetzt gesucht, genau
nachgesehen und am Ende der Lage von der Seite nachgeholt (+0,03 min je Nadel).
`test_pruefstand` bleibt gelegentlich rot an „platte/raeumen oben+tasche“ (35,6 statt höchstens
35,27 min): die Streuung des Kerns selbst.

**WEITERARBEIT an der allgemeinen Gesamtplanung (Manuel, 2026-10-08).**
**Auf GitHub veröffentlicht:** Version 0.203.1 auf `main`, einschließlich aller
22 zuvor lokalen Addon-Patches; Veröffentlichung auf Manuels ausdrücklichen Wunsch
am 2026-10-08 direkt bei GitHub bestätigt (P-2026-10-08-14).
**Programmfenster (0.203.1):** Einstellungsbereich übernimmt den aktiven Dialoghintergrund
auch bei dunkler Systempalette; helles/dunkles FreeCAD-Theme und Steuerungswechsel
auf Bildschirm 2 geprüft (Steuerung 13).
**Verbindliche Maschinenwahl (0.200.1):** Schwenkdialog behält die Jobmaschine auch
mit 0/1 Rundachsen, zeigt reale Anschläge und liest sie vor OK erneut. Alle sechs
Beispielmaschinen, neuer/bisheriger Dialog auf DP-1 und NC ohne fiktive Achsen geprüft
(Strategien 16.13).
**Werkzeugzugang (0.201.0):** Schwenkdialog wählt das tatsächliche Jobwerkzeug;
T-Nummer, Länge und Halterachse gehen in die Kinematik ein, vor OK frisch gelesen
(Strategien 16.14). Simultanausgabe (0.201.1) nutzt auch feste/einzelne reale Achsen und lässt
unerreichbare Operationen ausdrücklich unbearbeitet aus; keine senkrechte Ersatzbahn
(Strategien 16.15). Ebenenbereiche (0.201.2) werden auch nach geänderten Anschlägen
im gemeinsamen Export ausgelassen und im räumlichen Rest erhalten (Strategien 16.16).
**Gemeinsamer Maschinenzugang (0.201.3):** Alle Bahnachsen aus der tatsächlichen
Maschine für Export, Abspieler und Materialstand; sechs Maschinen, Kreisextrema,
absolute/relative Rundbewegung, Materialnachrechnen und goldene Gesamtfolge samt
Zeit/Speicher geprüft (Strategien 16.17). **Simultanteilbereiche (0.202.0):**
erreichbare vollständige Schnittzüge zwischen vorhandenen Rückzügen bleiben erhalten;
neue Verbindungen gegen Rohteil/Werkzeug/Halter/Spannung/Maschinenmodell geprüft,
ausgelassene Züge mit Grund und unverändertem Materialrest (Strategien 16.18).
Sechs Maschinen und DP-1 geprüft; goldene Gesamtfolge unverändert.
**Bewegter räumlicher Rest (0.203.0):** Wirkliche NC-Achsbewegungen nach Simultan-
operationen werden in die nächste 3+2-Ebene übernommen, für Kugel und endliche
zylindrische Schneide mit konservativer Bewegungsschranke. Ausgelassene Züge bleiben
stehen; unbekannte/unsichere Bewegung fällt auf das ursprüngliche Rohteil zurück
(Strategien 16.19). Sechs gelesene Kinematiken und DP-1 geprüft.
Nächster Schritt: qualifizierte Ein-/Ausfahrten innerhalb eines zusammenhängenden
Schnittzugs, weitere Schneidenformen und automatische Aufspannungswahl.
Maschinenweite Vorgabe: Richtungen und Grenzen aus der tatsächlich gewählten
Maschine; unerreichbare Bereiche mit Grund auslassen und als unbearbeitet kennzeichnen.

**Räumlicher Rest zwischen 3+2-Ebenen (0.200.0):** Mehrere BRep-Abschnitte je Strahl
und endliche Fräser mit beliebiger fester Richtung; native Gegenprobe am Hohlraum,
Referenz-/Zeit-/Speicher- und vorhandene 3+2-Prüfungen bestanden. Sichtprüfung auf DP-1.
Für Kugel und endliche zylindrische Schneide ist kontinuierliches Umorientieren
über tatsächliche NC gebaut (16.19); seit P-2026-10-11-90 jede Schneide (Torus, Konik, Fase,
Radien) als Kugeln und Zylinder, innen eine Treppe in der Schneide, außen der volle Zylinder –
vorher gab es nach einem Torusfräser in einer Ebene davor keinen räumlichen Stand, die nächste
Ebene fing beim Rohteil an. Offen bleibt die automatische Zugänglichkeits-/Aufspannungswahl
(Strategien 16.12) – sie ändert, was das Addon wählt: erst als Bild mit Zahlen an Manuel.

Der gemeinsame Schrupp-/Schlichtvergleich ist gebaut und qualifiziert (P-2026-10-08-03, Strategien 16.10).
Er wählt innerhalb eines angegebenen Zwischenlagenbereichs und der eingerichteten
Schlichtwerkzeuge/-bahnen; tatsächlicher Export, gemeinsame Übernahme, Rücknahme und
Referenz-/Zeit-/Speicherprüfungen sowie Bildschirm 2 geprüft. Manuels Sichtprüfung steht aus.
Der räumliche Rest ist für 3+2-Übergänge und tatsächliche Simultanbewegungen mit
Kugel/endlichem Zylinder gebaut; weitere Schneidenformen und automatische
Aufspannungen fehlen weiterhin. Die G550 ist ausschließlich ein zusätzlicher
Beispiel- und Gegenprüffall; Strategien verwenden die tatsächlich gewählte Maschine.

**G550-Freiformbeispiel 0.199.1:** gemeinsame Folge mit
3,5-mm-Zwischenlagen, 316,63 statt 357,52 s; 60 Schlichtkombinationen, beide freien
Richtungsfolgen, feines Raster einschließlich Vorbearbeitung und geschriebene NC-Geometrie
geprüft. Beispiel und vier Referenzen aktualisiert; frischer Export ohne Schreibflag exakt,
1066,58 s instrumentierte Qualitätsprüfung und 401,22 MiB Python-Spitze. Einzelheiten in
Strategien 16.11 und Beispiel-README; vorherige Referenzen im lokalen Prüfarchiv.
Dauerhafte Prüfdaten: `../../ergebnisse/gesamtplanung-2026-10-08/`.

**5-Achs-Materialansicht:** Gleicher farbiger Rohteil-/Sollteil-Vergleich wie bei 4 Achsen;
Kugelmitte aus tatsächlicher Kinematik, senkrechte Vorbearbeitung, Teil/Bahn und Zurückspulen.
Vorschau mit 0,5-mm-Raster; genaue Qualitätszulassung im Simultanvergleich (P-2026-10-07-04).

**G550-Simultanbeispiel:** fertiger Flanken-Schlichtjob mit D12 auf Winkelaufnahme unter
`beispiele/grob_g550_simultan/`; 252 Vorschubbewegungen ändern X/Y/Z/A/B gemeinsam,
Modellprüfung ohne Kollisionen oder Grenzüberschreitungen, etwa 14 s gerechnet (auf der neu
gebauten Maschine nachgemessen, P-2026-10-10-20). Startskript öffnet Maschine, Job und
Prüffenster im eigenen Profil auf dem zweiten Bildschirm (P-2026-10-06-05).

**GROB G550 als Beispielmaschine:** am 2026-10-11 zum dritten Mal gebaut, jetzt nach der
Kinematik der GROB G-Serie (P-2026-10-11-91; Manuel: „da ist nur ein Ständer, an dem der Tisch
befestigt ist … der Tisch fährt hoch, runter und schwenken … mach das richtig“; GROB: „X- und
Z-Achse auf der Werkzeugseite, Y-Achse und A/B werkstückseitig, auskragend“): die waagerechte
Spindel fährt nur X und Z und zieht sich ganz in ihren Spindelschacht zurück, der Tisch hängt
an einer Säule – Y hebt und senkt ihn, A schwenkt (einseitig gelagert), B dreht. Der Bau vom
10.10. (alle drei Linearachsen an der Spindel, Tisch zwischen zwei Lagerböcken) war falsch.
„Neue Maschine …“ → GROB G550 oder `beispiele/grob_g550.FCStd` direkt öffnen; Achsbewegungen,
Grenzen, Freiräume in allen Endlagen und Oberfläche in 1.1.4 geprüft (`test_beispielmaschine`,
`szenario_grob_g550`). Die beiden Beispieljobs `grob_g550_simultan/` und `grob_g550_freiform/`
tragen seit P-2026-10-11-96 dieselbe Maschine (T-014 erledigt): auf ihr ohne Grenzüberschreitung
und Kollision, die NC-Referenzen der Simultanprüfungen neu.
(Quellen: [spezifikation_grob_g550.md](spezifikation_grob_g550.md)).

**Zusätzliche Räumwahl:** Schritt 3 → Räumen → Bahnerzeugung → „Adaptiv – schneller
Freivorschub“, mit einstellbarer Obergrenze und gespeicherter Auswahl; bisherige Bahnerzeugung
bleibt Standard, alte Jobs und andere Bearbeitungen rechnen wie zuvor (P-2026-10-04-26).
Am Testteil modelliert 9,59 statt 10,28 min; die 8 min Zielzeit sind noch nicht erreicht.
Manuels Klickprüfung steht aus.

Stand 0.203.5 (P-2026-10-09-06). Alles, was hier als gebaut steht,
ist automatisch geprüft und vom jeweiligen Assistenten als Screenshot gesehen. **Manuels Test steht
aus** für alles seit 0.100.0; zuletzt hat er am 2026-10-02 die Schritte des Assistenten
„Bearbeitung“ gesehen („die Menüführung ist gut“).

- **W-001 Maschine aus Baugruppe** – gebaut bis Stufe 4e: Maschine bearbeiten und verfahren,
  schräge Achse, „Neue Maschine …“, Auf der Maschine prüfen, Abfahren, Kollision, Zeit mit
  Beschleunigung (`fahrzeit.py`), Werkzeugspitze (`kinematik.py`). Offen: TCPM wählbar –
  Frage an Manuel, ob seine Steuerung TRAORI/RTCP nutzt.
- **W-002 Werkzeugverwaltung** – gebaut bis Stufe G: Werkzeuge mit Einsätzen je Werkstoff,
  Schruppwerte planen, 26 Werkzeugarten, Halter mit Richtung, Bestückung an der Maschine
  und je Job, Drehrichtung M3/M4, Richtwerte eintragen, eigene Werte je Werkstoff, die Nummer
  am Werkzeug freiwillig (F2, P-2026-10-04-35; geladen und entladen nur über die Magazine,
  P-2026-10-12-114), je Werkzeug „Schaut aus dem Halter“ (P-2026-10-12-113); Magazine je Maschine in der
  Werkzeugverwaltung (Stufe H1, P-2026-10-05-04), die Nummern im Job aus dem Magazin (H2,
  P-2026-10-05-05: Listen mit dem Magazin vorn, gelb „nicht im Magazin“ mit „Ins Magazin
  übernehmen“), Rüstliste im Fenster „Bestückung“ und im Programmkopf mit „Nummern aus dem
  Magazin“ (H3) und die Kollision mit allem, was im Revolver steckt (H4; beides
  P-2026-10-05-06) – Stufe H fertig.
- **W-003 4-Achs-Bearbeitung** – gebaut: V1 Teil in die Stange, V2a/V2c Achse von der
  Maschine, V3 Rundum schruppen, V4 Flächen wählen (Linien längs, Plan indexiert mit
  Passfedernut, Mantelnut, Querbohrungen und Radial bohren, Rundum entgraten), V5 Rundum
  schlichten, Gleichlauf über C; die Spitze fährt über die Drehmitte hinaus, Kugel und Torus
  rechnen mit ihrer Form (P-2026-10-03-07, Manuels Teil neben der Achse); V5e die Spirale
  mit der Querachse (P-2026-10-03-18, Manuels Y-Gedanke: auf ebenen Flächen hält C, Y fährt
  die Gerade – seit P-2026-10-03-22 mit jedem Fräser, seit -23 auch beim Schruppen); die Bahnen
  auch zwischen den Punkten nicht im Teil (Spirale -22, Zeilen -24); die Kugel mit der Querachse
  15° angestellt, nicht mit der Spitze (P-2026-10-04-50, Haken, angehakt). Offen:
  V6, V7 (V2b Drehteile gebaut: P-2026-10-04-01); das Prüffenster malt Fahrten über die Mitte noch nicht (mit dem Kugelfräser seit
  P-2026-10-04-49 schon) – an Manuels
  Teil ohne Folgen gemessen (P-2026-10-03-25: alles grün, nirgends blau), erst für Teile weit
  neben der Achse (Spezifikation Vierachs, V5b „Offen“).
- **W-004 Bedienung** – D-01 bis D-13, D-20, D-21, D-25, D-26, D-28 bis D-30, D-40 bis D-47
  und D-50 bis D-57 erledigt, D-24 mit „Richtwerte eintragen“ und den Werkstoffklassen.
  Entschieden ([Durchsicht](durchsicht_bedienbarkeit.md), Abschnitt 6; Manuel, 2026-10-03):
  D-22 bleibt auf Klick; D-23, D-27 (0.139.0) und D-14 (0.140.0) gebaut; D-20 fertig
  (P-2026-10-04-09: Spindelleistung, „Schruppwerte planen“ mit der gemerkten Maschine). Rest
  von D-26: Tischgröße (die 5-Achs-Fräsen mit Wegen und Schwenkbereichen: P-2026-10-04-08).
- **W-005 Programm für jede Steuerung** – E1–E7 entschieden (je Empfehlung, Manuel
  2026-10-03); gebaut: der eigene Postprozessor mit dem Fenster „Programm schreiben …“ (S1, S3,
  Teile von S2/S4; P-2026-10-03-10); der Wechselpunkt der Maschine in MKS oder WKS, vor jedem
  Werkzeugwechsel und am Ende angefahren (P-2026-10-03-19); Hauptspindel und angetriebene
  Werkzeuge je mit S und C, die Maschine im Fenster wählbar, auch ungespeichert
  (P-2026-10-03-25: Manuels S4/C4 und S1/C1 → `SPOS[4]=0`, `C4=…`, `M1=3 S1=…`); SUPA im
  Siemens-Handbuch nachgeprüft, F_HOME (ShopTurn) und G75 als eintragbarer Weg zum Wechselpunkt
  (-26); die Einstellungen als Haken mit Erklärung in Gruppen, Glätten je Steuerung (S4),
  Vorschub ohne G93 (S5), Satznummern (-27); die Werkzeuglänge `G43 H` nach dem Wechsel an
  LinuxCNC, Fanuc, Haas und Mach (P-2026-10-04-51 – fehlte bis dahin), an Siemens `D1` nach
  `SUPA D0`, wenn kein Wechsel folgt (-52); das Programm nach dem Speichern nachgelesen wie an
  der Steuerung (Länge, Spindel, F, Kreise – -53), an der Drehmaschine LinuxCNC mit G43 und
  Fanuc/Haas ohne G90/G49 im Kopf (-53); TCPM als Haken für 5 Achsen simultan (TRAORI,
  G43.4, G234 – aus; -55); über der Höchstdrehzahl der Maschine n und F im selben Maß
  kleiner – beim Setzen der Werte und im Programm (-56); an der Drehmaschine G7/G8 bzw.
  DIAMON/DIAMOF im Kopf passend zur Maschine (-57); Kommentare in ASCII außer an Siemens
  (-60); Heidenhain iTNC 530 und TNC 640/620/320 im Klartext mit eigenem Nachlesen (Manuel,
  2026-10-05: „Heidenhain muss mit rein“; P-2026-10-05-01), 3+2 dort mit PLANE SPATIAL
  (P-2026-10-05-24). Offen: Steuerung an der Maschine
  (S2), Transformationen (S6), Wochen-Build (S7); die Rundachse
  zwischen zwei Operationen nicht über viele Umdrehungen auf 0 zurückdrehen (Manuel probiert,
  was seine Maschine macht).
- **W-006 Frässtrategien** – 2,5D komplett (Planfräsen, Räumen mit Ringen, Morph, Inseln,
  adaptiv und – nur auf Wahl – Manuels Räumen „stiche“ (P-2026-10-03-31 bis -33: Stiche von
  außen nach innen und Ringe, an Insel wie Wand; Manuel: „wir lassen adaptiv“ – Spezifikation
  Strategien 14),
  Kontur, Nut offen und geschlossen, Bohrung fräsen, Bohren, Zentrieren, Senken,
  Reiben, Gewinde bohren und fräsen, Entgraten mit Fase und Rundung, Restmaterial), 3D
  komplett (Schruppen, Restschruppen, Schlichten in fünf Richtungen mit Steil/Flach,
  Bleistift, Restschlichten), Materialstand in jeder Schrupp-Operation, Prüfstand mit
  Bestmarken, Zielzeit und „× Ziel“, Wettbewerb der Strategien im Assistenten. Offen: siehe
  „Danach“ unten.
- **W-007 Werkzeugkiste** – gebaut (88 Werkzeuge); Jongen 494W und Garant 208165 nach
  Katalog und Datenblatt (P-2026-10-02-91), Gühring 5596 mit Shop-Link (-92), Ceratizit
  CoreLine WPC UNI nach Manuels Link mit Nummer und Maßen je Größe (P-2026-10-03-02). Gühring
  und Sandvik bleiben geschätzt. Werkstoffklassen in der Tabelle, die Liste und die Kiste als
  Baum je Werkzeugart, Mehrfachauswahl zum Löschen, einzelne Größen aus der Kiste (-02). Neun
  Arten (Kugel, Torus, Lollipop, Gewindefräser, Zentrier-, NC-Anbohrer, Gewindebohrer links,
  Kegelsenker, Reibahle) sind echte GARANT-Werkzeuge der Hoffmann Group mit Artikel und Link
  (-11).
- **W-008 bis W-012** – gebaut: Home- und Wechselpunkt; der Assistent in drei Schritten mit
  Aufspannung, Maschine zuerst, Rohteil aus dem Dokument, ein Teil – ein Job; Messstopp
  (jetzt im Block „Schlichten danach“); Maschinen-Speicher; Materialstand mit wählbarer
  Eintauchstelle.
- **W-014 5 Achsen** – begonnen in der Nacht zum 2026-10-04 (Spezifikation Strategien 15): 3+2
  als Job je geschwenkter Ebene. F1 Rechenkern, F2 Ebene als Job, F3 Programm (Siemens CYCLE800,
  sonst ohne Zyklus), F4 auf der Maschine prüfen, F5 Befehl „Ebene schwenken (3+2) …“, F6 Materialstand über Ebenen gebaut.
  Nachgezogen bis P-2026-10-03-46: Schwenkhöhe, schräge Bohrungen, Programm mit der Maschine,
  Bohren am Schwenkkopf, Knopf im Assistenten, Bestückung je Aufspannung.
  D-1 … D-5 entschieden (2026-10-04); gebaut D-1, D-2 (P-2026-10-04-37), D-5 (-36), D-4 (-38: Sprungmarken,
  vollständiger Einstieg, Kopf mit Werkzeugen und „knapp“).
- **W-015 5 Achsen simultan** – (Spezifikation Strategien 16) Kern S1 ohne TCPM (`simultan.py`,
  Verdichten auf 0,005 mm). **S2 Kugelfräser angestellt** (Manuel, 2026-10-04: „Ja, so bauen“ –
  E-2 und E-3 entschieden): P-2026-10-04-21 – „3D-Schlichten“ mit der Eigenschaft „Anstellen“
  (`angestellt.py`): nur so viel wie nötig, mindestens 15° zwischen Achse und Normale, eine
  Rundachse; Prüfen, Kollision und Programm mit den Rundachsen je Punkt (G93). An der Kuppel 6 %
  länger, nirgends mit der Spitze. Ohne den Haken bleibt alles wie bisher. Im Assistenten
  (P-2026-10-04-22): beim 3D-Schlichten der Haken „Anstellen (5 Achsen simultan)“, frei an einer
  5-Achs-Maschine mit Kugelfräser. Nachgerechnet auf allen drei 5-Achs-Beispielen (Tisch/Tisch
  um X, Kopf/Tisch um Y, Kopf/Kopf um X): eine Rundachse kippt bis 29,4°, die andere steht.
  **S3 Flanke** (Manuel, 2026-10-04: „Ja, so bauen“, „selbst anhaken, wenn schneller“):
  P-2026-10-04-24 – die Operation „Flanke“ (`flanke_bahn.py`, `flanke.py`): schräge Wände aus
  Geraden mit dem Mantel eines Schaftfräsers in einem Umlauf; an der Tasche mit 10° Formschräge
  0,69 min auf der Maschine statt 4,26 min Kugel in Höhenlinien. Im Assistenten
  (P-2026-10-04-25): der Block „Flanke (5 Achsen simultan)“ an einer 5-Achs-Maschine, im
  Wettbewerb mit dem 3D-Schlichten – die schnellere hat den Haken. **Zum Ausprobieren:**
  `beispiele/tasche_formschraege.FCStd`, „Beispielmaschine laden …“ → 5-Achs Tisch/Tisch, die
  acht schrägen Wände anklicken → Bearbeitung. **S4 Wegkippen** (Manuel: „Ja, bauen“): P-2026-10-04-30
  – beim 3D-Schlichten der Haken „Wegkippen (5 Achsen simultan)“: die Achse kippt von der Wand weg,
  nur wo der Halter mit der Auskragung sonst anstieße; darunter, wie weit der Fräser mindestens
  herausstehen muss. Kavität 30 tief, Schrumpffutter Ø 21: 26 statt 32 mm (2 mm Spiel am Halter,
  0,5 am Schaft, einstellbar: „SpielHalter“, „SpielSchaft“; P-2026-10-04-31). Auf der
  Tisch/Tisch-Maschine dreht C dabei rundherum – die Zeit kam vom Programm (1° wie 1 mm
  beim Schnittvorschub), seit P-2026-10-04-42 mit der halben Geschwindigkeit der Rundachse:
  rechte Kavitätenseite 3,00 → 1,52 min; seit P-2026-10-04-47 drehende Eilgänge als G1 im G93 und
  das Schwenken in einem Zug: 1,09 min (senkrecht 1,03). **S5 Entgraten in 3D – Prototyp zum
  Besprechen** (Spezifikation Strategien 16.3 S5, Bild an Manuel 2026-10-04): am Schwenkteil 24
  Kanten neu mit 5 Achsen (Fase 0,5 auf beiden Flächen), 10 bräuchten einen kleineren Fräser,
  1,7 min. **Gebaut (P-2026-10-04-65)** auf Manuels Antwort („nicht das Werkstück beschädigen“,
  „nicht nur auf den 45-Grad-Fräser“, „auch auf einer Dreiachs-Maschine“): Operation „Entgraten
  3D“ – 5 Achsen mit Fasenfräser oder Fräser mit ebener Stirn, 3 Achsen mit Fasenfräser senkrecht;
  im Assistenten der Block „Entgraten 3D“ (P-2026-10-04-66).
  **Durchgesehen 2026-10-24 nachts (Manuel: „schau das die werkzeugwege sinnvoll sind vor allem
  im 5 achs bereich“):** die Maschinensätze aller 5-Achs-Szenarien (Vorlage zum Mitschreiben in
  `~/freecad_cam/wip/pruefhelfer/`). Sauber: Kuppel angestellt, Flanke, Simultan-Planung, Entgraten
  3D, 3+2. Behoben (P-2026-10-24-29): Zwischenpunkte mit gemittelter Werkzeugachse ließen A kurz
  abtauchen, und das Wegkippen kippte kurz vor und zurück – an der Kavität kurze Wenden von A
  54 → 1 (P-2026-10-25-06), Sätze mit mehr als 20° Drehung 9 → 0.
  **4 Achsen gleich mit durchgesehen (alle 4-Achs-Programme des vollen Laufs):** keine kurzen
  Wenden der Rundachse, außer am Geist (STL) – A wackelt dort um 0,05–0,09°, wo Y quer fährt
  (Schruppen 43-mal in 110 000 Sätzen, Schlichten 6-mal in 93 000) – behoben P-2026-10-25-07
  (eingesetzte Zwischenpunkte rasteten für sich auf einen anderen ψ) –, und an der Nase, wo 1°
  breite Sektorzeilen die Richtung wechseln (gewollt).
- **W-013 Manuels Testteil** – T1, T1b, T2, T3, T4 und T5 gebaut: das Räumen aller Höhen
  10,3 min (vorher 26,3), adaptiv, wo Ringe die Last nicht halten, dünne Lagen breit, „Rest
  räumen“ mit dem Ø 6, „Schlichten danach“; der Job sechs Arbeitsschritte mit drei
  Werkzeugen. Offen: T5d (unten); die 1,5 × Ziel zeigt der Assistent fürs Räumen (1,48 vor
  T2), für den ganzen Job ist sie nicht gemessen. Seit P-2026-10-04-59 hebt die Bahn nur so weit
  ab, wie das Material es verlangt (3D-Schruppen: Hub 315 → 37 mm), seit -61 geht der Eilgang
  vor dem Eintauchen bis 2 mm über das Material (Platte: Eintauchen durch Luft 133 → 89 mm). **Befund 2026-10-04 nachts (zum Besprechen,
  nichts geändert):** Das Räumen T1 fährt 3,5 m im Vorschub ohne Material (Materialstand Satz
  für Satz nachgefahren, Fräser genau) – davon 2,9 m die Verbindungen des Adaptiv-Kerns „durchs
  Freie“, die schon mit RUECKWEG 3 × Vorschub fahren (2 706 mm/min), 0,5 m mit dem
  Schnittvorschub; zusammen etwa 1,6 min von 10. Die anderen fünf Arbeitsschritte fahren keine
  Läufe über 20 mm durch die Luft. **Seit P-2026-10-04-39 im Freien mit dem Freivorschub** (alle
  Strategien, `freiwege`): Räumen T1 10,27 → 9,59 min. **Ebenso (zum Besprechen):** In der dreieckigen Tasche passt der
  Adaptiv-Kern mit dem Ø 6 nicht; das Räumen fällt auf Ringe zurück und nimmt über 16 mm am
  Stück bis 4,5 ae (Prüfstand: Eingriff bis 5,1 ae) – gegen „die Last im Rahmen“. **Seit
  P-2026-10-04-32 gemeldet** (Manuel: „dass keine Werkzeugbrüche entstehen“): gemessen auch ohne
  den Adaptiv-Kern, im Assistenten an der genauen Bahn („… keine Bahn hält hier die Last (bis 3,7
  ae): zu eng für diesen Fräser, Bruchgefahr …“), beim Neuberechnen eine Warnung im Bericht.
  **Seit P-2026-10-04-33 vermieden** (Spezifikation Strategien T5e): feiner gerechnet, wo es
  reicht, sonst mit gesenktem Vorschub in den Sätzen, die die Last sprengen – am Testteil die
  Ringe mit 29 Sätzen bis 0,3 × F, Last 1,49 ae. Manuels D-Bahnen (Bild 2026-10-04) an seiner
  Skizze geprüft: adaptiv ist dort schneller und hält die Last – zurückgelegt (Spezifikation
  Strategien T5e).
- **FreeCAD-Versionen (2026-10-12):** geprüft wird nur gegen die aktuelle Release (1.1.4 vom 28.09.)
  und den neuesten Wochen-Build (26.3 RC1 vom 08.10. – Manuels Version); immer wieder nachsehen
  (Arbeitsregeln, Abschnitt 9). Voller Lauf zuletzt am 2026-10-12 in 26.3 RC1 mit 0.255.3: 117 von
  117 Prüfdateien und alle Szenarien grün (nach P-141 bis -145). Der Wochen-Build vom 16.09. in
  `fcenv` ist veraltet und wird nicht mehr geprüft.
- Frühere Stände: 1.1.4 auf Manuels Rechner (Arch-Paket, Python 3.14) – alle 71
  Prüfungen und 98 Szenarien grün mit P-2026-10-02-85, seither je die Prüfung und das Szenario
  zum geänderten Teil. **1.1.3 (stabil):** mit 0.203.1 waren 19 von 110 Prüfungen und 25 von
  125 Szenarien rot (eine Regression im Abspieler, Umlaute ohne UTF-8-Locale, Wanduhr-Zeiten,
  zweiter Bildschirm, veraltete Erwartungen, elf Szenarien am Zeitlimit von 180 s auf dem
  ausgelasteten 4-Kern-Prüfrechner) – mit P-2026-10-09-01 (0.203.2) alles grün, die schweren
  Szenarien einzeln mit `CAMADDON_ZEITLIMIT=900`. Wochen-Build 26.3.0 dev (2026-09-16) zuletzt
  voll grün mit 0.96.0; auf Manuels Rechner gibt es beide nicht (Einrichten lädt mehrere GB –
  vorher fragen). Im Wochen-Build stürzte 26.3 einmal beim Schließen des 4-Achs-Fensters ab
  (`closeDialog`, FreeCAD selbst) – bleibt im Blick.

## Nächster Schritt (konkret)

**Stand 2026-11-29 (0.433.0) – neuer Weg: Rechenkern in Rust. Wer daran weiterbaut, liest zuerst
docs/rechenkern_plan.md ganz** (`kernel/`, englisch, Begründung in kernel/README.md; Brücke `camaddon/kern.py`): schwere Zahlenarbeit in einem Prozess auf allen Kernen. Die
Hüllfläche läuft darüber (am Geist 26–49× schneller, 0,1 statt 1,8 GB); die Programme für Linux und Windows liegen bei
(aus `.github/workflows/kernel.yml`, Herkunft in camaddon/bin/README.md). Rechnung 2 (Abtrag im Höhenfeld), 3 (Höhen des Netzes im Raster) 4 (Hüllfläche je Stellung, 4-Achs: am Geist 9–13× schneller) und 5 (Halterprüfung: 31× schneller) sind drin; die Hüllflächen rundum gehen über Rechnung 4 – Gewinde-Erkennung an STL-Körpern über Rechnung 6; Geist im 4-Achs-Assistenten 57 s statt 440 s, an der 5-Achs-Fräse 268 statt 525 s, 5,4 GB (Rechnungen 1–12, Kern auch als Dauerläufer mit Feld und Netz; Testteil 3-Achs 101 statt 127 s, Freiwege 30 → 13 s). Als Nächstes: rechenkern_plan.md, Abschnitt 7.
Der Workflow `pp-fehlerfrei` ist gestoppt (Manuel) – sein Skript `siemens/alle_vergleich.py` (zwölf
Python-Prozesse, 25 GB) war die Ursache von vier der fünf Abbrüche am 28.11., nicht die FreeCAD-Läufe.

**Stand 2026-11-28 abends (0.414.0):** Wochen-Update gepostet (Discussion 8, Archiv im Zweig forum).
Die fünf Sitzungsabbrüche des Tages kamen von ~57 gleichzeitig gestarteten Prüfläufen (Speicher voll); seitdem lässt
eine Wache höchstens drei FreeCAD-Läufe zugleich zu (arbeitsregeln.md, Abschnitt 5). Workflows (Skripte unter ~/freecad_cam/wip/strategien/<thema>/); wird die Sitzung beendet,
mit `Workflow({scriptPath, resumeFromRunId})` fortsetzen:
- `nut-wege`: übernommen in 0.413.0.
- `pp-fehlerfrei` (Basis e775bf36, abgebrochen, neu zu starten; Manuel: „Postprozessoren müssen fehlerfrei sein!!“):
  je Steuerungsfamilie ein Prüfer (höchstens zwei zugleich) mit Handbuch und eigenem Nachrechner, dann Bauer
  (Zweig pp-fehlerfrei), Zweifler, Nacharbeit. Regeln/Nachrechner/Programme: pp_fehlerfrei/<familie>/.
Offen danach: geschlossene Tasche in Fräserbreite (Kontur voll auf Fertigmaß vor dem Messen); Kehlnut auf der Seite
räumt 20 mm in einer Lage (hängt an nut-wege); 3+2-Kontur am Schwenkteil.
- **Später, 5-Achs** (Manuel, 2026-11-28): Eine Schräge mit Rundung am Fuß (Pratze, 47,5°) so anstellen,
  dass ein Fräser mit Radius Schräge und Rundung in einem Zug macht – nicht den Fasenfräser anstellen.
- **Danach zu bauen – Kehlnut** (P-2026-11-28-03): von oben mit einer Kugel kleiner als der Rinnenradius in
  Stufen vorfräsen und längs abzeilen; Knopf, wenn die Kugel fehlt. Nachtrag Manuel, 2026-11-28: Mit einem
  Radienfräser im Rinnenradius auch „vorfräsen mit etwas anderem, dann einmal durchfahren“ – ohne Vorfräsen
  nur, wenn seine Werte eine Vollnut erlauben.

**In Arbeit seit 2026-11-27 (zwei Workflows, Skripte in ~/freecad_cam/wip/strategien/<thema>/):**
- Schräge Bohrung an der 5-Achs-Maschine: **erledigt in 0.397.1** (Ebene längs der Bohrungsachse).
  Schlicht-Einsatz für Nutenfräser: 0.397.2. Offen: Befehle für den Werkzeugantrieb anderer Steuerungen.
- Alltagsteile durchgespielt: **19 Korrekturen in 0.398.0** (P-2026-11-28-01); Teile, Bilder und das
  Szenario-Werkzeug lokal unter ~/freecad_cam/wip/strategien/av_teile/ (vertraulich, nie ins Repo). Offen:
  Fenster steht 4 s am Freiformteil (entgrat3d), hochkant liegendes STEP-Teil, Restmaterial „kein Rest“
  bei 7 mm Rest, fünf Fragen in OFFENE_FRAGEN.
- `schraege-bohrung` – **erledigt in 0.396.0** (P-2026-11-27-10): drei Schritte unter „Löcher“; offen: Scheibe im
  Sackloch (Frage 4), Schlicht-Einsatz für Nutenfräser, Manuels Teil an der 5-Achs-Maschine durchspielen.
- `traori` – **erledigt in 0.394.0** (P-2026-11-27-08); Frage 1 in OFFENE_FRAGEN (hat die 840D TRAORI?).
- Hobeln an der Drehmaschine (C4 + C1): **erledigt in 0.395.0** (P-2026-11-27-09); Fragen 2 und 3.

**Stand beim Anhalten am 2026-11-21 (Manuel: „zum ende kommen und den update post … und dann ruhen“):**
GitHub main = 0.389.0; Wochen-Update gepostet (Discussion 7, Archiv im Zweig `forum`,
post_211126_13_wochenupdate). Zwei Arbeiten liegen UNFERTIG und ungepusht auf eigenen Zweigen:
- `rundgewinde`: **erledigt in 0.391.0** (P-2026-11-27-03). Die Wartezeiten an Manuels 2-Mio.-Teil (48 s / 26 s)
  sind seit 0.392.0 weg (P-2026-11-27-05); „Noch einmal“ bei gescheitertem Nebenrechner und die
  am Job gemerkte Vermessung seit 0.393.0 (P-2026-11-27-06).
- `bodenrunde-von-selbst`: **erledigt in 0.390.0** (P-2026-11-27-02).
Danach: Hobeln an der Drehmaschine (C4 + C1), Rohr ungeschwenkt unter TRAORI/M128.

**Auftrag vom 2026-11-21 – Rundgewinde außen fräsen (wörtlich im Verlauf P-2026-11-21-06), in Arbeit (Zweig
`rundgewinde`, Workflow):** Manuels Probeteil `~/freecad_cam/testteile/rundgewinde_ausen.FCStd` (nur lesen):
Ø 110 × 100, Wendelnut Steigung 5, 4 breit, 3 tief, Grund R 2, Oberkanten R 0,5. An der CLX mit C: (1) die
Rundung mit der Kugel in Tiefenstufen, (2) die Kantenrundungen mit Radienfräser ODER Kugel in
Einzelschritten (Kammhöhe einstellbar), (3) hinten Überlauf 3 mm (einstellbar) in die Stange zum Abstechen,
vorn Anlauf in der Luft. Steigung muss genau erkannt werden (heute 4,970 statt 5,000).

**Runde auf dem Teilboden (0.389.0):** gebaut, gegengeprüft; der Haken bleibt aus (Manuel, 21.11.,
P-2026-11-21-08).

**Zu bauen – Rohr ungeschwenkt einrichten unter TRAORI / M128 (P-2026-11-21-08):** Manuels Ablauf: Rohr
steht im (nicht genau ausgerichteten) Futter auf dem waagerechten Rundtisch, Mitte über 4 Punkte und Z oben
angetastet, dann A 90° schwenken und mit C um das Rohr. Das geht nur, wenn die Steuerung Schwenken und
Drehen aus ihrer Kinematik mitrechnet – die Sätze also unter TRAORI (Siemens) bzw. M128/TCPM (Heidenhain)
schreiben statt CYCLE800 + C als Achse (0.388.0). Danach den Haken vorbelegt an.

**Dichtnut hobeln:** für Fräsmaschinen fertig. Offen: an der Drehmaschine mit C4 + C1 (außermittige Nut).

**Auftrag vom 2026-11-15 (Manuels Antworten auf die Fragen 1 bis 5, wörtlich im Verlauf P-2026-11-15-21):**
- **Beide Nullpunkte gebaut in 0.388.0 (P-2026-11-21-04):** 4. Achse zählt Z vom Mantel oben; Rohr im
  Futter ungeschwenkt als Haken „Rohr ungeschwenkt einrichten“ (aus, bis Frage 1 in OFFENE_FRAGEN
  beantwortet ist: dreht die Steuerung den Rahmen mit C mit?).
- *Nullpunkt, Tisch/Tisch mit Rohr im Futter:* wie Manuel einrichtet – Rohr senkrecht (durch das Loch zum
  Tisch schauen): **X/Y 0 mittig im Rohr, Z 0 die vom Tisch entfernteste Stelle** (oben an der Stirn),
  ungeschwenkt. Heute schreibt das Addon „Nullpunkt nach dem Schwenken“ (0.376.0) – umbauen auf seinen
  Nullpunkt; den Abstand zur Schwenkachse nimmt dann die Steuerung aus ihrer Kinematik (CYCLE800/TRAORI,
  PLANE/M128) – Achtung, der Zweifler von 0.376.0 fand: ohne TCPM hinge das Programm an der Futterhöhe.
- *Nullpunkt, 4. Achse:* **Y/Z mittig auf der Rohrachse, Z 0 am höchsten Punkt (Mantel oben), X 0 an einer
  Stirn** – heute „auf der Achse der Stange, an der Stirn“: Z um den Radius verschieben, Einrichtblatt.
- *Hobelklingen:* „such welche raus die es gibt ... nehm sie mit in die liste auf“ – **recherchiert
  (2026-11-15):** 121 Klingen mit Quelle je Wert in `~/freecad_cam/wip/strategien/hobelklingen/klingen.json`
  (Horn Speed-Forming P105 – das einzige echte Hobeln mit orientierter Spindel, b 1,5/2/2,5, tmax 12–22; Horn
  S117 und N105/N110; WNT/Ceratizit SlotCut; Hoffmann GARANT 2–6 mm, t bis 4; Iscar SCB/XNUWB). **Einen
  seitlichen Freiwinkel nennt keine Quelle** (vermutlich nur in den CAD-Dateien im Horn-eShop, nach
  Anmeldung). Noch NICHT in der Werkzeugliste: Die Länge der Klinge hinter der Schneide (davon hängt der
  kleinste fahrbare Radius ab) steht nirgends als dieses Maß – nur Plattenmaße; geraten wäre gefährlich.
  **Beantwortet 2026-11-21 (P-2026-11-21-01):** Manuels Klinge ist etwa Horn Supermini 105
  LA105.1030.22 (Schneide 3 breit, 7 mm hinter der Schneide, eine Seite rund, DMIN 10 → Radius 5; auf
  die Fahrtrichtung achten). **Gebaut in 0.386.0 (P-2026-11-21-02):** Maß „Runde Seite: Radius“ +
  „Ausführung“ am Stoßwerkzeug, Fahrtrichtung daraus, Klinge darf so breit sein wie die Nut. Horn P105 und
  LA105 stehen seit 0.387.0 in der Herstellerliste. Offen: Ausführung (welche Seite rund ist) und
  Freiwinkel der geraden Seite trägt Manuel an seiner Klinge ein.
  GARANT-Richtwerte (Prospekt 2018): Stahl < 750 vf 8000, ap 0,11; INOX 5000, 0,05–0,06; Alu 8000,
  0,20 je Hub – das Addon bleibt bei Manuels 0,08 (× Faktor der Werkstoffklasse).
- *Frage 3 (Bohrung in zwei Schnitten):* **(b)** – Leerfahrt, Messstopp und zweiter Schnitt direkt hinter
  „Bohrung fräsen“, vor Senken und Gewinde. **Erledigt in 0.385.1** (gangfolge.direkt_dahinter).
- *Frage 4:* **Restschlichten von selbst anhaken**, wenn an der Unterkante Rest bleibt und eine passende
  kleinere Kugel da ist – **erledigt in 0.385.0** (je Assistent einmal; abgewählt bleibt abgewählt; eine
  Kugel, die erst angelegt werden müsste, bleibt beim Knopf).
- *Frage 5 (Hobeln ohne Halt):* „bau das doch so das es immer funktioniert nicht speziell auf meine
  maschinen“ – für Fräsmaschinen, die nicht drehen; an seiner Drehmaschine wäre es Stechdrehen, aber auch
  dort muss eine außermittige eckige Nut gehobelt werden können: **C4 (Hauptspindel, das Teil) und C1
  (Werkzeugspindel, die Klinge) zusammen rechnen.**

**Auftrag vom 2026-11-14 (Manuels Antworten auf die Fragen 1 bis 4, wörtlich im Verlauf
P-2026-11-14-06) – in dieser Reihenfolge:**
1. *3D-Schlichten nie unter den Teilboden* (B-033): **erledigt in 0.372.1**; seit 0.382.0 zeigt das Fenster
   den Rest an der Unterkante (Zahl, rot im Teil) mit Knopf „Restschlichten mit T… anhaken“ bzw. „Kugel Ø …
   anlegen“. **Gebaut, aber NICHT gepusht:** „Zum Schluss eine Runde auf dem Teilboden“ als Haken (aus) –
   Zweig `bodenrunde-neu` (Commits 2d298953, 54667d40 auf 0.384.2), Bild
   `docs/bilder/vorschlaege/unterkante_bodenrunde.png` dort (Kuppel R 40 Ø 6: Rest höchstens 0,82 → 0,53 mm,
   +0,34 min). Prüfdateien grün; der Zweifler wurde am 15.11. angehalten (Wochenende abgeschlossen,
   Nutzungsguthaben) – vor dem Push nachholen, dann Frage an Manuel: Haken vorbelegt an?
2. *„Weiter bearbeiten“ mit Messen dazwischen und Leerfahrten:* **erledigt in 0.373.0** (Wände und Böden
   über „Schlichten danach“, 3D-Schlichten über sein Aufmaß). **0.380.0: auch „Bohrung fräsen“** („Weiter
   bearbeiten“ → „Löcher“: 29,7 → Leerfahrt → Messstopp Ø → 30 → Leerfahrt; der zweite Schnitt und die
   Leerfahrten nur über den Schlichtzug). Die Nut ist ohne Oberfläche gebaut (Schlichtrest, Leerfahrt
   über den Schlichtzug); **0.381.0: auch die Nut** („Weiter bearbeiten“ → „Schlichten“, gemessen an der
   Breite quer zur Nut). Frage 3.
3. *Dichtnut hobeln* (Manuels Wunsch; Bauplan Spezifikation Strategien 13.10): **Schritte 1–5 gebaut
   (0.376.0)** – Erkennen jeder umlaufenden Nut, Hobelbahn mit Spindelwinkel je Satz, Werkzeugart
   Stoßwerkzeug mit Einsatz „Hobeln“, Operation, Programm für alle Steuerungen (Siemens SPOS, Heidenhain
   Zyklus 13, LinuxCNC/Haas M19 R, Fanuc/Mach4 M19 S; Mazak zum Eintragen; GRBL/woodWOP können es nicht).
   **0.377.0: im Assistenten, aus dem Vollen; 0.378.0: Freiwinkel und kürzere Sätze in Bögen; 0.383.0:
   Spindel als Rundachse ohne Halt je Satz (Siemens, Fanuc).** Offen: Fragen 2 und 5 (Freiwinkel seiner
   Klingen; Achsname/M70 an seiner 840D, Heidenhain 291), TANG und Fanuc G41.1 (nicht belegt).
5. *4-Achs an 5-Achs-Fräsen richtig spannen* (Manuel, 2026-11-15): Tisch/Tisch – **gebaut in 0.376.0**
   („C, A −90° – Rohr im Futter auf dem Rundtisch“), B-037 behoben; Kopf/Tisch geht schon. **Offen:** die
   4. Achse auf einer 3-Achs-Fräse – **gebaut in 0.379.0** (Beispielmaschine „3-Achs-Fräse mit 4. Achse“,
   Teilapparat A längs X mit Dreibackenfutter, Reitstock als Haken); B-038 behoben in 0.379.2.
4. *Kein Dreh-CAM:* Rundes dreht Manuel auf der CLX selbst; die runden Testteile bleiben Frästests.
   „Ringnut fräsen“ bleibt als Option, wie gebaut.

**Stand 2026-10-30 (0.313.0) – offen, in dieser Reihenfolge:**
- *Geprüft (2026-10-30):* Wochen-Build weekly-2026.10.28 (27.1 dev, Git 20261027) geladen, voller
  Lauf darin: 134/134 Prüfungen; Szenarien grün bis auf szenario_flanke_halter (die Erwartung von
  vor „Schaft frei“: jetzt 41 statt 42 mm nötig – angepasst, T5 mit 32 mm Überstand fest) und
  einen einzelnen Abbruch in FreeCADs `Control.closeDialog()` unter Volllast
  (szenario_raeumen_materialstand; einzeln zweimal und viermal gleichzeitig grün – nicht
  nachstellbar).
- *Gemessen (2026-10-30), „Kollision prüfen“ am 5-Achs-Teil „tief“* (Kopie, Flanke fertig, nach
  „So einrichten“): 167 s auf 24 Kernen, die Kerne voll (im Mittel 21,8; das Fenster frei). Ohne
  Oberfläche gleich (162 s) – es liegt an den Werkzeugen nach „So einrichten“ (mit der alten
  Werkzeugverwaltung 52 s). Je Stück (51 Stationen) im 3D-Schlichten bis 36 s: 636 von 637
  genauen Abständen (OpenCascade, 19 ms) sind **der Halter von T3 gegen das Teil**, der wahre
  Abstand rund 1,9–2 mm, die Netzschranke (grob, 0,3 mm) nur 0,7 mm – unter dem Warnabstand
  1 mm, also genau gerechnet. Die Schranke von Station zu Station verbraucht sich, weil B simultan
  dreht (Hebel weit weg von der Drehmitte). Versucht und verworfen: das feine Netz vor
  OpenCascade allein, die Kegelscheiben allein (im Ausschnitt je teurer). **Erledigt in 0.314.1:**
  der nächste Punkt liegt an der Kante der Futterspitze (z −80, r 12); als eine Kapsel mit dem
  größten Radius war der Kegel dort 3,8 mm zu dick (Schranke −2,4). Stufen zu 0,25 mm plus das
  feine Netz vor OpenCascade: grob 0,9, fein 1,2 mm – die ganze Prüfung 167 → 110 s (gemessen ohne
  Oberfläche, alle Kerne, zweimal; dieselben sechs Befunde). Messdateien `probe_kapseln.py`,
  `probe_ganz.py` in `~/freecad_cam/wip/pruefhelfer/`.
- *Korrektur (0.311.3):* Voller Lauf danach grün (134/134 Prüfungen, 144/144 Szenarien). Eine
  Operation ohne Arbeit (nur Eilgänge) bekommt im Programm keinen Werkzeugwechsel mehr, sondern
  einen Hinweis; 0.311.2: der Achsfilter nur an der Drehmaschine
  ohne Y; 0.311.1: Klartext startet ein angetriebenes Werkzeug.
- *Neu (0.312.0):* Siemens an der Drehmaschine: „Stirnseite mit TRANSMIT“ (Haken, vorbelegt aus) –
  die Steuerung rechnet C, X/Y wie im Job, X im Radius (DIAMOF), Bögen bleiben Bögen; am Prüfteil
  113 statt 865 Zeilen. TRACYL nicht (ein Radius; die Mantelbahnen wechseln ihn). 0.312.1: der
  Haken nur bei Siemens (Fanuc G12.1/Haas G112: X im Radius oder Durchmesser je Parameter).
  0.312.2: Bohren mit TRANSMIT ohne verdoppeltes X, ohne Y-Achse bleibt „Y0“ stehen.
- *Korrektur (0.312.3):* woodWOP (Homag/Weeke) – Bögen in Stücken bis 90°: Mit dem aufgerundeten
  R lief ein Vollkreis Ø 100 bis 0,32 mm neben der Bahn (woodWOP rechnet die Mitte aus R). Die
  Gegenprobe liest jetzt auch MPR zurück. Voller Lauf nach 0.312.1 grün (134/134, 144/144).
  Die Gegenprobe prüft auch Pol und Drehsinn im Klartext und die Drehmaschine (X im Durchmesser,
  C4 modulo, jeder Haken); 0.312.4: ohne G93 sagt der Rundum-Kommentar „Vorschub mm/min“.
- *Korrektur (0.312.5):* Beim „Anlegen“ am 5-Achs-Teil „tief“ stand das Fenster bis 3,6 s (die
  Abstände zum Netz im Hauptprozess, ohne Atmen) – jetzt in Teilen zu 2000 Punkten, dazwischen
  zeichnet es sich neu: längste Pause 2,1 s. Der Weg „So einrichten“ → Ecken-Kugel → „T1 auf
  54 mm ausspannen“ → „Anlegen“ geht dort durch (Räumen, Flanke, 3D-Schlichten, Restschlichten).
- *Korrektur (0.312.6):* Das Fenster atmet auch beim Wegkippen (Anlegen: 47 Pausen bis 1 s → keine
  über 0,3 s) und im Prüffenster beim schrägen Abtrag (1,7 s unter Last). Die Pausenmessung der
  Szenarien schreibt je Pause den ganzen Weg durchs Addon („Weg: …“ in pausen.txt).
- *Korrektur (0.312.7):* „Anlegen“ nimmt die Bahn der Flanke aus der Vorschau (Nebenrechner),
  statt sie im Hauptprozess neu zu rechnen – am Teil „tief“ stand das Fenster dabei 2,1 s. Die
  Vorschau der Flanke fährt dafür so hoch wie die Operation (SafeHeightOffset des Jobs). Voller Lauf
  danach grün (134/134 Prüfungen, 144/144 Szenarien).
- *Korrektur (0.369.1):* **Kleine Taschen werden geräumt statt abgelehnt (B-035):** Eine Tasche, kaum größer
  als der Fräser, hieß bisher „der Fräser passt nicht hinein“ – mit dem Ø 6 (braucht mit Aufmaß 6,6 mm) alles
  unter 9,5 mm Seitenlänge, weil im 0,5-mm-Raster kein erlaubter Knoten blieb. Jetzt fährt dort der genaue
  Ring aus der Kontur (nachgerechnet wie in 0.369.0) mit der Rampe rundum: Taschen 6,7 … 9,0 mm in 0,25 …
  0,40 min, kein Rest, kein Einschnitt, kein senkrechtes Eintauchen; 6,5 mm passt weiter nicht.
  **Manuel prüft:** eine Tasche 8 × 8 mit dem Ø 6 räumen – es kommt eine Bahn statt der roten Meldung.
- *Neu (0.369.0):* **Räumen: der Ring an der Wand einer Tasche ist auch in der spitzen Ecke genau** –
  am Testteil, dreieckige Tasche (Räumen T3): 0,30 mm vor der Wand statt 0,72 … 1,19 (Aufmaß 0,3); das
  Material in den Ecken (171 mm³) nimmt jetzt der Schruppgang mit gebremstem Vorschub statt der Gang
  danach, 0,25 statt 0,19 min. Gebaut von Unteragenten in zwei Runden mit Gegenprüfung (40 Gegenfälle:
  Sims, Brett, Stift, Insel, Nuten, Zähne), die letzte Lücke selbst geschlossen: Der genaue Ring gilt nur,
  wenn er überall nachgerechnet hält UND nur an Ecken der Tasche vom Rasterring abweicht – nie in einer Nut
  oder einem Spalt (dort schnitte er in voller Breite; alle Nut-Gegenfälle rechnen wie 0.368.0).
  Abschaltbar `raeumen_bahn.GENAU_ECKE`. Bekannt: In spitzen Ecken steigt die Zeit um 5 … 25 %, weil die
  Ecke jetzt ausgeräumt wird; die Treppen des Rings davor bleiben. Spezifikation Strategien 13.6.
  **Manuel prüft:** Testteil → „Räumen T3“ neu rechnen: der letzte Ring liegt in den drei Ecken der Tasche
  an der Wand an.
  Testteil durch den ganzen Weg: 13,82 min (vorher 13,76; „Räumen T3“ im Job 0,44 statt 0,37 min), nichts im
  Teil. Voller Lauf aller 188 Oberflächen-Szenarien auf 0.368.1: alle grün (13.11. abends).
- *Tempo (0.384.0):* **Alles vom Wochenende auf Auslastung geprüft** (Manuel, 15.11.: „ich hätte gerne das
  du ALLES was dieses wochende gebaut wurde darauf kontrollieerst ob es wirklich alle resourcen maximal
  auslastet !“). Drei Prüfer haben gemessen, ein Bauer verteilt, ein Zweifler nachgemessen; Bahnen und
  Programme Satz für Satz gleich (Fingerabdrücke, .nc byte-gleich). Gewinne: Klick auf die Randkante einer
  Kurvennut 8,6 → 0,3 s im Fenster (Bohrungssuche über 200 Wandstreifen, Sichtprüfung rechnete die Fläche
  des Teils je Aufruf); 3D-Schlichten „Fläche entlang“ am Testteil Anlegen 8,7 → 1,2 s (1,6 → 15 Kerne),
  Vorschau 14,2 → 1,7 s, alle Richtungen gleichzeitig; Unterkante-Empfehlung 3,4 → 0,4 s; Hobel-Vorschau im
  Nebenrechner, je Nut ein Auftrag (Fensterpause 3,1 s weg), Anlegen 2 × 2,45 s → 0,4 s; Zeit großer
  Operationen im FertigFenster im Nebenrechner; Katalog in Häppchen (Pause 0,74 s weg); 16 Szenarien warteten
  ins Leere (szenario_hobeln 351 → 45 s). Offen: das Anlegen eines Räumens misst die Last seiner Varianten
  nacheinander im Fenster (3,5–4,6 s auf einem Kern) – **behoben in 0.384.1**: die Last aller Varianten auf den
  Nebenrechnern, gebremst ohne neues Abfahren; Testteil planen 7,3 → 1,7 s, Platte 200 × 200 19,3 → 3,7 s,
  Fenster allein auf einem Kern im Szenario 6,0 → 2,5 s; Bahnen Satz für Satz gleich. **0.384.2:** auch der
  Adaptiv-Kern und feiner() auf den Nebenrechnern (Merker hin und zurück, Konturen binär statt als
  BREP-Text, damit der Arbeiter Bit für Bit dasselbe rechnet) – Rechenzeit im Hauptprozess am Testteil
  4,3 → 0,7 s, Platte 6,7 → 1,6 s; 13 von 15 Fällen bitgleich, 2 auf 1 µm, Programme byte-gleich.
- *Korrektur (0.383.1):* **Die Werkzeugverwaltung ging seit 0.376.0 nicht mehr auf** – die Tooltips der
  neuen Maße des Stoßwerkzeugs (Klingenlänge, Spindelwinkel, Freiwinkel) fehlten, der Dialog brach beim
  Aufbau ab. Gefunden im vollen Szenario-Lauf (17 rote Szenarien), behoben; die Tooltip-Tabelle fällt jetzt
  nie mehr mit KeyError aus. Lehre: nach einer neuen Werkzeugart das Szenario der Werkzeugverwaltung laufen
  lassen.
- *Neu (0.383.0):* **Dichtnut hobeln ohne Halt je Satz** (Manuel, 14.11.: „die vorschläge … mit den
  funktionen … als option beim generieren des programs“): In „Programm schreiben“ die Gruppe „Dichtnut
  hobeln“ mit dem Haken „Spindel als Rundachse mitführen“ (Vorgabe aus). Siemens: M70, je Satz C=DC(w), M5
  (Programmierhandbuch, MAPAL-Beispiel); Fanuc: Cs-Achse C fortlaufend, Ein/Aus vom Hersteller (Felder
  leer), F so umgerechnet, dass X/Y/Z im Hub fahren, Hinweis zu Roll-over (RAAx/RABx = 0); LinuxCNC, Haas,
  Mach, Mazak zum Selbsteintragen; Heidenhain, GRBL, woodWOP: geht nicht (Grund steht da). Nicht gebaut,
  weil nicht belegt: TANG, Fanuc G41.1, Heidenhain 291 (Frage 5). Ohne Haken jede Zeile wie vorher (11
  Steuerungen verglichen). Nebenbei: In „Programm schreiben“ rollte bei Heidenhain die Einstellungsspalte
  zur Seite (zu langer Titel) – behoben.
- *Neu (0.382.0):* **Rest an der Unterkante sichtbar, mit Knopf** – die Übersicht und der Block
  3D-Schlichten sagen, wie hoch der Rest am Teilboden bleibt, rot umrandet im Teil; der Knopf hakt das
  Restschlichten mit einer kleineren Kugel an (bzw. legt eine an: Schaft Ø 6, Hals, nur wenn Hals, Schaft
  und Halter an der Unterkante frei bleiben – Zweifler-Fund: die erste Fassung kopierte die Kugel mit dem
  dicken Schaft, der bei steilem Fuß 0,78 mm ins Teil gefahren wäre). Restschlichten sieht den Teilboden
  jetzt auch (sagte vorher am Fuß einer Kuppel „Kein Rest“). Dazu: Mit „Messstopp davor“ nur ein Messhalt
  vor dem Schlichten der Nut (vorher zwei); „In zwei gleichen Schnitten“ geht mit einem Klick aus.
- *Neu (0.381.0):* **Messmerkmal „Nut“ – die Nut in zwei gleichen Schnitten mit Messen dazwischen.** Die
  Breite quer zur Mittellinie (gerade Nut in der Mitte, Bogennut in der Bogenmitte, Ringnut radial), mit
  Messzyklus je Steuerung: Siemens CYCLE977 (S_MVAR 3, S_MA), Heidenhain 425 MESSEN BREITE INNEN (iTNC 530
  mit Q330 am Ende, TNC 640 mit Q320/Q301 – nach den Handbüchern), Renishaw G65 P9812 an Fanuc/Haas; schräg
  oder unter 8 mm breit: Halt mit Sollmaß. Zweifler: 6 Funde, u. a. falsche 425-Syntax an der iTNC 530 und
  eine einzelne Wand einer Ringnut wurde als Bohrung in der Inselmitte gemessen – behoben. Ein Messstopp
  nach einer Nut misst jetzt mit dem Taster (bis 0.380 hielt er ohne Sollmaß).
- *Neu (0.380.0):* **Bohrung fräsen in zwei gleichen Schnitten mit Messen dazwischen** (Manuel, 2026-11-14,
  Frage 1: „… erstes vorschlichten ... und danach nochmal … dann messsen ... dann vertigschlichten …“):
  „Bohrung fräsen“ hat den Schlichtrest; die Kopie fährt nur den Schlichtzug (nicht noch einmal Helix und
  Ringe durch Luft – Leerfahrt 85 statt 3198 mm). Zweifler: drei Fehler im Dialog (Messstopp verschwand
  ohne Schlichtzug; „Messstopp davor“ maß nach den Löchern die Bohrung statt der Tasche; Soll Ø 29,4 statt
  30 ohne Schlichtzug); Nacharbeit fand dazu: Leerfahrt einer offenen Nut fuhr im Eilgang ins Rohteil
  dahinter – alles behoben.
- *Sicherheit (0.379.3):* **Eilgänge aller 4-Achs-Bahnen mit Abstand** (nach B-038 gemessen, nicht
  gemeldet): Mit Reitstock lag die sichere Höhe unter dem Schutz der Pinole – Rundum schruppen, schlichten,
  entgraten und die Anfahrt der Querbohrung fuhren im Eilgang bis 2,45 mm hinein (dünne Stange Ø 30: 5,5);
  Entgraten tauchte bis 1,37 statt 2 mm an die Rundung; Rundum schruppen mit Querachse/Sektoren-Y fuhr vor
  der Stange 1,13 mm am stehenden Planaufmaß hinab (Zweifler). Jetzt: sichere Höhe über allem (auch dem
  Schutz), eine gemeinsame Eilgangsprüfung für alle 4-Achs-Bahnen (`vierachs_bahn`), vor der Stange mit
  Sicherheitsabstand. Zeiten praktisch gleich; Prüfung `tests/test_vierachs_eilgang.py`.
- *Neu (0.379.0):* **4. Achse auf der 3-Achs-Fräse** (Manuel, 2026-11-15: Futter horizontal längs X,
  Z von oben, „vll sogar mit einem reitstock stützen“). Neue Beispielmaschine „3-Achs-Fräse mit 4. Achse“
  (unter „Neue Maschine …“): Teilapparat A längs X, Achse 125 über dem Tisch, Dreibackenfutter Ø 160,
  gegenüber ein Reitstock (Pinole Ø 35, Spitze 60°), der sich an die Stirn der Stange schiebt. Im
  4-Achs-Assistenten der Haken „Mit Reitstock“ (an ab 3 × Ø Ausspannlänge): die Stange vorn mit Zapfen
  und Zentrierbohrung DIN 332 A 4 × 8,5 (im Einrichtblatt), die Bahnen halten Abstand zu Spitze und
  Pinole; „Auf der Maschine prüfen“ hat die Zeile „Reitstock“ (rot mit „Ohne Reitstock“, wenn er nicht
  an die Stange reicht). Nach dem Werkzeugwechsel fährt eine 4-Achs-Operation erst oben über den ersten
  Punkt, dann hinab (Zweifler-Fund: vorher Z zuerst an beliebiger Stelle – über Teilapparat und
  Reitstock). Kurvennut-Rohr: Spitze 0,000 mm neben der Bahn, nichts berührt sich.
- *Neu (0.377.0):* **Dichtnut hobeln im Assistenten – aus dem Vollen, ohne Fräser** (Manuel, 2026-11-14:
  „das ja Sinn der Sache das man es nicht fräst“). Grund oder Wand der Nut anklicken: Fehlt ein
  Stoßwerkzeug, legt ein Knopf eins an (am Deckel 3,5 × 0,8, Stechtiefe 5) und hakt „Dichtnut hobeln“ an;
  Räumen, Kontur und Nut lassen die Nut dann ganz weg. Einfahrt senkrecht bis 0,3 über der Oberkante, dann
  stetiges Gefälle durch die Nut (Zustellung vom Werkzeug, Richtwert 0,08 × Faktor der Werkstoffklasse),
  ebener Umlauf, Leerumläufe; ist die Klinge schmaler als die Nut, Spur für Spur je von oben bis unten.
  Die Klinge wird als Rechteck in jeder Stellung gegen die Wände geprüft, auch mit dem Schwenk der
  Steuerungen, die den Winkel vor dem Satz stellen (Zweifler-Fund: dort 0,03–0,18 mm in der Wand – behoben).
  Deckel: 49 Umläufe je Spur, 2 Spuren, 4,4 min. Haken „Vorher fräsen, Rest hobeln“ (aus) für den alten Weg.
  Dazu 0.378.0 (Manuel zu Frage 2: „C und D … Ne nach Fräsen nicht“): seitlicher Freiwinkel am
  Stoßwerkzeug (die Klinge hinten schmaler) und kürzere Sätze in Bögen (halber Schritt ≤ 0,25°, ≥ 0,1 mm) –
  mit 2° wird die Nut am Deckel je Seite im Mittel 0,006 mm schmaler statt 0,025. Frage 2 neu: der übliche
  Freiwinkel seiner Klingen.
- *Neu (0.376.0):* **4-Achs an der Tisch/Tisch: das Rohr im Dreibackenfutter auf dem Rundtisch** (Manuel,
  2026-11-15). Im 4-Achs-Assistenten steht an der Tisch/Tisch als erste Rundachse „C, A −90° – Rohr im Futter
  auf dem Rundtisch, Werkzeug von oben“: Das Rohr steht mittig im Futter (Körper in Bild und Kollision), die
  Stange um Spannlänge und Lücke länger; das Programm fährt über C, schwenkt A, fräst mit C, schwenkt am Ende
  zurück auf A0. **Nullpunkt nach dem Schwenken** (A −90, C 0: Mitte Rohr, Stirn) – so hängt das Programm
  nicht an der Futterhöhe (der Zweifler fand: mit G54 bei A0 hätten 5 mm Abweichung einen Eilgang 2 mm ins
  Rohteil bedeutet); Programmkopf und Einrichtblatt sagen es; im Mischjob bekommt die Lage G55. B-037
  behoben. Kurvennut-Rohr: Achsen in den Grenzen, nichts berührt sich, nirgends ins Teil. Dazu **Dichtnut
  hobeln, Schritte 1–5** (ohne Assistent, siehe Nächster Schritt 3), 14 Hoffmann-Gewindebohrer-Reihen.
- *Neu (0.375.0):* **Kurvennut: vorarbeiten mit Aufmaß und Leerdurchfahrten** (Manuel, 2026-11-15:
  „vorarbeiten auf 0.3 (einstellbar wenn der fräser ausreichend platz lässt) und leer durchfahrten je
  arbeitsgang“). Das Aufmaß von „Plan indexiert“ gilt jetzt auch an den Wänden der Kurvennut (Ø 8 mit 0,3:
  die Kontur 0,28–0,30 mm vor der Wand); lässt der Fräser keinen Platz dafür (Ø 12 in der Nut 12), sagt
  es der Block mit dem größten Ø, der ginge. Neues Feld **„Leerdurchfahrten“**: so oft fährt der letzte
  Umlauf noch einmal ohne Zustellung (Ø 12: die mittige Fahrt). Für den zweiten Gang auf 0 legt man die
  Operation noch einmal mit Aufmaß 0 an. Das Feld wirkt bisher nur bei der Kurvennut, nicht bei der
  rechteckigen Nut auf dem Mantel und nicht bei ebenen Flächen.
  **An 5-Achs-Maschinen nachgesehen** (Beispielmaschinen, Ø 8): *Kopf/Tisch* (B schwenkt den Kopf, C dreht
  das Rohr) geht – Achsen in den Grenzen, nichts berührt sich, nirgends ins Teil. *Kopf/Kopf* hat keine
  Rundachse im Tisch: kein 4-Achs. *Tisch/Tisch* mit A: das Programm entsteht, aber „Auf der Maschine
  prüfen“ meldet Anstöße (B-037).
- *Neu (0.374.0):* **Kurvennut im Mantel – eine Nut mit beliebigem Verlauf auf Rohr oder Welle, 4-Achs
  auf der Drehmaschine mit C** (Manuel, 2026-11-15, nach einem Bild aus dem Discord: ein Rohr mit einer
  gewundenen, durchgehenden Nut – „mit einer fräser … wenn die nur 12 ist .. ein 12 fräser mittig fertrig
  .. udn wenn man nen 8 fräser nimmt muss er das ja als kontur fahren können“; zur Auswahl: „die kante
  aussagekräftiger“). Im 4-Achs-Assistenten genügt ein Klick auf die **Randkante** der Nut (oder eine ihrer
  Wände): Alle Wände kommen dazu (am Testteil 201 Streifen), „Plan indexiert“ schlägt sie als Nut auf dem
  Mantel vor. Die Bahn: die Mittellinie aus dem Rand der Nut in der Abwicklung; in voller Breite mit der
  Rampe hinab, vorwärts und rückwärts durch die ganze Nut (die Rundachse dreht); ist der Fräser so breit
  wie die Nut, ist sie damit fertig. Ist er kleiner, danach die Kontur in voller Tiefe an beiden Wänden im
  Gleichlauf – parallel versetzt (längs und mit der Querachse Y), so liegt die Flanke über die ganze Tiefe
  an der Wand. Durchgehende Nuten 0,5 mm unter die Innenwand. Testteil Rohr Ø 60/50 × 120, Nut 12 breit
  über 200°: Ø 12 6 Fahrten, Ø 8 7 Fahrten, je etwa 1,2 min; „Auf der Maschine prüfen“: alle Achsen in den
  Grenzen, nichts berührt sich, am Ende 0,00 mm Rest, nirgends ins Teil. Bild
  `docs/bilder/vorschlaege/kurvennut_bahn.png`, Prüfung `tests/test_vierachs_kurvennut.py`.
  Noch nicht: Nuten mit Grund (nicht durch) und schräg zur Achse stehenden Wänden ausführlich geprüft; ein
  Szenario im Repo (das Erkundungs-Szenario liegt bei Manuel unter `~/freecad_cam/wip/strategien/kurvennut/`).
- *Neu (0.373.0):* **„Weiter bearbeiten“: zwei gleiche Schlichtschnitte mit Messen dazwischen, und
  Leerfahrten** (Manuels Antwort auf Frage 1: „a – aber es muss auch die möglichkeit geben das man
  leerfahrten eingeben kann“). Im Fenster „Womit weiter?“ zwei Haken beim Schlichten: **„In zwei gleichen
  Schnitten (messen dazwischen)“** – angehakt, sobald davor höchstens 1 mm steht; im Feld steht das Ende
  (0), darunter „erst 0,15, dann 0“ – und **„Leerfahrt nach jedem Schnitt“** (aus). „Anlegen“ legt dann
  an: Schnitt mit dem halben Aufmaß → Leerfahrt → Messstopp → derselbe Schnitt auf Maß → Leerfahrt. Der
  zweite Schnitt ist eine Kopie des ersten (gleicher Fräser, gleiche Tiefe, gleicher Vorschub) – beide Male
  dieselbe Abdrängung. Die Leerfahrt ist eine eigene Operation, die die Bahn ihrer Quelle Satz für Satz
  noch einmal fährt und mitrechnet, wenn die Quelle sich ändert. Dafür kann der Schlichtzug der Kontur
  jetzt einen Rest stehen lassen („Rest nach diesem Gang“ bei „Schlichten danach“; gilt auch für den
  Boden). Die Aufmaße sind frei (0,5 → 0,25 → 0 geht ebenso). Am Prüfkörper: erster Schnitt 6,15 mm, zweiter
  6,00 mm vor der Wand, je 21 Sätze. Dazu: fehlen für kleine Bohrungen Bohrer, steht der Knopf „Bohrer Ø …
  anlegen“ jetzt auch unter „Nicht fertig“ in der Übersicht (an Manuels Lagerschild fehlte er dort –
  **diesen Knopf habe ich nicht laufen sehen**). Spezifikation Strategien 13.9.
- *Korrektur (0.372.1):* **3D-Schlichten fährt nie unter den Teilboden** (B-033; Manuel, 2026-11-14: „das
  fertigteil darf NIEMALS irgendwie beschädigt werden … der teilboden darf nicht überfahren werden es
  müssen dann reste bleiben“). Reicht eine Freiformfläche bis an die Unterkante des Teils, rollte die Kugel
  über die Kante – die Spitze neben dem Teil bis 1,4 mm (Kugel Ø 6) und 3,0 mm (Ø 12) unter dem Boden, auf
  770 bis 1250 mm Weg, in jeder Richtung (Kuppel R 40, die am Boden endet). Jetzt endet jede Zeile, wo die
  Spitze den Boden erreicht; an der Unterkante bleibt der Rest stehen. Die Bahn wird dabei kürzer (Zeilen
  13,25 statt 13,80 min). Gilt für 3D-Schlichten und Restschlichten; der Bleistift fährt nur Kehlen im Teil.
- *Neu (0.372.0):* **„Ringnut fräsen“ – Sicherungsring- und O-Ring-Nuten in Bohrungen mit dem
  Scheibenfräser, ohne Umspannen.** Anlass: das Lagerschild von Manuels Pumpe (Nut Ø 65,1 × 2,13 im Lagersitz
  Ø 62). Bisher blieb so eine Nut unbearbeitet – und wer ihre Wand anklickte, bekam „Bohrung fräsen“ bis auf
  Ø 65 angeboten (der Lagersitz darüber wäre aufgefräst worden; behoben). Der Assistent erkennt die Nut
  (auch geteilte Zylinder aus einem STEP, am Grund eines Sacklochs, mit Querbohrung), wählt den größten
  passenden Nutenfräser der Werkzeugliste (nur eingetragene Maße zählen) und hakt den Block im Schritt
  „Schlichten“ an; passt keiner, steht da, womit es ginge, mit Knopf „Scheibenfräser Ø … × … anlegen“ (fehlt
  einem vorhandenen nur ein Maß: „T… öffnen“). Bahn: mittig hinab (im Eilgang nur mit Materialstand und
  1 mm Luft, bis 2 mm über die Nut), tangential an, Kreise im Gleichlauf in radialen Stufen, ein Kreis auf
  Maß, zurück zur Mitte; der Vorschub der Mitte ist am Innenkreis zurückgenommen, damit er an der Schneide
  stimmt. Am Beispielteil `beispiele/ringnut_lagersitz.FCStd`: Lagernut 0,60 min, O-Ring-Nut 0,49 min; an
  Manuels Lagerschild (Kopie, nur gelesen) 1,40 min mit einem Ø 50. Gebaut von einem Bauer, gegengeprüft von
  zwei Zweiflern mit eigener Nachrechnung (16 Funde, drei davon Sicherheit: geschätzte Halslänge, Eilgang
  ohne Blick auf die Bohrungswand, Eilgang bis auf den Boden – alle behoben und je als Prüfung festgehalten),
  nachgeprüft (27 Fälle ohne Berührung); den letzten Rest (ohne Materialstand prüfte niemand, ob die
  Bohrung fertig ist) habe ich selbst geschlossen. `szenario_ringnut` grün, Bilder durchgesehen. Bild und
  Frage 4 in `OFFENE_FRAGEN.md`; Regeln in Spezifikation Strategien 13.8. Noch nicht: Nuten mit Radien im
  Grund, Außennuten, T-Nuten, rückwärts senken. Bild `docs/bilder/vorschlaege/ringnut_fraesen.png`.
- *Korrektur (0.372.0):* **Nach „Anlegen“ steht der Job nicht mehr als „geändert“ da.** Das Fenster in
  Schritten merkt sich am Job die gewählten Flächen – das markierte ihn nach jedem „Anlegen“ (blaues Häkchen
  im Baum; „Neu berechnen“ rechnete ihn noch einmal). Gefunden, weil das neue Szenario danach 5 min auf
  nichts wartete: `szenario_schritte_alles` braucht jetzt 66 statt 665 s.
  Voller Lauf ohne Oberfläche auf 0.372.0 (14.11. früh): 147/148; `test_empfehlung` baute das
  Katalogwerkzeug noch ohne das neue Feld „Breite der Scheibe“ (nur die Prüfdatei) – berichtigt, grün.
  Voller Lauf aller 189 Oberflächen-Szenarien auf demselben Stand: alle grün.
- *Korrektur (0.371.3):* **Im Freien schnell: eine Ecke, die ein Zug davor nur berührt hat, steht noch.**
  Fuhren zwei Züge genau einen Fräserdurchmesser auseinander oder tangierte ein Zug eine Ecke des stehenden
  Materials (Ring bei x = 3 und y = 13 mit Ø 12: die Ecke bei 9; 7 liegt genau 6,000 entfernt), galt sie für
  „im Freien schnell“ als weggefräst – der Zug, der sie wirklich nimmt, schaltete 0,03 mm vor ihrem Ende auf
  den Freivorschub (0,016 mm³; gefunden mit dem Materialprüfer der Simultan-Folge). `freiwege` trägt jetzt
  mit einem um 0,005 mm kleineren Fräser ab. Keine Bahn der Referenzen bewegt sich.
- *Korrektur (0.371.2):* **3D-Schruppen mit Materialstand: die Lage mit voller Tiefe vom Rand des stehenden
  Materials her, wo das schneller ist.** Wurde vorher irgendwo geräumt (eine Tasche neben der Kuppel, ein
  Absatz), rechnete jede Lage wie eine Zwischenlage mit Ringen um das Teil – auch die mit voller Tiefe: an
  den geraden Seiten des Rohteils in breiten Kappen (191 statt 42 mm über 1,25 ae, bis 5,8 ae, fünf
  Rampen). Jetzt rechnet das Addon die Hauptlage auch wie das Räumen mit Materialstand (Ringe vom Rand des
  Materials) und nimmt die schnellere Bahn: Kuppel mit Tasche daneben 4,79 statt 5,80 min, Eingriff 2,0
  statt 5,8 ae, keine Rampe; Kuppel mit Absatz 4,90 statt 5,68 min. Wo schon fast alles weg ist (ringsum
  geräumt), bleibt es beim bisherigen Weg (dort wäre es 2 … 15 % langsamer). Mulde des Testteils unverändert.
  Voller Lauf ohne Oberfläche auf 0.371.2 (14.11. nachts): 146/147 im parallelen Lauf, `test_nebenrechner`
  (Speicher zurückgeben, lastabhängig) einzeln grün. Testteil durch den ganzen Weg: 13,82 min, unverändert.
- *Korrektur (0.371.1):* **3D-Schruppen nach bloßem Planfräsen rechnet wie mit einem niedrigeren Rohteil:**
  Ein überall gleich hoher Materialstand galt als „Materialstand“ – jede Lage rechnete dann wie eine
  Zwischenlage. Kuppel R 25, Rohteil von 25 auf 20 plangefräst: 5,00 statt 5,82 min, Eingriff bis 2,0 statt
  5,8 ae, keine Rampe mehr (vier vorher); Kegel 65° 10,26 statt 10,35 min, Eingriff 1,9 statt 5,6 ae.
  Offen dazu: B-036 (unten in der Fehlerliste, mit Ursache).
- *Neu (0.371.0):* **Zwischenlagen von unten auch nach vorangegangenen Operationen (Materialstand)** – bis
  0.370.0 fiel das 3D-Schruppen auf den alten Weg zurück, sobald davor plangefräst oder geräumt war. Jetzt:
  Kuppel nach Planfräsen 5,8 statt 6,3 min, Kuppel mit ringsum geräumter Platte 2,9 statt 3,4, Kegel 65°
  nach Planfräsen 10,4 statt 12,9 min; überall gleich sicher (25 Gegenfälle des Zweiflers). **Dazu gilt die
  Reihenfolge jetzt wie eine Variante:** Mit Haken rechnet das Addon von unten und von oben (parallel auf
  den Nebenrechnern) und nimmt die schnellere – mit Haken nie langsamer als ohne. Das behebt die drei
  Fälle, in denen von unten schlechter war (dünne Wände bei grober Auflösung, steile Wand 85°, kleine Kuppel
  mit Rohteil darüber im Simultan-Beispiel). Die Mulde des Testteils bleibt bei 1,29 min (dort schützt die
  Ausnahme „Höhlung“). Nicht gebaut: Höhlung/Spalt nur örtlich (Geist 30,9 statt 31,1 min, aber zwei
  senkrechte Fahrten mehr – lohnt nicht). Spezifikation Strategien 4.2 und 13.7.
- *Neu (0.370.0):* **3D-Schruppen: Zwischenlagen von unten mit voller Schneide** (Manuel, 13.11. abends,
  Antwort auf Frage 4: „a“) – neuer Haken beim 3D-Schruppen, angehakt; gespeicherte Jobs bleiben beim alten
  Weg. Jede Zwischenlage fräst nur den schmalen Streifen an der Wand, so tief wie die Hauptlage; eine Lage
  kommt erst, wo die Stufe sonst breiter als 1 mm würde. **Geist: 31,1 statt 48,9 min** (46 statt 69
  Zwischenlagen, 9,3 statt 19,2 m Weg; es bleiben 5,6 statt 5,3 cm³ für die Kugel), Kegel 65° 10,2 statt
  12,8 min, Kuppel 4,9 statt 5,4, flache Kuppel 6,2 statt 8,5 min. Von oben bleibt es im Rest, mit
  Materialstand (die Mulde des Testteils: unverändert 1,29 min), in einer Höhlung und in einem Spalt, der
  sich erst über der Hauptlage öffnet. Gebaut von Unteragenten in zwei Runden mit Gegenprüfung (erste
  Fassung: bei grober Auflösung Eilgang durchs Material – behoben); ohne genaue Grenze (Vorschau, Auflösung
  über 0,5 mm) rechnet das Addon beide Reihenfolgen und nimmt die schnellere. „Haken aus“ ist bitgleich zum
  alten Stand. Bekannt: steile Wand 85° +6 % Zeit bei kleinerem Rest. Bild
  `docs/bilder/vorschlaege/zwischenlagen_von_unten.png`, Spezifikation Strategien 4.2 und 13.7.
  **Manuel prüft:** ein Teil mit Freiformfläche (z. B. den Geist) → 3D-Schruppen: unter „Gleichlauf“ steht
  der Haken „Zwischenlagen von unten mit voller Schneide“; mit Haken deutlich weniger Zeit, die Ringe der
  Zwischenlagen liegen als schmale Streifen an der Wand.
  Voller Lauf auf 0.370.0 (13.11. spät): 147/147 Prüfdateien grün; 186/188 Szenarien im parallelen Lauf
  grün, `szenario_vierachs_wendel` und `szenario_vierachs_vorschlichten` nur unter Last rot (einzeln grün).
  Im fertigen Programm des Geists (Szenario, mit Schnellvorschub im Freien): 22,6 statt 34,7 min.
- *Korrektur (0.369.1):* **Kleine Taschen werden geräumt statt abgelehnt (B-035):** Eine Tasche, kaum größer
  als der Fräser, hieß bisher „der Fräser passt nicht hinein“ – mit dem Ø 6 (braucht mit Aufmaß 6,6 mm) alles
  unter 9,5 mm Seitenlänge, weil im 0,5-mm-Raster kein erlaubter Knoten blieb. Jetzt fährt dort der genaue
  Ring aus der Kontur (nachgerechnet wie in 0.369.0) mit der Rampe rundum: Taschen 6,7 … 9,0 mm in 0,25 …
  0,40 min, kein Rest, kein Einschnitt, kein senkrechtes Eintauchen; 6,5 mm passt weiter nicht.
  **Manuel prüft:** eine Tasche 8 × 8 mit dem Ø 6 räumen – es kommt eine Bahn statt der roten Meldung.
- *Neu (0.369.0):* **Räumen: der Ring an der Wand einer Tasche ist auch in der spitzen Ecke genau** –
  am Testteil, dreieckige Tasche (Räumen T3): 0,30 mm vor der Wand statt 0,72 … 1,19 (Aufmaß 0,3); das
  Material in den Ecken (171 mm³) nimmt jetzt der Schruppgang mit gebremstem Vorschub statt der Gang
  danach, 0,25 statt 0,19 min. Gebaut von Unteragenten in zwei Runden mit Gegenprüfung (40 Gegenfälle:
  Sims, Brett, Stift, Insel, Nuten, Zähne), die letzte Lücke selbst geschlossen: Der genaue Ring gilt nur,
  wenn er überall nachgerechnet hält UND nur an Ecken der Tasche vom Rasterring abweicht – nie in einer Nut
  oder einem Spalt (dort schnitte er in voller Breite; alle Nut-Gegenfälle rechnen wie 0.368.0).
  Abschaltbar `raeumen_bahn.GENAU_ECKE`. Bekannt: In spitzen Ecken steigt die Zeit um 5 … 25 %, weil die
  Ecke jetzt ausgeräumt wird; die Treppen des Rings davor bleiben. Spezifikation Strategien 13.6.
  **Manuel prüft:** Testteil → „Räumen T3“ neu rechnen: der letzte Ring liegt in den drei Ecken der Tasche
  an der Wand an.
  Testteil durch den ganzen Weg: 13,82 min (vorher 13,76; „Räumen T3“ im Job 0,44 statt 0,37 min), nichts im
  Teil. Voller Lauf aller 188 Oberflächen-Szenarien auf 0.368.1: alle grün (13.11. abends).
- *In Arbeit (Manuel, 13.11. abends, Antwort auf Frage 4: „a“):* **Zwischenlagen beim 3D-Schruppen von unten
  nach oben mit voller Schneide**, neue Lage erst ab 1 mm Stufenbreite – als Haken beim 3D-Schruppen,
  angehakt. Am Geist kosten die Zwischenlagen heute 31,6 von 48,9 min (19 m Weg für 11 % des Materials);
  Vorversuch 23,7 min, ließ aber noch zu viel stehen. Bild `docs/bilder/vorschlaege/frage4_zwischenlagen.png`,
  Messung Spezifikation Strategien 13.7, Befund und Vorversuch bei Manuel unter
  `~/freecad_cam/wip/strategien/geist_luft/` (BEFUND.md, vorversuch.diff).
- *Korrektur (0.368.1):* **Kein Absturz mehr bei einem dünnen runden Stift in der Tasche:** OpenCascade
  stürzt im Wochen-Build 27.1 (11.11.) beim Versatz kleiner Vollkreise nach innen ab (SIGSEGV, Radius 0,5
  und 1,0, auch wenn das Ergebnis gültig wäre) – Räumen oder Kontur an einer Tasche mit einem Stift Ø 1
  riss FreeCAD mit. Vollkreise rechnet `kontur_bahn._versatz_draehte` jetzt selbst; das Tauchfräsen fragt
  einen runden Boden, in den der Fräser nicht passt, gar nicht erst an. Gefunden von einem Unteragenten
  beim Gegenprüfen, nachgestellt in `test_raeumen.py`.
- *Neu (0.368.0):* **3D-Schruppen: der Ring an der Wand ist rund statt gezackt** (`camaddon/ringgrenze.py`):
  Die Grenze kommt aus der Hüllfläche selbst statt aus den Zellen des Rasters. Mulde des Testteils
  (3D-Schruppen T1): Wandring 0,34 … 0,36 mm vor dem Teil statt 0,64 … 1,19 (Aufmaß 0,3), 78 statt 332
  Ecken ab 15°, 295 statt 447 Sätze, 1,29 statt 1,33 min; Bild
  `docs/bilder/vorschlaege/zacken_mulde_vorher_nachher.png`. Gebaut und gegengeprüft von Unteragenten,
  beim Übernehmen nachgearbeitet: nur im Raster der fertigen Bahn (Vorschau wie bisher), auf einer
  Zwischenlage zählt der Rand an der Wand als Material (zwei Kuppeln: 661 statt 1073 mm³ bleiben stehen),
  die Rampe beginnt am wirklichen Material statt an der vorigen Lage (Restschruppen im Tal 0,45 statt
  0,68 min). **Dazu drei Korrekturen:** (1) Die Schicht Rohteil über dem ganzen Teil (B-029) fährt mit
  breiteren Ringen – Schale + 5 mm 2,7 statt 5,1 min; die Folge Schruppen + Simultanschlichten war seit
  0.366.6 unbemerkt langsamer (80 statt 49 s, weil die schnellste Variante wegen 32 % Luft wegfiel), jetzt
  56,8 s. (2) **Räumen ließ mit ae über dem halben Radius einen Zapfen in der Mitte stehen** (Ø 12, ae 4,5,
  Quadrat 40 × 40: 6 mm hoch) – der kleinste Ring fiel als „winzig“ weg; alter Fehler im Kern, behoben,
  Prüfung in `test_raeumen.py`. (3) `test_restschruppen.py` rechnete die Bahn des Ø 12 mit der Form des
  Ø 6 nach – jetzt jede Bahn mit ihrem Fräser. Spezifikation Strategien 4.2 und 13.6.
  **Manuel prüft:** Testteil → „3D-Schruppen T1“ neu rechnen: In der Mulde runde Ringe statt Treppen.
  Voller Lauf aller 147 Prüfdateien auf 0.368.0 grün (13.11. nachmittags); die Freiform-Referenzen des
  Simultanschlichtens (laufen nur von Hand) nachgezogen: 317,9 statt 321,1 s, Rest 0,014 statt 0,017 mm.
- *Korrektur (0.367.4):* **Kontur: hinter einer Insel kein Eilgang ins Rohteil (B-030, Rest):** „Luft“ gilt
  im Band der Schruppversätze nur noch, wo sie auch gefahren sind (gemessen zur gefahrenen Bahn). Damit
  sind alle Meldungen der Sicherheitsprüfung behoben bis auf B-033 (Frage 3). Voller Lauf aller 188
  Oberflächen-Szenarien auf 0.367.2: 187 grün, `szenario_vierachs_vorschlichten` nur im parallelen Lauf rot
  (allein grün).
- *Korrektur (0.367.3):* **Kontur: Wand mit gestufter Unterkante (B-032):** Steht vor einem Teil einer Wand
  ein Absatz, wird jetzt auch der Teil darüber gefräst (bis auf den Absatz) – bisher fiel er ohne Meldung
  weg.
- *Korrektur (0.367.2):* **Kontur: an geraden Wänden kein Spiel (B-031):** Der Schlichtkreis um eine Insel
  kam 0,06 mm in die gerade Taschenwand daneben – das Spiel für die Sehnen runder Wände galt überall.
  Jetzt 0,000 mm.
- *Korrektur (0.367.1):* **Sicherheitsprüfung Nut und 3D-Schlichten – sechs Funde behoben** (alle alt, seit
  Oktober). Nut: An einer T-Kreuzung fräste die Bahn hinter dem offenen Ende in die Gegenwand der Quernut
  (jetzt gilt das Ende als geschlossen oder es heißt „zu nah für den Fräser“); bei der Bogennut lief ein
  Eilgang als Sehne durch eine höhere Nabe (jetzt längs des Bogens). 3D-Schlichten: Äquidistant und Spirale
  gingen bis 0,16 mm in eine nicht gewählte Wand unter 5 mm Höhe, Zeilen über eine Rippe 0,05 mm; der
  Torusfräser nahm den Zeilenabstand aus der ebenen Stirn (auf einer Kuppel blieben 1,6 mm statt 0,01).
  Offen: B-033 (neben dem Teil unter die Endtiefe).
- *Neu (0.367.0):* **Planfräsen: neuer Haken „Zeilen von beiden Seiten, wo es schneller ist“, angehakt** (Manuel, 13.11., Frage 2:
  „1. ok“): Die Zeilen kommen abwechselnd von beiden offenen Seiten nach innen, alle im Gleichlauf, je aus
  der Luft, am Ende abheben; so wenige Zeilen, wie der Zeilenabstand erlaubt (Plan 50 an der Platte: sechs
  statt sieben). 17,7 statt 20,1 min. Ohne den Haken, vor einer Wand und wo es nicht schneller wäre (Ø 12 mit vielen schmalen Zeilen) alles wie bisher. Offen bei Manuel: Fragen 1 (zwei gleiche Schlichtschnitte) und 2 (vorgedreht).
- *Korrektur (0.366.7):* **Kontur in einer Nut, kaum breiter als der Fräser (B-030, gefährlich):** Der
  Schlichtzug nahm das Band der Schruppversätze als geräumt, auch wenn keiner fahren konnte – Eilgang 8 mm
  tief ins Rohteil, dann 10 mm in voller Breite. Jetzt zählt nur, was gefahren ist; die Nut fährt als Rampe
  längs hinab. Der Fall „hinter einer Insel“ bleibt offen (B-030), ebenso B-031 und B-032.
- *Korrektur (0.366.6):* **3D-Schruppen, wenn das Rohteil über dem Teil steht (B-029, gefährlich):** Lagen
  über dem ganzen Teil fielen aus – der Eilgang zur ersten Lage darunter endete 1,9 mm im Material, dann
  ging es senkrecht mit voller Stirn hinein; über einer Kuppel blieb die Säule Rohteil stehen. Jetzt fährt
  die unterste dieser Lagen mit voller Tiefe (Ringe vom Rand her), und die Einfahrt rechnet mit dem, was
  wirklich noch steht. Dazu der Rand vor dem Eilgang hinab (0.366.5) genauer: eine Zelle, zwei nur am
  Rand eines Körper-Rohteils – überall zwei kosteten am Testteil 0,44 min. Testteil durch den ganzen Weg:
  **13,75 min** (13,47 am 12.11.; die Differenz sind die Züge am Wandaufmaß, die wieder im Arbeitsvorschub
  fahren, und Eintauchen neben Wänden). Offen bleiben B-030 bis B-032 (Kontur).
- *Korrektur (0.366.5):* **Freiwege, Eilgang vor dem Eintauchen (gefährlich, seit 04.10./18.10.):** Der
  Eilgang hinab sah Material nur bis Radius + eine halbe Zelle – am Mantel von Rundmaterial (Körper-Rohteil,
  Rand eingezogen) fuhr er in 110 von 200 Lagen durchs Material (bis 37 mm³), an einer Wand durch ein Aufmaß
  unter 0,25 mm. Jetzt zwei Zellen Rand. Die Vorschauzeit des Assistenten rechnet das Fertigteil mit wie die
  Operation (zeigte an fertigen Wänden bis zum Fünffachen). Gefunden von der Sicherheitsprüfung der
  Bahngeneratoren; vier weitere Meldungen stehen als B-029 bis B-032 offen. Voller Lauf der Prüfdateien auf
  0.366.4: 143 von 147 grün, die vier roten (Simultan-Referenzen) waren die Folge des Bögen-Fassens –
  Referenzen neu, Bahnpunkte unverändert. Testteil nachgemessen: 13,63 min (13,47 vor der
  Freiwege-Korrektur – die Züge am Wandaufmaß fahren wieder im Arbeitsvorschub).
- *Korrektur (0.366.4):* **Prüfstand misst die Breite im Eingriff richtig, auch mit Fase und Kugel:** Die
  Tiefe des Schnitts ist jetzt „vom höchsten Material, das fiel, bis zum tiefsten neuen Grund“ statt des
  größten Absenkens einer Zelle – der Plan 50 kam auf kurzen Stücken auf 2,4 ae und „volle Breite“, wo er
  0,96 ae schnitt. Dazu zwei Prüfdateien nachgezogen, die seit 0.364.0/0.366.3 rot waren (Schwenk-Gegenprobe
  mit gefassten Bögen; Platte: Räumen und Planfräsen gleichauf).
- *Korrektur (0.366.3):* **Planfräsen ohne Luft im Arbeitsvorschub:** Hinter dem Rohteil fuhr der Überlauf
  im halben Vorschub und der Halbkreis zur nächsten Zeile im vollen – beides Luft. Jetzt langsam nur, bis die
  Mitte an der Kante steht, dahinter und im Halbkreis neben dem Rohteil mit 3 × F. Manuels Platte mit dem
  Plan 50: 23,7 → 20,1 min. **Frage 2 mit Messung:** Zeilen nur im Gleichlauf von beiden Seiten 17,2 min,
  Ringe von außen 15,8 min, heute 21,6 (je mit Wechsel und Ø 12; gegengerechnet).
- *Korrektur (0.366.2):* **Freiwege (gefährlich, seit 0.348.2):** Seit das Fertigteil für den Freivorschub
  nicht mehr als Material zählt, blieb ein Weg „unten“ auch quer durch eine fertige Rippe, und der
  Schlichtzug an einer Wand mit 0,3 mm Aufmaß lief ganz im Freivorschub, wenn kein Rasterknoten im Aufmaß
  lag. Jetzt: Für einen neuen Weg zählt das Fertigteil ganz; für den Freivorschub zählt eine fertige Wand,
  an die der Fräser bis auf eine Zelle herankommt (`freiwege._frei`). In der Gegenprüfung gefunden.
- *Korrektur (0.366.1):* **Gegenprüfung der Änderungen vom 12.11.** (je Änderung ein Prüfer, je Fund ein
  Zweifler, der ihn nachstellt). Behoben: Planfräsen – der Halbkreis zwischen zwei Zeilen schwenkte im
  umgekehrten Raster in einen Zapfen neben dem Zeilenende (alt, seit 01.10.); „aus der Luft“ gilt auch,
  wenn das Rohteil über die Fläche steht (Manuels Platte mit 6 mm Zugabe: 0 statt 20 Eintauchungen), die
  Lage beginnt am freien Ende statt mit der Helix an der Wand, die Richtung ohne Eintauchen gewinnt
  (Spezifikation Strategien 13.7). Bohrung fräsen (gefährlich, seit 0.364.0) – kein Eilgang mehr durch das
  Wandaufmaß einer Tasche neben der Bohrung oder an der Wand eines Vorlochs entlang (zwei Zellen Rand um
  Bohrung und Helix); eine Bohrung mit Aufmaß im Vorloch fällt nicht mehr still weg. Räumen – ein Loch,
  das kleiner ist als der Fräser, gilt nicht mehr als vorgebohrt (Ø 12 tauchte senkrecht in Ø 11,4). Bögen –
  nach einem Zyklus mit eigenem F bekommt ein gefasster Satz kein F mehr. Fenster – kein Klick auf Achs- und Zeitbalken, solange gerechnet wird (KeyError); beim Bohrer kein
  Vergleichsknopf; die Bestückung liest nach dem Speichern eines Magazins neu; der Ratschlag unter der Maus
  nur, wenn es zum Werkzeug einen Hinweis gibt.
- *Neu (0.366.0):* **Prüffenster zeigt statt zu erzählen:** Am roten Achsbalken steht, wie weit es fehlt
  („220,00 mm zu weit“), ein Klick darauf fährt die Maschine an die Stelle. Die Hinweise unter „Kollision“
  sind je Werkzeug nur noch der Satz „gerechnet mit …“ samt Verweis; der Ratschlag dazu steht unter der Maus.
- *Korrektur (0.365.2):* **Planfräsen taucht neben einer Insel nicht mehr senkrecht ins Material:** Jedes
  Stück einer unterbrochenen Zeile beginnt an dem Ende, das in der Luft liegt – an Manuels Platte mit dem
  Plan 50 0-mal statt 20-mal, 23,7 statt 24,6 min (Spezifikation Strategien 13.7).
- *Korrektur (0.365.1):* **Vorbohren trifft in der Tasche die Mitte:** Mit dem Morph (Helix um die Mitte,
  Spirale nach außen) wurde bisher am Anfang der Helix gebohrt, und mit dem Loch fiel der Morph weg – die Rampe
  blieb. Jetzt wird in der Mitte gebohrt, der Fräser taucht im Loch senkrecht ein und die Spirale beginnt
  dort (0 Rampen, 0-mal ins Volle; Spezifikation Strategien 12.9, Nachtrag). **Suche nach besseren und neuen
  Strategien** (Spezifikation Strategien 13.7): 18 Kandidaten bewertet, drei gemessen und gegengerechnet,
  drei Fragen an Manuel (`OFFENE_FRAGEN.md`: zwei gleiche Schlichtschnitte mit Messen; Planfräser in Ringen von
  außen; Drehkontur vordrehen). *Offen daraus, ohne Frage:* die Zacken aus dem Raster an Wänden (3D-Schruppen, Räumen in
  engen Taschen); der Prüfstand zählt die Breite im Eingriff ohne den Vorschubanteil.
- *Neu (0.365.0):* **„Auf der Maschine prüfen“ zeigt die Zeit als Balken:** je Operation ein Stück in ihrer
  Farbe, so breit wie ihr Anteil; unter der Maus Name und Zeit, ein Klick springt im Abspieler dorthin – statt
  der Kette „… · „Räumen T1“ 9,8 min · „Räumen T3“ 22 s · …“. Dazu aus der Durchsicht der Fenster (2026-11-12,
  18 Stellen, Liste in `~/freecad_cam/wip/strategien/rangliste_2026-11-12.json` unter „fenster“): im
  4-Achs-Assistenten je Stirnseite ein Satz statt je Ebene einer; „Rundum entgraten braucht …“ und „Die Maschine
  hat kein Magazin“ führen per Verweis zur Werkzeugverwaltung bzw. zu „Magazine …“; graue Knöpfe
  („Strategien vergleichen…“, „Vorschlagen“) sagen unter der Maus, was fehlt. *Offen daraus (größere Stücke):*
  die grauen Zeilen unter „Kollision“ im Prüffenster (je Werkzeug eine Zeile mit Bild statt Absatz),
  „Schnittwerte“ veraltet als kleine Tabelle, die Zahlen am roten Achsbalken, Maße im Werkzeugbild der
  Werkzeugverwaltung, abgeschnittene Spalten in „Magazine“ und „Spannmittel“.
- *Neu (0.364.0):* **Das Programm fasst kurze Geraden zu Bögen** (Haken „Kurze Geraden zu Bögen fassen“ in
  „Programm schreiben“, vorbelegt an, nur an der Fräse): höchstens 0,005 mm neben der Bahn, Kreisendpunkt
  passend zu den gerundeten Zahlen. Testteil: Räumen T1 19 623 → 4 616 Sätze, C-Ring 28 212 → 6 726
  (Spezifikation Steuerung, Abschnitt 34). **„Bohrung fräsen“ beginnt am Material:** Mit Materialstand zählen
  die Lagen ab dem, was über der Bohrung noch steht, und die Helix ab dem, was unter ihr steht – am Testteil
  fuhr sie 262 mm im Vorschub durch die Luft. Ändert sich davor etwas, rechnet die Bohrung neu
  (Eigenschaft „Materialstand“). Dazu am Testteil nachgemessen, wo Zeit und Luft liegen (Spezifikation
  Strategien, 13.6). *Offen aus der Suche nach neuen Strategien (2026-11-12, noch nicht gemessen, je mit
  Bild und Zahlen an Manuel):* der große Fräser in Ringen von außen (Platte: Ø 50 statt Zeilen),
  Hüllkontur vordrehen am Ring, zwei gleiche Schlichtschnitte mit Messen dazwischen, Einfahren durch ein
  Loch, das das Teil ohnehin hat – die Liste mit Urteilen liegt in
  `~/freecad_cam/wip/strategien/rangliste_2026-11-12.json`.
- *Neu (0.363.0):* **Drei Antworten von Manuel (alle „ja“):** „Weiter“ in Schritt 1 bestätigt die gezeigte Lage;
  „Flächen“ beginnt mit allem, was von oben geht; die Werkzeugleiste folgt dem Arbeitsweg (Bearbeitung zuerst,
  dann Prüfen und Programm, dann Werkzeuge und Maschine). Bei „Neue Aufspannung“ fragt Schritt 1 weiter nach
  der Fläche, die jetzt unten liegt. **Die Fragen zeigen ihre Wege als Bild** (vorbohren, schraubend, tauchen;
  Flanke, Spirale): daneben nur das Kurze, der ganze Satz als Tooltip. Katalog-Vorschläge im Schritt
  „Schruppen“ als kurze Tabelle („Ø 32 Hoffmann“, der Name unter der Maus); beim Prüfen die Farben am fertigen
  Teil als Legende; „Nicht in dieser Aufspannung“ als rotes Kästchen mit Zahl und Grund. Schritt „Schruppen“
  mit Frage und Katalog: 273 → 153 Wörter.
- *Neu (0.362.0):* **„Anlegen“ nur in der Übersicht** – jeder Weg endet dort; in den Schritten „Zurück“ und
  „Weiter“. Die Schritte zeigen ihre Wege farbig im Teil (Balken in derselben Farbe), die Übersicht hat
  „▶ Abspielen“; „Neue Maschine“ mit Bildern der Bauarten. Entschieden: Es bleibt ein Addon auf FreeCADs Job
  (keine eigene Workbench). Prüfen: tagsüber je Änderung ein Szenario, der volle Lauf am Tagesende.
- *Neu (0.361.0):* **4-Achs-Assistent eingeklappt:** je Strategie ihr Fräser und „Werte ändern“ statt aller
  Felder offen (436 → 149 Wörter); die alte Form als Haken in den Einstellungen.
- *Neu (0.360.0):* **Flächen leuchten auf:** Steht die Maus über „Face27“ in einem Satz oder über einer Zeile
  der Flächenliste, leuchtet die Fläche im Teil. 5-Achs-Übersicht: die Flächen der Ebene türkis im Teil, „Nicht
  dabei“ nur mit Grund und Klick; „Angelegt“: Zeile anklicken wählt die Operation; „Neue Maschine“ nur noch
  mit der Frage.
- *Neu (0.359.0):* **Das Spannmittel steht im 3D:** In Schritt 1 sitzt das Rohteil im gewählten Schraubstock;
  ein Katalog-Vorschlag gilt nach dem Klick auch am Job (Fehler behoben).
- *Neu (0.358.0):* **Ändern zeigt die Wege:** Das Fenster heißt „„Räumen T1“ ändern“, die neuen Wege stehen
  blau im Teil; der falsche Alarm „Nicht fertig“ beim Ändern ist weg.
- *Neu (0.357.0):* **Mehr gezeigt:** Schritt 1 legt das Teil im 3D auf eine Platte mit X-Pfeil; die übrigen
  Flächen einer Tasche stehen blau im Teil; „Auf der Maschine prüfen“ zeigt je Achse einen Balken (Grenzen
  grau, Bedarf grün/rot). Gemessen: Kein Fenster der 14 geprüften Szenarien hat mehr als rund 220 Wörter.
  Offen: „Neue Maschine“ (154 Wörter Erklärung – Bilder der Bauarten wären das Richtige).
- *Neu (0.356.0):* **„Angelegt“: die Warnung ist ein Knopf.** Steht ein Werkzeug zu kurz heraus, sind seine
  Operationen rot, darunter „T3 auf 35 mm ausspannen“ – ein Klick trägt es in die Werkzeugverwaltung ein.
- *Neu (0.355.0):* **Zeigen statt sagen** (Manuel: zu viel Text in den Fenstern): Übersicht mit den Wegen
  farbig im Teil (Zeile anklicken = nur ihre), unfertige Flächen orange im Teil mit Knopf „… anhaken“,
  Zeitbalken je Strategie statt grauer Sätze, Schritt 1 ohne Absätze; „Programm schreiben“: Erklärungen als
  Tooltip, die Vorschau zeigt gelb, was eine Einstellung ändert. Die Szenarien zählen die Wörter je Fenster
  (`woerter.txt`). Noch offen: die übrigen Fenster (Werkzeugverwaltung, Maschinen, 4-Achs-Assistent …).
- *Neu (0.354.0):* **Der kurze Weg an der 5-Achs-Maschine:** „Alles vorschlagen“ nimmt die ganze Tasche
  (auch Wände unter dem Rand), die Ebenen der Kette zeigen ebenfalls die Übersicht; „Nicht dabei“ trägt die
  Verweise der Strategie („T1 auf 51 mm ausspannen“) – ein Klick, und sie ist dabei. Am Teil „tief“ an der
  G550: fünf Klicks bis zum ganzen Job.
- *Neu (0.353.0):* Mit nur einem Teil im Dokument braucht „Bearbeitung“ keinen Klick ins Teil: „Alles
  vorschlagen →“ und „Liegt wie im Modell“ nehmen es. Die Beispiel-Werkzeuge der Nutzer sind eine eigene
  Liste (`starterkiste`); die Testkiste bleibt die feste Vergleichsbasis.
- *Korrektur (0.352.1):* Das Fenster „Angelegt“ warnt rot, wenn eine Operation tiefer fräst, als ihr
  Werkzeug heraussteht – vorher stand das erst im Kopf des Programms.
- *Neu (0.352.0):* **Der kurze Weg – „Alles vorschlagen →“** (Manuel, 2026-11-11: „ultra easy … ohne
  gross nachzudenken in freecad sein perfektes CAM“): ein Knopf in Schritt 1 nimmt alles aus der Aufspannung
  und zeigt die **Übersicht** (je Bearbeitung Werkzeug und Zeit, Summe, „Nicht dabei“ mit Grund); „Anlegen“
  von dort, dann „Programm schreiben …“. Ohne Werkzeug: **„Beispiel-Werkzeuge anlegen“** (vier Fräser mit
  Beispielwerten). „Bohrung fräsen“ nimmt von selbst den Fräser, der in die Bohrung passt. Schritt 1 nur
  noch halb so lang: Rohteil und Nullpunkt als eine Zeile zum Aufklappen. „< 0,1 min“ statt „0,0 min“.
- *Korrektur (0.351.1):* **Wochen-Build 2026.11.11:** FreeCADs neuer Adaptiv-Kern (Clipper2) hielt am
  Rand den Eingriff nicht (Manuels Testteil 2,14 ae über 104 mm) – das Räumen misst die Last jetzt auch
  bei „adaptiv“ immer und bremst; Wege durchs Freie strenger geprüft (kein Abtrag im Freivorschub).
  CAMs neue Formen „Lollipop“ und „Keyway“ und die Reibahle mit „FluteLength“ in beide Richtungen.
- *Neu (0.351.0):* **Bedienung der Schritte:** die Ebene einer Kette beginnt beim Schruppen und sagt oben,
  welche sie ist; „Ebene anlegen →“; „Weiter“ ist nicht mehr grau, der Klick rahmt ein, was fehlt; die
  Frage „Reihenfolge“ lag quer über dem Schritt „Flächen“ – weg. Hilfe „Der Weg in Schritten“;
  Einstellungen mit Gruppe „Bearbeitung“. Szenarien fallen durch, wenn ein Element ohne Layout ein
  anderes überdeckt.
- *Neu (0.350.0):* **„Bearbeitung“ in Schritten ist der Standard** (Manuel, 2026-11-07: „definitiv“):
  Aufspannung › Flächen › Schruppen › Löcher › Schlichten › Kanten. „Weiter bearbeiten“ und „Neue
  Aufspannung“ in Leiste und Menü; das alte Fenster auf einer Seite mit dem Haken „„Bearbeitung“ im
  alten Fenster“ in den Einstellungen (Gruppe „Updates“). Geprüft in den Schritten: Manuels Testteil
  (sieben Arbeitsschritte – „Ganze Tasche“ nimmt die runde Wand Face12 mit, sie schlichtet „Bohrung
  fräsen“), C-Ring „Alles aus dieser Aufspannung“, Drehmaschine, N-Eck.
- *Korrektur (0.349.4):* Flanke und 3D-Schlichten unter dem Rand hängen am Wächter des Materialstands
  (`gui_materialstand`, Eigenschaft `MaterialDavor`): Ändert sich das Material davor – auch in einer
  Ebene –, rechnen sie neu. So sehen sie das Räumen, das an der G550 erst nach ihnen angelegt wird, und
  nichts bleibt schnell, wenn es gelöscht wird (ersetzt das Nachrechnen aus 0.349.3).
- *Korrektur (0.349.2):* **Luft in der Flanke, B-028:** Die Flanke nimmt Wege durch die Luft schnell
  (`flanke_frei`, Manuel, 2026-11-06: „da fuhr er oben ziemlich lang in der luft“): am Teil „tief“
  Vorschubweg 3350 → 1837 mm, Luft 1122 → 217 mm. Die Umläufe an der Wand bleiben im Vorschub.
- *Korrektur (0.349.1):* **B-027:** Hin, zurück und wieder hin auf einer Geraden im Freien wird ein Zug
  (`freiwege._ohne_rueckweg`) – am offenen Ende einer Nut trafen sich zwei Züge der Kontur so.
- *Neu (0.349.0):* **„Wegkippen“ als Vorschlag vor dem Bestellen** (Manuel, 2026-11-06: „oder es mit
  Schwenken geht, weil es mal eine 5-Achs hat … Erst die Strategien mit den Werkzeugen, die wir haben“):
  An einer 5-Achs-Maschine rechnet die Vorschau des 3D-Schlichtens mit der Kugel den Bedarf
  (`wegkippen.Bedarf`) auch ohne Haken. Reicht die Auskragung senkrecht nicht, weggekippt aber schon, sagt
  die Ergebniszeile es und bietet „Wegkippen anhaken“ an. Am Beispiel: Ø 6, 27 mm heraus, senkrecht 32.
  Weitere Auswege (Flanke, andere Strategie) folgen nach Rücksprache.
- *Korrektur (0.348.3):* Freivorschub auch auf einem Teil eines Bogens: `freiwege.schneller` teilt einen
  Bogen, der nur zum Teil frei ist, in Teilbögen um denselben Mittelpunkt (vorher fuhr er ganz langsam,
  weil die letzten VORLAUF mm vor dem Material langsam bleiben). Testteil: 3D-Schruppen T1 Luft im
  Arbeitsvorschub 180 → 120 mm (Strecken ≥ 5 mm 13 → 3), Kontur T1 93 → 82 mm. Beim Räumen T1 (933 mm)
  streift der Fräser fast überall weniger als 0,25 mm am Material entlang – im Raster von 0,5 mm nicht
  sicher von „schneidet kaum“ zu trennen; ein kleinerer RAND brächte dort 55 mm (0,5) bzw. 155 mm (0,25).
- *Korrektur (0.348.2):* **Weniger Luft im Arbeitsvorschub** (Manuel, 2026-11-06, am Prüfteil im
  Wochen-Build: „noch relativ viel in der Luft … Dieses Luftfräsen ist wirklich nicht gut“). Der
  Freivorschub (`freiwege._frei`) zählte auch die fertigen Wände des Teils als Material, vor dem der
  Fräser langsam bleibt (Radius + 1 mm) – jetzt nur, was über dem Fertigteil steht
  (`fertigteil_hoehen`: das Modell von oben im Raster des Materialstands, je Form gemerkt; auch in
  den Ausschnitten für die Nebenrechner). Am Testteil (neu: `~/freecad_cam/wip/pruefhelfer/luft.py`
  misst je Operation die Luft im Arbeitsvorschub, Stück für Stück gegen den Materialstand): Kontur T1
  169 → 93 mm. Offen: Räumen T1 951 mm (22 Strecken ≥ 5 mm), 3D-Schruppen T1 180 mm (je Lage 9,4 mm an
  derselben Stelle).
- *Korrektur (0.348.1):* **Werkzeugkiste: rund 313 000 Größen** – dazu INOVATOOLS (224 Reihen, Maße aus dem
  Shop, ohne Schnittwerte) und NACHI (156 Reihen, Kataloge NE-17130/NE-17157 und Prospekte; Schnittwerte für
  Bohrer und die VGX-Fräser). ATORN nicht: Hahn+Kolb zeigt eine Sperrseite, Hommel schließt KI-Abrufe in
  robots.txt aus. Drei Nachi-Größen, die mit denselben Maßen schon in einer anderen Nachi-Reihe standen,
  weggelassen. Das Sammeln ruht damit (Manuel, 2026-11-06), Hoffmann läuft weiter täglich.
- *Neu (0.348.0):* **Zwei Empfehlungen: erst das Vorhandene, dann das Bessere zum Bestellen** (Manuel,
  2026-11-06: „erst die Werkzeugliste, die vorhanden ist … wenn es was Besseres, Schnelleres gibt … vom
  Katalog … wenn nicht, muss man halt sagen … jetzt du musst was bestellen“). `empfehlung._beste` rechnet
  das kürzeste Paar aus Vorhandenem (eigene Fräser und Halter) und das kürzeste mit Neuem (Katalog,
  Normreihe) getrennt; die zweite Runde rechnet die besten beider. Empfohlen ist das Vorhandene; das
  Neue steht daneben (`Empfehlung.besser`, „Besser, wenn du bestellst: … – kürzer, also steifer“ mit
  eigenem „So einrichten“), wenn es mindestens BESSER_UM (5 mm) kürzer ist. Geht nichts mit dem
  Vorhandenen: das Neue mit „dafür musst du etwas bestellen“ (`bestellen`). Im Test: eigene lange Kugel
  Ø6 im eigenen ER32 117 mm – daneben Kennametal 108 mm. Noch nicht: Schwenken oder eine andere
  Strategie als Ausweg vor dem Bestellen (nächster Schritt).
- *Neu (0.347.0):* **„Worin gespannt?“ (Beta): Spannmittel aus dem Katalog mit einem Klick** – nimmt
  keins der Sammlung das Rohteil, sind die bis zu drei Vorschläge aus dem Katalog Verweise: anklicken
  übernimmt es in die Sammlung (gespeichert) und wählt es. Bei einem runden Rohteil (Zylinder) zuerst
  Futter, dann Zentrischspanner und Schraubstöcke. Behoben dabei: Der Satz darunter wurde immer durch
  „Was passt, steht hier, sobald es ein Rohteil gibt“ ersetzt, sobald etwas passte oder gewählt war.
- *Neu (0.346.0):* **Die Empfehlung nimmt auch Fräser aus den Katalogen** (Manuel, 2026-11-06: der Sinn
  der Kataloge sind bessere Vorschläge). Stoßen unter dem Rand oder an der Flanke Halter oder Schaft an,
  fragt `empfehlung` neben den Fräsern der Werkzeugverwaltung bis zu drei längere derselben Art und
  desselben Ø aus dem Katalog (beim Torus auch Eckradius) – je Gesamtlänge der mit dem längsten Hals,
  vom kürzesten bis zum längsten; das schlanke Katalogverzeichnis (`werkzeugwahl._Katalogwerkzeug`)
  kennt dafür Schaft, Hals-Ø, Halslänge und Eckradius. Die Paare kommen abwechselnd je Fräser, damit die
  längeren nicht hinter PAARE_HOECHSTENS herausfallen. Der Satz nennt Hersteller, Name und Artikelnummer
  („Fräser aus dem Katalog der Hersteller – legt „So einrichten“ in der Werkzeugverwaltung an“);
  „So einrichten“ legt ihn mit Hals an (Schnittwerte vom gewählten Fräser, derselbe Ø).
  test_empfehlung Teil 9 (kurze Kugel Ø6 nur mit ER32: die lange Ø6 aus dem Katalog, 47 mm heraus).
- *Korrektur (0.345.17):* **Werkzeugkiste: rund 292 000 Größen** – dazu Harvey Tool (1857 Reihen: Schaft,
  Kugel, Torus, Fasen, Keyseat, Konik, Schwalbenschwanz, NC-Anbohrer, Bohrer, Gewindefräser …) und Helical
  Solutions (136 Reihen, HPC/Trochoidal/Hochvorschub), zusammen 31 928 Größen, Zoll in mm umgerechnet;
  Schnittwerte für 1872 Reihen aus den Speeds-&-Feeds-PDFs (fz nur, wo der Ø genau einer Spalte
  entspricht). `werkzeugkiste_daten/harvey_helical.json`; Kataloge 113,8 MB.
- *Korrektur (0.345.16):* Hoffmann-Bohrer: 16 489 Größen (+180; der tägliche Abruf kam am 06.11. auf
  157 Anfragen bis zur Sperre).
- *Korrektur (0.345.15):* **Spannmittel: 471 Reihen, 3416 Größen** (vorher 345/2722) – dazu Röhm
  (Schraubstöcke 2025, Kraftspannfutter, Drehfutter), SCHUNK (TANDEM, ROTA, VERO-S, KONTEC), Erowa
  (MTS, UPC, PowerChuck), Mate, LANG, Orange Vise, Gerardi, Kurt. Maßbilder je Bauart angesehen; aus
  Zoll Umgerechnetes als „UMGERECHNET“ in `quelle`. Kurt sperrte (403), System 3R ohne brauchbare
  Quelle (Katalog nur per JavaScript).
- *Korrektur (0.345.14):* **Halter: 2453 Reihen, 18 858 Größen** – dazu Diebold (GoldLine/SilverLine
  2024: Schrumpf Standard/TSF/TUS/JetSleeve, CentroGrip, ER, UltraGrip, Hydro, Weldon, Fräsdorne; 135
  Reihen) und BILZ (CNC Tool Holders 2024, ThermoGrip: Schrumpf, ER/Super-Collet, Weldon, Fräsdorne,
  Hochleistungsfräsfutter; 144). Maßbilder je Bauart angesehen (Zuordnung in `quelle`); Unklares nur
  unter `iso13399` (Diebold TUS: l1/NL; BILZ ER: L1/L3 sind nicht die Mutterlänge).
- *Korrektur (0.345.13):* **Halter: 2174 Reihen, 15 781 Größen** (vorher 1773/12 038) – dazu GÜHRING
  (GM 300 2015: Schrumpf, Hydro, ER, HPC, Weldon, Fräsdorn; 158 Reihen), Seco (Tooling Systems 2020.1:
  SFD/SFR/SFS, HC, PMC, ER, EM, SM; 169) und Walter (Werkzeugaufnahmen 2024; 74). Die Maßbilder je
  Bauart angesehen, die Zuordnung steht in jeder Reihe unter `quelle`. 53 Größen der Seco-Fräsdorne
  weggelassen (Artikelnummern in den Maßspalten gelesen). Röhm baut keine Werkzeughalter mehr. Diebold
  und Bilz kommen nach (Sammler läuft).
- *Korrektur (0.345.12):* **Tauchfräsen mit dem Materialstand** (W-012, offen seit 0.330.0): Wo
  unter dem Fräser über einer Lage kein Material mehr steht, taucht es nicht; steht es niedriger,
  im Eilgang bis 1 mm darüber, dann mit Eintauchvorschub (über einer Vorbohrung, nach dem Räumen –
  am Prüfteil nach einem ersten Tauchfräsen: Eilgang bis Z 11,2 statt Vorschub ab Z 41); an einer
  schon offenen ersten Stelle wird nicht vorgebohrt; ist alles weg: „Hier ist nichts mehr zu tun –
  das hat … schon weggenommen“. Die Operation hat jetzt „Materialstand“ und rechnet neu, wenn sich
  davor etwas ändert.
- *Korrektur (0.345.11):* Drei Merker rechneten für ihren Schlüssel bei jedem Aufruf das Volumen
  der Form (OpenCascade rechnet es jedes Mal neu – am Geist 0,9 s): hinterschnitt_bahn._dreiecke_von,
  ueberdeckte, gui_bearbeitung._boeden_vor_je_wand. Jetzt `formteile.kennung` (hashCode, Flächen,
  Kanten, Hüllquader; je Form gemerkt, aus vierachs_huelle.form_kennung verschoben). Geist „Anlegen“
  unter dem Rand: 3,0 → 1,1 s (heute früh 5,8 s).
- *Korrektur (0.345.10):* `formteile.pruefsumme` je Form gemerkt (die letzten 8, `isSame`) – am
  STL-Teil „Geist“ kostete sie bei jeder Bahn unter dem Rand und jeder Flanke Sekunden im
  Hauptprozess: „Anlegen“ (3D-Schlichten unter dem Rand) stand 5,8 → 3,0 s, das Öffnen von
  „Bearbeitung“ 5,9 → 1,6 s. Versucht und zurückgenommen: ueberdeckte() aus dem Nebenrechner
  übernehmen (der Schlüssel brauchte die Prüfsumme schon vorher, 8,4 s). Offen: der Rest von 3 s
  (hinterschnitt_bahn._treffer beim Anlegen) – die Vorschau im Nebenrechner müsste ihn mitbringen.
- *Korrektur (0.345.9):* STL-Teil im 4-Achs-Assistenten: Beim Füllen der Seite „Bearbeitung“ stand
  das Fenster bis 5,3 s – `vierachs_huelle.form_kennung` zählte bei jedem Aufruf alle Flächen und
  Kanten des Netzkörpers (countElement hält die GIL). Jetzt je Form gemerkt (die letzten 8,
  `isSame`): längste Pause im Szenario 1,3 s. Die Pausen von 3–5 s in szenario_pruefen_im_takt und
  szenario_programm_im_hintergrund kamen aus der Prüfung des Szenario-Laufs selbst beim Schließen
  des Dokuments – die zählt nicht mehr mit. Voller Lauf im Wochen-Build 2026.11.04: 181/181
  Szenarien (szenario_vierachs_vorschlichten nur unter Last rot, einzeln grün).
- *Korrektur (0.345.8):* Englische Begriffe wie in FreeCAD CAM (Glossar ADR-000, ADR-009): „stock to
  leave“ statt „allowance“ für das Aufmaß einer Operation (Boden „axial“, Wand „radial“), „stock“
  statt „blank“, „post-processor“, „horizontal/vertical feed“. „Allowance“ bleibt beim Zuschlag des
  Rohteils (ein anderer Begriff), „work offset“ bleibt (FreeCADs „Fixture“ verwechselt man an der
  Maschine mit dem Spannmittel). Deutsch unverändert.
- *Korrektur (0.345.7):* Kennametal-ER-Halter (71 Größen, „Erickson, ER Hex/Round“): L9 ist laut Maßbild
  (Katalogseite C17/C58) die Einspanntiefe bis zum Verstellweg V, nicht die Länge der Spannmutter –
  jetzt `spanntiefe`; die Mutter hat die Länge nach DIN 6499 (vorher 10–20 mm zu lang). Die
  Kontur ändert sich nur bei den vier langen ER16 A160 (Körper-Ø größer als die Mutter): der Körper
  beginnt 14 mm näher am Werkzeug – vorher sah die Kollision dort einen schlankeren Halter. Hoffmann:
  16 309 Bohrergrößen (+75, der tägliche Abruf schafft 20–45 Anfragen bis zur Sperre). Wochen-Build
  2026.11.04 (27.1 dev, Git 20261103): alle 142 Prüfdateien grün.
- *Korrektur (0.345.6):* Hoffmann-Bohrer: 9 weitere Reihen vollständig (16 234 Größen). Der Abruf sperrte
  nach 93 Anfragen trotz 40–70 s Abstand (Tageskontingent?) – Frage 1 in OFFENE_FRAGEN.md.
- *Korrektur (0.345.5):* **Halter: 1773 Reihen, 12 038 Größen** – dazu SCHUNK (TENDO, TRIBOS, SINO-R, ER,
  WELDON), NIKKEN (Slim Chuck, 2LOCK, Milling Chuck, Masamune), Sandvik (CoroChuck 930, Schrumpf,
  Weldon) und Kennametal (TG, SAFE-LOCK, TTGL). Die schon länger vorhandenen
  Kennametal-ER-Reihen hatten L9 als l_nase – L9 ist die Einspanntiefe, *berichtigt in 0.345.7*.
- *Korrektur (0.345.4):* Gühring vollständig: 2485 Reihen, 67 945 Größen – jetzt mit 73 Torus- und 105
  Gewindefräser-Reihen (Eckradius und Steigung aus den Variantentabellen des Webshops).
- *Korrektur (0.345.3):* **Werkzeugkiste: 257 468 Größen in 8416 Reihen** – Gühring vollständiger (2368
  Reihen, 65 772 Größen aus der öffentlichen Produktsuche des Webshops, Schnittwerte aus dem
  Gesamtkatalog 2023 für 268 Reihen): Gewindebohrer/-former, Fräser, Bohrer, Reibahlen,
  Gewindefräser, Senker. Torus- und Hochvorschubfräser von Gühring kommen noch (Abruf läuft).
  Kataloge 85 MB, gepackt 4,5 MB.
- *Korrektur (0.345.2):* **Werkzeugkiste: rund 191 700 Größen** – Sandvik/Seco/Walter ergänzt (948
  Reihen, 8245 Größen): Walter-Gewindebohrer/-former Prototyp und VHM-Gewindefräser, Seco
  Threadmaster und weitere Jabro-Fräser, Sandvik CoroTap und Plura-Varianten. Ohne die
  Morsekegel-Bohrer (das Addon spannt Zylinderschäfte) und die Handreibahle.
- *Korrektur (0.345.1):* **Spannmittel: 345 Reihen, 2722 Größen** (vorher 270/1953) – dazu HAINBUCH
  (TOPlus, SPANNTOP, TOROK, HYDROK, DockLock), Kitagawa (Kraft- und Handspannfutter, Schraubstöcke),
  LANG Technik (Avanti, Profilo, Vario•Tec, Makro•Grip Ultra, Quick•Point), Kurt, 5th Axis,
  GARANT/HOLEX, Allmatic, Gerardi, SAV.
- *Neu (0.345.0):* **Werkzeugkiste: 183 451 Größen in 5100 Reihen** – dazu ISCAR (180 Reihen) und
  Kennametal (234; Master Catalogue 2025 Fräsen und 2012 komplett), CERATIZIT/WNT (85), LMT (107),
  MAPAL-Ergänzungen (137; Fräsen-Katalog 2023 und MILLER), Dormer Pramet (299; Kataloge 2024/2026),
  Kyocera mit SGS (188) und Mitsubishi Materials (98; aus einer Händlerkopie des Katalogs
  C009A, Mitsubishis Seiten sperrten mit 403). Schnittwerte für den größten Teil. Kataloge 65 MB,
  gepackt 3,3 MB.
- *Korrektur (0.344.4):* **Weniger Speicher im Fenster:** Nach dem Start lud das Fenster seit 0.341 die
  geprüfte Werkzeugkiste (140 000 Größen, über 400 MB); jetzt sorgt der Nebenrechner nur dafür,
  dass der Zwischenspeicher passt (Stand in einer eigenen Datei) – geladen wird bei Bedarf. Den
  Katalog für die Vorschläge baut ein Nebenrechner und schickt schlanke Einträge (29 statt 330 MB
  im Fenster); die Reihen bleiben dabei aus dem Fenster. Gefunden im vollen Szenario-Lauf
  (szenario_raum_bahn: Speicher 534 statt höchstens 300 MB).
- *Korrektur (0.344.3):* Ist der Fräser von „Bohrung fräsen“ für die Bohrung zu dick, nennt der rote Satz
  Fräser aus dem Katalog (½ bis 0,8 × Ø, ins Volle erlaubt, Tiefe erreicht; mit Bohrfräsen-Freigabe
  zuerst) – auch nachträglich, wenn der Katalog erst danach gelesen ist. Links im roten Satz öffnen
  den Browser.
- *Korrektur (0.344.2):* **Halter: 1332 Reihen, 9141 Größen** – die fehlenden HAIMER-Reihen für SK40
  (Hydraulik, Schrumpf, Weldon/Whistle Notch, Spannzangen; die anderen Aufnahmen standen schon
  im Katalog). Die Quellen von BIG und REGO-FIX nennen jetzt den richtigen Abruftag (31.10.).
- *Korrektur (0.344.1):* **Halter: 1324 Reihen, 9034 Größen** – die EMUGE-FRANKEN-Aufnahmen vollständig
  (281 Reihen, 844 Größen: ER, FHE, PGR/secuRgrip, Schrumpf mit Kegelwinkel, FPC-Spannhülsen).
- *Neu (0.344.0):* **Werkzeugkiste: 139 809 Größen** – dazu ZECHA (157 Reihen, 5 465 Größen;
  zecha.shop und Stahl-/Fräserkatalog 2025, Schnittwerte nur für die zectec-Reihen) und Union Tool
  (116 Reihen, 6 761 Größen; Gesamtkatalog Vol. 22, Schnittwerte für 92 Reihen aus n/vf).
- *Neu (0.343.0):* **Werkzeugkiste: 127 586 Größen** – dazu OSG und YG-1 (731 Reihen, 30 569 Größen;
  OSG-Gesamtkatalog Vol. 1, YG-1 YU25 Milling/Holemaking/Threading und Europa-Hefte; Schnittwerte
  für 327 Reihen) und MOLDINO/Sumitomo (242 Reihen, 14 920 Größen; Moldino-Katalog 2025–2026,
  Sumitomo General Catalogue 2025–2026; Schnittwerte für 161 Reihen, vc/fz aus n und vf der
  Tabellen gerechnet). Kataloge 39,4 MB, gepackt 2,2 MB.
- *Korrektur (0.342.1):* Das Fenster „Angelegt“ zählt die Werkzeugwechsel der Folge mit der
  Wechselzeit der Maschine dazu („Zusammen etwa 3,2 min, mit 2 Werkzeugwechseln“).
- *Neu (0.342.0):* **Halter-Katalog: 1137 Reihen, 8402 Größen** (vorher 640/6320) – dazu BIG
  DAISHOWA (Mega Double Power, Hydraulik, Mega Micro/E, New Baby; aus den Katalog-PDFs, auch
  BIG-PLUS unter BT, Capto C4–C8), REGO-FIX (powRgrip PG6–PG32, secuRgrip, ER auf CAT und Capto;
  Hauptkatalog 2025), EMUGE-FRANKEN (ER-Futter, EvoChuck FHE, PGR/secuRgrip) und die ersten
  fehlenden HAIMER-Reihen (SK40); HAIMER läuft weiter. Jeder Halter baut seine Kontur (alle 8402
  einmal gebaut, ohne Fehler).
- *Korrektur (0.341.2):* Auch „Gewinde fräsen“ nennt Gewindefräser aus dem Katalog, deren Steigung zum
  Kernloch ein Gewinde der Tabelle ergibt und die hineinpassen (Ø 6,75 → EMUGE GFB7514A.0080,
  M8x1.25).
- *Korrektur (0.341.1):* Auch „Reiben“ nennt Reibahlen mit dem Ø der Bohrung aus dem Katalog, wenn
  die Werkzeugverwaltung keine hat (Gühring 6016, Walter, Sandvik CoroReamer bei Ø 8).
- *Neu (0.341.0):* **Fehlt der Bohrer oder Gewindebohrer, nennt der Block einen aus dem Katalog**
  (Gedächtnis „Empfehlen über das Magazin hinaus“): unter „Bohren“ bzw. „Gewinde bohren“, wenn
  sie zur gewählten Bohrung passen, aber die Werkzeugverwaltung nichts hat – „Im Katalog der
  Hersteller mit diesem Kernloch: Gühring 5596 M8 (M8 × 1,25), …“ mit Links (Kernloch am
  nächsten zuerst; Bohrer mit genau diesem Ø, die die Tiefe erreichen, je Hersteller einer).
  **Das Fenster steht nicht mehr, wenn die Kataloge geprüft werden:** Das Prüfen der
  Werkzeugkiste (nach jedem Update einmal, 82 000 Größen) läuft in einem Nebenrechner statt in
  einem Faden – im Faden hielt es FreeCAD bis 7,8 s an (gemessen mit faulthandler: der Faden hielt
  die GIL, 250 000 tr()-Aufrufe mit FreeCADs Parametern). Dazu: Ortsangaben der Meldungen erst
  bei Bedarf, tr() holt die Einheiten nur, wenn der Text sie braucht (Prüfen 6,2 → 3,9 s); der
  Vergleich für „Aus Datei einlesen“ liegt mit im Zwischenspeicher (Pause 4,3 s → weg); die
  Werkzeugkiste geht sofort auf („wird vorbereitet …“) und füllt sich danach. Behoben dabei: Der
  mitwachsende Vergleich (0.336.0) merkte sich die Kennungen behaltener Reihen nicht.
- *Korrektur (0.340.1):* „Was gäbe es im Katalog?“ (Beta, Schruppen) liest den Katalog in einem
  Faden – „Katalog wird gelesen …“, das Fenster bleibt frei. Mit den Katalogen von heute (82 000
  Größen) standen sonst ohne Zwischenspeicher der Werkzeugkiste 6,7 s still (mit 0,8 s).
- *Neu (0.340.0):* **Fenster „Angelegt“ nach „Anlegen“ (Beta, Konzept B6):** was jetzt im Job
  steht, je Operation die Zeit (wie im Einrichtblatt, eine je Uhrtakt gerechnet), die neuen fett,
  zusammen; die nächsten Schritte als Knöpfe: „Auf der Maschine prüfen …“, „Programm schreiben …“,
  „Einrichtblatt …“, „Weiter bearbeiten (Beta)“. Haken „Dieses Fenster nach dem Anlegen zeigen“,
  vorbelegt an – im Fenster und unten im Assistenten.
![Angelegt](bilder/beta/9_angelegt.png)
- *Neu (0.339.0):* **Heidenhain mit Radiuskorrektur und Korrektur im Messzyklus:** Die
  Konturprogrammierung („Radiuskorrektur der Steuerung“ an Kontur und „Schlichten danach“) schreibt
  im Klartext „L X… Y… RL“ / „C … DR+ RL“ und fährt mit „R0“ weg (klartext.py: G41/G42/G40 →
  RL/RR/R0). Der Messzyklus vor dem Schlichten (TCH PROBE 421–424) bekommt Q330 = das
  Schlichtwerkzeug: die TNC trägt die Abweichung in DR der Werkzeugtabelle ein; Grenzen ±0,5 mm,
  angehalten nur bei einem groben Fehler (wie Siemens S_TDIF und Renishaw U).
- *Neu (0.338.0):* **„Wie soll das Material raus, wo der Fräser ins Volle muss?“** (Plan C2 b):
  Die Frage „Eintauchen“ hat einen dritten Weg **„Tauchfräsen statt räumen“** mit Zeit, Satz (mit
  dem Werkzeug) und Vorschau – nur, wo ein Werkzeug fürs Tauchfräsen passt. Gewählt hakt er das
  Tauchfräsen an und nimmt dem Räumen den Haken; die Frage bleibt dann stehen, die Wege des
  Räumens rechnet sie nach. Vorbelegt bleibt, was der Assistent bisher wählte.
![Wie soll das Material raus](bilder/beta/3f_frage_material_raus.png)
- *Neu (0.337.0):* **EMUGE-FRANKEN im Katalog:** 1254 Reihen, 24 885 Größen – Fräser mit
  Zylinderschaft (Schaft-, Kugel-, Torus-, Hochvorschub-, Konik-, T-Nutenfräser, Kegelsenker),
  VHM-Bohrer, Maschinen-Gewindebohrer und -former (rechts/links; metrisch, UNC/UNF/UNEF, G, BSW,
  Trapez) und Gewindefräser. Maße je Größe (Zoll-Reihen umgerechnet), Zähnezahl, Werkstoffklassen
  aus den Empfehlungen von Emuge, „zentrumschneidend“ und „Bohrfräsen“ aus der Beschreibung.
  Ausgelassen: Gewinde ohne sichere Steigung (NPT, Gewindeeinsätze), Frässtifte, Profil-,
  Kreissegment- und Winkelfräser. Kataloge jetzt 82 000 Größen, 25,2 MB (gepackt 1,5 MB).
- *Korrektur (0.336.1):* **Hoffmann-Bohrer vollständiger:** 170 Reihen mit allen Größen statt der
  ersten Seite (hoffmann_bohren 6506 → 16 145 Größen), Kataloge jetzt 17,7 MB (gepackt etwa 1 MB).
  Der Restabruf hörte nach 556 Anfragen bei HTTP 429 sofort auf; der Rest folgt später.
- *Neu (0.336.0):* **Kataloge der Hersteller als eigener Download** (Manuel: „hey sollen wir die
  kataloginhalte downloaden … ja nein vll“): Werkzeuge, Halter und Spannmittel kommen nicht mehr
  mit dem Update-Paket (2,99 → 2,07 MB), sondern auf Wunsch von GitHub ins FreeCAD-Profil
  (`CamAddon/kataloge`, übersteht jedes Update; etwa 1,1 MB gepackt, 15,4 MB auf der Platte).
  Kurz nach dem Start fragt das Addon „Ja, laden / Später / Nein“; nach „Ja“ holt es neue
  Fassungen nach Updates still nach. Die Kataloge der Halter, Spannmittel und die Werkzeugkiste
  zeigen ohne Kataloge „Kataloge laden …“. `kataloge_index.json` (Größe, SHA-256 je Datei) prüft
  jede Datei; `scripts/kataloge_index.py` nach jeder Katalogänderung. Im Git-Klon bleibt alles
  wie bisher. Dazu: die Werkzeugkiste prüft die Kataloge in **3,5 s statt 76 s** (einheiten:
  Liste der Maßsysteme gemerkt – 82 % der Zeit; werkzeugkiste_datei: ein mitwachsender Vergleich
  statt eines neuen je Datei).
![Frage nach dem Start](bilder/kataloge/1_frage.png)
- *Neu (0.335.0):* **Messzyklus korrigiert den Schlichtfräser selbst** (Manuel: „ja mach das so“):
  Haken in „Weiter bearbeiten“ (mit Taster, vorbelegt an); er hakt bei den Strategien des Schritts
  „Radiuskorrektur“ an, der Messstopp trägt „KORR{T}“ des ersten neuen Gangs mit Radiuskorrektur.
  Postprozessor: Felder `korrigieren_*` – Siemens CYCLE977 Nut/Steg in X bzw. Bohrung/Welle mit
  Werkzeugkorrektur (S_KNUM1 1, S_TNAME, S_TDIF 0,5), Renishaw X mit T U0.5 (Y nur H); Heidenhain
  misst weiter nur. Korrigiert wird nur, wenn danach eine Kontur oder „Schlichten danach“ mit
  G41/G42 fährt – sonst messen und anhalten.
- *Korrektur (0.334.1):* Haken **„Auch Werkzeuge nehmen, die der Hersteller dafür nicht nennt“** am
  Tauchfräsen (Manuel: „aber erst wenn man einen hacken gesetzt hat“), aus vorbelegt: dann jeder
  Wendeplattenbohrer, an den überlappenden Stellen mit 50 % Vorschub, im Satz „auf eigene
  Verantwortung“. Der Vorschubanteil kommt beim Anlegen aus den Werten des Panels (_zusatz).
![Nicht freigegeben](bilder/beta/3e_tauchfraesen_ungeeignet.png)
- *Neu (0.334.0):* **Tauchfräsen mit dem Wendeplattenbohrer (Brillenbohrung)** – Manuel: „ja wenn
  das vom hersteller die genannte methode ist“. Nur Bohrer, für die der Hersteller die
  Brillenbohrung nennt (`bohrverwendung`; eingetragen bei Walter D3120/D4120/D4170 nach dem
  Kompendium 2024, S. B57); je Lage die erste Stelle mit vollem Vorschub, die überlappenden mit 70 %
  (Eigenschaft „VorschubUeberlappt“); ohne Vorbohren; im Werkzeugvorschlag „Tauchfräsen“ dabei.
- *Korrektur (0.333.1):* **Bohrfräsen geklärt** (Manuel: „man muss klären wie die bohrfräsen
  definieren“): bei Herstellern eine Eigenschaft von Fräsern (helikal ins Volle, Ø-Fenster), bei
  Wendeplattenbohrern statt dessen Bohrverwendungen (Brillenbohrung, schräg, Querbohrung …). Format:
  `helix_d_min/max`, `zirkularfraesen`, `rampenwinkel_max`, `bohrverwendung`; der Vorschlag heißt
  „Helikal ins Volle“ und nimmt Fräser; der Hoffmann-Sammler zählt „Zirkularfräsen“ nicht mehr als
  Bohrfräsen. Frage 2 neu: Tauchfräsen auch mit dem Wendeplattenbohrer (Brillenbohrung)?
- *Neu (0.333.0):* **Konturprogrammierung mit Radiuskorrektur** (Plan C3b Stufe 2; Manuel,
  2026-10-31: „1.b“): Haken „Radiuskorrektur der Steuerung (G41/G42)“ an „Kontur“ und „Schlichten
  danach“, aus vorbelegt. Der Schlichtkreis trägt je Satz die Kontur des Teils (`kontur_bahn.
  _korrektur`: jedes Stück um r zum Material zurück, Bögen konzentrisch, Außenecken scharf, an einer
  Innenecke enger als der Fräser der Schnitt der Wände – nie die kleine Rundung); der Postprozessor
  des Addons schreibt ihn mit G41/G42 (Siemens, LinuxCNC: „G41“; Fanuc, Haas: „G41 D{t}“) von der
  Einfahrstelle auf den ersten Konturpunkt, die Kontur, G40 zum Ende des Ausfahrens. Die Bahn im
  Addon bleibt die Mitte (Vorschau, Materialstand, Prüfen unverändert); GRBL, Heidenhain (noch),
  offene Konturen, Kreise, die über die Wendel eintauchen: die Mitte wie bisher. Offen: die
  Korrektur durch den Messzyklus selbst (Siemens S_KNUM1/S_TNAME ohne Werkzeugverwaltung, Renishaw
  T – welches Register; Heidenhain Q330, dort fehlt noch RL/RR).
- *Korrektur (0.332.2):* Ohne Taster sagt die **Meldung am Halt** das Sollmaß: „Messstopp: Tasche
  59,4 × 39,4 mm ±0,02 messen, dann NC-Start“ (Siemens MSG, LinuxCNC MSG; ASCII: ± als „+-“).
- *Korrektur (0.332.1):* Das **Einrichtblatt** schreibt beim Messstopp mit Merkmal in die Spalte
  der Werte „messen: Tasche 59,4 × 39,4 mm ±0,02“ – das Sollmaß nach dem Gang davor, auch zum
  Messen von Hand (`messen.text`, gemeinsam mit dem Fenster „Weiter bearbeiten“).
- *Neu (0.332.0):* **Aufmaß-Stufen in „Weiter bearbeiten“** (Manuel: „3 mm aufmass beim schruppen …
  schlichten auf 2mm … nochmal … auf 1 mm … jedes mal dazwischen messschritte“ – „sehr wichtig“):
  Feld „Aufmaß dieses Gangs“, vorgeschlagen 1 mm weniger als die Operation davor (nicht unter 0);
  die Strategien des Schritts (Schruppen oder Schlichten) bekommen es eingetragen. Zusammen mit dem
  Messstopp (mit Taster: Messen) ist das die Folge schruppen – messen – schlichten auf 2 – messen …
![Womit weiter](bilder/beta/4_womit_weiter.png)
- *Korrektur (0.331.7):* Halter-Katalog **640 Reihen, 6320 Größen** – der HAIMER-Abruf ist durch
  (alle Aufnahmen bis BT mit Plananlage). Hilfe „Programm schreiben“: Vorlage für die Messzyklen
  der älteren 840D ohne Operate (Variablen vor dem Aufruf, `_KNUM=0`, `_CBIT[2]=1`). Gegenprobe:
  33 Szenarien des Assistenten mit dem Block „Tauchfräsen“ grün.
- *Korrektur (0.331.6):* Hoffmann-Bohrer **6506 Größen** (vorher 2742; 80 von 225 Reihen
  vollständig aus dem langsamen Lauf) – die Werkzeugkiste hat jetzt 47 573 Größen.
- *Korrektur (0.331.5):* Auch der Messstopp von „Schlichten danach“ (gewohnter Assistent) trägt das
  Messmerkmal der gewählten Flächen (Soll mit dem Wand-Aufmaß des Räumens) – mit Taster misst er.
  Die Erkennung ist strenger: jede Wand muss auf dem Rand des Rechtecks liegen (zwei Taschen
  nebeneinander ergaben sonst ein Rechteck über beide).
- *Korrektur (0.331.4):* **Tauchfräsen mit Vorbohren** (Manuel zum Bild: „Stelle 1 in der Mitte
  (dort vorgebohrt)“): Haken „In der Mitte vorbohren“, vorbelegt an – der größte Bohrer im Magazin,
  der nicht größer ist als der Fräser, bohrt an der ersten Stelle jeder Tasche bis auf den Boden
  (FreeCADs Bohren vor dem Tauchfräsen); um einen Zapfen nicht. Szenario `szenario_tauchfraesen`.
- *Korrektur (0.331.3):* „Werkzeuge für diese Tasche“ nennt auch **Tauchfräser** (laut Hersteller
  tauchend, bis zum freien Kreis) – am Beta-Testteil Seco R217.79 Ø 32 und Ø 25, Garant 202004 Ø 20.
- *Korrektur (0.331.2):* „Weiter bearbeiten“ zeigt unter „Messstopp davor“, was gemessen wird
  („Der Taster T99 misst Tasche 59,4 × 39,4 mm (±0,02 mm)“) oder warum es hält (keine Tasche/
  Bohrung/kein Zapfen, kein Zyklus für die Steuerung); dazu das Feld „Messtaster T“, gemerkt am
  Postprozessor der Maschine. Das Fenster ist breiter (die Sätze waren unten abgeschnitten). Neue
  Frage 1 (Stufe 2: wie die Radiuskorrektur an die Maschine soll).
![Womit weiter](bilder/beta/4_womit_weiter.png)
- *Korrektur (0.331.1):* Halter-Katalog **598 Reihen, 6075 Größen** – HAIMER dazu bis CAT50
  (HSK-E, Capto/PSC, CAT, SK40 …); der Abruf läuft weiter.
- *Neu (0.331.0):* **Messprogramme, Stufe 1** (Plan C3b; Manuel: „willst du auch messprogramme
  einbauen .. wär natürlich cool“): Ist am Postprozessor ein Messtaster (T-Nummer) eingetragen,
  misst der Messstopp aus „Weiter bearbeiten“ Tasche, Zapfen, Bohrung oder Welle mit dem Zyklus der
  Steuerung, statt zu halten – Soll nach dem Aufmaß davor, ±0,02; außerhalb hält die Steuerung.
  Vorbelegt nach den Handbüchern: Siemens CYCLE977 (Operate, Toleranz über _OVR selbst geprüft),
  Heidenhain 421–424 (Q309 = 1, Q330 = 0; klartext.py lässt `TCH PROBE` jetzt durch), Renishaw
  G65 P9812/P9814 an Fanuc und Haas. Nur prüfen, keine Korrektur (die kommt mit Stufe 2: G41/G42 im
  Verschleißmodus). Ohne Taster der Halt wie bisher. Am ersten Teil langsam prüfen.
- *Korrektur (0.330.3):* Halter-Fenster: Feld **„Spannt Ø“** (`Halter.spann_d`) – auch eigene
  Halter sagen, welchen Schaft sie spannen; die Empfehlung bietet sie nur dafür an.
- *Korrektur (0.330.2):* **Tauchfräsen auch um eine Außenkontur** (Manuel: „geht auch für ne
  ausen kontur“): getaucht wird, wo über dem Boden Rohteil und kein Teil ist (`tauchfraesen.gebiet`)
  – um einen Zapfen bis über den Rand des Rohteils, die erste Stelle außen im Freien. Der
  Messstopp aus „Weiter bearbeiten“ trägt das Messmerkmal (`(MESSEN tasche X… LX… TOL…)`, in
  Koordinaten des Jobs, Soll nach dem Aufmaß davor) – die Zyklen je Steuerung kommen als Nächstes.
- *Korrektur (0.330.1):* **Hoffmann: 24 Fräserreihen mit 489 Größen dazu** (`hoffmann_rest.json`,
  aus dem Speicher früherer Abrufe), eine Reihe vollständiger. Der Rest kommt aus einem langsamen
  Dauerlauf (`~/freecad_cam/wip/hoffmann_sammler/rest_abruf.py`: eine Seite je 15–25 s, bei Sperre
  Schluss; Manuel, 2026-10-31: „mach es einfach langsamer“) – rund 7600 Seiten, etwa 42 h.
  Vorarbeit für Messprogramme (Plan C3b): `camaddon/messen.py` erkennt Tasche, Zapfen, Bohrung,
  Welle an den gewählten Flächen (Mitte, Maße, Messhöhe, Soll nach Aufmaß).
- *Neu (0.330.0):* **Tauchfräsen** (Plan C2; Manuel zum Bild: „ja.. so ists ok“) – eigene
  Operation (`camaddon/tauchfraesen.py`): je Boden Tauchstellen von der Mitte nach außen, senkrecht
  mit Eintauchvorschub, Lagen nach der Schneidenlänge (ab der zweiten im Eilgang bis über die
  davor). Im Assistenten (alt und Beta) ein Block im Schruppen, **von sich aus aus**; angehakt ist
  das Räumen derselben Böden aus (und umgekehrt), die Kontur nimmt mit dem Materialstand, was
  an den Wänden stehen blieb. Am Beta-Testteil: Tauchfräsen + Kontur + 3D-Schruppen 2,7 min statt
  4,5 min mit Räumen. Außenkontur: *gebaut, 0.330.2*; Materialstand im Tauchen: *gebaut, 0.345.12*.
![Tauchfräsen](bilder/beta/3d_tauchfraesen.png)
- *Korrektur (0.329.1):* **Rundungen am Taschenboden von oben erreichbar** (`zugang.py`): Zylinder-
  und Kegelflächen gelten wie Freiformen auch aus einer Richtung, gegen die keine ihrer Normalen
  zeigt – vorher nur längs ihrer Achse (waagerecht, dort stehen die Wände), „Keine freie Sicht“, und
  „Alles aus dieser Aufspannung“ zeigte sie rot. Eine Rundung in einer schrägen Tasche geht weiter
  mit ihrer Tasche (_waende_zu_ihrer_tasche).
- *Neu (0.329.0):* **Empfehlung mit Haltern aus dem Katalog** – stößt der Halter an, fragt
  `empfehlung.py` außer den Normreihen je Längenbereich den schlanksten Halter des Katalogs, der
  genau den Schaft spannt (am Testblock: MAPAL ThermoChuck 3° slim, vorn Ø 17,4 statt 24 – 25 mm
  heraus). Der Satz nennt Artikelnummer und Hersteller. Neu am Halter `spann_d` (aus dem Katalog):
  ein Schrumpffutter Ø 6 wird keinem Schaft Ø 10 mehr angeboten – vorher galt jeder Halter ohne
  „Schrumpffutter Ø…“ im Namen als passend.
- *Korrektur (0.328.1):* **Halter-Katalog: 449 Reihen, 5000 Größen** (vorher 43/350) – MAPAL,
  HAIMER, SCHUNK, Kennametal, REGO-FIX, Hoffmann GARANT, Sandvik (CoroChuck 930), NIKKEN; jetzt auch
  SK30/SK50, BT30/BT50, HSK-A32…A100, HSK-E, HSK-F63, Capto C3–C8, CAT40/50. Doppelte erkennt die
  Übernahme an der Artikelnummer (sonst Reihe + Name) – vorher fielen gleich benannte Größen
  verschiedener Reihen („d6 a80“) weg. Noch offen: HAIMER HSK-E/Capto/CAT/SK40, BIG Daishowa,
  REGO-FIX powRgrip, Rest Hoffmann (Frage 3).
- *Neu (0.328.0):* **Werkzeugkiste: 1278 Reihen, 43 425 Größen** – dazu Sandvik/Seco/Walter
  (495 Reihen, 27 855 Größen aus den Gesamtkatalogen; Schnittwerte nur Seco), Hoffmann-Fräser (191)
  und -Bohrer (2742). Spannmittel 270 Reihen/1952 Größen. Die geprüften Reihen liegen im
  Zwischenspeicher neben der Werkzeugverwaltung (`werkzeugkiste_mitgeliefert.pickle`; 5,4 s → 0,06 s),
  20 s nach dem Start füllt ihn ein Faden. Hoffmann sperrt zu viele Abrufe (429) – Frage 3.
- *Neu (0.326.0):* **Werkzeugkiste mit den Katalogen der Hersteller** (Manuel, 2026-10-31: „die
  hersteller datenbank aufpumpen bis zum geht nicht mehr“): mitgeliefert jetzt 744 Reihen mit über
  12 800 Größen – Fraisa/Hufschmied, Gühring, MAPAL, Iscar/Kennametal/Tungaloy, Hoffmann-Bohrer
  (je Artikelreihe erst eine Größe), dazu `hoffmann.json`. Aufbereitet mit
  `~/freecad_cam/wip/pruefhelfer/werkzeuge_uebernehmen.py` (nur, was der Import annimmt – keine
  Dubletten, keine Warnungen beim Laden). Laden 20 s → 2,3 s (`werkzeuge(…, mit_werten=False)`,
  die Einstellungsgruppe einmal geholt); die Größen im Baum erst beim Aufklappen, Suche über
  Hersteller/Marke/Reihe. Fähigkeiten der Werkzeuge (Format 3a) seit 0.322.0. Offen: Hoffmann-Fräser,
  Sandvik/Seco/Walter, weitere Spannmittel und Halter (Sammler). 0.327.0: „Werkzeuge für diese Tasche“
  in der Beta (`werkzeugwahl.py`); Tauchfräsen als Entwurf (Frage 2). Alle Prüfdateien danach grün
  (139/139, 2026-10-31).
- *Neu (0.320.0):* **Halter und Spannmittel mit eigenem Knopf** (W-042; Manuel, 2026-10-31: „die
  halter oder aufnahmen einen eigenen knopf … genau so spannmittel ... gut vorgefüllt … wie er auf dem
  tisch aufgespannt ist ... denk dir was aus !“). „Halter und Aufnahmen …“ öffnet das Fenster „Halter“
  ohne Werkzeugverwaltung; „Spannmittel …“ hat die Sammlung (Schraubstock, Zentrischspanner, Futter,
  Pratzen, Nullpunktspannsystem, Platte) und die Aufspannung im Job (Spannmittel, Unterbau, X/Y von
  der Werkstückaufnahme, Drehung, Spanntiefe) – daraus Nullpunkt-Vorschlag, Kollision mit
  anliegenden Backen, „von unten gespannt“, Einrichtblatt. Beide mit „Katalog …“ der Hersteller
  (`camaddon/spannmittel_daten/`, `camaddon/halter_daten/`). Konzept: `docs/konzept_spannmittel.md`,
  Antworten und Plan: `docs/konzept_schritt_assistent.md`, Teil C.
- *Neu (0.315.0, Beta):* „Bearbeitung in Schritten“ (Manuel, 2026-10-30: das Fenster „zu groß
  geworden“, „Einzelschritte … einzeln abfragen“, „einen Beta-Knopf … das Alte behalten“): Haken
  „Beta-Funktionen zeigen“ in den Einstellungen → Leiste „CAM-Addon Beta“. Aufspannung → Flächen
  (Tasche nur zum Teil gewählt: „Ganze Tasche nehmen“ / „Nur diese Flächen“) → Schruppen → Löcher →
  Schlichten → Kanten, „Weiter“ erst wenn klar, „Anlegen“ ab dem Schruppen nur bis hier; „Weiter
  bearbeiten (Beta)“ am Job. Konzept und Vorschläge B1–B7: `docs/konzept_schritt_assistent.md`;
  Fragen 1–4 in `OFFENE_FRAGEN.md`. 0.316.0: B3 (Fräser in der Zeile); 0.317: „Anlegen legt an …“,
  alle angeklickten Flächen, die Ebene im Schruppen, die Ebenen-Kette in der Beta (an Manuels Teil
  „tief“ durchgespielt); 0.318.0: „Neue Aufspannung (Beta)“; 0.319.0: ohne Auswahl ist der erste Klick die Unterseite. Voller
  Lauf danach grün (135/135, 145/145 und die schweren mit dem Assistenten). **Nächster Schritt dort:** je nach
  Manuels Antworten B1/B2/B4/B5.
- *Korrektur (0.314.3, Manuels tiefe Tasche im Wochen-Build):* (1) Nullpunkt „Mitte oben“ aus dem
  genauen Hüllquader – der grobe (BoundBox ohne Netz) lag an den B-Spline-Wänden 3,32 mm zu hoch,
  Z0 so weit über dem Rohteil. (2) „Entgraten 3D“ setzt seine Endtiefe selbst (Flächen, sonst
  Rohteil unten) – FreeCADs Vorgabe aus demselben groben Quader lag über der Starttiefe („Final
  depth is above start depth“). (3) Abtrag beim Abspielen auch in einer Ebene, wo alles senkrecht
  von oben kommt (G550 „von oben“, A −90) – geprüft auf der Ebene stand das Rohteil unberührt.
  Manuels „nur Räumen“: geprüft hatte er die Ebene – der Grundjob zeigt alle vier Operationen.
  Dabei: test_schraeg_abtrag und szenario_flanke_halter erwarteten noch die Ausspannung von vor
  den Kegelstufen (40–44 bzw. 41 mm) – genau nachgemessen 34,5 mm, angepasst.
- *Korrektur (0.314.2):* „Kollision prüfen“ am Teil „tief“ weiter 110 → 85–89 s (insgesamt 167 →
  87 s), dieselben Befunde: eine schärfere Schranke an den Stirnkanten von Zylindern (Halter,
  Schaft), Kegelstufen 0,5 mm (Spezifikation Strategien 16.5, Punkt 10). Dabei gefunden und
  vermieden: Negative Werte der Schranke sind für Flanke und Empfehlung eine Tiefe im Teil.
- *Korrektur (0.314.1):* „Kollision prüfen“ am Teil „tief“ 167 → 110 s, dieselben sechs
  Befunde: Kegel des Halters in Kapsel-Stufen (höchstens 0,25 mm zu dick), bei „vielleicht ein
  Befund“ erst das feine Netz, dann OpenCascade (Spezifikation Strategien 16.5, Punkt 9).
- *Neu (0.314.0):* Vorschlichten unter dem Rand (Manuel, 2026-10-30, Frage 1: „vorschlichten“):
  Bei „Flanke grob, Spirale fertig“ schlichtet die Kugel, wo Keil + Aufmaß der Flanke mehr als
  0,4 mm sind, zuerst mit 0,1 mm Aufmaß und gröber vor (Haken am 3D-Schlichten, vorbelegt an, nur
  bei diesem Weg sichtbar). Tiefe Tasche (Kopie): bis z 70,1 (Oberkante der unteren Lage),
  29 Höhenlinien, 7,3 min – das 3D-Schlichten 34 statt 27 min. „Anlegen“ 1,0 s (Vorschlichten und
  Schlichten je in einem Nebenrechner vorab). Keine offenen Fragen mehr.
- *Gemessen, geklärt:* Die 50–60 s „Fenster allein auf einem Kern“ im Szenario am Teil „tief“
  (alter und neuer Stand gleich) sind der Aufruf `abfahren.abfahrt` des Szenarios selbst (die
  Programme der Simultan-Operationen, faulthandler-Stapel alle 2 s) – „Auf der Maschine prüfen“
  rechnet sie vorab in Nebenrechnern (`programm_im_arbeiter`). Im Assistenten steht nichts.
- *Neu (0.313.0):* Flanke „Schaft frei“ (Haken, vorbelegt an; Manuel: „kann man nicht weiter
  anstellen einfach ? und so vorschliechten oder nach schruppen ??“): in unteren Lagen weiter
  gekippt, bis der Schaft 0,1 mm Luft hat – an der tiefen Tasche meist 0,25°, höchstens 0,5°
  (mit 0,3 Aufmaß 1,25°), Keil bis 0,19/0,48 mm; „Kollision prüfen“: Schaft 0,10 statt 0 bzw.
  0,41 statt 0,01 mm. Frage 1 neu: Keil + Aufmaß in einem Gang oder vorschlichten?
- *Korrektur (0.312.8):* „Anlegen“ am Teil „tief“ 30,5 s → 0,8 s: Die Bahn unter dem Rand
  (3D-Schlichten, Restschlichten) rechnet nach der Vorschau ein Nebenrechner so, wie die
  Operation sie braucht, „Anlegen“ übernimmt sie; die Vorschau rechnet mit den Vorschüben des
  Controllers (gerundet). Voller Lauf grün.
- *Korrektur (0.311.5):* Nullpunkt aus dem Job vorbelegt an (Heidenhain aus) – Manuels „ja“ auf
  Frage 3; alle sechs offenen Fragen beantwortet.
- *Neu (0.311.0):* LinuxCNC bohrt mit „Gewindebohren synchron“ auch an der Drehmaschine Gewinde
  (G33.1 längs Z, X im Durchmesser).
- *Neu (0.310.0):* Kommentare in Großbuchstaben (Fanuc, Mazak an); Klartext ohne Sätze unter der
  letzten Stelle. Voller Lauf danach: 134/134 Prüfungen, 144/144 Szenarien grün.
- *Neu (0.309.0):* Eigene Befehle vor und nach dem Werkzeugwechsel (leer vorbelegt).
- *Neu (0.308.0):* Haken „Wörter mit Leerzeichen trennen“ (aus: rund 10 % kleinere Datei) bei
  LinuxCNC, Fanuc, Mazak, Haas, Mach, GRBL.
- *Korrektur (0.307.1):* Ein Bogen, dessen Enden gerundet gleich stünden, wird eine Gerade statt
  eines Vollkreises an der Steuerung.
- *Neu (0.307.0):* Im Einrichtblatt je Aufspannung das gespeicherte Programm („W.nc · O1234 ·
  Fanuc“).
- *Korrektur (0.306.3):* Klartext immer in ASCII; die Gegenprobe schaltet an der Platte jeden
  Haken jeder Steuerung einzeln um (0 Befunde). 0.306.2: Drehmaschine ohne Y – Y0 fällt weg.
- *Korrektur (0.306.1):* Bohren an der Drehmaschine ausgeschrieben (Siemens G81 nur im
  ISO-Modus, Fanuc-Drehmaschinen ohne G81, LinuxCNC in G18 längs Y); Gewinde dort mit Hinweis.
- *Neu (0.306.0):* Programmnummer je Job (Fanuc, Mazak „O1234“, Haas „O01234“) im Fenster
  neben der Datei.
- *Korrektur (0.305.1):* Aus einer Ebene mit CYCLE800() in eine Bearbeitung ohne Ebene (und am
  Ende): erst zum Wechselpunkt, dann die Rundachsen auf 0; Beispielliste nachgezogen; G550 mit
  2 s Hochlaufzeit. Voller Lauf nach 0.305.0: alles grün bis auf diese drei (behoben).
- *Neu (0.305.0):* Fanuc G68.2/G53.1 für 3+2 (Haken, vorbelegt aus – eine Option); Mazak und
  Haas weiter ohne Zyklus (kein G68.2 im Mazak-Handbuch, G268 nicht gesichert).
- *Neu (0.304.0):* Meldung beim Messstopp (Siemens MSG, LinuxCNC (MSG, …)); G94 im Kopf
  (0.303.1), Hinweis bei mehr als acht Ziffern an Fanuc/Mazak (0.303.2); die Gegenprobe prüft
  auch die Eilgänge.
- *Neu (0.303.0):* Heidenhain schreibt Schrauben als CC + CP IPA/IZ statt in Geraden (am
  Taster-Teil 4343 statt 8172 Sätze); Satznummern höchstens fünf Stellen (0.302.1).
- *Neu (0.302.0):* Haken „Nullpunkt aus dem Job (G54 …)“, vorbelegt aus – je Steuerung ihr
  Befehl (Siemens G505 ab dem fünften, Fanuc G54.1 P, Haas G154 P, Heidenhain Zyklus 247);
  OFFENE_FRAGEN Frage 3: vorbelegt an?
- *Neu (0.301.0):* Nächstes Werkzeug vorwählen (T2 nach T1 M6, Heidenhain TOOL DEF), Warten
  bis die Spindel läuft (G4 mit der Hochlaufzeit; an bei GRBL, LinuxCNC, Mach); jede gesetzte
  Bohrzyklus-Vorlage gilt, auch wenn eine andere leer ist.
- *Neu (0.300.0):* Haken „Gewindebohren synchron (ohne Ausgleichsfutter)“ je Steuerung (CYCLE840,
  Zyklus 206, G84 ohne M29, Mazak H0, LinuxCNC G33.1); die Gegenprobe liest jedes Programm wieder
  ein (test_postprozessor_nachfahren).
- *Neu (0.299.0):* Mazak EIA/ISO (G84.2/G84.3 mit F = Steigung, G43.4). Okuma und Brother offen:
  kein Handbuch erreichbar (Bot-Prüfung, Zertifikat).
- *Neu (0.298.0):* GRBL 1.1; der Programmkopf mit Werkzeugliste (Ø, Auskragung, ab Spindelnase,
  Halter, für welche Bearbeitungen), Sprungmarken mit Werkzeug und ANFANG – bei jeder Steuerung
  (Manuel, nachts); „ausspannen“ vor einer Empfehlung, die einen anderen Halter will; die
  Simultan-Referenzen mit 10 s Werkzeugwechsel und neuem Kopf. Räumen in der Nut nimmt seit
  0.281.20 „inseln“ (feiner gerechnet): nach dem Lastmodell (12.1) bis 1,45 ae – der Prüfstand
  nennt 6,6 ae, weil er durch die gerade geschnittene Tiefe teilt; test_nut_offen nachgezogen.
- *Neu (0.297.0):* Heidenhain: Bohrzyklen als Zyklen der TNC (200, 201, 203; Haken „Bohrzyklen der
  TNC“, vorbelegt an). Weiter mit W-041: GRBL, Okuma, Mazak, Brother; Fanuc/Haas G68.2.
- *Korrektur (0.296.1):* Gewindebohren – F war die Steigung als mm/s (M10 × 1,5: F90 statt
  F382,5), im Klartext ein Eilgang ins Loch; jetzt F = Steigung · Drehzahl, Siemens CYCLE84,
  Fanuc M29, Heidenhain Zyklus 207 (Spezifikation Steuerung 14). Weiter mit W-041.
- *Neu (0.296.0):* W-040 Werkzeugwechsel 10 s je Maschine vorbelegt (leer; am Revolver 0), der
  Assistent zählt sie in Fragen und Wettbewerb; W-039 die Frage „Reihenfolge – erst alles
  schruppen, dann schlichten?“ (Bohren, Senken, Gewinde dazwischen). Als Nächstes W-041
  Postprozessoren.
- *Neu (0.294.0–0.295.0):* „Vorschau“ neben jedem Haken; die Schneide über der Kugel geprüft
  (Spirale an Manuels Tasche: „Kollision prüfen“ meldet nichts mehr ins Teil, nur den Schaft
  0,62 mm nah); Werkzeuglänge aus dem Magazin auch im Programm; Räumen neben der Nut ohne leere
  Operation; die Flanke vor der Spirale; die Frage „erst vorbohren?“ (W-039). Manuels Antworten
  am Abend: „Erst alles schruppen, dann schlichten“ mit Bohren, Senken, Gewinde dazwischen (nächste
  Frage); Werkzeugwechselzeit je Maschine, vorbelegt 10 s (W-040); Postprozessoren: „alle !“ –
  Siemens 840D, Heidenhain TNC 640, Fanuc/Haas, weitere (W-041). Kleinkram (0,9 min Bohrzeit im
  Wettbewerb) nicht fragen: „who cares about 0.9 min“.
- *Neu (0.290.1–0.293.0):* Bohren mit mehreren Bohrern, Bohrer mit der Spitze der Sackbohrung
  (140° VHM), Senkung bis Ø 31 (größer: Fase), Meldung, wenn das Modell nicht rechnet; Nebenrechner
  als Zahl von 1 bis zu den Kernen (einmal zurück auf alle); Homag/Weeke woodWOP (MPR); die
  Vorschau von Flanke und 3D-Schlichten mit dem Magazin der Maschine; W-039 erster Schritt: die
  Frage „Wände unter dem Rand“ (Flanke fertig / Flanke grob + Spirale fertig) mit Zeiten und
  Vorschau im 3D. Erledigt (2026-10-26 nachgemessen: „Spirale fertig“ ohne Befund ins Teil). War
  offen: „Kollision prüfen“ meldete im Weg „Spirale“ an Manuels Tasche einmal
  „ins fertige Teil (Satz 57)“ – die Bahn ist im Job sauber (nachgemessen), geprüft wird das
  Umrechnen auf die Achsen der G550; danach die Frage „Vorgehen“ (W-039).
- *Neu (0.288.1–0.290.0):* „Alles aus dieser Aufspannung“ an allen sieben Taster-Teilen (Kopien)
  bis „Anlegen“: Räumen bricht mit vorgebohrten Löchern nicht mehr ab; fehlt ein Bohrer für
  Bohrungen kleiner als der Fräser, legt ihn „Bohrer Ø … anlegen“ unter „Bohrung fräsen“ an, fehlt
  ein Kegelsenker, „Kegelsenker 90° Ø … anlegen“ (DIN 335 C) unter „Nicht fertig“; weniger Kerne
  eingestellt → Hinweis, dass es länger dauert (Herbert im Forum).
- *Neu (0.287.x/0.288.0):* fehlt der Bohrer, legt ihn ein Knopf an; Vorbohren auch für die
  geschlossene Nut (je Nut der passende Bohrer); der Materialstand kennt die Löcher von „Bohren“
  wieder (in der Lochmitte blieb eine Nadel stehen). In 1.1.4 und 26.3 RC2 geprüft.
- *Neu (0.285.0/0.286.0, nach Manuels Antworten auf die Fragen 1, 4, 5):* das 3D-Schlichten unter
  dem Rand als Spirale hinab (Haken, vorbelegt an; an seiner Tasche eine Spirale über alle 79
  Höhen), Vorbohren fürs Räumen (Haken, vorbelegt an, mit Bohrer aus dem Magazin), der Name
  bleibt „CAM Addon“. Offen: Frage 6 (das Vorgehen am Anfang fragen) und Frage 7 (Spirale statt
  Flanke in zwei Lagen?).
- *Neu (0.284.0/0.284.1):* Empfehlung auch für die Flanke; an der G550 vor und nach dem Schwenk
  längs der Spindel zurück; die Flanke taucht nur ein, wo der Weg nach oben frei ist, und prüft in
  unteren Lagen den Fräser bis über die Wand; test_simultan_folge wieder grün (gemerkte Prüfsumme
  nur für echte Objekte). „Kollision prüfen“ an Manuels Tasche: 20 → 6 Befunde, nur noch
  Annäherungen – bis auf einen Hauch am Schaft von T1 in einer Ecke, während B schnell dreht: In
  der unteren Lage läuft der Schaft (so dick wie die Schneide) genau an der fertigen Wand darüber
  entlang (am Netz der Ecke gemessen, nicht beim Verdichten – ein dritter Bezug für den Schaft
  änderte nichts). Offen: Frage 5 (warnen und Werkzeug empfehlen, untere Lage dem 3D-Schlichten
  lassen oder so lassen).
0. *Zum Ausprobieren für Manuel (Nacht zum 2026-10-25):* die langen Halter (Werkzeugverwaltung →
   Halter → „Neu“: Schrumpffutter Ø 6/Ø 12 lang A 200, ER16/ER25 lang A 160, extra schlank 2–6
   A 160); an der 5-Achs-Maschine das Wegkippen in einer tiefen Kavität (A kippt nicht mehr kurz
   vor und zurück); „Rest räumen“ am C-Ring (das Fenster steht nicht mehr beim Einrichten); ein
   STL mit zwei getrennten Teilen wird ein gültiger Körper (je Teil einer); **der Geist an der
   5-Achs-Fräse** („Bearbeitung“ → „Alles aus dieser Aufspannung“ → „Anlegen“, dann die sieben
   Ebenen): Die Ebenen schruppen nur noch, was die davor gelassen haben (zusammen 12 statt
   170 min), eine Ebene ohne Arbeit geht mit „Nächste Ebene →“ weiter (P-2026-10-25-11).
1. *Erledigt (P-2026-10-24-01): Fasen (W-037)* nach Manuels Antwort auf Frage 1 – der Block
   „Fase“: angeklickt mit dem Schaftfräser in Stufen (0,05), ein Fasenfräser ihres Winkels als
   Frage mit Knopf (im Magazin vorgewählt), über „Alles aus dieser Aufspannung“ nicht – die Zeile
   darunter bietet „Fasen dazu“ an. Manuel soll es an seinem Messspitzenhalter ansehen.
2. *Neben CAM (2026-10-24, nach der Kritik der CAM-Entwickler im Discord):* Manuel bleibt
   eigenständig (Werkstatt-Addon, kein Geld, Tester willkommen). Erledigt: README sagt, was das
   Addon ist, Fehlervorlagen auf GitHub, Daten Dritter mit Quellen, Nebenrechner unter Windows und
   macOS mit Speichergrenze und Wachhund, ihre Zahl in den Einstellungen (vorgegeben alle Kerne),
   `szenario_cam_eigene_pruefungen` (TestCAMApp mit Addon: 2093 grün). Offen: Frage 1 (Name); der
   neue Startpost für beide Threads mit der Antwort auf die Discord-Kritik und Bildern je Funktion
   (`~/freecad_cam/forum/post_251026_09_startpost_neu`, Manuel: „find ich gut“, postet er) und das
   Wochen-Update (`post_251026_06_wochenupdate`); ein Fehlerbericht an CAM (TestCAMGui scheitert am
   deutschen Dezimalkomma) nur mit seinem Ja.
3. *W-029 erledigt:* Stange (P-2026-10-24-09, im Prüffenster am Ende „Fertigteil als Rohteil …“)
   und 3+2 (P-2026-10-24-19, räumlich nach allen Ebenen).
4. *W-036 Rest:* Räumen adaptiv je Lage vorausrechnen (verworfen, siehe W-036), das
   Neuberechnen beim Anlegen im Hauptprozess (die Flanke seit 0.312.7 aus der Vorschau, die
   Bahn unter dem Rand seit 0.312.8 vorab im Nebenrechner: am 5-Achs-Teil „tief“ „Anlegen“
   30,5 s → 0,8 s),
   4-Achs-Schlichten genau beim Anlegen. Gebaut am
   2026-10-24 abends: Verteilen ohne Leerlauf (P-14), Vorschau-Schruppbahn wieder übernommen (P-15),
   Wegkippen (P-23) und Plan indexiert je Versatz (P-24) auf allen Kernen – die längsten Pausen
   des Fensters beim Anlegen 5,0/5,4 s → 0,5/0,65 s. Am Geist sind die 12 echten Kerne voll
   (mehr Arbeiter bringen nichts).
5. *Frage 2 (Taschen): erledigt* – Manuel wählte B (0.281.20): Ringe und Morph-Spirale treten
   gegen Adaptiv an, die schnellere gewinnt, solange die Last hält.
6. *W-038* (`testteil5achstief`): angefangen am 2026-10-25 nach Manuels Plan (Schruppen von oben
   mit Helix/Kreisen, an den Kanten angestellt, dann die Wand mit der Kugel). Schritte 1–3 gebaut
   (0.281.21–0.281.23; Schritt 3: 3D-Schlichten „Unter dem Rand mit gekippter Kugel“, Halter und
   Schaft frei je Stelle). Mit T3 (45 mm heraus) stößt unten der Halter an – es bräuchte 64 mm;
   mit dem neuen „Schrumpffutter Ø12 · A 160 lang“ (Normreihen, 0.281.24) 29 statt 27 mm, der
   Knopf „T3 auf 30 mm ausspannen“ steht unter der Vorschau. Reicht Ausspannen nicht, empfiehlt
   der Assistent ein Paar aus Fräser und Halter, auch außerhalb des Magazins, mit „So einrichten“
   (0.281.25, `empfehlung.py`; mit T3, wie er ist: Schrumpffutter Ø12 · A 80, 33 mm heraus). Für
   die engen Ecken nennt er die Kugel (bis Ø 7) und das Restschlichten unter dem Rand (0.282.0),
   und gibt es keine, schlägt er einen Kugelfräser mit Halter vor und legt ihn an (0.283.0). Die
   Empfehlung rechnet im eigenen Auftrag nach der Vorschau (0.283.1 – bei Manuel hatte sie die
   Vorschau blockiert); unter dem Rand Ecke für Ecke, im Freien mit Freivorschub (Restschlichten
   25 → 1 min, 0.283.2); die Flanke ohne Umläufe durch Luft in der oberen Lage (64 → 48, 0.283.4).
   Danach (0.284.0–0.287.1): Empfehlung auch für die Flanke, G550-Rückzug längs der Spindel,
   Flanke an den Ecken frei, die Wand als Spirale hinab, Vorbohren fürs Räumen (an der Tasche:
   alle drei Lagen senkrecht ins Loch). Offen: Fragen 6 und 7. An der G550 legt der Grundjob nur
   noch simultane Strategien an (das „3D-Schruppen T1“ ohne Schwenk ist weg). Offen: die engen
   Ecken der Tasche (Radius kleiner als die Kugel) für eine kleinere Kugel; im Grundjob an der
   G550 ein 3D-Schlichten ganz ohne gekippte Achse (alle Kipphaken aus) prüft es nicht.

Die Aufträge vom 2026-10-18 früh (Forum-Post, Einrichtblatt mit vc/fz und Koordinatensystem,
Rohteilmaße in „Bearbeitung“, Nase/Kombination) sind erledigt (P-2026-10-18-84 … -99).

**Manuels Bilder vom 2026-10-12 spät (zu 0.259.6, Nase):**
- „das sind in version 259.6 ja noch mehr zickzack fahrten geworden“ – die Pakete saßen hinten an
  den Zeilen dicht an der Flosse (vorn verdeckt sie die breitere Nase). *Erledigt:* P-2026-10-12-165
  (Plan indexiert: je Zeile offen nach vorn, sonst quer aus der geräumten Zeile daneben – am
  Nasen-Testteil 18 → 0 Rampen), P-2026-10-12-164 (Rundum schruppen mit Flächen: 14 → 0).
- **Sein Weg für die Nase** (Bild, von oben aus dem Revolver gesehen): der Schaftfräser beginnt
  seitlich neben der Stange hinten (rot), schwenkt im Bogen an die Flosse, fährt mit dem Umfang
  an ihr entlang nach vorn und vorn hinaus (gelb) – „einfach von außen einfahren und sozusagen mit
  dem schaft plan an der flosse vorbei fahren“. Dazu **die Front**: Fräser von oben, seitlich
  neben der Stange (grün), quer in Y ganz hindurch (gelb) – „fährt im ap und mit dem ae einfach da
  plan entlang“. Dann **drehen**, dass das Dreieck zur Seite zeigt, und mit derselben Stellung
  „vorne die spitze … oben und unten fertig machen“. Das ist Auftrag 1 in seiner Form: Flanke
  (Schaft, `Schaft` in Plan indexiert gibt es für die Seiten schon – Einfahrt im Bogen von der
  Seite fehlt) und die Front quer mit dem Umfang (neu). Erst als Bild mit Zahlen zeigen.
- **Werkzeugverwaltung, rote Zeile** „„494W D6“ heißt auch T3 – gewollt (Schwesterwerkzeug)?“ –
  Manuel: „was heißt hier t3 ?? versteh die rote ansage da unten nicht“. Gemeint: T4 (Ø 4, beim
  Kopieren von T3 entstanden) trägt denselben Namen wie T3 (Ø 6). Klarer sagen, etwa: „Diesen Namen
  hat schon T3 (Ø 6) – der Name passt nicht zu Ø 4. Umbenennen, oder ist es dasselbe Werkzeug
  zweimal im Magazin?“ – und den Widerspruch Name „D6“ ↔ Ø 4 selbst erkennen. *Erledigt:*
  P-2026-10-12-166 („Diesen Namen hat schon T3 (…)“, dazu „nennt einen anderen Durchmesser“).

**Manuels Ring-Teil (2026-10-12, 19:46, mit drei Bildern):** `~/freecad_cam/testteile/4_achs_planbearbeitung_testteil.FCStd`
– ein Ring Ø 65 × 8 mm (PartDesign: drei Segmente mit Schlitzen bis zur Bohrung, je eine Bohrung,
Ringnuten), Job „Body – 4 Achsen“: Stange Ø 70 von z −86,5 bis 1 (das Teil z −8 … 0), T4 Ø 4,
„Rundum schruppen“ 9 Lagen, 26.098 Befehle. Manuel: „ich wollte das teil eigentlich normal fräsen …
aber da es rund ist .. sagt mir der assistent .. hey das wird auf der 4 achs maschine bearbeitet ..
hab ich zwar nicht verstanden“; „warum fährt der da in der luft ??? warum in dem bauteil … komplette
anarchie“; „die nuten in dem bauteil werden garnicht bearbeitet face 28 face 6 face 17“. Zu tun
(nach den Werkzeugwegen, Manuel: „aufschreiben, erstmal weitermachen“):
- Der Assistent: Eine flache runde Scheibe (dünn längs, die Flächen stirnseitig) ist kein Teil für
  „Rundum“ – 3-Achs von vorn vorschlagen (oder beide, mit dem Grund in einem Satz).
  *Teilweise erledigt:* Zum 4-Achs-Assistenten schickt „Bearbeitung“ nur, wenn die gewählte
  Maschine eine Drehmaschine ist (Manuel hatte damals nur die CLX550). Ein rundes Teil geht auf
  der Fräse als „Zylinder mit Aufmaß“ im Dreibackenfutter (W-021). Der Satz an der Drehmaschine
  nennt jetzt beide Wege (P-2026-10-16-31). Offen: Fräsen an der Stirnseite der Drehmaschine
  (W-016).
- Die Bahn nachstellen: wo sie durch Luft fährt (hinter dem dünnen Teil die ganze Stange bis zum
  Futter?) und wo sie ins Teil geht (Bilder: Bahnen quer durch die Mitte, durch die Schlitze zur
  Bohrung; das Werkzeug steht im Teil) – mit „Bahn prüfen“ am Teil messen, dann beheben.
  *Ins Teil – erledigt:* P-2026-10-12-170 (Schaft und Halter in der Hüllfläche; vorher bis r −17,2,
  52 mm tief bei N 19). *Luft – offen:* 7 Lagen à ~5,9 mm, über den Segmenten aber nur 2,5 mm –
  die tieferen Lagen kreisen über dem fertigen Ring, nur um in die Schlitze zu gehen („nur nötig“
  greift da nicht); Idee: Lagen, die nur noch in schmalen Bereichen fräsen, als Zeilen dort (V4)
  statt der ganzen Spirale. *Erledigt ohne Querachse:* P-2026-10-17-26/-32 (Sektoren, am Ring
  100 → 11 km); mit Querachse Frage 1 in OFFENE_FRAGEN. „Bahn prüfen“ ist am Ring blind (das
  Strahlenmodell sieht die Bohrung nicht, wie Hinterschnitte).
- Face28, Face6, Face17 (die Nuten, stirnseitig): radial nicht erreichbar – das muss gesagt werden
  (nicht still weglassen) und eine Bearbeitung von vorn angeboten werden. *Erledigt:*
  P-2026-10-17-33 (der Satz nennt sie, „„Bearbeitung“ von vorn öffnen …“ als Verweis).

**Manuel am Ring-Teil in „Bearbeitung“ (3-Achs-Fräse, 2026-10-12 ~20:00, mit Bildern) – aufschreiben:**
1. **Kreise nach unten außerhalb des Rohteils**: „du bist hier auserhalb vom rohteil ... warum
   zirkulierst du da nach unten ?!?!?!?“ – rechts neben dem Rohteil eine Helix hinab (und daneben
   dichte Zickzack-Pakete). Verdacht: die Helix aus P-2026-10-12-162/163 (Kontur/Räumen) hält das
   Freie für Material. Nachstellen am Ring (Kopie in `~/freecad_cam/testteile/…`), beheben.
   *Erledigt:* es war die Kontur (Manuels Job hat kein Räumen) – P-2026-10-12-171: am Ring
   62 → 0 Rampen, keine Helix mehr außerhalb des Rohteils; dazu P-2026-10-12-169 (Räumen am Rand).
2. **Z −30 bei der Grenze −10**: „Z1 fährt in „Kontur T4“ bis −30,00 mm, die Grenze ist −10,00 mm“ –
   Manuel: „z kann nicht in -30 fahren weil z0 sollte eigentlich tisch oberkante sein .. also wenn
   die spindelnase auf dem tisch aufliegt ist z=0 ... wird wohl vom fräser aus gerechnet bitte schau
   da bei allen maschinen nach das dies nicht der fall ist“. Prüfen: wie Z der Maschine (Grenzen,
   „Was die Bahn braucht“) gerechnet wird – Spindelnase gegen Tisch, nicht die Spitze –, an allen
   Beispielmaschinen (3-Achs-Fräse, CLX550, 5-Achs, G550).
   *Erledigt:* P-2026-10-12-173 (3-Achs- und Portalfräse), P-2026-10-16-01 (die 5-Achs-Fräsen und
   die G550; Z = 0: Nase auf dem Tisch). Offen nur noch: Manuels gespeicherte „3-Achs-Fräse“ neu
   bauen (gespeicherte Maschinen behalten ihre Gelenke). Der Entwurf lag in `~/freecad_cam/wip/fuenfachs_z_null_entwurf.diff`
   (`_fuenfachs_wege` setzt Z gebaut auf die Nasenhöhe über der Spannfläche: Tisch/Tisch 300,
   Kopf/Kopf 280, Kopf/Tisch 300, G550 500 längs der Werkzeugachse; `stellung_setzen` verschiebt
   Offset1 längs der Gelenkachse; Vorgaben Z verschoben). Nachgemessen: Teile bleiben, +Z fährt weg.
   Noch rot: `test_beispielmaschine` (G550 fährt Z auf alte Relativwerte 100/485 – auf 600/985
   umstellen) und `test_raum_bahn` (Prüfsumme der Grenzen anders, Maschinen/Stücke/Intervalle gleich –
   prüfen, ob nur Rundung, dann die Referenz neu). Manuels gespeicherte „3-Achs-Fräse“ neu bauen.
   Der Rest dieses Absatzes ist die Herleitung.
   *Ursache (nachgesehen):* Gerechnet wird mit der Werkzeuglänge ab Spindelnase (reichweite), aber
   Z = 0 jeder Bauart ist die Stellung, in der sie gebaut ist – an der 3-Achs-Fräse die Spindelnase
   130 mm über dem Tisch (`test_reichweite`: „Werkzeug 50 mm … Z1 = −80 für Z 0“), an der Portalfräse
   175 mm; die Wege im Dialog „Neue Maschine“ zählen von dort. Manuels Grenze −10 meint „Nase auf dem
   Tisch“. Umstellen: Z = 0 = Spindelnase auf der Tischoberkante (Fräsen; die Drehmaschine zählt Z
   ab der Spindelnase des Futters – eigens prüfen) – im Bau (`beispielmaschine`, die Gelenke von Z),
   in den Wegen des Dialogs (mit einem Satz, was Z 0 ist) und in den Prüfungen (`test_reichweite`,
   `test_beispielmaschine`, Szenarien); gespeicherte Maschinen behalten ihre Wege – beim Öffnen
   umrechnen oder fragen.
3. *Zusammenhang (nachgemessen):* Weil Z dort die Grenze überschreitet, gilt jede Operation als
   nicht erreichbar, und der Materialstand lässt sie aus – die Kontur nach dem Planfräsen hielt
   die Nuten für voll (47 % Luft, 1,9 m Helix durch Geräumtes). Der Z-Nullpunkt behebt beides.
   **Planfräsen fährt „km in der Luft“** (Bild: T4 Ø 4 weit über dem Teil; „Planfräsen T4“ 20 min,
   Kontur 9,1 min am kleinen Ring) – die Luftwege messen (Bahnen prüfen ohne Manuel) und beseitigen.
   *Gemessen (2026-10-16, Kopie seines Jobs, frische 3-Achs-Fräse):* Planfräsen nur 8 % Luft – die
   19 min kommen vom Einsatz „Planen“ (ap 0,4) in den 4 mm tiefen Nuten (zehn Lagen); ob dort
   Räumen oder „Nut“ schneller wäre, erst messen und mit Bild zeigen (Strategiewahl). Kontur 46 %
   Luft – *erledigt:* P-2026-10-16-02 (Materialstand je Wandzug: 8,6 → 5,5 min, 22 % Luft). Die 115 von
   1088 Wandproben mit Material (die Schlitzenden ohne Schlichtzug) – *erledigt:* P-2026-10-16-03
   (Außenecken in `ohne_flaechen`): 0 von 1088.
4. ~~**B-020** „Konnte nicht anlegen: PropertyLink does not support external object“~~ – behoben in
   P-2026-10-16-42 (nachgestellt mit einem Link auf das Teil im Dokument der Maschine; der
   Assistent arbeitet jetzt im Dokument des Teils).
5. **Das Werkzeug passt nicht in die Nuten** (gefunden 2026-10-16, Kopie seines Jobs, seine
   Werkzeugverwaltung): Die drei Nutgründe (Face6, Face17, Face28) sind 10,05 mm breit. Planfräsen
   und Räumen nehmen T1 Ø 12 – der kommt nicht hinein. Planfräsen lässt 97 % des Nutgrunds stehen
   (bis 4 mm hoch), gewinnt den Zeitvergleich aber trotzdem, ohne rote Meldung. „Passt nicht“ gibt es
   bisher nur beim Räumen geschlossener Taschen. Mit T4 Ø 4: Räumen schruppen 5,4 min,
   Planfräsen 21,9 min. Plan: je Fläche die Reichweite des Fräsers prüfen (`zielzeit._schliessung`
   auf dem Raster von `_ziel_material`). Bleibt mehr als die Hälfte unerreicht, den größten
   passenden Fräser nehmen, wie `_nutfraeser_waehlen` es bei der Nut tut, mit einem Satz dazu. Die
   Fläche gilt dann nicht als fertig (`_fertige_flaechen`). Ob das Addon den Fräser selbst wechseln
   darf, ist eine Strategiewahl: erst in `OFFENE_FRAGEN.md`, mit Bild und Zahlen.
   *Erledigt:* P-2026-10-16-05. Passt der Fräser nicht hinein, nehmen Planfräsen und Räumen den
   größten passenden und sagen es in einem Satz (Frage 1 in `OFFENE_FRAGEN.md`). Erreicht eine
   Bahn ihre Fläche nicht, steht sie rot als „Nicht fertig“ mit Anteil und tritt im Zeitvergleich
   nicht an.
6. **Der Tisch fährt durch den Ständer** (Manuel, 2026-10-16, mit Bild: „wenn man die verfahrwege
   auf ein reales mass einstellt was die beispielsweise kao ming fähren kann .. fährt der tisch
   durch den ständer .. eher uncool“): 3-Achs-Fräse mit X ±650, Y −650 … 620, Z 0 … 600. Die
   Körper von `beispielmaschine.fraesmaschine` haben feste Maße (Tisch 700 × 280, Ständer bei
   y 650). Sie müssen mit den Wegen wachsen: Tisch, Sattel, Bett, Ständer und Kopf. Mit den
   Vorgabewegen bleiben die Maße wie heute. *Erledigt für die 3-Achs-Fräse:* P-2026-10-16-04
   (an allen acht Ecken keine Überschneidung). *Nachgemessen (Wege doppelt so lang, Drehachsen
   auf 0):*
   - Tisch/Tisch: Ständer ∩ Kopfschlitten bei Y ganz hinten.
   - Kopf/Tisch: Ständer ∩ Kopfschlitten und Schwenkkopf bei Y ganz hinten, Z unten.
   - G550: Bett ∩ Tisch bei Y ganz hinten, Spindel ∩ Säule bei Z unten.
   - Portalfräse: keine Überschneidung, aber das Portal fährt über das Bett hinaus.
   - Kopf/Kopf: ohne Befund.

   Diese Bauarten müssen genauso mit den Wegen wachsen. Lagerbock ∩ Zapfen (Tisch/Tisch) und
   Gabel ∩ Zapfen (Kopf/Kopf) sind gewollt: Das sind die Lager.
   *Erledigt:* P-2026-10-16-16. Tisch/Tisch, Kopf/Tisch (fahrender Ständer) und die Portalfräse
   wachsen mit den Wegen; mit den Vorgabewegen sind alle 58 Körper gleich. Mit doppelten Wegen
   gibt es keine Überschneidung mehr außer den Lagern. Die G550 bleibt bei den Herstellerwegen
   (800/1.020/970).

**Manuels C-Ring (2026-10-16, mit vier Bildern) – aufschreiben:**
`~/freecad_cam/testteile/3_achs_c_ring_nut_testteil.FCStd`. Manuel hatte es als `fraesteil.FCStd`
gespeichert: „bitte nenn es zu irgendwas sinnvollem um“. Das Teil ist ein Ring Ø 60 × 10 mit
Bohrung Ø 30 und einem Schlitz. Oben liegt eine 5 mm tiefe Ringnut zwischen Ø 35 und Ø 55, also
10 mm breit; ihr Grund ist Face8, sie ist zum Schlitz hin offen. Job „Körper – Fräsen“, Räumen mit
T1 Ø 12.
1. **Die grüne Fläche wird nicht bearbeitet.** Face8 ist gewählt, Räumen ist angehakt („1 Lage,
   adaptiv, etwa 1 min“). Manuel: „wird die grüne fläche bearbeitet ???? neiiinnn“. Die Ursache
   ist dieselbe wie beim Ring, Punkt 5: Ø 12 passt nicht in die 10 mm breite Nut, und das wird
   nicht gesagt. Es steht nur der allgemeine Satz „Ecken und Nuten, enger als er, bleiben für
   einen kleineren“. Damit ist Punkt 5 an zwei Teilen belegt und kommt als Nächstes.
   *Teilweise erledigt:* P-2026-10-16-05. Jetzt nehmen beide T3 Ø 6. Räumen erreicht damit nur
   35 % der Nut (siehe Punkt 7) und tritt nicht an; das Planfräsen erreicht sie, aber im Zickzack.
   Richtig wird es erst mit der Bogennut (Punkt 7).
2. *Nachgemessen (2026-10-16): An runden Wänden ist der letzte Zug des Räumens exakt rund
   (Tasche Ø 40, Zapfen Ø 20). Die eckigen Züge auf Manuels Bild lagen außen im Rohteil; seit
   P-2026-10-16-12 räumt Räumen dort nicht mehr, wenn nur die Nut gewählt ist.*
   **Zickzack an den Rundungen**: „die vorschrupp bahnen sind rund .. und wenns zum fertig
   schruppen kommt ists nen eck ??? … das selbe im inneren kreis“. Beim Räumen ist der letzte Zug
   außen um Ø 60 und innen in der Bohrung Ø 30 eckig und zackig, die Züge davor sind rund.
   Verdacht: Der letzte Zug folgt dem Rand aus dem Raster statt dem Kreis. Nachstellen und messen.
3. **Durch den Schlitz weiter bis zur Mitte**: „wenn du schon in die öffnung reinfährst .. warum
   dann nicht weiter fahren ist für den fräser schonender das auf volle tiefe raus zu arbeiten als
   im kreis einzutauchen .. auch spähnevolumen technisch ists sinnvoller bis zuur mitte die D's
   noch weiter fahren und dann mit den reisen rausfahren“. Heute arbeiten D-Bögen (trochoidal) im
   Schlitz, und die Bohrung wird getrennt mit einer Helix angefahren und in Kreisen geräumt. Sein
   Weg: die D-Bögen auf voller Tiefe durch den Schlitz bis in die Bohrung weiterführen, dann die
   Bohrung von dort aus in Kreisen ausräumen, ohne eigenes Eintauchen. Das ist eine Strategiewahl,
   also erst als Bild mit Zahlen zeigen.
   Manuels Bild dazu („so meinte ich das mit der mitte rausfahren vll war der 12 fräser zu gross
   das kann sein“): D-Bögen von außen durch den Schlitz bis an die Bohrung. In der Bohrung werden
   die Bögen von der Schlitzmündung aus immer größer, bis der Kreis frei ist; die Rückwege laufen
   im Schnellvorschub quer. Unser Räumen fährt so ähnlich (adaptiv), sobald der Fräser durch den
   Schlitz passt: Am C-Ring mit Ø 6 ging es durch den Schlitz in die Bohrung. Mit Ø 12 tauchte es
   in der Mitte mit einer Helix ein. *Nachgerechnet (2026-10-16, Bild und Zahlen: Frage 4 in
   `OFFENE_FRAGEN.md`):* Räumen bis durch fährt mit Ø 8 genau seinen Weg (4,2 min, bis 2,5 ae,
   keine Rampe); heute fährt dort die Kontur (7,1 min, bis 8,1 ae, 63 mm Vollschnitt). Ob Räumen
   an durchgehenden Wänden antreten darf, ist Manuels Entscheidung.
4. **„Anlegen“ schon in Schritt 1** (Bild: „Schritt 1 von 3 – Aufspannung“, oben „Anlegen“
   klickbar): „das anlegen sollte erst frei sein wenn alle angaben gemacht worden sind“.
   *Erledigt im Assistenten „Bearbeitung“:* P-2026-10-16-09. *Nachgesehen (2026-10-16):* Der
   4-Achs-Assistent heißt in Schritt 1 schon „Weiter“ (zwei Schritte, `gui_vierachs`), „Ebene
   schwenken“ (3+2) hat nur einen Schritt und gibt OK erst mit einer gültigen Richtung frei, ein
   eigener Dreh-Assistent existiert nicht – dort ist nichts zu tun. Das
   Prüfen-Fenster des Assistenten „Bearbeitung“ bietet „Anlegen“ in jedem Schritt an. Künftig erst
   ab Schritt 3 (Flächen gewählt, Strategie angehakt), vorher grau. Der Hinweis sagt, was noch
   fehlt („Erst die Flächen wählen – Schritt 2“), so wie „Nächster Schritt als Knopf“ es verlangt:
   nie grau ohne Grund. In den anderen Assistenten (4 Achsen, 3+2, Drehen) dasselbe ansehen.
5. **Mit Aufmaß 0 schlägt er Planfräsen vor** (Bild: Aufmaß oben 0, seitlich 0, unten 6; Face8
   gewählt; angehakt „Planfräsen → 1 Lage, 23 Zeilen, etwa 1 min · 2,27 × Ziel“, Räumen
   „5,09 × Ziel“; „Ziel mit T1 Schaftfräser Ø 12: 0,2 min“). Manuel: „als vorschlag planfäsen ....
   bei 0 aufmass“. Auch hier passt Ø 12 nicht in die 10 mm breite Nut. Planfräsen gewinnt, obwohl es
   den Nutgrund nicht erreicht, und das Ziel rechnet mit einem Fräser, der gar nicht hineinkommt.
   Gehört zu Punkt 1 und zu Ring Punkt 5.
6. **Was Planfräsen ist** (Bild: die Planfräsen-Bahn mit Ø 12 an Face8 – Zickzack-Rampen außen
   an den Ecken des Rohteils und in der Mitte, nichts in der Nut). Manuel: „das sehe ich nicht als
   planfräsen an das gehört schon eher zum raeumen .. planfräsen ist auf z0 bringen würde ich
   behaupten oder seitlich eine seite auf 0 bringen .. aber das is zickzack fahren obwohl wir
   gesagt haben das ist keine sinnvolle strategie !!!“. Daraus folgt zweierlei:
   - Planfräsen tritt nur für Flächen an, die oben offen liegen: die Oberseite auf Z 0, bei 3+2
     die Seite, die zur Spindel zeigt. Einen Nut- oder Taschengrund mit Wänden ringsum räumt das
     Räumen. Absätze, die zu einer Seite offen sind, gehören wohl auch zum Räumen, aber nicht
     raten, sondern als Frage aufschreiben.
     *Erledigt für Taschen- und Nutgründe:* P-2026-10-16-13 (`hoehenfeld.eingeschlossen`: an
     mindestens drei Vierteln des Rands eine Wand). Die Absätze sind Frage 3 in
     `OFFENE_FRAGEN.md`.
   - Die Zickzack-Rampen im Planfräsen: *erledigt* P-2026-10-16-25. Beginnt eine Zeile im
     Material, taucht sie mit der Helix ein (der Kreis auf der Zeile oder um einen Radius nach
     innen versetzt, alles darin geprüft). Die Rampe gibt es nur noch, wo kein Kreis Platz hat.
     Der Entwurf in `~/freecad_cam/wip/planfraesen_helix_entwurf.diff` ist damit überholt.
7. **Zickzack in der offenen Nut** (Bild: Face8 mit kleinerem Fräser, in der ganzen Ringnut dicht
   an dicht Zickzack-Rampen mit Abhebern). Manuel: „hier haben wir wieder zickzack fahren ... in
   etwas was ne offene nut ist .. das geht garnicht .. die offene nut kann man volle tiefe mit D's
   abarbeiten .. oder beide richtungen .. also sollte generell als auswahl vorhanden sein das man
   gleich und gegenlauf fräst... und somit sozusagen wellen da rein fährt“. Daraus:
   - Eine Nut, die zu einer Seite offen ist (hier zum Schlitz), wird vom offenen Ende her auf
     voller Tiefe mit D-Bögen (trochoidal) abgearbeitet. Kein Eintauchen und keine Rampe.
   - Als Auswahl, generell: Gleichlauf, Gegenlauf oder beides. Bei „beides“ fährt das Werkzeug
     hin und zurück und ohne Leerweg, das sind Manuels „Wellen“.

   Der Block „Nut“ kennt offene Nuten, aber nur gerade Langlöcher (`nut_bahn`, `test_nut_offen`).
   Face8 nimmt er nicht an („Keine Nut gewählt“). Nachgemessen am C-Ring mit T3 Ø 6: Räumen
   überstreicht nur 35–64 % des Nutgrunds, in allen Varianten (adaptiv, Ringe). Der erlaubte
   Streifen für die Fräsermitte ist dort etwa 1,4 mm breit und zerfällt im 1-mm-Raster in Stücke.
   Das Planfräsen erreicht ihn, aber im Zickzack. Nötig ist also die Nut entlang einer gebogenen
   Mittellinie (Ringnut, Bogennut), mit D-Bögen von außen.
   Manuels Bild dazu, wie „anständige D's“ aussehen („das gelbe ist schnellvorschub .. und das
   blaue ist barbeitung und das grüne an den ecken ist einfahrt“):
   - blau, schneidend: der D-Bogen, ein Halbkreis mit geradem Rücken;
   - gelb, Schnellvorschub: zurück quer über die freie Seite;
   - grün: an den Ecken der Einfahrt ein Bogen.

   So arbeitet `nut_bahn` die gerade offene Nut schon („Bögen statt Kreisen“). Für die Ringnut
   kommt die Mittellinie als Bogen dazu: Die Bögen stehen quer zur Nut und rücken längs des Bogens
   vor.
   Dazu Manuel mit einem Bild aus einem anderen CAM (Bögen in Lagen längs der Nut: „der ist genau
   so wenig schlau“): „da wo das C offen ist seitlich volle tiefe mit D's rein fahren in die nut
   und dann die volle tiefe erstmal rausarbeiten mit D's in beide schnittrichtungen also in gleich
   und gegenlauf so das man kaum schnellvorschub hat sondarn meist schneidet .. und zum schluss zum
   schlichten kann man dann die ränder abfahren“. „Beide Richtungen“ heißt: Der nächste Bogen
   schneidet zurück, im Gegenlauf, statt quer im Schnellvorschub zurückzufahren. An der Wand geht
   es um einen Schritt vor, dann der nächste Bogen im Gleichlauf. Am Ende werden die Wände
   geschlichtet.
   *Erledigt:* P-2026-10-16-07.
   - Die Nut erkennt die Bogennut: zwei Wände als Bögen um eine Mitte, an beiden Enden offen.
   - Die Bahn wird in einer gestreckten Nut gerechnet und auf den Bogen gelegt.
   - Neu „Gleich- und Gegenlauf (Wellen)“, als Haken, angehakt: Am C-Ring braucht die Nut mit
     Ø 6 2,95 statt 3,84 min, ohne Rückweg im Schnellvorschub.
   - Draußen hinab nur, wo auch im Materialstand Luft ist. Ist der Schlitz noch voll, beginnt die
     Nut mit der Helix im Ende.

   Im Assistenten gewinnt am C-Ring jetzt die Nut (T3 Ø 6, 1,2 min). Räumen tritt nicht an, es
   erreicht nur 43 %.

**Manuel, 2026-10-16 nachmittags – aufschreiben:**
1. **Alle Strategien auf Zickzack durchsehen**: „also so generell was wir hier besprochen haben ...
   solltest du mal bei allen strategien prüfen ..das zickzack fahren is ja beängstigend“.
   Je Strategie an seinen Testteilen (3-Achs-Testteil, Ring, C-Ring, Nase, Geist) zählen: Rampen,
   Eintauchen, Rückwege im Eilgang. Die Regel aus Einfahren Punkt 4 und `spezifikation_strategien.md`
   Abschnitt 5 gilt überall: von außen aus der Luft, sonst Helix, Zickzack nur in der zu schmalen
   geschlossenen Nut. Bekannt sind Planfräsen (Rampe, wo kein Rand offen ist) und
   `schlicht_anlauf`.
   *Gezählt (P-2026-10-16-13, Prüfstandsteile, Einfahrten mit Hin und Her beim Absenken):*
   - Planfräsen: Absatz 1, Tasche 5, Bohrungen 4. Die Taschen- und Bohrungsböden nimmt es seit
     P-13 nicht mehr; am Absatz siehe Frage 3. Seit P-2026-10-16-25 sind Absatz und Tasche Helix
     statt Zickzack; nicht ins Teil, kein Rest. In den Bohrungsböden passt kein Kreis, dort
     bleiben die 4 Rampen.
   - Kontur: Tasche 6, Bohrungen 21, Platte 11. Das ist die Kontur, die eine ganze Tasche allein
     ausräumt (sie verliert dort gegen Räumen): Eine Helix ginge nur mit Vollschnitt danach.
     Offen ist, wie die Kontur dort von einer Helix aus in die erste Bahn kommt.
   - Räumen: 0.

   - Nut (Vollnut): Helix statt Zickzack, wo Platz ist (P-2026-10-16-21).

   - Rundum schruppen und Rundum schlichten an der Nase (Beispiel, neu gerechnet 2026-10-16):
     3 bzw. 1 Einfahrt nach einem Eilgang, keine mit Kehre; die beiden langen Abwärtsläufe mit
     Richtungswechsel sind das Abfahren der Nasenspitze, keine Einfahrt.

   - `schlicht_anlauf` (durchgesehen 2026-10-16): Die Rampe senkt nur um die Resthöhe + 0,1 mm
     (nach dem Schruppen meist unter 1 mm), längs des ersten Schnitts auf der Fläche. Hin und her
     fährt sie nur, wenn dieser Schnitt kürzer ist als die Rampe. Eine Helix geht auf der
     3D-Fläche nicht; so bleibt es.

   - Plan indexiert an der Nase: 0 Rampen seit P-2026-10-12-165 (die 4 von 37 aus P-161 fahren
     quer aus der geräumten Zeile daneben hinein); `test_vierachs_plan` prüft es an Face4 und
     Face6. Eine Rampe bleibt nur im geschlossenen Feld zwischen zwei Wänden, dort im Kreis hinab.

   Damit ist jede Strategie gezählt (2026-10-16). Zickzack bleibt nur, wo für einen Kreis kein
   Platz ist: Vollnut mit weniger als 0,1 R zwischen Fräser und Wand, Planfräsen in engen
   Bohrungsböden (nimmt der Assistent nicht mehr), Räumen in sehr schmalen Streifen. Dazu kommt
   die Kontur, die eine ganze Tasche allein räumt (verliert dort gegen Räumen). Die Nut auf dem Mantel (4 Achsen, `vierachs_planbahn`, Rundachse
   dreht) fährt noch ihre eigene Rampe.
2. **Das Update lädt zu viel**: „die fotos sind ja nicht im main mit dabei .. heist wenn ich addon
   update drücke .. dauert das mitlerweile ganzschön lang … bilder fürs forum usw muss da nicht
   dabei sein“. Nachgesehen: Manuels Addon kam als ZIP von GitHub (`…/archive/main.zip`, kein
   `.git`). Das sind 15,6 MB je Update, davon `beispiele` 8,9 (Nase 5,2, Geist-STL 3,3,
   Freiform-NC 2,8 unkomprimiert), `docs` 3,9, `tests` 1,0 und `camaddon` 1,3 MB.
   *Erledigt:* P-2026-10-16-08 (`.gitattributes`: was zum Laufen nicht gebraucht wird, kommt
   nicht ins ZIP).
3. **Die Besprechungen gehören nicht ins Haupt-Repository**: „unsere konversationen im repo
   [haben] nichts zusuchen … zumindest nicht im main repo .. gibts da einen alternativen weg“.
   Mit P-2026-10-16-08 landen sie nicht mehr auf den Rechnern der Nutzer, auf GitHub stehen sie
   aber weiter öffentlich, samt Verlauf. Ein eigenes privates Repository ist seine
   Entscheidung: Frage 2 in `OFFENE_FRAGEN.md`.
4. **„Anlegen“ heißt in Schritt 1 und 2 „Weiter“** (Bild, 0.260.5, Schritt 1): „auch in der 260.5
   ist der anlegen button schon anklickbar obwohl noch zwei weitere auswahl felder kommen vll
   sollte man das als "weiter" button deklarieren exakt wie den unten rechts“. Siehe C-Ring
   Punkt 4. *Erledigt:* P-2026-10-16-09 (oben „Weiter →“ bis zum letzten Schritt, dann
   „Anlegen“).
5. **„Maschine transparent“ beim Abfahren** (Bild: „Auf der Maschine prüfen“, Abfahren „Räumen
   T2“ am C-Ring; Spindel und Halter verdecken Teil und Bahn): „hier kann man nichs sehen oder
   erkennen .. waäre gut wenn man einen hacken macht mit "maschine transparent"“. Ein Haken neben
   „Bahn“ und „Teil“, der die Körper der Maschine (Spindel, Kopf, Tisch, Spannmittel)
   durchsichtig macht. Dazu: „vll maschine ausblenden ... also beides .. transparent und
   ausblenden so das nur das werkzeug mit halter zu sehen ist“. *Erledigt:* P-2026-10-16-10
   (Auswahl „Maschine zeigen / durchsichtig / ausblenden“ unter den Abspielknöpfen, gemerkt).
6. **Beispiele: alle im Repository, im Update wählbar** (Antwort auf Frage 3): „ich finde es
   sollten alle testteile im repo vorhanden sein ja ... allerdings solte der benutzer auch
   irgendwie die möglichkeit haben sie nicht zu laden .. vll kann man "mit beispiel datein" oder
   "ohne beispiel dateien" ... (maschinen sind immer dabei geht nur um die dateien wie C-ring und
   die von dir aufgeführen .. )“. Plan:
   - C-Ring und Ring kommen nach `beispiele/`; das 5-Achs-Ausweichteil erst, wenn Manuel es fertig
     meldet.
   - `beispiele/` per `export-ignore` aus dem Update-ZIP nehmen.
   - Im Addon ein Befehl „Beispiele laden …“, der sie auf Wunsch von GitHub holt (in einen
     eigenen Ordner, mit Größe vorher).
   - Die Maschinen entstehen im Code und sind immer dabei.

   *Erledigt:* P-2026-10-16-14.
   - Das Update-ZIP ist 1,7 MB groß (vorher 15,6).
   - Die 36 Beispieldateien (13,3 MB, darunter C-Ring und Ring) holt „Beispiele laden …“ nach
     `…/CamAddon/beispiele`, mit Größe, Prüfsumme und „schon da“.
7. **Nur was angeklickt ist, wird bearbeitet** (Bilder: C-Ring, nur Face8 gewählt; die Bahn
   räumt auch außen um den Ring, die Bohrung und den Schlitz; in der Nut kleine Zickzack-Stücke):
   „ich hatte nur den inneren ring ausgewählt warum wird ausenrum alles gefahren und in der mitte
   ich wollte doch nur die nut bearbeitet haben .. da wo eh frei ist druchzufahen ist kein
   problem .. nur das andere muss ja erstmal garnicht sein vll will ich das mit einem anderen
   fräser machen … die nut finde ich so gut so sollte auch wirklich nur die nut bearbeitet
   werden“. Und zur Auswahl (Bild: der Außenmantel grün): „wenn ich den matel haben will ist das
   meine auswahl“; mit Außenmantel, Bohrung und Schlitzwänden grün: „und das wenn ich ausen alles
   bearbeiten will .. also da is halt ausen und innen zu bearbeiten alles was ausgeählt ist“.
   *Nachgestellt (P-2026-10-16-15):*
   - Mit diesen Wänden fuhr die Kontur außen herum, die Bohrung aber still gar nicht. Der Schlitz
     ist außen 11,7 mm breit, Ø 12 mit Aufmaß kommt nicht durch, und von den zwei Schleifen des
     Versatzes blieb nur die äußere.
   - Jetzt fährt sie beide, jede von außen zur Wand. Am Prüfstand Rest 0, nichts ins Teil.
   - Die Last ist hoch (bis 7,8 ae), wie bei jeder Kontur, die eine Tasche allein ausräumt. Das
     gehört zum Zickzack-Punkt der Kontur.
   Daraus:
   - Ein gewählter Boden (Nut, Tasche, Absatz) heißt: das Material über ihm, nicht die ganze
     Ebene bis zum Rand des Rohteils.
   - Außen herum, die Bohrung, der Schlitz: nur, wenn ihre Flächen angeklickt sind (der Mantel
     für außen).
   - Durchfahren, wo schon Luft ist, darf jede Bahn.

   Heute räumt das Räumen eine offene Fläche vom Rand des Rohteils her (`raeumen_bahn`, Variante
   „rohteil“/adaptiv). Das muss auf das Gebiet über den gewählten Flächen begrenzt werden.
   Nachstellen, welcher Block bei ihm lief (Räumen neben der Nut?).
   *Erledigt fürs Räumen:* P-2026-10-16-12. Eine gewählte Fläche unter der Oberseite wird nur
   über ihrem Umriss geräumt (einen Fräserradius darüber hinaus), durch Luft nur, soweit sie mit
   der Fläche zusammenhängt. Am C-Ring: 0 Punkte außen, 0 in der Bohrung (vorher alles bis zum
   Rand des Rohteils). Bei ihm lief „Räumen T2“; seine Werkzeugverwaltung (27.1) hat T1 Ø 12 und
   T2 Ø 6. Planfräsen und Kontur sind noch nicht so durchgesehen.
   Zum Zickzack in der Nut („warum ? fahr doch einfach nen kreis“): Ist die Nut im Quader zu,
   fräst ein Fräser, der kaum schmaler ist als sie (`verfahren` → „vollnut“), mit der
   Zickzack-Rampe. Stattdessen am Ende mit der Helix (Kreis) hinab, dann geradeaus.
   *Erledigt:* P-2026-10-16-21. Nachgemessen am C-Ring (Beispiel, Face8): Mit Ø 6 ist es das
   Räumen – im 1,4 mm breiten Streifen für die Fräsermitte zerfällt der Raster in kleine Ringe,
   jeder mit einer Rampe rundum (13), das sieht aus wie Zickzack. Dort gewinnt seit P-07 die Nut
   (D-Bögen, ohne Rampe). Mit Ø 8 bis 9 und vollem Schlitz ist es die Vollnut: Sie taucht jetzt je
   Lage am Ende mit der Helix ein und fährt dann geradeaus (am C-Ring im Quader mit Ø 13,6:
   1,47 statt 1,77 min). Zickzack nur noch, wo zwischen Fräser und Wand weniger als 0,1 R Platz
   ist.

**Aufträge aus Manuels Antworten vom 2026-10-12 abends** (zu den Fragen 16–20; in dieser Reihenfolge):
1. **Die Nase zuerst mit dem Schaftfräser Ø 12** (Frage 18, Manuel: „die nase … wenn man sie … nach
   unten dreht, so dass die fläche der nase zum fräserboden schaut … einfach bearbeiten indem man mit
   einem schaftfräser dort entlang fährt … VOR dem schruppen … vll sogar ohne aufmass“): „Plan
   indexiert“ als erste Operation, „Rundum schruppen“ und „Rundum schlichten“ wissen, was schon weg
   ist (Materialstand), die Kugel fährt dort im Freivorschub drüber und nimmt oben nur die Gerade.
   Die Seiten des Dreiecks so stellen, dass sie parallel zum Schaft stehen, und **mit der ganzen
   Schneide von vorn hineinfahren** (volles ap und ae, „wie wenn es im schraubstock gespannt wäre
   senkrecht“) – nicht im Zickzack eintauchen („da sie die schneide sehr schnell kaputt machen“).
2. **Plan indexiert fräste nur bis zur Mitte, nicht bis zur Nase** (Frage 19, Manuel: „beim
   planindexieren hat der schaftfräser nur bis zu mitte gearbeitet nicht bis zur nase“) – nachstellen
   und beheben. *Nachgemessen (2026-10-12 abends):* im Beispiel-Job (`testteil_4achs_nase.FCStd`,
   T1 Ø 12, 22,2 / 5,4 / 0,3) deckt die Bahn Face4 und Face6 (die Seiten, quer bis ±42,7) und Face8
   (zur Mitte, unter der Drehmitte) ganz ab, Zeilen wie Stiche. Nicht nachgestellt – braucht Manuels
   Job oder ein Bild, wenn es wieder vorkommt (Face8 kommt nur dazu, wenn der Weg vor ihr frei ist,
   `zur_achse`).
   **Manuels Bild dazu (2026-10-12, 19:10):** [nase_plan_zickzack_manuel.png](bilder/vorschlaege/nase_plan_zickzack_manuel.png)
   – „Plan indexiert“ und „Rundum schruppen“ an der Nase: An der Dreiecksfläche (Seite der Nase)
   fahren die Zeilen im Zickzack ein (die Rampe mit dem Eintauchwinkel, weil die Zeile im Material
   beginnt) und kommen nicht bis an die Fläche der Nase – „was kompletter blödsinn ist für was
   ?!?!? … einfach auf volle tiefe ap fahren und an der planfläche entlang fahren … da brauch ich
   kein zickzack fahren … und meine planschneide kaputt machen“. Also: von der freien Seite (vor
   der Stange) mit vollem ap hinein und an der Fläche entlang, bis an die Nase; keine Rampe, wo die
   Zeile aus der Luft kommen kann. Das ist Auftrag 1. *Erledigt für das Einfahren:* P-2026-10-12-161
   (nach dem Schruppen keine Rampe mehr, von der Stange 4 von 37 – davor steht die Nase).
3. **Vorschlichten** (Frage 17, Manuel: „warum kann die nicht einfach die bereiche die sie beim
   fertig schlichten viel nehmen würde vorher auf 0.3mm aufmass runter fahren“): nur dort, wo die
   Kugel beim Schlichten viel nähme, vorher mit der Kugel auf 0,3 mm Aufmaß – mit den schnellsten
   Wegen (Spiralrampen, D's in Werkzeug-Z …), nicht die ganze Spirale. Kein kleinerer Fräser als die
   Kugel („quatsch … man muss sich mit der kugel die schnellsten strategien zusammen suchen“). An
   der Nase erledigt das Punkt 1.
4. **Einfahren überarbeiten:** „generell … das die entwickelten einfahr strategien nicht die besten
   sind … irgendwie ist da viel zickzack fahren wo keins hin muss“; die Regel steht in
   `spezifikation_strategien.md`, Abschnitt 5 (von außen aus der Luft → Helix → Zickzack nur in der
   zu schmalen geschlossenen Nut). Manuel: „warum nutzt du es dann überall ??“ – die Rampe
   (`vierachs_bahn._rampe`) ist der Einstieg überall, wo eine Bahn im Material beginnt. Noch
   durchzusehen, je mit Zählung an seinen Testteilen (3-Achs-Testteil, Nase, Geist):
   ~~`kontur_bahn._rampe` (Kontur)~~ (Helix, P-2026-10-12-162), ~~`raeumen_bahn` (Ringe/Stiche über `kontur_bahn._rampe`)~~ (Helix, P-2026-10-12-163),
   ~~`planfraesen_bahn` (Rampe, wo kein Rand offen ist)~~ (Helix, P-2026-10-16-25), ~~`vierachs_bahn` (Rundum schruppen zwischen
   gewählten Flächen)~~ (von vorn aus der Luft, P-2026-10-12-164), ~~`vierachs_planbahn` (die 4 übrigen vor der Nase: von der Seite statt von
   vorn)~~ (P-2026-10-12-165), `schlicht_anlauf`. Bleiben darf sie nur in `nut_bahn` (geschlossene Nut, zu schmal für
   eine Helix); überall sonst erst „von außen in der Luft“, dann Helix (`bohrung_bahn._helix` gibt
   es schon).
5. ~~**Einrichtblatt für jede Bearbeitung** (W-019, Frage 16)~~ (P-2026-10-16-20, Rest siehe
   Wunschliste) und **bewegliche Spannmittel** (W-020) – siehe Wunschliste.
6. **„Kollision prüfen“ am Geist braucht über 12 GB** (2026-10-12 abends, 18:58): Geist auf der
   Beispiel-Drehmaschine (Szenario-Werte, 392.634 Stationen) – der Kernel beendete den Lauf an seiner
   12-GB-Grenze (Popup bei Manuel). Speicher der Kollision mit STL-Teil und Pool nachmessen und
   begrenzen (Speicherwächter, `kollision_parallel`); danach die Gegenprobe zu P-160: ob der Fräser
   unter den Armen wirklich nicht ins Teil geht. Der Sprung ans Ende steht jetzt 0,25 statt 1,5 s.
   *Nachgemessen 2026-10-18 (P-73, P-74):* Die Messungen damals liefen mit axial gespanntem
   Werkzeug (Erinnerung „Kollision messen mit Job-Bibliothek“) – der Halter durchdrang das Teil
   überall, und `_abstand_stl` gab dann Tausende Dreiecke auf einmal an OpenCascade (bis 5 min für
   drei Stationen). Jetzt hört es bei Berührung auf und rechnet in Stücken. Richtig gespannt (VDI30
   radial) am Geist des Szenarios: 9,3 min, Speicher in einer 16-GB-Grenze; Befunde nur zu den
   Haltern (der Job des Szenarios ist ohne Halter gerechnet). Gegenprobe zu P-160 (Fräser unter den
   Armen): Schneide und Schaft von T1 und T2 berühren das Teil an keiner der 381 711 Stationen –
   erledigt. Mit dem Halter in der Werkzeugverwaltung angelegt (VDI30 radial): an der Spindel
   nichts mehr; der Assistent sagt gelb „T2 … bräuchte mindestens 33 mm“ (ohne den Kopf des
   gewinkelten Halters), „Kollision prüfen“ mit dem Kopf 38 mm – vorn am Kopf des Geists.
Frage 20 (Bereiche an einem STL wählen) entfällt: Ein STL wird immer rundum bearbeitet, angeklickt wird
nur, wie es liegt (Manuel: „klar soll das immer rundum bearbeitet werden is ja ne stl“).

**Aufträge aus Manuels Antworten vom 2026-10-11 morgens** (Verlauf P-2026-10-11-30; Reihenfolge so
abgearbeitet):
1. ~~**Abtrag im Abspieler auch mit schrägem Werkzeug** (Flanke, 3+2, simultan).~~ Erledigt:
   P-2026-10-11-32 (Höhenfeld – Hinterschnitte zeigt es nicht).
2. ~~**Flanke: der Halter darf nicht ins Teil**~~ – erledigt im Assistenten: P-2026-10-11-33
   (rot mit „mindestens … mm“; anders anstellen hilft bei der Flanke nicht). Die Bahn der Flanke
   rechnet ihre Prüfungen auf den Nebenrechnern: am Kegel 15,5 → 2,7 s (P-2026-10-11-34).
3. **Kollision (Frage 7):** ~~im Abspieler an der Kollision anhalten, Knopf „Zur nächsten
   Kollision“~~ (P-2026-10-11-35); ~~klare Meldung, wenn die Ausspannlänge nicht reicht~~
   („bräuchte mindestens … mm“ im Befund, P-2026-10-11-38; an der Flanke P-2026-10-11-33; im
   4-Achs-Assistenten schon vor dem Anlegen, P-2026-10-11-51; „T1 auf … mm ausspannen“ als Verweis
   im 4-Achs-Assistenten, im Prüffenster und an der Flanke im 3-Achs-Assistenten,
   P-2026-10-11-63 bis -65). Offen: die Bahn weicht aus
   (Anstellung, Y), wo die Form des Teils bleibt – am Nasen-Testteil hilft das nicht (ER32 Ø 50 über
   einer 20 mm breiten Nase, zu kurz eingespannt); die Maschine selbst (Kopf, Revolver) beim Rechnen
   der Bahn.
4. **Querachse nur, wo nötig (Frage 9):** „C dreht nicht zurück“ (P-2026-10-11-37) – die
   Werkzeugachse quer nur, soweit C weiterdreht; am Testteil 187,5 → 177,8 min, keine Umkehr mehr.
   Dasselbe für „Rundum schruppen“ mit der Querachse (Frage 11, Manuel 2026-10-11: „als option
   anbieten … wens ruhiger wird ists gut“): Haken, vorbelegt an – erledigt, P-2026-10-11-47.
5. **Rest nach dem Schruppen (Frage 8)** im Assistenten melden und mehr anbieten: an schrägen
   Wänden zusätzlich in Z abzeilen (Schaftfräser) oder dort am Umfang mit kleinerer Steigung.
   Nachgerechnet (Voxel): die halbe Steigung überall kostet 14 min und nimmt der Kugel nur 10 %.
   Die „408 mm³ je mm an der Nase“ vom Morgen waren ein Messfehler (Weg ohne Y); richtig: höchstens
   4 mm³ je mm, mehr als 1 auf 2,6 von 100 m (P-2026-10-11-44). ~~Die Meldung im Assistenten~~
   steht (P-2026-10-11-44: „Rest für die Kugel …“, gelb ab 4 × Aufmaß × Schrittweite). ~~Die
   Abhilfen als Knopf~~ – gemessen (Voxel, Nase, Querachse, Zustellung 22,2): die halbe Steigung
   15,4 → 29,6 min Schruppen, die Kugel nimmt 12,1 → 10,8 cm³; Zustellung 5 mm 65,4 min, 10,0 cm³;
   der Rest bleibt überall höchstens 4 mm² im Querschnitt. Lohnt nicht als Knopf; die Zustellung
   stellt Manuel schon selbst.
6. **Nase mit dem Schaftfräser (Frage 5):** C so, dass Face8 (zur Mitte) quer zum Fräser steht,
   mit Y abzeilen (X auch unter 0, soweit die Maschine fährt); die Seiten Face4/Face6 mit dem
   Schaftfräser (Plan indexiert oder angestellt mit dem Schaft); die Kugel nur noch Face9 – Bild
   mit Zahlen als Frage 10 (187,5 → 159,3 min). Vorgebaut: „Plan indexiert“ mit `zur_achse`
   (P-2026-10-11-42), im Voxelmodell kein Schnitt ins Teil. **Manuels Antwort (11.10.):** der
   Schruppfräser macht es – die Nase dreht sich so, dass seine Unterkante parallel zu Face8 steht,
   den Rest macht die Kugel rundum; für die Seiten **beide Varianten** anbieten (Stirn wie „Plan
   indexiert“, angestellt mit dem Schaft); X unter 0 ist keine Frage – die Grenze kommt aus der
   Maschine, mit Halter und Werkzeug gerechnet (vom VDI-Halter aus etwa 200 mm ins Minus).
   Erledigt mit der Stirn: P-2026-10-11-48 (rundum vorbelegt, Schruppfräser, Face8 dabei); die
   Seiten mit dem Schaft als Haken (vorbelegt aus – Manuels T1 reicht mit 26 mm Schneide dort
   nicht): P-2026-10-11-49.
7. ~~**Magazin ohne Maschine** sagt das im Fenster (legros).~~ Erledigt: P-2026-10-11-31.
Frage 6 erledigt: Schrittweite aus der Kammhöhe (Vorgabe 0,02 mm), Spalte „ae max“ (P-2026-10-11-40).
Frage 12 erledigt (Manuel, 11.10. abends: (c), angehoben im Freivorschub): die Spirale mit Y rundum, über den Flächen von „Plan indexiert“ 2 mm höher im Freivorschub (P-2026-10-11-86; Nase 162,4 min, Zeilen 157,8, rundum 179,9).

**Die Nacht vom 2026-10-10 auf den 11.** (Manuel: „schau dir die Werkzeugwege nochmal genau an
und deren Generation … auch die Geschichte mit dem Mehrkern-Arbeiten bitte nochmal verbessern“),
an seinem zweiten 4-Achs-Testteil (`beispiele/testteil_4achs_nase.FCStd`, CLX550, seine Werkzeuge
aus RC1) und dem 3-Achs-Testteil, P-2026-10-10-55 bis P-2026-10-11-29 (0.213.8 → 0.213.37):
- **Bahnen:** Rundum schlichten und schruppen mit der Querachse fahren durchs Freie mit dem
  Freivorschub (-56, 11-04); die Meldung „Rest über der Bahn“ misst mit der Querachse dort, wo
  die Kugel steht (-58: 25,3 statt 47,6 mm). **In 3D nachgerechnet (11-27):** freie Läufe des
  Schlichtens schnitten vorne an der Platte Material (das Restmodell sieht die Ecken nicht, die
  das Schruppen dort stehen lässt) – jetzt schnell nur außerhalb der Stange; Schlichten T2 mit
  Querachse 193,6 → 187,5 min statt → 172,2. Prüfung mit Voxeln in `test_vierachs_frei`.
- **Alle Kerne:** Nebenrechner verteilen selbst weiter (Unteraufträge über den Pool der
  Oberfläche, 11-07) – die Vorschau im 4-Achs-Assistenten Schruppen 3,5 → 1,1–1,8 s,
  Schlichten 3,5 → 0,6–1,4 s; die Arbeiter starten und laden beim Öffnen des Assistenten (11-13),
  die Dokumentkopie wird nur nach einer Änderung neu gespeichert (11-08: 0,44 s weniger
  Stillstand je Eingabe); weitere Rechnungen auf den Nebenrechnern: Hüllfläche je Winkel, Rest
  nach dem Schruppen (11-09).
- **Schneller, Ergebnis gleich (bitgleich nachgeprüft):** Neuberechnen beider 4-Achs-Operationen
  22,7 → 5,8 s ohne Fenster, in der Oberfläche 9,5 → 6,2 s (-57, -62, 11-09); Kollision mit seinen
  Haltern 243 → 162 s (-59, -63, 11-10: jedes Dreieck einmal); Prüffenster 13–16 → 6,5 s (-60,
  11-01, 11-05, 11-11, 11-12, 11-26); 3-Achs-Räumen −13 s Rechenzeit (11-02); Programm
  speichern (Siemens, 236 000 Sätze) 3,4 → 2,3 s (11-28), seit P-2026-10-11-50 auf einem
  Nebenrechner: das Fenster steht höchstens 0,2 s.
- **Kein Lag im 3-Achs-Assistenten mehr (11-15, 11-16, 11-23 bis 11-25, 11-29):** Die Vorschau rechnet
  nach einer Eingabe Block für Block, dazwischen nimmt das Fenster Klicks an; Räumen, Planfräsen,
  Kontur, 3D-Schruppen, Restschruppen und 3D-Schlichten rechnen in Nebenrechnern. Am Testteil stand das Fenster 4,0 und 10,4 s
  am Stück, jetzt höchstens 0,8 s (im Fenster 2,2 statt 12,3 s gerechnet).
- **Offen für Manuel:** Fragen 5–9 in `OFFENE_FRAGEN.md` (ebene Flächen mit dem Schaftfräser,
  Schrittweite des Schafts, der Halter stößt ans Teil, Rest vor dem Schlichten, C dreht zurück).
- **Nicht geschafft:** ~~das Prüffenster im Hintergrund~~ (P-2026-10-11-41: im Takt, höchstens 0,5 s am Stück), Hebel 3 (Varianten
  des 5-Achs-Vergleichs parallel); im 3-Achs-Assistenten rechnen nur noch die kleinen Strategien
  im Fenster (je unter 1 s) – Flanke, Restschlichten und 3D-Schlichten mit Wegkippen seit
  P-2026-10-11-53 im Hintergrund.

**Die Nacht vom 2026-10-03 auf den 04.** (Manuel: „bau weiter, fang von mir aus mit
5-Achs-Strategien an … mach einfach weiter, bis ich guten Morgen sage“): 3+2 durchgängig
(P-2026-10-03-36 bis -57, 0.154.0 → 0.158.4) – Ebene aus Fläche, Bohrungswand oder Winkeln,
Knopf im Assistenten, Programm mit der gewählten Maschine (Siemens CYCLE800, sonst gerechnet),
Bohren am Schwenkkopf, Kollision und Abfahren mit Schwenken, Bestückung je Aufspannung;
Siemens-Bohrzyklen CYCLE81/83/85; der Kern für simultan (ohne TCPM, G93); „Auf der Maschine
prüfen“ öffnet schneller. Danach (P-2026-10-04-01 bis -19, → 0.165.2): Drehteil am Mantel (V2b),
Rundachsen-Gleichstand, Messstopp zum Wechselpunkt, Zeit für den Werkzeugwechsel, „Neue
Maschine …“ mit Wegen und Schwenkbereichen der 5-Achs-Fräsen (D-26), Spindelleistung und die
gemerkte Maschine im Planer (D-20), „Von unten gespannt“ mit Urteil und Schraubstock (S3h),
B-013 (3D-Schlichten hob an Höhenlinien ab), der Kern verdichtet ohne TCPM, die Vorschau merkt
sich je Block ihr Ergebnis, das Programm ohne doppelte Sätze, „Kollision prüfen“ mit Eilgängen
durchs Rohteil (Quader und Stange – Entscheidung 4c-7 ergänzt, zur Bestätigung) und „am
Anschlag“ im Befund; ein Versuch an der Kuppel für E-3 (Spezifikation 16.3), der Befund
„Räumen fährt 3,5 m ohne Material“ (W-013). Zu entscheiden: Spezifikation Strategien 15.4 (D-1, D-2, D-4, D-5)
und 16.4 (E-2, E-3). **Zum Ausprobieren (3+2):** `beispiele/schwenkteil_5achs.FCStd`,
„Beispielmaschine laden …“ → 5-Achs Tisch/Tisch; Oberseite anklicken → Bearbeitung → Job;
die 30°-Schräge anklicken → **Ebene schwenken (3+2) …** → grün „Face…: 30° geschwenkt →
A−30 C0“ → OK → der Assistent öffnet in der Ebene → Anlegen; Grundjob → **Programm schreiben**
(Siemens: zweimal `CYCLE800(1,"",0,27,…)`, am Ende `CYCLE800()`); **Auf der Maschine prüfen**
→ im Abspieler „… – Ebene A−30 C0“, der Tisch steht auf A−30. **Drehteil (V2b,
P-2026-10-04-01):** eine Welle, „4-Achs-Bearbeitung“, ihren **Mantel** nahe dem rechten Ende
anklicken → „Welle, Face… (rund Ø …, ihre Achse ist die Stangenachse)“, das rechte Ende vorne;
**Umdrehen** → das linke.

**Die Nacht vom 2026-10-02 auf den 03. ist abgearbeitet** (Manuel: „arbeite die Nacht durch …
so viel wie möglich umsetzen und automatisch pushen“): T4 „Schlichten danach“
(P-2026-10-02-90), die Werkzeugliste nach Katalog (-91, -92), T2 dünne Lagen breit (-93),
die Vorschau schneller (-94: am Testteil 24 → 17 s Rechnen; der Rest sind die Hüllflächen je
Block, `hoehenfeld.je_zeile`, 5,6 s in 68 Aufrufen), dieser Snapshot (P-2026-10-03-01). Um
22:25 hat Linux die Sitzung beendet – ein Prototyp außerhalb des Addons fraß 57 GB; seither
läuft jeder Rechenlauf mit Speicherdeckel (Regeln unten).

**T5d – Taschen, gelassen nach zwei Anläufen** (so stand es im Nachtplan): In der Tasche
40 × 30 halten die Ringe die Last nicht (0,88 min, bis 4,1 ae – nicht in den Taschenecken,
sondern an den scharfen Ecken der kleinen inneren Ringe), adaptiv hält sie (1,49 min).
Anlauf 1, Ringe vom Kern der Tasche nach außen mit geodätischem Abstand (achteckig):
1,44 min, Last 3,2 ae – hält nicht und ist nicht schneller. Anlauf 2, euklidischer Abstand
(Ringe wie ein Stadion), ist am Speicher gescheitert (Fehler im Prototyp). Taschen bleiben
adaptiv – das hält die Last und ist gebaut; der Ansatz steht in der [Spezifikation
Strategien](spezifikation_strategien.md), 13.5 T5d, falls es jemand wieder aufnimmt.

**Jetzt – Manuel testet.** Zuerst das Neue dieser Nacht am Testteil
(`beispiele/testteil_3achs_fraese.FCStd`; Klickwege: Hilfe „So geht’s“):

1. **Räumen adaptiv:** Teil öffnen, Oberseite anklicken → Bearbeitung → Schritt 2 alle
   Flächen anhaken → Schritt 3: beim Block „Räumen“ steht „→ 3 Flächen: … Lagen, adaptiv,
   etwa 10 min · rund 1,5 × Ziel“. Wo Ringe schneller wären, aber den Fräser überlasten, hängt
   „– Ringe wären 41 % schneller, überlasten den Fräser aber (bis 4,1 ae)“ dran (so an einer
   Tasche 40 × 30). Im Prüffenster: nirgends ins Teil, nichts stehen geblieben. Manuels
   Räumen (Stiche) gibt es auf Wahl: Eigenschaft „Variante“ der Operation auf „stiche“.
2. **Schlichten danach:** gleich unter „Räumen“ der Block „Schlichten danach“ mit Fräser,
   Einsatz „Schlichten“, Zustellung an den Wänden, Zeilenabstand am Boden und den Haken
   Boden, Wände, Messstopp davor → „→ … Wände (0,3 mm), etwa …“; mit „Aufmaß am Boden“ 0,5
   beim Räumen und dem Haken „Messstopp davor“: „→ Boden (0,5 mm) und … Wände (0,3 mm), etwa …
   – davor ein Messstopp“. „Anlegen“ → im Job hinter „Räumen T1“: „Messstopp“, „Boden
   schlichten T…“, „Wände schlichten T…“; im Prüffenster ist der Boden am Ende 0,00 mm.
3. **Werkzeugverwaltung (0.129.0):** Die Liste ist nach Art gegliedert („Bohrer (30)“,
   zuklappbar); in der Schnittwert-Tabelle steht je Zeile „M – rostfreier Stahl“ statt
   1.4301 (deine alten Zeilen wandern beim Öffnen von selbst zu den Klassen). Eine Gruppe
   anklicken → „Löschen“ fragt „30 Werkzeuge löschen?“ mit Liste. „Werkzeuge der Hersteller …“
   zeigt Art → Reihe → Größe mit Haken; „Alle abhaken“, dann bei Ceratizit eine Größe
   anhaken → „Hinzufügen“ legt nur die an. Ceratizit Ø 8,5: Artikel 1170308500, „Bestellen“
   öffnet die Produktseite, Nutzlänge 49, Gesamtlänge 103, Schaft 10, 140°. Beim Jongen Ø 12
   (0.131.0): „Hals-Ø d1 11,2“ und „Auskragung N 36“ wie im Katalogblatt, das Bild zeigt den
   Hals.
10. **Programm schreiben (0.136.0):** Job wählen → Werkzeugleiste „Programm schreiben …“
   (letzter Knopf). Oben steht, was der Postprozessor von deiner Drehmaschine weiß
   („Drehmaschine · X im Durchmesser · C heißt C… · angetrieben: T1…T12 → S…“), darunter die
   Steuerung (Siemens 840D wählen) und die Vorschau: „T1 D1“, „SPOS=0“, „M3=3 S3=…“ (Antrieb mit
   seiner Nummer), X doppelt (Durchmesser), „C4=…“. „Befehle …“ zeigt alle Befehle zum Ändern –
   bitte mit deiner Steuerung vergleichen (C-Achse ein/aus, Antrieb, Werkzeugwechsel) und mir
   sagen, was an deiner Maschine anders heißt. „Speichern“ schreibt die .mpf neben dein Dokument.
9. **Die Y-Achse an deinem 4-Achs-Teil (0.135.0):** im 4-Achs-Assistenten mit deiner
   Drehmaschine (mit Y), alle Mantelflächen: unter „Plan indexiert“ steht „Mit der Querachse
   geht Face4 eben in Zeilen … Face4 fällt längs um 8,5° …“, der Haken ist frei, aber nicht
   gesetzt. Setzen, Fräser mit ebener Stirn (Ø 12) → „Anlegen“: „Plan indexiert T…“ fräst die
   flache Seite in geraden Zeilen längs, C steht, Y rückt quer – hinten unter der Drehmitte (X
   unter null); „Rundum schlichten“ lässt Face4 aus. Gerechnet: Plan 9 min + Schlichten 52 min
   statt 88 min Spirale; die flache Seite eben bis 0,01 mm.
8. **Hinten am 4-Achs-Teil (0.134.0):** hinter dem Teil fährt der Fräser das Profil des
   Teilendes 3,5 mm gerade weiter (Abstechbreite 3 + 0,5) und hört dort auf – das Stechschwert
   trifft auf ein gerades Stück, dahinter bleibt das Material. Im Assistenten steht beim
   Überlauf grau „Abstechbreite + 0,5“, die Stange muss 2 mm weniger herausragen.
7. **Dein 4-Achs-Teil (0.133.0):** Job neu anlegen (Rundum schruppen Kugel Ø 10, ap 5,
   5 mm/U, Aufmaß 0,3; Rundum schlichten 0,2) → Prüffenster: der Kern an der Drehmitte und die
   Wulst auf der Fläche sind weg, das Schlichten beginnt vorne, Zeit rechnerisch etwa 2 h statt
   2 h 40 (Schruppen 9 Lagen, 31 min; Schlichten 90 min – die 0,2 mm Schrittweite ist der
   Löwenanteil: 0,5 mm wären 6 µm Kammhöhe und 36 min). Was du im Prüffenster noch siehst,
   stimmt nicht ganz: Fahrten über die Mitte malt es nicht (die Spitze zählt dort als 0).
6. **4-Achs-Assistent und Prüffenster (0.132.0):** In Schritt 1 steht unten rechts „Weiter“,
   in Schritt 2 neben „Zurück“ rechts „Anlegen“ (beim Ändern „Übernehmen“) – wie oben. Im
   Prüffenster unter „Schnittwerte“ die Zeile **Zeit**: „rechnerisch 2 h 40 min – Vorschub …,
   Eilgang … · „Rundum schruppen T1“ … · …“ (an deiner Drehmaschine mit dem 4-Achs-Testteil).
4. **Dünne Lage:** am Testteil ist die obere Stufe (1 mm) im Prüffenster plan und ohne Rest;
   im Räumen fährt diese Lage mit ae = Fräserradius (Hilfe „Bearbeitung“, „Dünne Lagen breit“).
5. **Das Teil muss herauskommen (0.130.0):** in Schritt 3 beim Räumen „Aufmaß am Boden“ 0,5
   eintragen, „Schlichten danach“ abgehakt lassen → unter den Schritten rot: „Ohne genaue Bahn
   am Ende – das Teil wäre dort nicht, wie gezeichnet: Face…. Dafür anhaken: „Planfräsen“,
   „Schlichten danach“.“ Haken bei „Schlichten danach“ → die Zeile ist weg. Ebenso, wenn du
   die Kontur abhakst, solange eine Wand gewählt ist.

**Offen für Manuel (2026-10-04, abends):**

- *S5 Entgraten in 3D:* beantwortet – bauen, mit jedem Fräser mit ebener Stirn und auch mit 3
  Achsen (P-2026-10-04-65).
- *Siemens WORKPIECE:* Manuel (2026-10-04): „lass es raus“; am 2026-10-05: „WORKPIECE muss doch mit rein!“ – gebaut (P-2026-10-05-13), an einer echten Steuerung nicht geprüft.
- *Zum Ausprobieren (0.192.5) – Siemens, Alarm 16830:* den Job mit „Rundum schruppen/schlichten“
  wählen → „Programm schreiben …“ → Siemens 840D → rechts in den Sätzen steht die Rundachse jetzt
  als „C4=ACN(270.000)“ bzw. „ACP(…)“, nie mehr negativ oder über 360. Links unter „Rundachse“ die
  beiden Befehle (leer: fortlaufend wie vorher). An der Maschine das Programm zuerst in der
  Simulation laufen lassen. Dazu: Stange Ø 40 für ein Teil Ø 40 heißt jetzt „Passt“. Seit 0.192.6
  fahren Rundum schruppen und schlichten dort, wo die Stange schon das Maß hat (die Scheibe Ø 40 in
  der Stange Ø 40), mit dem Freivorschub statt im Schnittvorschub durch die Luft.
- *Zum Ausprobieren (0.192.1) – Wege zwischen den Fenstern:* ein Teil mit zwei Jobs (zwei
  Aufspannungen): im zweiten etwas anlegen, dann ohne den Job anzuklicken „Auf der Maschine
  prüfen“ → es zeigt den zweiten Job (bisher immer den ersten). Unter „Zeit“ der Knopf
  „Programm schreiben …“ → das Programm desselben Jobs. Einmal woandershin speichern (etwa auf
  die Freigabe der Maschine) → „Ordner öffnen“ zeigt den Ordner; beim nächsten Mal steht die Datei
  wieder dort, für andere Jobs auf derselben Maschine derselbe Ordner.
- *Zum Ausprobieren (0.191.0) – Magazine:* Werkzeugverwaltung → „Magazine …“ → „Neu“ für
  deine Fräse (sie muss unter „Maschinen …“ stehen) → „Aus den Nummern“, ein paar Nummern so
  ändern, wie sie an der Steuerung heißen, einem „Beladen auf“ geben → OK. Dann ein Teil →
  „Bearbeitung“ mit dieser Fräse → Schritt 3: In „Fräser“ stehen die des Magazins vorn („T5 · P3
  …“), die anderen darunter mit „nicht im Magazin“. Eins von unten wählen: gelber Satz und „Ins
  Magazin übernehmen“ → geklickt: der Satz ist weg. „Anlegen“: Die Controller heißen „T<Nummer
  aus dem Magazin> …“.
  Seit 0.192.0: In der Werkzeugverwaltung die Nummer eines Werkzeugs im Magazin ändern → den Job
  wählen → „Bestückung“ → unten die Rüstliste, rot „im Magazin T…“ → „Nummern aus dem Magazin“ →
  die Controller heißen danach so; „Programm schreiben“: im Kopf hinter jedem Werkzeug „beladen
  auf P…“ bzw. „nicht beladen – einsetzen“.
- *Zum Ausprobieren (0.189.1) – Heidenhain:* einen Job wählen → „Programm schreiben …“ →
  Steuerung „Heidenhain iTNC 530 (Klartext)“ → rechts „0 BEGIN PGM <Datei> MM“, „BLK FORM …“,
  „TOOL CALL 1 Z S…“, „M3“, „L X+… R0 F…“, Kreise „CC …“/„C … DR+“ → „Speichern“ → darunter
  „Nachgelesen … nichts gefunden“. Die .h-Datei an der TNC im Programmtest laufen lassen, bevor
  die Maschine fährt (die Länge kommt dort mit TOOL CALL aus der Werkzeugtabelle).
- *Zum Ausprobieren (0.188.8, Kanten seit 0.189.1) – Entgraten 3D:*
  `beispiele/testteil_3achs_fraese.FCStd` öffnen, die Flächen anklicken, deren Kanten eine Fase
  bekommen sollen – oder einzelne Kanten (grün in der Liste und im Bild) → „Bearbeitung“ → Schritt 2:
  „Entgraten 3D“ anhaken (steht nie von selbst), den Fasenfräser wählen → unten „→ … Kanten mit
  Fase, etwa … min“ und was ohne Fase bleibt, mit Grund – „zu steil für den senkrechten Kegel“
  (senkrechte Kanten), „der Halter stieße an – mit 15 mm Auskragung ginge es“ (so beim
  vorgeschlagenen Halter; mit deinem eigenen in der Werkzeugverwaltung rechnet es damit) →
  „Anlegen“ → „Kollision prüfen“: nichts rot. Die Fase läuft bis in die Ecken und rund um den
  Rand der Kugelmulde (außer, wo die Insel daneben steht). Mit der 5-Achs-Beispielmaschine
  (Schwenkteil): „Angestellt (5 Achsen)“ ist da und angehakt, dicht über dem Tisch kippt der
  Kegel nach oben; was trotzdem nicht geht, heißt „zu nah am Tisch (das Teil höher spannen)“.
- *Zum Ausprobieren (0.187.7):* an deiner Siemens ein Programm schreiben und in ihrer Simulation
  ansehen – neu seit 0.185.1: G43 bzw. D1 nach dem Wechselpunkt, DIAMON im Kopf an der
  Drehmaschine, „Nachgelesen …“ unter „Gespeichert“; TCPM bleibt aus.

**Fragen an Manuel** (gebaut ist je die Empfehlung; ändern ist ein kleiner Patch). Beantwortet
am 2026-10-03: hinten ein gerades Stück der Abstechlänge (gebaut, 0.134.0); W-005 nach den
Empfehlungen der Spezifikation (wird gebaut); Zeilenabstand am Boden bleibt der halbe Ø; der Standardfräser bleibt bei vc 85 /
fz 0,1 / ae 1,5 / ap 25; Ceratizit ist CoreLine WPC UNI (eingetragen), Ø 2 und 2,5 bleiben
weg; die Kiste bleibt nach Werkzeugart mit ein paar realen Werkzeugen je Art – die Hersteller
sind nur die Quelle, keine Erweiterung nötig; „das Teil muss herauskommen“ ist Grundsatz 0.

Beantwortet am 2026-10-03 (abends):

- *Zwei Fräser an einer Wand:* Ist der Absatz, wo Kontur (Ø 12) und Restmaterial (Ø 6) sich
  treffen, im Bereich 0,0005 mm, bleibt es so; ist er mehr, bekommt jede Kontur ihren eigenen
  Fräser. **Gemessen (P-2026-10-03-20):** 0,0000 mm am Übergang, nirgends mehr als nötig – es
  bleibt so (Spezifikation Strategien, T3).
- *Materialstand:* über kurze Lücken fahren, nicht abheben (so gebaut). Idee von Manuel: über
  der Lücke schneller fahren – nur, wenn es trotz Bremsen und Beschleunigen Zeit bringt.
- *TCPM:* bleibt aus. Es soll auf **allen** Maschinen gehen; die G-Sätze ohne TCPM geben
  dasselbe Teil (die Achsstellungen rechnet das Addon). Was eine Maschine kann, stellt man im
  Postprozessor ein (TCPM später als Haken, W-005).
- *Siemens-Befehle:* Manuel programmiert an der Maschine mit ShopTurn, G-Code selten – er kann
  sie nicht prüfen. Die Befehle bleiben nach dem Siemens-Handbuch; vor dem ersten Lauf das
  Programm in der Simulation der Steuerung ansehen (gehört in die Hilfe „Programm schreiben“).
  Kein ShopTurn-Ausgang.
- *Neue Achse (D-14):* graue Standardwerte für Eilgang und Drehzahl (wie beim Werkzeug). Die
  Hilfe „Wie finde ich die Beschleunigung heraus?“ ausbauen: je Steuerung (Siemens, Heidenhain,
  Fanuc, Haas, LinuxCNC), wo Eilgang, Drehzahl und Beschleunigung in den Maschinendaten stehen
  und wie man hinkommt (Zugriffsstufe, Schlüsselzahl – z. B. Heidenhain MOD).
- *Kollision (D-22):* bleibt auf Klick – sonst startet das Abfahren noch träger; das ist bei
  großen Bahnen heute schon langsam (gehört zu „Vorschau beschleunigen“).
- *Halter vorschlagen (D-23):* ja – nach Schaft-Ø ER16/ER25/ER32/ER40, herausstehen
  Auskragung N + 5 mm. Gebaut (0.139.0).
- *An CAM übergeben (D-27):* ja – „OK“ und „Übernehmen“ übergeben mit, sobald einmal
  übergeben wurde. Gebaut (0.139.0).
- *Gewindebohrer:* Gühring 8330 in der Kiste (P-2026-10-03-21, M2–M16 mit Bestell-Nr. und Maßen
  aus dem Gühring-Katalog; der Shop sperrte den Abruf hier mit 403). Gühring 5596 bleibt, wie
  er ist – M2, M2,5 und ab M12 ohne belegte Nummer (Manuel: „effektiv ist's nicht wichtig …
  hauptsache Beispiele mit echten Daten vom Hersteller und ein Link zum Nachlesen“). Jongen
  Ø 3 entfällt.

**Danach, der Reihe nach:**

1. Was Manuels Test ergibt.
2. **W-005 weiter:** die Steuerung an der Maschine („Maschine bearbeiten“, S2) – nach Manuels
   Blick auf die Befehle seiner Steuerung; S4 (Glätten) und S5 (ohne G93) sind gebaut
   (P-2026-10-03-27).
3. ~~Die Vorschau weiter beschleunigen~~ – P-2026-10-03-28: am Testteil (alle Flächen) erster
   Lauf 10,4 s statt 13,7, jeder weitere 4,7 statt 9,3 (Zwischenspeicher für die Hüllflächen
   `hoehenfeld.je_zeile` und die Wände `kontur_bahn.waende`, die Flächen je Strategie einmal je
   Lauf). Bandweise rechnen wie `je_stellung` war hier langsamer (0,15 statt 0,11 s), gelassen.
   Was bleibt: das Räumen (3,9 s, viermal je Lauf), 3D-Schruppen, Planfräsen, Kontur je ~1,3 s.
   P-2026-10-04-03: Die Höhen der Wände (B-010, `_wandkanten`) kosteten seit P-34 1,6 s je
   Lauf – jetzt je Wand gemerkt: warm 5,9 → 4,2 s am Testteil (alle Flächen). P-2026-10-04-14:
   Jeder Block merkt seine Vorschau über die Läufe (Schlüssel: Strategie, Flächen, Werkzeug,
   Einsatz, Werte, Materialstand, Teil und Rohteil) – ein zweiter Lauf ohne Änderung 4,2 → 0,4 s;
   ändert sich ein Feld, rechnet nur, was davon abhängt.
4. ~~Planfräsen Zelle für Zelle~~ – P-2026-10-03-29: Zapfen 5,70 → 4,05 min (13 statt 54
   Rampen), Platte 41,88 → 35,20 min, nirgends in voller Breite (Spezifikation Strategien,
   Abschnitt 11). Der Konturgang um Inseln war dafür nicht nötig.
5. Der Einstieg (Rampe, Helix, senkrecht) nach Zeit; Startstelle und Reihenfolge der
   Bereiche. *Nachgemessen (2026-10-04 nachts):* Planfräsen um den Zapfen (50 × 50, 10 mm über
   der Fläche): 6 Bereiche, jeder mit einer Rampe von 193 mm – 1,3 von 4,8 min; sie beginnen am
   Rand des Rohteils, wo der Fräser nur 4 mm im Material steht (senkrecht daneben hinab und
   seitlich hinein spart fast alles davon). **Gebaut P-2026-10-04-34** (Manuel: „lass sie weg
   … unnötige Bewegungen und Luft fräsen … kannst du auch ohne mich einfach wegbügeln“): am
   Zapfen 4,05 → 3,29 min, keine Rampe mehr.
   Spannhöhe: „Von unten gespannt“ gebaut (P-2026-10-04-10, Prüfung und Urteil; -11 der
   Schraubstock im Bild und in der Kollision).
6. Die Bahnrechnung weiter beschleunigen (Rest über Stücke, mit neuen goldenen Bahnen).
   **Kollision schneller** (gemessen 2026-10-04 nachts, Schwenkteil, 10 799 Stationen): 75 s,
   davon 59 s in OpenCascades `distToShape` (22 389 Aufrufe, 2,6 ms), 15 s Python um die
   Hüllquader (`_stelle.lage`, `_luecke`). Je Paar: **44 s „Kern gegen Teil“** (ins fertige
   Teil, im Vorschub fast an jeder Stelle: 20 771 Aufrufe, 2,1 ms), 14 s Werkzeug gegen
   „Rundtisch“ (790 Aufrufe, 17 ms je Aufruf), der Rest unter 1 s. **Nachgemessen: Je Fläche
   vorfiltern bringt nichts** (am Schwenkteil 2,4 statt 2,1 ms je Abstand – OpenCascade filtert
   selbst); „steckt ganz drin“ (`isInside`) kostet 0,3 ms; eine gröbere Toleranz für
   `distToShape` (1e-3 statt 1e-7) ändert nichts (2026-10-04 nachgemessen). Was bliebe: weniger Abstände rechnen
   (bessere Schranken), nicht billigere. Frühere Idee: je Fläche des Teils
   vorfiltern (Hüllquader,
   näher zuerst, exakt mit Abbruch) – dann aber eigens prüfen, ob ein Werkzeugteil ganz im Teil
   steckt (das sagt `distToShape` zwischen Körpern heute mit 0). Nur mit einem Vergleich aller
   Befunde vorher/nachher; nicht nachts gebaut. „Auf der Maschine prüfen“ öffnet seit
   P-2026-10-03-54 schneller (12 000 Punkte: 1,8 → 1,3 s). An einem großen 4-Achs-Job (Welle Ø 60 × 100,
   Rundum schlichten 0,2 mm: 263 679 Stationen, rechnerisch 3,4 h) öffnet es in etwa 10 s: Prüfen
   1,8, Abfahren 3,9, die Spitze am Werkstück je Station 4 s (Kinematik je Station; seit
   P-2026-10-04-20 einmal gerechnet und gemerkt – die Kollision rechnet sie nicht noch einmal).
7a. W-003 (erledigt mit P-2026-10-12-150): „Rundum schruppen“ fuhr am Nasen-Testteil im Vorschub durch
   Luft, wo die Lagen davor schon alles genommen hatten (mit der Querachse 5,3 von 16,6 m). Jetzt
   führt es den Rest Lage für Lage mit (restmaterial.Stange) und fährt dort im Freivorschub: mit
   der Querachse 14,8 → 12,1 min, ohne 11,2 → 10,5 min; in freien Stücken im Würfelmodell höchstens
   1,4 mm³ (Ränder). Der erste, einfache Weg (frei, wo schon die Lage davor auf der Hüllfläche
   stand) war falsch – die Lagen fahren gegeneinander versetzt. „Plan indexiert zuerst“ spart dem
   Schruppen an der Nase nur etwa 1 min (geschätzt).
7. W-003 (erledigt mit P-2026-10-12-149): Mit der Querachse und gleich tiefen Lagen blieb an einer
   einfachen Welle seitlich ein dünner Rest für eine sechste Lage; jetzt gleich tief so, dass die
   geplanten Lagen reichen (nie tiefer als ap).
   (Erledigt mit P-2026-10-12-148: `vierachs_huelle.je_stellung_stueck` 37 statt 2182 MB je Auftrag,
   Schruppen am Geist 205 statt 666–727 s.)
7. W-002 F2; W-003 V6, V7 (V2b gebaut, P-2026-10-04-01); (das Schruppen rundum an steilen Stellen: gemessen, die Keile
   sind größtenteils echt – P-2026-10-03-30);
   ~~„ausweichen“ mit
   dem Y (Kugel nicht mit der Spitze, Anstellwinkel quer – Spezifikation Vierachs V4c+)~~ –
   P-2026-10-04-50: „Kugel 15° anstellen“ beim Rundum-Schlichten mit der Querachse, angehakt.

**Regeln dafür** (Manuel, 2026-10-02: „du hast zwei stunden damit verbracht sachen zu testen
für was?“; 2026-10-03: „ob das nötig ist oder nicht, musst dennoch du entscheiden … wenn es nötig
ist, etwas zu testen, dann sollte das nicht verboten werden“): so viel prüfen wie nötig, kein
Verbot – die Regel ist die eine Prüfdatei und das eine Szenario zum geänderten Teil, kein Lauf
über alles, nichts im Hintergrund; jeder weitere Lauf beantwortet eine Frage, die Claude hat. Pushen, sobald sie grün sind (Manuel,
2026-10-02 nachts: „so viel wie möglich umsetzen und automatisch pushen“), mit höherer Version
in `package.xml`, wenn er es ausprobieren soll; danach bei GitHub nachsehen. Braucht ein Punkt
seine Entscheidung: die Frage mit Auswahl oben aufschreiben und mit dem nächsten weitermachen.
FreeCADs Adaptiv-Kern rechnet bei gleicher Eingabe nicht immer dieselbe Bahn (±1,5 % Zeit) –
Vergleiche in Prüfungen mit Spielraum. Jeder Rechenlauf und jedes Szenario mit Speicherdeckel:
`systemd-run --user --scope -q -p MemoryMax=16G -p MemorySwapMax=0 …` (ein Lauf am Testteil
braucht 222 MB; wächst einer aus dem Ruder, stirbt nur er, nicht die Sitzung). Am Ende jedes
Laufs ein kurzer Bericht: was Manuel klicken soll und was er dann sehen muss.

## Wunschliste

Ein Satz je Wunsch, W-ID fortlaufend; was davon gebaut ist, steht im Projektstatus.

- **W-001 Maschine aus Baugruppe** – die Maschine als grobes 3D-Modell in einer Assembly
  aufbauen, Gelenke als Achsen mit Kenndaten, daraus FreeCADs Maschinendefinition; Grundlage
  für Prüfen, Abfahren und Kollision:
  [spezifikation_maschine_aus_baugruppe.md](spezifikation_maschine_aus_baugruppe.md),
  [spezifikation_simulation.md](spezifikation_simulation.md).
- **W-002 Werkzeugverwaltung** – Werkstoffe, Werkzeuge mit Schnittwerten je Werkstoff und
  Einsatz, Strategien vergleichen, Halter, Bestückung:
  [spezifikation_werkzeugverwaltung.md](spezifikation_werkzeugverwaltung.md),
  [spezifikation_werkzeugarten.md](spezifikation_werkzeugarten.md),
  [spezifikation_halter.md](spezifikation_halter.md).
- **W-003 4-Achs-Bearbeitung am runden Rohteil** – ein Teil vorne mittig in eine Stange
  legen, Flächen anklicken, Schrupp- und Schlichtbahnen für A, B oder C, auch auf der
  Drehmaschine mit C und Y: [spezifikation_vierachs.md](spezifikation_vierachs.md).
- **W-004 Bedienung vereinfachen und automatisieren** – Durchsicht aller Fenster und Abläufe
  (Manuel, 2026-09-27): [durchsicht_bedienbarkeit.md](durchsicht_bedienbarkeit.md).
- **W-005 Programm für jede Steuerung** – die Steuerung einmal an der Maschine wählen, ein
  Postprozessor des Addons schreibt das Programm, auch an der Drehmaschine (Manuel,
  2026-09-30: „A sollte unsere option sein“): [spezifikation_steuerung.md](spezifikation_steuerung.md).
- **W-006 Frässtrategien** – bessere Strategien als FreeCADs, einfach und gut erklärt; die
  Zeit entscheidet, nie in voller Breite, die Last im Rahmen (Manuel, 2026-09-30 und
  2026-10-01): [spezifikation_strategien.md](spezifikation_strategien.md).
- **W-007 Werkzeugkiste vorgefüllt** – Manuels Werkzeuge mit Artikelnummer, Bestell-Link,
  Katalog und Schnittwerten je Werkstoff, fehlende geschätzt (Manuel, 2026-10-02):
  [spezifikation_werkzeugverwaltung.md](spezifikation_werkzeugverwaltung.md), Abschnitte 13
  und 14.
- **W-008 Home- und Werkzeugwechselpunkt** an der Maschine (Manuel, 2026-10-02):
  [spezifikation_simulation.md](spezifikation_simulation.md), Abschnitt 13.
- **W-009 Assistent „Bearbeitung“ in Schritten** – Aufspannung, Was soll weg, Einstellungen
  (Manuel, 2026-10-02): [spezifikation_strategien.md](spezifikation_strategien.md), 12.5
  und 12.6.
- **W-010 Schlichten nach dem Räumen mit Messstopp** (Manuel, 2026-10-02):
  [spezifikation_strategien.md](spezifikation_strategien.md), 12.4 – gebaut als Block
  „Schlichten danach“.
- **W-011 Maschinen-Speicher und Maschinenzuweisung** – die Maschine ist die erste Frage beim
  Teil, Rohteil auch aus einem konstruierten Teil (Manuel, 2026-10-02):
  [spezifikation_maschine_aus_baugruppe.md](spezifikation_maschine_aus_baugruppe.md),
  Abschnitt 12.
- **W-012 Materialstand** – jede Schrupp-Operation beginnt, wo noch Material steht; die
  geschlossene Nut taucht an einer wählbaren Stelle ein (Manuel, 2026-10-02):
  [spezifikation_strategien.md](spezifikation_strategien.md), 12.7 und 12.8.
- **W-013 Testteil für die 3-Achs-Fräse** – Manuels Teil mit Platte, Insel, Stufe, Tasche und
  Kugelmulde (`beispiele/testteil_3achs_fraese.FCStd`) bearbeitet der Assistent sinnvoll und
  in mehreren Arbeitsschritten (Manuel, 2026-10-02):
  [spezifikation_strategien.md](spezifikation_strategien.md), Abschnitt 13.
- **W-014 5 Achsen, 3+2** – eine schräge Ebene schwenken und darin wie an einer 3-Achs-Maschine
  fräsen; ein Programm je Aufspannung (Manuel, 2026-10-03: „fang von mir aus mit 5-Achs-Strategien
  an“): [spezifikation_strategien.md](spezifikation_strategien.md), Abschnitt 15.
- **W-015 5 Achsen simultan** – die Werkzeugachse entlang der Bahn (Kugel angestellt, Flanke,
  Wegkippen), Entwurf zum Besprechen: [spezifikation_strategien.md](spezifikation_strategien.md),
  Abschnitt 16.
- **W-016 Eckige Teile auf der Drehmaschine fräsen** – ein Quader im Futter (Drei-, Vierbacken),
  gefräst an der Stirnseite (Y, so weit es reicht, dann C) und an den Seiten (C stellt, Y quer);
  der Assistent „Bearbeitung“ weist die Drehmaschine heute ab (Manuel, 2026-10-06: „nur
  dokumentieren und vielleicht schon ein paar Ideen aufschreiben“ – noch nicht bauen):
  [spezifikation_drehmaschine_quader.md](spezifikation_drehmaschine_quader.md).
- **W-017 STL als Teil** – ein STL aus einem Rundstahl fräsen, soweit es geht, auf 4 und später 5
  Achsen (Manuel, 2026-10-11; sein Geist `beispiele/geist_stl/`, CC0). Gebaut P-2026-10-11-100 bis
  -103: Netz anklicken → „4-Achs-Bearbeitung“ oder „Bearbeitung“ → Maßstab → Körper aus genau den
  Dreiecken (Nebenrechner); 4 Achsen: Standfläche ans Futter oder Achse X/Y/Z, Rundum schruppen und
  schlichten, „Auf der Maschine prüfen“ (Kollision über den nahen Ausschnitt); „Bearbeitung“:
  „Alles aus dieser Aufspannung“ wählt die Freiform-Dreiecke je Richtung, 3D-Schruppen und
  3D-Schlichten, an der 5-Achs-Fräse die Kette der geschwenkten Ebenen. Schneller in der Nacht
  zum 2026-10-12 (P-104 bis -112): Rundum schruppen mit Querachse am Geist „Anlegen“ 362 → 127 s
  (Bahn gleich), „Auf der Maschine prüfen“ mit radialem Halter 14 s ohne Befunde; wo ein
  Maschinenteil dem STL-Teil nahe kommt (T1 axial gespannt), 28,7 s statt über 60 min. Die Datei
  hat das Teil nur einmal, die Klone der Jobs holen es beim Öffnen von dort (P-2026-10-12-154,
  Haken in den Einstellungen, vorbelegt an: am Geist mit einem Job Speichern 3,6 statt 6,2 s).
  Körper und Klon zeigt das Addon als Netz (P-2026-10-12-156): am Geist Umwandeln ohne die 2,3 s,
  der erste Klick 0,8 statt 1,9 s; im Baum stehen sie grau. Mit P-157/-158 (Prüffenster aus dem
  Netz, CAMs Tiefen ohne Modell) steht das Fenster im ganzen 4-Achs-Ablauf höchstens 1 s. Bereiche wählen braucht es nicht (Manuel: ein STL immer rundum) –
  [spezifikation_vierachs.md](spezifikation_vierachs.md), Abschnitt 16.
  **An der 5-Achs-Fräse (P-2026-10-25-11, `szenario_geist_fuenfachs`):** „Alles aus dieser
  Aufspannung“ von oben, dann sieben Ebenen; jede mit dem räumlichen Rest der davor. Offen, einmal
  in drei Läufen gesehen: ein Absturz von 27.1 in `Control.closeDialog()` nach der letzten Ebene.
  **Mehrere Körper in einem STL** (gesehen 2026-10-24 nachts, behoben P-2026-10-25-09): je
  Körper ein Solid, zusammen ein Verbund – vorher ein ungültiger Körper (ein Solid mit zwei
  Schalen bzw. eine unzusammenhängende Schale). Der Assistent „Bearbeitung“ nimmt den Verbund
  (zwei Halbkugeln: Flächen je Richtung, Aufmaß, Zeit).
- **W-018 STL aus der N-Eck-Stange im Schraubstock** – Manuels Wunsch vom 2026-10-12: an der
  3-Achs-Fräse eine gerade N-Eck-Stange waagerecht längs X oder Y, ein Ende 20 mm im Schraubstock,
  je Aufspannung um 360°/N weitergedreht, von oben 3D-Schruppen und -Schlichten mit Restmaterial;
  als Kette wie die 5-Achs-Ebenen. Gebaut P-2026-10-12-120 (Kern) und -122 (Assistent
  „Bearbeitung“, Fenster „STL als Teil“); Bild mit Zahlen `docs/bilder/w018_neck_geist.png`.
  Schruppen in der Stange in Zeilen von der Stirn zum Schraubstock, je Lage einmal abheben
  (P-2026-10-12-124; Geist Aufspannung 1: 3 Lagen, 93 Zeilen, ~11 min statt 227 Ringe, ~48 min;
  `docs/bilder/w018_neck_zeilen.png`). Die Backen des Schraubstocks am Ende der Stange in Bild,
  Kollision und Urteil „Spannung“ (P-2026-10-12-126).
  Das Einrichtblatt kommt als allgemeines Feature (W-019) –
  [spezifikation_vierachs.md](spezifikation_vierachs.md), Abschnitt 17.
- **W-019 Einrichtblatt für jede Bearbeitung** – Manuel, 2026-10-12: „eine einrichtblatt zum
  drucken/als pdf … wo drinnen steht 1. fräser und deren ausspannlängen zum halter 2. der halter
  mit abmessungen 3. das spannwerkzeug 4. das rohteil 5. der nullpunkt 6. die einzelnen
  arbeitsschritte“, „generell soll das einrichtblatt für JEDE bearbeitung generiert werden
  können !!!!“ (3 Achsen, 4 Achsen, 3+2, N-Eck-Kette).
  *Erledigt:* P-2026-10-16-20, Menü „CAM-Addon → Einrichtblatt …“ (`einrichtblatt.py`,
  `gui_einrichtblatt.py`): Werkzeuge mit Ausspannlänge, Länge ab Spindelnase und Halter (Ø,
  Länge, Spanntiefe; „(geschätzt)“ ohne eingetragene Länge), je Aufspannung Rohteil, Spannmittel,
  Nullpunkt, ein Bild und die Schritte mit S, F, ap, ae und Zeit; 3+2-Ebenen als Zwischenzeilen in
  der Aufspannung des Grundjobs, jede N-Kant-Aufspannung ein eigener Abschnitt. Als PDF, Drucken,
  HTML. Je Werkzeug mit Halter ein Bild von Halter und Fräser mit der Ausspannlänge
  (P-2026-10-16-22, das Bild der Halterverwaltung). Je Aufspannung ein eigenes Bild mit den
  Backen, die anderen Jobs ausgeblendet (P-2026-10-16-24), je geschwenkte Ebene eins an ihrer
  Zwischenzeile (P-2026-10-16-34). Das Fenster geht sofort auf, die Bilder kommen nach und nach
  (P-2026-10-16-36).
- **W-020 Spannmittel, die am Rohteil anliegen** – Manuel, 2026-10-12: „spannwerkzeuge will ich
  auch noch machen .. aber auch so das sie sich bewegen können und somit immer an das rohteil auch
  wirklich anliegen ... also ein schraubstock der dann mit seinen backen auch wirklich am rohteil
  neck anliegt“.
- **W-021 Runde Rohteile auf der Fräsmaschine (Dreibackenfutter)** – Manuel, 2026-10-12, zu seinem
  Ring-Teil: „ich kann auch auf der fräsmaschine ein dreibacken futter einspannen und somit runde
  rohteile haben .. nur als info .. das sollte unbedingt mit rein“. Im Assistenten „Bearbeitung“
  (3 Achsen) als Rohteil ein Zylinder (Durchmesser, Länge, Aufmaß), als Spannmittel ein
  Dreibackenfutter auf dem Tisch (Backen am Rohteil, wie W-020) – mit Bild, Kollision und
  Einrichtblatt (W-019). Hintergrund: Er hatte nur die CLX550 als Maschine, daher sagte der
  Assistent „Stange → 4-Achs-Assistent“ („achso ich hab keine 3ach maschine drinnen alles gut“).
  Noch einmal am 2026-10-16, mit Bild (Ring im Assistenten „Bearbeitung“ auf der 3-Achs-Fräse;
  angeboten wird nur ein Quader): „wie gesagt es gibt auch runde rohteile auf der fräse“ – erst
  das Laufende fertig machen, dann dies.
  *Stufe 1 erledigt:* P-2026-10-16-17, „Zylinder mit Aufmaß“ in Schritt 1. Der Rohling steht um
  das Teil (kleinster Kreis um den Umriss von oben); „seitlich“ ist das Aufmaß am Umfang. Die
  Strategien räumen über den Materialstand nur, wo Rohteil ist, nicht in den Ecken des Kastens.
  Das Dreibackenfutter als Spannmittel (Backen am Rohling, wie W-020) – Stufe 2 unten; das
  Einrichtblatt sagt „Dreibackenfutter Ø … von unten gespannt“ (`eb.spannung.futter`). Erledigt.
  *Stufe 2 erledigt:* P-2026-10-16-18. Mit „von unten gespannt“ sitzen am runden Rohling drei
  Backen (je 120°) im Bild und in der Kollision. Die Prüfung misst am Kreis statt am Kasten und
  sagt „Dreibackenfutter“.
  *Stufe 3 erledigt:* P-2026-10-16-23. Unter dem Rohling steht das Futter: das kleinste übliche
  (Ø 80 … 315), über das die Backen nicht hinausragen; am C-Ring Ø 125 × 66. Es steht im Bild
  und in der Kollision, und der Nullpunkt-Vorschlag hebt das Teil um seine Höhe (C-Ring: Z 69).
  Das Einrichtblatt nennt „Dreibackenfutter Ø 125 (hebt das Teil um 66 mm), … von unten
  gespannt“. Damit ist W-021 fertig, bis Manuel etwas anderes sieht; offen ist nur noch, ob
  die Futtergröße wählbar sein soll.
- **W-022 Die Werkzeugaufnahme gehört in die Maschine; Halter in ihrer Größe** – Manuel, 2026-10-16,
  mit Bild (Menü „Neu“ im Fenster „Halter“, alle Vorlagen „· SK40“): „warum nur sk40 ?? es gibt auch
  sk64 glaub ich ?? ich denke die aufnahme an der maschine ... sollten wir in die maschine packen !
  … die halter haben dann eine andere größe vll kannst du ja ein paar standarthalter größen
  raussuchen und nachbauen .. und dann je nachdem was in der maschine dann eingestellt ist darstellen
  ... natürlich muss man vorher die vollständigkeit der aufnahmen herstllen also nicht nur sk40 ..
  auch die anderen .. capto“. Heute haben alle Vorlagen in `halter._VORLAGEN` SK40-Maße (Flansch
  Ø 63 × 16). Nur die VDI-Vorlagen wachsen schon mit der Größe der Maschine
  (`maschine.vdi_groesse`). So soll es für alle Aufnahmen gehen:
  1. Die Aufnahme an der Spindel wird ein Feld der Maschine (Dialog „Neue Maschine“ und die
     Eigenschaften der Werkzeugaufnahme).
  2. Vollständige Liste, mit Norm und Größen aus Herstellerkatalogen:
     - SK30/40/50 (DIN 69871, ISO 7388-1);
     - BT30/40/50 (MAS 403, JIS B 6339);
     - CAT40/50;
     - HSK-A/E/F 32 … 100 (DIN 69893, ISO 12164);
     - Capto C3 … C8 (ISO 26623);
     - KM;
     - VDI 20 … 60 (DIN 69880, ISO 10889) und BMT an der Drehmaschine.
     „SK64“ gibt es wohl nicht, gemeint ist vermutlich HSK63 (oder SK50). In der Liste nennen,
     nicht nachfragen.
  3. Die Vorlagen je Aufnahme mit typischen Maßen nachbauen: Flansch, Kegel, Länge bis zur
     Spannzange.
  4. Das Menü „Neu“ zeigt die Vorlagen für die Aufnahme der Maschine, wie heute bei VDI.
  Offen: Was wird aus Haltern in der Werkzeugverwaltung, deren Aufnahme nicht zur Maschine passt?
  Eine Meldung im Assistenten, wie bei der Ausspannlänge.
  *Stufe 1 erledigt (P-2026-10-16-28), Punkte 1, 2 und 4:*
  - Die Spindel hat den Kennwert „Werkzeugaufnahme“ (Kennwerte der Spindel, Dialog „Neue
    Maschine“). Vorbelegt sind 3-Achs-Fräse SK40, Portalfräse HSK-F63, die 5-Achs-Fräsen und die
    G550 HSK-A63.
  - `halter.AUFNAHMEN` nennt 28 Aufnahmen mit Norm: SK30/40/50, BT30/40/50, CAT40/50, HSK-A32 …
    A100, HSK-E32 … E50, HSK-F63, Capto C3 … C8, KM32 … KM80. Jede hat einen typischen Flansch
    (Ø und Länge), keine Katalogwerte.
  - Die Vorlagen an der Spindel bekommen den Flansch der Aufnahme der offenen Maschine und nennen
    sie im Namen. „Neu → Für eine andere Aufnahme“ hat dieselben Vorlagen für jede andere.
  - Der Halter merkt sich seine Aufnahme (`Halter.aufnahme`).

  Offen bleiben Punkt 3 (dem echten Halter nachgebaut: Greiferrille, Kegel, Mutter – dafür die
  CAD-Dateien, siehe unten). *Stufe 2 (P-2026-10-16-38):* Flansch mit Greiferrille (Steilkegel
  spitz, HSK/Capto/KM mit flachem Grund) und Spannmutter mit Fasen, je eine Zeile
  (`Abschnitt.art`), nach Norm und frei sichtbaren Katalogwerten; gerechnet wird weiter mit dem
  vollen Abschnitt. *Stufe 3 (P-2026-10-16-39):* Vorlagen und Flansche nach den öffentlichen
  Katalogzeichnungen bei Hoffmann. Gegen eine STEP-Datei (300470 32) geprüft: auf 0,1 mm gleich.
  Gelesen sind ER16 … ER40, Schrumpf 6/12, Weldon 20, Hydro 20, Messerkopfaufnahme 22 und
  Bohrfutter an SK40, dazu die Flansche BT40 und HSK-A63. Jede Vorlage hat einen Link auf ihr
  Vorbild (an anderen Aufnahmen die Suche). „Neu → Aus Datei (STEP, STL) …“ liest die Kontur
  des eigenen Halters (`halter_datei.py`; die Spindelnase am Ende des Kegels, an 300470 32 auf
  0,9 mm). Offen: Capto/KM-Flansche nach Zeichnung (heute wie HSK), VDI und Winkelkopf weiter
  Beispielmaße. Der vorgeschlagene Halter hat seit P-2026-10-16-30 die Aufnahme der
  geprüften Maschine.
  *Die Meldung bei unpassender Aufnahme ist erledigt* (P-2026-10-16-29): „Auf der Maschine
  prüfen“ sagt „T1: Der Halter „…“ ist für HSK-A63, die Maschine hat SK40 …“.
  Manuel, 2026-10-16, mit Bild (ein HSK-Halter mit Greiferrille, Bund, Körper und Fräser): „wenn
  die halter so ausschauen würden wäre cool .. also dem echten objekt nachempfunden … wenn ich
  mich irgendwo regestrieren soll oder du vom hoffman die login daten benötigst um die cad dateien
  zu bekommen kein problem“. Die Form soll also dem echten Halter folgen: Flansch mit Greiferrille,
  Kegel bzw. HSK-Bund, Körper, Mutter. Heute sind es Abschnitte aus Zylindern und Kegelstümpfen.
  Anmelden mit seinen Zugangsdaten darf Claude nicht. Lädt Manuel die STEP-Dateien selbst herunter
  (etwa nach `~/freecad_cam/halter_cad/`), liest Claude die Maße daraus und baut die Vorlagen nach.
  Manuel ist im eigenen Browser bei Hoffmann angemeldet („weis nicht ob das reich für dich um dort
  die … cad dateien zu besorgen“). Claudes Browser-Fenster in der App ist davon getrennt. Weg:
  Manuel meldet sich dort selbst an, Claude sucht die Halter (HSK63, SK40, BT40, Capto C6 …) und
  fragt vor jedem Download (Datei, Quelle, Größe). Die Dateien kommen in einen eigenen Ordner und
  gelten als fremde Daten.
  **Lange Halter (P-2026-10-24-27, -30; Manuel, 2026-10-24: „such auch nach neuen haltern von
  fräsern die schön lang sind … die dann auch direkt mit eingepflegt werden können“):**
  Schrumpffutter Ø 6/Ø 12 A = 200 (GARANT 302278), Spannzangenfutter ER16/ER25 A = 160 (GARANT
  300530), extra schlankes Spannzangenfutter 2–6 mm A = 160 (GARANT 300784) als Vorlagen, nach
  den Zeichnungsvorschauen; Bild `~/freecad_cam/forumbilder/lange_halter_2026-10-24.png`.

- **W-023 Nut: Schlichten als eigener Schritt mit Messpause** – Manuel, 2026-10-17 (C-Ring, Nut):
  „ich will schruppen … messen … schlichten … ist meist der ablauf … wenn ich nicht schlichten als
  option direkt habe, is doof“; dazu „die hacken für gleichlauf und für gleich und gegenlauf … da
  müsste man schon hinschreiben, das das eine fürs grobe rausschruppen ist“. *Gebaut
  (P-2026-10-17-41):* Die Nut lässt das Aufmaß stehen (Haken „Wand gleich mitschlichten“ aus
  vorbelegt), „Schlichten danach“ hakt sich nach der Nut von selbst an, mit Messstopp (M5, M9, M0,
  danach Spindel und Kühlung wieder an); die Haken heißen „Gleichlauf (Bögen und Schlichtgang)“ und
  „Grob ausräumen in Wellen“. Türen auf/zu: je Steuerung zwei Felder in „Programm schreiben“
  („Messstopp: Tür auf/zu“, leer: nichts) – erledigt; im 4-Achs-Assistenten derselbe Messstopp
  (P-2026-10-18-53), an der Drehmaschine schaltet er den Antrieb aus (P-2026-10-18-54).
- **W-024 Der Halter gehört an den Magazinplatz** – Manuel, 2026-10-17 (Magazin, Kugelfräser):
  „mit welchem halter … ich will den kugelfräser in der 3-achs-fräse haben, da hat die nen anderen
  halter als in der clx … auch eine andere aufnahme … da müssen wir nochmal nachdenken und etwas
  anders bauen“. Plan: Die Magazinzeile bekommt eine Spalte „Halter“ (vorbelegt: der Halter des
  Werkzeugs aus der Werkzeugliste); Reichweite, Kollision, 4-Achs-Assistent und Einrichtblatt nehmen
  den Halter aus dem Magazin der Maschine, wenn dort einer steht – die Werkzeugliste behält ihren als
  Vorgabe. Die Aufnahme (SK40, HSK, VDI) prüft weiter `aufnahme_pruefen` gegen die Maschine.
  *Gebaut (P-2026-10-17-42).*
- **W-025 „Bearbeitung“ von vorn auf der Drehmaschine (axial angetriebenes Werkzeug)** – Manuel,
  2026-10-17: Nut im C-Ring auf der CLX „wie auf der 3-achsigen auch … leider klappt das nicht“.
  Heute lehnt „Bearbeitung“ Drehmaschinen ab, der 4-Achs-Assistent denkt radial. Plan: mit Y-Achse
  und Halter „VDI axial“ die Stirnfläche als Ebene „von oben“ – Frage 4 in OFFENE_FRAGEN (nur mit
  Y, oder auch polar ohne Y). *Gebaut mit Y (P-2026-10-17-43):* „Bearbeitung“ nimmt den
  Stangen-Job einer Drehmaschine mit Y an (Schritt 1 grau, Maschinenzeile „Von vorn an der Stange
  …“); der Verweis aus dem 4-Achs-Assistenten behält die Stange. *Polar ohne Y (P-2026-10-17-50,
  Manuels Antwort zu Frage 1/4):* `gui_bearbeitung.drehmaschine_stirn` nimmt jede Drehmaschine mit
  Y oder C; `stirnseite.drehung_fuer` rechnet die kleinste Drehung exakt (Kanten des Rahmens,
  asin/acos) – mit Y 0 bis 0 tastete sie in 0,25°-Schritten und meldete „nicht erreichbar“. Ohne
  vorhandenen Stangen-Job sagt „Bearbeitung“ den Weg über den 4-Achs-Assistenten (P-2026-10-18-51);
  die Beispiel-Drehmaschine ohne Y baut „Neue Maschine“ (P-2026-10-18-56). Erledigt.

- **W-026 Sektorzeilen mit Y beim Rundum schruppen (CLX mit Y und C)** – Manuel, 2026-10-17 zu
  Frage 1: „alle variationen … nur y achse … c und x achse … oder eine kombi … segmente, wo die
  y achse hinkommt, dann wegfährt und die c achse dreht … das hilft, da man die c achse sperren
  kann und man nicht den riemen stressen muss … aber nur beim schruppen … beim schlichten c und x
  oder nur y, weil das sonst absätze gibt“. Plan: Mit Querachse fährt die Sektorlage Zeilen in Y
  (ψ fest auf der Sektormitte, q über die Breite; die Hüllfläche je Stellung aus
  `vierachs_quer.stellungen`), C steht; reicht Y nicht (Anteil wie `stirnseite.y_nutzen`), ein
  C-Schritt dazwischen (abheben, drehen, wieder anfahren). Schlichten: nie Segmente.
  **Gebaut (P-2026-10-17-48):** `vierachs_bahn.sektor_lage_y` (Spezifikation V3j), Haken
  „Sektoren in Zeilen mit Y – C steht“ (vorbelegt an), Operation `SektorenY`/`YWeg`. Am Ring mit
  Querachse 11,4 statt 105,6 min, nichts ins Teil. Dazu rechnet die Schruppvorschau jetzt mit der
  Querachse wie die Operation (bis dahin ohne: „→ 5 Lagen“, angelegt sechs). Schlichten mit
  Sektoren bleibt die Spirale (Manuel: „beim Schlichten c und x oder nur y“).
  *Nachgezogen in der Nacht zum 18.10. (P-49 … P-63):* Zeilen erst ab der Stirn der Stange (Ring
  10,8 min); Querschritt zwischen Zeilen über der Hüllfläche, danach Eintauchvorschub; Schaft und
  Halter auch, wo die Schneide durchfällt; Y-Weg aus der Kinematik; nur Sektoren bis 120° (Ring
  13 … 19°; an der Nase war der „Sektor“ der ganze Umfang – dort jetzt die Spirale, gleicher Rest
  für die Kugel); der zweite Durchgang mit gleich tiefen Lagen rechnet die Y-Zeilen mit (eigene
  Punktliste); eine Y-Lage ohne Zeilen fällt auf die Spirale zurück. Ring mit dem echten Halter
  geprüft: nichts berührt sich (`szenario_ring_sektoren_y`), 10,9 min.
  Kerne (P-2026-10-17-49): Die Hüllfläche je Stellung verteilte nach Richtungen, jede ganz – die
  Y-Zeilen (eine Richtung je Sektor) gingen so am Ring auf höchstens drei Kerne; jetzt nach
  Richtung, Band quer und Stelle längs in gleich große Stücke. (Die Notiz aus P-48, die Vorschau
  rechne im Nebenrechner auf einem Kern, war falsch: Dort bestellt der Unterpool weiter,
  P-2026-10-11-07.)
- **W-027 Nase: der Assistent schlägt Plan indexiert + Kugel in Linien vor** – Manuel, 2026-10-17
  zu Frage 2: „ja die option soll so sein, wichtig ist, dass danach die kugel nicht nochmal alles
  das fährt, was schon weg ist“. Plan: Bei gewählten ebenen Flächen (Seiten, Spitze) hakt der
  4-Achs-Assistent „Plan indexiert“ für sie an und „Rundum schlichten“ mit der Kugel nur auf den
  übrigen Flächen in Linien (`Muster = Linien`, `Flaechen`); die Spirale über die ganze Welle nur
  auf Wunsch. Die Kugel fährt nicht, was Plan indexiert schon fertig hat (Materialstand / nur
  nötig). Zahlen: `docs/bilder/vorschlaege/nase_flosse_weg.png` (39 statt 127 min).
  **Gebaut (P-2026-10-17-47):** `gui_vierachs._kugel_uebrig` – mit gewählten Flächen und „Plan
  indexiert“ an bekommt „Rundum schlichten“ nur die Flächen, die Plan indexiert nicht fertig macht
  (Ebenen, Bohrungen, Mantelnuten aus `_plan_ebenen`), das Muster kommt aus diesen Flächen
  (Linien); bleibt keine, geht der Haken aus („Vorschlag: aus – …“, `_schlichten_vorschlagen`),
  solange man ihn nicht von Hand setzt. `szenario_vierachs_nase` (fünf Flächen der Flosse: Plan
  indexiert Seiten + Spitze, Kugel in Linien auf den schrägen; nur Seiten + Spitze: Schlichten
  aus). Bild: `docs/bilder/vorschlaege/nase_assistent_fuenf_flaechen.png`. Offen: der Rest nach
  dem Schruppen auf den schrägen Flächen (bis 4 mm², gelber Satz) – Auftrag 2, Front quer mit dem
  Umfang.
- **W-028 Rohteil-Maße statt Aufmaß** – Manuel, 2026-10-18: „rohteil quader 60.93x61.96 ist natürlich
  quatsch“; Rohteilmaße eingeben, Vorschlag „Nullpunkt mittig oben“, das Teil um „Aufmaß oben“
  darunter, ein Schalter für „Aufmaß unten“ statt oben, Warnung, wenn das Teil nicht hineinpasst,
  Spanntiefe von unten bleibt (Wortlaut unter „Nächster Schritt“).
  **Gebaut (P-2026-10-18-85):** „Quader mit Maßen“ in Schritt 1 – Länge, Breite, Höhe, „In der
  Höhe: Aufmaß oben | unten“ mit einem Wert (das andere ergibt sich aus der Höhe), das Teil in X und
  Y mittig; leer der Vorschlag (Teil + 1 mm je Seite, auf ganze mm), dazu der Nullpunkt Mitte oben;
  rot, wenn das Teil nicht hineinpasst (das Rohteil dann nie kleiner als das Teil). Genau so groß wie
  eingetragen (gegen FreeCADs groben Hüllquader ausgeglichen). Der Job merkt sich die Maße
  (`CamAddonRohteilMasse`), das Einrichtblatt schreibt „Quader 62 × 62 × 16 mm – das Teil mittig,
  seine Unterseite 2 mm über der des Rohteils“.
- **W-029 Das Fertigteil einer Aufspannung als Rohteil der nächsten** – Manuel, 2026-10-18: „sagen wir
  mal wir haben jetzt den C ring ... außen fertig bearbeitet .. und innen und die nut ist auch fertig
  ... kann man dann generieren lassen ... ein neues teil im selben ordner mit dem namen ...
  aufspannung 1 fertigteil ... so das man das dann nutzen kann als rohteil für die zweite aufspannung
  ? also das man sozusagen eine datei hat wo das bauteil abbildet das gefräst wurde und das dann
  weiter verwendet ? ist sowas möglich ?“ Plan: aus dem Materialstand nach der letzten Operation
  (materialstand, für 3+2 raum_material) einen Körper bauen (Höhenfeld bzw. Strahlabschnitte → Netz →
  Solid), als eigene Datei „<Teil> – Aufspannung 1 – Fertigteil.FCStd“ neben dem Teil speichern; die
  zweite Aufspannung nimmt ihn als Rohteil (CAM „Vorhandener Körper“). Genau bis aufs Raster des
  Materialstands; Kanten und Bohrungen, die das Raster nicht trifft, zeigen es.
  **Gebaut (P-2026-10-23-08, 0.277.0), für 3 Achsen von oben:** Menü „CAM-Addon → Fertigteil als
  Rohteil“ (`camaddon/fertigteil.py`, `gui_fertigteil.py`): aus dem Materialstand ein wasserdichter
  Körper (Zellen nur über Eck angehoben, Netz vereinfacht bis aufs Volumen 0,02 %); wo das Teil
  fertig ist, nur bis zu seiner Unterkante, dann mit dem Teil vereinigt und aufs Rohteil
  beschnitten (P-2026-10-23-09: fertige Flächen und Rand genau, Stufen nur im Restmaterial); auf
  einem Nebenrechner (Testteil 1,7 s, 149 Flächen; C-Ring 0,6 s, 15 Flächen); im Dokument an der Stelle des Teils („<Teil> – Aufspannung N –
  Fertigteil“, N zählt die Fertigteile im Rohteil), dazu eine eigene Datei im Ordner des
  Dokuments; noch einmal gerechnet: dasselbe Objekt. Schneiden Bahnen ins Teil, warnt der Befehl
  – so fand er den Fehlschnitt am C-Ring (unten). Offen: 4-Achs- und 3+2-Jobs (Stange,
  raum_material). Für die Stange rechnet den Abtrag nur „Auf der Maschine prüfen“
  (restmaterial.fuer_rundum braucht die Abfahrt); der 4-Achs-Assistent nimmt als Rohteil nur
  eine Stange. Weg dafür: im Prüffenster ein Knopf „Fertigteil als Rohteil“ aus dem Abtrag dort –
  nutzbar als Rohteil in „Bearbeitung“ (zweite Aufspannung auf der Fräse).
  **Gebaut (P-2026-10-24-09, 0.279.0):** Im Prüffenster am Ende des Abspielens der Knopf
  „Fertigteil als Rohteil …“: bei der Stange aus den Radien des Abtrags
  (`fertigteil.koerper_aus_radien`, `netz_aus_radien`, `nur_rest_radien`; vereinfacht bis aufs
  Volumen 0,1 % – rund hält es 0,02 % nie), an der Rückseite des Teils abgestochen gedacht
  (`erste_stelle`), mit dem Teil vereinigt, auf einem Nebenrechner (`radien_rechnen`); beim Quader
  wie der Befehl. Der Befehl im Menü verweist für einen Job an der Stange aufs Prüffenster (Knopf).
  Prüfteil Welle Ø 40 in Stange Ø 44: 51.675 mm³ (Welle 48.696), 1.675 Flächen.
  **Gebaut (P-2026-10-24-19, 0.280.0): 3+2.** Für einen Grundjob mit Ebenen (oder eine seiner Ebenen)
  rechnet der Befehl den räumlichen Rest nach allen Ebenen (`raum_material.nach_allen`), legt das
  Teil auf dieselben Strahlen (`abschnitte`) und baut daraus den Körper (`fertigteil.
  koerper_aus_abschnitten`): Voxel in Schichten des Rasters, wo das Teil fertig ist EINZUG darunter
  (`nur_rest_raum`), Stellen nur über Kante oder Ecke aufgefüllt (`gut_verbunden`), Surface Nets
  (dicht, mannigfaltig; längs z am Ende des Abschnitts genau), vereinfacht, mit dem Teil vereinigt,
  aufs Rohteil beschnitten – auf einem Nebenrechner (`abschnitte_rechnen`). Prüfteil Quader mit
  Tasche und Tunnel: 20 809 mm³ (Teil 20 789, der Rest in den Taschenecken), 0,5 s;
  `szenario_fertigteil_raum` (Langloch von links): genau das Teil, 12 Flächen.
  **P-2026-10-24-22 (0.280.3):** statt Surface Nets die würfelige Hülle (`blockflaechen`, am
  Schwenkteil 55 s → 4,9 s, und gültig); Bohrer, Anbohrer und Senker zählen im räumlichen Rest (als
  Kegel), ein Rückzug längs der Werkzeugachse wie Vorschub – vorher gab es nach einer Bohrung keinen
  Rest mehr (auch nicht für spätere Ebenen).
  **Nebenbei ein Netz gegen Fehlschnitte (P-2026-10-23-19):** Jedes Szenario schreibt
  `im_teil.txt` – je 3-Achs-Job die Zellen im Teil nach allen Operationen (`fertigteil.im_teil`,
  gezählt beim Schließen des Dokuments); Gewinde, Entgraten und fester G-Code der Szenarien stehen
  als „erwartet“ da. Volllauf 2026-10-23 (alle 165 grün): 96 Jobs aus 79 Szenarien, kein
  unerwarteter Schnitt ins Teil.
- **W-030 Wendelnut entlang fahren** – Manuel, 2026-10-18, an seinem `4achs_testteil_wendel`
  (Ø 80 × 65, runde Nut R 11, Steigung 60; liegt nur bei ihm in `~/freecad_cam/testteile`): „die
  wendel ist entgegen der drehrichtung ... da muss man sich was einfallen lassen das das dennoch
  sauber herzustellen ist ... dann muss man vll mal hinten anfangen um die wendel zu fahren ??“;
  „das rohteil entspricht mit 80 exakt dem fertigteil .. warum muss das nochmal mit dem schrupper
  abgefahren werden ??? is doch blödsinn“. Heute: Spirale rundum, Schruppen 85 % über dem fertigen
  Ø 80, Schlichten T3 25 min. Vorschlag mit Bild `docs/bilder/vorschlaege/wendel_entlang.png`:
  Schruppen, Vorschlichten und Schlichten der Nut nach (C und Z gekoppelt, alle Bahnen in einer
  Richtung, C dreht nicht zurück), 27 → ≈ 15,5 min. **Manuels Ja: „vorgewählt bei Wendelnut“** –
  der Assistent erkennt die Wendelnut und schlägt das Muster „Wendel“ vor, Spirale bleibt wählbar.
  **Gebaut (P-2026-10-18-81 bis -83):** Erkennen (`vierachs_wendel`), Schlichten „Der Wendel nach“
  vorgeschlagen (an Manuels Teil 28 Bahnen 11,6 min statt 14,2, überall 0,02), alle Kerne,
  Schruppen mit Haken „Der Wendelnut nach“ (nie über dem fertigen Ø 80, danach kein
  Vorschlichten nötig). Erledigt.
- **W-032 Ring mit Y: Schlitze in Wellen, der Kern von außen** – Manuel, 2026-10-18, zum Bild der
  Zeilen mit Y („was ist das ? .. da kann man nicht stolz drauf sein“; „auch hier einfach wellen
  fahren .. ausen ist doch frei also fahr das doch in einer morph form“). Zum Vergleichsbild
  (`docs/bilder/vorschlaege/ring_schlitze_wellen.png`, 13 gegen 17 min): „Wellen, als Haken
  vorbelegt“. Zum Kern der Bohrung: „wenn … man von ausen einfahren kann mit einem fräser der klein
  genug ist kann man das von ausen rausarbeiten .. wenn man von ausen nicht rein kommt eine helix
  fahren und dann morpfspirealen rausfahen ?? so wie immer“. **Gebaut (P-2026-10-18-86):** Haken
  „Schlitze in Wellen von außen“ (vorbelegt). Alle Sektoren bis auf die letzte Lage (am Grund, drei
  Sektoren mit je fünf Zeilen) fahren damit Wellen. Der Kern radial in Ringen von außen ist
  **verworfen** – Manuel, 2026-10-18, zum Bild mit dem Fräser im Schlitz: „ja okgut wenn man das so
  bearbeitet .. was nicht der plan ist … das bearbeitet man doch von vorne ;)“ → W-033.
- **W-035 Kein Zickzack-Einfahren** – Manuel, 2026-10-18: „Schau lieber nebenher ob … alle Zickzack
  einfahren weg sind!!!“ (Regel: Spezifikation Strategien Abschnitt 5 – nur in einer geschlossenen
  Nut, zu schmal für eine Helix). Durchsicht (Such-Agent, 2026-10-18), wo es noch entstehen kann:
  1. Räumen `_Lage._lauf` – Rampe hin und her, wenn kein Eingang passt (am Flansch in den Ecken
     des Rohteils). **Behoben (P-2026-10-18-91):** `_von_aussen_laengs` – vor `p0` in der Luft
     (rückwärts, sonst um bis 90° weggedreht) hinab und hinein. Erben: 3D-Schruppen, Stiche.
  2. Planfräsen `planfraesen_bahn._einfahrt` – Zeile beginnt im Rohteil, für eine Helix zu kurz.
  3. Kontur `kontur_bahn._rampe` – kurze Läufe ohne Helix und ohne Luft daneben.
  4. 4-Achs-Schruppen in Zeilen `vierachs_bahn._einfahrt` – keine Helix im Gebiet.
  5. Plan indexiert `vierachs_planbahn._einfahrt` – auf schrägen Flächen nie eine Helix.
  6. Mantelnut `vierachs_planbahn._mantelnut_punkte` – weder Helix noch „geschlossen“ geprüft.
  7. `schlicht_anlauf._rampe` (3D-Schruppen mit Rampenanlauf, 3D-Schlichten mit Grathöhe) – an jedem
     Schnittanfang mit Material darüber.
  In Ordnung: `nut_bahn._vollnut` (geschlossene Nut, zu schmal für die Helix). Nachzählen:
  `pruefstand.kehren_im_programm`, `vierachs_bahn.kehren`.
  **Nachgezählt 2026-10-23 (0.277.3, `kehren.txt` der 47 Szenarien, die an dem Tag liefen):**
  Kehren nur noch am Geist (STL): „3D-Schlichten T2“ 3 von 63 Rampen (Punkt 7,
  `schlicht_anlauf._rampe`: die erste Schnittstrecke ist kürzer als die Rampe, die Strecken dort
  sind offen) und „Rundum schlichten T2“ 1. Ohne Kehre zu fahren braucht dort einen Weg abseits
  der Schnittlinie – sicher nur mit der Hüllfläche, die `schlicht_anlauf` nicht hat (die
  Schnittlinie selbst ist das Einzige, was dort als frei bekannt ist). Ansatz: die Hüllfläche
  (oder das Netz) aus der Bahn mitgeben, dann eine Helix um den Anfang oder seitlich durch die
  Luft hinein.
  **P-2026-10-24-02:** Räumen auf einem geschlossenen Ring, der selbst umkehrt (ein Zipfel), mit
  der Helix statt der Rampe rundum – Ring von vorn 4 → 0 Kehren, Schwenkteile 1 → 0. Die übrigen
  sind keine verbotenen: „Plan indexiert“ an Drehteil, Mantelnut und Passfeder pendelt in einer
  geschlossenen Nut auf dem Mantel, so breit wie der Fräser (erlaubt, Abschnitt 5); die drei am
  Geist („3D-Schlichten T2“) sind Zeilenwenden auf der abfallenden Fläche – die Zeile endet und
  läuft 0,03 mm daneben zurück, die ganze Zeit fallend, also hält `kehren_im_programm` sie für eine
  Rampe (Programm ab Satz 51003). Offen nur „Rundum schlichten T2“ am Geist (1, nicht angesehen).
  **Nachgemessen:** Die drei am Geist kommen nicht aus `schlicht_anlauf` (der greift nur mit
  Grathöhe) – das 3D-Schlichten hat keine eigene Rampe; dort folgt die Bahn nach einem Eilgang
  der Fläche abwärts und wendet an einer schmalen Stelle, der Zähler nimmt das für eine
  Einfahrt. **Gebaut (P-2026-10-23-14, 0.277.4):** Punkt 7 für die Kugel – reicht die erste
  Strecke nicht für die Rampe, eine Helix durch den Anfang über der Hüllfläche des Teils
  (`schlicht_anlauf._helix`, `_hueller`), sonst wie bisher; mit flacher Stirn bleibt es beim
  Zickzack (dort gilt der Winkel gegen die Ebene, ungeprüft).
  **P-2026-10-23-18 (0.277.7), Punkt 3 (Kontur):** Ein Lauf, der nur im Zickzack ins Material käme
  (offen, keine Helix, zu kurz für die Rampe) und an eine Stelle grenzt, an der der Fräser nicht
  weiter passt, fällt weg (`_lauf`, `am_engpass`). Szenario-Volllauf (165): Zickzack nur noch
  beim 4-Achs-Schlichten am Geist (1).
  **P-2026-10-24-13 (0.279.4):** Die am Geist ist keine – die Spitze steht quer versetzt
  (q = −11,5), die Rundachse dreht am Anfang 32° um den Berührpunkt, r fällt, gegen das Teil
  bewegt sich die Spitze 0,03–0,1 mm je Satz. `vierachs_bahn.kehren` zählt als Sinken jetzt
  Δr − q·Δφ. **Dabei gefunden:** An den Ecken der Querbahn (hinauf, oben drehen, hinab) fuhr der
  Fräser längs seiner Achse im Schnittvorschub – am Geist beim Schlichten 78 Stücke hinauf
  (1,06 m, 89 s) und 74 hinab (1,38 m, 115 s). Hinauf jetzt im Freivorschub (`_hinauf_frei`; nicht
  mit Hals, Lollipop, Schwalbenschwanz). **Offen:** hinab schneller – frei gilt bei 4 Achsen nur
  über der Stange (P-2026-10-11-27, das Schrupp-Modell war keine sichere Obergrenze); dafür
  bräuchte es einen sicheren Materialstand für 4 Achsen (Voxel wie `voxelstange`).
  **Abgewogen (2026-10-24):** `voxelstange` nach dem Schruppen gäbe ihn (der Fräser des Modells
  liegt im echten, das Schruppen nimmt dort eher weniger – sicher). Am Geist kostete das beim
  Anlegen je Schlichtoperation etwa 30 s Rechnen und spart an der Maschine zusammen gut 2 min
  (Schlichten 71 Wege hinab, 114 s; Vorschlichten 39 s) – vorerst nicht.
  **Nachgesehen (P-2026-10-24-27):** Die Eilgänge hinab über dem Rest (`_ueber_dem_rest_hinab`)
  nutzen das Restmodell, das P-2026-10-11-27 als nicht sicher fand – im Voxelmodell an Nase und
  Geist nachgefahren: kein Eilgang, kein freier Satz nimmt Material.
  **Versucht und zurückgenommen (2026-10-24 nachts):** dieselbe Regel für das Hinab an den Ecken
  der Querbahn (Freivorschub bis Sicherheit über den Rest) – am Geist im Voxelmodell 12 neue freie
  Sätze mit Material (105 Voxel à 0,5 mm). An den Ecken unterschätzt das Restmodell, was das
  Schruppen stehen ließ; schneller hinab dort nur mit einem echten 3D-Materialstand.
  **Gemessen (2026-10-24 nachts):** Was mit einem echten 3D-Materialstand (Voxel 0,5 mm nach dem
  Schruppen, Fräser + 1 mm) im Schnittvorschub frei fahren könnte: Geist Schlichten 2,0 m von
  26,5 m (dazu 2,1 m schon frei), Vorschlichten 0,5 m – zusammen gut 3 min; Nase 0. Dafür bräuchte
  jedes „Anlegen“ das Voxelmodell (am Geist rund 30 s je Operation) – vorerst nicht.
- **W-036 Alle Kerne – Durchsicht** – Manuel, 2026-10-18: „Schau lieber nebenher ob alles auf mehr
  CPUs rechnen“. Befund (Such-Agent): Rechnet FreeCAD eine Operation neu (`opExecute` → `rechne`,
  bei „Anlegen“ und jeder Änderung), läuft die Bahn im Hauptprozess auf einem Kern – nur Teilschritte
  (Hüllfläche, Räumen-Varianten zu dritt, Flanke, Normalen, Abtrag in Streifen) gehen an die
  Nebenrechner; `freiwege.schneller` nach jeder Operation auf einem Kern; 3D-Schruppen: 3 Varianten
  nacheinander; 3D-Schlichten: bis 6 Richtungen nacheinander; Räumen-Adaptiv-Kern je Fläche und Lage
  nacheinander; `last()` reines Python. **Fehler:** `hoehenfeld._je_zeile_verteilt`,
  `schlichten3d_bahn._Genau._verteilt`, `angestellt` und `gui_vierachs` (4788) warten in der
  Neuberechnung mit `nr.ereignisse` (Maus und Tastatur) statt `ereignisse_ohne_eingaben` – der
  Absturz von P-2026-10-10-45. Das Netz-Gedächtnis ist in den Nebenrechnern aus (jede Vorschau
  vernetzt neu). Plan: der Fehler, dann 3D-Schruppen/-Schlichten verteilen, dann die Neuberechnung
  der Operationen auf die Nebenrechner.
  **Gebaut:** der Fehler (P-2026-10-18-91); 3D-Schruppen: die Varianten gleichzeitig auf den
  Nebenrechnern (P-2026-10-18-93).
  **Gebaut (P-2026-10-18-94):** Die Hüllfläche des Schaftfräsers (`vierachs_huelle.schaftfraeser`,
  für Schaft und Halter beim Schruppen) auf allen Kernen – am Geist rechnete sie 160 s auf einem.
  Messen: `CAMADDON_AUFTRAEGE=<Datei>` (je Auftrag Beginn, Dauer, Funktion) und
  `CAMADDON_PROBEN=<Ordner>` (Stapel der Nebenrechner alle 0,25 s). **Offen:** der Adaptiv-Kern
  beim Räumen Lage für Lage (die Lagen hängen über den Materialstand voneinander ab – vorrechnen
  auf Verdacht, Treffer über `_ADAPTIV`); 3D-Schlichten: die teuren Teile (Hüllfläche je Zeile,
  genaue Höhen) laufen schon verteilt, die Richtungen nacheinander.
  **Gemessen (P-2026-10-23-03, Geist im 4-Achs-Assistenten, 294 s):** im Mittel 18,7 von 24
  Kernen; allein auf einem Kern noch: STL → Körper 9 s in **einem** Nebenrechner
  (`stl_teil.koerper_rechnen`, makeShapeFromMesh), danach gut 6 s im Fenster (die Form aus dem
  Nebenrechner lesen – `nebenrechner.Form.form` –, `vermesse_achse`, `richte_ein`), beim „Anlegen“
  gut 4 s (`opExecute` → `bahn_fuer`/`befehle` im Fenster). Messen: `cpu_mitschnitt.py` und
  `cpu_auswerten.py` in `~/freecad_cam/wip/pruefhelfer/`.
  **Geprüft und verworfen (2026-10-23, nach P-2026-10-23-10): den Adaptiv-Kern auf Verdacht
  vorrechnen.** Gebaut als Vorlauf über alle Flächen und Lagen einer Variante (Schlüssel wie
  `_ADAPTIV`), am Testteil gemessen: kein Gewinn. Gleiche Lagen teilen sich das Ergebnis schon
  über `_ADAPTIV` (eine Insel 30 hoch, 7 Lagen zu 5 mm: ein einziger Kernaufruf); die teuren
  Aufrufe am Testteil gehören zu verschiedenen Flächen, und die zweite liegt höher als die erste
  – was die erste räumt, ändert Material und Gebiet der zweiten (Schlüssel geprüft: 1 von 3
  getroffen, der teure 2,6-s-Aufruf nicht). Was helfen könnte: die genaue Bahn des Räumens schon
  während der Vorschau im Hintergrund rechnen (die Vorschau rechnet adaptiv nur grob) und beim
  „Anlegen“ übernehmen, wenn Materialstand und Werte gleich sind.
  **Gebaut (P-2026-10-23-12, 0.277.3):** Nach einer Räumen-Vorschau mit „adaptiv“ rechnet ein
  Nebenrechner die genaue Bahn (`bearbeitung_vorschau.raeumen_genau`, je Block die letzten vier)
  und schickt die Ergebnisse des Kerns zurück (`raeumen_bahn.adaptiv_benutzt`); „Anlegen“ und
  „Ändern“ holen sie ab (`_genau_abholen`, `adaptiv_merken`). Testteil: „Anlegen“ im Fenster
  11,0 → 7,0 s, alle drei Kernaufrufe von Räumen T1 getroffen, die Programme gleich wie vorher.
  Offen: das Räumen danach (T3) – sein Materialstand kommt im Assistenten aus der groben Bahn
  davor, beim „Anlegen“ aus der genauen.
  **Befund (P-2026-10-18-95):** Das Fenster rechnet am Geist selbst etwa 10 s; beim Warten
  verteilt es 9 500 Unteraufträge (je Takt alle 24 Arbeiter lesen, `lebt`, Speicher) – möglich:
  nur die lesen, die etwas geschickt haben (`connection.wait` liefert sie).
  **Gebaut (P-2026-10-24-14, 0.279.5):** Nachgemessen lag es woanders – wartete ein Auftrag auf
  Speicher, gingen je Takt alle freien Arbeiter die ganze Warteschlange durch, dazu je Verteilen
  `_ausfuehrbar` und je fertigem Auftrag `_nachkommen_abbrechen` über alle. 2 000 kleine Aufträge:
  9,0 → 0,8 s im Fenster; Geist 115 → 100 s Fenster-CPU. Was das Fenster am Geist sonst rechnet,
  ist noch offen. Proben („haupt“, Geist, 906 je 0,25 s): 727 warten in `_ruhen` (keine
  CPU), 27 in `_belegt_von` (/proc/<pid>/statm je Arbeiter, `_arbeit_messen`) – als Nächstes
  nachsehen; der Rest des Fensters (100 s CPU) liegt außerhalb des Addons (Zeichnen, C++).
  **Nachgesehen (2026-10-24):** `_belegt_von` kostet 5 µs je Lesen (0,5 ms je s) – die Proben
  fallen dort nur hin, weil das Lesen die GIL freigibt. **Kerne am Geist:** mit 10 GB (Szenario)
  13,4 Kerne im Mittel, 421 s; mit 26 GB 19,5 Kerne, 433 s – die Summe der Auftragszeit wächst mit
  (`je_stellung_stueck` 3 174 → 4 770 s, 21 048 Aufträge). 12 echte Kerne sind dort ausgelastet;
  schneller nur mit weniger Arbeit (die Hüllfläche je Stellung für das Schlichten mit Y).
  **P-2026-10-24-15 (0.279.6):** „Anlegen“ rechnete die Schruppbahn der Vorschau neu – seit 0.279.4
  fehlte der Vorschau `hinauf_frei` im Schlüssel. Geist 421 → 270 s; das Szenario prüft es jetzt.
  **Verworfen (2026-10-24): die Halterprüfung anders verteilen.** Am Geist 72,6 s auf etwa 9
  Kernen (im Szenario mit 10 GB; jeder Arbeiter hält das Netz). Reihum verteilt: 222 s
  (`netz.kapseln` fragt je Block den ganzen Bereich ab, 3,4-mal so viel Rechenzeit); kleinere
  Stücke (8 je Arbeiter, ab 100): 70,8 s – kein Gewinn.
  **Wo die Rechenzeit am Geist hingeht (gemessen 2026-10-25 nachts, `CAMADDON_AUFTRAEGE`):** die
  Schrupp-Vorschau mit Sektorzeilen und Y – `je_stellung_stueck` 2 052 von gut 3 100 CPU-s (116 s
  Wanduhr auf allen Kernen), 2,98 Mio. Stellungen in 219 Aufrufen; doppelt nur 6 % (innerhalb eines
  Aufrufs), über die Lagen nichts, weil die Zeilen quer je Lage anders liegen. Danach
  Schaftfräser-Hülle 722 s und Halterprüfung 587 s. Weniger Arbeit nur mit Zeilen auf einem festen
  Raster (dann je Stelle einmal für alle Lagen) oder längs angepasster Dichte – beides ändert die
  Bahnen; nicht ohne Bild für Manuel.
  **P-2026-10-24-25 (0.280.6):** STL → Körper ohne Nähen (`stl_teil._schale`): am Geist 7,2 →
  4,7 s im einen Nebenrechner am Anfang. Danach rechnet das Fenster gut 6 s allein: die Form
  lesen, `richte_ein` und die Einfahrbewegung des Teils (70 Bilder mit dem Netz des Geists) –
  Zeichnen, nicht verteilbar.
- **W-041 Postprozessoren „perfekt“ für alle verbreiteten Steuerungen** – Manuel, 2026-10-25
  („generell ... für die bekantesten steuerungen einen post prozessor bauen der perfetkt ist“;
  abends auf die Frage, welche zuerst: „alle !“). Siemens 840D (CYCLE800, Bohrzyklen, TRAORI),
  Heidenhain TNC 640 (Zyklen 200 ff., PLANE, M128), Fanuc/Haas (G68.2, G43.4, G81–G89), dazu
  neue: Okuma OSP, Mazak (EIA/ISO), Brother, GRBL. Ohne Maschine nicht prüfbar – nach den
  Handbüchern, beim Nachlesen geprüft (programm_pruefen).
  **Stand 2026-10-25 nachts:** gebaut GRBL, Mazak, Werkzeugliste und Sprungmarken im Kopf bei
  jeder Steuerung, Gewindebohren synchron/mit Ausgleichsfutter, Werkzeugvorwahl, Hochlauf,
  Nullpunkt aus dem Job (Haken aus, Frage 3), Satznummern ≤ 5 Stellen, Heidenhain-Schraube als CP,
  G94 im Kopf, Meldung beim Messstopp, Fanuc G68.2 (Haken aus), Rundachsen nach CYCLE800() auf 0,
  Programmnummer je Job, Bohren an der Drehmaschine ausgeschrieben, Drehmaschine ohne Y; die
  Gegenprobe (Vorschub, Eilgänge, jeder Haken jeder Steuerung). **Manuels Antworten
  (2026-10-26):** TRANSMIT/TRACYL hat die CLX550 („ja“ – TRANSMIT gebaut, 0.312.0; TRACYL
  nicht, es rechnet auf einem Radius); kein Handbuch für Okuma und
  Brother („nein“ – nicht gebaut); Nullpunkt-Haken vorbelegt an („ja“ – 0.311.5); Gewinde an der
  CLX550 macht er in ShopTurn („nicht relevant“ – an der Drehmaschine bleibt der Hinweis); große
  Programme an der 840D: „keine Ahnung“ – kein EXTCALL; ein roter Block sperrt „Anlegen“ weiter
  („nein“). **Stand 2026-10-26:** TRANSMIT (Siemens, Haken) gebaut; die Gegenprobe liest auch
  woodWOP (dabei gefunden: Kreise bis 0,32 mm neben der Bahn – behoben, 0.312.3), im Klartext Pol
  und Drehsinn, die Drehmaschine (X im Durchmesser, C4 modulo, jeder Haken) und 3+2 bei acht
  Steuerungen. **Herbert (Forum, 2026-10-26):** ab Mitte November kann er an der Homag der HWK eine
  MPR-Datei erstellen und den genauen Typ nennen (MPRs der Vorgängermaschine passten dort nicht).
  **Offen:** Haas G268 (Vorzeichen der UMC ungeprüft); Fanuc G12.1/Haas G112 (X im
  Radius oder Durchmesser je Parameter).
- **W-039 Der Assistent fragt, wie man vorgehen will** – Manuel, 2026-10-25 (Antwort auf Frage 6,
  die aus seinem Vorschlag zu Frage 4 kam: „hey wie willst du vorgehen sollen wir erst vorbohren …
  oder sollen wir alles rausschruppen und dann schlichten“): „ja irgendwie mehr abfragen wie der
  benutzer das teil bearbeiten wollen würde .. so generell mehr abfragen was der nutzer gerne
  machen würde ... aber wirklich als frage ;) ... und vll mit bildern erklärt oder das man ne
  kleine vorschau einbaut ... "weg 1 ist so und so [vorschau button] weg 2 ist so und so [vorschau
  button]"“. Plan: in Schritt 2 eine Frage „Wie willst du vorgehen?“ – je Weg ein Satz, seine Zeit
  am Teil und ein Knopf „Vorschau“, der ihn im 3D zeigt (Bahnen in ihrer Folge); vorbelegt der
  schnellste, gewählt erst auf Klick. Wege zuerst: wie vorgeschlagen; erst vorbohren, dann räumen,
  dann schlichten; erst alles schruppen, dann alles schlichten. Neue Wege nur nach Rücksprache.
- **W-038 5-Achs-Testteil „tief“** – Manuel, 2026-10-23: „ich habe ein neues 5 achs testteil
  erstellt für später ... es muss von face 1 runter auf face23 mit allen konturen bearbeitet
  werden“. Datei `~/freecad_cam/testteile/testteil5achstief.FCStd` (nur bei Manuel, nicht im
  Repo): Block 80 × 80 × 93,3, Face1 oben bei Z 90, Face23 Boden bei Z 40 (50 tief). Die Wände
  hängen 8,5–10° über (oben ±30, unten ±36,5), Rundungen R 7 am Boden. Am 2026-10-25 hat er es
  freigegeben („ich will doch nur die tasche da herraus fräsen mit einer 5 achs fräsmaschine mit
  einem langen halter heist ich muss ausweich kippen haben“) und den Weg genannt: von oben mit
  Helix und Morph-Kreisen schruppen, an den Kanten anstellen, bis mit dem Schruppfräser alles
  weg ist, dann die Wand mit dem Kugelfräser schlichten.
  **Fertig:** P-2026-10-25-20 (die Tasche unter der Öffnung erkennt das Räumen, Ringe von innen
  nach außen, 2 min); P-21 (die Flanke an überhängenden Wänden, erst Umläufe je ae davor, 64
  Umläufe, 6 min; an der G550 die Flanke nach der Ebene „von oben“). **In Arbeit:** die Kugel
  unter dem Rand (`hinterschnitt_bahn.py`: Höhenlinien, Achse um Wandneigung + 4° gekippt).
  **Erledigt (gesehen 2026-10-26, 0.312.x):** Der Assistent legt am Teil „tief“ nur noch Räumen
  (Ebene von oben), Flanke, 3D-Schlichten und Restschlichten an – kein „3D-Schruppen T1“ mehr.
  **War offen:** ein leeres „3D-Schruppen T1“, das der Assistent anlegt (die Vorschau sieht mehr
  Rest als das genaue Räumen lässt). Seit 0.311.3/0.311.4: Eine Operation nur aus Eilgängen
  bekommt im Programm keinen Werkzeugwechsel und wird beim „Anlegen“ gar nicht erst behalten.
  **Aber:** Das alte „3D-Schruppen T1“ hatte 1115 Sätze – „leer“ hieß dort wohl Fräsen in Luft;
  das trifft diese Regel nicht. Am 2026-10-26 nachts kam `szenario_tief` (Kopie) nicht mehr bis
  zum Anlegen: 3D-Schlichten meldet „Schaft oder Halter stoßen überall an … T3 ist dafür zu
  kurz“ – mit Manuel ansehen (die Kugel ist hier „in Arbeit“).
- **W-037 Messspitzenhalter von vorn: Ringnut und Fase** – Manuel, 2026-10-18 (Bilder): Im Ring
  zwischen Bund Ø 15 und der Fase außen fuhr das Planfräsen mit dem 6er Zeilen („totaler
  scheissdreck … einfahren wie in eine nut und mit wellen rauskauen und dann noch die ränder
  schlichten“), das Abfahren trug die Stange nicht ab („kein abtrag vom rohteil“); „je nachdem ob
  die y achse ausreicht … c achse drehen und mit y weiter arbeiten oder einfach nur die c achse
  drehen lassen“. **Gebaut (P-2026-10-23-01):** Ringnut rundum in der „Nut“ (Helix bei +X, Bögen
  oder Wellen einmal herum, Vollnut als Wendel; „Schlichten danach“ beide Ränder als Nut „nur
  schlichten“), niedrige Ränder und Fasen zählen als Wand, Abfahren der Stange von vorn als
  Scheibe; Y/C wie bisher (`stirnseite`: an der CLX reicht Y, C dreht nicht). **Offen:** die Fase
  0,6 × 45° außen – *erledigt P-2026-10-24-01:* der Block „Fase“ (angeklickt: Schaftfräser in
  Stufen, Fasenfräser auf Frage; über „Alles“ nicht).
  „Alles aus dieser Aufspannung“ an diesem Teil (P-2026-10-23-02 nachgezogen: keine Stirn ohne
  Rohteil darüber, Räumen gibt der Nut ab, „Schlichten danach“ mit ihrem Fräser) – **noch offen:**
  die 3D-Blöcke an der Fase – *erledigt P-2026-10-24-01* (Fasen nimmt nur der Block „Fase“).
  Die drei Senkungen ohne Kegelsenker: *P-2026-10-24-20* – unter „Nicht fertig“ das Angebot, sie mit
  einem Fasenfräser ihres Winkels zu senken (Knopf „T… nehmen“), wenn seine Spitze in die Bohrung
  passt.
  Seit P-2026-10-23-06/07: „Bohrung fräsen“ fräst
  die Ø 8,5 und nennt die Ø 2,5 für den Bohrer, bietet den passenden Fräser an; das Räumen gibt den
  Haken ab, wo vor den Wänden kein Rohteil steht und die Nut die Gründe fräst.
- **W-034 C-Ring aus Platte oder aus Rundmaterial – beides, wählbar** – Manuel, 2026-10-18, zu
  Frage 1 (Rohteil des Beispiels `c_ring_nut_3achs`: Platte 65 × 65 × 12 oder vorgedrehter Ring
  Ø 60 × 10): „naja es muss beides funktionieren .. und auswählbarsein ... wenn rt welle d60 ist
  muss man ausen nix machen ...“. **Stand:** „Bearbeitung“ ohne Job, „Alles aus dieser
  Aufspannung“, Testkiste (T1 Ø 12, T2 Plan 50, T3 Ø 6, T4 Ø 20) – bei beiden Rohteilen (Quader
  mit Maßen 65 × 65 × 12, Aufmaß oben 1; Zylinder Ø 60, oben 1, Umfang 0, unten 1) legt sie nur
  „Kontur T1“ an: Oberseite nicht plan, Mantel nicht, die Ringnut nicht (Ø 12 passt nicht, „Nut“
  rechnet gar nicht mit), Einfahrten außen in der Luft (Platte 4,7 m Eilgang, Rundmaterial fährt
  trotzdem außen herum). Gleiche Ursache wie W-033. **Plan:** Oberseite plan; Räumen über alles –
  Böden und die Gebiete bis zur Unterkante in einer Operation, vom Rand des Rohteils her (beim
  Rundmaterial steht außen nichts, nur Schlitz und Bohrung); die Ringnut als offene Nut in D-Bögen
  mit dem Fräser, der hineinpasst (T3); Wände mit „Schlichten danach“; die Kontur nicht mehr als
  Schruppen für durchgehende Wände, die das Räumen schon nimmt. Danach das Beispiel mit beiden
  Rohteilen (zwei Jobs).
  **Gebaut (P-2026-10-18-88, -89):** Nut neben anderen Flächen, Räumen behält den Haken, Messstopp,
  Schlichten nach allem Schruppen (0.266.2). Auf Manuels Antwort zur Frage „Räumen über alles
  statt Kontur?“ – „das sollte eine generelle regel sein ... keine luftfahrten wenn luftfahren
  solten die schnell passeieren !!! und wenn rohteil schon fertigteil durchmesser hat ... dann muss
  man da auch nimmer drüber juckeln !“ (jetzt Grundsatz 5 in `spezifikation_strategien.md`):
  Räumen über alles bis zur Unterkante auch neben Böden, die Kontur lässt diese Wände und die ohne
  Rohteil davor aus; das runde Rohteil im Materialstand eine Zelle eingezogen; der Adaptiv-Kern
  sieht Inseln nur in Reichweite von wegzunehmendem Material (sonst fuhr er gezackt um den Mantel
  durch die Luft – Manuel: „warum ist der werkeugweg der ausenrum geht so zackig“). C-Ring:
  Platte Räumen T1, Nut T3, Messstopp, Wände schlichten; Rundmaterial dasselbe ohne Mantel.
  **Gebaut (P-2026-10-18-90):** Zur Frage „Im engen Schlitz der kleinere Fräser?“ (Bild
  `docs/bilder/vorschlaege/cring_schlitz_fraeser.png`): „Ja, dort der kleinere“. Räumen lässt
  Gebiete hinter einer Engstelle schmaler als 2 D aus, wenn die Kiste einen kleineren Fräser hat;
  „Rest räumen“ nimmt sie mit dem größten, der bequem hineinkommt, von außen in Wellen – nur sie.
  **Gebaut (P-2026-10-18-97, 0.269.0):** das Beispiel `c_ring_nut_3achs.FCStd` mit beiden Rohteilen
  – zwei Jobs, „C-Ring aus Platte 65 × 65 × 12“ und „C-Ring aus Rundmaterial Ø 60“; derselbe
  Fräser mit demselben Einsatz bekommt beim Anlegen einen Controller (P-2026-10-18-98).
  C-Ring: Rundmaterial Räumen T1 (oben) 1,0 + Rest räumen T3 2,5 min; Platte 2,9 + 2,4 min.
  **Offen:** Die Variante „morph“ bricht mit jedem Materialstand ab (`_KeinMorph`) – für eine
  geschlossene Tasche Helix und Morph-Spirale (Manuel) gibt es so nicht; das Beispiel mit beiden
  Rohteilen (zwei Jobs).
  **P-2026-10-24-17 (0.279.7):** Der Morph ist die Variante offener Flächen mit Zapfen (in einer
  Tasche fahren immer die Ringe von innen nach außen mit Helix). Er gilt jetzt auch mit
  Materialstand, wenn das Material überall, wohin der Fräser kommt, noch bis zur ersten Lage
  steht (nach dem Planfräsen davor) – Zapfen 2,70 min wie ohne Stand. Wo davor schon etwas
  herausgefräst ist, bleibt er gesperrt.
  **P-2026-10-24-18 (0.279.8):** Die Morph-Spirale in der Tasche gebaut (`_ringe_morph_tasche`,
  hinter `morph_tasche`, aus). Dabei gefunden: In Taschen wählt das Räumen Adaptiv, obwohl die
  Ringe fein gerechnet die Last halten und halb so lang brauchen – **Frage 2** (OFFENE_FRAGEN,
  Bild `docs/bilder/vorschlaege/tasche_ringe_morph.png`).
- **W-033 Ring von vorn statt radial** – Manuel, 2026-10-18, zum Bild mit dem radialen Fräser im
  Schlitz des Rings (`beispiele/ring_4achs_planbearbeitung.FCStd`, drei Segmente, Schlitze, Bohrung):
  „man könnte hier ja auch sozusagern von vorne reinfahren ? .. und auch her wellen bearbeiten aber
  für was will man das so bearbeiten ? das bearbeitet man doch von vorne ;)“; dazu seine Regel „wenn
  … man von ausen einfahren kann … von ausen rausarbeiten .. wenn man von ausen nicht rein kommt eine
  helix fahren und dann morpfspirealen rausfahen“. **Stand heute** (Stangen-Job auf der
  Beispiel-Drehmaschine, „Bearbeitung“ von vorn, „Alles aus dieser Aufspannung“, T1 Ø 4): Räumen nimmt
  nur die vier Böden (7 min, Ringe über die Stirn, adaptiv in den Nuten), die Wände bis zur
  Unterkante fährt die Kontur (28 min, 11 m Vorschub, 18 m Eilgang kreuz und quer) – zusammen 35
  gegen 17 min radial mit Wellen; „Bohrung fräsen“ ist angehakt, obwohl Ø 4,2 nicht geht (der Grund
  steht rot am Haken, „Anlegen“ tut nichts). Ein axialer T2 Ø 10 in der Kiste wird nicht gewählt.
  **Plan:** Räumen über alles von vorn – Böden und die Gebiete bis zur Unterkante in einer
  Operation, von der Stange her in Ringen, in den Schlitzen Wellen, der Kern über die Schlitze (sonst
  Helix + Morph-Spirale); die Kontur nur zum Schlichten; der axiale Fräser, der passt. Erst Bild mit
  Zeiten, dann Manuels Ja (Vorgabe ändert sich).
  **Gebaut (0.266.1, 0.267.0, P-2026-10-18-96):** Von vorn nur Fräser im axialen Halter (ohne einen
  sagt es rot an jedem Haken, mit dem Knopf „Werkzeugverwaltung …“); Räumen über alles bis durch –
  Manuels allgemeine Regel aus Grundsatz 5 („das sollte eine generelle regel sein“), damit ist das
  Ja zur Vorgabe da. Am Ring mit T2 Ø 10 axial: Räumen T2 (etwa 6 min: außen herum, Schlitze,
  Bohrung), Nut T2 (die Ringnuten), Messstopp, Wände schlichten T2 (2 min) – zusammen etwa 9 statt
  35 min, kein Zickzack. Bild `docs/bilder/vorschlaege/ring_von_vorn.png`; Prüfung
  `tests/gui/szenario_ring_vorn.py`.
- **W-031 Vorschlichten als Haken** – Manuel, 2026-10-18 (gelber Satz „Nach dem Schruppen greift die
  Kugel stellenweise …“): „das man hier vll noch die möglichkeit dann gibt "vorschlichten" als hacken
  anzubieten .. aber über dem schlichten das ganze ... zwischen schruppen und schlichten“. **Gebaut
  (P-2026-10-18-80):** Haken „Vorschlichten“ unter dem gelben Satz, angehakt, sobald der Satz gelb
  ist (abwählbar); die Kugel des Schlichtens mit ihrem Einsatz „Schruppen“ (sonst „Schlichten“) auf
  das Aufmaß des Schruppens, Kammhöhe höchstens ein Drittel davon, nur das Stück längs, wo die Kugel
  viel nähme (± Radius). „Anlegen“: „Rundum vorschlichten T2“ zwischen Schruppen und Schlichten (ein
  Messstopp danach). Darunter grau, was die Kugel nach dem Vorschlichten noch höchstens nimmt.
- **Nacht zum 18.10., zweite Hälfte (P-64 … P-69):** Voller Testlauf (121) fand drei
  Simultan-Tests rot seit P-2026-10-17-22 – das 3D-Schruppen vernetzte die gewählten Flächen am
  Original; daraus die Regel „nur Kopien vernetzen“ an allen Stellen (P-64, P-68: Vermessen im
  4-Achs-Assistenten und Voxelmodell mit 0,01 mm, 3D-Entgraten, Zugang, Prüfbild). Stirnseite ohne
  Y: auch die ersten Sätze ohne Y-Wort (P-64); Stangen-Job an der gemerkten Spannlänge erkannt,
  nicht an ihrem Wert (P-65). Fenster: Die Bahn am Werkstück im Prüffenster je Operation mit numpy,
  im Takt (Simultanbeispiel 1,6 → 0,35 s Pause; P-66); Materialstand in einer 3+2-Ebene mit
  Vorprüfung (Geist als 8-Eck-Stange 1,13 → 0,81 s; P-67); Abfahren an der Nase 3,85 → 3,28 s
  (P-69). Fünf Prüfdateien schreiben nicht mehr in `beispiele/grob_g550_freiform/assets`.

## Offene Bugs

Offen: B-033 (Frage 3) und B-036 (unten). B-001 bis B-019 sind behoben (Belege im Verlauf; B-017 und B-018 in P-2026-10-10-35 bis -39, B-019 – eine Nadel nach dem Adaptiv-Kern – in P-2026-10-11-84);
B-020 (ein Teil als Link in der Maschine angeklickt – der Assistent legte den Job im Dokument der Maschine an: „PropertyLink does not support external object“) behoben in P-2026-10-16-42. B-021 (FreeCADs Assembly ging mit dem Addon nicht mehr: „isInEditMode“, keine Bauteile einlegbar) behoben in P-2026-10-16-11; B-022 (eine Nut quer durch den Klotz galt mit 1 mm Aufmaß als geschlossen und „zu breit“, seit P-2026-10-16-07) behoben in P-2026-10-16-26; B-023 (mit Aufmaß am Boden trat Räumen nicht mehr an – die Bahn lag höher und galt als „Fläche nicht erreicht“, seit P-2026-10-16-05) behoben in P-2026-10-16-27; B-024 (seit P-2026-10-12-170 weicht die Rundum-Schruppbahn dem Halter aus – „Halter stößt an … länger ausspannen“ kam nicht mehr, im 4-Achs-Assistenten wie in „Kollision prüfen“; `szenario_vierachs_ausspannen` und `szenario_pruefen_ausspannen` rot) behoben in P-2026-10-16-33; B-025 (seit P-2026-10-12-170 hielt beim Schruppen mit der Querachse der Schaft die Spitze zu hoch – gerechnet auf dem Strahl durch die Stangenachse statt in der versetzten Stellung des Fräsers; an der Nase blieb für die Kugel bis 16,8 mm² je mm Rest, `test_vierachs_frei` rot) behoben in P-2026-10-16-37; B-026 (am Drehteil meldete die Kollision „Plan indexiert … im Eilgang durch Rohteil, das dort noch steht – bis 1,53 mm tief“: der letzten Lage fehlte am Rand der Fläche ein Stück jeder Zeile, und das Modell der Stange kannte bei Querversatz die Flanke des Fräsers nicht) behoben in P-2026-10-16-57. **Offen (gefunden 2026-11-06 mit `~/freecad_cam/wip/pruefhelfer/nc_pruefen.py` über die NC-Ausgaben des
vollen Szenario-Laufs, abgelegt in `~/freecad_cam/wip/laeufe/2026-11-06/` als Vergleichsstand):**
B-027 „Nut schlichten“ an der durchgehenden Nut (szenario_nut_durch): am offenen Ende X 86 fuhr es Y 27 →
29 im Freivorschub, zurück nach 27, dann nach 33 – zwei Züge der Kontur, die sich dort treffen. Behoben in
0.349.1 (`freiwege._ohne_rueckweg`).
(Der zweite Fund – Planfräsen am Klotz, am Zeilenende 1,5 mm zur vorigen Zeile und zurück – ist die
gewollte Wandfahrt, `planfraesen_bahn._wandfahrt`: kein Fehler.)
B-028 Bahn unter dem Rand (3D-Schlichten, Teil „tief“): Ihre schnellen Wege waren nur gegen das Teil
geprüft, die erste Anfahrt ging mit 10 m/min in den Keil, den das Räumen stehen lässt. Behoben in 0.349.2
(`flanke_frei.kugelwege_pruefen`): Der Weg endet vor dem Material, der Rest taucht ein; ist das Material
nicht zu lesen, geht unter dem Rand kein Weg schnell.

**Offen – von der Sicherheitsprüfung am 2026-11-13 gemeldet, je mit Prüfdatei** (die Zweifler brachen am
Nutzungslimit ab, ich habe die Fälle selbst nachgestellt; Prüfdateien unter
`~/freecad_cam/wip/pruefung_1113/`):

- B-029 3D-Schruppen, Rohteil steht über dem Teil: **behoben in P-2026-11-13-06 (0.366.6)**, selbst
  nachgestellt.
- B-030 Kontur, Schlichtzug im Eilgang ins Rohteil: **behoben** – die enge Nut in P-2026-11-13-07
  (0.366.7), die Stücke hinter einer Insel in P-2026-11-13-12 (0.367.4).
- B-031 Kontur 0,06 mm in einer anderen fertigen Wand: **behoben in P-2026-11-13-10 (0.367.2)** – an
  geraden Strecken einer Wand gilt kein Sehnenspiel mehr (`GERADE_SPIEL` 0,005). Offen dazu: Das Ein- und
  Ausfahren darf weiter `WAND_SPIEL` 0,05 mm näher an eine Wand (`_lauf`, `mindest`).
- B-032 Kontur, Wand mit gestufter Unterkante: **behoben in P-2026-11-13-11 (0.367.3)** – je höherer
  Stufe der Unterkante eine eigene Wand (`kontur_bahn._stufen`).
- B-033 **3D-Schlichten fährt neben dem Teil unter die Endtiefe** (**behoben in 0.372.1**, P-2026-11-14-07 –
  nachgestellt und gemessen; vom Zweifler gefunden): Reicht eine gewählte Fläche bis zum Teilboden, geht die Spitze neben dem Teil bis 1,7 mm
  unter Boden und Endtiefe. Ins Teil geht nichts; gefährlich nur, wenn dort Unterlage oder Spannmittel
  stehen. Ob unter die Endtiefe gefahren werden darf, ist eine Werkstattfrage – gestellt als Frage 3 in
  OFFENE_FRAGEN.md.

- B-037 **4-Achs an der 5-Achs Tisch/Tisch mit A: „Auf der Maschine prüfen“ meldet Anstöße** (**behoben in
  0.376.0**, P-2026-11-15-04: Falsch war nur der vorgeschlagene Nullpunkt der Prüfung – eine Stange quer zu Z
  lag wie ein Quader auf dem Tisch, 50 mm unter A; das Programm war richtig, A steht dort nach DIN
  umgedreht. Jetzt liegt die Stange auf der Rundachse, auch in „Programm schreiben“ und der
  Simultanplanung; Spitze 0,000 mm neben der Bahn statt 20,7. (2) ist echt und mit der neuen Lage „C, A
  −90°“ erledigt; gefunden
  am 2026-11-15 an der Kurvennut, Beispielmaschine Tisch/Tisch, Ø 8, Halter ER32/SK40). (1) „Die Schneide
  fährt ins fertige Teil“ (Satz 80, A −23,868) – in derselben Prüfung sagt der Rest aber „nirgends ins
  Teil“, und das Programm trägt an der Stelle A +23,868: Kollisionsprüfung und Programm zählen A
  gegensinnig, oder die Lage des Teils auf der A-Achse stimmt in einer der beiden Rechnungen nicht. (2)
  Bei A um 100° berühren sich Spindel und Rundtisch – ein Rohr, das auf dem Tisch liegt, lässt sich unter
  der senkrechten Spindel nicht um 200° drehen (das ist echt, nicht der Fehler). „Plan indexiert“ war
  vorher nie an einer A-Achse geprüft. Nachstellen: `~/freecad_cam/wip/strategien/kurvennut/
  szenario_kurvennut.py` mit `MASCHINE=tisch_tisch ACHSE=A FRAESER=8`, Sätze in `saetze_tisch_tisch.txt`.
  **Manuel dazu (2026-11-15):** So spannt man nicht – an der 5-Achs-Tisch/Tisch steht das Rohr im
  Dreibackenfutter senkrecht auf dem Rundtisch, mittig (das Rohr länger); für den Mantel schwenkt A auf 90°,
  dann dreht C das Rohr und Z schaut von oben drauf. An einer 4. Achse liegt das Futter horizontal längs X
  oder Y, Z von oben, bei langen Teilen mit Reitstock. Daraus: (a) „Rohr auf dem Tisch, A dreht“ fällt als
  Weg weg; (b) zu bauen ist **4-Achs mit C in geschwenkter Lage** (Tisch/Tisch: A bzw. B fest auf 90°) und
  ein Dreibackenfutter senkrecht auf dem Rundtisch als Spannmittel; (c) der Widerspruch in (1) bleibt zu
  klären – kinematisch ist es dieselbe Lage wie eine 4. Achse längs X mit Werkzeug von oben.
  Nächste freie Nummer B-038.

- B-038 **Plan indexiert mit Reitstock: Eilgang 0,37 mm neben einer Schulter** (**behoben in 0.379.2**,
  P-2026-11-15-10: der Eilgang hinab hält jetzt den Sicherheitsabstand zum Fertigteil UND zum stehenden
  Rohteil – je Stelle im Umkreis Fräserradius + Abstand, mit einem eigenen Materialraster der Plan-Bahn;
  eine allgemeine Prüfung am Ende jeder Plan-Bahn; Zweifler-Fund dabei: vorher bis 0,12 mm neben
  Rohteil, auch ohne Reitstock 0,145 mm an einer Schulter; vom Zweifler am 2026-11-14 gefunden): Ist die Fläche vorn offen und steht dort der Reitstock, kann die Bahn vorn nicht
  ausfahren und taucht im Eilgang neben der Schulter ein (Satz 176/177); „Auf der Maschine prüfen“ meldet
  es (Kollision). Behebung in `vierachs_planbahn`: Eintauchstelle mit Radius + Sicherheit zur Wand oder
  im Vorschub eintauchen. Nachstellen: `~/freecad_cam/wip/strategien/vierte_achse/nach/zw_eng.py`.
  Nächste freie Nummer B-039.

Nut und 3D-Schlichten/Bleistift sind am 13.11. nachgeholt (P-2026-11-13-09): sechs Funde behoben.

- B-034 **Absturz (SIGSEGV) beim Räumen/der Kontur an einer Tasche mit rundem Stift bis Ø 2:** OpenCascade
  stürzt beim Versatz kleiner Vollkreise nach innen ab – im Wochen-Build 27.1 und im stabilen 1.1.4
  (nachgestellt: Kreis Radius 0,5 und 1,0, `makeOffset2D`). **Behoben in
  P-2026-11-13-15 (0.368.1)** – Vollkreise rechnet das Addon selbst.
- B-035 **Räumen meldete „der Fräser passt nicht hinein“, obwohl er passt:** Eine quadratische Tasche
  räumte der Ø 6 (braucht mit Aufmaß 6,6 mm) erst ab 9,5 mm Seitenlänge. **Behoben in P-2026-11-13-18
  (0.369.1)** – findet das Raster in einer Tasche keinen Ring, fährt der genaue Ring aus der Kontur,
  nachgerechnet, mit der Rampe rundum.
- B-036 **Ein Körper als Rohteil: dem Materialstand fehlt rundum eine Knotenreihe** (offen, gefunden am
  2026-11-14; Ursache am selben Tag geklärt): `materialstand._eingezogen` zieht ein Rohteil, das kein
  Kasten des Jobs ist, um einen Knoten ein (gewollt für rundes Material) – auch am Rand des Rasters, also
  auch an den geraden Seiten eines Körpers (Simultan-Beispiel: 73 von 1353 Knoten ohne Wert, „Guss“ in
  `test_materialstand`: 816). Folge: `schruppen3d_bahn._mit_stand` hält das unberührte Rohteil für einen
  Materialstand. Die Korrektur (am Rand des Rasters nicht einziehen; rundes Material bleibt unverändert,
  nachgezählt an fünf Formen) liegt fertig als Patch bei Manuel
  (`~/freecad_cam/wip/strategien/rand_stand/rand_fix.diff`), ist aber **noch nicht drin**: Mit ihr rechnet
  das Simultan-Beispiel wie mit einem Kasten – und die Lage über dem Teil taucht dann am Rand des Rohteils
  ein (1,4 mm im Material, mit Rampenanlauf eine Rampe von 56 mm) statt daneben in der Luft hinab und quer
  hinein: Schruppen 18,2 statt 13,8 s, die Folge 61,1 statt 56,8 s. Das ist das eigentliche Thema: **Am
  vollen Rohteil beginnt der erste Ring (`_rohteil_ring`, das Rechteck) im Material, mit Materialstand
  (`_tiefe_vom_material`) daneben.** Erst das Einfahren am vollen Rohteil angleichen, dann der Patch.
  (Der dabei gemeldete „Abtrag im Freivorschub“ war etwas Drittes und ist in 0.371.3 behoben.) Nächste
  freie Nummer B-037.

## Offene Tasks

- **T-015 Waagerechte Spindel (GROB G550): Grundstellung für Jobs ohne Ebene** (gefunden
  2026-10-17 nachts, an Manuels Schwenkteil nachgespielt): Ein Job „von oben“ (die Tasche oben,
  Räumen T1) läuft an der G550 mit A = 0 – „Auf der Maschine prüfen“: „Die Bahn ist für ein
  Werkzeug längs Z gerechnet, T1 sitzt auf Spindel aber quer dazu – so gefahren, passt sie nicht
  zum Teil“. Erst eine geschwenkte Ebene (P-54) stellt den Tisch an. Vorschlag: An einer Maschine,
  deren Werkzeug in Grundstellung nicht längs Z des Jobs steht, kommt auch „oben“ in eine Ebene
  (Normale +Z → A −90, `schwenken.lege_an(…, winkel=(0, 0))`), wie die schrägen Flächen – oder der
  Job bekommt eine feste Grundstellung der Rundachsen (Prüfung, Programm, Abfahren). Nachgespielt:
  Dieselbe Tasche in einer Ebene „oben“ (`lege_an` mit der Fläche) heißt „… Ebene Face25 (A90
  B0)“, die Maschine steht dabei auf A1 −90°, der Hinweis „quer“ ist weg. Größerer Umbau (auch
  „Alles aus dieser Aufspannung“ und „ohne Wahl: die Oberseite“), nicht ohne Manuel.
  *Erledigt:* Manuel, 2026-10-17: „Automatisch Ebene A−90“ – P-2026-10-17-21 (die gewählten
  Flächen kommen in die Ebene „von oben“, das Programm schwenkt). Auch „ohne Wahl: die
  Oberseite“ (nichts angeklickt) geht in die Ebene „von oben“ – geprüft in
  `szenario_g550_von_oben` („Nichts angeklickt“). *Erledigt.*

- **T-013 Herbert im deutschen Thread** (Forum t=107911, 2026-10-11, herbk; 26.3.0RC1-AppImage auf
  CachyOS, Addon 0.213.66, dazu CfdOF, Curves, Fasteners, RobotCAD u. a.):
  (a) „eine ganze Liste von Fehlermeldungen“ beim Aufruf von CAM, wieder beim Wechsel nach CAM in
  einer Teile-Datei – nachgespielt im gleichen RC1-AppImage und im Wochen-Build, frisches Profil,
  0.213.66 und 0.213.90, mit Maschine anlegen/speichern, Teil öffnen, Job anlegen: Bericht leer.
  Wortlaut ist angefragt; bis dahin kein Bug. (b) Wie Maschinen- und Teile-Datei zusammenkommen,
  hat er nicht gefunden (Job merkt die Maschine, `reichweite.merke_maschine`) – deutlicher in
  „So geht’s“ und in den Meldungen ohne Maschine. (c) Portalfräse (Router) – gebaut,
  P-2026-10-11-87. (d) Feld „Ausspannlänge“ – Manuel: nein, der Halter gehört in die Kollision,
  darum zählt die Länge ab Spindelnase. (e) Maschinendaten aus der Steuerung einlesen – Manuel:
  nein, zu viele Steuerungen; Eilgang, Vorschub und Beschleunigung trägt man einmal ein (Hilfe
  „Beschleunigung ermitteln“), „Auf der Maschine prüfen“ rechnet die Zeit damit. Die Wahl
  zwischen Bahnvarianten (Räumen, Planfräsen: `bahn.zeit`) rechnet noch mit den Vorgaben
  10 m/min und 1 m/s² – ob sie die gewählte Maschine nehmen soll, ist Manuels Entscheidung. (f) Dialekt: ist schon so
  gebaut (Path-Befehle, Postprozessor übersetzt) – die Vorstellung nannte nur Siemens.
  (b) „So geht’s“ und `ba.maschine.leer` sagen es jetzt (P-2026-10-11-88). Offen bleibt (a).
- **T-012 Schnittstellen zu 26.3** (Forum, 2026-10-11, Connor aus dem CAM-Team): 26.3 hat 3+2 mit
  DRO und TWP, Postprozessoren je Maschine und den Maschineneditor; ein neuer Simulator mit einer
  Bibliothek für Spannmittel (Schraubstöcke, Platten, Spanner) und Kollisionsanzeige ist in Arbeit;
  5-Achs-Simultan scheitert in CAM bisher daran, dass das Werkzeug immer in Z steht. Prüfen, sobald
  es im Wochen-Build steht: 3+2 über TWP statt eigenem CYCLE800/PLANE SPATIAL, die Spannmittel aus
  der Bibliothek in unserer Kollision statt nur Schraubstock und Futter, die Maschine weiter als
  `.fcm` übergeben (`export.py`). Nichts davon ersetzen, ohne Manuel zu fragen. Manuel,
  2026-10-11 abends: Was FreeCAD schon hat, nutzen – aber erst Bahnen und Programme an echten
  Fällen vergleichen, ob sie so gut sind wie die eigenen. Seine Linie: Das Addon rechnet die Bahnen
  aus, die Maschine braucht keine Zyklen, fährt kleinschrittig mit Glättung (heute so bei 4 und 5
  Achsen simultan; 3+2 schreibt für Siemens noch CYCLE800, Bohren die Bohrzyklen). Im RC1: die
  Maschine erklärt DWO (G54.2/G254) oder TWP (G68.2/G268/PLANE SPATIAL), kein CYCLE800;
  POST_TRANSFORM (selbst umrechnen) ist vorgesehen, wird aber noch nicht geschrieben.
  **Wochen-Build 27.1 dev (2026.10.20) nachgesehen (2026-10-24):** geschwenkte Ebene
  (`Path/Post/TiltedWorkPlane.py`) für G68.2 (Fanuc und Nachbauten), G268 (Haas) und PLANE SPATIAL
  (Heidenhain) – **kein CYCLE800**, und unter den Postprozessoren keiner für Siemens: Für Manuels
  840D und die CLX 550 bleibt der eigene. Eine Spannmittel-Bibliothek ist noch nicht drin. Neu
  (nur Prüfungen gesehen): ein Generator für Verbindungswege (`TestLinkingGenerator`) und einer für
  Flächennetze (`TestSurfaceMeshGenerator`).
- **T-011 Versionscheck 26.3** – Manuel arbeitet mit FreeCAD 26.3.0RC1 (Windows); dort brach schon
  der Adaptiv-Kern (P-2026-10-10-39): voller Lauf im Wochen-Build 26.3, was er findet, sofort
  beheben (Arbeitsregeln, Abschnitt 9). Behoben: Kern-Aufruf (-39), Bohren-Namen (-41), dunkles
  Theme (-42), Räumen mit dem neuen Adaptiv-Kern und Bestmarken je Kern (-43), drei Prüfdateien,
  die in beiden Versionen fielen (-44), Uhren mitten in booleschen Operationen (-45: Absturz im
  Szenario „Ebene schwenken“). `test_goldene_bahnen` hat seit P-2026-10-11-92 eine Referenz je
  OpenCascade-Version (7.9 für 1.1, 8.0 für 26.3 – RC1 und Wochen-Build gleich): in OCC 8.0
  liegen die Linien beim Schlichten anders (12 040 → 12 028 Punkte), keine Rundungsfrage. Im Wochen-Build grün: 13 Szenarien zu Assistent, Bohren, Gewinde, Reiben,
  Räumen, Nut, Programm, Schwenken, 4 Achsen; die übrigen 114 nicht gelaufen.
  **Voller Lauf in 26.3.0RC1 (2026-10-10, Manuels Version, Linux-AppImage von GitHub):** 111
  Prüfdateien und 127 Szenarien. Behoben: dunkles Theme in RC1 (-48: Grund der Aufgabenfenster
  #5a5a5a), Job-Gruppe „Workplanes“ (-49), Qt-Installationszeile in 26.3 grundsätzlich abgelehnt
  – die Update-Suche ohne Git geht (-50), 3D-Flächenfarben im 4-Achs-Assistenten (-51, Folge von
  -42, auch in 1.1), B-016 in RC1 behoben (-52). Danach alles grün außer: `test_goldene_bahnen`
  (Umgebung, wie oben – seit P-2026-10-11-92 grün), `szenario_mausrad` (die Rasten per XTest kommen unter gamescope nicht an –
  auch in 1.1.4 rot; auf diesem Rechner nicht prüfbar), einmal ein Absturz in
  `szenario_vierachs_schlichten` (`munmap_chunk(): invalid pointer` in `doc.recompute()` nach dem
  Schließen, unter Volllast mit fünf anderen Läufen) – siebenmal danach grün, nicht nachgestellt.
  Am 11.10. derselbe Ort in `szenario_vierachs_aendern` („free(): invalid size“, unter Volllast);
  seit P-2026-10-11-80 rechnet das Dokument nach `closeDialog()` ohne Ereignisse (`uhren.still`).
  Nebenbei: `test_simultan_planung` und andere richten den Werkzeugspeicher auf
  `beispiele/grob_g550_freiform/assets`, und RC1 schreibt dort die `.fctb` beim Laden neu
  (sortiert, `"Units": "Metric"`) – nach einem Lauf in 26.3 mit `git checkout` zurücksetzen.
  Offen: Manuel klickt die sichtbaren Funktionen in seinem RC1 einmal durch (Arbeitsregeln,
  Abschnitt 9).
- **T-006 Alle Kerne nutzen** – *Stand 2026-10-17 (Manuel: „bitte immer daran denken das alle
  rechenkerne auch genutzt werden“):* verteilt sind Kollision, Voxelstange, Hüllfläche, die
  Vorschauen beider Assistenten, der senkrechte Abtrag (Streifen) und seit P-2026-10-17-39 der
  schräge Abtrag im Abspieler. **Noch auf einem Kern:** die Reichweite-Prüfung (`reichweite.
  Pruefung.pruefe_job`, am 4-Achs-Testteil 1,2 s beim Öffnen des Prüffensters – im Takt erst ab
  20 000 Sätzen); seit P-2026-10-18-52 blockweise mit numpy (`_Sammler.punkte`,
  `Pruefung.dreh_felder`): an der Nase 2,1 → 1,0 s, gleiches Ergebnis – was bleibt, ist das
  Lesen der Sätze (`_bahn`). Das Abfahren (`abfahren.abfahrt_schritte`, an der Nase gut 3 s)
  erzeugt je Punkt eine Station für Abspieler und Kollision – blockweise nur mit einer anderen
  Ablage der Stationen. (Manuel, 2026-10-04: „es rechnen nur maximal 5 von meinen 24 Kernen
  … kann man das nicht optimieren, dass alle genommen werden?“). Gemessen (4-Achs-Schruppen):
  das Prüffenster öffnet nach 3,8 s; der lange Teil ist „Kollision prüfen“ – reines Python je
  Station, ein Kern; seit P-2026-10-04-48 27,6 → 16,4 s. Seit P-2026-10-04-74 schätzt sie mit
  den gedrehten Hüllquadern enger nach unten und rechnet seltener genau: am Schwenkteil
  (Entgraten 3D, gekippter Rundtisch) 60 → 25 s, ein 3+2-Job (Räumen und Bohren in zwei Ebenen)
  97 → 83 s. Der Rest ist Werkzeug gegen Teil, wo es nah daran fährt (2,5–3 ms je Rechnung in
  OpenCascade) – am 3+2-Job fast ganz der Kern der Schneide im Vorschub an der fertigen Fläche
  (Abstand 0,05 mm, 22 000-mal). *Verworfen (2026-10-04):* eine Schranke aus einer Punktwolke des
  Teils (wie Entgraten 3D) – sie liegt nie über dem wahren Abstand, entscheidet 0,05 mm aber nie
  und kostet in Python so viel wie OpenCascade: 3+2 83 → 212 s. Weiter geht es nur mit mehreren
  Prozessen (die Stationen in Stücke) – der Kern selbst ist gleich teuer. Nächster Schritt: die Stationen in
  Stücke teilen (mit Vorlauf an jeder Grenze) und parallel prüfen – entweder abgezweigt (fork,
  nur Linux, schnell gebaut, mit Zeitgrenze und Rückfall auf einen Kern) oder in eigenen
  FreeCAD-Prozessen (überall, aufwendiger); danach die Vorschau des 4-Achs-Assistenten messen.
  **5-Achs-Vergleich (2026-10-09, Manuel: „Rechenzeit im Betrieb weniger … oder mehr CPUs“):**
  dieselbe Stelle – an der Kuppel des Szenarios ist die Kollision 51 % einer Variante (12 394
  genaue OpenCascade-Abstände), Höhenfeld 21 %, Material 11 %; eine Ø-4-Variante am
  Freiformbeispiel 30 min auf einem Kern. Hebel und Reihenfolge: Spezifikation Strategien 16.5,
  „Rechenzeit“.
  **Nebenrechner gebaut (P-2026-10-09-07):** `nebenrechner.py` – ein Pool eigener
  FreeCADCmd-Prozesse, je Kern einer, mit Dokumentkopien und gemeinsamen Daten.
  **Kollision in Stücken (P-2026-10-09-08):** Prüffenster und 5-Achs-Zulassung; am
  Freiformbeispiel 307 → 54 s (24 Kerne; 12 Arbeiter genauso schnell – SMT bringt nichts, die
  letzten 10 % der Stationen ein Viertel der Zeit). **Vorschau des 4-Achs-Assistenten im
  Hintergrund (P-2026-10-09-09):** je Bearbeitung ein Auftrag, das Fenster bleibt bedienbar
  (Manuel, 2026-10-09: der „Lag“ beim Ändern der seitlichen Zustellung) – ob es sich so anfühlt,
  prüft Manuel; seine Regel dazu (2026-10-10): generell nichts bauen, was laggt – Arbeitsregeln,
  Abschnitt 7. **Prüfungen eingedampft (P-2026-10-09-10):** `test_simultan_planung` und
  `test_simultan_gesamt` an der Kuppel in je unter drei Minuten (vorher 30 und 70 min). **Hüllfläche in Blöcken und auf allen Kernen
  (P-2026-10-09-11):** der Kuppelvergleich (eine Variante) 131 → 44 s. **Normalen, Kugelschnitt und
  Deckung in Stücken (P-2026-10-09-12):** der Kuppelvergleich 44 → 23 s, `test_simultan_planung`
  36 s. Am Freiformbeispiel eine Variante 670 → 211 s (P-2026-10-09-13:
  Referenzen neu, 4 Punkte weniger durch exaktere Hüllfläche). T-007 Werkzeugkiste-Import gebaut (P-2026-10-10-06, mit exakter Dublettenprüfung). **Netzschranke gebaut (P-2026-10-10-27, Hebel 2):** gezählt war es nicht Halter und Spindel, sondern der Kern der Schneide gegen das Teil (9 246 von 10 374 genauen Abständen an der Kuppel); jetzt Werkzeugteile als Kapseln gegen das vernetzte Teil mit numpy – 10 374 → 841 Aufrufe, 21,4 → 3,7 s in OpenCascade, mit 24 Arbeitern Kollision 7,0 → 5,0 s von 32 s. Gemessen (P-2026-10-10-28): der Aufbau der Welt je Arbeiter kostet nichts (0,03 s), die 5 s sind die Stellen selbst (89 s CPU über 24 Arbeiter mit SMT). **Freiformbeispiel, Phasen mit 24 Arbeitern (376 s):** `schlichten3d.rechne` 181 s (48 % – die Hüllfläche davon nur 4 s, der Rest der Bahnbau in einem Prozess), `deckung` 58 s, `Pruefstand` 48 s, Kollision 18 s, `fahren` 25 s, Normalen 12 s. **Gemerkt statt neu gerechnet (P-2026-10-10-29):** das Netz des Teils, das Soll-Höhenfeld des Prüfstands und die Randzüge je Form/Fräser – Freiform 376 → 243 s, `rechne` 181 → 57 s, derselbe Gewinner. MeshPart als schnellerer Vernetzer (8×) verworfen: ändert Deckungsurteile am Rand (Kuppel: 4 Zellen). **Deckung auf feinem Gitter (P-2026-10-10-30):** 59 → 26 s, Freiform gesamt 243 → 201 s. Stand: `rechne` 55 s (7 Aufrufe – beide freien Anstellungen rechnen dieselbe Bahn), Prüfstand 36 s (Vernetzen zweimal wegen der Dreiecksprobe), Deckung 26 s, Kollision 21 s, `fahren` 26 s in einem Prozess, Normalen 13 s, Einschnitt 9 s. **Je Stufe eine Bahn für beide freien Anstellungen (P-2026-10-10-31):** 201 → 178 s; heute insgesamt 376 → 178 s bei gleichem Gewinner. Was bleibt, ist strukturell: das Vernetzen im Prüfstand (37 s, einmal je Teil), `fahren` in einem Prozess (18 s, der Materialstand ist eine Folge), der Bahnbau je Stufe (9 s: beide Flussrichtungen gerechnet, die schnellere genommen; Douglas-Peucker seit P-2026-10-10-33 vektorisiert), Kollision 18 s. **Netzschranke mit Stirnebene (P-2026-10-10-34):** Schaftfräser entscheidet jetzt auch der Kern am Boden – Manuels 3-Achs-Testteil „Kollision prüfen“ 21,8 → 9,3 s (ein Prozess 146 → 58 s, genaue Abstände 30 769 → 684). Dann die Varianten des Hakens „Alle Kombinationen“ parallel (Hebel 3). **Nacht 10./11.10. (P-2026-10-10-57 bis P-2026-10-11-05), am 4-Achs-Testteil:** Hüllfläche je Stellung, Zusammenfassen der Querachsen-Spirale (Ketten, an gemeinsamen Punkten zusammengesetzt), Rest je Rasterstelle und die Bahn am Werkstück auf den Nebenrechnern, bitgleich; Neuberechnen 22,7 → 6,4 s, Prüffenster 13 → 11 s. Kollision: je Kern ein Arbeiter (Gruppe im Pool, SMT-Zwillinge bremsen OpenCascade), 24 statt 48 Stücke je Arbeiter, Netzschranke auch mit gewinkeltem Halter – 243 → 181 s; der Rest sind die Stellen, an denen der Halter wirklich ans Teil kommt (Frage 7). Hebel 3 bleibt offen. **Später in der Nacht (P-2026-10-11-07 bis -13):** Unteraufträge – ein Arbeiter verteilt über den Pool der Oberfläche weiter, beim Warten rechnet er seine eigenen (die 4-Achs-Vorschau auf allen Kernen: 3,5 → 1,1–1,8 s); Stücke des Zusammenfassens an festen Punkten (die Ketten treffen sich sicher); Hüllfläche je Winkel und Rest nach dem Schruppen verteilt; 4-MiB-Puffer je Verbindung (die Oberfläche wartete beim Senden); QSocketNotifier statt 30-ms-Takt; Dokumentkopie wiederverwenden; Vorwärmen. Arbeiter an Kerne binden geprüft und verworfen (OpenCascade rechnet `distToShape` selbst mit mehreren Fäden; gebunden 184 statt 162 s). GPU verworfen (Manuels Frage, 2026-10-10): OpenCascade
  rechnet nur auf der CPU, der numpy-Anteil läuft schon auf allen Kernen, und je Hersteller
  (NVIDIA, AMD, Intel) bräuchte FreeCADs Python einen eigenen Treiberstapel – zu wenig Gewinn
  für zu viel Abhängigkeit. Die Arbeiterzahl folgt `os.cpu_count()` des Rechners, auf dem FreeCAD
  läuft (sechs Kerne: sechs Arbeiter), änderbar in den Einstellungen.
- **T-009 Auflösung je Strategie einstellbar** (Manuel, 2026-10-09: „die Auflösung bei jeder
  Strategie einstellbar … in mm, immer mit verständlicher Erklärung“). Gebaut (P-2026-10-09-14):
  „Bahn gerechnet für“ im 5-Achs-Vergleich, `BahnGrathoehe` sichtbar. Gebaut (P-2026-10-09-15): der Vergleich
  verfeinert von selbst (75, 50, 25, 12,5 %; die Kuppel besteht bei 75 %: 98 → 74 s, die
  Freiform bei 25 %). Gebaut (P-2026-10-09-17): Feld „Auflösung“ je
  Strategie-Block in „Bearbeitung“ (Planfräsen, Räumen, Kontur, Entgraten, Bleistift, 3D-Schruppen,
  3D-Schlichten), Eigenschaft `Raster` an der Operation. Gebaut (P-2026-10-09-18): im 4-Achs-Assistenten „Auflösung längs“ (mm)
  und „Auflösung rundum“ (°) beim Schruppen, „Auflösung rundum“ beim Schlichten. Nachgezogen (P-2026-10-10-01): der
  Vergleichsdialog zeigt überall dasselbe Dezimalzeichen (Restgrenze, Zwischenlage und Statuszeile
  folgten „gewählt, sonst Punkt“, das Feld „Bahn gerechnet für“ dem Zahlenformat der Oberfläche). Gebaut (P-2026-10-10-03, Manuel: „ich würde es überall einbauen“): auch Plan
  indexiert (Netzfeinheit), Rundum entgraten, Entgraten 3D und Flanke (Schritt auf der Kante);
  jede Erklärung mit Beispiel, wo feiner nichts mehr bringt (gemessen: 3D-Schruppen Freiform
  0,5 → 0,25 mm: 3 → 6,5 s). **T-009 fertig**; die Erklärung trägt (Manuel, 2026-10-10: „das ist gut so“).
- **T-007b Weitere Hersteller-Reihen** in der Kiste (Manuel: „zum Schluss“) – seit P-2026-10-10-06 über
  Dateien („Aus Datei einlesen …“); Manuels Hoffmann-Datei (79 Reihen) liegt in `beispiele/` – die
  vier Tonnenfräser sind raus, die Form hat das Addon nicht (P-2026-10-10-17).

- **T-004** Fehler an FreeCAD melden: `Machine.from_dict` liest bei Linearachsen einen
  Ursprung ≠ (0,0,0) als Richtung. Im Klartext: Speichert CAM eine Maschine und lädt sie wieder,
  kommt jede Linearachse, deren Gelenk nicht im Nullpunkt sitzt, verdreht zurück – beim Lesen
  wird der erste Vektor des Gelenks (der Ursprung) für die Richtung gehalten (Befund und Beleg in
  P-2026-09-25-20). **Nicht behoben** (Manuel, 2026-10-10: „ist das im wochenbuild schon
  behoben“): im Wochen-Build vom 2026-09-16 da, im FreeCAD-Quelltext (main, 2026-10-10)
  unverändert, ebenso im Wochen-Build vom 2026-10-14 (`Machine/models/machine.py`, Zeile 1518 ff.,
  nachgesehen 2026-10-18); FreeCAD 1.1.4 hat das Modul `Machine` gar nicht, nur der Wochen-Build. Solange er
  besteht, übergibt das Addon Linearachsen mit Ursprung 0 und ist nicht betroffen.
  **Der Bericht ist fertig zum Einreichen:** [freecad_fehler_T-004.md](freecad_fehler_T-004.md)
  – einreichen kann nur Manuel (GitHub-Konto).
- **T-010** Fehler an FreeCAD melden: `Path.Tool.Controller.Create` – in jedem
  `Path.Main.Job.Create` – schließt die laufende Undo-Transaktion; was ein Skript danach in
  derselben Transaktion anlegt, kennt das Rückgängig nicht. Ursache von B-016 (P-2026-10-08-07,
  eingegrenzt in P-2026-10-10-21 und -23: der Werkzeugkörper entsteht in einem versteckten
  Hilfsdokument, das mit der ersten Änderung der Transaktion beitritt; sein Schließen beendet sie
  für alle Dokumente – mit `UndoMode = 0` am Hilfsdokument nicht). Das Addon räumt seine
  verwaisten Klone nach dem Rückgängig selbst auf. **Der Bericht ist fertig zum Einreichen:**
  [freecad_fehler_T-010.md](freecad_fehler_T-010.md) – einreichen kann nur Manuel.
  **In FreeCAD 26.3.0RC1 behoben** (P-2026-10-10-52): Dasselbe Szenario lässt dort keinen
  verwaisten Klon mehr zurück, in 1.1.4 weiter. Einreichen lohnt also nur noch für 1.1.
