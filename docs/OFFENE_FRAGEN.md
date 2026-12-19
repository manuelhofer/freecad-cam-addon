# Offene Fragen an Manuel

Hier steht jede Frage, die **nur Manuel** beantworten kann – mit dem Grund, warum Claude sie
nicht selbst beantwortet, und dem, was die Antwort ändert. Beantwortet: Eintrag raus, die Antwort
kommt in den Verlauf (`archiv/DEV_PROMPT_HISTORY.md`) oder in die Spezifikation. Nichts davon wird
durch Prüfläufe ersetzt: Was Manuel entscheiden muss, wird hier gefragt, nicht nachgemessen
(Arbeitsregeln, Abschnitt 0; Manuel, 2026-10-10).

Je Frage: **die Frage** – *Warum nur Manuel* – *Was die Antwort ändert* – seit wann.

## Offen seit 2026-12-19

1. **Darf „Kontur“ im 3D-Schruppen ohne Vorgabe gewinnen, wenn sie schneller ist?**
   Bild: [frage_kontur_gegen_raeumen.png](bilder/frage_kontur_gegen_raeumen.png) – „testteil
   schräge“, Schaftfräser D10, Aufmaß 0,3 mm.

   | | Kontur (Neon) | Räumen (heutige Automatik) |
   |---|---|---|
   | Laufzeit | 3,2 min | 5,2 min |
   | Läufe (Anfahren/Abheben) | 1 | 105 |
   | abgetragen | 14,4 cm³ | 18,4 cm³ |
   | Höhenlagen | 3 volle Lagen, keine Zwischenlagen | 20 Zwischenlagen entlang der Schräge |
   | längste Last am Stück | 53 mm | 13 mm |
   | Einschnitt ins Teil | 0 | 0 |

   Kontur fährt je Lage Ringe von außen nach innen in einem Zug – ruhig, kaum Eilgang, volle
   Schneide. Sie lässt aber an der Schräge gröbere Stufen stehen (4 cm³ mehr Rest fürs
   Schlichten) und hält die Last länger am Stück. Seit P-2026-12-18-01 rechnet sie nur, wenn man
   sie im Fenster wählt.
   *Warum nur Manuel:* Standardwahl einer Strategie (Regel: nie allein ändern, erst Bild +
   Zahlen). Ob 2 min weniger die gröberen Stufen wert sind, ist eine Werkstattfrage.
   *Was die Antwort ändert:* Ja → Kontur tritt in der Automatik wieder an und gewinnt, wenn sie
   schneller ist (wie in Neons Fassung). Nein → bleibt Wahl im Fenster. Dazwischen denkbar: nur,
   wenn danach ohnehin ein Restschruppen oder Vorschlichten folgt.

2. **Soll der Rust-Adaptiv-Kern fest der Standard im Räumen bleiben?**
   Er rechnet an 19 aufgezeichneten Aufrufen und zwei Prüffällen Ecke für Ecke dieselbe Bahn wie
   FreeCADs Kern, gut doppelt so schnell (7,2 s statt 15,9 s reine Rechenzeit), und gibt für
   dieselbe Eingabe immer dieselbe Bahn (FreeCADs Kern streut). Seit P-2026-12-19-03 nimmt das
   Räumen ihn, sobald der beiliegende Kern ihn kennt; FreeCADs Kern bleibt Rückfall.
   *Warum nur Manuel:* An deinen eigenen Teilen im Fenster hat ihn noch niemand gesehen; Windows
   ist nur übersetzt, nicht gelaufen.
   *Was die Antwort ändert:* Fällt dir an einer Räumbahn etwas auf → Einstellungen des Addons,
   Haken beim Rechenkern heraus: dann rechnet wieder FreeCADs Kern (und alles andere ohne den
   Rechenkern, langsamer). Sag mir das Teil, dann bekommt der Adaptiv-Kern einen eigenen Haken.
   Fällt nichts auf → bleibt so.

3. **„5-Achs-Schlichten vergleichen“: Wie soll die Ergebnistabelle Platz bekommen?**
   Bild: [frage_simultan_tabelle.png](bilder/frage_simultan_tabelle.png). Sieben Spalten in rund
   415 px (die Breite gibt FreeCADs Aufgabenbereich vor): „Bahn“ ist seit P-2026-12-19-11 ganz zu
   lesen, aber Anstellung, Zeit, Restgrenze und die Begründung der Prüfung (bis 250 Zeichen)
   liegen hinter dem waagrechten Rollbalken.
   *Warum nur Manuel:* Ohne Texte zu kürzen geht es nur mit einem Umbau eines gewohnten Fensters
   (Regel: große Umbauten erst als Beta, Vorgehen fragen).
   *Was die Antwort ändert:* (a) Begründung als eigene Zeile über die volle Breite unter jeder
   Variante; (b) eigenes breites Ergebnisfenster; (c) lassen, rollen ist in Ordnung.

4. **„5-Achs-Schlichten vergleichen“: Überdeckt bei dir „Zwischenlagen von …“ den Hinweis darüber?**
   Bild: [frage_simultan_tabelle.png](bilder/frage_simultan_tabelle.png). Im Prüfbild (FreeCAD-Fenster
   800 px hoch) liegt die Zeile „Zwischenlagen von …“ über der letzten Zeile des grauen Hinweises
   unter „Bahn gerechnet für“.
   *Warum nur Manuel:* Ich sehe es nur im kleinen Prüffenster; die Ursache habe ich nicht gefunden
   (ein Versuch änderte nichts und ist zurückgenommen). Ob es auf deinem Bildschirm auftritt, sehe
   nur du.
   *Was die Antwort ändert:* Ja → ich suche weiter, zusammen mit Frage 3. Nein → erledigt.

5. **Lange Erklärmeldungen: kurzer Satz, Begründung hinter „Warum?“ zum Aufklappen?**
   Bild: [frage_meldung_nut_raeumen.png](bilder/frage_meldung_nut_raeumen.png) – bei der Nut unter
   „Räumen“: „… Dort hielte der Fräser die Last sonst nicht – auf dem Grund der Nut schnitte es
   zuerst in voller Breite (mehr als ae) und tritt deshalb nicht an; die Nut fräst „Nut“ in
   Bögen“; im Assistenten an der Drehmaschine zehn Zeilen roter Fließtext.
   *Warum nur Manuel:* Dass jede Meldung sagt, warum etwas nicht antritt, ist deine Vorgabe; wie
   viel davon sofort dastehen soll, ist Bedienung – die beurteilst du.
   *Was die Antwort ändert:* Ja → Umbau der langen Meldungen (erst als Beta). Nein → bleibt.

6. **Tritt der abgeschnittene Assistent „Bearbeitung“ bei dir auf – wie breit ist dein Aufgabenbereich?**
   Bild: [frage_assistent_schmal.png](bilder/frage_assistent_schmal.png). Bei 1280 px breitem
   FreeCAD-Fenster ist Schritt 1 rechts abgeschnitten (Maschinen-Auswahl, „Fläche anklicken“,
   Satzenden), ohne Rollbalken; Ursache sind Zeilen mit fester Mindestbreite (vier Rohteil-Knöpfe
   nebeneinander).
   *Warum nur Manuel:* Deine Fensterbreite kenne ich nicht, und die Abhilfe baut Schritt 1 eines
   gewohnten Fensters um (Regel: große Umbauten erst als Beta, Vorgehen fragen).
   *Was die Antwort ändert:* Tritt auf → Knöpfe zweizeilig, als Beta. Tritt nicht auf → bleibt.

7. **4-Achs-Assistent: Was soll dastehen, wenn Flächen „nicht erreichbar“ sind, die Bohrungen aber gebohrt werden?**
   Bild: [frage_vierachs_nicht_erreichbar.png](bilder/frage_vierachs_nicht_erreichbar.png). Die
   Flächen stehen rot als „nicht erreichbar – unter einem Überhang“, darunter heißt es
   „2 Bohrungen gebohrt“.
   *Warum nur Manuel:* Ob das für dich ein Widerspruch ist oder ob „nicht erreichbar“ hier richtig
   nur das Fräsen meint, ist eine Frage des Wortlauts an der Maschine.
   *Was die Antwort ändert:* Widerspruch → die rote Zeile sagt „zum Fräsen nicht erreichbar“ bzw.
   entfällt bei gebohrten Flächen. Kein Widerspruch → bleibt.
