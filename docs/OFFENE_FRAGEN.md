# Offene Fragen an Manuel

Hier steht jede Frage, die **nur Manuel** beantworten kann – mit dem Grund, warum Claude sie
nicht selbst beantwortet, und dem, was die Antwort ändert. Beantwortet: Eintrag raus, die Antwort
kommt in den Verlauf (`archiv/DEV_PROMPT_HISTORY.md`) oder in die Spezifikation. Nichts davon wird
durch Prüfläufe ersetzt: Was Manuel entscheiden muss, wird hier gefragt, nicht nachgemessen
(Arbeitsregeln, Abschnitt 0; Manuel, 2026-10-10).

Je Frage: **die Frage** – *Warum nur Manuel* – *Was die Antwort ändert* – seit wann.

Die Fragen vom 28.11. hat Manuel am selben Tag beantwortet (Verlauf P-2026-11-28-02, -03, -08 und -16).

Frage 1 vom 29.11. (eigener Adaptiv-Kern) hat Manuel am selben Tag beantwortet: „Später“ (Verlauf
P-2026-11-29-25).

Frage 1 vom 01.12. (Erhöhung hobeln) hat Manuel am selben Tag beantwortet: umlaufend (Weg A), die
Fläche über eine Skizze auf der Fertigfläche wählen, das Fräsen lässt 0,2 mm stehen (Verlauf
P-2026-12-01-05).

Frage 2 vom 01.12. (Programmcode auf Englisch) hat Manuel am 13.12. beantwortet: Neues englisch,
Bestehendes beim Umbau; die Oberfläche bleibt zweisprachig (Arbeitsregeln, Abschnitt 7).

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
   Dazu im selben Fenster (2026-12-19, im Prüfbild mit 800 px hohem FreeCAD-Fenster): Die Zeile
   „Zwischenlagen von …“ überdeckt die letzte Zeile des grauen Hinweises unter „Bahn gerechnet
   für“. Ursache nicht gefunden (ein Versuch, die Höhe des Hinweises nach späterem Setzen neu zu
   verlangen, änderte nichts und ist zurückgenommen). Sieht es bei dir genauso aus?

4. **Lange Erklärmeldungen kürzen?** (2026-12-19, Bild `docs/bilder/frage_meldung_nut_raeumen.png`)
   Die Bilddurchsicht hält einige Meldungen für schwer verständlich, z. B. bei der Nut unter
   „Räumen“: „… Dort hielte der Fräser die Last sonst nicht – auf dem Grund der Nut schnitte es
   zuerst in voller Breite (mehr als ae) und tritt deshalb nicht an; die Nut fräst „Nut“ in
   Bögen“, und im Assistenten an der Drehmaschine zehn Zeilen roter Fließtext. Grund der Frage:
   Der Wortlaut dieser Begründungen stammt aus deinen Vorgaben (sagen, warum etwas nicht antritt) –
   ich kürze ihn nicht allein. Vorschlag: ein kurzer Satz, die Begründung dahinter als „Warum?“
   zum Aufklappen. Soll ich das so umbauen?

5. **Assistent „Bearbeitung“ im schmalen Aufgabenbereich** (2026-12-19, Bild
   `docs/bilder/frage_assistent_schmal.png`): Bei 1280 px breitem FreeCAD-Fenster ist Schritt 1
   rechts abgeschnitten (Maschinen-Auswahl, „Fläche anklicken“, Satzenden), ohne Rollbalken.
   Ursache: Zeilen mit fester Mindestbreite (vier Rohteil-Knöpfe nebeneinander). Grund der Frage:
   Das zu beheben heißt, Schritt 1 umzubauen (Knöpfe zweizeilig) – ein gewohntes Fenster. Wie
   breit ist dein Aufgabenbereich üblicherweise, tritt das bei dir auf?

6. **4-Achs-Assistent: „nicht erreichbar“ und trotzdem „gebohrt“** (2026-12-19, Bild
   `docs/bilder/frage_vierachs_nicht_erreichbar.png`): Flächen stehen rot als „nicht erreichbar –
   unter einem Überhang“, darunter heißt es „2 Bohrungen gebohrt“. Grund der Frage: Ich weiß
   nicht, ob die rote Zeile hier nur das Fräsen meint (dann fehlt das Wort) oder ob die Meldung
   falsch ist – was erwartest du an der Stelle? Ähnlich: Warnungen stehen in „Auf der Maschine
   prüfen“ grau unter einem rundum grünen Kasten.

