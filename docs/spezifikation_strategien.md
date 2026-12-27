# Spezifikation W-006: Frässtrategien – besser als das CAM-Modul

**Stand:** 2026-09-30, Entwurf (Claude, zur Besprechung). Auslöser, Manuel
(2026-09-30): „ich hätte gerne das du einen plan schreibst für alle fräs
strategien dies so gibt ... das wir am ende mit unserem addon bessere
frässtrategien auf ein bauteil anwenden können als in freecad vom cam modul
vorhanden sind ... auserdem optimierung des codes und schauen das es schneller
und speicher sparender generiert wird der werkzeugweg wenn das irgendwie
möglich ist .. aber hauptziel ist qualität der werkzeugwege und
bedienbarkeit.....“

Dieser Plan sagt, welche Strategien es gibt, was FreeCADs CAM davon kann und
wo es hakt, was das Addon schon hat, und wie wir Strategie für Strategie
besser werden – mit einer Reihenfolge und Entscheidungen für Manuel
(Abschnitt 10). Gebaut wird danach in Stufen wie bei W-003; jede Stufe hat
ihre Prüfung (Abschnitt 9).

## 1. Zielbild

- **Qualität der Bahn zuerst:** Die Maschine soll die Bahn so fahren können,
  wie ein erfahrener Zerspaner sie programmieren würde – tangential ein- und
  ausfahren, Bögen statt Ecken, gleichmäßiger Eingriff, kein Fräsen in der
  Luft, Gleichlauf, wo es geht, und nirgends zu viel oder zu wenig stehen
  lassen.
- **Einfach zu bedienen:** Teil und Rohteil, Flächen anklicken, Werkzeuge
  wählen – die Strategie schlägt das Addon vor und sagt, warum. Alles weitere
  steht hinter „Mehr …“ (spezifikation_vierachs.md, Abschnitt 11). Sätze
  statt Parameter; jeder Vorschlag mit Begründung; die Hilfe erklärt, was die
  Strategie tut.
- **Geprüft, bevor es an die Maschine geht:** Jede Bahn läuft durch Abtrag
  (bleibt zu viel stehen? geht es ins Teil?), Kollision (Halter, Maschine) und
  Reichweite – das haben wir für rundum, das gilt für alle Strategien.
- **Schnell und sparsam:** erst messen, dann die teuersten Stellen. Die Bahn
  darf sich dabei nicht ändern (Abschnitt 8).

## 2. Was FreeCADs CAM kann – und wo es hakt

Stand 1.1.3 (stabil) und Wochen-Build 26.3 (`Path/Op`, angesehen 2026-09-30).

| Operation | Was sie tut | Wo es hakt |
|---|---|---|
| **Profile** (Kontur) | Außen/innen an Kanten oder Flächen, Zustellung, mehrere Passes über „Stepover“, Fräserradiuskorrektur (G41/42) | Kein tangentiales Ein-/Ausfahren in der Operation (nur als Dressup, das wieder vergessen wird); Ecken scharf; keine Schrupp-/Schlichtteilung mit Aufmaß in einem Schritt |
| **Pocket** / **Pocket Shape** (Tasche) | Muster ZigZag, Offset, ZigZagOffset, Line, Grid; Start Mitte/Rand; Restmaterial („UseRestMachining“, 1.1); Werkzeug unten halten | Offsetmuster fährt volle Nutbreite in Ecken (Eingriff springt), keine Bögen zwischen Zeilen, kein Trochoidal; Eintauchen nur senkrecht oder mit Rampen-Dressup |
| **Adaptive** (HSM-Schruppen) | Gleichmäßiger Eingriff je Lage, Helix-Einfahrt, „Clearing“ oder „Profiling“, Aufmaß | Langsam auf großen Teilen (Python-Kern), nur Geraden (Zittern an der Steuerung, viele Sätze), jede Lage von vorn – kein Wissen über die vorige Lage; Restmaterial nur, was die Operation selbst ließ |
| **MillFace** (Planfräsen) / 26.3 **MillFacing** | Muster wie Tasche; Grenze Rohteil/Umriss/Fläche; 26.3: Spirale, Zickzack, gerichtet, beidseitig, Überlauf | Kein Über-/Unterlauf nach Fräser-Ø in 1.1.3, keine Vorschubanpassung beim Ein-/Austritt |
| **Helix**, **Drilling**, **Tapping**, **ThreadMilling** | Zirkularfräsen von Bohrungen, Bohrzyklen (G81/G83/…), Gewinde | Solide – hier gibt es wenig zu gewinnen; Bohren übernehmen wir, wie es ist |
| **Slot** (Nut) | Nut zwischen zwei Bezügen, Zickzack oder Linie, Lagen | Ohne Rampe, ohne Bögen |
| **Deburr** (Entgraten), **Engrave**, **Vcarve** | Fase an Kanten mit Fasenfräser, Gravur an Drähten, V-Gravur | Nur 2D auf Ebenen – keine Kante im Raum, nicht rundum |
| **Surface** (3D, OCL Dropcutter) | Zeilen, Zickzack, Kreise, Offset, Spirale; Schrittweite; ein- oder mehrlagig; Kantenprofil | Braucht **OpenCamLib** (fehlt in manchen Builds); Python-Schleifen – Minuten bei feinem Raster; Grat- (Scallop-)Höhe nicht als Maß, nur als Schrittweite; kein Steil/Flach, kein Restschlichten, kein Bleistift (Kehlen) |
| **Waterline** (Z-konstant) | Höhenlinien, wahlweise mit Muster auf der letzten Lage | OCL oder „Experimental“; auf flachen Bereichen bleiben Rippen; keine Kombination mit Zeilen |
| 26.3 **PlanarSurface** | Ersetzt Surface + Waterline: Strategie wählbar, adaptives Abtasten, Ein-/Ausfahren, Aufmaß, Adaptiv-Muster | Wieder OCL; dieselben Grenzen bei Grat, Steil/Flach, Rest |
| 26.3 **RotarySurface** | 4-Achs-Flächenfräsen mit Dropcutter: parallel, Ringe, Spirale, abgewickelt („wrap“); Start-/Endwinkel, radiales Aufmaß | OCL; kennt keine Maschine – nicht, wo das Werkzeug sitzt, keinen Halter, keine Kollision, kein Abtrag; Muster ohne Rücksicht auf Wände und Absätze |
| 26.3 **Flute** | Kanneluren längs eines Drahts mit Rampen | Sonderfall |
| Dressups | Array, Boundary, Dogbone, Tags (26.3); 1.1.3 dazu Ein-/Ausfahren, Rampe, Achsen-Abbildung, Z-Korrektur | Dressups sind ein zweiter Schritt, den man vergessen kann; sie kennen den Eingriff nicht |

Was **quer durch alle** fehlt: ein Abtragsmodell (was steht nach der letzten
Operation noch?), eine Kollisionsprüfung mit Halter und Maschine, Bögen
(G2/G3) in gerechneten Bahnen, Vorschub nach Eingriff, Zeit- und
Restmaterial-Angaben, und ein Vorschlag, welche Strategie zu welcher Fläche
passt. Genau das haben wir für rundum schon gebaut (Abschnitt 3) – darauf
setzen wir auf.

## 3. Was das Addon schon kann (Stand 0.33.0)

- **Rundum schruppen** (W-003 V3): Hüllfläche um die Achse aus dem Netz
  (`vierachs_huelle`), Lagen radial, Zeilen hin und her mit Ringgang vor jeder
  Wand (D-42), Rampe längs der ganzen Fahrt, Überlauf, Abstände, Bereich der
  gewählten Flächen (V4a/V4b), G93 mit F in jedem Satz, Zeitschätzung.
- **Rundum schlichten** (V5): jeder Fräser mit seiner Form (Kugel, Torus,
  Schaft …), Schrittweite aus der Werkzeugtabelle, Stufen, wo das Schruppen
  mehr stehen ließ, Spirale oder Zeilen.
- **Abtrag** (`restmaterial`): die Stange beim Abspielen, am Ende der
  Vergleich in Farben (grün passt, gelb zu viel, rot zu wenig, blau im Teil).
- **Kollision** (`kollision`): Werkzeug, Halter, Maschine, Teil, Spannmittel –
  je Paar, nur genau, wo nötig; Schneide im Vorschub ins Teil.
- **Maschine**: Kette, Reichweite, Abfahren, Halter mit Richtung, Bestückung
  je Job, Ø/Radius, Höchstdrehzahlen.
- **Werkzeugverwaltung**: Werkstoffe, Einsätze, Schnittwerte, Schruppwerte
  planen, Halter, Übergabe an CAM, Schnittwerte in den Job.
- **Assistent**: Rohteil → Flächen → Werkzeuge → Anlegen, mit Vorschlägen,
  gelben Sätzen und Hilfe.

Das ist mehr, als FreeCADs Rotary-Operation kann – und der Bauplan für alles
Weitere: **Rechenkern ohne OCL, Bahn mit Abtrag und Kollision geprüft, ein
Assistent, der vorschlägt.**

## 4. Der Katalog

Für jede Strategie: wozu, wie FreeCAD es macht, wie wir es besser machen,
Aufwand (klein: Tage, mittel: eine Woche, groß: mehr) und was sie braucht.

### 4.1 2,5D – Ebenen, Taschen, Konturen

1. **Planfräsen** – die Oberseite eben; Zeilen oder Spirale, Überlauf
   Fräser-Ø·0,6 an den Rändern, Schrittweite ae aus der Werkzeugtabelle,
   Vorschub beim Austritt gesenkt (Grat). *Besser:* Überlauf und Schrittweite
   von selbst, Gleichlauf, keine Leerzeile. Aufwand klein.
2. **Tasche adaptiv (HSM)** – gleichmäßiger Eingriff (ae) bei voller
   Schneidenlänge (ap), Helix- oder Rampen-Einfahrt, Trochoiden in Ecken und
   Nuten. *Besser als Adaptive:* Bögen (G2/G3) statt Punktwolke, konstanter
   Eingriff auch in Ecken (Trochoide), Restmaterial aus dem Abtragsmodell
   (nächste Lage weiß, was steht), Vorschub nach Eingriff, viel schneller
   (numpy). Aufwand groß – aber der größte Gewinn: Manuels „Schruppwerte
   planen“ zielt genau darauf (ganze Schneide, schmales ae). Gebaut als S3f
   „Räumen“ (0.44.0): Ringe bei vollem ap und schmalem ae, einmal hinein, in
   der Tasche über die Rampe rundum; Trochoiden in Ecken (E3) erst, wenn die
   Messung sie verlangt.
3. **Tasche Offset / Zeilen** – klassisch, für weiche Werkstoffe und kleine
   Fräser; Bögen zwischen Zeilen, Ecken mit Radius, Restmaterial in Ecken mit
   dem kleineren Fräser (Punkt 5). Aufwand mittel.
4. **Kontur schruppen und schlichten** – außen/innen, mehrere Zustellungen,
   Aufmaß fürs Schlichten, **tangentiales Ein-/Ausfahren** (Bogen + Gerade,
   Länge nach Fräser-Ø), Schlichtschnitt mit vollem ap in einem Zug, Ecken
   wahlweise gerundet. *Besser:* Ein-/Ausfahren gehört zur Operation, nicht
   zum Dressup; Schruppen und Schlichten in einem Schritt aus dem Assistenten.
   Aufwand mittel.
5. **Restmaterial 2,5D** – was der große Fräser in Ecken ließ, holt der kleine:
   aus dem Abtragsmodell, nicht aus einer Formel. Aufwand mittel (braucht das
   Abtragsmodell für Ebenen, Abschnitt 7). Gebaut für Wände (P-2026-10-01-35,
   0.51.0) – ohne Abtragsmodell, aus der Geometrie: Die Bahn des kleinen fährt
   nur, wo sein Kreis aus jedem Kreis des großen ragt (Abstand zu dessen Bahn
   größer als R − r, `kontur_bahn.nur_wo_der_grosse_nicht_hinkam`), um r länger;
   nie hinab, wo noch alles voll steht – das fragt es den Materialstand und meldet es
   (`kontur_bahn._Grosser`, `test_rest_kanal`);
   als Kontur mit `RadiusDavor`, im Assistenten der Block „Restmaterial“ (der Ø
   davor von der Kontur oder dem Räumen im Fenster, vorgewählt der größte
   kleinere Fräser). Am Taschenteil mit scharfen Ecken: nach Ø 12 R 6, nach
   Ø 4 R 2, vier Stellen je Lage (`test_rest`, `szenario_rest`). Restmaterial
   auf Böden (Räumen mit dem kleineren) folgt mit dem Abtragsmodell. Den Haken
   setzt der Assistent selbst (Manuel, 2026-10-02: „Ja“; P-2026-10-02-19, 0.81.0),
   wenn die Kontur gezeichnete Rundungen innen fährt, die kleiner sind als ihr
   Fräser, und ein kleinerer da ist (`kontur_bahn.innenrundungen`: Stück Zylinder
   mit senkrechter Achse, keine ganze Bohrung, zur Achse hin frei) – an der Tasche
   mit Ecken R 4 nach dem Ø 12 T3 Ø 6 (`szenario_ecken`). Scharfe Ecken nicht: dort
   kommt kein Fräser ganz hin, wie weit, entscheidet man selbst.
6. **Nut** – mit Rampe oder Trochoide statt Vollschnitt. Aufwand klein bis
   mittel. Gebaut (P-2026-10-01-40, 0.56.0) für geschlossene Langlöcher, mit und
   ohne Grund (S3g, „Nut“). Offene Nuten (P-2026-10-01-47, 0.62.0): an einem Ende
   offen (ein Halbkreis, zwei Geraden bis zum Rand) oder an beiden (zwei parallele
   Wände, die freien Seiten zueinander, der Grund dazwischen; von einer Wand aus über
   den Grund gefunden); hinter jedem offenen Ende wird Luft geprüft (quer über die
   Breite, unten, mittig, oben). Die Trochoide beginnt draußen – hinab in der Luft, der
   erste Kreis nimmt gerade ae, keine Helix –, läuft bis ans andere Ende und dort
   hinaus (am Halbkreis die nächste Lage mit der Helix zurück); die Vollnut in Lagen von
   außen geradeaus; die Wände im Gleichlauf an der einen hinein, außen oder um den
   Halbkreis hinüber, an der anderen heraus. Platte 60 × 40, Nut 16 breit, 8 tief, ganz
   durch, Standardfräser: 0,85 min, 46 Kreise, kein Eintauchen, keine Rampe, im Quader
   leer und die Wände fertig (`test_nut_offen`, `szenario_nut_offen`); die Kontur an den
   Wänden 2,2 min. **Bögen statt Kreisen** (P-2026-10-02-22, Manuel: „im Gleichlauf
   einen Halbkreis fahren, so dass mittig eine Delle entsteht, im Eilgang oder
   Schnellvorschub wieder auf die andere Seite und die nächste Morph-Bahn“): In offenen
   Nuten fährt je Schritt nur noch der Halbkreis, der schneidet – im Gleichlauf (M3: gegen
   den Uhrzeigersinn, G3) von der einen Wand nach vorn durchs Material zur anderen –, dann
   quer über die freie Seite zurück im Schnellvorschub (`RUECKWEG` = 3 × vf als G1: im
   Eilgang fährt nicht jede Steuerung gerade, und G0 auf Tiefe neben der Wand wäre auf
   manchen Maschinen gefährlich), an der Wand ein Stück vor in den nächsten Bogen. Die
   ersten Bögen morphen vom geraden Rand zum Halbkreis (ihre Enden bleiben bei −R an der
   Wand, ihre Mitte rückt je Bogen vor) – keiner schneidet in der Luft. Jede Lage beginnt
   draußen am offenen Ende, ohne Helix; so hat eine offene Nut keine Grenze in der Breite
   mehr („zu breit“ gilt nur noch für geschlossene). **Schonend**: In der Delle umschlingt
   der Fräser das Material weiter als an einer geraden Wand – mit dem Schritt ae wären es
   in der Nut 16 breit mit Ø 12 rund 70° statt 41°, der Span 1,4-mal so dick. Der Schritt
   ist darum so klein, dass der Eingriffswinkel dem auf gerader Bahn mit ae gleicht
   (`_bogenschritt`: s² + 2 (r + R − ae) s = 2 r ae, r der Radius der Bögen): dort 0,40
   statt 1,5 mm, in einer Nut 30 breit 0,95, in breiten fast ae; der Vorschub bleibt voll.
   **Abgelöst** (P-2026-10-02-56, Manuel zu 12.1: „a“): Der Schritt folgt jetzt der Last – im
   Mittel ae je mm Weg, in der Mitte der Bögen kurz bis 1,7 ae (12.1); in der Nut 16 0,58 mm.
   Gemessen (`test_nut_offen`): Nut 16 breit 1,75 min (vorher 0,85 – die Kreise schnitten
   dort zu dick), weiter schneller als die Kontur (2,2 min); dieselben Kreise mit dem
   kleinen Schritt bräuchten etwa ein Viertel mehr. Der Prüfstand misst jetzt auch, was im
   Schnellvorschub abgetragen würde (`schnell_abtrag`, muss 0 sein). Offen: die
   geschlossene Nut (Trochoide) noch mit dem Schritt ae – sie schneidet in schmalen Nuten
   ebenso dick (Frage an Manuel). Ihr Kreis läuft aber hinten durch Luft, die der vorige
   freigefräst hat: Dort und von Kreis zu Kreis jetzt im Schnellvorschub (P-2026-10-02-27,
   `_luft_hinten`: ganz in der Hülle des vorigen Kreises, solange cos θ ≤ −s / (2 r) – in der
   Nut 20 mit Ø 12 je Kreis 2 × 64°); geschnitten wird wie bisher. Prüfplatte (Nut 20 × 50 und
   Vollnut 14) 1,84 → 1,69 min, im Schnellvorschub nichts abgetragen (`test_nut`). **Dabei gefunden**: Auf dem Grund einer Nut ist Räumen nur scheinbar
   schneller – es schneidet zuerst in voller Breite (an der offenen Nut 0,19 min, ein
   Wirkungsgrad von 348 %, dazu 1,5 mm³ im Eilgang). Kann die Nut sie fräsen, treten
   Räumen und Planfräsen an Nutgründen nicht mehr an; ihre Zeile sagt warum (auch an der
   geschlossenen Nut 20 × 50, wo Räumen bisher den Haken bekam).
7. **Bohren, Zirkularfräsen, Gewinde** – FreeCADs Operationen übernehmen; der
   Assistent legt sie mit den Schnittwerten aus der Werkzeugverwaltung an
   (Bohrer, Senker, Reibahle, Gewindebohrer sind schon Werkzeugarten).
   Aufwand klein. Gebaut: Bohren, Bohrung fräsen, Zentrieren, Senken, Gewinde bohren und
   fräsen (S3g) und Reiben (P-2026-10-01-41, 0.57.0). **Flansch** (P-2026-10-02-12, 0.74.0):
   Oberseite, Außenwand, Mittelbohrung Ø 40 und sechs Bohrungen Ø 9 zusammen angeklickt – der
   Assistent bot „Bohren“ gar nicht an (sein Bohrer bohrt die Ø 40 nicht), und „Bohrung fräsen“
   stand rot („Ø 9 kleiner als der Fräser“): „Anlegen“ ging nicht. Jetzt teilen sie sich die
   Bohrungen – „Bohren“ nimmt die, die sein Bohrer bohrt (der Bohrer, der die meisten bohrt, ist
   vorgewählt), „Bohrung fräsen“ den Rest; der Wettbewerb läuft je gleiche Flächen (wer allein
   steht, behält den Haken). Am Block mit Durchgangsbohrung Ø 20 und Sackbohrung Ø 34
   (`szenario_bohren`) bohrt jetzt der Bohrer Ø 20 die durchgehende, statt dass „Bohrung
   fräsen“ beide fräst; `szenario_flansch`. **Deckel** (P-2026-10-02-13, 0.75.0): Platte mit
   Tasche R 6 und vier Bohrungen Ø 6,6, alle Flächen angeklickt – „Bohren“ bohrte die vier, doch
   „Bohrung fräsen“ blieb rot angehakt („Ø 6,6 kleiner als der Fräser“): Den roten Block nahm der
   Wettbewerb nur heraus, wenn alle Gegner der Gruppe dieselben Flächen hatten, und die Kontur
   hatte auch die Wände der Tasche. Jetzt teilt er die Gruppe nach gleichen Flächen, auch die
   nicht angetretenen Blöcke: Wo einer geht und ein anderer rot ist, verliert der rote den Haken
   (`szenario_deckel`: „Räumen T1“, „Bohren T2“, „Kontur T1“). **Formplatte**
   (P-2026-10-02-14, 0.76.0): Oberseite, Kugelmulde und vier Bohrungen angeklickt – die Mulde
   bekam gar keine Operation: 3D-Schruppen und 3D-Schlichten schlugen sich nur vor, wenn allein
   Freiformflächen gewählt waren. Jetzt, sobald eine dabei ist (gefräst werden nur sie);
   `szenario_formplatte`: Planfräsen, Bohren, 3D-Schruppen T1, 3D-Schlichten T3. **Lagerbock**
   (P-2026-10-02-15, 0.77.0): Lagerbohrung Ø 30 und zwei Senkungen Ø 14 × 8,5 über Ø 9 – die
   Kontur hatte die gebohrten Ø 9 in ihrer Liste (mit dem Ø 12 übersprungen, mit einem kleineren
   Fräser wäre doppelt gefräst worden). Jetzt nimmt die Kontur die Flächen jedes anderen
   angehakten Blocks heraus, außer er wetteifert mit ihr um genau dieselben
   (`szenario_lagerbock`). **Absatz** (P-2026-10-02-17, 0.79.0): Block 80 × 50 × 30 mit einem
   Absatz 15 × 10 vorn, Oberseite, Absatzboden und -wand gewählt – die Kontur fuhr 12 Bahnen
   vom Rohteil her (etwa 2 min), durch Luft: Den Boden davor hatte das Planfräsen schon
   gefräst. Jetzt nimmt sie nur den Rest, den es an der Wand lässt (parallel zu seinen Zeilen
   höchstens ein Zeilenabstand, `planfraesen_bahn.rest_an_der_wand`), sobald das Planfräsen
   oder das Räumen die Böden vor allen ihren Wänden fräst (`kontur_bahn.boeden_vor`) – auch
   um einen Zapfen („… den Boden davor räumt das Räumen“: 1 Bahn). Nimmt der Wettbewerb dem
   Räumen den Haken, rechnet die Kontur danach noch einmal – sonst stand „… die Tasche räumt
   das Räumen“ ohne Räumen (`szenario_absatz`, `szenario_zapfen`).
8. **Fasen / Entgraten** – an Kanten in der Ebene mit Fasenfräser oder
   Kugelfräser als Kantenbruch; Breite einstellbar; **auch an Kanten im Raum**
   und rundum (V4d). Aufwand mittel. Gebaut: rundum (V4d, 0.36.0) und im
   Quader mit dem Fasenfräser an Oberkanten (S3g, „Entgraten“, 0.49.0).
9. **Gravieren** – FreeCADs Engrave/Vcarve übernehmen. Aufwand keiner.

### 4.2 3D – Freiformflächen

Grundlage für alles hier: ein **Höhenfeld** (Abschnitt 7) – die Fläche als
Raster z(x, y) aus dem Netz, plus die Hüllfläche des Fräsers darüber
(„Dropcutter“ mit numpy, wie `vierachs_huelle` es um die Achse rechnet, nur
eben). Kein OCL.

1. **Schruppen ebenenweise** – Lagen von oben, jede Lage eine Tasche adaptiv
   (4.1.2) auf der Fläche, die in dieser Höhe frei ist; Restmaterial aus dem
   Abtrag. *Besser:* Adaptive kennt keine 3D-Grenze, Surface kann nicht
   schruppen. Aufwand groß (baut auf 4.1.2). Gebaut als „3D-Schruppen“
   (P-2026-10-01-45, 0.60.0): `schruppen3d_bahn` nimmt den Kern des Räumens über
   dem ganzen Teil – gesperrt, wo die Hüllfläche mit Aufmaß über der Lage liegt –,
   Hauptlagen gleich weit bis zum tiefsten Punkt der Freiformflächen plus Aufmaß, je
   höchstens ap, geräumt in den Varianten des Räumens (die schnellste zählt). Nach
   jeder Hauptlage **Zwischenlagen** (Vorschlag 1 mm) hinauf bis zur vorigen, von oben
   nach unten, nur wo über der Lage Material steht, das der Fräser erreicht: Ein Raster
   merkt sich je Zelle die Materialhöhe (gesenkt, wo die Stirn fuhr); die Ringe dort
   von außen bis an die Fläche, der erste so weit draußen, dass er gerade ae vom
   äußersten Material nimmt, mit weiterem ae (so viel Material je mm wie in der
   Hauptlage, ae · ap gleich, höchstens R – bei Manuels fz ohne Ausdünnung bleibt der
   Span höchstens fz); das Einfahren mit der Schwelle der Hauptlage, der Eilgang hinab
   bis über das höchste Material unter der Stirn; die Ringe aus dem Raster geglättet
   (0,4 Zellen – sonst hielt die Maschine an jeder Zacke). Gemessen mit dem
   Standardfräser (`test_schruppen3d`): Kuppel Ø 40, 10 hoch, auf der Platte 60 × 60 –
   1 Lage und 9 Zwischenlagen, 6,1 min (ohne Zwischenlagen 2,7 min, aber bis 7,6 mm
   Treppe; bis P-2026-10-01-48 5,4 min – die Ringe der Hauptlage bissen in die Kuppel,
   Eingriff bis 4,8 ae, siebenmal senkrecht ins Material; seit P-49 höchstens 1,6 ae); im Quader nirgends ins Teil, im Eilgang nichts, auf der Platte genau 0,3,
   auf der Kuppel senkrecht 0,4 … 1,6 mm. Eine Schale R 25, 10 tief: nur
   Zwischenlagen, je über die Rampe, 1,1 min; in der Höhlung bleibt unter der ebenen
   Stirn bis 2,2 mm (der Bogen unter dem Fräser). Im Assistenten der Block
   „3D-Schruppen“ (vorgeschlagen für Freiformflächen, vor dem 3D-Schlichten;
   `szenario_schlichten3d`). Offen: sind ebene Flächen mitgewählt, räumt danach das
   Räumen ihren Boden noch einmal ganz (es weiß nicht, was schon weg ist); die
   Zwischenlagen mit der Kugel (Restschruppen, Punkt 2).
   **Rohteil über dem Teil (P-2026-11-13-06, B-029):** Eine Zwischenlage über dem ganzen Teil hat
   nichts Gesperrtes, ihre Ringe (sie folgen dem Gesperrten) gab es nicht – sie fiel aus. Mit 5 mm
   Rohteil über der Schale endete der Eilgang zur ersten Lage darunter 1,9 mm im Material
   (217 mm³), dann 2 mm senkrecht mit voller Stirn; über einer Kuppel blieb die Säule bis zur
   Oberkante des Rohteils stehen. Jetzt: Die unterste Lage über dem ganzen Teil fährt als Klotz im
   Freien (Ringe vom Rand des Materials, `material_setzen`), mit allem darüber in einem Zug,
   solange es nicht tiefer wird als die Zustellung; fällt eine Zwischenlage aus, rechnet die
   Einfahrt der nächsten mit der Höhe davor (`stehen_bis`). Schale + 5 mm: 5,1 min statt 1,4 (die
   18 cm³ darüber werden jetzt wirklich abgetragen), 0 mm³ im Eilgang; Kuppel + 5 mm: über der
   Spitze bleibt höchstens eine Stufe (1 mm) statt 5,3 mm.
   **Die Schicht mit breiteren Ringen (0.368.0):** Sie ist dünner als die Hauptlage – ihre Ringe
   liegen so weit auseinander, dass je mm Weg so viel Material fällt wie dort (ae · ap der
   Hauptlage ÷ Dicke), höchstens 0,8 · Radius (wie in den Zwischenlagen darunter). Mit ae blieb es
   bei 6 Ringen und 470 mm Weg für 2,4 mm über einer Kuppel von 20 × 16 mm; in der Folge
   Schruppen + Simultanschlichten (`test_simultan_folge.py`) fiel die schnellste Variante wegen
   32 % Luft im Schruppen weg (80 s statt der früheren 49 s, in denen die Schicht stehen blieb).
   Jetzt 218 mm in 3 Ringen, die Folge 56,8 s; Schale + 5 mm 2,7 statt 5,1 min, 0 mm³ im Eilgang.
   Dabei gefunden und behoben, im Räum-Kern (`_ringe_vom_rohteil`): Ein geschlossener Ring kürzer
   als 2π · ae fiel als „winzig“ weg, weil der Ring davor ihn abdeckt – das stimmt nur, solange
   dessen Stirn bis in die Mitte reicht (Umfang ÷ 2π + ae ≤ R). Mit ae über dem halben Radius
   blieb in der Mitte ein Zapfen stehen: beim Räumen eines Quadrats 40 × 40 mit Ø 12 und ae 4,5
   ein Rest 6 mm hoch (nachgestellt in `test_raeumen.py`), an der Schale fuhr die Lage darunter
   21,6 mm³ im Eilgang hinein. Jetzt fällt der Ring nur weg, wenn die Rechnung aufgeht; und der
   Eilgang hinab vor Rampe und Helix endet im 3D-Schruppen über dem, was unter der Stirn wirklich
   noch steht (`_Lage3D._material_oben`).
   **Zwischenlagen von unten (Frage 4, Manuel am 2026-11-13: „a“; Haken „Zwischenlagen von unten
   mit voller Schneide“, vorbelegt an; Eigenschaft `ZwischenlagenVonUnten`, beim Laden alter Dateien
   aus):** Die Zwischenlagen eines Abschnitts laufen von unten nach oben (`_lagen(von_unten)`), und
   jede fräst nur, was außerhalb ihrer Wand über ihr noch steht – einen schmalen Streifen an der
   Wand, mit voller Tiefe bis zur Oberkante der Hauptlage (`_ringe_streifen`), Ringabstand nach der
   Last wie in der Hauptlage (ae · ap). Die Regel:
   - *Die Stufe genau:* Eine `_Treppe` merkt sich, bis wohin die Spitze seit der Hauptlage an der
     Wand war (die Punkte der genauen Grenze der Hauptlage und der gefrästen Zwischenlagen; wo die
     genaue Grenze keine Linie hat, die Höhenlinie der Hüllfläche aus dem Raster, zwischen den
     Knoten linear). Die Stufe an einem Punkt der genauen Grenze einer Lage ist sein Abstand zum
     nächsten dieser Punkte – höchstens so breit, wie das Raster in Reichweite der Wand Material
     sieht, plus eine Zelle; mindestens, was es eine Zelle weniger weit sieht (ein Spalt, der sich
     erst über der Hauptlage öffnet).
   - *Eine Lage nur, wo nötig:* Sie kommt, wenn die Stufe irgendwo schon `STUFE` (1,0 mm) breit
     ist oder bis zur nächsten Lage (der Oberkante) breiter würde (Blick voraus); sonst fällt sie
     aus. An steilen Wänden fällt so die Mehrzahl weg, an flachen bleibt es bei jeder.
   - *Ringe nur, wo die Stufe nennenswert ist:* an der Wand, wo sie mindestens `STUFE_ORT`
     (0,5 mm) breit ist, längs des Rings um 3 mm verbreitert; ist sie breiter als ae, davor Ringe
     auf den Höhenlinien des Abstands, je nur, wo sie mehr als `STUFE_AUSSEN` · ae nehmen. Was
     örtlich stehen bleibt, nimmt eine höhere Lage, sobald es dort breit genug ist.
   - *Ein Absatz:* Material weiter als R von jeder Wand der Lage (eine Fläche, die auf einmal frei
     wird) räumt wie die Zwischenlage von oben, von außen nach innen (am Geist blieben sonst an
     beiden Enden 20 mm über dem Teil stehen).
   - *Einfahren:* von der freien Seite tangential mit voller Tiefe (die Lagen darunter sind frei);
     die Lage zählt ohne Blick ins Raster als schneidend (`_Lage3D.streifen` – der Streifen ist oft
     schmaler als eine Zelle); der Eilgang hinab endet über dem höchsten Material unter der Stirn.
   - *Über dem ganzen Teil:* Die unterste solche Lage nimmt alles darüber mit (bis zur Oberkante,
     nie tiefer als die Zustellung) – die Zusammenfassung „die darunter nimmt es mit“ entfällt.
   - *Mit Materialstand* (Operationen davor im Job haben etwas weggenommen; `MIT_STAND`, nach
     0.370.0 – bis dahin von oben): auch von unten. Jede Lage räumt dann wie eine Zwischenlage nur,
     wo laut Stand Material steht; die Treppe beginnt an der Wand der Hauptlage wie ohne Stand. Wo
     sie eine Wand nicht kennt (ihr Abstand breiter als die Grenze aus dem Raster), zählt nur, was
     das Raster eine Zelle weniger weit sieht – wie bei der Zwischenlage von oben: Über einer
     solchen Wand hat eine Operation davor das Material genommen, was das Raster in der Zelle an ihr
     noch sieht, ist deren Aufmaß oder das großzügige Raster des Stands. Ohne diese Regel fuhr in
     der Mulde des Testteils (ohne die Ausnahme für die Höhlung) auf −21,27 ein Ring ums ganze Teil,
     die Stufe 0,85 nur aus diesem Rand: 1,32 statt 1,29 min, 948 statt 158 Halte. Gemessen (13.7):
     Kuppel nach dem Planfräsen 5,82 statt 6,30 min, Kuppel mit ringsum geräumter Platte 2,95 statt
     3,42, Kegel 65° nach dem Planfräsen 10,35 statt 12,94; die Mulde des Testteils unverändert
     (1,2945 min, 158 Halte – dort öffnet sich eine Höhlung).
   - *Die Hauptlage mit Materialstand, zwei Wege* (0.371.2, `haupt_vom_stand`): Mit Stand rechnete
     auch die Lage mit voller Tiefe wie eine Zwischenlage – Ringe um das Teil, nur gefahren, wo
     Material steht. Steht das Rohteil daneben noch fast ganz (eine Tasche, ein Absatz davor),
     schneiden diese Ringe die geraden Seiten des Rohteils in breiten Kappen an (Kuppel mit Tasche
     daneben: 191 statt 42 mm über 1,25 ae, bis 5,8 ae, fünf Rampen). Der zweite Weg rechnet sie
     wie das Räumen mit Materialstand: Ringe vom Rand des stehenden Materials her
     (`feld.material_setzen`), die Lagen darüber danach wie ohne Stand. `planen` rechnet beide (je
     Variante und Reihenfolge) und nimmt die schnellere Bahn: Tasche daneben 4,79 statt 5,80 min,
     2,0 statt 5,8 ae, keine Rampe; Absatz 4,90 statt 5,68 min; ringsum geräumt bleibt beim alten
     Weg (2,95 min; vom Rand her 2 … 15 % langsamer). Ein ebener Stand (nur plangefräst, 0.371.1)
     ist kein Stand, sondern ein niedrigeres Rohteil.
   - *Ausgenommen, mit der Reihenfolge von oben:* der Rest (`davor`: dort steht kein Streifen an
     einer Wand) und ein Abschnitt, in dem sich eine Höhlung öffnet, die nicht an das Freie der
     Hauptlage grenzt (`_hoehlung`: die erste Lage darin ginge mit voller Tiefe über die Rampe, der
     erste Ring um die Mitte in voller Breite – an der Schale 4,4 ae auf 50 mm), oder ein Spalt
     zwischen zwei Wänden (`_spalt`: Erlaubtes, das die Hauptlage nicht erreichte, weiter als R von
     ihrem Freien und mittendrin gleich weit von zwei getrennten Stücken des Gesperrten, mit
     Material darüber – zwei Kuppeln, deren Spalt sich 1,9 mm über der Hauptlage öffnet: von unten
     kam der erste Ring mitten in den vollen Spalt, 6,1 statt 3,3 ae, 3,87 statt 3,48 min).
     Nur die Höhlung und den Spalt von oben, den Rest des Abschnitts von unten, ist versucht und
     nicht gebaut (13.7): Am Geist ist die Höhlung eine einzige Zelle, die eine Lage höher schon ans
     Freie reicht, der Spalt aber 186 mm² groß – der Geist kam damit nur auf 30,93 statt 31,07 min,
     neunmal statt siebenmal senkrecht ins Material (die Höhlung zuerst: 31,92 min).
   - *Ohne genaue Grenze* (`_RUECKFALL`: im Raster über 0,5 mm – die Vorschau, eine gröbere
     Auflösung – oder auf einer Lage, auf der ein Ring beim Nachrechnen nicht hält): Die Stufe kommt
     aus der Höhenlinie der Hüllfläche im Raster, die Ringe an der Wand aus dem Raster (das
     Gesperrte eine Zelle breiter). Das Raster weiß je Zellmitte, bis wohin Material steht – was
     eine Lage stehen lässt, ist oft schmaler als eine Zelle. Ohne Vorsicht endete an der flachen
     Kuppel im Raster 1,0 der Eilgang hinab im Material (2,4 mm³: die Zelle galt als gefräst, ihr
     Rand stand noch), und das Einfahren von der freien Seite sah unter der Stirn nur einen dünnen
     Rand (Anteil 0,04, erlaubt wie im Streifen ae) statt der Säule bis zur Oberkante – fünfmal
     senkrecht ins Material. Darum dort: zum Einfahren eine Zelle mehr Material, hinab und hinein
     nur, wo nichts unter der Stirn steht (Schwelle 0), der Eilgang endet über dem, was sicher noch
     steht (`sicher`: gesenkt nur, wo auch die Nachbarn der Zelle gefräst sind), und die Stufe zählt
     eine Zelle schmaler (das Raster sieht sie bis eine Zelle zu breit). Die genaue Grenze auch im
     Raster 1,0 (der Ring dazu 0,06 statt 0,015 mm ins Freie gerückt, dann hält sie) kostete die
     Vorschau am Geist 74 statt 2 s – darum nicht.
   Gemessen (Standardfräser, Aufmaß 0,3; Messung in 13.7): Kuppel 4,93 statt 5,40 min, die Treppe
   senkrecht 0,32 … 1,25 mm wie von oben, nur über der Kuppel 2,73 statt 3,20 min, kein Eintauchen,
   keine Rampe, nichts im Eilgang (`test_schruppen3d` (e)); Kegelstumpf 65° 10,2 statt 12,8 min;
   Geist 31,1 statt 48,9 min.
2. **Restschruppen** – kleiner Fräser nur dort, wo der große nicht hinkam
   (Abtrag). Aufwand mittel. Gebaut (P-2026-10-02-02, 0.66.0) – ohne Abtragsmodell: Was der
   große Fräser (ebene Stirn) stehen ließ, folgt aus seiner Hüllfläche – je Zelle die tiefste
   Lage seiner Stirn über ihr, gleitend über die Scheibe (ohne die Treppe seiner Lagen, die
   nimmt das Schlichten). Damit beginnt das Raster des 3D-Schruppens für den kleinen; jede Lage
   räumt wie eine Zwischenlage, nur wo Material steht, das er erreicht. Als 3D-Schruppen mit
   `DurchmesserDavor`/`EckenradiusDavor` („Restschruppen T5“); im Assistenten der Block
   „Restschruppen“ (Haken von Hand, der größte kleinere Fräser, Ø und Form davor vom
   3D-Schruppen). Gemessen (`test_restschruppen`): zwei Kuppeln R 12 mit 5,2 mm zwischen den
   Füßen, nach Ø 12 (4,2 min) mit Ø 6: 0,28 min, nur im Tal, dort 62 statt 138 mm³ über dem
   Aufmaß (das Höchste 2,2 statt 4,1 mm – auch Ø 6 kommt im Spalt nicht ganz hinunter),
   nirgends ins Teil; eine Kuppel allein: „Kein Rest“ (`szenario_restschruppen`). Dabei
   gefunden: Der Morph des Räumens rechnete an zwei Kuppeln fast endlos – jetzt nur mit einer
   Insel und mit einer Bremse, wenn er nicht vorankommt.
3. **Schlichten Zeilen** (parallel) – Raster in einem Winkel, Zickzack oder
   einseitig, **Grathöhe als Maß** (Schrittweite aus Grathöhe und Fräserform,
   `vierachs_bahn.rillenhoehe` gibt es schon), Zeilen nur über der Fläche,
   Bögen an den Umkehrpunkten. Aufwand mittel. Gebaut als „3D-Schlichten“
   (P-2026-10-01-42, 0.58.0): `schlichten3d_bahn` – Freiformflächen (nach oben,
   weder eben noch senkrecht, keine gezeichnete Fase oder Senkung); die Spitze
   auf der Hüllfläche des ganzen Teils (`hoehenfeld.je_zeile`); gefräst nur, wo
   die Hüllfläche mit den gewählten Flächen höher liegt als ohne sie (zwei
   Rechnungen je Zeile – am Fuß einer Kuppel endet die Zeile, wo die Platte den
   Fräser hält); der Abstand aus der Grathöhe (`Form.kammhoehe`, Kugel Ø 6 bei
   0,01: 0,49); längs X und Y gerechnet, die schnellere zählt; Zickzack, nahe
   Enden 0,1 mm über der Hüllfläche beider Zeilen hinüber, Lücken unter 10 mm
   auf der Hüllfläche durch; Douglas-Peucker (0,002 mm); das Aufmaß senkrecht
   zur Fläche (`Form.mit_aufmass`); im Eilgang nur bis über das Rohteil.
   Gemessen: Kuppel Ø 40, 10 hoch, Kugel Ø 6 – 87 Zeilen, 3,5 min, 1,7 s
   Rechenzeit; im Quader −0,007 … +0,022 mm auf der Kuppel (`test_schlichten3d`,
   `szenario_schlichten3d`). **Im Winkel** (P-2026-10-05-08, nur auf Wahl – Richtung „winkel“,
   Eigenschaft „Winkel“, Vorgabe 45°): das Teil um −Winkel um Z gedreht, längs X gerechnet (mit
   Höhenlinien, Maske und Rest wie sonst), die Bahn zurückgedreht; 0° und 90° sind längs X und
   Y. „auto“ rechnet ihn nicht mit – was ohne Vorgabe gewinnt, bleibt. Kuppel, 30°: 4,39 min, 87
   Zeilen, im Quader −0,008 … 0,020 mm. **Einseitig** (P-2026-10-05-09, nur auf Wahl –
   Eigenschaft „Einseitig“): jede Zeile in dieselbe Richtung, zurück im Eilgang 2 mm über dem
   Höchsten der Hüllfläche zwischen beiden Zeilen, im Eilgang hinab bis 2 mm über den Anfang,
   dann eintauchen. Kuppel längs X ohne Höhenlinien: 5,02 statt 3,58 min im Zickzack (zuerst 6,84
   – der Fräser tauchte von über der Kuppel bis an ihren Fuß im Eintauchvorschub), im Quader
   −0,007 … 0,022 mm. Offen: Bögen an den Umkehrpunkten; „Z-konstant“ für die steilen Stellen
   (Punkt 4).
4. **Z-konstant** (Höhenlinien) für steile Bereiche, **Steil/Flach**: über
   einem Grenzwinkel Höhenlinien, darunter Zeilen – in einer Operation.
   *Besser:* Surface und Waterline getrennt lassen Rippen und Stufen. Aufwand
   mittel bis groß. Gebaut als Steil/Flach im „3D-Schlichten“ (P-2026-10-01-43,
   0.59.0): die Hüllfläche zusätzlich im Raster (0,25 mm), die Neigung aus ihrem
   Gradienten; Zeilen nur, wo es flacher ist als der Grenzwinkel (45°, Eigenschaft
   „Grenzwinkel“, 0: nur Zeilen), Höhenlinien (Marching Squares aus
   `raeumen_bahn`), wo es steiler ist, überlappend um 3°; in z so weit auseinander
   wie die Zeilen in der Ebene, von oben nach unten, im Gleichlauf (das Material –
   die höhere Hüllfläche – rechts), nahe Stücke gleitend verbunden; kurze Lücken der Maske
   (bis R) entlang einer Höhenlinie fährt sie durch (B-013, P-2026-10-04-12: in der Mulde des
   Testteils mit der Kugel Ø 8 65 statt 11 Hübe im Vorschub, 1,01 → 0,92 min). An der
   Halbkugel R 15 (Fuß senkrecht): an der Flanke 0,026 statt 0,056 mm, 4,2 statt
   3,2 min. An der Grenze liegen Zeilen und Höhenlinien im Raum um √2 weiter
   auseinander als in Ebene bzw. Wand – der Grat dort bis zum Doppelten; genau
   hält ihn erst „Äquidistant“ (Punkt 5). Dazu die **Spirale** (P-2026-10-01-48,
   0.63.0): archimedisch von der Mitte der flachen gewählten Stellen nach außen, je
   Umlauf um den Zeilenabstand, die Spitze auf der Hüllfläche aus dem Raster
   (bilinear – zwischen den Knoten an einem Knick höher, nie tiefer), gefräst nur, wo
   die gewählten Flächen die Höhe bestimmen und es flacher ist als der Grenzwinkel;
   ohne Wenden, im Gleichlauf (gegen den Uhrzeigersinn nach außen: das Material
   rechts). Sie rechnet neben längs X und längs Y, die schnellste zählt – aber nur mit
   Steil/Flach: Ihr Abstand liegt in der Ebene, an jeder Flanke einer Kuppel quer zur
   Steigung; ohne Höhenlinien bliebe an der Halbkugel 0,15 statt 0,056 mm stehen, die
   schnellere Zeit wäre nicht dasselbe Ergebnis. Gemessen (`test_schlichten3d`): die
   Kuppel 3,97 statt 4,51 min (45 Umläufe, im Quader −0,007 … 0,024 mm), die Halbkugel
   mit Steil/Flach 3,69 statt 4,2 min bei 0,026 mm an der Flanke.
   **Versuch zum Besprechen (2026-10-05): Höhenlinien als Rampe.** Statt jede Höhe einzeln zu
   umfahren und senkrecht auf die nächste zu setzen (die Absätze liegen übereinander – eine Naht
   an der Wand), sinkt der Fräser im Umlauf stetig von Ring k auf Ring k+1: z gleichmäßig, die
   Lage auf der Strecke zwischen beiden Ringen dort, wo die Hüllfläche genau diese Höhe hat (nie
   darunter); oben ein voller Ring, unten einer. Nur wo jede Höhe ein geschlossener Ring ist
   (Mulde, Zapfen); zerfällt eine Höhe in Stücke, bliebe es dort bei Höhenlinien. Gemessen an der
   Kugelmulde R 12,5 (Kugel Ø 6, Grat 0,01, 45°): 1,06 statt 1,01 min, 1 statt 27 senkrechte
   Absätze, Rest an der Wand gleich (senkrecht gemessen 0,038 … 0,052), am obersten Rand 0,087
   statt 0,068 (dort ist die Hüllfläche unruhig, wo die Kugel die Kante berührt). Bild:
   `rampe_mulde_vergleich.png` (an Manuel). Nicht gebaut – Entscheidung bei Manuel.
5. **Äquidistant** (3D-Offset, gleichbleibende Grathöhe auf jeder Neigung) –
   die feinste Schlichtstrategie. Aufwand groß; nach 3 und 4. Gebaut (P-2026-10-02-04,
   0.68.0) als fünfte Richtung des 3D-Schlichtens („aequidistant“): Auf der Hüllfläche im
   Raster der kürzeste Weg im Raum vom Rand der gewählten Flächen (`_abstandsfeld`: 16
   Nachbarn bis zum Rösselsprung, höchstens 2,7 % zu lang – die Ringe also eher enger; Zeile für
   Zeile hin und zurück, in der Zeile mit der laufenden Summe der Schritte; nur numpy, kein
   SciPy), daraus die Linien gleichen Abstands alle Zeilenabstand (Marching Squares) – Ringe vom
   Rand nach innen, im Raum überall gleich weit, flach wie steil, ohne Höhenlinien; der innerste
   höchstens einen halben Abstand unter dem höchsten Wert. Im Gleichlauf, von Ring zu Ring der
   nächste Anfang. Wo die Ringe beider Seiten an einem flachen Grat enden (die Mitte eines
   Rechtecks), einmal den Grat entlang (`_grate`: der Grat des Abstandsfelds, längs flacher als
   0,5, wo der letzte Ring mehr als einen halben Abstand entfernt liegt; verkettet wie beim
   Bleistift) – an der Welle ohne ihn 0,04 mm in der Mitte. Tritt wie Spirale und Fläche
   entlang nur mit Steil/Flach an. **B-014 (P-2026-10-04-27):** Liegen die vier Rasterpunkte um
   einen Ringpunkt mehr als 5 mm auseinander (eine Stufe der Hüllfläche – die Kugel stößt an eine
   senkrechte Wand), gilt dort die genaue Höhe gegen die Dreiecke im Umkreis, und die Stelle nur,
   wo die gewählten Flächen die Höhe bestimmen – bilinear lag die Kugel in einer Kavität mit
   runden Ecken bis 0,088 mm in der Wand. **Auch zwischen den Punkten nicht ins Teil
   (2026-12-26, alle Muster):** Neben einer steilen Wand liegen zwei richtige Punkte oft einer
   unten und einer oben; der gerade Satz dazwischen lief über die ganze Wandhöhe durch die Wand
   (am Geist bis 0,23 mm). `_ohne_einschnitt` misst nach dem Vereinfachen jeden Satz auf der
   Strecke gegen die genaue Hüllfläche des ringsum um 0,004 mm dünneren Fräsers
   (`Form.geschrumpft`) – das ist die Tiefe senkrecht zur Fläche – und setzt nur dort Punkte
   dazu, wo er tiefer liegt. `_auf_hoehe` rückt die Ecken der Höhenlinien auf ihre Höhe: Marching
   Squares legte sie an steilen Wänden bis 0,19 mm ins Teil. Ebenso die Runde auf dem Teilboden
   (`_bodenrunde`, `_mit_bodenrunde`): Sie kam erst nach dieser Prüfung dazu und schnitt am Fuß
   einer 3° steilen, gewellten Wand bis 0,20 mm ins Teil; hängt die Wand örtlich über, stieg die
   Kugel mehrere Millimeter an ihr hinauf und wieder hinab. Jetzt liegen auch ihre Ecken genau auf
   dem Boden, und ihre Sätze werden geprüft. Das gilt für die Bahn aus `planen`. Danach kürzt
   `freiwege` die Wege im Freien: Bis 2026-12-26 durfte ein neuer Weg dort bis 0,05 mm unter dem
   Fertigteil liegen (Geist, oben am Kopf: 0,045 und 0,013 mm), seither höchstens 0,005 mm
   (`FERTIG_GLEICH`). Rechenzeit ohne Rechenkern am Geist: Ringe 5,9 → 21,6 s, Zeilen 1,9 → 25,2 s
   (mit Kern 0,6 → 1,1 und 0,5 → 1,1 s). **Doppelte Wege auslassen
   (2026-12-26, Haken, neu vorbelegt an):** An fast senkrechten Wänden liegen die Ringe oft nur
   Hundertstel nebeneinander – Höhenlinien eines Abstandsfelds im Raster –, und jeder fährt die
   ganze Wand hinauf und hinab. `_ohne_entbehrliches` lässt Stücke weg, deren Fläche andere
   Ringe auf höchstens 0,003 mm gleich fertig machen, je mindestens 1 s Gewinn, die Verbindung
   höchstens 12 mm; geprüft mit anderen Proben als gewählt (0,005 mm). Geist, Kugel Ø 6: 55,9 →
   48,5 min (nach `freiwege` und mit 637 statt 955 mm/min 62,1 → 55,6), an 859 000 Proben
   höchstens 0,007 mm mehr Rest; ein erfundener Turm mit gewellter Wand 19,6 → 17,8, eine Mulde
   15,9 → 14,5 min, dort höchstens 0,009 mm. Nur Kugelfräser, nur mit einem Kern, der
   Rechnung 39 kennt; auf die Wahl des Musters hat es keinen Einfluss. Gemessen (Kugel Ø 6, Grathöhe 0,01, 796 mm/min): Kuppel – 51
   Ringe, 5,07 min (Fläche entlang 4,29 bleibt), auf der Kuppel höchstens 0,017 statt 0,020;
   Halbkugel 4,91 min, an der Flanke 0,021 mm (Höhenlinien mit Zeilen 0,026, Fläche entlang
   0,034; seit 2026-12-26 0,029, 0,029 und 0,043 – die Spitze lag dort bis 0,017 mm zu tief); Welle 6,7 min (Zeilen 6,41 bleiben). Ecken unter 90° ohne eigenen Gang:
   *nachgemessen 2026-10-05* – an der Welle liegt der Rest gleichmäßig verteilt (99 % unter
   0,016 mm), die 0,03 mm sind eine einzelne Zelle bei (56, 4), nicht die Winkelhalbierenden der
   Ecken; ein eigener Gang dort brächte nichts – gelassen.
6. **Bleistift** (Kehlen) – dort, wo zwei Flächen sich treffen und der Fräser
   nicht hinkam. Aufwand mittel (Abtrag: rot/gelb-Stellen als Bahn). Gebaut
   (P-2026-10-01-46, 0.61.0) – nicht aus dem Abtrag, sondern aus der Hüllfläche:
   Wo die Kugel zwei Flächen zugleich berührt, knickt ihre Hüllfläche nach oben
   (V). `bleistift_bahn` rechnet die Hüllfläche im Raster (0,25 mm, wie das
   3D-Schlichten), sucht in vier Richtungen die zweite Differenz durch den Abstand –
   größer als 0,3 (die Steigung springt um mehr als 17°; glatte Flächen bleiben weit
   darunter) –, nimmt nur das Maximum quer zum Knick und nur an den gewählten Flächen,
   legt den Punkt zwischen die Zellen (die Spitze des V aus den Nachbarn), verkettet zu
   Linien, glättet, rechnet die Höhe an jedem Punkt genau (`huelle_an`, alle 0,5 mm) und
   vereinfacht im Raum (0,003 mm). Gemessen (`test_bleistift`): Kuppel R 25 auf der
   Platte, Kugel Ø 6 – ein Ring bei r 21,44 … 21,45 (gerechnet 21,45), z 10,000 …
   10,005, 135 mm, 0,2 min; im Quader am Ring und an der Berührstelle der Kuppel fertig,
   nirgends ins Teil; die Halbkugel R 15 (am Fuß senkrecht) bei r 17,75; eine Kuppel ohne
   Platte: keine Kehle, ein Satz. Im Assistenten der Block „Bleistift“ nach dem
   3D-Schlichten, den Haken setzt man selbst (`szenario_bleistift`). **Mehrere Bahnen**
   (P-2026-10-05-10, nur auf Wahl – Eigenschaft „BahnenJeSeite“, „Seitenabstand“; im Assistenten
   „Breite je Seite“ in mm, daraus die Bahnen aufgerundet): je Seite neben der Kehle, quer im
   Zeilenabstand für 0,01 mm Grat – im Raum gemessen (an einer steilen Seite quer weniger weit:
   ein Schritt mit dem Höhenunterschied, nachgerechnet), die Höhe genau an der geglätteten
   Stelle; von außen zur Kehle, abwechselnd links und rechts, die Kehle zuletzt, dazwischen ein
   kurzer Hub 2 mm über dem Höheren (statt über das Rohteil). Kuppel mit drei je Seite: auf der
   Platte Ringe bei r 21,93 / 22,42 / 22,91, an der Kuppel im Raum 0,49 hinauf, 1,29 min (eine
   Kehle 0,19), nirgends ins Teil (`test_bleistift`, `szenario_bleistift`).
7. **Fläche entlang** (Flowline) – Zeilen folgen den Flächenkurven (UV);
   für Kegel, Rohre, Übergänge. Aufwand mittel bis groß. Gebaut (P-2026-10-02-03, 0.67.0)
   als vierte Richtung des 3D-Schlichtens („flaeche“): je gewählter Fläche die Kurven
   gleicher Parameter, längs u und längs v gerechnet (die schnellere), quer so dicht, dass
   zwei Nachbarn im Raum nirgends weiter als der Zeilenabstand auseinander liegen (an 64
   Stellen je Kurve gemessen, quer vier Schritte je Abstand vorgerechnet); die Spitze dort,
   wo der Fräser die Fläche an der Kurve berührt (die Achse um die Stütze des Fräsers zur
   Seite der Normale – die Kugel: P + r · n), ihre Höhe aus der Hüllfläche im Raster (nie
   ins Teil, auch nicht an Nachbarflächen), gefräst nur, wo die gewählten Flächen die Höhe
   bestimmen. Offene Kurven im Zickzack, geschlossene (ein Kreis um eine Kuppel) immer im
   Gleichlauf, von einem Kreis zum nächsten nur ein Schritt quer. Weil die Abstände im Raum
   liegen, braucht sie keine Höhenlinien; sie tritt wie die Spirale nur mit Steil/Flach an.
   Gemessen (Kugel Ø 6, Grathöhe 0,01, 796 mm/min): Kuppel Ø 40 auf der Platte – 46
   Breitenkreise, 4,29 min (Spirale mit Höhenlinien 4,93, Zeilen 5,57), auf der Kuppel
   −0,006 … 0,020 mm senkrecht zur Fläche; halbe Walze R 15 × 60 – 92 Linien längs der
   Achse, 7,21 min (Zeilen mit Höhenlinien 10,33, Spirale 14,26), −0,003 … 0,017 mm; eine
   Welle (B-Spline) 6,57 min – dort sind Zeilen längs X mit 6,41 schneller und bleiben.
   Dabei gefunden und behoben: Wo die Kugel nur noch über eine Kante rollt (an der
   Außenkante eines Teils, an einem Absatz), fällt die Hüllfläche fast senkrecht; aus dem
   Raster gerechnet schnitten Höhenlinien und Spirale dort 0,05 mm in die Seite (an der
   Kante 0,32 mm senkrecht). Jetzt fahren alle Richtungen nur, wo der Fräser die gewählten
   Flächen innen berührt (`_beruehrt`: ihre Dreiecke um die Stütze verschoben ins Raster
   gelegt, eine Zelle weiter) – die Welle ohne Platte −0,010 mm in jeder Richtung, die
   nutzlose Höhenlinie am Rand fällt weg (`test_schlichten3d`, `szenario_schlichten3d`). In
   der Oberfläche durchgespielt (P-2026-10-02-06): `szenario_schlichten3d_rand` – der Block mit
   der Welle, die Operation auf die Spirale gestellt, „Auf der Maschine prüfen“ auf der
   3-Achs-Fräse: nirgends ins Teil; `szenario_mulde` – eine Kugelmulde R 30 (12 tief) in der
   Platte, 3D-Schruppen in Treppen von oben und 3D-Schlichten (Spirale mit Höhenlinien, 4,6
   min), am Rand der Mulde rollt die Kugel über die Kante zur Oberseite: nirgends ins Teil.
8. **Restschlichten** – kleiner Fräser, nur wo nötig (aus Abtrag). Aufwand
   mittel (nach 6). Gebaut (P-2026-10-02-01, 0.65.0) – nicht aus einem Abtragsmodell,
   sondern aus beiden Fräsern: Die Hüllflächen des großen (davor) und des kleinen im
   Raster, daraus je die Fläche, die der Fräser stehen lässt, wenn seine Spitze überall
   fährt (gleitendes Minimum mit dem Profil der Stirn: je Stelle die tiefste Unterseite
   im Umkreis R); wo die des großen mehr als 0,01 mm höher liegt, ist Rest – nur über dem
   Teil (neben einer Kante rollt der große Fräser höher um sie, in der Luft) und über dem
   Grat, den das Raster selbst unter der kleinen Stirn lässt (Raster² ÷ 4 r; sonst fand die
   grobe Vorschau 0,02 mm „Rest“ an einer Kuppel ohne Kehle). Die Maske um R + Zeilenabstand
   erweitert; dort fährt das 3D-Schlichten wie sonst (Höhenlinien, Zeilen, Spirale, die
   schnellste). Als 3D-Schlichten mit `DurchmesserDavor` und `EckenradiusDavor` („Restschlichten
   T4“); im Assistenten der Block „Restschlichten“ (Haken von Hand, vorgewählt der größte
   kleinere Kugelfräser, Ø und Form davor vom 3D-Schlichten im Fenster). Gemessen
   (`test_restschlichten`): Kuppel Ø 40 auf der Platte, nach Kugel Ø 6 mit Kugel Ø 2 – 3,8 min
   (die ganze Kuppel mit Ø 2: 9,1), in der Kehle am Fuß 0,18 statt 0,44 mm (gerechnet
   0,13 und 0,40), nirgends ins Teil; eine Kuppel ohne Kehle: „Kein Rest“
   (`szenario_restschlichten`). Offen: die Platte daneben fährt es nicht (das 3D-Schlichten
   fährt nur Freiformflächen) – die Kehle selbst nimmt der Bleistift.

### 4.3 Rundum und 4 Achsen (W-003)

Gebaut: Rundum schruppen und schlichten, Flächen wählen, hin und her.
Weiter (spezifikation_vierachs.md, V4c/V4d), in dieser Reihenfolge:

1. **Linien längs** – Zeilen längs der Achse bei festem Winkel: Nut,
   Abflachung, Nocke mit Kugel-/Torusfräser. Aufwand klein bis mittel.
2. **Plan indexiert (3+1)** – Rundachse steht, ebene Fläche parallel zur Achse
   wird wie beim Planfräsen gefräst (braucht Y an der Drehmaschine oder A an
   der Fräse); mit Versatz quer zur Werkzeugachse in Abfahren, Kollision und
   Abtrag. Aufwand mittel. **Passfedernut** (P-2026-10-02-05, 0.69.0): Dabei gefunden –
   der Grund einer Passfedernut (8 breit auf der Welle Ø 30) bekam mit dem Fräser Ø 8 gar
   keine Bahn (die Wände stehen genau am Rand der Stirn, die Zeilen hielten an) und mit Ø 6
   blieben die Enden 4 mm stehen. Jetzt erkennt `vierachs_planbahn.nuten` den Nutgrund im
   Rahmen der Fläche (x längs, z ihre Normale, y = z × x) mit `nut_bahn.nuten` wie im Quader
   und fräst ihn mit der Bahn „Nut“: in voller Breite die Zickzack-Rampe (der Vorschub kleiner,
   `vierachs_bahn.Punkt.anteil`), schmaler die Trochoide, zuletzt die Wand rundum; zurück mit
   a = x, Höhe = z, q = −y, C fest, Bögen in Sehnen (0,005 mm). Eine zu breite „Nut“ (eine
   Abflachung zwischen zwei Wänden) fährt weiter Zeilen. Gemessen (`test_vierachs_plan`):
   Ø 8 in 0,26 min bis an die Enden (die Mitte des Fräsers auf der Mittellinie), Ø 6 als
   Trochoide 0,71 min; `szenario_vierachs_nut` auf der Beispiel-Drehmaschine: am Ende
   „nirgends ins Teil“. **Querbohrungen** (P-2026-10-02-07, 0.70.0): Eine gewählte Bohrung
   quer zur Stange – eine ganze Zylinderfläche, Achse rechtwinklig zur Stange, das Material
   außen (`vierachs_planbahn.bohrungen`) – fräst „Plan indexiert“ mit der Bahn „Bohrung
   fräsen“ (Helix hinab, Ringe, die Wand rundum) im Rahmen der Bohrung: die Rundachse auf ihre
   Öffnung, quer versetzt mit dem Y, wenn sie nicht durch die Mitte geht; eine durchgehende von
   beiden Seiten je bis zur Mitte der Stange. Der Grund jeder Seite als Kreisscheibe für den
   Vergleich auf der Stange (`boden_der_bohrung`). Gemessen (`test_vierachs_plan`): Welle Ø 30
   mit Sackbohrung Ø 10 × 8, einer um 3 mm versetzten und einer durchgehenden Ø 8 – vier Seiten,
   1,34 min mit Ø 6, die Mitte des Fräsers nie weiter als Radius − 3 von der Achse der Bohrung,
   nirgends ins Teil; `szenario_vierachs_querbohrung`. **Radial bohren** (P-2026-10-02-08,
   0.71.0): Ist bei „Plan indexiert“ ein Bohrer gewählt (`vierachs_plan.bohrer_von`), werden die
   Querbohrungen gebohrt statt gefräst (`vierachs_planbahn.gebohrt_punkte`, wie „Bohren“ im
   Quader): auf die Ebene R knapp über dem Material, hinab, tiefer als 3 × D in Hüben von 1 × D;
   eine durchgehende von beiden Seiten, jede mit der Spitze um ihre Länge über die Mitte (so hat
   sie überall den vollen Durchmesser, und X muss nur um die Länge der Spitze unter null – ganz
   durch von einer Seite bräuchte X bis −(R + Spitze)); eine Sackbohrung nur mit der Spitze des
   Bohrers unten (sonst ein Satz: mit ebenem Grund fräst sie ein Fräser). Der Assistent nimmt
   Bohrer in die Auswahl „Fräser“ auf und wählt einen vor, wenn nur Querbohrungen gewählt sind
   und er sie alle bohrt (`vierachs_planbahn.bohrer_passt`) – bohren ist schneller als fräsen;
   die Operation heißt dann „Radial bohren T2“ und trägt die Hübe. **Dabei gefunden**: Der Grund
   einer gebohrten Sackbohrung ist die Spitze, ein Kegel – mit der Scheibe am Ende der Wand als
   Grund meldete „Auf der Maschine prüfen“ bis 14 mm „im Teil“ (im Test −11,7). Jetzt kennt der
   Vergleich die Spitze (`vierachs_planbahn.Kegelgrund`, `restmaterial._kegel_radien`). Gemessen
   (`test_vierachs_plan`): Welle Ø 30 mit einer durchgehenden Ø 8, einer Sackbohrung Ø 8 × 22 und
   einer Ø 8 × 10, beide mit Spitze 118° – drei Bohrungen von vier Seiten, sieben Hübe, 0,21 min
   mit dem Bohrer Ø 8 (gefräst mit Ø 6: 1,34 min für die Querbohrungen oben); nirgends ins Teil;
   `szenario_vierachs_radialbohren`. Ein Tiefbohrzyklus als G83 (statt der Hübe als Sätze) folgt
   mit dem Postprozessor (W-005). **Sechskant** (P-2026-10-02-10, Szenario): SW 24 vorne auf der
   Welle Ø 30, alle sechs Flächen angeklickt, der Standardfräser Ø 12 (Planen mit ae 1,5, ap 25:
   Zeilen 1,5 breit, die 3 mm in einer Lage) – sechs feste Stellungen der Rundachse, nichts
   berührt sich, am Ende nirgends ins Teil (`szenario_vierachs_sechskant`). **Fräser und Bohrer
   zugleich** (P-2026-10-02-11, 0.73.0): Ein zweiter Aufruf des Assistenten am selben Teil legte
   einen zweiten Job an (oder öffnete die Plan-Operation zum Ändern) – Fräser und Bohrer im
   selben Job gingen nicht in einem Durchgang. Jetzt bietet „Plan indexiert“ neben dem Fräser
   einen Haken für den Bohrer an, wenn auch Querbohrungen gewählt sind und ein Bohrer sie alle
   bohrt (angehakt: bohren ist schneller); „Anlegen“ legt dann „Plan indexiert T1“ (ohne die
   Bohrungen) und „Radial bohren T2“ (nur sie) in denselben Job. Der Vorschlag nennt bei
   gemischter Auswahl jede Art (`szenario_vierachs_drehteil`: Abflachung, Mantelnut und
   Querbohrung an einer Welle – nichts berührt sich, am Ende nirgends ins Teil).
3. **Rundum entgraten** (V4d) – Kanten der gewählten Flächen, die Rundachse
   dreht mit. Aufwand mittel.
4. **Taschen und Nuten auf dem Mantel** – die Tasche in der Abwicklung rechnen
   (4.1.2/4.1.3), auf den Zylinder zurückwickeln (wie FreeCADs „wrap“, aber mit
   Abtrag und Kollision). Aufwand mittel. **Nut auf dem Mantel** (P-2026-10-02-09, 0.72.0):
   Gemessen, was es schon gab: An einer Nut 8 breit, 4 tief über 120° (der Grund ein Zylinder
   R 11 um die Stangenachse, die Enden Ebenen durch die Achse – wie mit „Nut“ in PartDesign
   gedreht) kam „Rundum schruppen“ mit dem Fräser Ø 8 gar nicht hinein (4 mm blieben), mit
   Ø 6 im Mittel 0,08 mm Rest in 1,33 min (1000 mm/min). Jetzt erkennt
   `vierachs_planbahn.mantelnuten` einen gewählten Nutgrund (Zylinder um die Achse, Material
   innen, weniger als der ganze Umfang, in der Abwicklung ein Rechteck), und „Plan indexiert“
   fräst ihn mit drehender Rundachse (`_mantelnut_punkte`): in der Mitte in voller Breite die
   Zickzack-Rampe wie die Vollnut im Quader (je Fahrt höchstens ap / 2, Vorschub nach dem
   Span), unten einmal hinüber, ist die Nut breiter, Zeilen zu beiden Seiten in voller Tiefe,
   höchstens ae auseinander. Rundum hält die Stirn vor den Enden so viel Abstand, wie sie am
   Grund breit ist (asin(r ÷ R)) – oben bleibt dort ein Keil stehen: Wände durch die Achse
   schneidet ein Fräser auf der Mitte nicht genau (das ginge nur mit dem Y). Gemessen
   (`test_vierachs_plan`): die Nut 8 × 4 über 120° und eine 12 × 3 über 90° mit Ø 8 – 0,43 min
   (500 mm/min), der Grund ohne Rest, nirgends ins Teil; `szenario_vierachs_mantelnut`. Offen:
   Nuten, die nicht rechteckig abgewickelt sind (Kurvennut, Schmiernut als Wendel), Taschen mit
   Inseln, die Enden mit dem Y genau.
5. **Nockenwellen, Exzenter** – rundum schruppen kann es; schlichten mit
   Linien längs und Grathöhe. Aufwand klein, prüfen. Geprüft (P-2026-10-02-06,
   `szenario_vierachs_nocke`): Welle Ø 30 × 100 mit einem Nocken Ø 44, 6 mm außermittig, auf
   der Beispiel-Drehmaschine – „Rundum schruppen“ (T1 Ø 12) und „Rundum schlichten“ (T2 Kugel
   Ø 6) angehakt und angelegt; „Auf der Maschine prüfen“: alle Achsen in ihren Grenzen,
   „Nichts berührt sich“, am Ende nirgends ins Teil.

### 4.4 5 Achsen

1. **3+2 indexiert** – Kopf oder Tisch schwenken, dann 2,5D/3D aus 4.1/4.2 in
   der geschwenkten Ebene; die Maschine liefert die Stellung, Reichweite und
   Kollision prüfen. Aufwand mittel (die Kette kann es – `reichweite` löst
   Rundachsen aus der Bahn).
2. **Simultan: Flankenfräsen (Swarf)** – die Fräserflanke liegt an einer
   Regelfläche an. Aufwand groß.
3. **Simultan: Schlichten mit Anstellwinkel** – Kugel/Torus mit Vor- und
   Seitenneigung für bessere Schnittbedingungen. Aufwand groß; nach 4.2.5.

Für Manuels Maschine (Drehmaschine mit C und Y) zählen zuerst 4.1, 4.3 und
4.2.3/4.2.4; 4.4 kommt, wenn eine 5-Achs-Fräse gebraucht wird.

## 5. Was überall besser sein soll – die Grundsätze

Kurzfassung aller Regeln für die Bahnen, mit Rangfolge: [regelwerk_bahnen.md](regelwerk_bahnen.md).

**Einfahren – die Regel** (Manuel, 2026-10-12: „das einzige szenario wo zickzack fahren in
fräser z richtung sinnvoll ist ... ist wenn du eine nut herstellen willst und die nicht von ausen
zugänglich ist also eine geschlossene nut ... nur da und sonst nirgends .. wobei selbst da würde
ich wenns irgendwie geht auf eine helix setzten“). Für jede Strategie, in dieser Reihenfolge:
1. **Von außen, aus der Luft, mit vollem ap** – wo das Material von einer Seite offen ist (vor der
   Stange, neben dem Rohteil, wo das Schruppen schon geräumt hat): senkrecht in der Luft hinab,
   dann seitlich hinein. Kein Eintauchen ins Material.
2. **Helix** – wo es geschlossen ist und Platz für einen Kreis ist (Durchmesser größer als der
   Fräser, damit die Mitte nicht schneidet und die Späne nach oben können). Die Kontur fährt in
   einer geschlossenen Kontur stattdessen die Wendel längs der Kontur – aber nur, wenn deren
   Schleife im Radius wenigstens einen halben Millimeter hat (`kontur_bahn.WENDEL_MIN_RADIUS`,
   P-2026-10-17-35): Auf einer kleineren Schleife ist die Wendel ein Eintauchen mit Wackeln (am
   Testteil 57 Umläufe auf einem Dreieck von 0,35 mm) – dann senkrecht hinab mit dem
   Eintauchvorschub. Größer darf die Grenze nicht sein: In einer Bohrung schneidet die Wendel beim
   Hinab die Wand, ihr Weg ist Tiefe ÷ tan(Eintauchwinkel), gleich für jede Schleife.
3. **Zickzack-Rampe** – nur in einer geschlossenen Nut, die für eine Helix zu schmal ist.

**Von außen mit dem Fräser, der klein genug ist** (Manuel, 2026-10-18: „wenn … man von ausen
einfahren kann mit einem fräser der klein genug ist kann man das von ausen rausarbeiten .. wenn man
von ausen nicht rein kommt eine helix fahren und dann morpfspirealen rausfahen“; zum C-Ring, Bild
`docs/bilder/vorschlaege/cring_schlitz_fraeser.png`: „Ja, dort der kleinere“): Ein Gebiet, in das
die Mitte des Fräsers von außen nur durch eine Engstelle schmaler als 2 D kommt (am C-Ring Schlitz
und Bohrung hinter dem Keil 12–18 mm für den Ø 12), lässt das Räumen aus, wenn die Kiste einen
kleineren Fräser hat; „Rest räumen“ nimmt es mit dem größten, der bequem hineinkommt, von außen –
und nur dieses Gebiet (`raeumen_bahn._eng_von_aussen`, `Raeumwerte.eng_lassen`, `nur_eng`).
Was von außen gar nicht erreichbar ist (eine geschlossene Tasche), räumt der große Fräser mit Helix.
Gebaut für „Plan indexiert“ (P-2026-10-12-161); die anderen Strategien danach durchsehen.
Über allem steht „nie in voller Breite“ (Abschnitt 12.1): Nach der Helix fährt der Fräser auf der
Lage zur Bahn. Ginge das durch Material, das die Helix nicht gebohrt hat – beim ersten Umlauf einer
geschlossenen Tasche, wo die Kontur allein räumt –, schnitte er dort mit dem ganzen Durchmesser.
Dann gilt dort noch die Rampe längs der Bahn. Die Kontur prüft das je Einfahrt
(`kontur_bahn._haelt_last`: innerhalb von R − 1,25 · ae nur Bohrloch, Luft oder Geräumtes, auch
auf der ersten Fräserbreite der Bahn); ebenso das Hinab-daneben-und-quer-hinein
(P-2026-10-16-02 – vorher, seit P-2026-10-12-162, am Prüfstand 12 mm Vollschnitt in der Tasche).

0. **Die Zeit entscheidet** (Manuel, 2026-10-01: „Natürlich muss man immer
   den schnellsten Weg für das gewählte Werkzeug finden … nur muss halt auch
   immer die schnellste Strategie gefunden werden“). Genau so:
   - *Gegeben* sind die Aufgabe (die gewählten Flächen, Wände und Taschen des
     Teils, das Rohteil) und das gewählte Werkzeug mit seinem Einsatz (ae,
     ap, vc, fz, Eintauchwinkel). Die Einsatzwerte sind die Grenze – mehr
     Eingriff gibt es nicht, weniger nur, wo die Geometrie es verlangt.
   - *Der schnellste Weg für dieses Werkzeug:* Jede Strategie hat
     Freiheitsgrade – Zeilenrichtung, Startstelle, Lagen (volle Schneide:
     so wenige wie möglich), Einstieg (Rampe, Helix, senkrecht), von innen
     oder von außen, Reihenfolge der Bereiche. Der Assistent **rechnet** die
     Varianten mit dem Zeitmodell (Vorschub aus dem Einsatz, Eilgang
     10 m/min, Beschleunigung 1 m/s², anhalten an Ecken – `bahn.zeit`,
     Spezifikation Simulation 4d) und nimmt die schnellste. Eine Regel ohne
     Rechnung gilt nur, wo sie die Zeit nachweislich begründet (Gleichlauf,
     Bögen statt Ecken).
   - *Die schnellste Strategie:* Alle Strategien, die die Aufgabe lösen
     können, treten mit derselben Zeit gegeneinander an. Der Assistent setzt
     den Haken bei der schnellsten und schreibt die anderen mit ihrer Zeit
     daneben – damit man sieht, warum. Keine Strategie wird gewählt, weil
     sie üblich ist.
   - *Der Maßstab fürs Bauen:* Manuels Platte mit dem Standardfräser
     (Abschnitt 11). Jede neue Strategie muss dort für ihre Aufgabe schneller
     sein als die bisherige, sonst kommt sie nicht in den Vorschlag; die
     Prüfung rechnet das nach.
   - *Vor der Zeit* stehen nur Sicherheit (nirgends ins Teil, Aufmaß,
     Kollision, Reichweite) und die Grenzen des Einsatzes – **und das
     Ergebnis** (Manuel, 2026-10-03: „wir haben ja als Spezifikation die Zeit
     als größten Faktor, was nicht ganz richtig ist … die Form des Bauteils
     und eben das Akkurate da schon auch mit reinnehmen … das Teil sollte
     danach schon so ausschauen, wie's ausschauen soll“; auf Nachfrage: „es
     hilft ja nichts, wenn man eine Platte mit einem Ø-20-Zapfen gezeichnet
     hat, aber der Zapfen ist dann nicht rund, weil die Werkzeugwege so
     schneller waren … die Werkzeugwege müssen SINNVOLL und SCHNELL sein,
     aber sie müssen natürlich auch das Bauteil abbilden“). Das heißt:
     Näherungen – das Raster (0,05 mm), die Vielecke des Adaptiv-Kerns, Ringe
     aus dem Abstandsfeld – gibt es nur beim Schruppen und nur hinter dem
     Aufmaß; **die letzte Bahn an jeder Fläche folgt der Zeichnung**: Wände
     und Zapfen die Kontur oder „Schlichten danach“ mit den Bögen und Kanten
     des Modells (G2/G3, kein Vieleck), Böden eben ohne Aufmaß, Bohrungen im
     gezeichneten Durchmesser, Freiformflächen das 3D-Schlichten in der
     gewählten Grathöhe. Nur Bahnen, die das Teil so hinterlassen, treten im
     Wettbewerb an; unter ihnen entscheidet die Zeit. Der Prüfstand
     (Abschnitt 9) hält das für Rest, Schnitt ins Teil, Eilgang im Material
     und Last. **Gebaut (P-2026-10-03-04):** Der Assistent sagt rot unter
     den Schritten, welche gewählte Fläche am Ende keine genaue Bahn hätte
     (`_fertige_flaechen` je Block: Planfräsen und Räumen ohne Aufmaß am
     Boden, Nut/Kontur/Bohrung mit „Schlichten“, „Schlichten danach“ mit
     seinen Haken, Bohren, Reiben, Senken, Gewinde, Entgraten, 3D-Schlichten;
     Schruppen mit Aufmaß zählt nicht), und welche Haken sie fertig machten:
     „Ohne genaue Bahn am Ende – das Teil wäre dort nicht, wie gezeichnet:
     Face3. Dafür anhaken: „Planfräsen“, „Schlichten danach“.“

   Gebaut: die Zeilenrichtung des Planfräsens (beide gerechnet, die
   schnellere; P-2026-10-01-24); die Varianten des Räumens (vom Rohteil her
   oder um die Inseln, beide gerechnet) und der erste Wettbewerb der
   Strategien – Planfräsen gegen Räumen auf denselben Flächen: der Assistent
   rechnet beide, sobald eins angehakt ist, setzt den Haken bei der
   schnelleren und schreibt an beide Zeilen, um wie viel (P-2026-10-01-25,
   0.44.0). Offen: Räumen gegen die Kontur in der Tasche (heute: Räumen für
   Taschenwände anhakbar, die Hilfe nennt die schnellste Folge), der Einstieg
   (Rampe/Helix/senkrecht nach Zeit), die Startstelle (am Ende der vorigen
   Operation), die Reihenfolge der Bereiche nach Eilgangweg.

   *Sichergestellt* wird das mit dem **Prüfstand** (`pruefstand.py`,
   `test_pruefstand.py`, P-2026-10-01-26; Manuel: „Finde einen Weg, das
   sicherzustellen … immer den definierten Fräser mit den definierten Werten
   und verschiedene Bahnen durchfahren“): Jede Strategie in jeder Variante wird
   mit dem Standardfräser an den Maßstabsteilen (Manuels 50 × 50 mit Zapfen,
   der Block mit Absatz, der Block mit Tasche, die Platte) gerechnet und im
   Quader Satz für Satz abgefahren. Gemessen werden Zeit, Vorschub- und
   Eilgangweg, Luft (Vorschub ohne Abtrag), Eintauchen und Rampen im Material,
   Halte, der Rest auf der Fläche, der Einschnitt ins Teil, der Abtrag im
   Eilgang und die Untergrenze – das Volumen durch ae · ap · vf, als wäre der
   Fräser nie aus dem Eingriff; Zeit zu Untergrenze ist der Wirkungsgrad.
   Vier Urteile lassen eine Bahn durchfallen: ins Teil geschnitten, etwas
   stehen geblieben, im Eilgang abgetragen, zu viel Luft. Dazu drei Regeln:
   jede Strategie nimmt von ihren Varianten die schnellste; zwischen den
   Strategien steht fest, welche wo gewinnt (Räumen auf dem Zapfen-Block und
   der Platte, Planfräsen am Absatz, Räumen + Kontur in der Tasche); und keine
   Bahn wird langsamer als ihre Bestmarke (`tests/bestmarken.json`; mit dem Adaptiv-Kern
   von 26.3 `tests/bestmarken_26.json`, P-2026-10-10-43) – schneller
   darf jede, dann werden die Bestmarken neu geschrieben, und der Verlauf sagt,
   warum. Der erste Lauf fand gleich drei Fehler: die Wandfahrt des Planfräsens
   lief vor dem Zapfen quer durch ihn (zum Anfang der vorigen Zeile statt zu
   ihrer nächsten Stelle), der Eilgang des Räumens fuhr beim Einfahren bis
   knapp über die Lage, auch wo unter der Stirn noch ein Rest stand, und die
   Ringe um die Zwickel neben einer Insel fanden keinen Eingang (ein ganzer
   Ring fängt jetzt dort an, wo einer passt). Mit den Messungen an der ganzen
   Platte (P-2026-10-01-27: Oberseite und Tasche in einer Operation, die Kontur
   nach dem Räumen, jede mit `vorher` – gezählt wird nur, was nach den
   vorigen Bahnen noch abgeht) fand er zwei weitere: Oberseite und Taschenboden
   in einem Räumen fuhren 20 mm ins Teil und brauchten 56 statt 34 min – die
   Hüllfläche ließ alle gewählten Flächen weg, auch den Taschenboden unter der
   Oberseite (jetzt eine Hüllfläche je Höhe, `hoehenfeld.netze_je_hoehe`, im
   Planfräsen derselbe Fehler, mit behoben) –, und die Varianten wurden in
   Taschen ungleich verglichen (dort zählt nur „inseln“: von innen nach außen).
   Die Platte gesamt – Räumen Oberseite und Tasche, Kontur Tasche, Kontur
   Zapfen – braucht 34,7 min (Untergrenze 31).

   Seit P-2026-10-01-49 misst er auch den **Eingriff** (Grundsatz 3: nie mehr
   als ae · ap): je Satz der Abtrag im Ausschnitt um ihn und seine größte Tiefe,
   über 3 mm Weg die Breite (Σ Abtrag ÷ Σ Weg · Tiefe; Rampen, Eintauchen und
   Eilgänge zählen für sich). Ein fünftes Urteil: mehr als 5 mm in voller Breite
   (über 0,75 · Ø, und Breite · Tiefe über ae · ap). Es fand, dass mehrere
   Bestmarken auf Vollschnitten standen: Das Räumen „rohteil“ biss mit dem Rechteck
   in die Inseln (auf der Platte 120 mm in voller Breite, 20 tief – jetzt Ringe aus
   dem Weg um die Inseln herum), am Absatz lief sein letzter Ring voll an der Wand
   (jetzt der Ring an der Wand mit dem Rest), die erste Zeile des Planfräsens griff
   0,8 · Ø breit ins Rohteil (auf der Platte 9,6 × 20 mm – jetzt an offenen Seiten
   höchstens so breit, dass Breite · Tiefe nicht über ae · ap liegt; steht vor der
   ersten Zeile eine Wand, wie in einer Tasche, hat sie keine freie Seite: dann je
   Lage höchstens ae · ap ÷ Ø tief), und das 3D-Schruppen erbte den Biss in die
   Kuppel (Eingriff bis 4,8 ae, jetzt 1,6). Ehrlich gerechnet: Platte Räumen 33,9
   statt 33,1 min, Planfräsen 41,9 statt 39,3; Zapfen-Block Planfräsen 5,7 statt
   4,8; Absatz Räumen 2,7 statt 2,0, Planfräsen 2,1 statt 1,7 – die Platte gesamt
   35,6 min. Die Rangfolge bleibt. Nur zum Vergleich gemessen (ohne Urteil über die
   Breite): die Kontur in der Bohrung Ø 34 (ihr Einfahrbogen nach der Rampe läuft
   durch volles Material, 8 mm; Bohrungen fräst „Bohrung fräsen“).
1. **Tangential ein- und ausfahren.** Nie senkrecht in die Wand; Bogen und
   Gerade nach Fräser-Ø; in Taschen Helix oder Rampe mit dem Winkel aus der
   Werkzeugtabelle (Eintauchwinkel gibt es schon).
2. **Bögen statt Ecken.** Zwischen Zeilen, in Ecken, an Umkehrpunkten – G2/G3
   in der Ausgabe, wo die Steuerung es kann (W-005).
3. **Gleichmäßiger Eingriff.** Schruppen mit ae aus „Schruppwerte planen“,
   Trochoiden, wo die Nut voll würde; in Ecken nicht mehr als das geplante ae.
4. **Gleichlauf** als Vorgabe, Gegenlauf wählbar. Gleichlauf heißt bei
   rechtsdrehender Spindel (M3): das Material rechts der Fahrtrichtung, wie
   bei G41 – um einen Zapfen im Uhrzeigersinn, in einer Tasche oder Bohrung
   gegen ihn. (Bis P-2026-10-01-27 stand hier „Material links“ – das war
   Gegenlauf; seit P-2026-10-01-28 richtig herum, Kontur und Räumen.) Steht der
   Werkzeug-Controller auf „Reverse“ (M4, Manuel 2026-10-02: die Spindel kann
   beide Richtungen), spiegeln alle Bahnen mit Gleichlauf die Richtung – das
   Material liegt dann links (`spindel.fuer_m3`; Kontur, Restmaterial,
   Entgraten, 3D-Schlichten, Räumen, Bohrung fräsen, Nut, Gewinde fräsen,
   3D-Schruppen; P-2026-10-02-20). FreeCADs eigene Operationen fragen danach
   nicht. **Allgemein, für jede Maschine** (Manuel: „es geht um alle Maschinen“,
   P-2026-10-02-23): Gleichlauf entsteht aus der Bewegung an der Schneide, nicht
   aus S allein. `spindel.ist_gleichlauf(achse, fahrt, material)` rechnet es im
   Rahmen des Teils: Werkzeugachse vom Halter zur Spitze, die Fahrt gegenüber dem
   Teil, die Seite des Materials – Gleichlauf bei M3, wenn das Material von der
   Spindel aus rechts der Fahrt liegt, (fahrt × −achse) · material > 0. Senkrecht
   über dem Tisch ist das G41; radial am Mantel macht die Rundachse die Fahrt: Die
   Spirale von „Rundum schruppen/schlichten“ dreht φ steigend, wenn sie zum Futter
   vorrückt (M3), fallend mit M4; die Wände der Mantelnut je Seite andersherum
   (vorn fallend, hinten steigend); Helix der Querbohrung und Passfedernut wie im
   Quader im Rahmen der Fläche. In welche Richtung C dafür an der Maschine dreht,
   rechnen die Befehle mit ihrem Drehsinn (C = −Drehsinn · φ) – so stimmt es auf
   jeder Maschine, mit C an der Drehmaschine wie mit A an der Fräse. „Rundum
   entgraten“ (P-2026-10-02-25): je Kante die Seite des Materials aus den beiden
   Flächen daran (wohin sie von ihr weg zeigen), daraus die Richtung jedes Stücks –
   um eine Abflachung herum bleibt es eine Fahrt. Die Zeilen hin und her wählbar
   (P-2026-10-02-24).
5. **Keine Luftschnitte.** Bahn nur dort, wo Material steht (Abtrag) – bei
   Zeilen, Lagen und Restbearbeitung. **Eine allgemeine Regel für jede Strategie** (Manuel,
   2026-10-18, zum C-Ring aus Rundmaterial, wo die Kontur den Mantel durch die Luft abfuhr: „das
   sollte eine generelle regel sein ... wenn der fräser ... in der luft fährt .. ist das dumm ..
   darum wollen wir das nicht !!!!! schreibs auf ... keine luftfahrten wenn luftfahren solten die
   schnell passeieren !!! und wenn rohteil schon fertigteil durchmesser hat ... dann muss man da
   auch nimmer drüber juckeln !“):
   - Kein Vorschub durch die Luft. Muss der Fräser durch die Luft, dann schnell (Eilgang der
     Maschine oder Freivorschub, `freiwege`), nicht im Arbeitsvorschub.
   - Hinab im Eilgang bis knapp über das Material: rundum vor der Stirn der Stange ganz hinab,
     beim Schlichten bis zur Sicherheit über den Rest nach dem Schruppen
     (`vierachs_bahn._vor_der_stange_hinab`, `_ueber_dem_rest_hinab`, P-2026-10-18-92 – vorher
     tauchte jede Lage der Spirale im Vorschub von der Sicherheitshöhe hinab, am Geist 35 mm je
     Lage, beim Schlichten 44 mm).
   - Hat das Rohteil an einer Fläche schon das Fertigmaß (Rundmaterial Ø 60 am Ø-60-Mantel, ein
     Quader ohne Aufmaß an der Seite), fährt dort niemand mehr drüber – weder Schruppen noch
     Schlichten (`gui_bearbeitung.wand_ohne_rohteil`: 0,5 mm vor der Wand kein Rohteil).
   - Sind Böden und Wände bis zur Unterkante gewählt, räumt das Räumen über alles von der Kante
     des Rohteils her bis zur Unterkante (der Materialstand kennt das Rohteil); die Kontur
     schruppt diese Wände nicht noch einmal, „Schlichten danach“ macht sie fertig (W-033/W-034).
6. **Restmaterial kennen.** Ein Abtragsmodell je Job (Abschnitt 7): jede
   Operation weiß, was die vorige ließ; „Rest“ ist eine Strategie, keine
   Schätzung.
7. **Vorschub nach Eingriff.** In Ecken und beim Austritt langsamer, auf der
   Geraden voll – aus der Spandicke, nicht aus dem Bauch.
8. **Grathöhe als Maß.** Schlichten fragt „wie glatt“ (Ra bzw. Grathöhe),
   nicht „welche Schrittweite“; die Schrittweite folgt aus Fräserform und
   Neigung.
9. **Toleranz und Glättung.** Punktabstand nach Sehnenfehler (haben wir:
   `_zusammengefasst`), Glättung ohne Verletzung der Toleranz (V6).
10. **Kurze Wege, ehrliche Zeit.** Reihenfolge der Bereiche nach Weg,
    Eilgänge über sicherer Höhe nur, wo nötig; die Zeit steht im Assistenten
    und im Prüffenster.

Und alles **geprüft**: Abtrag (Farben), Kollision, Reichweite – bevor es an
die Maschine geht.

## 6. Bedienung

- **Ein Assistent „Bearbeitung“** (der heutige „4-Achs-Bearbeitung“ wächst
  dazu): 1 Rohteil (Stange, Quader, aus dem Modell), 2 Flächen/Bereiche
  (anklicken, „alles“, „Oberseite“, „diese Tasche“), 3 Werkzeuge (Schruppen,
  Schlichten, Rest – aus der Werkzeugverwaltung, mit Schnittwerten), 4
  Vorschlag: „Tasche adaptiv mit T1, dann Kontur schlichten mit T2 – 4 min“
  – änderbar, mit Begründung, dann „Anlegen“. Ein Strg+Z nimmt alles zurück.
- **„Was willst du machen?“** bleibt die Frage in Schritt 2; die Antworten
  sind Strategien in Sätzen („Tasche ausräumen“, „Fläche glätten“, „Kanten
  brechen“), nicht Operationsnamen.
- **Vorschläge mit Grund:** „Zeilen längs, weil die Abflachung schmal ist“,
  „Höhenlinien oben, weil die Wand steiler als 60° ist“. Wer anderes will,
  wählt es – und sieht die Zeit beider Wege.
- **„Mehr …“** für Toleranz, Überlauf, Ein-/Ausfahrlänge, Gleich-/Gegenlauf;
  die Vorgaben stehen grau da.
- **Prüfen mit einem Klick** aus dem Assistenten (Abtrag, Kollision, Zeit) –
  vor „Anlegen“ als Vorschau, danach im Prüffenster.
- **Hilfe je Strategie:** was sie tut, wann sie passt, ein Bild.

## 7. Rechenkern

- **Höhenfeld** (`hoehenfeld.py`, neu): das Netz des Teils als Raster z(x, y)
  mit numpy – Auflösung nach Toleranz (0,01–0,05 mm) und Fräser-Ø; dazu die
  Hüllfläche je Fräserform (Kugel, Torus, Schaft, Kegel) als Faltung über dem
  Raster (Dropcutter). Wie `vierachs_huelle`, nur eben. Ohne OCL.
- **Abtragsmodell** (`restmaterial` verallgemeinern): heute die Stange als
  r(a, φ); für 2,5D/3D ein Höhenfeld des Rohteils, das jede Operation
  abträgt (Dexel längs Z); rundum bleibt, wie es ist. Die Farben am Ende
  gelten für beide.
- **Bahn-Datenmodell** (`vierachs_bahn.Bahn` verallgemeinern): Punkte,
  Bögen, Vorschub je Satz, Eilgang, Ein-/Ausfahrt als Typ; daraus die
  Ausgabe mit G1/G2/G3 und F; Glättung und Zusammenfassen nach Toleranz an
  einer Stelle für alle Strategien.
- **Operationen:** wie `RundumSchruppen` – eigene `PathOp.ObjectOp`-Klassen,
  damit Job, Postprozessor und Simulation von FreeCAD weiter gehen; die
  Eigenschaften bleiben in Sätzen erklärt.
- **Prüfen:** Abtrag, Kollision und Reichweite nehmen die Bahn wie heute.

## 8. Schneller und sparsamer rechnen

Erst messen, dann ändern; die Bahn darf sich nicht ändern (Vergleichstest
mit gespeicherten Bahnen, Abschnitt 9).

- **Messen** (`scripts/bahn_messen.py`, neu): Zeit und Spitzen-Speicher
  (`tracemalloc`) je Schritt – Vernetzen, Hüllfläche, Zeilen, Zusammenfassen,
  Befehle, Abtrag, Kollision – auf drei Teilen (Welle Ø 60 × 100, Manuels
  Testteil, ein großes Teil 300 mm). Die Zahlen kommen in diese Datei.
- **Wo es vermutlich kostet:** die Hüllfläche je Winkel (`je_winkel`,
  Dreiecke × Strahlen), die Kollision (distToShape), das Vernetzen
  (`tessellate`), Python-Schleifen in den Zeilen, `Path.Command`-Listen
  (Speicher bei 100 000 Sätzen), doppelt gerechnete Hüllen für Vorschau und
  Operation.
- **Mittel:** numpy statt Schleifen; das Netz und die Hülle je Modell einmal
  rechnen und wiederverwenden (Vorschau, Operation, Abtrag); Raster nach
  Toleranz statt fest; float32, wo die Toleranz es erlaubt; Sätze beim
  Schreiben zusammenfassen statt erst alle Punkte zu halten; Kollision nur
  auf den Bereichen, die sich bewegen (haben wir zum Teil).
- **Gemessen** (P-2026-09-30-71/-75, FreeCAD 1.1.3, `scripts/bahn_messen.py`;
  Schaftfräser Ø 12, Kugel Ø 6, Schrittweite 0,5; Zeit ohne Speichermessung –
  mit `tracemalloc` war alles zwei- bis siebenmal langsamer):

  | Teil | Hülle | Schrupp­bahn | Befehle | Rest nach dem Schruppen | Schlicht­bahn | Befehle | zusammen | Spitze |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | Welle Ø 60 × 100 (500 Dreiecke, 5 500 / 54 000 Punkte) | 0,5 s | 0,4 s | 0,0 s | 1,4 s | 2,3 s | 0,4 s | 5,1 s | 26 MB |
  | Welle mit Absatz und Abflachung (1 136 Dreiecke, 23 000 / 69 000 Punkte) | 0,6 s | 0,7 s | 0,2 s | 2,0 s | 2,3 s | 0,5 s | 6,4 s | 31 MB |
  | Groß Ø 200 × 300 (1 632 Dreiecke, 187 000 / 169 000 Punkte) | 0,6 s | 1,0 s | 1,4 s | 12,3 s | 2,7 s | 1,1 s | 19,0 s | 195 MB |
| … nach P-2026-09-30-77 (Rest blockweise) | 0,7 s | 1,2 s | 1,2 s | 10,6 s | 2,8 s | 1,2 s | 17,9 s | 104 MB |

  Vernetzen, Hülle, Schruppbahn und Befehle sind schnell genug. Was zählt: der
  **Rest nach dem Schruppen** – am großen Teil 12 s und 195 MB
  (`restmaterial.Stange.fahre_stuecke`: jede Fahrt in Teilschritte von 0,5 mm
  zerlegt, alle 1,1 Millionen Stellen auf einmal, je Stelle 50 × 13 Zellen in
  `_block`) – und die **Schlichtbahn** mit 2,3 s auch am kleinen Teil (die
  Hülle je Winkel bei 0,5° auf dem 0,005-mm-Netz: `_kanten_kugel`,
  `_dreiecke_treffen`, dazu `_nicht_tiefer` und `_zusammengefasst`).
- **Ziel** (aus der Messung): die Welle unter 5 s, das große Teil unter 15 s,
  Spitze unter 100 MB – und die goldenen Bahnen bleiben grün
  (`tests/test_goldene_bahnen.py`, P-2026-09-30-73). Der Speicher des Rests
  ist erledigt (P-77: die Fahrten blockweise, 195 → 42 MB, gleiches Ergebnis;
  die Spitze liegt jetzt bei der Schlichtbahn, 104 MB), dann seine Zeit (Stücke statt
  Teilschritte: ändert den Rest um Bruchteile eines Mikrometers – nur mit
  neuen goldenen Bahnen und einem Satz im Verlauf), dann die Schlichtbahn
  (Dreiecke je Winkel vorab auf den Streifen unter dem Fräser eingrenzen).

## 9. Prüfbarkeit

- **Goldene Bahnen:** für jede Strategie eine gespeicherte Bahn zu einem
  Testteil; der Test vergleicht Punkte und Sätze (Toleranz 1 µm) – so
  fällt jede Änderung auf, gewollt oder nicht. Beschleunigen ohne Änderung
  der Bahn heißt: der Test bleibt grün.
- **Abtrag-Vergleich:** nach jeder Strategie die Farben gegen das Modell –
  nirgends rot (zu wenig) oder blau (im Teil), gelb nur unter dem Aufmaß.
- **Kollision:** kein Befund auf den Beispielmaschinen.
- **Grundsätze prüfbar:** kein senkrechter Eintritt in Material (Winkel der
  Bahn beim ersten Kontakt), kein Satz mit Eingriff über dem geplanten ae,
  keine Zeile ganz in der Luft.
- **Zeit- und Speicherbudget** je Testteil im Test, mit Luft (×2).
- **Szenarien** für die Oberfläche: Assistent mit Vorschlag, Ändern, Prüfen.

## 10. Stufen (Vorschlag) und Entscheidungen

Reihenfolge – jede Stufe ist für sich nützlich und geprüft:

- **S1 – Messen und Grundlagen** (klein): `bahn_messen.py`, goldene Bahnen
  für rundum, Bahn-Datenmodell mit Bögen und Ein-/Ausfahrt, Ausgabe G2/G3.
- **S2 – Rundum fertig** (mittel): Linien längs, Plan indexiert, Rundum
  entgraten (4.3.1–3) – auf Manuels Maschine zuerst.
- **S3 – 2,5D Kern** (groß): Höhenfeld und Abtrag für Ebenen; Planfräsen,
  Kontur mit Ein-/Ausfahren, Tasche adaptiv mit Bögen und Trochoiden,
  Restmaterial; Bohren und Gewinde übernommen; der Assistent schlägt vor.
- **S4 – 3D Schlichten** (groß): Zeilen mit Grathöhe, Steil/Flach, Bleistift.
- **S5 – 3D Schruppen und Rest** (groß): ebenenweise adaptiv, Restschruppen.
- **S6 – 3+2 und Feinschliff** (mittel): indexiert schwenken, Glättung (V6),
  Vorschub nach Eingriff, Reihenfolge.
- **S7 – Simultan 5 Achsen** (groß, später).

Entscheidungen (Claude, zur Besprechung):

- **E1 – Womit anfangen?** (a) S1 → S2 → S3 – **Empfehlung**: erst Manuels
  Maschine rundum fertig, dann das, was jeder Fräser täglich braucht; (b)
  gleich S3 (2,5D) – der größte Nutzen für 3-Achs-Fräser, aber rundum bleibt
  halb; (c) gleich 3D – am eindrucksvollsten, aber ohne 2,5D-Grundlagen.
- **E2 – 3D-Kern selbst oder OCL?** (a) selbst mit numpy (Höhenfeld) –
  **Empfehlung**: läuft überall, passt zu Hülle und Abtrag, prüfbar; (b) OCL
  nutzen, wo vorhanden – schneller zu haben, aber fehlt in manchen Builds und
  kennt weder Abtrag noch Halter.
- **E3 – Schruppen: adaptiv oder trochoidal zuerst?** (a) adaptiv mit
  Trochoiden in Ecken – **Empfehlung**, ein Kern für Tasche, Ebene, Lage;
  (b) Offset-Tasche mit Bögen zuerst – einfacher, weniger Gewinn.
- **E4 – Ein Assistent oder ein Befehl je Strategie?** (a) ein Assistent
  „Bearbeitung“ mit Vorschlag – **Empfehlung** („maximal bedienerfreundlich“);
  (b) je Strategie ein Knopf wie in FreeCAD – vertraut, aber wieder Parameter.
- **E5 – Wie stark vorschlagen?** (a) Vorschlag mit Grund, änderbar –
  **Empfehlung**; (b) nur anbieten, nichts vorwählen; (c) fest, ohne Wahl.
- **E6 – Vorschub nach Eingriff:** (a) in Ecken und beim Austritt aus der
  Spandicke gerechnet – **Empfehlung**, das ist die Qualität, die die Maschine
  spürt; (b) ein Vorschub je Operation wie in FreeCAD.
- **E7 – Grathöhe oder Schrittweite beim Schlichten?** (a) Grathöhe
  (Vorgabe 0,005 mm), Schrittweite daraus – **Empfehlung**; (b) Schrittweite
  aus der Werkzeugtabelle wie heute – vertraut; beides zeigen, eines
  eingeben.

**Entschieden** (Manuel, 2026-10-01, auf E1–E7 mit den Empfehlungen: „Egal
Hauptsache du arbeitest weiter??? Also ja“): E1 (a) S1 → S2 → S3, E2 (a)
eigener 3D-Kern mit numpy, E3 (a) adaptiv mit Trochoiden, E4 (a) ein
Assistent „Bearbeitung“ mit Vorschlag, E5 (a) Vorschlag mit Grund, änderbar,
E6 (a) Vorschub nach Eingriff, E7 (a) Grathöhe mit Vorgabe 0,005 mm. S1 ist
gebaut (Messen P-71/-75/-76, goldene Bahnen P-73, Rest blockweise P-77); das
Bahn-Datenmodell mit Bögen kommt mit der ersten Strategie, die Bögen braucht
(S3). S2 ist gebaut (Linien längs P-2026-10-01-06, Plan indexiert P-08/-10,
Rundum entgraten P-12; 0.36.0). Von S3 sind die Hüllfläche von oben, die Bahn
mit Bögen, „Planfräsen“ (P-2026-10-01-14), der Assistent „Bearbeitung
(Fräsen)“ (P-15; 0.37.0), das Prüffenster mit dem Quader (P-16; 0.38.0), die
Kontur (P-19; 0.40.0), der Nullpunkt (P-21; 0.41.0) und das Räumen mit dem
Wettbewerb gegen das Planfräsen (P-25; 0.44.0) gebaut.

**S3 im Einzelnen** (Plan 2026-10-01, Claude; die Reihenfolge nach Nutzen):

- **S3a Hüllfläche eben und Bahn mit Bögen** – `hoehenfeld.py`: die ebenen
  Flächen nach oben, die Oberseite, die Hüllfläche je Zeile gegen das Netz mit
  jeder Fräserform (dieselbe Rechnung wie rundum, `vierachs_huelle._form_treffen`,
  nur senkrecht; ohne OCL); `bahn.py`: Punkte mit Geraden und Bögen (G2/G3),
  Eilgang, Eintauchen, Vorschubanteil je Satz, Befehle und Zeit – die eine Stelle
  für alle 2,5D- und 3D-Strategien.
  Gebaut (P-2026-10-01-14).
- **S3b Planfräsen** – `planfraesen_bahn.py` und die Operation
  `planfraesen.PlanFraesen`: Zeilen hin und her in Lagen vom Rohteil bis auf die
  Fläche plus Aufmaß, Zeilen in der längeren Richtung, Überlauf 0,6 · Ø längs,
  seitlich 0,2 · Ø über den Rand, Zeilenabstand ae, Halbkreise zwischen den
  Zeilen, wo beide frei sind; die Zeilen halten vor Wänden und Absätzen
  (Hüllfläche gegen das Teil ohne die Fläche); keine Zeile ohne Rohteil
  (Grundsatz 5); Rampe ins Material, senkrecht in der Luft; beim Austritt aus
  dem Rohteil halber Vorschub (E6, erster Schritt). FreeCADs Tiefen und Höhen
  (StartDepth folgt dem Rohteil, SafeHeight, ClearanceHeight) wie bei seinen
  Operationen. Gleichlauf durchgehend (Grundsatz 4) kommt mit der Spirale von
  außen nach innen, sobald das Bahnmodell Konturen versetzen kann (S3e).
  Gebaut (P-2026-10-01-14).
- **S3c Assistent „Bearbeitung“ für den Quader** (E4) – Job mit Rohteil aus dem
  Modell (Aufmaß je Seite), die Oberseite vorgeschlagen, Fräser und Einsatz aus
  der Werkzeugverwaltung, „Planfräsen“ mit Grund (E5), Anlegen, Ändern per
  Doppelklick, Hilfe, Szenario.
  Gebaut (P-2026-10-01-15, 0.37.0): `gui_bearbeitung.py`, Szenario `szenario_bearbeitung`.
- **S3d Prüffenster 2,5D** – der Abtrag als Höhenfeld des Rohteils (Dexel längs
  Z), beim Abspielen und am Ende in Farben; Kollision wie gehabt.
  Gebaut (P-2026-10-01-16, 0.38.0): `restmaterial.Quader`, `QuaderAbtrag`,
  `hoehenfeld.hoehen`, die Anzeige in `gui_abfahren`; jede Operation des Jobs
  trägt ab, auch FreeCADs eigene. Die Simulation fand gleich einen Fehler des
  Planfräsens: vor einer Wand blieb zwischen den Zeilen und in den Ecken ein
  Rest (die Zeilen hin und her lassen an der Wand jeden zweiten Zwischenraum
  aus) – jetzt fährt der Fräser dort an der Wand entlang (Wandfahrt). Was
  bleibt: der Sicherheitsabstand (0,25 mm) vor jeder Wand, den die Kontur (S3e)
  wegnimmt – im Raster von 0,5 mm sieht die Simulation ihn nicht. Eine Wand
  **längs** der Zeilen (P-2026-10-02-18, 0.80.0): Die gleich verteilten Zeilen
  ragten dort in die Wand und fielen weg, die letzte freie ließ bis zu einem
  Zeilenabstand stehen (gemessen 0,47 bis 0,58 mm) – jetzt fährt eine Zeile im
  Abstand R + Zugabe an der Wand entlang: 0,025 mm (`test_planfraesen`). Zwei Flächen
  übereinander in derselben Bahn (P-2026-10-02-21, 0.83.0): Die obere griff über ihre offene
  Seite bis an den Rand des Rohteils aus, auch wo dahinter eine tiefere derselben Bahn liegt,
  deren Lage am Rohteil beginnt – am Zapfen 40 × 30 auf der Platte 100 × 80 fräste die
  Oberseite die ganze Platte 1 mm ab, der Boden darum danach noch einmal. Jetzt nicht
  (`planfraesen_bahn._abgedeckt`, die Zustellung dann wie vor einer Wand): am Zapfen 15,6 →
  13,5 min, am Absatz 5,1 → 4,3 min. **Nur im Gleichlauf** (P-2026-10-02-24, Manuel:
  „auswählbar, ob er abhebt und wieder von vorne anfängt“): ein Haken im Block Planfräsen
  (Eigenschaft `NurGleichlauf`). Aus: hin und her wie bisher. An: jede Zeile für sich
  (`vierachs_bahn._einzeln`) in der Richtung, die mit den der Reihe nach folgenden Zeilen
  das Material rechts hat (`_steigend`, `spindel.ist_gleichlauf`, M4 andersherum), danach
  abheben und im Eilgang zurück; neben der eben gefrästen Zeile senkrecht hinein (dort steht
  nur ihr Streifen ae – die Rampe von oben kostete am Block 60 × 40 jedes Mal 70 mm),
  beginnt eine Zeile an einer Wand, erst an ihr zur vorigen und zurück, damit die Ecke der
  Stirn nicht stehen bleibt. Block 60 × 40 mit Absatz: 2,25 statt 1,87 min. Am Block ohne
  Absatz ist Planfräsen so 6 % langsamer als Räumen – der Wettbewerb gibt den Haken dann an
  Räumen (`szenario_plan_gleichlauf`). Ebenso „Plan indexiert“ auf der Drehmaschine: jede
  Zeile von vorne zum Futter, die Zeilen quer in der Folge, die dafür Gleichlauf ist; Haken
  im 4-Achs-Assistenten. Ebenso „Rundum schruppen“ mit gewählten Flächen (P-2026-10-02-26):
  jede Zeile rund um die Stange für sich, der Winkel so, dass das Material bei der nächsten
  Zeile längs auf der Seite des Gleichlaufs liegt. „Linien längs“ (Schlichten) noch hin und her.
- **S3e Kontur** – außen und innen mit tangentialem Ein- und Ausfahren,
  Schruppen mit Aufmaß und Schlichten in einem Schritt; Konturen versetzen im
  Bahnmodell (dann auch die Spirale fürs Planfräsen).
  Gebaut (P-2026-10-01-19, 0.40.0): `kontur_bahn.py` – Wände sind senkrechte
  Flächen mit waagerechter Unterkante (eben, rund, Freiform), ihre Unterkanten
  verbinden sich zu geschlossenen oder offenen Konturen, die freie Seite sagt
  die Außennormale; der Versatz kommt von `Part.Wire.makeOffset2D` (Ecken
  außen als Bögen G2/G3, innen bleibt der Fräserradius); Schruppen bei Radius +
  Aufmaß + k · ae von außen zur Wand hin – so viele Bahnen, wie Rohteil neben
  der Wand steht (eine Tasche ganz) oder die Breite sagt –, in Lagen bis auf die
  Unterkante (plus „Tiefer“), dann Schlichten bei Radius in einem Zug
  (höchstens die Schneidenlänge je Zug); Gleichlauf (Grundsatz 4: Material
  rechts – um einen Zapfen im Uhrzeigersinn, in der Tasche gegen ihn);
  Ein- und Ausfahren als Gerade quer von der Wand weg und Viertelkreis (je
  Fräserradius), kürzer, wo es nicht passt, zuletzt senkrecht; Rampe im
  Material, senkrecht in der Luft; die Hüllfläche im Raster mit zwei Netzen
  (nahe der Wand ohne ihre Böden und Decken – der Fräser berührt ihre Kanten –,
  weiter weg nur ohne die Wände, damit die Oberseite hinter einer einzeln
  gewählten Wand die Bahn anhält); kein Rohteil – keine Bahn (Grundsatz 5),
  beim Austritt halber Vorschub. Operation `kontur.Kontur`, im Assistenten der
  Block „Kontur“ mit Haken (je Strategie ein Block, `_Strategie`/`_Block`);
  Prüfung `test_kontur`, Szenario `szenario_kontur`. Die Spirale fürs
  Planfräsen aus Versätzen steht noch aus.
- **S3f Räumen mit Versätzen** – nach Manuels Maßstab (Abschnitt 11,
  2026-10-01) vor dem Adaptiv: ein Rechenkern für offene Flächen und Taschen.
  Der Bereich (das Rohteil über einer ebenen Fläche oder eine Tasche) wird
  um Radius + k · ae nach innen versetzt (`makeOffset2D` wie bei der Kontur,
  Inseln wie der Zapfen bleiben stehen), eine Spirale von außen nach innen
  bei vollem ap (bis zur Schneidenlänge) und schmalem ae – im Gleichlauf, ohne
  Wenden, mit Bögen in den Ecken. Hinein: bei offenen Flächen von außen in der
  Luft; in Taschen über die Rampe mit dem Eintauchwinkel des Werkzeugs auf
  der längsten Geraden oder die Helix mit seiner Steigung (das Steilere
  gewinnt), nur einmal je Lage – nicht je Versatz wie heute bei der Kontur.
  Der Zapfen bekommt sein Aufmaß und danach die Kontur. Ecken mit zu viel
  Eingriff bekommen später Trochoiden (das Adaptiv, E3 (a)) – erst messen, ob
  es nötig ist. Mit S3f beginnt der Wettbewerb der Strategien (Grundsatz 0):
  Für die Platte rechnet der Assistent Planfräsen und Räumen, für die Tasche
  Kontur und Räumen – mit demselben Zeitmodell –, setzt den Haken bei der
  schnelleren und schreibt die andere Zeit daneben; die Prüfung rechnet an
  der Platte nach, dass Räumen dort gewinnt (≈ 35 min gegen 44).
  Gebaut (P-2026-10-01-25, 0.44.0) – anders als geplant nicht mit Versätzen
  aus `makeOffset2D`, sondern im Raster: `raeumen_bahn.py` legt ein Raster
  (0,5 mm, in der Vorschau 1 mm) über die Fläche, sperrt, wo die Hüllfläche
  des Teils (der Fräser um Aufmaß und Toleranz vergrößert) über der Lage
  liegt, weiß vom Rohteil, wo Material steht, und merkt sich, was schon
  geschnitten ist. Die Ringe sind die Höhenlinien des Abstandsfelds zum
  Gesperrten bei Radius + Aufmaß + k · ae (Marching Squares, verkettet,
  vereinfacht – Inseln wie der Zapfen und Absätze teilen sie von selbst), vom
  Rohteil her analytisch (Rechteck mit runden Ecken, der erste Ring R − ae
  außerhalb in der Luft). Drei Varianten, alle gerechnet, die schnellste zählt
  (P-2026-10-01-26, nach Manuels Bild: „der Weg muss im Viereck anfangen, aber
  immer runder werden, so dass er am Ende nur um den Zapfen fährt“): „rohteil“
  – die Ringe um das, was noch steht: die Höhenlinien des Wegs vom
  Rohteilrand bei m · ae, um Inseln und Wände herum gemessen (geodätisch, im
  Raster mit Zeilen-Durchläufen, P-2026-10-01-49): ohne Hindernis das Rechteck mit
  runden Ecken, hinter einer Insel legt sich der Ring um sie, überall höchstens ae;
  vor der Insel endet er, den letzten Ring an ihrer Wand fahren die Ringe um die
  Inseln mit dem Rest. (Bis P-48 waren es die Höhenlinien von
  F = min(Tiefe + R, D + ae): Wo die Insel den Ring bestimmte, biss das Rechteck in
  sie hinein – mit Material beidseits; der Prüfstand fand auf der Platte 120 mm in
  voller Breite, 20 tief.) –, „morph“ (P-2026-10-01-27) – ein harmonisches Feld u zwischen
  Rohteil und Insel (u = 1 außen am ersten Ring, u = 0 am Zapfen, dazwischen
  gemittelt wie eine gespannte Haut, im Raster gelöst): seine Höhenlinien
  fangen als Rechteck an und werden von Ring zu Ring runder bis zum Kreis um
  den Zapfen. Der Abstand der Ringe folgt dem Eingriff: Die Faltung des noch
  stehenden Rohteils mit der Stirn des Fräsers (FFT) sagt je Punkt, wie viel
  unter dem Fräser ungeschnitten ist; der nächste Ring ist die tiefste
  Höhenlinie, auf der nirgends mehr steht als beim geraden Schnitt mit ae
  (Bisektion über u) – in den Ecken des Rechtecks enger, am runden Zapfen
  weiter (≈ 1,8 mm bei gleicher Last). Der letzte Ring ist der genaue Kreis um
  den Zapfen (Versatz der Kontur, mit Bögen), alle Ringe eine Spirale: von Ring
  zu Ring gleitet die Bahn über 2 R hinüber, ohne Absetzen. Liegt die Insel
  nicht in der Mitte (der schmalste Spalt kleiner als 0,4 des breitesten) oder
  berührt sie den Rand, rechnet der Morph nicht (er würde zu eng, auf der
  Platte 66 min) – ebenso bei mehreren Inseln, und kommt er zwölfmal nacheinander nicht voran,
  endet er (an zwei Kuppeln rechnete er sonst fast endlos, P-2026-10-02-02); dann zählen die anderen Varianten – und „inseln“ (nur die
  Ringe um Wände und Inseln; in der Tasche von innen nach außen; Taschen
  rechnen nur diese Variante). Auf Manuels 50 × 50 mit Zapfen: morph 2,70 min
  (eine Einfahrt, keine Rampe, 7 Halte), rohteil 3,03, inseln 4,49 – der Morph
  gewinnt; am Absatz rohteil 2,66 (bis P-48 2,03 – der letzte Ring lief voll an der
  Wand); auf der Platte rohteil 33,9 (bis P-48 33,1, mit dem Biss in den Zapfen;
  morph gesperrt), inseln 40,5. Je Lauf der Eingang in dieser Reihenfolge: an den vorigen
  anhängen (die Spirale, bis 2 ae, der Weg frei), tangential aus dem Freien
  (das Einfahren der Kontur auf der freien Seite – links im Gleichlauf,
  rechts im Gegenlauf), quer aus dem Freien, das Anfangsstück nachholen, wenn
  dahinter die Insel liegt, zuletzt die Rampe: rundum auf einem ganzen Ring
  (die Tasche: einmal je Lage), sonst längs des Laufs. „Frei“ heißt: unter der
  Stirn höchstens so viel ungeschnittenes Rohteil wie im Streifen ae, den
  jeder Ring ohnehin nimmt. Gleichlauf oder Gegenlauf (das Feld links und
  rechts abgetastet), Bögen in den Ecken, beim Austritt halber Vorschub.
  Ein ganzer Ring, an dessen Anfang kein Eingang passt, fängt dort an, wo
  einer passt; der Eilgang hinab endet über dem Material, wo unter der Stirn
  noch ein Rest steht (beides vom Prüfstand gefunden, P-26). Rechenzeit etwa
  eine Sekunde je Fläche. Gemessen mit dem Standardfräser (`test_pruefstand`,
  Simulation im Quader: nirgends ins Teil, auf der Fläche nichts stehen
  geblieben): Manuels 50 × 50 mit Zapfen 2,69 min (Planfräsen 4,8), der Block
  mit Absatz 2,0 (Planfräsen 1,7 – dort gewinnt das Planfräsen, der Assistent
  zeigt es), die Tasche 40 × 30 0,75 (Kontur ohne Schlichten 3,0), die Platte
  33,1 (Planfräsen 39,3), ihre Tasche 1,2 – Abschnitt 11. Der Zapfen bekommt sein Aufmaß, die Kontur holt es: Räumt das
  Räumen den Boden einer Tasche, deren Wand die Kontur schlichtet, setzt der
  Assistent bei der Kontur „Material neben der Wand“ gleich dem Aufmaß des
  Räumens – sie fährt dann nur noch das Aufmaß (eine Bahn, die Lagen ab der
  Oberkante der Tasche, nicht ab dem Rohteil) und schreibt es dazu.
  Sind ebene Flächen und Taschenböden gewählt, rechnet der Assistent beide
  Folgen – Planfräsen der ebenen Flächen und Räumen nur der Böden gegen Räumen
  über alles – und hakt die schnellere an (auf der Platte: Räumen über alles,
  die Folge wäre langsamer); beide Zeilen sagen, um wie viel. Operation
  `raeumen.Raeumen` (Variante wählbar, „Gerechnet“ zeigt beide Zeiten); im
  Assistenten der Block „Räumen“ – für ebene Flächen vorgeschlagen, für
  gewählte Taschenwände anhakbar (die Kontur bleibt dort der Vorschlag) –
  und der Wettbewerb gegen das Planfräsen (Grundsatz 0). Noch nicht:
  Trochoiden in Ecken (E3), die Spannhöhe. Szenarien `szenario_raeumen`,
  `szenario_platte` (Oberseite und Taschenwand der Platte gewählt: Räumen
  über alles, die Kontur nur mit dem Aufmaß).
- **S3g Bohren, Gewinde** – FreeCADs Operationen aus dem Assistenten mit den
  Schnittwerten. Zuerst gebaut (P-2026-10-01-29, 0.46.0): **Bohrung fräsen** –
  zylindrische Bohrungen mit einem Schaftfräser, der kleiner ist als sie, ohne
  Bohrer. `bohrung_bahn.py` erkennt die Bohrungen (senkrechte Zylinderflächen,
  ganz herum, die Normale zur Achse; durchgehend, wenn unter dem Grund nichts
  ist) und fräst je Bohrung: in einer Helix hinab (G2/G3 mit Z, Radius
  höchstens 0,9 R, Steigung 2π · r · tan Eintauchwinkel), unten einmal herum;
  ist die Bohrung größer als zwei Fräser, in Lagen (ap) mit Ringen nach außen
  (ae, je ein Halbkreis hinüber); zuletzt die Wand bei Radius in einem Zug (je
  Zug höchstens die Schneidenlänge), mit Halbkreisen aus der Mitte hinein und
  heraus; der Vorschub gilt dabei an der Schneide, nicht in der Fräsermitte: Der Schlichtring und
  seine Halbkreise fahren mit r_bahn ÷ (r_bahn + R) davon, mindestens mit der Hälfte
  (Ø 16 in Ø 50: 0,68); Gleichlauf in der Bohrung gegen den Uhrzeigersinn (G3). Durchgehende
  0,5 mm tiefer; mehrere in der Reihenfolge des kürzesten Wegs. Operation
  `bohrung.BohrungFraesen` („Bohrung fräsen T1“), im Assistenten der Block
  „Bohrung fräsen“ und der zweite Wettbewerb: Bohrung fräsen gegen Kontur auf
  denselben Bohrungen – am Block mit Ø 20 durchgehend und Ø 34 × 10 1,33 min
  gegen 4,6 (die Kontur räumt jeden Versatz mit eigener Rampe); sind dazu
  andere Wände gewählt, fährt die Kontur nur diese. Räumt das Räumen den Boden
  der Bohrung schon (Oberseite und Taschenwand der Platte), tritt Bohrung
  fräsen nicht an – dort ist Räumen und die Kontur mit dem Aufmaß die Folge.
  Prüfung `test_bohrung`, Szenario `szenario_bohrung`, Prüfstand-Teil (e). Der
  Prüfstand fand am neuen Teil einen alten Fehler der Kontur: In einer kleinen
  runden Bohrung biegt das Einfahren zur Wand zurück, und der Eilgang hinab
  streifte den Ring, den die Bahn erst noch nimmt (23,8 mm³ im Eilgang) – jetzt
  zählt der gemessene Abstand der Einfahrstelle zur Wand, auf beiden Seiten
  der Stirn.
  Dann **Bohren** (P-2026-10-01-30, 0.47.0): FreeCADs Bohr-Operation
  (Path.Op.Drilling) aus dem Assistenten mit einem Bohrer aus der
  Werkzeugverwaltung – nur für durchgehende Bohrungen mit seinem Durchmesser
  (eine Sackbohrung mit ebenem Grund kann ein Bohrer nicht). `bohren.py` legt
  sie an (ohne FreeCADs Vorgaben, die bei mehreren Controllern nachfragen):
  die gewählten Bohrungen als Basis, „Drill Tip“ (die Spitze unter den Grund),
  R 3 mm über dem Rohteil, G98, Hübe ab 3 × D je 1 × D (G83), sonst G81 – die
  Tiefe im Material gezählt, ab der Oberkante des Rohteils, nicht ab R; die
  Zeit aus denselben Bewegungen (`planen`). Im Assistenten der Block „Bohren“
  (nur Bohrer zur Auswahl, `_Strategie.werkzeug_passt`; vorgewählt der mit dem
  Durchmesser der Bohrung) und der Wettbewerb in Gruppen (`_gruppen`): Bohren,
  Bohrung fräsen und Kontur auf denselben Bohrungen – die schnellste bekommt
  den Haken (zwei Bohrungen Ø 20: Bohren 0,77 min, Bohrung fräsen 1,09).
  Prüfung `test_bohren`, Szenario `szenario_bohren`.
  Dann **Gewinde bohren** (P-2026-10-01-31, 0.48.0): FreeCADs
  Gewinde-Operation (Path.Op.Tapping) aus dem Assistenten mit einem
  Gewindebohrer aus der Werkzeugverwaltung – in Bohrungen mit seinem Kernloch:
  metrisch der Bereich D1 der Tabelle 6H (M8 → Ø 6,647 bis 6,912, also auch der
  übliche Bohrer Ø 6,8), sonst Gewinde-Ø − Steigung, je ± 0,02 mm; für einen
  Gewindeformer (`Werkzeug.formt`: eingetragen, sonst nach Titel, Name,
  Bezeichnung oder Einsatzzweck) Gewinde-Ø − 0,5 bis 0,4 × Steigung. `gewinde.py`:
  `kernloch_passt` entscheidet das für Vorschau, Vorwahl und Katalog, `rang` die
  Folge, wenn mehrere passen (das metrische Regelgewinde zum Schneiden zuerst; ein
  Former hat diesen Vorrang nicht: Ø 13 ist M14 × 1, Ø 9,3 der Former M10 × 1,5), `passende`,
  `tiefe_fuer` (durchgehend um den Anschnitt 2 ×
  Steigung hinaus, in der Sackbohrung eine Steigung über dem Grund),
  `planen` (hinein und heraus mit Steigung · Drehzahl, für die Zeit),
  `lege_an` – **je Tiefe eine Operation** (`je_tiefe`): FreeCAD fährt alle
  Löcher einer Operation bis zu ihrer einen Endtiefe, ein durchgehendes
  Kernloch und eine Sackbohrung zusammen schnitten die Sackbohrung zu tief;
  dasselbe jetzt beim Bohren (je Tiefe des Grunds). Name „Gewinde M10x1.5 T3“
  nur in ASCII – er steht als Kommentar im Programm. Im Assistenten der Block
  „Gewinde bohren“ (nur Gewindebohrer mit Steigung, vorgewählt der mit dem
  Kernloch der Bohrung): Er tritt gegen keine Strategie an und wird nicht
  vorgeschlagen – den Haken setzt man selbst; das Kernloch macht der
  Wettbewerb Bohren / Bohrung fräsen / Kontur in derselben Bohrung. Dabei:
  Ein Block, der rot ist, verliert seinen Haken, wenn eine andere Strategie
  seiner Gruppe die Flächen kann (`_haken_setzen`) – sonst hielt er „Anlegen“
  auf; das Prüffenster rechnet einen Gewindebohrer mit seinem kleinsten Kernradius
  (er schneidet nur das Gewinde, nicht das Kernloch). Prüfung
  `test_gewinde`, Szenario `szenario_gewinde` (Bohren T2 G81, dann Gewinde
  T3 G84; im Prüffenster nirgends ins Teil).
  Dann **Entgraten** (4.1 Punkt 8; P-2026-10-01-32, 0.49.0): eine eigene
  Operation statt FreeCADs Deburr – mit Gleichlauf, tangentialem Ein- und
  Ausfahren und der Hüllfläche des Kegels gegen das Teil. `entgrat_bahn.py`:
  die Oberkanten mit Grat (`ketten`: waagerechte Oberkanten gewählter Wände,
  an denen oben eine ebene Fläche nach oben anschließt; eine gewählte ebene
  Fläche gibt die Wände, die an ihren Kanten hinab gehen – Außenkanten,
  Taschen- und Bohrungsränder, nicht der Fuß eines Zapfens), je Höhe zu
  Ketten verbunden wie bei der Kontur; die Fase wie Deburr (Tiefe an der Wand
  b / tan(α/2), die Spitze `tiefer` darunter, die Achse d/2 + tiefer ·
  tan(α/2) neben der Wand – so schneidet der Kegel genau die Fase); die Bahn
  als Versatz der Kette (kontur_bahn), senkrecht hinab in der Luft,
  tangential hinein und heraus, vor Absätzen angehalten – auch vor gewählten
  Wänden, die über die Kante hinausragen (`netze_je_kette`, 26.12.2026: Der
  Kegel fräste sonst am schmalen Absatz in die Stufe dahinter); nie unter die
  höchste Unterkante der Wände der Kette – eine Wand, niedriger als die Fase,
  kommt aus der Kette heraus (der Rest fährt als offener Zug), und die Zeile
  sagt es. Operation `entgraten.Entgraten` („Entgraten T3“),
  Einsatz „Fasen“; im Assistenten der Block „Entgraten“ (nur Fasenfräser,
  nie vorgeschlagen – welche Kante eine Fase bekommt, sagt die Zeichnung).
  Das Prüffenster lässt die Fase durch (`restmaterial.QuaderAbtrag.fasen`,
  wie bei „Rundum entgraten“: wo die Operation abträgt, darf es so tief ins
  Teil, wie die Spitze steht). Prüfung `test_entgraten` (Zapfen und Tasche:
  Ketten, Lage 0,5 neben der Wand, Gleichlauf, die Fase im Quader auf
  0,05 mm), Szenario `szenario_entgraten`.
  Dann **Zentrieren** und **Senken** (P-2026-10-01-34, 0.50.0): FreeCADs
  Bohr-Operation mit einem Kegel (`senken.py`, über `bohren.bohrzyklus`).
  Zentrieren mit dem NC-Anbohrer vor dem Bohren: oben ein Kreis von Ø Bohrung
  + 0,4 mm (eine kleine Fase, höchstens 0,9 × Ø des Anbohrers), unter einer
  Senkung, Fase, Verrundung (`_trichter`, auch aus zwei Halbschalen) oder Ansenkung
  ab dem Material, das dort laut Materialstand noch
  steht, höchstens ab deren Oberkante (ohne Stand: ab der Oberkante der
  Ansenkungen, die „Bohrung fräsen“ im selben Gang danach fräst); je Achse einmal;
  den Haken setzt man selbst. Zentrieren und Senken gehen nur, wo das Werkzeug auf
  jeder Höhe über der Kante neben das Teil passt (`groesster_radius`), sonst nennt
  der Satz den größten Ø. Senken mit dem
  Kegelsenker in die Senkungen des Modells (`senkungen`: Kegelflächen ganz
  herum, nach oben offen, Material außen, darunter eine Bohrung – in der
  Liste „Senkung Ø 12,4, 90°“): sein Winkel wie ihrer, sein Ø mindestens
  ihrer, so tief, dass sein Kegel oben ihren Ø hat (die Spitze zählt);
  vorgeschlagen, weil das Modell sie hat. Tiefe (D − d) / 2 / tan(α/2), je
  Tiefe eine Operation. Das Prüffenster rechnet Bohrer, Anbohrer und Senker
  mit ihrem Kegel statt als Zylinder (`restmaterial._kegel`) und lässt die
  Fase des Zentrierens durch (Eigenschaft „Fase“ an der Operation). Dabei:
  Die Namen der Operationen bleiben eindeutig, ohne dass FreeCAD sie umbenennt
  (`namen.eindeutig`: „Bohren T2 (2)“ statt „Bohren T001“), und die Zeit im
  Prüffenster für G93 (Rundum) hält nicht mehr vor jedem Satz an (die Spirale
  dauerte siebenmal so lang). Prüfung `test_senken`, Szenario
  `szenario_senken`.
  Dann **Gewinde fräsen** (P-2026-10-01-36, 0.52.0): eine eigene Operation
  statt FreeCADs ThreadMilling – das fährt den Vorschub des Controllers mit
  der Mitte des Fräsers (in M10 mit Ø 8 an der Schneide fast das Fünffache)
  und mit einem Fräser mit mehreren Zähnen trotzdem Gang für Gang.
  `gewinde_bahn.py`: welches Gewinde, aus Kernloch und Steigung des Fräsers
  über die Tabelle ISO 965 / 6H (`daten/gewinde_6H.csv`, dieselbe wie bei
  FreeCAD: das Kernloch muss in D1 liegen – Ø 8,5 mit 1,5 → M10 × 1,5, Ø 10,2
  mit 1,75 → M12 × 1,75); gefräst auf die Mitte der Toleranz von D2 (die
  Spitze des 60°-Zahns, vorn P/8 breit, bei D2/2 + (P/2 − P/8) / (2 tan 30°)),
  „Korrektur“ für die Lehre. Je Bohrung: Eilgang in die Mitte hinab, Halbkreis
  hinaus mit P/4 in z (so steil wie die Helix), Helix mit P je Umlauf in
  Vierteln (G2/G3 mit Z), Halbkreis zurück; Gleichlauf G3, ein
  Rechtsgewinde damit von unten nach oben (Gegenlauf G2 von oben, Links
  umgekehrt); der Vorschub der Mitte r / (r + R) vom Vorschub an der
  Schneide (`bahn.Punkt.anteil`), in den Halbkreisen mit deren Radius. Unten
  und oben so weit, dass die Lücke des Gangs ganz aus dem Teil reicht (aus
  der Zahnform: halbe Spitze und Zahnhöhe bis zum Hals, mal tan 30°; Ø 8 für
  M10 × 1,5: 1,3 mm unter die Unterseite), in der Sackbohrung 0,2 mm über
  dem Grund. Mehrere Zähne übereinander (Schneidenlänge / Steigung): so
  viele Gänge auf einmal, Umläufe nur bis der oberste Zahn oben ist (zwei
  M10 × 12: 2 statt 18 Umläufe). Fehler mit einem Satz: kein Kernloch für die
  Steigung (mit dem Kernloch, das es bräuchte – auch wenn der Nenn-Ø
  gezeichnet ist), Fräser zu groß, Hals zu dick, Reichweite zu kurz,
  Sackbohrung zu flach. Operation `gewindefraesen.GewindeFraesen`
  („Gewinde fräsen T7“, Steigung und Zähne an der Operation – CAM kennt beim
  Gewindefräser keine Steigung), Einsatz „Gewindefräsen“. Im Assistenten der
  Block „Gewinde fräsen“ (nur Gewindefräser mit Steigung, vorgewählt einer,
  der in alle gewählten Bohrungen passt; nicht vorgeschlagen) – er und
  „Gewinde bohren“ schließen sich aus. Das Prüffenster lässt das Gewinde
  durch (`QuaderAbtrag.ringe`: um jede Bohrung bis zur Spitze des Zahns,
  daneben nicht), die Kollision auch (`INS_TEIL_ERLAUBT`). Dabei: Der Satz
  „nur das Aufmaß an den Wänden …“ der Kontur hing seit 0.51.0 auch am
  Restmaterial – jetzt nur an der Kontur. Prüfung `test_gewindefraesen`,
  Szenario `szenario_gewindefraesen`.
  Dann **Sackbohrungen mit Bohrspitze** (P-2026-10-01-37, 0.53.0): Die
  Erkennung hielt jede Bohrung für durchgehend, unter deren Achse Luft ist –
  auch die Senkung für eine Zylinderkopfschraube (darunter das
  Durchgangsloch) und jede Sackbohrung aus FreeCADs „Bohrung“ (darunter die
  Luft der 118°-Spitze). „Bohrung fräsen“ fuhr dort 0,5 mm unter den Grund,
  „Gewinde fräsen“ eine Steigung – in den Boden der Senkung, in den Kegel der
  Spitze. Jetzt prüft `bohrung_bahn._boden_unter` rundum knapp innerhalb der
  Wand, und `Bohrung.spitze` hat den Winkel eines Kegels darunter. „Bohren“
  bohrt auch Sackbohrungen, deren Spitze der Winkel des Bohrers ist (±1°) –
  ExtraOffset „Drill Tip“ setzt den vollen Durchmesser auf den Grund der Wand,
  die Spitze steht genau dort, wo das Modell sie hat; ein Bohrer mit anderem
  Winkel bekommt einen Satz. In der Liste „Bohrung Ø 8,5, Grund 5, Spitze
  118°“. Prüfung `test_bohren`, `test_bohrung` (Senkung und Spitze), Szenario
  `szenario_sackgewinde` (eine PartDesign-Bohrung M10, 15 tief: Bohren T2 bis
  zur Spitze, Gewinde fräsen T7 0,2 über dem Grund der Wand, im Prüffenster
  nirgends ins Teil).
  Dann **gezeichnete Fasen** (P-2026-10-01-38, 0.54.0): Hat das Modell die
  Fase schon (FreeCADs „Fase“: eine schräge Fläche, eben oder Kegel, unten an
  Wänden, oben an einer ebenen Fläche nach oben), fräst „Entgraten“ genau sie –
  bisher ließen alle Strategien sie stehen. `entgrat_bahn._fase` erkennt sie
  (Winkel zur Senkrechten aus der Normalen, asin n_z), `fasen()` macht aus
  ihren Unterkanten Ketten, auf die Höhe der Oberseite gehoben (dort läge die
  Kante ohne Fase), mit Breite und Winkel aus dem Modell (`Kette.breite`,
  `Kette.winkel`); eine gewählte ebene Fläche nach oben bringt die Fasen an
  ihren Kanten mit. Der Kegel muss ihren Winkel haben (±1°, sonst ein Satz) –
  dann liegt er genau auf ihr. Die Hüllfläche blendet die Fasen und die
  Flächen an ihrer Oberkante aus. Im Assistenten ist Entgraten bei einer
  gezeichneten Fase vorgeschlagen (außer einer Senkung über einer Bohrung –
  die senkt „Senken“). Prüfung `test_fase` (eckiger und runder Zapfen, im
  Quader der Kegel auf 0,06 mm auf der Fase), Szenario `szenario_fase`.
  Dann **Verrunden** (P-2026-10-01-39, 0.55.0): Entgraten nimmt auch den
  Radienfräser (Einsatz „Verrunden“, `entgraten.schneide_des_werkzeugs`: nur mit
  ganzem Viertelkreis – Führung = Ø − 2 R, sonst bliebe oben eine Stufe). Die
  Spitze steht genau einen Radius unter der Kante, die Achse die halbe Führung
  neben der Wand: Die Hohlkehle (Mittelpunkt auf der Höhe der Spitze) liegt dann
  auf dem Viertelkreis. Gezeichnete Rundungen (`_rundung_radius`: Zylinder mit
  waagerechter Achse an geraden Kanten, Torus mit senkrechter an runden; von der
  Wand bis oben genau ein Radius) erkennt `_fase` wie Fasen (`Fase.radius`,
  `Kette.radius`); der Radius des Fräsers muss ihrer sein (±0,02 mm), ein
  Fasenfräser an einer Rundung oder ein Radienfräser an einer Fase bekommt einen
  Satz. Der Assistent wählt den passenden Fräser vor (`_entgratfraeser_waehlen`),
  die Zeile sagt „die Rundung wie gezeichnet: R 2“. Dabei: „entgraten“ steht
  jetzt bei den Operationen, die ins fertige Teil schneiden dürfen
  (`kollision.INS_TEIL_ERLAUBT`) – eine Fase an einer scharfen Kante hätte die
  Kollisionsprüfung als „ins fertige Teil“ gemeldet. Prüfung `test_rundung`
  (Rundung R 2 am eckigen und runden Zapfen, im Quader auf 0,08 mm; die scharfe
  Kante mit R 2 gerundet), Szenario `szenario_rundung`.
  Dann **Nut** (P-2026-10-01-40, 0.56.0; 4.1 Punkt 6): Langlöcher – zwei
  parallele Wände, an den Enden Halbkreise – erkennt `nut_bahn.nuten` an einer
  Wand (die ganze Runde, `_waende_der_nut`) oder am Grund (die Wände an seinem
  Rand); ohne Material knapp innerhalb der Wände unter dem Grund geht sie durch.
  Die Bahn fährt nie mit ganzer Schneide in voller Breite. **Trochoide**, wenn
  die Kreise (r − R − Aufmaß) mindestens ¼ R haben: je Lage (ap) eine Helix am
  Ende hinab, dann Kreise, die je Umlauf um ae vorrücken, von Kreis zu Kreis
  **hinten** weiter – dort ist alles frei, der Eingriff wächst auf jedem Kreis
  bis ae und fällt wieder –, die nächste Lage zurück; über 0,9 R bliebe in der
  Mitte der Kreise ein Kern (zu breit: „Räumen“). Sonst **Vollnut** mit einer
  Zickzack-Rampe längs der Mittellinie: je Fahrt höchstens ap/2 und D/4 tiefer
  (hin und zurück schneidet die Rampe die Stufe zweimal – nie mehr als ap und
  D/2 in voller Breite), der Vorschub mit dem Anteil 2·√(k(1−k)), k = ae/D: der
  Span so dick wie beim Einsatz mit kleinem ae. Zuletzt die Wand rundum, mit
  Halbkreisen aus der Mitte eines Endes hinein und heraus, im Gleichlauf (G3).
  Im Assistenten der Block „Nut“ („Nut 20 × 50, Grund 10“ in der Liste): auf dem
  Grund gegen Räumen und Planfräsen, an den Wänden gegen die Kontur – eine Wand
  meint für beide die ganze Nut (`ganze_nuten`); vorgewählt ein Fräser, der
  passt (der größte für Kreise), mit „Vollnut“ zuerst, wenn er die Nut in voller
  Breite fräst. Gemessen mit dem Standardfräser an einer Nut 20 × 50, 10 tief:
  Räumen 0,3 min, Nut 0,9, Kontur über alle Wände 1,2 – am Grund gewinnt Räumen
  (seine Ringe fahren jede Stelle einmal, die Kreise der Trochoide etwa π-mal;
  das Zeitmodell gibt beiden denselben Vorschub), an der Wand die Nut (Kontur
  27 % langsamer). Die Nut lohnt, wo Räumen nicht hinkommt: ohne Grund und in
  Nuten kaum breiter als der Fräser (eine Nut 14 breit, Ø 12: Räumen „passt
  nicht hinein“). Damit die Nut in zwei Gruppen antreten kann, entscheidet der
  Wettbewerb einer Gruppe mit nur einem Teilnehmer nichts mehr (außer gegen rote
  Blöcke). **Dabei gefunden** und behoben (P-2026-10-01-44, 0.59.1): Räumen
  ließ an Taschenwänden 0,75 mm statt des Aufmaßes 0,3 stehen – der letzte Ring
  kam aus dem Raster, eine Zelle neben dem Gesperrten; um Inseln galt schon der
  genaue Versatz (`inselringe`). Jetzt auch an der Wand einer Tasche, nach dem Ring
  aus dem Raster (direkt statt seiner wäre der Schritt größer als ae – je Lage eine
  Rampe mehr). Die Tasche des Prüfstands braucht 0,88 statt 0,78 min – die alte
  Bestmarke lag mit dem Wirkungsgrad 1,08 über der Untergrenze, also mit
  Material, das stehen blieb; die Platte 34,49 statt 34,38 min. Prüfung
  `test_nut` (Sacknut 20 breit mit Kreisen, Durchgangsnut 14 breit mit Rampe; im
  Quader leer bis zum Grund, daneben nichts angeschnitten), Szenario
  `szenario_nut`.
  Dann **Reiben** (P-2026-10-01-41, 0.57.0; 4.1 Punkt 7): FreeCADs Bohren mit
  G85 (`feedRetractEnabled`, heraus im Vorschub) und der Reibahle im Ø der
  Bohrung (`reiben.py`): durchgehend 1 mm unter den Grund (`ANSCHNITT`),
  Sackbohrungen mit Bohrspitze bis zum Grund der Wand, je Tiefe eine Operation;
  eine Sackbohrung mit ebenem Grund nicht (kein Bohrer bohrt sie vor). Den Haken
  setzt man selbst. Dann bohrt „Bohren“ kleiner vor (`bohren.REIBZUGABE`
  0,15–0,5 mm auf den Ø, `kann(…, reiben=True)`, vorgewählt der größte; die Zeile
  sagt es), „Bohrung fräsen“ und die Kontur treten in geriebenen Bohrungen nicht
  an (sie fräsen auf Maß) und sagen warum; die Kontur lässt sie aus, wenn sie
  weitere Wände hat. Die Operation kommt nach Bohren und Senken. Prüfung
  `test_reiben` (durchgehend und mit Spitze, Vorbohren Ø 9,8 ja, Ø 10 und 9,4
  nicht, G85, Endtiefen), Szenario `szenario_reiben`.
- **S3h Nullpunkt und Spannung** (Manuel, 2026-10-01): Der Nullpunkt des Jobs
  frei setzbar – aus einem Punkteraster des Rohteils (beim Quader 22 Punkte:
  die 8 Ecken, die 12 Kantenmitten, die Mitte oben und unten) und um x, y, z
  mm verschoben; das Teil mit dem Rohteil rückt so, dass der Punkt im
  Ursprung liegt (die Achsen im 3D zeigen ihn). Dazu „von unten gespannt“ in
  der Rohteil-Definition: so viel steckt im Schraubstock – die Prüfung zeigt
  es und meldet jede Bahn darunter.
  Der Nullpunkt ist gebaut (P-2026-10-01-21, 0.41.0): Block „Nullpunkt“ im
  Assistenten mit der Liste der 22 Punkte und drei Versatzfeldern; Teil und
  Rohteil rücken sofort (das Rohteil aus dem Modell merkt sich seine Lage nur
  beim Anlegen – es wird mitgeschoben). **„Von unten gespannt“ gebaut (P-2026-10-04-10):**
  Feld in Schritt 1 unter dem Rohteil, am Grundjob `CamAddonGespannt` (im Eigenschaften-Editor
  änderbar); `spannung.pruefen` meldet je Operation die tiefste Stelle, an der die Spitze unter
  das Rohteil fährt oder unter der Spannhöhe mit dem Fräser über den Umriss des Rohteils
  (Hüllquader) hinausragt – eine Tasche im Teil bleibt still; Ebenen (3+2) im Grundjob
  gerechnet. **Der geneigte Fräser (2026-12-26):** Dort zählt die Schneide, nicht die Mitte der
  Spitze – Schaftfräser R · sin(Neigung) tiefer (bei 90° mit Ø 16 also 8 mm), Kugel R · (1 − cos),
  Eckradius dazwischen (`_unter_der_spitze`, das Profil aus `fraeserform`); seitlich zählt der volle
  Radius, und steckt die Spitze im Teil, der Schaft dort, wo er den Umriss verlässt (`_neben`). Reicht
  die Schneide unter die Unterkante, nennt das Einrichtblatt „bis an die Unterkante“. Der Halter
  zählt noch nicht. „Auf der Maschine prüfen“: Urteil „Spannung“ (grün/rot), die Sätze unter den
  Hinweisen. **Der Schraubstock als Körper (P-2026-10-04-11):** `spannung.schraubstock` – zwei
  Backen vorn und hinten (Y) am Rohteil, 20 mm dick, so lang wie es und so hoch wie gespannt; im
  Bild des Prüffensters und in der Kollision auf der Werkstückseite („der Schraubstock“: jedes
  Werkzeugteil, auch die Schneide im Vorschub).

## 11. Maßstab: Manuels Platte (2026-10-01)

Manuels Aufgabe für die Strategien: Platte 200 × 200 (Nullpunkt in der Mitte
der Oberseite), Zapfen Ø 20, 20 hoch bei (50, 50), Tasche Ø 45, 20 tief bei
(−50, −50); Rohteil 50 hoch (oben am Zapfen), 5 mm von unten gespannt.
Werkzeug Ø 12 VHM: ae 1,5 mm (gelesen als mm – 1,5 % von D wären 0,18 mm),
ap 25, fz 0,1, vc 85 m/min, 4 Schneiden angenommen → n 2255, vf 902 mm/min;
Helix 0,7 mm je Umdrehung, Rampe 3°. Gesucht: die kürzeste Zeit. Die Datei:
`beispiele/platte_zapfen_tasche.FCStd`. (Manuel schrieb „Klotz 100 × 100 × 50“
– mit den Lagen bei ±50 geht nur 200 × 200; so ist es gerechnet.)

Weg müssen 825 cm³: 794 über der Platte, 32 in der Tasche. Mit ae 1,5 und
ap 20 (die ganze Tiefe) ist das Zeitspanvolumen 27 cm³/min – die Untergrenze
für jede Strategie, die den Fräser dauernd im Eingriff hält:
**31 min** reine Spanzeit (29 Platte, 1,2 Tasche, 0,3 Schlichten).

| Strategie | Platte | Tasche | Zapfen | Summe |
| --- | --- | --- | --- | --- |
| heute: Planfräsen ap 2, ae 7,8 (0,65 D), Tasche über die Kontur in Lagen, Kontur Zapfen | 74,0 min (10 Lagen, 310 Zeilen, 62 m) | 4,6 min | 0,9 min | **80 min** |
| heute mit ganzer Schneide: Planfräsen ap 20, ae 1,5; Tasche über die Kontur ap 20 (ganz räumen) | 39,3 min (1 Lage, 151 Zeilen, 33 m; seit P-49 41,9 – die erste Zeile griff 9,6 mm breit, 20 tief) | 3,9 min (12 Versätze, je mit Rampe) | 0,9 min | **44 min** |
| S3f Räumen (gebaut, 0.45.0): Ringe ap 20, ae 1,5, hinein von außen in der Luft, zuletzt um den Zapfen; Tasche Rampe 3° einmal rundum, dann Ringe nach außen; Kontur nur mit dem Aufmaß | 33,9 min (1 Lage, gemessen; geschätzt waren ≈ 33; bis P-48 33,1 – das Rechteck biss in den Zapfen, 120 mm in voller Breite) | 1,2 min (gemessen; geschätzt ≈ 1,3) | 0,3 min | **35,6 min** (gemessen, `test_pruefstand`; 34,8 bis P-48, 34,7 bis 0.59.0, als das Räumen in der Tasche 0,45 mm mehr stehen ließ) |
| Untergrenze (Fräser nie aus dem Eingriff) | 29 min | 1,2 min | 0,3 min | **31 min** |

Gemessen mit `scripts`-freiem Rechenlauf (Sonde, 1.1.3): Planfräsen und
Kontur wie gebaut (0.40.1), die Zeit mit `bahn.zeit` (P-2026-10-01-22): vf
902, dazu die **festen Vorgaben** Eilgang 10 m/min und Beschleunigung 1 m/s²
(Manuel, 2026-10-01: „Eilgang und Beschleunigung dauerhaft festsetzen“),
anhalten an jeder Ecke, durch Bögen hindurch. Mit denselben Werten wird
jede Strategie gemessen – sie stehen in `export.VORGABE_…` und gelten im
Prüffenster, wo die Maschine nichts sagt. Die reine Vorschubzeit (ohne
Eilgang und Beschleunigung) liegt 1–2 % darunter (73,5 / 39,1 / 3,6 min):
bei ae 1,5 wiegen die 150 Wenden je Lage wenig, bei ae 7,8 in zehn Lagen
die 300 mehr. Was die Tabelle lehrt: Die ganze Schneide (ap 20 statt 2)
halbiert die Zeit schon mit den heutigen Zeilen; der Rest zur Untergrenze
sind Wenden, Überlauf (0,6 D je Zeilenende: 2,2 m) und – in der Tasche – die
Rampe je Versatz (die Kontur fährt jeden Versatz als eigene Bahn). Beides
nimmt S3f: eine Spirale, einmal hinein. Die Helix mit 0,7 mm je Umdrehung
ist auf Ø 6 nur 2,1° steil und auf Ø 33 0,4° – die Rampe mit 3° ist bei
diesem Werkzeug immer schneller (0,4 min statt 0,6 bis 3,3).

Dabei gefunden (0.40.1): FreeCADs Starttiefe „OpStartDepth“ liegt 1 mm über
dem Modell, nicht auf dem Rohteil – endet das Rohteil oben am Zapfen, wurde
aus einer Lage von 20 zwei von 10,5; die Lagen beginnen jetzt am Rohteil
(`OpStockZMax`), und 0,05 mm Spiel (`hoehenfeld.LAGEN_SPIEL`) geben keine
Lage mehr.

**Der Maßstab (Manuel, 2026-10-01: „generell sollte dann jede Strategie und
Szenario mit diesem Fräser und den Werten gerechnet und geprüft werden, wenn
es um Werkzeugwege geht“):** Der Fräser oben ist `werkzeuge.standardwerkzeug()`
– die eine Definition (Ø 12, 4 Schneiden angenommen, Schneidenlänge 26, Rampe
3°; Schruppen mit ae 1,5 / ap 25 / fz 0,1 / vc 85, Planen seit P-2026-10-02-54 mit
ae 8,4 / ap 1,2 / fz 0,07 / vc 85 – das Planfräsen nimmt den, der für seine Flächen schneller
ist –, Schlichten mit ae 0,3, dem Aufmaß der Kontur). Mit ihm rechnen alle
Prüfungen und Szenarien der 2,5D-Strategien (`test_planfraesen`,
`test_kontur`, `test_raeumen`, `test_quader`, `szenario_bearbeitung`,
`szenario_kontur`, `szenario_raeumen`), mit
ihm und den festen Vorgaben für die Zeit (Eilgang 10 m/min, 1 m/s²) bekommt
jede neue Strategie ihre Zeile in der Tabelle oben (P-2026-10-01-23;
Arbeitsregeln, Abschnitt 5). Das Ziel dahinter ist nicht der Fräser, sondern
Grundsatz 0 (Abschnitt 5): Für das gewählte Werkzeug den schnellsten Weg
rechnen, zwischen den Strategien die schnellste nehmen – die Tabelle oben
ist dieser Wettbewerb, von Hand; der Assistent führt ihn selbst, sobald zwei
Strategien dieselbe Aufgabe lösen (S3f). Beim Umstellen gefunden: In der Tasche schwenkt
das tangentiale Einfahren der innersten Schruppbahn zur Mitte – mit Ø 12
reichte es 1,8 mm in die gegenüberliegende Wand (mit Ø 10 passte es gerade
noch), weil die Hüllfläche die eigenen Wände der Kontur nahe der Bahn
ausblendet; jetzt hält das Ein- und Ausfahren zu jeder Wand der Konturen den
Abstand der Bahn (Radius + Aufmaß), sonst wird es kürzer. Die 4-Achs-Prüfungen
(runde Stange, Manuels Testteil) behalten ihre Werkzeuge: Dort wählt das Teil
den Fräser (Kugel Ø 6 fürs Schlichten, Ø 6 für Plan indexiert) – ob auch sie
auf den Ø 12 sollen, entscheidet Manuel.

**Die Zielzeit (Manuel, 2026-10-02: „Das man erstmal ein Ziel rechnet von der Zeit her …
macht der 12er Fräser überhaupt Sinn für so einen Test oder sollten wir doch noch andere
Fräser definieren … dem Benutzer im Zweifelsfall von seiner Werkzeugkiste den besten Fräser
vorschlagen“; P-2026-10-02-29):** `zielzeit.py` rechnet vor jeder Bahn, wie viel weg muss
(von oben, je Zelle das Material über dem Teil, neben dem Teil bis zu seinem Boden) und wie
lange ein Fräser mit seinen Werten dafür mindestens braucht: je Zelle ceil(T ÷ ap) Lagen,
jede überstreicht die Zelle mit der Breite ae – Zielzeit = Σ Zelle · Lagen ÷ (ae · vf). Das
ap zählt also nur so weit, wie die Stelle es hergibt (Manuels zwei Beispiele, beide in
`test_zielzeit`: 1000 × 1000, 5 mm ab – 739 min mit dem Ø 12, ein Fünftel seines
Zeitspanvolumens; 100 × 100, 25 mm ab – 7,4 min, voll genutzt). Was der Fräser nicht
erreicht (die Schließung des Bodens mit seiner Scheibe: Ecken und Nuten enger als er), ist
sein Rest; `vergleiche()` stellt die Fräser einer Werkzeugkiste nebeneinander, je mit dem
Einsatz, der hier am schnellsten ist (`bestes_angebot`, P-2026-10-02-54: eine dünne Schicht
der Ø 12 mit „Planen“, tiefes Material mit „Schruppen“), und mit dem schnellsten kleineren
für den Rest. Die Werkzeugkiste der Tests ist `werkzeuge.testkiste()`:
T1 Ø 12 (der Standardfräser), T2 Planfräser Ø 50 (z 5, ae 35, ap 2, vc 200, fz 0,15 →
vf 955), T3 Ø 6 (ae 0,6, ap 12, vf 902), T4 Ø 20 (ae 2, ap 30, vf 649) – angenommene Werte.
Der Assistent zeigt die Zielzeit grau über den Strategien, und den schnelleren Fräser aus
der Werkzeugverwaltung, wenn einer um mehr als ein Fünftel schneller wäre. Darunter
„Schnellere Fräser übernehmen“ (P-2026-10-02-51, 0.107.0; Manuel: „Ja, aber man muss nicht –
wenn man es mit einem Fräser fräsen will, ist das so“): Ein Klick setzt einen Planfräser ins
Planfräsen und den für den Rest ins Räumen, einen Schaftfräser ins Räumen und den für den Rest
ins Restmaterial; danach rechnet die Ziel-Zeile mit dem Fräser der angehakten Strategie und
bietet nichts mehr an, was schon angehakt ist. Auf Manuels Platte: Planfräsen mit dem Ø 50
29 min statt Räumen mit dem Ø 12 34 min – das Ziel des Ø 50 ist 14 min (2,17 × Ziel), hier
lohnt die Arbeit an der Bahn.

Die Maßstabsteile des Prüfstands mit dem Ø 12 (`test_zielzeit`; „Ziel“ ohne den Millimeter
über der Oberseite, wo die Strategien danach laufen):

| Teil | weg | Ziel Ø 12 | ap im Mittel | schnellste Bahn | × Ziel | Werkzeugkiste |
| --- | --- | --- | --- | --- | --- | --- |
| 50 × 50 mit Zapfen | 26,2 cm³ | 1,94 min | 10,0 mm | Räumen 2,69 | 1,39 | Plan 50: 0,39 min |
| Block mit Absatz | 13,6 cm³ | 1,63 min (mit 1 mm oben 1,92) | 5,2 mm | Planfräsen 2,08 | 1,28 | Plan 50: 0,21 min |
| Tasche 40 × 30 | 23,8 cm³ | 0,86 min (mit 1 mm oben 4,67) | 3,8 mm | Räumen 0,88 | 1,02 | Plan 50 + Ø 12: 1,05 min |
| Zwei Bohrungen | 15,4 cm³ | 0,67 min (mit 1 mm oben 4,67) | 2,4 mm | Bohrung fräsen 1,33 | 1,99 | Plan 50 + Ø 12: 0,86 min |
| Manuels Platte | 825,2 cm³ | 30,50 min | 20,0 mm | Räumen 33,86 | 1,11 | Plan 50 + Ø 12: 13,0 min |

Was daraus folgt: Wo tief weg muss (die Platte, die Tasche), nutzt der Ø 12 sein ap fast
ganz, und das Räumen liegt nah am Ziel (1,02–1,11). Wo wenig weg muss, ist er der falsche
Fräser: Den Millimeter über der Oberseite (100 × 60) braucht er mit ae 1,5 allein 3,8 min,
der Planfräser 0,18. Das Planfräsen am Zapfen (2,94 × Ziel) und die Kontur (2,84) lassen
am meisten liegen – dort lohnt die nächste Arbeit an der Bahn.

Der Versuch mit der echten Bahn (Planfräsen mit dem Ø 50, ae 35, ap 2 auf Manuels Platte)
fand einen Fehler: Am Ende der Zeile vor dem Zapfen fuhr die Wandfahrt gerade zur vorigen
Zeile zurück, quer durch den Zapfen – geprüft waren nur die Zeilen, nicht der Weg dazwischen
(mit ae 1,5 bleiben dort höchstens 0,05 mm unentdeckt, mit ae 30 und R 25 4,5 mm). Seit
P-2026-10-02-30 prüft das Planfräsen auch zwischen weit auseinanderliegenden Zeilen. Danach:
26,9 min (Ziel 11,9; die Zeilen laufen je 0,6 D über den Rand, zehn Lagen ap 2), dazu bleibt
zwischen den Zeilen um den Zapfen Material für die Kontur. Mit dem Ø 12 räumt das Räumen die
Platte in 33,9 min – der Planfräser lohnt sich hier weniger, als die Zielzeit verspricht.
Plan indexiert hatte dieselben Schritte zwischen den Zeilen: Ein Stift Ø 1,2 zwischen zwei
Zeilen (Ø 6, ae 4) wurde um 0,1 mm gestreift – seit P-2026-10-02-31 prüft auch Plan indexiert
dazwischen (`vierachs_bahn._zwischen`, `_geteilt`, gemeinsam mit dem Planfräsen).

**Nächster Schritt: Planfräsen Zelle für Zelle (Versuch, noch nicht eingebaut).** Am Zapfen
braucht das Planfräsen 2,9 × das Ziel: `vierachs_bahn._fahrten` wechselt hinter einer Insel
nach jeder Zeile die Seite – jede Zeile wird eine neue Fahrt mit Rampe (3° auf 10 mm: 190 mm
lang; 54 Rampen, 187 Halte). Versuch: die Zeilen in Zellen zerlegen (Stücke, die von Zeile zu
Zeile eins zu eins überlappen; bei Teilung oder Vereinigung an der Insel endet die Zelle) und
jede Zelle für sich hin und her fahren, eine neue Zelle vom Ende in der Luft aus:

| Teil | heute | Zellen |
| --- | --- | --- |
| 50 × 50 mit Zapfen | 5,70 min, 54 Rampen | 3,79 min, 9 Rampen |
| Manuels Platte | 41,88 min, 60 Rampen | 35,22 min, keine |
| Platte oben + Tasche | 47,90 min | 41,11 min |

Dabei aber „voll 4 mm“ (vorher 0) und Eingriff bis 6,3 ae (vorher 4,0): Hinter der Insel reicht
jede Zeile ein Stück weiter zu ihr als die vorige – dieses Stück schneidet die Zelle jetzt
waagrecht in voller Tiefe, vorher lag es in einer Rampe. Darum noch nicht eingebaut; fertig wird
es mit einem Konturgang um die Insel vor den Zellen (dann bleibt neben ihr kein Halbmond), oder
die Zellen hinter der Insel laufen auf sie zu statt von ihr weg.

**Gebaut (P-2026-10-03-29; Manuel: „ja, mach das alles mal“)** – ohne Konturgang, mit zwei
Regeln (`planfraesen_bahn._zellenfahrten`):

- *Die Zeilenenden rücken nicht vor* (`_monoton`): Eine Zelle wird dort geteilt, wo ein Ende der
  Zeile – an einer Insel oder Wand – über das der vorigen hinaus vorrücken würde, und in der
  Richtung gefahren, in der es zurückweicht. Neben dem Zapfen: unten bis zum breitesten Punkt
  aufwärts, oben von der Zeile über ihm abwärts – beide auf ihn zu.
- *Eine Zelle beginnt neben Gefrästem* (`_bereit`): Ihre erste Zeile braucht vor sich schon
  Gefrästes oder kein Material. Ohne diese Regel begann die obere Hälfte neben dem Zapfen der
  Platte, bevor die Zeilen darüber gefräst waren – 253 mm in voller Breite. Die Zelle über der
  Insel läuft darum von oben herab, dann die oberen Hälften zu ihr hin.
- Die nächste Zelle: lieber eine, die in der Luft beginnt, sonst die nächstgelegene. Eine Zelle,
  die zur ersten Zeile hin läuft, rechnet auf dem quer gespiegelten Raster
  (`_Raster.gespiegelt`; die Wandfahrten vergleichen in Zählrichtung der Zeilen, `_Raster.vor`).

Prüfstand (Standardfräser, ae 1,5, ap 25):

| Teil | vorher | jetzt |
| --- | --- | --- |
| 50 × 50 mit Zapfen | 5,70 min, 54 Rampen, Eingriff bis 4,0 ae, über 1,25 ae 28 mm am Stück | 4,05 min, 13 Rampen, bis 3,2 ae, 2 mm |
| Manuels Platte | 41,88 min, 60 Rampen, bis 6,0 ae | 35,20 min, keine Rampe, bis 5,8 ae |
| Platte oben + Tasche | 47,77 min | 41,81 min |

Nirgends in voller Breite, nirgends ins Teil, nichts stehen geblieben. Am Zapfen 2,05 × Ziel
(vorher 2,9); an der Platte liegt das Räumen (33,9 min) weiter vorn.



## 12. Manuels Punkte vom 2026-10-02 (früh)

Nach den Bildern der Nacht; jeder Punkt mit dem, was heute ist, was sein soll und woran man
erkennt, dass es fertig ist. Reihenfolge in `STATUS_SNAPSHOT.md`.

### 12.1 ae ist ein Richtwert

Manuel: „Ae 1.5 bedeutet, dass versucht wird, dass immer etwa 1,5 mm vom Material weggenommen
werden … ob das nun 1,5, 1,3 oder 1,7 sind, spielt keine Rolle … von dem Maß können kurzzeitig
auch mal 70 % mehr genommen werden, wenn fürs Einfahren nötig ist … oder eben beim Einfahren
auch sehr wenig … wenn's dadurch dann eine bessere Zeit ergibt und man sich Wege sparen kann“;
dazu: „Die Bahnen schauen auf den Bildern immer sehr eng.“

- **Bis P-2026-10-02-55:** Die Bögen der offenen Nut rücken nur so weit vor, dass der Fräser die Delle nicht
  weiter umschlingt als eine gerade Wand mit ae – in der 16er Nut mit dem Ø 12 0,4 mm statt
  1,5. Der Prüfstand lässt nirgends mehr Querschnitt zu als ae · ap.
- **Warum es eng aussieht:** In der 16er Nut überstreicht jeder Bogen mit der Schneide die
  ganze Breite, 15,4 mm, während die Mitte des Fräsers nur 5,3 mm fährt. Je mm Weg trägt er
  so etwa dreimal den Schritt ab: Mit 0,4 mm Schritt misst der Prüfstand eine Breite im
  Eingriff von 1,5 ae; mit 1,5 mm Schritt wären es über 5 ae – der Fräser hätte fast dreimal
  so viel zu tun wie auf gerader Bahn mit ae 1,5. In breiten Nuten (30) rückt er um fast ae
  vor. Der Schritt ist also nicht zu vorsichtig gezeichnet, sondern folgt der Last.
- **Soll:** ae ist die Last, die der Fräser trägt – im Mittel so viel Material je mm Weg wie
  auf gerader Bahn mit ae, dauernd zwischen 0,85 und 1,15 davon, kurz (beim Einfahren, auf
  höchstens einer Fräserbreite Weg) bis 1,7. Weniger geht immer. So dürfen die Morph-Bögen
  am Anfang einer Nut größer greifen, und der Prüfstand meldet erst über 1,7 ae.
- **Zu entscheiden (Manuel):** (a) so, nach der Last – empfohlen; (b) Schritt wörtlich ae
  (1,5 mm je Bogen) – weniger Bögen, aber die dreifache Last in schmalen Nuten.
- **Fertig, wenn:** der Prüfstand 1,7 ae kurz zulässt, mehr oder länger aber meldet, und die
  Bahnen den Spielraum nutzen, wo er Zeit spart.
- **Entschieden (Manuel, 2026-10-02):** „a: im Mittel würde ich sagen. Sogar 25 %, solange es
  noch über r geht … Also Radius des Durchmessers“. Gelesen als: ae ist die Last im Mittel;
  dauernd bis 25 % mehr; und **nie über r** – der Fräser umschlingt das Material höchstens zur
  Hälfte (Eingriffswinkel 90°, wie eine gerade Wand mit ae = D/2). Kurz bis 1,7 ae bleibt
  (Manuels Satz oben). Ist „über r“ anders gemeint, sagt Manuel es.
- **Gebaut:** P-2026-10-02-56, 0.110.0.
  - `bahn.LAST_DAUERND` = 1,25 und `bahn.LAST_KURZ` = 1,7 (× ae) – die eine Stelle für alle
    Strategien.
  - `nut_bahn._bogenschritt`: im Mittel ae – je Bogen 2 ρ s Fläche auf π r_l + s Weg (ρ = r_l +
    R), s = π r_l ae / (2 ρ − ae); in der Mitte höchstens 1,7 ae (die Breite dort
    s (2 ρ − s) / (2 r_l)); über 1,25 ae höchstens 0,8 Fräserbreiten am Stück gerechnet
    (`UEBER_WEG` – der Fräser greift vor seiner Mitte ein, gemessen wird bis 6 % mehr; erlaubt
    ist eine Fräserbreite); nie über r: s² + 2 r_l s ≤ 2 r_l R. Mit dem Ø 12, ae 1,5 und
    Aufmaß 0,3: Nut 16 0,58 mm (vorher 0,40), Nut 20 0,97 (0,65), Nut 30 1,36 (0,95), Nut 40
    1,44 (1,10) – in breiten Nuten begrenzt die Fräserbreite über 1,25 ae den Schritt, die Last
    im Mittel ist dort 0,85 ae; in sehr breiten wird der Schritt etwas größer als ae.
  - Der Prüfstand misst die Breite im Eingriff auf Bögen **je Sehne** (vorher je Bogen
    gemittelt – er sah die Spitze in der Mitte nicht), auf Wunsch im feineren Raster (`raster`;
    die Bögen rücken kaum mehr als eine Zelle von 0,5 mm vor), und den längsten Weg am Stück
    über 1,25 ae (`last_lang`, in der Zeile).
  - Gemessen (Raster 0,1): in der Mitte der Bögen höchstens 1,6 ae, über 1,25 ae höchstens
    10 mm am Stück. Nut 16 × 60 offen 1,68 → 1,25 min (171 → 118 Bögen), mit Halbkreis
    0,99 → 0,73, Nut 30 offen 3,27 → 2,38, geschlossene Nut 20 × 50 47 → 31 Bögen. An den
    Wänden ist die Nut wieder vorn: die Kontur 28 % langsamer (20 × 50), 21 % (16 × 60 offen).
    `test_nut`, `test_nut_offen` prüfen Schritt und Last.
  - **Offen:** Über 1,7 ae oder länger über 1,25 ae meldet der Prüfstand bisher nur in den
    Prüfungen der Nut, in `urteile()` noch nicht für alle Strategien – Räumen in Ecken,
    Planfräsen beim Einfahren und der Keil unter der Helix zeigen heute bis 8 ae; teils dünne,
    breite Schnitte, die keine Last sind (dort zählt der Querschnitt). Das ist der nächste
    Schritt.
  - **Gemessen (P-2026-10-02-74, Last = Querschnitt ÷ (ae · Lagentiefe)):** Räumen in der
    Tasche 40 × 30 – an den scharfen Ecken der Ringe bis 3,4 ae, 29 mm am Stück über 1,7;
    Räumen am Rohteilrand 1,6 ae (46 mm), um den Zapfen der Platte 1,67 ae (ein ganzer Ring);
    Bohrung fräsen 2 ae (10 mm). FreeCADs Adaptiv-Kern (`area.Adaptive2d`) hält mit 0,9 · ae/D
    als Schritt überall höchstens 1,25 ae; im Offenen ist er schneller (Zapfen 2,0 statt 2,7 min,
    Platte 30 statt 34, Manuels Klotz 9,4 statt 9,8), in Taschen langsamer (+30 bis +100 %).
  - **Entschieden (Manuel, 2026-10-02, Frage 6):** „das was schneller ist ... gewinnt .. wenn
    man volle Tiefe fräst muss der ae schon in einem Rahmen bleiben der nicht das Doppelte ist ..
    bei einem ae von 1.5mm ... sind 3.5mm nicht drinnen ... aber 2mm wären ... vertretbar ..
    solange das nicht ein Dauerzustand ist .. und Ecken kann man ja erstmal gesondert mit Bögen
    rausfahren .. grob vorarbeiten bis man zu den Ecken kommt, diese dann wie eine Nut grob
    vorarbeiten mit Bögen .. und dann wieder die Kontur der Tasche weiter“. Also: Die schnellste
    Variante gewinnt, aber nur, wenn sie die Last hält (dauernd höchstens 1,25 ae, kurz bis
    1,7, nie das Doppelte); Ecken der Tasche vorräumen wie eine Nut in Bögen, dann die Ringe
    weiter; Adaptiv rechnet als weitere Variante mit. Zu Manuels Bild (Klotz, Zapfen am Rand,
    22-mal hoch und runter, weil der Spalt zwischen Zapfen und Rand – 11 mm – schmaler ist als
    der Fräser): „effektiv ist da nur ein Kreis ... nachdem außenrum alles bis auf ae+Aufmaß
    weggeräumt wurde“ – den Spalt ebenso mit Bögen vorräumen statt jeden Ring abreißen zu
    lassen (oder Adaptiv, wenn schneller).

### 12.2 Nuten in Bögen, auch geschlossene – und Konturen von der Seite her

Manuel zu den Bögen der offenen Nut: „So ähnlich mit den Kreisbögen war das gedacht. Frage ist
nur, warum mitten drinnen ein kompletter Kreis gefahren wird … Und generell kann man auf diese
Art viele Konturen herstellen, sodass man sich immer mehr an die nötige Kontur annähert, indem
man immer so seitlich einfährt.“

- **Der volle Kreis** auf dem Bild von 05:13 war nur der Fräser selbst (Ø 12, zum
  Größenvergleich gezeichnet); gefahren wird in der Mitte kein Kreis (Antwort von 05:14).
- **Heute:** Die geschlossene Nut fährt nach der Helix volle Kreise (Trochoide); die hintere
  Hälfte jedes Kreises fährt im Schnellvorschub durch, was schon frei ist.
- **Soll:** Nach der Helix am einen Ende Bögen wie in der offenen Nut – im Gleichlauf vor
  durchs Material von Wand zu Wand, quer zurück über die freie Seite im Schnellvorschub; am
  anderen Ende gehen die Bögen in den Halbkreis über (je Schritt etwa ein Zehntel kürzer).
  Danach das Prinzip auf Taschen und Konturen übertragen: Bögen, die sich von der freien
  Seite her an die Kontur herantasten.
- **Fertig, wenn:** in keiner Nut mehr ein voller Kreis außer der Helix steht und die
  geschlossene Nut nicht langsamer ist als heute.
- **Gebaut:** P-2026-10-02-53, 0.108.0 – die geschlossene Nut in Bögen: je Lage die Helix,
  unten einmal rundum, dann Halbkreise von Wand zu Wand bis in den Halbkreis am anderen Ende
  (`nut_bahn._geschlossene_lagen`, `_boegen` mit `s_anfang`); kein voller Kreis mehr außer
  unten an der Helix (`test_nut`). Mit dem schonenden Schritt (Manuel, 2026-10-02, auf „Soll
  die geschlossene Nut auch den schonenden Schritt bekommen? Dann gewinnt in schmalen Nuten
  öfter die Kontur“: „Ja“) ist sie langsamer als die Kreise von gestern, nicht schneller: in
  der Nut 20 × 50 mit dem Ø 12 0,65 statt 1,5 mm je Schritt, 47 Bögen statt 21 Kreisen,
  1,20 statt 0,80 min – je Schritt sind die Bögen etwa ein Zehntel kürzer als ein Kreis, aber
  es sind mehr als doppelt so viele. An der Wand liegen Nut und Kontur jetzt gleichauf
  (die Kontur knapp vorn, „weniger als 1 % langsamer“). Mit ae als Last (12.1 (a),
  P-2026-10-02-56) ist der Schritt 0,97 mm – 31 Bögen, die Nut wieder vorn (die Kontur 28 %
  langsamer).

### 12.3 Die Zielzeit misst die Wegstrategie

Manuel: „Man benötigt ja irgendeine Zeit, die sinnvoll ist, die man erreichen kann … da geht's
gar nicht um die Anzahl oder Größe an Fräsern, sondern einfach darum zu sehen: Ist diese
Wegestrategie wirklich gut?“

- **Soll:** Je Strategie steht neben ihrer Zeit „× Ziel“ – ihre Zeit geteilt durch die Zielzeit
  desselben Fräsers für dieselben Flächen (Abschnitt 11). Der Prüfstand führt × Ziel je Teil
  und Strategie; wo es groß ist, lohnt die Arbeit an der Bahn.
- **Fertig, wenn:** die Ergebniszeile jedes Blocks „… etwa 34 min – 1,03 × Ziel“ zeigt.
- **Gebaut:** P-2026-10-02-45, 0.101.0 – für Planfräsen und Räumen, gleich hinter der Zeit:
  „→ 1 Lage, 163 Zeilen, etwa 43 min · 1,41 × Ziel – Zeilen längs X …“. Das Ziel rechnet mit
  ihrem Fräser, ihrem ae und ap und dem vf ihres Einsatzes für das Material bis zu ihren Flächen
  (`zielzeit.Material.bis`); räumt das Räumen nach dem Planfräsen nur die Taschenböden, zählt
  nur die Tasche. Noch nicht: Kontur, Nut, Bohrung fräsen (ihr Ziel ist kein Volumen von oben)
  und der Prüfstand.

### 12.4 Schlichten nach dem Räumen, Messstopp dazwischen

Manuel: „Wenn ich jetzt Räumen gemacht habe und habe ein Aufmaß an den Wänden, aber am Boden
nichts … brauch ich noch eine Möglichkeit, das Ganze zu schlichten … Aber was vielleicht
wichtig ist: dass man zwischen Schruppen und Schlichten eine Pause setzen kann – sozusagen ein
Messstopp, gleich in derselben Maske –, um dann im Postprozessor direkt zu wissen, für Siemens
als Beispiel F_HOME; M0 … Dann kann der Bediener messen und dann wieder Start drücken, und es
geht weiter mit Schlichten. Das muss noch rein.“

- **Heute:** Das Aufmaß an den Wänden schlichtet nur die Kontur – und die geht nur, wenn man
  Wände anklickt. Einen Halt im Programm legt das Addon nicht an.
- **Soll:** Im Block „Räumen“ zwei Haken: „Wände danach schlichten“ (die Wände aller gewählten
  Flächen im Aufmaß, mit demselben Fräser oder einem eigenen) und „Messstopp vor dem
  Schlichten“. Der Messstopp ist eine eigene Operation im Job zwischen den beiden (FreeCADs
  „Benutzerdefiniert“ mit G-Code); ihre Zeilen kommen von der Maschine (W-005), vorbelegt:
  Z auf sichere Höhe, M5, M0, danach die Spindel wieder an (M3 S…) – an Manuels Siemens
  „F_HOME“ und „M0“.
- **Fertig, wenn:** Räumen mit beiden Haken drei Operationen anlegt – Räumen, Messstopp,
  Schlichten – und das Programm an der Stelle anhält.
- **Gebaut:** P-2026-10-02-44, 0.100.0 – „F_HOME“ und andere Unterprogramme kann FreeCADs
  G-Code nicht tragen („Badly formatted GCode command“): Sie schreibt erst der Postprozessor des
  Addons (W-005); bis dahin Kommentar (MESSSTOPP), Z hoch, M5, M0, M3 S….
  **Nachgezogen (P-2026-10-17-41/-46):** M9 vor dem Halt, nach dem Start Spindel und Kühlung
  wieder an; Tür auf/zu als Felder je Steuerung („Messstopp: Tür auf/zu“, leer: nichts – Manuel,
  2026-10-17: „es geht um alle maschinen, es muss variabel bleiben“); „Schlichten danach“ auch
  hinter der Nut.
  **Nachgezogen (P-2026-10-04-06):** Der Postprozessor des Addons schreibt im Messstopp statt
  „Z hoch“ den Weg zum Wechselpunkt der Maschine – den Befehl „Zum Wechselpunkt“ der Steuerung
  (Siemens vorbelegt `G0 SUPA D0 Z…`, zur Wahl `F_HOME`); ohne Wechselpunkt bleibt Z hoch. Dann
  M5, M0, M3. „Auf der Maschine prüfen“ fährt denselben Weg.

**Zur Besprechung (Manuel, 2026-10-02: „Das mit dem Wände-danach-Schlichten müssen wir nochmal
besprechen … Wenn ich jetzt Aufmaß Boden 0,5 einstelle, kann ich danach nicht nur Wände
schlichten, da muss er alles nochmal abfräsen … Außerdem will ich die Wände vielleicht mit
anderen Werten schlichten oder mit einem anderen Werkzeug … Aber eins nach dem anderen.“)**

- **Heute:** „Wände danach schlichten“ fährt mit dem Räumfräser (Einsatz „Schlichten“, wenn er
  einen hat) die Wände im Aufmaß nach, bis auf den fertigen Boden. Mit Aufmaß am Boden bleibt
  der Boden 0,5 mm zu hoch – nur ein Streifen an der Wand ist fertig, mit einer Stufe davor.
  Fräser und Werte lassen sich nicht wählen.
- **Option A (Empfehlung) – ein eigener Block „Schlichten danach“** direkt unter „Räumen“, nur
  wählbar, wenn Räumen angehakt ist. Er hat, was jede Strategie hat – Fräser, Einsatz, Felder –,
  dazu die Haken „Boden“, „Wände“ und „Messstopp davor“. „Boden“ ist von selbst an, wenn das
  Räumen Aufmaß am Boden lässt. Vorgewählt: der Räumfräser mit seinem Einsatz „Schlichten“.
  In Schritt 3 steht er als eigener Abschnitt, das Räumen bleibt klein.
- **Option B – alles im Block „Räumen“:** unter dem Haken „Schlichten danach“ ein
  aufklappbarer Bereich mit Fräser, Einsatz, Boden, Wände, Messstopp. Weniger Blöcke, aber das
  Räumen wird wieder groß – das, was Manuel am Assistenten „erschlägt“.
- **Option C – mit den Strategien, die es gibt:** Räumen (Aufmaß 0) und Kontur (Aufmaß 0) ein
  zweites Mal anhaken, jede mit ihrem Fräser. Kein neues Fenster, aber man muss wissen, wie;
  der Haken „Wände danach schlichten“ fiele weg – gegen „gleich in derselben Maske“.

```
 Schritt 2 von 3 – Was soll weg?
 ☑ Räumen             → 1 Lage, 73 Ringe, etwa 34 min · 1,14 × Ziel
 ☑ Schlichten danach  → Boden 0,5 + Wände 0,3: 2 Bahnen, etwa 3 min

 Schritt 3 von 3 – Einstellungen
 Räumen
   Fräser  [T1 VHM 12 ▾]   Einsatz [Schruppen ▾]
   Zustellung 25 · Zeilenabstand 1,5 · Aufmaß Wand 0,3 · Aufmaß Boden 0,5
 Schlichten danach
   Fräser  [T3 VHM 10 ▾]   Einsatz [Schlichten ▾]
   ☑ Boden (0,5 mm)   ☑ Wände (0,3 mm)   ☑ Messstopp davor
   Zustellung [ leer: aus dem Einsatz ]   Zeilenabstand [ leer: aus dem Einsatz ]
                                              [← Zurück]  [Anlegen]
```

- **Dazu zu entscheiden** (je mit Empfehlung):
  1. Der Boden fährt (a) die Ringe des Räumens in einer Lage auf dem fertigen Boden mit dem ae
     des Einsatzes – ohne Wenden, im Gleichlauf – oder (b) Zeilen wie das Planfräsen.
     Empfehlung (a).
  2. Die Wände fahren (a) mit dem ap des Einsatzes, eine Wand bis zu dieser Höhe in einem Zug,
     höhere in Lagen, oder (b) immer in einem Zug über die ganze Schneide. Empfehlung (a).
  3. Reihenfolge (a) erst Boden, dann Wände – der Boden lässt das Aufmaß an der Wand stehen,
     die Wand fährt bis auf den fertigen Boden, unten bleibt keine Stufe – oder (b) erst Wände.
     Empfehlung (a).
  4. Ein anderer Fräser als der Räumfräser bekommt einen eigenen Controller; der Messstopp
     steht vor dem ersten Schlichten. Ohne Wunsch keine Frage.
- **Fertig, wenn:** Räumen mit Aufmaß 0,3 an den Wänden und 0,5 am Boden, „Schlichten danach“
  mit einem anderen Fräser und Boden und Wänden angehakt, im Prüffenster ein Teil ohne Rest und
  ohne Stufe am Boden ergibt.
- **Entschieden (Manuel, 2026-10-02):** **A** „genau so“ – der eigene Block „Schlichten danach“;
  dazu je die Empfehlung (Boden mit den Ringen des Räumens, Wände in Lagen mit dem ap des
  Einsatzes, erst Boden, dann Wände).
- **Gebaut (P-2026-10-02-90, 0.127.0):** der Block „Schlichten danach“ (`gui_bearbeitung.
  _SchlichtenDanach`) gleich unter „Rest räumen“, wählbar, sobald das Räumen angehakt ist,
  angehakt nur von Hand; die zwei Haken im Räumen sind weg. Fräser und Einsatz vorgewählt: der
  des Räumens mit „Schlichten“. Haken „Boden“ (an; ohne Aufmaß am Boden gibt es dort nichts zu
  tun), „Wände“ (an), „Messstopp davor“. Der Boden: ein Räumen ohne Aufmaß am Boden auf dem
  Materialstand nach dem Räumen – eine Lage, die Variante nach Zeit und Last wie beim Räumen –,
  mit dem Aufmaß des Räumens an den Wänden. Nicht ganz die Empfehlung (a): Der Zeilenabstand
  am Boden ist nicht das ae des Einsatzes „Schlichten“ (0,3 mm – das Aufmaß der Wand, am Boden
  über 300 Ringe auf 100 mm), sondern ein eigenes Feld, leer der halbe Fräserdurchmesser. Die
  Wände: eine Kontur mit Breite = Aufmaß bis auf den fertigen Boden, in Lagen mit dem ap des
  Einsatzes (Feld „Zustellung an den Wänden“) – ohne die Wände, die die Kontur fährt. Am Block
  50 × 50 mit Zapfen, 0,5 am Boden: Räumen, Messstopp, Boden schlichten, Wände schlichten; im
  Prüffenster auf dem Boden bis an den Zapfen nichts stehen geblieben
  (`szenario_raeumen_schlichten`). Dabei behoben: Mit einem Messstopp im Job trug das
  Prüffenster das Rohteil nicht ab (`restmaterial.fuer_quader` hielt die Operation ohne
  Bewegung für ein Werkzeug „nicht von oben“).

### 12.5 Der Assistent in Schritten

Manuel zum Bild des Assistenten: „Das erschlägt einen … Du musst das irgendwie sinnvoll
aufteilen. Das ist viel zu viel … Funktionen sollten alle da sein, aber das zu viel muss
einfacher werden“, „so kannst du das keinem vorsetzen“; „Oder man macht für die Strategien
einzelne Knöpfe, oder man fragt es in Schritten ab!“; „Rohteil und Nullpunkt können auch
einfach als extra Fenster gesetzt werden, wo man auf Weiter klicken kann, wenn's fertig ist.“

- **Heute:** eine Seite mit allem – Teil, Rohteil, Nullpunkt, Flächen, Werkstoff, Ziel, je
  Strategie ein Block mit Feldern; eingeklappt immer noch 771 Pixel.
- **Soll:** drei Seiten wie im 4-Achs-Assistenten, unten „Zurück“ und „Weiter“:

```
 Schritt 1 von 3 – Aufspannung            Schritt 2 von 3 – Was soll weg?
 ┌──────────────────────────────────┐     ┌────────────────────────────────────┐
 │ Teil        Platte               │     │ Flächen  Face3 eben, Höhe 0        │
 │ Unten liegt [Fläche anklicken]   │     │          [Oberseite] [leeren]      │
 │ X zeigt     [↺ 90°] [↻ 90°]      │     │ Weg 906 cm³ – Ziel 33 min mit T1   │
 │ Rohteil     1 mm rundum   ▸      │     │ ☑ Räumen        34 min  1,03 × Ziel│
 │ Nullpunkt   Oben Mitte ▾  ▸      │     │ ☐ Planfräsen    43 min  1,30 × Ziel│
 │                                  │     │ ▸ Passt nicht zur Auswahl (16)     │
 │                     [Weiter →]   │     │          [← Zurück]  [Weiter →]    │
 └──────────────────────────────────┘     └────────────────────────────────────┘
 Schritt 3 von 3 – Einstellungen
 ┌────────────────────────────────────────────────┐
 │ Räumen – T1 VHM 12 · Schruppen                 │
 │   Zustellung 25 · Zeilenabstand 1,5 · Aufmaß 0,3 │
 │   ☑ Wände danach schlichten  ☑ Messstopp davor │
 │   ▸ mehr (Boden, Gleichlauf …)                 │
 │                       [← Zurück]  [Anlegen]    │
 └────────────────────────────────────────────────┘
```

- **Fertig, wenn:** keine Seite rollen muss (Aufgabenbereich 800 Pixel hoch), alles von heute
  erreichbar bleibt und Manuel den Assistenten ohne Erklärung bedient.
- **Gebaut:** P-2026-10-02-42, 0.98.0 – drei Seiten mit „Zurück“ und „Weiter“, „Anlegen“ aus
  jedem Schritt.
- **Nachgebessert** (Manuel, 2026-10-02: „Also die Menüführung ist gut“; der Satz zu Schritt 1
  „Keine Ahnung, was das sagen soll … Wenn dann: Klick die Fläche an, die du bearbeiten willst“;
  „als Auswahl für den Nullpunkt ist Standard erstmal oben mittig“; „als Mensch erwartet man
  dann den Button unten, wo der Weiter-Button war“): P-2026-10-02-49, 0.105.0 – Schritt 1 sagt
  vor dem Klick „Klick die Fläche an, die du bearbeiten willst – dann legt das Addon den Job mit
  dem Rohteil an“, danach, was jetzt zu tun ist; der Nullpunkt ist beim ersten Mal „Mitte
  oben“, danach der des letzten „Anlegen“; im letzten Schritt steht „Anlegen“ unten rechts
  (beim Ändern „Übernehmen“), dasselbe wie „OK“ der Aufgabe.

### 12.6 Aufspannung: welche Fläche unten liegt, wohin X zeigt

Manuel: „Das Koordinatensystem, also wo ist X- und Y-Achse, sollte sich drehen lassen. Oder man
macht's so, dass man auf eine Fläche klickt, welche dann sozusagen unten ist, und man da dann
ein Rohteil rausbekommt. Fehlt somit nur noch die X- und Y-Achse – aber das muss sein.“

- **Heute:** Das Teil liegt im Job so, wie es modelliert ist; Z zeigt nach oben im Modell.
- **Soll:** Schritt 1: „Unten liegt:“ eine Fläche anklicken – der Job dreht das Teil so, dass
  sie nach unten zeigt (FreeCADs Job kann das Modell selbst drehen); „X zeigt:“ ↺ 90° / ↻ 90°
  oder eine Kante anklicken, ein Pfeil im 3D zeigt X und Y. Rohteil und Nullpunkt folgen.
- **Fertig, wenn:** Manuels Platte, auf die Seite gelegt, mit einem Klick auf die Fläche wieder
  richtig im Job liegt und sich X um 90° drehen lässt – die Bahnen rechnen in der neuen Lage.
- **Gebaut:** P-2026-10-02-43, 0.99.0 – „Unten liegt“ mit „Fläche anklicken …“ und „X zeigt“
  mit ↺ 90° / ↻ 90°; Rohteil und Nullpunkt folgen.

### 12.7 Materialstand: Jede Schrupp-Operation beginnt, wo noch Material ist (W-012)

Manuel: „Sagen wir mal, wir wollen erst mal ein komplexes Teil durch Anklicken verschiedener
Flächen bearbeiten … Dann muss natürlich vor jeder neuen Schrupp-Aktion auch geschaut werden …
Was muss ich überhaupt machen … Ist überhaupt noch viel Material vorhanden, was ich wegmachen
muss … Als Beispiel ein Klotz 100 × 100, es ist ein Zapfen, der 10 tief ist, bei x25 y25, und
eine Nut, die 15 tief von Oberkante Zapfen ist … bei x −10 y 0 … Dann würde er, wenn ich erst
die Nut anklicke, von z 0 bis z −15 die Nut herstellen … Und wenn ich dann den Zapfen will,
denke ich, dass er die Nut ebenfalls mit bearbeiten würde … Oder andersherum … erst den Zapfen
rausfahren … und wenn ich die Nut anklicke, von z 0 anfangen???“

```
 Schnitt durch Manuels Klotz (Nullpunkt Mitte oben; als Beispiel eine Nut 20 × 60 längs X)

             Nut bei x −10                  Zapfen bei x 25
 z   0 ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┌─────────┐ ─ ─ ─ ─   Rohteil oben = Zapfen oben
                                        │ Zapfen  │
 z −10 ────────┐           ┌────────────┘         └──────   Boden um den Zapfen
               │    Nut    │
 z −15         └───────────┘
       x −50                                          x 50
```

- **Heute:**
  - Jede Strategie rechnet vom Rohteil aus: Die Lagen beginnen an seiner Oberkante
    (Starttiefe „OpStockZMax“), die Bahn deckt seinen Umriss ab. Was eine Operation davor schon
    weggenommen hat, weiß sie nicht.
  - **Zapfen zuerst, dann die Nut:** Das Räumen nimmt rundum 0 → −10. Die Nut beginnt trotzdem
    bei z 0: Ihre Helix dreht sich 10 mm durch Luft – mit dem Standardfräser Ø 12 und 3° in der
    Nut 20 gut acht Umläufe, rund 190 mm Weg im Vorschub, ohne einen Span.
  - **Nut zuerst, dann der Zapfen:** Die Nut 0 → −15 ist richtig – das Material muss weg. Das
    Räumen um den Zapfen fährt danach seine Ringe auch über die Nut, wo zwischen z 0 und −10
    nichts mehr ist.
  - Jeder Lauf des Assistenten legt einen **neuen Job** an, auch am selben Teil: Wer erst die
    Nut anlegt und dann den Boden um den Zapfen anklickt, hat zwei Jobs mit je eigenem Rohteil,
    keiner weiß vom anderen. In einem Lauf weiß das Räumen schon ein wenig (eine Tasche unter
    einer Fläche, die es selbst geräumt hat, beginnt an ihrer Oberkante, 0.45.0; die
    Kontur nimmt nur den Rest, den das Planfräsen lässt, P-2026-10-02-17) – über Operationen
    hinweg nichts.
  - FreeCAD 1.1.3 kann es nur für seine eigene „Tasche“ (Haken „UseRestMachining“: Bereiche
    auslassen, die Operationen davor schon geräumt haben; im Wochen-Build auch „Adaptiv“), nicht
    für die Strategien des Addons. Grundsatz 5 und 6 (Abschnitt 5) verlangen es schon: „Keine
    Luftschnitte“, „ein Abtragsmodell je Job: jede Operation weiß, was die vorige ließ“.
- **Soll:**
  - **Der Materialstand vor jeder Bahn:** das Rohteil – der Quader oder der Körper aus dem
    Dokument (W-011 S4; damit ist S4b erledigt) –, abgetragen um jede Operation, die im Job
    davor steht: auch FreeCADs eigene, und die, die im selben Lauf des Assistenten vor ihr
    angelegt werden (Planfräsen vor Räumen vor Nut …). Gerechnet wie die Simulation im
    Prüffenster: ein Höhenfeld, wie hoch das Material an jeder Stelle (Raster 0,5 mm) noch steht
    (`restmaterial.Quader`), darin die Bahnen der Operationen davor abgefahren. Von oben ist das
    genau – ein Fräser, der von oben kommt, lässt nie einen Überhang stehen.
  - **Jede Schrupp-Strategie rechnet darauf** (Räumen, Nut, Planfräsen, Kontur, 3D-Schruppen):
    - Die Lagen beginnen oben am Material ihres Bereichs, nicht am Rohteil – die Nut nach dem
      Zapfen ab z −10, ihre Helix nur noch 5 mm.
    - Lagen und Stücke, in denen nichts mehr steht, fallen weg, oder der Fräser fährt sie im
      Schnellvorschub – was schneller ist (Grundsatz 0). Der Zapfen nach der Nut: über der Nut
      kein Schnitt in Luft.
    - Hinab im Eilgang bis knapp über das Material, nicht nur bis knapp über das Rohteil.
  - **Was noch zu tun ist, steht im Block** – Manuels „Ist überhaupt noch viel Material
    vorhanden“. Steht nichts mehr: „Hier ist nichts mehr zu tun – das hat „Räumen T1“ schon
    weggenommen“, und der Haken geht nicht von selbst an.

    ```
     ☑ Nut   → 1 Lage, … Bögen, etwa … min
             noch 5,6 cm³ – 11,1 cm³ hat „Räumen T1“ schon weggenommen
    ```

  - **Ändert sich eine Operation davor** (Tiefe, Fräser, gelöscht, verschoben), rechnen die
    danach von selbst neu – sonst stimmte ihr Materialstand nicht mehr, und im schlimmsten Fall
    führe der Eilgang dorthin, wo jetzt doch Material steht. Das gilt auch, wenn man die
    Operation in FreeCADs eigenem Dialog ändert.
- **Frage 1 – ein zweiter Lauf am selben Teil.** Damit die Nut vom Räumen weiß, müssen beide im
  selben Job stehen. Am Klotz liegt schon „Räumen T1“; jetzt klickst du den Grund der Nut an,
  „Bearbeitung“:
  - **(a) Empfehlung – derselbe Job:** Hat das Teil schon einen Job, kommen die neuen
    Operationen dort hinein, hinter die vorhandenen. Schritt 1 zeigt Maschine, Rohteil und
    Nullpunkt des Jobs grau (nur zum Lesen), „Weiter“ geht gleich zu Schritt 2. Für eine zweite
    Aufspannung (das Teil umgedreht) oben der Knopf „Neuer Job …“. Hat das Teil mehrere Jobs:
    der, dessen Teil man angeklickt hat (jeder Job hat sein eigenes im Bild), sonst der zuletzt
    angelegte.
  - **(b) Jedes Mal fragen:** „Der Klotz hat schon den Job „Job“ (1 Operation) – dazu oder ein
    neuer Job?“ Eine Frage mehr bei jedem Klick.
  - **(c) Wie heute:** jeder Lauf ein neuer Job. Der Materialstand gilt dann nur für die
    Operationen eines Laufs – man muss alle Flächen auf einmal anklicken.
  - **Entschieden** (Manuel, 2026-10-02: „Frage 1. A“): **(a)** – derselbe Job, Schritt 1 grau,
    „Neuer Job …“ für eine zweite Aufspannung.

    ```
     Schritt 1 von 3 – Aufspannung                         (a), das Teil hat schon einen Job
     In den Job „Job“ – 1 Operation: Räumen T1                       [Neuer Job …]
     Maschine   3-Achs-Fräse                       (grau)
     Rohteil    Quader 102 × 102 × 31              (grau)
     Nullpunkt  Mitte oben                         (grau)
                                                   [Abbrechen]  [Weiter →]
    ```

- **Schritte** (je ein Patch):
  - **M1 Die Nut beginnt, wo noch Material ist:** der Materialstand (`materialstand.py`, mit dem
    Körper als Rohteil sein Höhenfeld), die Nut rechnet darauf, im Block „noch … cm³“; ändert
    sich eine Operation davor, rechnen die danach neu. Prüfung: Manuels Klotz, Zapfen und Nut in
    einem Lauf – die Nut beginnt bei z −10.
    **Gebaut:** P-2026-10-02-64, 0.115.0 – `materialstand.fuer(job, vor, dazu)`: das Höhenfeld
    im Raster 0,5 mm, die Operationen davor (auch FreeCADs, Bohrzyklen) und die Vorschauen der
    angehakten Blöcke davor im selben Lauf; der Fräser um den Saum der Schritte breiter (sonst
    stünden auf der Wand einer fertigen Nut Zellen bis oben). Die Nut nimmt je Nut das höchste
    Material im Langloch (offen: dazu der Weg vor dem offenen Ende), Lagen und Helix beginnen
    dort; steht nichts mehr: „Hier ist nichts mehr zu tun – das hat „…“ schon weggenommen.“ Sie
    merkt sich die Kennung (Eigenschaft „Materialstand“); `gui_materialstand` rechnet sie neu,
    wenn sich davor eine Bahn oder die Folge ändert. „Anlegen“ rechnet jede Operation gleich
    nach dem Anlegen, damit die nächste ihre Bahn sieht. Manuels Klotz: Räumen 3,6 s,
    Materialstand 0,25 s; Nut ab −10 (`test_materialstand`, `szenario_materialstand`).
  - **M2 Zweiter Lauf am selben Teil** nach Frage 1.
    **Gebaut:** P-2026-10-02-66, 0.116.0 – `vorhandener_job`: der Job, dessen Modell-Klon man
    angeklickt hat, sonst der zuletzt angelegte mit dem Teil (nicht einer mit Stange). Schritt 1
    zeigt „In den Job „…“ – 1 Operation: …“ mit „Neuer Job …“; Maschine, Rohteil, Nullpunkt und
    Lage wie beim Ändern grau (`_aufspannung_zeigen`, `_aufspannung_fest`). „Anlegen“ hängt die
    Operationen an, nimmt im vorhandenen Job keine fremden Controller heraus; „Abbrechen“ lässt
    ihn, wie er war. „Neuer Job …“ schließt und öffnet den Assistenten mit einem neuen Job
    (`szenario_zweiter_lauf`).
  - **M3 Das Räumen rechnet darauf:** Lagen und Ringe nur, wo Material steht. Prüfung: Nut
    zuerst, dann der Zapfen – über der Nut kein Schnitt in Luft.
    **Gebaut:** P-2026-10-02-68, 0.118.0 – `raeumen_bahn.planen(…, stand)`: Je Lage ist Rohteil
    nur, was über ihr steht; die Ringe (vom Rohteil her, um die Inseln) fahren nur, wo ihre
    Stirn Material trifft, das sie dort wegnehmen kann (eine Zelle weniger weit als die Stirn
    vom Erlaubten, wie im 3D-Schruppen); eine Lage ohne solches fällt aus; die Lagen beginnen
    am höchsten Material, das der Fräser erreicht. Über eine Lücke im Weggefrästen bis 2 D
    (mindestens 20 mm) fährt der Ring im Vorschub hinweg – Abheben und wieder Einfahren dauert
    länger (an Manuels Klotz, Nut zuerst, 25-mal: eine Minute mehr); erst eine längere hebt er
    ab. Der Eilgang hinab endet über dem höchsten Material unter der Stirn. Steht im Bereich
    über allen Lagen noch das volle Rohteil, rechnet es wie bisher; der Morph fällt mit
    Materialstand aus (er fährt ganze Ringe, auch durch Weggefrästes). Unter dem Ergebnis grau
    „noch … – … hat „…“ schon weggenommen“ (dort, wohin die Stirn auf der Fläche kommt); steht
    nichts mehr: „Hier ist nichts mehr zu tun – das hat „…“ schon weggenommen.“ Es merkt sich
    die Kennung wie die Nut; `gui_materialstand` rechnet es neu. Manuels Klotz, Nut zuerst:
    8,42 statt 8,48 min, „11,3 cm³ hat „Nut T1“ schon weggenommen“; ein Guss als Rohteil, der
    nur am Zapfen 1 mm Rand hat, mit 4 mm je Lage: 3 Ringe um den Zapfen, 0,56 statt 25 min
    (`test_materialstand`, `szenario_raeumen_materialstand`). Das Planfräsen kennt den
    Materialstand noch nicht (M4) – im Wettbewerb rechnet es mit dem vollen Rohteil.
  - **M4 Planfräsen, Kontur, 3D-Schruppen** ebenso.
    **Gebaut, die Ziel-Zeile:** P-2026-10-02-69, 0.118.1 – „Weg müssen … cm³“, die Zielzeit, der
    Vergleich mit der Werkzeugkiste, „× Ziel“ und die Wahl des Planen-Einsatzes rechnen mit dem,
    was nach den Operationen im Job noch steht (`zielzeit.Material.unter`, beim Ändern vor der
    Operation). Manuels Klotz, Nut zuerst: beim Boden um den Zapfen rund 18 cm³ weniger als
    vorher – die Nut (`test_zielzeit`, `szenario_raeumen_materialstand`).
    **Gebaut, das Planfräsen:** P-2026-10-02-70, 0.119.0 – `planfraesen_bahn.planen(…, stand)`:
    Die Lagen beginnen am höchsten Material, das die Zeilen erreichen (auf der obersten Lage
    dürfen sie am weitesten); je Lage fährt eine Zeile nur, wo ihre Stirn (eine Zelle kleiner)
    Material über der Lage trifft, über Lücken bis 2 D im Vorschub. Steht unter der Mitte der
    Stirn nichts (nur am Rand höchstens der Streifen ae), taucht sie senkrecht ein wie neben der
    vorigen Zeile – sonst über die Rampe; der Eilgang hinab endet über dem höchsten Material unter
    der Stirn (fuhr die Lage davor dort, höchstens auf ihr). Steht im Bereich noch das volle
    Rohteil, rechnet es wie bisher. „noch … – … schon weggenommen“, „nichts mehr zu tun“, Kennung
    und Nachrechnen wie das Räumen; im Assistenten mit Materialstand, auch in der Folge mit dem
    Räumen und im Wettbewerb. Manuels Klotz nach dem Räumen: „nichts mehr zu tun“; der Guss mit
    1 mm Rand am Zapfen, 4 mm je Lage: 2,4 statt 33 min (zuerst 8 min – jedes Stück am Zapfen fuhr
    über eine Rampe von 38 mm ein; `test_materialstand`, `szenario_raeumen_materialstand`). Wer
    „nichts mehr zu tun“ sagt (`materialstand.SchonWeg`), verliert im Assistenten den Haken,
    solange ihn niemand von Hand gesetzt hat.
    **Gebaut, das 3D-Schruppen:** P-2026-10-02-71, 0.120.0 – `schruppen3d_bahn.planen(…,
    stand)`: Das Raster der Höhen beginnt mit dem Materialstand; zeigt er nicht überall das volle
    Rohteil, räumt jede Lage wie beim Restschruppen nur, wo Material steht, das der Fräser
    erreicht (die Varianten fallen weg), und die Lagen beginnen am höchsten solchen Material.
    „noch“ zählt über dem Teil, nicht über seinem tiefsten Punkt. Zweimal 3D-Schruppen an der
    Kuppel: das zweite 0,14 statt 4,99 min – nur die Treppe (`test_materialstand`,
    `szenario_mulde`).
    **Gebaut, die Kontur:** P-2026-10-02-72, 0.121.0 – `kontur_bahn.planen(…, stand)`: Zeigt der
    Materialstand dort, wohin die Stirn kommt, nicht überall das ganze Rohteil, fährt jede
    Schruppbahn je Lage nur, wo ihre Stirn eine Zelle kleiner Material über der Lage trifft – so
    zählen weder die Wand noch das Aufmaß an ihr, das eine Operation davor ließ –, über Lücken bis
    2 D im Vorschub; die Lagen beginnen am höchsten solchen Material; steht beim Eintauchen unter
    der Stirn nichts, geht es senkrecht hinab statt über die Rampe. Das Schlichten fährt immer (das
    Aufmaß ist schmaler als das Raster), ab dem höchsten Material an der Wand. „noch“ zählt über
    dem Teil; ohne Schlichten und ohne Material „nichts mehr zu tun“. Das Restmaterial rechnet
    ohne Materialstand – seine Ecken sind oft kleiner als das Raster. Manuels Klotz nach dem
    Räumen: nur noch das Schlichten, 0,18 statt 12,8 min, „noch 0,3 cm³“ (das Aufmaß); der Guss
    mit 1 mm Rand am Zapfen: 0,72 statt 38 min (`test_materialstand`,
    `szenario_kontur_materialstand`). Grenze: Ein Rand, kaum breiter als das Aufmaß plus eine
    Zelle, ist für die Schruppbahnen unsichtbar – dafür fährt die Kontur seit P-2026-10-02-75
    (0.122.0, Frage 4) mit Materialstand einmal beim Aufmaß an der Wand ab, über die ganze Höhe,
    dann schlichtet sie: am Klotz nach dem Räumen 0,36 statt 12,8 min, 2 Bahnen; ohne Schlichten
    bleibt dieser eine Zug; der Guss 0,91 statt 38 min. Seit P-2026-10-02-84 (0.125.2) entfällt
    der Zug, wenn die Kontur selbst in einer einzigen Lage geschruppt und dabei den innersten
    Versatz ganz gefahren hat (und die Schneide über die Höhe reicht): Er wäre dieselbe Bahn noch
    einmal – eine Runde Luft (B-012; `szenario_kontur` schlug seit -75 deshalb fehl: 5 Lagen und
    10 Bahnen statt 4 und 9).
- **Fertig, wenn:** Manuels Klotz in beiden Reihenfolgen im Prüffenster ein Teil ohne Rest
  ergibt, keine Operation dort in Luft schneidet, wo eine davor schon war (außer über eine
  kurze Lücke, wo Durchfahren schneller ist als Abheben – Grundsatz 0), und die Nut nach dem
  Zapfen bei z −10 beginnt.
  **Geprüft** (P-2026-10-02-73): Zapfen zuerst – die Nut beginnt bei −10; Nut zuerst – das
  Räumen kreuzt sie nur über kurze Lücken, ein zweites Räumen und das Planfräsen danach haben
  nichts mehr zu tun (`test_materialstand`, `szenario_raeumen_materialstand`). Räumen, dann die
  Kontur am Zapfen in einem zweiten Lauf – sie schlichtet nur noch –: im Prüffenster „Am Ende
  bleiben 0,00 mm … nirgends ins Teil“ (`szenario_kontur_materialstand`; oben auf dem Zapfen
  1 mm Rohteil – seine Oberseite war nicht gewählt).
- **Zur Besprechung** (gebaut ist je die Empfehlung; Manuel, 2026-10-02: „Fragen kann ich erst
  morgen früh oder heute Abend alle beantworten“) – **beantwortet** (Manuel, 2026-10-02):
  Frage 3 (a) „Frage hätte sich erübrigt, wenn man ‚schneller gewinnt‘ durchziehen würde“ –
  künftig entscheidet die Zeit (durchfahren oder abheben, was schneller ist), ohne Frage.
  Frage 4 – nicht (a): „wenn's heißt 0,3 ist Schlichtaufmaß .. fahr die Kontur zumindest einmal
  auf 0,3 einfach an der Kontur ab, dann ist die Frage auch hinfällig“. Frage 5 – so lassen:
  „wenn ein Konstrukteur in einer Tasche keine Rundungen reinkonstruiert ... dann ist das sein
  Pech ... natürlich muss man in einer Tasche einfach die Rundung des Fräsers zulassen ...
  wenn wir zu 5-Achs-Strategien und Ausweichfräsen kommen ... dann können wir über einen Weg
  reden“.
  - **Frage 3 – eine kurze Lücke im Weggefrästen.** Räumen, Planfräsen und Kontur fahren über
    eine Stelle, an der eine Operation davor schon alles weggenommen hat (Manuels Nut quer unter
    den Ringen des Räumens).
    - **(a) Empfehlung – im Vorschub durchfahren,** wenn die Lücke höchstens 2 D lang ist
      (mindestens 20 mm): Abheben, hinüber und wieder Eintauchen dauert länger. An Manuels Klotz,
      Nut zuerst: 25 Ringe kreuzen die Nut – durchfahren 8,42 min, abheben gut eine Minute mehr.
    - **(b) Immer abheben:** nie ein Schnitt in Luft, aber langsamer.
    - **(c) Eine andere Länge:** zum Beispiel 1 D oder 50 mm.
  - **Frage 4 – ein schmaler Rand an der Wand.** Der Materialstand rechnet in Zellen von
    0,5 mm. Ein Rand an einer Wand, kaum breiter als das Aufmaß plus eine Zelle (ein Guss mit
    0,7 mm Rand bei Aufmaß 0,3), ist für die Schruppbahnen der Kontur unsichtbar – dann nimmt
    ihn das Schlichten ganz, 0,7 mm statt 0,3.
    - **(a) Empfehlung – so lassen:** Das Schlichten verträgt das; die Schruppbahnen fahren nur,
      wo sicher Material steht.
    - **(b) Die innerste Schruppbahn immer fahren,** wenn an der Wand Material steht: das
      Schlichten nie mehr als das Aufmaß, dafür eine Bahn je Lage oft durch Luft.
  - **Frage 5 – das Restmaterial.** Die Kontur mit dem kleineren Fräser in den Ecken rechnet
    weiter ohne Materialstand.
    - **(a) Empfehlung – so lassen:** Die Ecken sind oft kleiner als eine Zelle; mit
      Materialstand bliebe dort Rest stehen.
    - **(b) Mit Materialstand in feinerem Raster (0,25 mm)** nur für das Restmaterial: rechnet
      etwa viermal so lange.

### 12.8 Eintauchen in die geschlossene Nut: an einer wählbaren Stelle

Manuel: „Und in so eine geschlossene Nut einzutauchen … ist auch wichtig … dass das helikal
geht … und an einer von mir aus wählbaren Position in der Nut … aber natürlich mit Vorschlag …“

- **Heute** (seit 0.108.0, 12.2): Die geschlossene Nut taucht schon helikal ein – je Lage eine
  Helix am einen Ende (Radius r − R − Aufmaß, Steigung aus dem Eintauchwinkel des Fräsers, beim
  Standardfräser 3°), unten einmal rundum, dann die Bögen bis ans andere Ende; die nächste Lage
  taucht dort ein, wo die vorige aufhörte. Wählen lässt sich die Stelle nicht: Es ist das Ende,
  an dem die Nut beginnt. Die Vollnut (kaum breiter als der Fräser) hat für eine Helix keinen
  Platz; sie geht mit der Zickzack-Rampe längs der Nut hinab.
- **Soll:**
  - **Vorschlag:** wo über dem Grund am wenigsten Material steht (Materialstand, 12.7) – kreuzt
    eine Bohrung oder Tasche die Nut, dort hinab, die Helix nur, wo Material ist; steht überall
    gleich viel, das Ende, das der Fräser von der Operation davor am schnellsten erreicht. Der
    Grund steht grau daneben.
  - **Gewählt** gilt die Stelle für jede Lage – wer sie wählt, hat einen Grund (vorgebohrt, eine
    dünne Wand am Ende). Liegt sie nicht an einem Ende, laufen die Bögen von ihr zum einen Ende,
    im Schnellvorschub zurück durch die freie Nut und dann zum anderen. In der Vollnut beginnt
    die Zickzack-Rampe an der gewählten Stelle.
  - Die Helix sieht man in der Vorschau der Bahn im Bild.
- **Frage 2 – wie wählt man die Stelle?**
  - **(a) Empfehlung – Liste und Anklicken:** im Block „Nut“ die Zeile „Eintauchen bei“ mit
    [Vorschlag · Ende X −30 Y 0 · Ende X 10 Y 0 · Mitte X −10 Y 0 · angeklickte Stelle] und dem
    Knopf „Im Bild wählen …“: einen Punkt auf dem Grund der Nut anklicken – die Helix rückt
    dorthin (so weit, dass sie in die Nut passt). Die Stellen mit ihren Koordinaten am
    Nullpunkt, wie an der Maschine. Mehrere Nuten: je Nut eine Zeile.
  - **(b) Nur Anklicken:** kein Feld; der Vorschlag steht grau da, ändern geht nur im Bild.
    Weniger im Fenster – aber welche Stelle gilt, sieht man nur in der Ansicht.
  - **(c) Abstand vom Ende in mm:** ein Zahlenfeld. Genau, aber man muss rechnen, und welches
    Ende gemeint ist, sieht man nicht.
  - **Entschieden** (Manuel, 2026-10-02: „Frage 2 a“): **(a)** – Liste und Anklicken.

    ```
     Nut   Fräser [T1 VHM 12 ▾]   Einsatz [Dynamisch ▾]
           Zustellung 25 · Zeilenabstand 1,5 · Aufmaß 0,3
           Eintauchen bei [Vorschlag: Ende X −30 Y 0 ▾]   [Im Bild wählen …]
                          grau: „von der Operation davor am schnellsten erreicht“
    ```

- **Schritt E1** (ein Patch, nach M1): die Stelle nach Frage 2, der Vorschlag mit dem
  Materialstand.
  **Gebaut:** P-2026-10-02-67, 0.117.0 – im Block „Nut“ je geschlossener Nut „Eintauchen bei“:
  Vorschlag, Ende, Ende, Mitte (mit ihren Koordinaten), „angeklickt“; „Im Bild wählen …“ nimmt den
  nächsten Klick in die Nut, die Stelle der Mittellinie daneben. Eine gewählte Stelle gilt für
  jede Lage (`nut_bahn._lagen_bei`: Helix um P, Bögen nach B, im Schnellvorschub zurück, Bögen
  nach A). Der Vorschlag (`vorschlag_bei`): längs der Mittellinie das Material im Kreis des
  Fräsers über dem Grund – liegt eine Stelle unter 80 % der Enden (eine Bohrung, eine Tasche),
  dort; sonst wie bisher abwechselnd an den Enden. Im Kreis der ganzen Helix fiel eine Bohrung
  Ø 10 unter dem Ø 12 nicht ins Gewicht (gefunden im Test). Die Operation merkt sich die Stellen
  („Eintauchstellen“, je Nut der Name ihrer ersten Wand und der Anteil). Die Vollnut beginnt ihre
  Rampe am Ende, das der Stelle am nächsten liegt (`test_nut`, `szenario_nut_eintauchen`).
- **Fertig, wenn:** In Manuels Klotz die Helix der Nut an einer angeklickten Stelle in der Mitte
  eintaucht, in jeder Lage dort, und die Nut im Prüffenster ohne Rest fertig ist.

### 12.9 Vorbohren, wo das Räumen ins Volle eintaucht (P-2026-10-25-37)

Manuel, 2026-10-25, Frage 4: „wenn in dem magazin ein passender bohrer vorhanden ist kann man doch
vorbohren ... kein problem .. zumidnest sollte man es erfragen“ – „bei egal welchem teil immer
wenn man eintauchen muss ists gut wenn vorgebohrt ist oder?“

- **Wo:** Das Räumen merkt sich jede Stelle, an der es ins volle Material eintaucht – Helix oder
  Rampe der Ringe, die Helix des Adaptiv-Kerns um ihre Mitte (`Raeumbahn.eintauchen`: x, y, z der
  Lage). `raeumen.vorbohr_stellen` legt Stellen näher als 1 mm zusammen, je Stelle die tiefste
  Lage.
- **Der Bohrer:** im Magazin der Maschine (ohne Magazin aus der Werkzeugverwaltung), mit
  Schnittwerten, Ø zwischen dem Fräser und 1,6 mal ihm (größer passte er nicht in den Kreis der
  Helix); am liebsten 0,5 mm größer als der Fräser, dann der kleinste (`_vorbohrer`).
- **Im Assistenten:** im Räumen der Haken „Vorbohren, wo es ins Volle eintaucht“, vorbelegt an;
  ohne Bohrer grau mit „Kein Bohrer Ø … bis … im Magazin“. Die Vorschau rechnet das Räumen einmal
  ohne, bohrt an den Stellen (im Materialstand der volle Durchmesser bis zur Tiefe) und rechnet
  es mit den Löchern noch einmal; der Text sagt „Vorgebohrt: 1 Loch Ø 13, 16 tief, etwa 0,2 min“
  und ob das Räumen dort senkrecht eintaucht (die Ringe) oder die Helix des Adaptiv-Kerns nur noch
  den Ring um das Loch nimmt (der Kern braucht seinen Kreis von 1,8 R frei und fährt sie weiter).
- **Angelegt:** vor dem Räumen FreeCADs „Bohren“ an den Stellen (Locations), je Tiefe eine
  Operation, die Spitze darunter („Drill Tip“), Hübe ab 3 × D (`bohren.an_stellen_anlegen`); das
  Räumen rechnet danach mit den Löchern im Materialstand.
- **Gemessen:** geschlossene Tasche 40 × 30 × 15, Fräser Ø 12, Bohrer Ø 13 (`test_raeumen`):
  Ringe 3-mal ins Volle → 0-mal; `szenario` im Assistenten: „Vorbohren T5“ vor „Räumen T1“, G81
  an der Stelle der Helix.
- **Fehlt der Bohrer (P-2026-10-25-38/-39):** unter dem Räumen die Zeile „Zum Vorbohren fehlt ein
  Bohrer Ø … bis … im Magazin.“ mit dem Knopf „Bohrer Ø … anlegen und vorbohren“ (HSS, 118°,
  Richtwerte, ins Magazin).
- **Die Nut (P-2026-10-25-40):** Jede geschlossene gerade Nut meldet, wo sie eintaucht (am Ende
  oder an der gewählten Stelle, die Vollnut am Ende) und wie groß das Loch sein darf: so breit
  wie die Nut ohne Aufmaß, bis 1 mm schmaler, die Vollnut so groß wie der Fräser
  (`nut_bahn.loch_masse`). Haken „Vorbohren, wo die Nut eintaucht“ (vorbelegt an); je Loch der
  größte Bohrer aus dem Magazin (Ø Fräser bis doppelt so groß), der hineinpasst – verschieden
  breite Nuten bekommen verschiedene Bohrer, je Bohrer ein „Bohren“. Ist laut Materialstand an der
  Stelle bis zum Grund nichts mehr, taucht die Nut je Lage senkrecht ins Loch, unten einmal rundum
  (der Rest um das Loch), dann die Bögen in beide Richtungen; die Vollnut geradeaus ans Ende
  (`_gebohrte_lagen`). An `test_nut`: Nut 16 breit (Bohrer Ø 15) und Vollnut 12,4 (Ø 12):
  48 Bögen hinab → 0.
- **Der Materialstand kannte keine Löcher (P-2026-10-25-41):** Die Form eines spitzen Werkzeugs
  (Bohrer) begann nach dem kleinen Aufmaß des Materialstands (`_grosszuegig`) erst neben der
  Achse – die Zelle in der Mitte jedes Lochs blieb in voller Höhe stehen. `Form.mit_aufmass`
  rollt jetzt auch über die Spitze.
- **Bohrer und Kegelsenker anlegen, wenn sie fehlen (P-2026-10-25-45 bis -47):** An Manuels
  Taster-Teilen (Kopien, „Alles aus dieser Aufspannung“) blieb „Anlegen“ gesperrt oder Bohrungen
  ohne Bahn: Ø 4,2 und Ø 3,2 kleiner als jeder Fräser, kein Bohrer dafür; Senkungen ohne
  Kegelsenker. Unter „Bohrung fräsen“ steht dann „Für Face29, Face31, Face32 fehlt in der
  Werkzeugverwaltung ein Bohrer“ mit „Bohrer Ø 3,2 anlegen“ – für alle Bohrungen, in die sein
  Fräser nicht kommt (durchgehend oder mit 118°-Spitze), je Durchmesser ein Bohrer
  (`_fehlende_bohrer`); danach schlägt der Assistent die Haken neu vor, „Bohren“ übernimmt sie.
  Unter „Nicht fertig“ statt nur „Werkzeugverwaltung …“ der Knopf „Kegelsenker 90° Ø 6,3
  anlegen“: der kleinste aus der Reihe DIN 335 C (Ø 6,3 … 31), der die Senkung abdeckt und dessen
  Spitze in die Bohrung passt (`KEGELSENKER_REIHE`, `_senker_fuer`); „Senken“ hakt sich an. An
  vier Teilen: Klemmung (Ø 4,2), Federhalter und Stifthalter (Ø 3,2, Senkung Ø 4 → Ø 6,3),
  Messspitzenhalter (Senkung Ø 7,2 → Ø 8,3) – überall „Anlegen“ frei, alle Operationen mit Bahn.
- **„Bohren“ mit mehreren Bohrern; die Spitze der Sackbohrung (P-2026-10-25-49):** Dieselben Teile
  umgedreht (die Oberseite im Schraubstock): Am Federhalter Ø 3,2 durchgehend und Ø 6,5 als
  Sackbohrung mit 140°-Spitze, am Messspitzenhalter Ø 8,5 und Ø 2,5 mit 140°. „Bohren“ hatte genau
  einen Bohrer – die anderen blieben rot bei „Bohrung fräsen“. Jetzt bohrt „Bohren“ dazu, was sein
  Bohrer nicht bohrt, aber ein anderer des Blocks, wenn der Fräser von „Bohrung fräsen“ nicht
  hineinkommt (`_nebenbohrer`; wo er hineinkommt, bleibt es beim Wettbewerb) – je Bohrer eine
  Operation, im Text „– dazu T5: 3 Bohrungen“; der Hauptbohrer ist der, der mit den anderen die
  meisten bohrt. Der Knopf „Bohrer … anlegen“ nimmt die Spitze der Sackbohrung („Ø 6,5 140°“, ab
  130° als VHM), ein Bohrer gilt nur als da, wenn auch seine Spitze passt (`bohren.kann`). Im
  Wettbewerb zählen die Bohrungen, die „Bohrung fräsen“ dem Bohrer lässt, als nicht erreicht –
  sonst war es „9 % schneller“, weil es die Ø 2,5 liegen ließ, und sie bekamen keine Operation.
- **Senkung bis Ø 31 (P-2026-10-25-50):** Eine Kegelfläche über einer Bohrung, oben größer als
  der größte Kegelsenker nach DIN 335 (Ø 31), ist keine Senkung, sondern die Fase am Rand einer
  großen Bohrung oder Ansenkung (`senken.SENKUNG_HOECHSTENS`). An Manuels Auflage (umgedreht)
  hieß es „Für die Senkung Ø 61 fehlt ein Kegelsenker 90° ab Ø 61“ – die 0,5-mm-Fase an der
  Ø-60-Ansenkung; jetzt steht sie bei „Ohne die Fasen …“ und „Fasen dazu“ bietet sie an.

**Vorbohren und der Morph in der Tasche (P-2026-11-12-04).** Ohne feste Variante nimmt das Räumen
in der Tasche 40 × 30 × 15 den Morph: Helix um die Mitte, dann die Spirale nach außen. Bis 0.365
stand als Eintauchstelle der Anfang der Helix auf ihrem Kreis (5,4 mm neben der Mitte) – dort wurde
gebohrt –, und mit dem Loch im Materialstand fiel der Morph weg (`_ueberall_bis`); der
Adaptiv-Kern fuhr seine Helix durch das Loch, die Rampe blieb (gemessen 2,1 statt 1,6 min mit Bohren
und Wechseln). Jetzt:

- `_Lage.eintauch_ort`: Für die Helix des Morphs meldet `Raeumbahn.eintauchen` ihre Mitte.
- `_loch_im_material`: Fehlt dem Material über der Tasche nur ein rundes Loch bis auf den Grund,
  bleibt der Morph (`_flaeche`) und nimmt das Loch als Mitte (`_ringe_morph_tasche(…, loch)`).
- Passt der Fräser hinein (Loch mindestens so groß wie er, in der Mitte höchstens der Saum des
  Rasters unter der Stirn): senkrecht hinab (`_Lage.hinab_im_freien`), keine Helix; die Spirale
  beginnt in der Mitte. Wie weit die ersten Ringe hinausrücken, sagt wie immer der Eingriff; weil
  der Fräser im Loch das Material fast ganz umschlingt, fahren sie mit gesenktem Vorschub
  (`_gebremst`). Ist das Loch kleiner als der Fräser: die Helix um das Loch.
- Gemessen (Ø 12, ae 1,5, Bohrer Ø 13; Bild
  [vorbohren_morph_im_loch.png](bilder/vorschlaege/vorbohren_morph_im_loch.png)): ap 25 in einer
  Lage 0,89 → 0,99 min (scharfe Ecken) bzw. 1,03 → 0,94 min (Ecken R 6,5); in drei Lagen 2,35 →
  2,93 bzw. 2,78 → 2,79 min – je 0 Rampen, 0-mal ins Volle, die Last hält. Schneller wird es durch
  das Loch nicht (die Helix räumt ihren Kreis selbst, mit vollem Vorschub); es schont die
  Stirnschneiden. Der Ring an der Wand fährt mit Loch gebremst – die Spirale lässt ihm mehr; offen.
- Der Prüfstand zählt die „Breite im Eingriff“ ohne den Vorschubanteil: an den engen Ringen meldet
  er 3,3 ae über 85 mm, obwohl `last()` mit dem gesenkten Vorschub hält. Offen: den Anteil dort
  mitzählen.

## 13. Manuels Testteil für die 3-Achs-Fräse (W-013, 2026-10-02)

Manuel: „dies ist ein testteil .. für fräsmaschinen ... 3 achs... das muss sinnvoll bearbeitet
werden auch mit mehreren arbeitsschritten“ – `beispiele/testteil_3achs_fraese.FCStd`. Das Teil
ist ab jetzt der Maßstab für den ganzen Weg im Assistenten „Bearbeitung“: nicht eine Strategie
allein, sondern die Folge.

### 13.1 Das Teil

Ein PartDesign-Körper, 100 × 100 × 32:

- die **Platte** 100 × 100 × 10 (Oberseite z 10, 65 cm²);
- darauf die **Insel**, 12 hoch (z 10 … 22, 22,5 cm² oben): ein Umriss aus vier Geraden und drei
  Bögen – außen R 12 und R 21,5, innen R 16,4 –, etwa von x −33 bis 37 und y −30 bis 32,5;
- auf der Insel hinten links die **obere Stufe**, 10 hoch (z 22 … 32, 5,4 cm² oben); links und
  hinten gehen ihre Wände mit denen der Insel 22 hoch durch;
- in der oberen Stufe eine **dreieckige Tasche**, 5 tief (Boden z 27, 1,7 cm²), eine Ecke R 6,
  zwei spitz; zwischen Tasche und Außenwand bleiben an zwei Stellen nur 1,4 und 1,7 mm;
- in der Insel eine **Kugelmulde** Ø 25, 12,5 tief (FreeCAD führt sie als Torus mit R 0,01).

```
 y  50 ┌───────────────────────────────────────────────┐
       │                 Platte  z 10                  │
  32,5 │      ┌──────────────┬───────────╮             │
       │      │ obere Stufe ╱             ╲  innen     │
       │      │ z 32  ◣    ╱    Insel      ╲  R 16     │
       │      │  Tasche   ╱     z 22        │          │
    10 │      ├────────╮_╱                  │ R 21,5   │
       │      │        ╭───────╮            │          │
     0 │      │        │ Mulde │           ╱           │
       │       ╲       ╰─Ø 25──╯         ╱             │
   −28 │         ╲___R 12_____________╱                │
   −50 └───────────────────────────────────────────────┘
      x −50   −33        0      12        37          50
```

### 13.2 So würde man es fräsen

Rohteil 102 × 102 × 34 (1 mm rundum, die Vorgabe des Assistenten), Nullpunkt Mitte oben; aus der
Werkzeugkiste der Szenarien: T1 VHM Ø 12 (ae 1,5, ap 25), T3 VHM Ø 6, T5 Kugel Ø 8, T6 Fase 90°.

1. **Außen um die Insel** bis auf die Platte: schruppen, 23 tief in einer Lage (ap 25, Schneide
   26), von außen kreisend bis an den Umriss, Aufmaß 0,3 – das meiste Volumen (150 von 199 cm³).
2. **Die Insel oben** (z 22): schruppen, 11 tief, vom Umriss der Insel nach innen bis an die obere
   Stufe; über der Mulde gleich mit.
3. **Die obere Stufe oben** (z 32): 1 mm plan – nur über ihr, nicht über dem ganzen Rohteil.
4. **Die Tasche:** mit einem Fräser, der hineinpasst (Ø 6) – räumen, dann die Wand schlichten.
5. **Die Mulde:** 3D-Schruppen mit dem Ø 12, 3D-Schlichten mit der Kugel.
6. **Wände schlichten:** der Umriss der Insel, die obere Stufe.
7. **Kanten entgraten.**

Die Zielzeit des Schruppens mit dem Ø 12 (Abschnitt 12.3): **8 min** – 199 cm³, im Mittel
18,4 mm tief.

### 13.3 Was der Assistent daraus macht (gemessen, 0.123.0, FreeCAD 1.1.4)

Alle Flächen angeklickt – die vier ebenen, die Mulde, alle Wände:

| Operation | Zeit | Befund |
| --- | ---: | --- |
| Räumen T1 (3 Flächen) | 26,3 min · 3,4 × Ziel | 60-mal abgehoben, 14 % des Vorschubwegs in der Luft, Last bis 3,9 ae |
| Kontur T1 (3 Konturen) | 0,7 min | fährt auch in die Tasche, die niemand geräumt hat |
| 3D-Schruppen T1 | 0,7 min | 11-mal abgehoben |
| 3D-Schlichten T5 | 1,6 min | – |
| **zusammen** | **29,3 min** | im Prüffenster „0,00 … 12,00 mm“; in den spitzen Ecken der Tasche bleiben 5 mm |

Wo die 26 min des Räumens bleiben – jede Fläche für sich, vom Rohteil her:

| Fläche | Zeit | Was dort geschieht |
| --- | ---: | --- |
| obere Stufe oben (z 32) | 9,5 min | 1 mm über das **ganze** Rohteil, mit ae 1,5 |
| Insel oben (z 22) | 9,8 min | 11 mm über alles außerhalb der oberen Stufe – auch außen, wo danach noch 12 mm tiefer gefräst wird |
| Platte (z 10) | 7,2 min | außen um die Insel, 23 mm – der einzige Schritt, der so nötig ist |
| Taschenboden (z 27) | 10,7 min | B-006: 43 Ringe und 29 Rampen rund um die Insel statt in der Tasche (in den 26 min nicht mehr enthalten) |

### 13.4 Befunde

- **B-006 Die Tasche räumt außerhalb ihrer Wände.** In einer Tasche gilt als erlaubt, wo das
  Teil nicht höher liegt als die Lage – auch neben der Insel, auf der die Tasche sitzt.
  *Soll:* nur in ihrer Kontur. *Fertig, wenn:* der Taschenboden am Testteil allein nicht mehr um
  die Insel fährt. **Behoben:** P-2026-10-02-79, 0.123.1 – in einer Tasche sind nur die Knoten
  in ihrer Kontur erlaubt (`raeumen_bahn._im_vieleck`). Am Testteil sagt das Räumen des
  Taschenbodens mit dem Ø 12 jetzt, dass der Fräser nicht hineinpasst (weiter mit B-007); über
  die vier Flächen 26 statt 37 min.
- **B-007 Eine Tasche, in die der Fräser nicht passt, fällt still aus.** Der Ø 12 passt mit
  Aufmaß nicht in die dreieckige Tasche; das Räumen lässt sie aus und sagt „3 Flächen“. Die
  Kontur nimmt an, das Räumen habe sie geräumt („nur das Aufmaß an den Wänden: die Tasche räumt
  das Räumen“), und fährt dort ins Volle; in den spitzen Ecken bleibt Material. *Soll:* Der
  Assistent sagt, welche Fläche der Fräser nicht kann, und schlägt dafür den größten Fräser der
  Werkzeugkiste vor, der hineinpasst – als eigene Operation danach (Schritt T3 unten).
  **Zur Hälfte behoben:** P-2026-10-02-81, 0.124.1 – das Räumen nennt die Tasche
  (`Raeumbahn.ausgelassen`; im Fenster „… In die Tasche Face26 passt der Ø 12 nicht – sie
  bleibt stehen.“), und die Kontur behauptet nicht mehr, das Räumen habe sie geräumt: Sie sieht
  im Materialstand selbst nach und fährt an den geräumten Wänden einmal beim Aufmaß ab, dann das
  Schlichten. Nachgemessen: „Ins Volle“ fuhr sie auch vorher nicht – ihr Schlichtgang geht in
  der Tasche über die Rampe hinab (3°), das begrenzt den Querschnitt. Offen bleibt T3: der
  kleinere Fräser für die Tasche.
- **B-008 Prüffenster: 12 mm „Rest“ auf einer Linie in der Mulde.** Die Naht der Mulde liegt
  genau auf einer Zeile des Rasters (y 0); ein Knoten genau auf einer Kante des Netzes zählt
  nicht, also sieht der Vergleich dort bis auf die Unterseite des Teils. Gefräst ist die Mulde
  richtig (auf 0,02 mm). *Soll:* Ein Knoten auf einer Kante zählt, wenn beide Seiten dieselbe
  Höhe haben.
  **Behoben:** P-2026-10-02-86, 0.125.3 – nachgemessen war es nicht die Naht: zwei einzelne
  Zellen, deren Mitte 0,007 und 0,0001 mm neben einer Wand liegt, zählten mit der ganzen
  Wandhöhe. So dicht an einer Kante darf es jetzt bis zur höheren Fläche stehen
  (`restmaterial.teilhoehen_kanten`). Am Testteil bleiben 5 mm in den zwei spitzen Ecken der Tasche.
- **B-009 „… hat „Planfräsen“ schon weggenommen“**, obwohl Räumen angehakt ist: Die Zeile unter
  „3D-Schruppen“ stammt aus dem Wettbewerb und wird nicht neu gerechnet, wenn der Haken wechselt.

  **Behoben:** P-2026-10-02-87, 0.125.4 – nach dem Wettbewerb rechnet jeder Block neu, dessen
  Materialstand sich geändert hat (`_block_rechnen`).

- **B-010 Die Kontur fährt an der Stufenwand Rampen statt eines Bogens.** Beim Ansehen der
  Bahn (2026-10-03, Nacht): Die Stufenwand bei z 22 bekam drei Läufe mit je 194 mm Rampe (3°,
  hin und her längs der 54-mm-Wand) statt des tangentialen Bogens aus der Luft – 1,77 min für
  die Kontur. Zwei Ursachen: (1) Die Höhe einer Wand galt für ihre ganze Unterkante
  (`Kontur.z_oben` = die höchste Wand der Kette; die Rückwand des Testteils ist eine Fläche,
  über der Insel 22, unter der Stufe 32) – neben der Inselkante schien überall eine 32 hohe Wand
  zu stehen; (2) das Ein- und Ausfahren musste zu jeder Wand mehr Abstand halten als die Bahn an
  ihrem Ende selbst hat (der Versatz einer offenen Wand liegt an der Ecke zur nächsten Wand ein
  paar Hundertstel näher). **Behoben:** P-2026-10-03-34 – die Höhe je Stelle der Unterkante
  (`_wandkanten`: eine senkrechte Gerade durch die Wand, in Stücke gleicher Höhe geteilt;
  `Kontur.wandkanten`), und der Abstand des Einfahrens höchstens der Abstand der Bahnenden
  (`_lauf`). Kontur am Testteil 1,07 statt 1,77 min, die Stufenwand aus der Luft mit Bogen.
  Nach dem Räumen fährt die Kontur jede Wand zweimal – einmal „beim Aufmaß“, dann das
  Schlichten; die erste Runde nimmt dort nichts (Insel: 290 mm, Stufe: 92 mm). **So gewollt**
  (nachgelesen 2026-10-04 nachts): Manuel wollte die Runde ausdrücklich („fahr die Kontur
  zumindest einmal auf 0,3 einfach an der Kontur ab“, `kontur_bahn`, Kopf) – einen Rand
  schmaler als das Raster sieht der Materialstand nicht; so nimmt das Schlichten nie mehr als
  das Aufmaß. Bleibt.

### 13.5 Schritte (je ein Patch)

- **T1 Räumen über mehrere Höhen: die tiefste Fläche zuerst, jede Stelle einmal.** Heute räumt
  jede Fläche von oben her alles, was über ihr steht – auch dort, wo eine tiefere Fläche danach
  noch einmal hinfährt. *Soll:* die tiefste Fläche zuerst, in so wenigen Lagen, wie Zustellung
  und Schneide erlauben; jede höhere danach nur, wo noch Material steht (der Materialstand der
  Flächen davor, in derselben Bahn), in Ringen vom Rand dessen her, was noch steht – außen in
  der Luft beginnend, wie am Rohteil. *Fertig, wenn:* das Räumen der vier Höhen am Testteil
  höchstens 1,5 × Ziel braucht (12 min statt 26), ohne Rest und ohne Schnitt ins Teil.
  **Gebaut:** P-2026-10-02-80, 0.124.0.
  - `raeumen_bahn.planen`: die offenen Flächen von unten nach oben, danach die Taschen von oben
    nach unten (eine Tasche in einer Fläche beginnt an ihrer Oberkante, wie bisher – vor der
    Fläche um sie begänne sie am Rohteil, in mehr Lagen, und die Ringe der Fläche rissen über
    dem Loch ab).
  - `_Material`: das Rohteil (oder der Stand vor der Operation) als Höhenfeld, abgetragen um
    jede Fläche, sobald sie geplant ist; die nächste rechnet darauf wie auf dem Materialstand
    von W-012 – Lagen ab dem höchsten Material, Ringe nur, wo ihre Stirn Material trifft.
  - `_Feld._tiefe_vom_material`: Die Ringe „vom Rohteil her“ beginnen am Rand dessen, was noch
    steht – der erste R − ae daneben in der Luft –, wenn der Fräser dorthin von außen durch die
    Luft kommt. Ein Loch im Material (eine schon gefräste Nut) beginnt keine Ringe; steht das
    Rohteil noch ganz, bleibt es beim Rechteck mit Bögen.
  - Am Testteil: **12,4 statt 26,3 min** (1,59 × Ziel), 3 Lagen, 75 Ringe – außen um die Insel
    6,2 m Vorschub in einer Lage 23 tief, die Insel oben 2,6 m (vorher 8,8), die obere Stufe 1,0 m
    (vorher 8,5); der ganze Job 15 statt 29 min. Im Quader ohne Rest, nirgends ins Teil
    (`tests/test_testteil.py`, `tests/test_raeumen.py` (f), `szenario_testteil`).
  - **Noch nicht erreicht:** die 1,5 × Ziel. Es fehlen die dünne Lage oben (T2: 1,1 min für
    1 mm) und T1b.
- **T1b Ringe, die nichts mehr schneiden, fallen weg.** Die Ringe vom Rand her laufen weiter,
  bis die Mitte des Fräsers die Mitte des Materials erreicht – die letzten drei, vier schneiden
  nichts mehr, weil der Ring davor mit dem Radius schon alles genommen hat (am Klotz und am
  Testteil die grauen Ringe in der Mitte). *Fertig, wenn:* kein Ring ganz in der Luft fährt.
  **Gebaut:** P-2026-10-02-88, 0.125.5 – ein Ring fährt nur, wenn seine Stirn noch Rohteil trifft
  (`_Lage._schneidet`). Streifen 100 × 20: 8 statt 11 Ringe, 2,18 statt 2,78 min; am Testteil
  12,38 statt 12,45 min.
- **T2 Die dünne Lage oben mit dem Einsatz „Planen“.** **Gebaut:** P-2026-10-02-93, 0.128.0 –
  ohne den Einsatz: Eine Lage bis 0,1 D (bahn.DUENN) nimmt das Räumen mit ae = R und dem
  Vorschubanteil, bei dem der Span so dick bleibt wie mit dem ae des Einsatzes
  (`bahn.spanausgleich`, Ø 12 mit ae 1,5: 0,66 – der Einsatz „Planen“ des Standardfräsers fährt
  0,70). Das geht ohne neue Eigenschaft an der Operation und für jeden Fräser. Die Zielzeit
  rechnet dünne Stellen genauso (`zielzeit.ziel`), die Last misst sie gegen ihr ae
  (`Raeumbahn.breit`). Block 60 × 40, 1 mm: 1,0 statt 2,7 min; Testteil: 10,3 statt 10,7 min.
  1 mm Tiefe mit ae 1,5 ist verschenkt: Hat
  der Fräser einen Einsatz für kleine Tiefen (der Ø 12: ae 8,4 bis ap 1,2), nimmt eine Lage, die
  so dünn ist, dessen Zeilenabstand. *Fertig, wenn:* die obere Stufe oben in unter 0,3 min plan
  ist.
- **T3 Was der Fräser nicht kann, bekommt der nächste** (B-007): je Fläche und Kontur der
  größte Fräser, der hineinpasst; der Assistent legt dafür eigene Operationen an und sagt es in
  einem Satz. *Fertig, wenn:* die Tasche am Testteil mit dem Ø 6 geräumt und geschlichtet ist
  und die Kontur des Ø 12 nicht mehr hineinfährt.
  **Gebaut:** P-2026-10-02-82, 0.125.0 – ein neuer Block „Rest räumen“ gleich unter „Räumen“:

  ```
   ☑ Räumen        → 3 Flächen: 3 Lagen, 75 Ringe, etwa 12 min · 1,59 × Ziel …
                     In die Tasche Face26 passt der Ø 12 nicht – die räumt „Rest räumen“ mit T3.
   ☑ Rest räumen   → 1 Lage, 2 Ringe, etwa 1 min
   ☑ Kontur        → 3 Konturen: 3 Lagen, 3 Bahnen, etwa 1 min – nur das Aufmaß an den Wänden …
   ☑ Restmaterial  → 1 Stelle, 1 Lage, etwa 1 min
  ```

  - Er wird möglich, wenn das Räumen eine Tasche auslässt und ein kleinerer Fräser der
    Werkzeugverwaltung hineinpasst; vorgewählt ist der größte, der passt (mit der Vorschau
    probiert, vom größten her), der Haken ist gesetzt, solange ihn niemand von Hand wegnimmt.
    Sonst steht er unter „Passt nicht zur Auswahl“.
  - Er räumt nur die ausgelassenen Taschen, auf dem Materialstand nach dem Räumen, und wird eine
    eigene Operation gleich danach („Räumen T3“).
  - Fährt die Kontur die Wände einer solchen Tasche, bekommt „Restmaterial“ den Haken dazu – der
    Fräser der Kontur kommt dort nicht überall hin.
  - Am Testteil: sechs Arbeitsschritte mit drei Werkzeugen – Räumen T1, Räumen T3, Kontur T1,
    Restmaterial T3, 3D-Schruppen T1, 3D-Schlichten T5 –, zusammen 15 min; in der Tasche bleiben
    nur die beiden spitzen Ecken mit dem Radius des Ø 6 stehen (7 % ihres Bodens; vorher 29 %).
  - **Nicht so gebaut wie beschrieben:** Die Kontur des Ø 12 fährt weiter in die Tasche – dort,
    wo er ohne Aufmaß hineinpasst –, und „Restmaterial“ nimmt mit dem Ø 6, was er nicht
    erreicht. Zwei Fräser an einer Wand statt einem: einfacher, aber mit einem Absatz, wo sie
    sich treffen. Je Kontur ein eigener Fräser wäre ein zweiter Kontur-Block; offen, bis Manuel
    es so will. *Entschieden (Manuel, 2026-10-03: „wenn dieser 0,0005 mm ist, definitiv zu
    vernachlässigen … wenn das mehr ist, jede Kontur eigenen Fräser“), gemessen am Testteil
    (P-2026-10-03-20; Job über den Assistenten wie `szenario_testteil`, die Bahnen von Kontur
    T1 und Restmaterial T3 gegen 1 097 Punkte am Umriss der Tasche in drei Höhen):* Wo beide
    die Wand erreichen (314 Punkte), bleibt 0,0000 mm stehen – es gibt keinen Absatz. Mehr als
    geometrisch nötig bleibt nirgends (verglichen mit dem Umriss, 3 mm nach innen und zurück:
    nur in den spitzen Ecken bis 3 mm, wohin ein Ø 6 nicht kommt); ins Teil höchstens
    0,0097 mm (T3, die Toleranz der Bahn). Es bleibt bei zwei Fräsern an einer Wand.
- **T4 Wände schlichten, ohne sie einzeln anzuklicken:** der Block „Schlichten danach“
  (Abschnitt 12.4, Option A – entschieden).
  **Gebaut:** P-2026-10-02-90, 0.127.0 (Abschnitt 12.4).
- **T5 Weniger abheben, die Last halten:** Abschnitt 12.1 (Frage 6) – Adaptiv als Variante, die
  schnellste, die die Last hält; Ecken und Spalte in Bögen.
  **Gebaut:** P-2026-10-02-89, 0.126.0 – `raeumen_bahn`: die Variante „adaptiv“ (FreeCADs
  `area.Adaptive2d` mit Vielecken aus dem Raster des Planers; Einstieg von außen in der Luft,
  in der Tasche über eine Helix; zurück unten durchs Freie mit dreifachem Vorschub; danach
  der genaue Ring an der Wand, auf den der Fräser gleitend einschwenkt). `planen` misst die
  Last jeder Variante der Reihe nach (`last`: Querschnitt je mm Weg ÷ ae · Lagentiefe) und
  nimmt die schnellste, die sie hält (kurz höchstens 1,7 ae, über 1,25 ae höchstens eine
  Fräserbreite am Stück); hält keine, die mit der kleinsten Last, und der Assistent sagt es.
  Vorgabe „ringe“: nur die Ringe, ohne Blick auf die Last.
  Gemessen: Testteil 10,7 statt 12,4 min, 5-mal statt 56-mal abgehoben, Last bis 1,4 statt
  5 ae; Zapfen 2,43 statt 2,70; Klotz 9,0 statt 9,7; Platte 33,3 statt 33,9. In Taschen
  gewinnt adaptiv, weil die Ringe in den Ecken bis 4,1 ae greifen – und braucht länger
  (40 × 30: 1,49 statt 0,88 min; offen: T5d, Ecken in Bögen). In einer Nut, kaum breiter als
  der Fräser, hält keine Variante die Last – dort fräst weiter die Nut in Bögen.
  Der Kern rechnet bei gleicher Eingabe nicht immer dieselbe Bahn (±1,5 % Zeit); in einer
  Sitzung bleibt sein Ergebnis je Eingabe gemerkt.
- **T5d Taschen: Ringe, die die Last halten – gelassen** (2026-10-03, nach zwei Anläufen, wie
  im Nachtplan verabredet). Befund an der Tasche 40 × 30 (Ø 12, ae 1,5, 10 tief): Die Ringe mit
  D-Versatz brauchen 0,88 min, greifen aber bis 4,1 ae – nicht in den Ecken der Tasche, sondern
  an den scharfen Ecken der kleinen inneren Ringe (je weiter innen, desto spitzer das Rechteck);
  adaptiv hält die Last und braucht 1,49 min. *Anlauf 1:* Ringe vom Kern der Tasche nach außen
  (Kern = die Zellen, die am weitesten von der Wand liegen; Abstand geodätisch im Raster →
  achteckige Ringe), außen vom genauen Ring an der Wand begrenzt: 1,44 min, Last 3,2 ae – hält
  nicht und ist nicht schneller als adaptiv. Große Tasche 100 × 60: 3,75 statt 2,58 min, Last
  2,7 statt 4,4. *Anlauf 2:* dasselbe mit euklidischem Abstand (Ringe wie ein Stadion, ohne
  Ecken) – der Prototyp ist am Speicher gescheitert (`_abstand_bis` mit `weit = 1e9`), nicht
  wiederholt. *Wer es wieder aufnimmt:* der Stadion-Ring ist der richtige Ansatz gegen die
  Ecken; die Zeit gewinnt er nur, wenn er den Kern in einer Helix öffnet und die Ringe
  spiralig ohne Absetzen verbindet (wie der Morph), sonst bleibt adaptiv vorn. Bis dahin: In
  Taschen gewinnt adaptiv – das hält die Last, Manuels Vorgabe.
- **T5e Überlast vermeiden statt nur melden** (Manuel, 2026-10-04: „Ja mach das so oder wenn es
  nur ein kurzes Stück ist nur diesen einen Bereich neu aufteilen“).
  **Gebaut:** P-2026-10-04-33, 0.172.0 – `raeumen_bahn.planen`: Hält keine Variante die Last,
  wird jede, die schneller wäre, feiner gerechnet – die Ringe nur dort, wo sie sie sprengen
  (zwischen zwei Ringe Teilstücke, 2/3/4 Schritte statt einem: `_teilstuecke`), der Adaptiv-Kern
  auf engen Flächen mit 0,7 und 0,5 × seinem Schritt (`ADAPTIV_ENGER`) –, und zuletzt mit
  gesenktem Vorschub in den Sätzen, die sie sprengen (`_gebremst`: je Satz bis auf 1,25 ae,
  höchstens auf 0,3 × F; der Anteil steht im Programm als F). Es gewinnt die schnellste, die so
  hält. Dazu zwei Fehler im Adaptiv-Kern behoben: In einer geschlossenen Tasche vom Rohteil aus
  bekam er kein Material (das Raster liegt ganz darin, die Höhenlinie schloss sich nie – jetzt
  endet das Material am Rand des Rasters), und findet er mit der Helix 0,8 R keinen Anfang,
  versucht er 0,5 R (`ADAPTIV_HELIX_ENG`). Am Testteil, dreieckige Tasche mit dem Ø 6: vorher
  Ringe bis 4,5 ae mit Warnung; adaptiv sprengt sie jetzt nur noch in der spitzen Ecke (2,3 ae,
  gleich wie eng er rechnet); gewählt die Ringe mit 29 gebremsten Sätzen (bis 0,3 × F) – Last
  1,49 ae, 0,27 min (adaptiv 0,34). Der Assistent sagt am Testteil beim „Rest räumen“ „an 27
  Sätzen langsamer (bis 30 % Vorschub)“. **Zurückgelegt (Manuels Bild, 2026-10-04):** den Bereich, der für die Ringe zu viel
  hat, erst mit D-Bahnen wie in der Nut von der offenen Seite abräumen, bis die Ringe passen.
  An seiner Skizze nachgebaut (Rohteil 120 × 70, Insel 60 × 30, Ø 12, ae 1,5; Untergrenze
  5,0 min): adaptiv 6,29 min und hält die Last, Stiche 7,95, Ringe vom Rohteil 6,91 (bis 2,75
  ae), Ringe um die Insel 8,95 (bis 3,9 ae, an den Rohteilkanten); D-Bahnen geschätzt 6,2 min.
  Ohne Vorgabe nimmt das Addon dort adaptiv – Manuel: „adaptiv: 6,29 min, hält die Last << ??
  dann das ?“. Wieder aufnehmen, wenn ein Teil kommt, an dem Ringe gewinnen und an einer
  offenen Seite überlasten.
- **Fertig, wenn (W-013):** der Assistent am Testteil – alle Flächen angeklickt – einen Job
  anlegt, der im Prüffenster ein Teil ohne Rest ergibt (bis auf Ecken, in die kein Fräser der
  Kiste kommt; die nennt er), das Schruppen höchstens 1,5 × Ziel braucht und keine Bahn die Last
  überschreitet.

### 13.6 Nachgemessen am 2026-11-12 (0.363.1, Wochen-Build 27.1 vom 11.11.)

Der Weg „Bearbeitung“ in Schritten am Testteil, auf der Beispiel-3-Achs-Fräse abgefahren
(`abfahren.Abfahrt`), dazu je Operation die Luft im Arbeitsvorschub (Materialstand davor, Satz für
Satz) und die Breite im Eingriff je 0,5 mm Weg (Volumen ÷ Weg ÷ Tiefe, über 5 mm gemittelt):

| | Zeit | Arbeitsvorschub | davon Luft | Befund |
| --- | ---: | ---: | ---: | --- |
| Räumen T1 | 9,82 min | 8 229 mm | 902 mm (11 %) | 875 mm davon am Aufmaß der Wand entlang (Material im Umkreis R + 1) |
| Räumen T3 | 0,20 min | 104 mm | 11 mm | |
| Kontur T1 | 0,41 min | 283 mm | 82 mm (29 %) | |
| 3D-Schruppen T1 | 0,78 min | 495 mm | 120 mm (24 %) | neun Lagen über der Mulde: je 9 mm Schnitt in der Nische, dann 47 mm im Freivorschub quer und zurück |
| Bohrung fräsen T1 | 0,47 min | 380 mm | **313 mm (82 %)** | die Helix begann am Rohteil, 13 mm über dem Material – *behoben, P-2026-11-12-01: nachgemessen 0,23 min, 170 mm, zusammen 13,47 min* |
| Restmaterial T3 | 0,08 min | 32 mm | 11 mm | |
| 3D-Schlichten T5 | 1,26 min | 712 mm | 0 mm | |
| **zusammen** | **13,70 min** | | | 4 Werkzeugwechsel je 10 s |

- **Wo die Zeit liegt:** Räumen T1 ist 72 % des Programms und fährt auf 72 % seines Wegs zwischen
  0,75 und 1,1 ae, auf 12 % unter 0,5 ae (der erste Ring je Höhe am Aufmaß der Wand entlang, der
  letzte vor der Wand). Die Bahn liegt damit nah an dem, was ae · ap · vf hergibt; schneller wird es
  am Testteil nur mit anderen Schnittwerten oder einem Fräser mit mehr Zeitspanvolumen.
- **Vorschub nach Spandicke – nicht gebaut:** Stiege der Vorschub dort, wo weniger als ae anliegt,
  so weit, dass die Spandicke gleich bleibt (wie `bahn.spanausgleich`, höchstens × 2), wären es am
  Räumen T1 rechnerisch 56 s von 9,2 min; vorsichtig gezählt (nur unter 0,5 ae, die Streuung des
  Rasters nicht mitgenommen) rund 30 s. Das ist an diesem Teil kein Hebel (Manuel, 2026-10-25, zu einer Frage
  über 0,9 min: „who cares about 0.9 min“). Wieder ansehen an Teilen mit Taschen, wo der Adaptiv-Kern den Eingriff
  nicht hält (Wirkungsgrad „tasche/raeumen“ 0,59).
- **Luft am Aufmaß der Wand – nicht gebaut:** Die 875 mm fahren neben dem Aufmaß her, ohne zu
  schneiden; `freiwege` lässt sie langsam, weil im Umkreis R + 1 Material steht. Mit doppeltem
  Vorschub wären es 30 s. Gleiches Urteil.
- **Sätze:** Räumen T1 schrieb 19 623 Sätze von im Mittel 0,51 mm (931 kB), das 3D-Schlichten 3 040
  von 0,25 mm – *behoben im Programm, P-2026-11-12-02* (Spezifikation Steuerung, Abschnitt 34).
- **Zacken:** Die Ringe des 3D-Schruppens in der Mulde und des Räumens mit T3 in der dreieckigen
  Tasche laufen in Treppen von 0,5 mm (323 von 454 bzw. 131 von 181 Sätzen mit einer Ecke ab 15°),
  ebenso der Gang des Adaptiv-Kerns an der schrägen Stufenwand. Das Aufmaß an der Wand schwankt
  dort um eine halbe Zelle. Offen – es gehört in die Bahn (die Grenze des Gesperrten aus dem
  Höhenfeld statt aus der Zellenmaske), nicht ins Programm.
- **Zacken im 3D-Schruppen – behoben (2026-11-13, `camaddon/ringgrenze.py`):** Der Ring an der
  Wand kommt nicht mehr aus der Zellenmaske. Wo die Linie zwischen erlaubten und gesperrten Knoten
  eine Kante des Rasters kreuzt, sucht `Nachrechner.grenze` die Stelle mit der Hüllfläche selbst
  (dieselbe Rechnung wie an den Knoten, durch Halbieren auf 0,005 mm, immer die letzte erlaubte
  Stelle), rückt 0,015 mm ins Freie, fasst in Geraden und Bögen (0,01 mm daneben) und rechnet den
  fertigen Ring alle 0,2 mm noch einmal gegen das Netz nach. Hält eine Stelle nicht, rechnet die
  ganze Lage wie bisher aus dem Raster. Die Ringe davor folgen dem Abstand zu diesen Punkten statt
  zu den Zellen, ebenfalls in Bögen gefasst. Wege quer an diesen Ring heran (Einschwenken, kurze
  Wege, Eingänge) werden dicht nachgerechnet, wo das Raster sie gesperrt sähe. Abschaltbar:
  `schruppen3d_bahn.GENAUE_GRENZE`.
  Gemessen mit demselben Skript vorher (0.365.2) und nachher, Jobkopie des Testteils,
  Materialstand der gespeicherten Bahnen davor, Nebenrechner aus; Abstand Fräser–Teil als
  Zylinder gegen eine Punktwolke des Teils (0,08 mm) alle 0,1 mm am Wandring, Aufmaß 0,3 mm:

  | 3D-Schruppen T1, Mulde | vorher | nachher |
  | --- | ---: | ---: |
  | Sätze im Vorschub | 447 | 295 |
  | davon mit Ecke ab 15° | 332 | 78 |
  | Wandring: Sätze / Ecken ab 15° / Bögen | 237 / 219 / 0 | 127 / 12 / 45 |
  | Wandring: Abstand Fräser–Teil | 0,64 … 1,19 mm (Streuung 0,11) | 0,34 … 0,36 mm (Streuung 0,003) |
  | kleinster Abstand über alle Sätze (alle 0,25 mm) | 0,348 mm | 0,339 mm |
  | Zeit (bahn.zeit) | 1,33 min | 1,29 min |
  | Prüfstand: Rest / Einschnitt / Abtrag im Eilgang | 0 / 0 / 0 | 0 / 0 / 0 |
  | Prüfstand: Halte | 412 | 158 |
  | Eingriff (Mindesttiefe 0,5 statt 1 mm, die Zwischenlagen sind 0,97 mm) | 7,9 ae, 28 mm über 1,25 ae | 8,3 ae, 30 mm über 1,25 ae |
  | Rechenzeit | 1,5 s | 3,3 s |

  Der Ring in der Mulde ist jetzt ein Kreis (Bild:
  `docs/bilder/vorschlaege/zacken_mulde_vorher_nachher.png`). Mit der üblichen
  Mindesttiefe 1 mm zeigt der Prüfstand nachher „Eingriff bis 0,0 ae“ – kein Fenster erreicht
  1 mm Tiefe; mit 0,5 mm gemessen ist der Eingriff wie vorher. Kein Satz kommt näher als das
  Aufmaß. An der Kuppel aus `test_schruppen3d.py`: 5,40 min, senkrecht 0,324 … 1,367 mm über der
  Fläche, Rechenzeit 2,7 s.
  **Beim Übernehmen nachgearbeitet (0.368.0, 2026-11-13):**
  - *Nur im Raster der fertigen Bahn* (`GENAU_BIS_RASTER` 0,5 mm): Im Raster der Vorschau (1 mm)
    hielt die genaue Grenze auf keiner Lage (Gegenprüfer: 19 von 19 zurück) und kostete nur
    Rechenzeit (0,5 → 2,0 s und 0,6 → 4,3 s).
  - *Über dem ganzen Teil keine Grenze:* Eine Lage, auf der nichts gesperrt ist (B-029), hat
    keine – sie rechnet wie bisher.
  - *Der Rand an der Wand zählt als Material* (`RAND_ZAEHLT`): Auf einer Zwischenlage galt als
    Material, was die Stirn des Rings **aus dem Raster** träfe. Der Ring an der genauen Grenze
    reicht 0,3 … 0,8 mm weiter – er fiel aus, wo nur noch dieser Rand stand. Jetzt zählt, was
    seine Stirn trifft (Abstand zur genauen Grenze, wieder eine Zelle weniger). Gemessen an zwei
    Kuppeln R 12 mit 5,2 mm Tal (`test_restschruppen.py`), Ø 12 dann Rest mit Ø 6, Rohteil über
    dem Teil mit Aufmaß nach beiden Bahnen:

    | | Ø 12 | danach steht | Rest Ø 6 | danach steht | größter Rest im Tal |
    | --- | ---: | ---: | ---: | ---: | ---: |
    | Raster (bis 0.367.4) | 4,14 min | 1073 mm³ | 0,26 min | 944 mm³ | 2,91 mm |
    | genaue Grenze | 4,10 min | 735 mm³ | 0,31 min | 644 mm³ | 3,15 mm |
    | genaue Grenze, Rand zählt | 4,30 min | 661 mm³ | 0,45 min | 553 mm³ | 2,21 mm |

    An der Mulde des Testteils ändert es nichts (1,2925 min, Wandring 0,34 … 0,36 mm – dieselben
    Zahlen wie in der Tabelle oben, auf dem zusammengeführten Stand nachgemessen).
  - *Die Rampe beginnt am Material:* Weiß die Lage, wo das Material längs der Rampe endet
    (3D-Schruppen als Rest oder mit Materialstand, `_Lage3D._rampe_ab`), beginnt die Rampe dort
    statt an der vorigen Lage – im Tal rampte der Ø 6 sonst 3 mm in der Luft (0,68 → 0,45 min).
    Ohne Materialstand ist beides dasselbe.

  **Die spitze Ecke der Tasche (Räumen T3) – behoben (2026-11-13, `raeumen_bahn._genau`):** Der
  genaue Ring aus der Kontur (`inselringe`) fiel in `_genau` durch, weil der Ring aus dem Raster
  die Ecken (60°) abschneidet und dort bis 1,60 mm von ihm abliegt (erlaubt 2 · 0,5 + 0,25 =
  1,25 mm). Jetzt gilt er an der Wand einer Tasche trotzdem, wenn (a) umgekehrt der Ring aus dem
  Raster überall höchstens 1,25 mm vom genauen liegt – weicht er irgendwo aus, steht dort etwas,
  das nicht zur Kontur gehört – und (b) der ganze genaue Ring, alle 0,2 mm gegen das Netz
  nachgerechnet, hält (`_Nachpruefen`: dieselbe Rechnung wie das Raster, an der Stelle selbst,
  mit einem Fräser, der um die Toleranz des Netzes + 0,02 mm kleiner ist als Radius + Aufmaß –
  sonst fiele der Ring an der eigenen Wand durch). Auch die Wege auf ihn (kurz quer,
  Einschwenken) werden dann dicht nachgerechnet. Ein Hindernis, das mehr als 0,04 mm ins Aufmaß
  ragt (ein Brett über der Ecke, ein Stift), lässt (b) scheitern – dann gilt wie bisher der Ring
  aus dem Raster (`test_raeumen.py` (k)). Umgekehrt bewusst geduldet: Ein fremdes Hindernis, das
  bis 0,04 mm (plus die Toleranz des Netzes) ins Aufmaß ragt, erkennt (b) nicht – der Fräser
  kommt ihm dann bis auf Aufmaß − 0,04 mm nahe (Gegenfall Sims 0,03 mm: 0,27 statt 0,30 mm,
  ohne Einschnitt). Abschaltbar: `raeumen_bahn.GENAU_ECKE`.

  (b) fragt nur, ob der Fräser dorthin darf, nicht, wie viel er dort nimmt. Der erste Umbau fuhr
  deshalb in schmale Stellen, die das Raster stehen ließ – eine Nut, kaum breiter als 2 R +
  2 · Aufmaß, einen solchen Spalt zwischen Insel und Wand – und schnitt dort in voller Breite
  (Gegenfälle des Zweiflers, Ø 6, ae 0,6: Nut 6,7 breit 8,8 mm voll, Eingriff 5,8 → 10,0 ae;
  Nut 7,2 9,3 mm, 4,5 → 10,2 ae; Spalt 7,0 im Dreieck 40° 7,4 mm). Deshalb gilt der genaue Ring
  nur, wenn außerdem jede Stelle, die weiter als 1,25 mm vom Ring aus dem Raster liegt,
  (c) höchstens 1,25 mm ÷ sin(halber Eckwinkel) von einer scharfen Ecke des genauen Rings liegt
  (`GENAU_ECKE_MASS` 1,0 – gemessen: Ecken 20 … 70° höchstens 0,41, Nut 4,4, Spalt 2,3) und
  (d) dort nach dem Ring aus dem Raster höchstens 75 % der Stirn über Ungeschnittenem stehen
  (`GENAU_MATERIAL` – Ecke 20° 0,62, 40° 0,43, 60° 0,33; Nut und Spalt 1,0). Sonst gilt wie in
  0.368.0 der Ring aus dem Raster: Nut 6,7 / 7,2 und Spalt 7,0 jetzt wieder voll 0 mm, Eingriff
  5,8 / 4,5 / 5,4 ae wie in 0.368.0 (`test_raeumen.py` (k) prüft die Nut 6,7).

  Eine kurze Nut (bis etwa 4 mm lang) bestand (c) und (d) noch: Ihr Ende sind zwei Knicke von 90°,
  die als „Ecken“ zählten (zweite Runde des Zweiflers: Nut 6,9 breit und 3,5 lang 2,6 mm in voller
  Breite, 10,3 statt 5,8 ae; drei solche Nuten 7,75 mm – über der Grenze des Prüfstands). Darum
  zählt für (c) nur eine Ecke der Tasche: Der Ring knickt dort in seinem Umlaufsinn, der Eckwinkel
  ist höchstens 100° (`GENAU_ECKWINKEL`), und im Umkreis von 0,35 · Radius (`GENAU_ECKE_ALLEIN`)
  liegt kein weiterer Knick im Umlaufsinn. Danach rechnen alle Nut-Gegenfälle (lang, kurz, drei in
  einer Reihe, spitz zulaufend) Zahl für Zahl wie 0.368.0; die Ecken 20°/40°/60°, die
  rechteckige Tasche in der Insel (90°) und der Zahn behalten den Ring bei 0,30 mm, mit demselben
  Vollschnitt wie in 0.368.0 (`gegen4.py`, `h2_neu.json` bei Manuel unter
  `~/freecad_cam/wip/strategien/tasche/gegen/`; `test_raeumen.py` (k) prüft die kurze Nut).

  Was in den Ecken bleibt (Gegenfälle, Dreieck 40 mm, Ø 6, ae 0,6): Die Zeit steigt um 5 … 25 %
  (e20 0,194 → 0,241, e40 0,537 → 0,616, e60 0,808 → 0,905 min), weil der Ring an der Wand die
  Ecke jetzt ausräumt (Volumen e40 1989 → 2306 mm³). Die „längere Last über 1,25 ae“
  (e40 27 → 54 mm, e20 9,6 → 27 mm) ist zum größten Teil eine Eigenheit des Prüfstands: Er wertet
  eine lange Gerade als ein Stück, die Last an der Ecke an ihrem Ende gilt dann für ihre ganze
  Länge (am Schenkel 26 mm). Mit Geraden in Stücken ≤ 0,5 mm gemessen ist sie in e20, e40, e60
  und der Nut 6,5 vorher und nachher gleich lang (17,9 / 37,5 / 55,0 / 34,0 mm); echt mehr wird
  sie nur in e20 adaptiv (6,5 → 8,4 mm). Echt mehr wird der Eingriff in der Ecke: e20 adaptiv
  6,9 → 9,4 ae (1,98 mm voll), Nut 6,5 (Ecken 90°) 6,1 → 7,2 ae, und e20 schneidet so gemessen
  6,2 → 8,2 mm in voller Breite (die schmale Spitze ist eine Nut). Begrenzen ließe sich das nur
  mit Ringen davor, die der Ecke schrittweise folgen (alle genau statt aus dem Raster) – ein
  größerer Umbau, nicht gemacht.
  Gemessen mit `messen2.py` an der Jobkopie, 0.368.0 und nachher:

  | Räumen T3, dreieckige Tasche | 0.368.0 | nachher |
  | --- | ---: | ---: |
  | Ring an der Wand: Abstand Fräser–Wand | 0,72 … 1,19 mm (Streuung 0,10) | 0,2995 … 0,300 mm |
  | Sätze im Vorschub / Ecken ab 15° | 181 / 132 | 187 / 136 |
  | abgetragen (Prüfstand) | 530 mm³ | 701 mm³ |
  | Zeit (Untergrenze des Prüfstands) | 0,1875 min (0,16) | 0,2536 min (0,22) |
  | Rest / Einschnitt / Abtrag im Eilgang / Rampen | 0 / 0 / 0 / 1 | 0 / 0 / 0 / 1 |
  | Eingriff | bis 5,5 ae, 15 mm über 1,25 ae | gleich |

  Die Zeit steigt, weil der Ring an der Wand jetzt die 0,4 … 0,9 mm nimmt, die vorher stehen
  blieben (171 mm³ mehr, 26 mm mehr Weg, in den Ecken mit der Last auf 0,3 × Vorschub gebremst).
  Die Ecken ab 15° kommen vom Ring aus dem Raster davor (er bleibt, damit der Schritt auf den
  genauen nicht größer als ae wird) – der Ring an der Wand selbst hat 6 Sätze. Die Mulde ist
  unverändert (1,2945 min, Wandring 0,34 … 0,36 mm, auf 0.368.0 und nachher gleich).
  **Noch offen:** Der Ring davor könnte statt aus dem Raster der genaue um ae weiter innen sein
  (dann ohne Treppen); die Morph-Spirale in der Tasche (`_ringe_morph_tasche`) prüft ihren Ring
  an der Wand weiter nur gegen das Raster. Nicht angefasst: der Gang des Adaptiv-Kerns an der
  schrägen Stufenwand.

Die Messwerkzeuge liegen bei Manuel in `~/freecad_cam/wip/pruefhelfer/` (`luft.py`,
`last_verlauf.py`, `last_bild.py`), der gespeicherte Job in `~/freecad_cam/wip/strategien/`.

### 13.7 Suche nach besseren und neuen Strategien (2026-11-12)

Manuel, 2026-11-12: „schau das du alles verbessern kannst was geht und auch vll bessere Strategien
findest und Strategien suchst die es noch nicht gibt!!“. Fünf Sucher (Bestand des Addons, käufliche
CAM-Systeme, Forschung, eigene Ideen aus Sicht des Zerspaners, Durchsicht der Fenster), 51
Kandidaten, zusammengeführt auf 18, von drei Blickwinkeln bewertet (Zerspaner, Umsetzbarkeit,
messbarer Nutzen; je 0–10). Die ganze Liste mit Urteilen und „erster Schritt“ liegt bei Manuel in
`~/freecad_cam/wip/strategien/rangliste_2026-11-12.json`, die Messungen mit Skripten und
Gegenrechnung in den Ordnern daneben.

| Punkte | Kandidat | Stand |
| ---: | --- | --- |
| 25 | Der Große schält in Ringen von außen, der Kleine nur den Rest | gemessen → Frage 2 |
| 25 | Was rund ist, wird gedreht – Hüllkontur vordrehen (CLX550) | gemessen → Frage 3 |
| 24 | Zwei gleiche Schlichtschnitte, dazwischen misst der Taster | → Frage 1 |
| 22 | Einfahren durch ein Loch, das das Teil ohnehin hat | gemessen: kein Zeitgewinn, keine Frage |
| 18 | Werkzeug bleibt drin: Folge über alle Ebenen nach Wechsel-, Schwenk- und Eilgangzeit | gemessen: lohnt nicht (≈ 1 %), keine Frage |
| 17 | Vorschub je Satz nach wirklicher Spandicke | am Testteil gemessen (13.6): klein |
| 17 | Skelett-Spirale für lange Taschen und Taschen mit Insel | offen (nur Forschung) |
| 16 | Innenecken entlasten (ausbohren, ausstechen, vorschälen) | Ausbohren gemessen: lohnt nicht, keine Frage |
| 16 | Hinter der Kante: Ringnut, T-Nut, rückwärts senken mit dem Scheibenfräser | Ringnut in Bohrungen gebaut („Ringnut fräsen“, 13.8); Außennut, T-Nut, rückwärts senken offen |
| 16 | Rohteil antasten, Planlagen nach Messwert | offen |
| 15 | Drehzahl nach wirksamem Ø der Kugel | gemessen: lohnt nicht (die Teile sind steil), keine Frage |
| ≤ 15 | kurz gespannt zuerst; Tonne an der 5-Achs; Gratkarte; Schneidenkonto; Abschnitt für Abschnitt fertig; dünne Wand gestützt; Ratter-Probeschnitt | offen |

**Gemessen (je Kandidat ein Rechner, danach ein zweiter, der die Zahlen auf anderem Weg nachrechnet):**

- **Planfräser in Ringen (Manuels Platte 200 × 200, 20 mm ab, Zapfen Ø 20):** alles Ø 12 33,4 min;
  Plan 50 in Zeilen 24,6 + Wechsel + Ø 12 Rest 1,4 = 26,1 min; Plan 50 mit dem Räumen „rohteil“
  27,3 + Wechsel + Rest 0,8 = 28,3 min; Untergrenze mit ae 35: 11,9 min. Die Ringe des Räumens
  taugen für den Messerkopf so nicht: ae höchstens R (25 statt 35), Quadratringe überlappen
  (24 m Vorschub statt 16), 8 Rampen am Kreisring um den Zapfen, am Zapfen 0,7 mm Luft nur mit
  45°-Platten. Eigene Ringe (ae bis 0,7 D, Einrollbogen, zusammenhängend, ohne Rampe) sind nicht
  gebaut und nicht gemessen – Frage 2.
- **Nebenbefund Planfräsen:** Die Zeilen des Plan 50 tauchten an der Platte 20-mal senkrecht ins
  Material (je Lage links und rechts neben dem Zapfen, `_einfahrt` mit `nachbar`: unter der Stirn
  steht der Streifen ae – beim Messerkopf 35 von 50 mm). *Behoben, P-2026-11-12-05:* Wo es
  zwischen zwei Zeilen in der Tiefe nicht hinübergeht (`vierachs_bahn._geteilt`), beginnt das Stück
  der nächsten Zeile an dem Ende, das in der Luft liegt (`planfraesen_bahn._von_der_luft`) – an
  der Platte 0-mal ins Material, 23,7 statt 24,6 min (Form T2) bzw. 24,0 statt 25,0 (Scheibe 25);
  Bild [planfraesen_zeilen_aus_der_luft.png](bilder/vorschlaege/planfraesen_zeilen_aus_der_luft.png).
  Liegen beide Enden eines Stücks im Rohteil (zwischen zwei Inseln), bleibt es beim Eintauchen
  neben der Zeile davor oder der Helix.
- **Gegenprüfung des Planfräsens (P-2026-11-13-01, 0.366.1)** – ein zweiter Prüfer hat die Änderung
  nachgestellt und vier Dinge gefunden, alle behoben:
  - *Halbkreis im umgekehrten Raster (alt, seit 2026-10-01):* Beginnt die Lage am Ende in der Luft,
    läuft das Raster umgekehrt; `_schritt` rechnete den Durchgangspunkt des Halbkreises mit der
    Richtung in Stellen statt in mm – der Bogen schwenkte zurück über die Zeilen statt hinaus. An
    einer Platte mit Wand links und Zapfen neben dem Zeilenende fuhr der Ø 50 so 11,7 mm in den
    Zapfen (Achse 23,3 statt 35 mm entfernt). Jetzt 35,11 mm.
  - *„In der Luft“ heißt: die Mitte der Stirn neben dem Rohteil* – nicht mehr: die Stirn berührt
    es nicht. Steht das Rohteil über die Fläche (Manuels Platte mit 6 mm Zugabe), berührte die Stirn
    es am Zeilenende noch, nichts wurde umgedreht: wieder 20 Eintauchungen. Jetzt 0, 23,7 statt
    24,7 min. Dasselbe Kriterium wählt das Startende der Lage (`_ebene`): Mit 1 mm Zugabe begann
    sie bisher an der Wand mit der Helix im Material, obwohl das andere Ende frei ist (Grundfall
    der Prüfdatei: 1,76 statt 1,94 min).
  - *Fahrten über mehrere Zeilen:* Beginnt die erste Zeile im Material und endet neben dem Rohteil,
    fährt sie für sich aus der Luft, der Rest beginnt als eigene Fahrt am freien Ende.
  - *Die Richtungswahl zählt das Eintauchen:* Zuerst die Richtung, in der nirgends senkrecht ins
    Material getaucht wird, dann die schnellere (nicht bei „nur im Gleichlauf“). An zwei Zapfen
    nebeneinander gewann sonst die Richtung, in der das Stück zwischen ihnen bleibt – 12-mal 5 mm
    senkrecht mit dem Ø 32 für 0,2 min.
  Manuels Platte ohne Zugabe: unverändert 23,98 min (Scheibe 25).
- **Planfräser an Manuels Platte – drei Wege gemessen und gegengerechnet (2026-11-13, Frage 2):**
  Die 23,7 min der Zeilen zerlegt: Schnitt 14,4 + 1,7 (halber Vorschub beim Austritt), **Luft hinter
  dem Rohteil im halben Vorschub 3,5**, Halbkreise in der Luft im Vorschub 1,5, Überlauf vorn 0,6,
  Eintauchen in der Luft 0,4, Eilgang 1,3. Prototypen (nur in `~/freecad_cam/wip/strategien/plan_ringe/`):
  - *Zeilen nur im Gleichlauf, abwechselnd von beiden Seiten, Abheben über der Kante, sechs Zeilen:*
    15,4 min, mit Wechsel und Ø 12 für den Rest 17,2 – keine Regel verletzt, alle Zeilen Gleichlauf.
  - *Ringe von außen (drei Ringe, R-3-Einrollbogen, Ecken mit 2,5 mm Überlauf):* 14,7 / 15,8 min; in
    der Kerbe um den Zapfen 0,6 m Gegenlauf (ganz im Gleichlauf 15,4 / 16,4). Nur für diese Platte.
  - *Spirale (Morph Quadrat → Kreis um den Zapfen):* 20,8 / 21,7 min – 17 % des Wegs Luft auf dem
    Kreis um den Zapfen.
  **Entschieden (Manuel, 2026-11-13, auf Frage 2: „1. ok“) und gebaut (P-2026-11-13-08, 0.367.0):**
  Im Assistenten hat das Planfräsen einen neuen Haken „Zeilen von beiden Seiten, wo es schneller
  ist“, angehakt (`Planwerte.beidseitig`, Eigenschaft `VonBeidenSeiten`; alte Operationen
  haben sie nicht und fahren wie bisher). Der Haken „nur im Gleichlauf (abheben, von vorne)“ vom
  2026-10-02 bleibt daneben, aus. Was der neue tut (`planfraesen_bahn._von_beiden_seiten`):
  - Sind beide Seiten quer offen und liegt jede Zeile an beiden Enden in der Luft: die Zeilen
    abwechselnd von beiden Seiten nach innen, die von der einen Seite hin, die von der anderen her
    (beides Gleichlauf), je Stück aus der Luft, am Ende abheben (außer auf der letzten Lage: dort
    läuft der Fräser ganz von der Fläche). Eine Zeile, die eine Insel teilt, kommt möglichst
    spät; ihre Stücke kommen je aus der Luft.
  - So wenige Zeilen, wie es geht: Die äußeren greifen bis ae ins Rohteil, der ebene Teil der
    Stirn überragt den Rand nur noch um mindestens 1 mm (`UEBERSTAND`) statt um 0,2 Ø.
  - Sonst (eine Wand quer oder am Zeilenende, Materialstand mit Lücken): alles wie ohne den Haken,
    auch die Zahl der Zeilen – hin und her, oder mit dem anderen Haken alle in einer Richtung.
    (Erst war es ein Haken für beides, vorbelegt an: Vor einer Wand fuhr das Planfräsen dann die
    langsame Folge „abheben, von vorne“ und verlor im Assistenten gegen das Räumen –
    `szenario_bearbeitung` zeigte es. Darum zwei Haken.)
  - Nur wo es schneller ist als ohne den Haken (`planen` rechnet beides): Mit dem Ø 12 und ae 1,5
    (50 Zeilen am Block 60 × 40) kostet das Abheben je Zeile mehr, als es bringt – 3,20 statt
    2,28 min; dort bleibt es bei hin und her. Der Gewinn kommt über die Zeilenzahl des großen
    Planfräsers.
  - Der halbe Vorschub beim Austritt bleibt in jeder Lage (die Nebenfrage dazu blieb ohne Antwort –
    es bleibt, wie es war).
  Manuels Platte mit dem Plan 50: 17,7 min (hin und her 20,1; der Prototyp kam mit Austritt nur in
  der letzten Lage und Eilgang knapp über dem Material auf 15,4). Mit einer ganz ebenen Scheibe
  R 25 braucht es in beiden Folgen sieben Zeilen – dort bringt die Folge keine Zeit, nur den
  Gleichlauf. Die Ringe von außen sind nicht gebaut.
  *Gleich gebaut (P-2026-11-13-03, 0.366.3), weil es nur Luft war:* Der halbe Vorschub gilt bis die
  Mitte an der Kante des Rohteils steht; der Überlauf dahinter und der Halbkreis zur nächsten Zeile
  (wenn der ganze Fräser neben dem Rohteil steht) fahren mit `planfraesen_bahn.SCHNELL` = 3 × F.
  Platte mit dem Plan 50: 23,7 → 20,1 min; mit dem Ø 12 (Prüfstand) 35,2 → 33,2; Absatz 2,15 → 1,80.
  Der Prüfstand zählt nach, dass im Schnellvorschub nichts abgetragen wird.
  Nebenbefund für den Prüfstand: Auf Bogensehnen von 0,5 mm maß er mit der 45°-Fase des Plan 50 die
  Tiefe zu klein und die „Breite im Eingriff“ zu groß (2,4 statt 1,7 ae; „voll“ an Stellen mit 0,96 ae).
  *Behoben (P-2026-11-13-04):* Die Tiefe eines Stücks ist jetzt das höchste Material, das fiel, minus
  dem tiefsten neuen Grund (vorher: das größte Absenken einer Zelle – bei Fase und Kugel nur Vorschub ×
  Steigung). Eine Zeile mit 30 mm im Eingriff misst mit Stücken von 5 / 0,5 / 0,2 mm gleich: Plan 50
  25,2 mm (eben 24 + Fase), Scheibe 30,5 mm.
- **Sicherheitsprüfung Nut und 3D-Schlichten (P-2026-11-13-09, 0.367.1):**
  - *Nut, offenes Ende:* Hinter dem Ende wurde 0,5 mm weit geprüft, draußen hinab und die Bögen
    reichen aber 2 R + `FREI_VOR`. `nut_bahn._frei_bis` misst am Teil, wie weit dort Luft ist
    (`Nut.frei_a/frei_b`); steht die Gegenwand näher, gilt das Ende als geschlossen, näher als der
    Radius der Nut: „zu nah für den Fräser“.
  - *Bogennut:* Ein Eilgang längs der Nut wird wie der Vorschub auf den Bogen gelegt (5°-Sehnen) –
    als Gerade lief er über die Mitte, wo „knapp über der Nut“ nicht gilt.
  - *3D-Schlichten, niedrige Wand:* `_ecken` rechnet auch dort genau, wo ein nicht gewählter Knoten
    höher liegt als ein gewählter (bisher nur bei Sprüngen über `STUFE` = 5 mm); Spirale und
    „entlang der Fläche“ rechnen mit `STUFE` wie die Zeilen.
  - *Lücken in der Zeile:* nur noch durchfahren, wenn die Hüllfläche darin nicht nach unten knickt
    (`LUECKE_KNICK` 0,04 mm je Stelle).
  - *Torusfräser:* Zeilenabstand aus der Eckrundung (`_gewoelbt`): R 3 / r 1 bei Grathöhe 0,01
    0,28 statt 4,28 mm; die Kuppel dauert damit 1,9 statt 0,12 min – und wird fertig.
- **Gegenprüfung „Bohrung fräsen beginnt am Material“ (0.364.0 → 0.366.1):** Der Rand um Bohrung
  und Helix war zu knapp (eine Zelle, für `oben` keine): Eilgang 9 mm tief durch das Wandaufmaß
  einer Tasche 0,1 mm neben der Bohrung, 18,5 mm an der Wand eines Vorlochs im Körper-Rohteil
  entlang (der Materialstand zieht dessen Rand ein), und eine Bohrung mit 0,3 mm Aufmaß im Vorloch
  fiel ohne Meldung weg. Jetzt zwei Zellen Rand für beide Höhen (`bohrung_bahn.material_oben`);
  steht im Kreis der Bohrung nichts mehr, wird die Wand trotzdem geschlichtet. Am Testteil
  unverändert (die Bohrung liegt frei in der Insel).
- **Gegenprüfung „Vorbohren trifft die Mitte“ (0.365.1 → 0.366.1):** „Vorgebohrt“ hing an der
  Schwelle des Einfahrens, die mit ae wächst (bei ae 6: 77 % der Stirn) – der Ø 12 tauchte
  senkrecht in ein Loch Ø 11,4, bei ae 6 in eines mit Ø 8. Jetzt: der Lochradius aus dem Abstand
  zum nächsten Knoten mit Material, und unter der Stirn höchstens ein Ring von einer halben Zelle
  (Anteil Raster ÷ R). Sonst die Helix um das Loch.
- **Drei weitere Kandidaten gemessen und gegengerechnet, alle „lohnt nicht“ – keine Frage:**
  - *Werkzeug bleibt drin (Folge über alle Ebenen):* Der Schwenkteil ist schon nach Werkzeug
    sortiert (1 Wechsel). Am Geist 9 → 1 Wechsel, dafür 6 → 11 Schwenks: 73 s von 116 min (1,1 %)
    bei 10 s Wechselzeit – und nur, wenn die Maschine ein M6 mit dem Werkzeug, das schon steckt,
    überspringt (das Programm schreibt vor jeder Operation „T M6“).
  - *Ecken ausbohren (dreieckige Tasche, T3):* Die Bremsen kosten heute 0,03 min (20 tief: 0,05) –
    mehr ist nicht zu holen. Ein Ø 3 in den Spitzen ändert nichts (29 gebremste Sätze vorher und
    nachher, sie liegen um die Mitte); bremsfrei nur mit Ø 6 in den Spitzen und Ø 11,4 in der
    R-6-Ecke: 0,73 statt 0,27 min. Standzeit und Maß in der Ecke sind nicht gemessen.
  - *Drehzahl nach wirksamem Ø der Kugel:* Mulde (Neigung im Median 57°) und Geist (79°) schneiden
    fast überall schon mit vollem Ø. Obergrenze mit eigener Drehzahl je Satz: Mulde 1,35 → 1,25
    min, Geist 43,5 → 43,2; mit 2–3 Zonen und 1,5 s Hochlauf langsamer als heute.
  - Nebenbefund am Geist: Das Schruppen in den Ebenen A90 C±90 trägt 1 bzw. 0 mm³ ab – 0,9 + 0,4
    min fast reine Luft (offen: solche Operationen nicht anlegen).
- **Zwischenlagen am Geist gemessen (2026-11-13, Frage 4):** 3D-Schruppen von oben (STL, Ø 12, ap 25,
  ae 1,5, Aufmaß 0,3; `~/freecad_cam/wip/strategien/geist_luft/messen.py`, je Ringart über einen Haken
  in `_Lage.ring`, Abtrag im Quader 0,5 mm): 4 Hauptlagen + 69 Zwischenlagen, 48,9 min, Untergrenze 7,3
  (15 %), Eilgang 60 m, 3000 Halte. Die Hauptlagen fahren 8,2 m für 220 cm³, die Zwischenlagen 19,2 m
  für 26 cm³ (28 % davon ohne Abtrag). Grund: Sie laufen von oben nach unten, jede nimmt eine 1 mm
  dünne Scheibe über die ganze Breite, die über der Hauptlage noch steht (oben 41 mm) – mehrere Ringe
  je Lage. An den steilen Wänden des Geists rückt die Wand je mm Höhe nur 0,2 … 0,9 mm ein.

  | Zwischenlagen | Zeit | Lagen | Weg Zwischenlagen | über dem Aufmaß bleibt (senkrecht gemessen) |
  | --- | ---: | ---: | ---: | ---: |
  | 1 mm von oben (heute) | 48,9 min | 4 + 69 | 19,2 m | 5,3 cm³ |
  | 2 mm | 33,0 min | 4 + 35 | 9,6 m | 6,3 cm³ |
  | 3 mm | 26,9 min | 4 + 21 | 5,9 m | 7,6 cm³ |
  | 5 mm | 24,5 min | 4 + 15 | 4,2 m | 9,0 cm³ |
  | keine | 17,2 min | 4 + 0 | – | 26,4 cm³ |
  | Vorversuch: 1 mm von unten nach oben | 23,7 min | 4 + 36 | 3,2 m | 9,8 cm³ |

  Der Vorversuch (nur die Reihenfolge in `_lagen` gedreht, `vorige` = Oberkante der Hauptlage) zeigt
  die Richtung: Jede Zwischenlage ist dann ein schmaler Streifen mit voller Schneide. Er lässt aber zu
  viel stehen, weil ein Streifen schmaler als eine Zelle an der Wand nicht als Material zählt (die
  Regel „eine Zelle weniger“ in `_schruppen`; 33 von 69 Lagen fielen aus). Das fertige Programm des
  Assistenten (mit Schnellvorschub im Freien) braucht für dieselbe Bahn rund 35 min: 29 min Schnitt,
  442 Abheber, 40 m Eilgang. Nichts gebaut – erst Manuels Antwort auf Frage 4.
  **Gebaut (Antwort „a“, Abschnitt 4.2 „Zwischenlagen von unten“), gemessen mit denselben
  Skripten (`~/freecad_cam/wip/strategien/geist_luft/bau/`: kegel.py, messen.py, mulde.py;
  alt = Haken aus):**

  | Fall | alt (von oben) | neu (von unten) |
  | --- | ---: | ---: |
  | Geist: Zeit, Lagen | 48,9 min, 4 + 69 | 31,1 min, 4 + 46 |
  | Geist: Weg der Zwischenlagen | 19,2 m | 9,3 m |
  | Geist: über dem Aufmaß (senkrecht), p90 / p99 | 5,30 cm³, 4,04 / 11,3 mm | 5,62 cm³, 4,12 / 11,4 mm |
  | Geist: Prüfstand | Eintauchen 7, Einschnitt 0 | Eintauchen 7, Einschnitt 0 |
  | Kegelstumpf 65°: Zeit, Lagen | 12,76 min, 2 + 26 | 10,20 min, 2 + 14 |
  | Kegel: Rest senkrecht Mittel / p90 / max | 0,59 / 0,75 / 1,55 mm | 0,73 / 1,06 / 1,15 mm |
  | Kuppel (test_schruppen3d) | 5,40 min | 4,93 min |
  | Kuppel, nur darüber | 3,20 min | 2,73 min |
  | Schale, Schale + 5 mm (Höhlung) | 1,15 / 2,68 min | gleich (von oben) |
  | Mulde des Testteils (Materialstand) | 1,2945 min | gleich (von oben) |
  | Zwei Kuppeln, Spalt öffnet sich über der Hauptlage | 3,48 min, 3,3 ae | gleich (von oben) |

  Die Stufe bleibt am Kegel unter 1 mm waagrecht (Lagen alle 1,9 mm statt 1 mm), darum p90 1,06
  statt 0,75. Vor den Ausnahmen gemessen: Geist 29,4 min (5,42 cm³) – der Abschnitt mit einer
  Höhlung läuft jetzt von oben; Mulde mit „von unten“ 1,32 min, 948 Halte, Eingriff 3,6 ae. Offen:
  im Abschnitt mit Höhlung nur die Höhlung von oben, den Rest von unten (am Geist 29,4 statt
  31,1 min – braucht eine zweite Lagenfolge je Abschnitt, nicht gebaut); der Materialstand mit
  einer Treppe, die ihn kennt; steile Wand 85°: 7,57 statt 7,15 min bei kleinerem Rest (3,20 statt
  4,26 cm³ über dem Aufmaß).

  **Nacharbeit nach dem Gegenprüfer (`_RUECKFALL`, `_spalt`; Skripte in
  `~/freecad_cam/wip/strategien/geist_luft/bau2/` und `gegen/`):** Ohne genaue Grenze (Raster
  der Operation 0,75 / 1,0) nichts mehr im Eilgang und nie öfter senkrecht als von oben:

  | Fall (von unten) | vorher | jetzt | von oben |
  | --- | ---: | ---: | ---: |
  | Flache Kuppel, Raster 1,0 | 7,51 min, 2,4 mm³ Eilgang, 5 senkrecht | 6,83 min, 0, 0 | 8,11 min, 0, 0 |
  | Flache Kuppel, Raster 0,75 | 7,59 min, 5 senkrecht | 6,95 min, 0 | 8,74 min, 0 |
  | Kuppel + 5, Raster 1,0 | 5,27 min, 1 senkrecht | 5,28 min, 0 | 6,21 min, 1 |
  | Kuppel + 5, Raster 0,75 | 4,71 min, 6 senkrecht | 4,41 min, 0 | 5,54 min, 1 |
  | Vorschau flache Kuppel (fertig 6,22) | 7,23 min (+16 %), 8,1 mm³ Eilgang | 6,71 min (+8 %), 0 | – |
  | Vorschau Kuppel (fertig 4,93) | 4,27 min (−13 %) | 4,25 min (−14 %) | – |
  | Vorschau Kuppel + 5 (fertig 5,41) | 4,62 min (−15 %), 5,1 mm³ Eilgang | 4,74 min (−12 %), 0 | – |
  | Vorschau Geist (fertig 31,07), Rechenzeit | 28,40 min (−9 %), 1,2 s | 28,32 min (−9 %), 2,1 s | 37,46 min, 2,7 s |

  Die fertigen Bahnen im Raster 0,5 sind unverändert (Geist 31,07 min, Kuppel 4,93, Kegel
  10,20, flache Kuppel 6,22, Kuppel + 5 5,41); mit erzwungenem Rückfall auch im Raster 0,5 (auf
  keiner Lage eine genaue Grenze) nichts im Eilgang, nie senkrecht (flache Kuppel 7,30, Kuppel
  5,24, Kuppel + 5 5,70 min).
  **Zweite Runde des Gegenprüfers (2026-11-13 abends):** kein Sicherheitsfund, „Haken aus“
  bitgleich zum alten Stand (acht Fälle, Prüfsumme der Bahnpunkte). Aber der vorsichtige Weg ohne
  genaue Grenze wird an dünnen Wänden viel langsamer als von oben: ein Ring mit 1,5 mm Wand und
  eine dünne Spitze („Rippe“) im Raster 1,0 11,3 statt 5,4 min, 74 statt 17 Rampen, 52 % des
  Vorschubwegs in der Luft; die Vorschau 11,3 gegen 4,6 min der fertigen Bahn. Darum rechnete
  `planen` zuerst ohne genaue Grenze beide Reihenfolgen und nahm die schnellere; **seit 0.371.0
  zählt die Reihenfolge überall wie eine Variante** (beide rechnen, parallel auf den
  Nebenrechnern, die schnellere gilt, bei Gleichstand von unten – `bahn.von_unten`): mit Haken
  nie langsamer als ohne. Anlass war der Materialstand: Im Simultan-Beispiel (Kuppel 20 × 16 mit
  Rohteil darüber; schon der Stand des Rohteils gilt dort als Materialstand) brauchte das
  3D-Schruppen von unten 0,61 statt 0,52 min, die Folge 99,8 statt 94,4 s – jetzt wieder 94,4 s
  ohne neue Referenz. (Der Bauer hatte gemeldet, die Prüfung sei schon vorher rot gewesen; das
  stimmte nicht – von mir und vom Zweifler nachgerechnet.) Rippe im Raster
  0,75 und 1,0 und in der Vorschau jetzt wie von oben (6,88 / 5,35 / 5,40 min, der Prüfstand
  ohne Befund), im Raster 0,6 4,75 statt 5,40 min; die Vorschau der Rippe liegt damit 17 % über
  der fertigen Bahn. Bekannt und so belassen (fertige Bahn, feines Raster): steile Wand 85° +6 %
  Zeit bei kleinerem Rest, Rippe +8 %; die Ausnahmen Höhlung und Spalt gelten für den ganzen
  Abschnitt (am Geist 31,1 statt möglicher 29,4 min).
  **Von unten auch mit Materialstand (2026-11-14, Abschnitt 4.2 „Mit Materialstand“; Skripte in
  `~/freecad_cam/wip/strategien/geist_luft/stand_bau/`: stand.py, mulde.py, geist.py,
  gleich_unten.py):** Bis 0.370.0 fiel „von unten“ zurück auf von oben, sobald Operationen davor im
  Job etwas weggenommen hatten – in einem wirklichen Job nach Planfräsen oder Räumen brachte der
  Haken also nichts. Gemessen je Fall von oben gegen von unten (Standardfräser, Aufmaß 0,3; Stand
  als Höhenfeld nachgebaut, Prüfstand mit demselben Rohteil):

  | Fall (mit Materialstand) | von oben | von unten | Rest über Aufmaß oben / unten |
  | --- | ---: | ---: | ---: |
  | Kuppel, Rohteil 25 auf 20 plangefräst | 6,30 min | 5,82 min | 819 / 728 mm³ |
  | Kuppel, Rohteil 25 auf 22 plangefräst | 7,17 min | 6,12 min | 887 / 775 mm³ |
  | Kuppel, Platte ringsum schon auf Maß geräumt | 3,42 min | 2,95 min | 816 / 725 mm³ |
  | Kegel 65°, Rohteil 40 auf 36 plangefräst | 12,94 min | 10,35 min | 1476 / 1767 mm³ |
  | Kuppel, nur eine Tasche daneben geräumt | 6,27 min | 5,80 min | 816 / 725 mm³ |
  | Kuppel, außerhalb r 24 bis z 15 geräumt (Absatz) | 6,15 min | 5,68 min | 816 / 725 mm³ |
  | Kuppel mit Schulter, ringsum geräumt | 3,61 min | 2,55 min | 1287 / 1215 mm³ |
  | Mulde des Testteils (Jobkopie) | 1,2945 min, 158 Halte | gleich | – |

  Überall kein Einschnitt, nichts im Eilgang, nicht öfter senkrecht und Eingriff wie von oben, der
  Prüfstand ohne Urteil; im Raster 0,75 / 1,0 und in der Vorschau ebenso (dort ohnehin die
  schnellere Reihenfolge), nie öfter senkrecht als von oben (Kegel im Raster 1,0: 0 statt 3). Rest
  senkrecht zur Fläche wie ohne Stand (Kuppel p90 1,03 statt 1,04, Kegel 1,06 statt 0,87 – die
  bekannte breitere Stufe am Kegel). Was die Treppe nicht weiß: In der Mulde
  öffnet sich auf −21,27 eine Wand ums ganze Teil, über der das Räumen das Material schon genommen
  hat – das Raster sah nur den Rand an ihr (Stufe 0,85) und fuhr einen Ring ums Teil (1,32 statt
  1,29 min, 948 statt 158 Halte). Darum zählt mit Stand an einer Wand, die die Treppe nicht
  kennt, nur, was das Raster eine Zelle weniger weit sieht (`_stufe`, `stand`); in der Mulde
  schützt heute ohnehin die Höhlung (der Abschnitt von oben). Ohne Materialstand bleibt alles
  bitgleich (Prüfsummen von elf Fällen von unten und „Haken aus“ wie 0.370.0; Geist 31,07 min,
  Rest 5,62 cm³; Kegel 10,20). Nebenbefund: Mit Materialstand räumt jede Lage wie eine
  Zwischenlage – die Kuppel auf 20 plangefräst braucht deshalb 5,82 statt 4,93 min wie ohne Stand
  mit Rohteil 20, Eingriff bis 5,8 ae statt unter 2 (auch von oben); ein ebener Stand ist eigentlich
  nur ein kleineres Rohteil (offen).
  **Höhlung und Spalt nur örtlich – versucht, nicht gebaut:** Am Geist löst eine Höhlung von einer
  einzigen Zelle (59,94 mm, eine Lage höher schon am Freien) den Abschnitt 42,1 … 62,9 aus, dazu ein
  Spalt von 186 mm². Erst den Rest von unten ohne beide, dann sie von oben: 30,93 min, Rest 5,64
  cm³, neunmal statt siebenmal senkrecht ins Material; sie zuerst: 31,92 min, fünfmal. Unter 30 min
  (29,4) kommt der Geist nur, wenn der Spalt selbst von unten läuft – genau das, was der Gegenprüfer
  an zwei Kuppeln verbot (6,1 statt 3,3 ae). Darum bleibt der ganze Abschnitt von oben.
- **Vorgedreht (Ring Ø 65 aus Ø 70):** „Rundum schruppen“ heute 12,9 min (vf 859, ohne Eilgang),
  mit plan gedrehter Stirn 9,8 min, dazu längs Ø 65,6 gedreht 6,9 min; bei vf 360: 30,7 → 23,3 →
  15,8 min. Die 0,7 mm Planzugabe kosten heute 3,8 km Vorschub vor dem Teil und rund 130
  Umdrehungen der C-Achse im Eilgang – obwohl nach Spezifikation 4-Achs, Abschnitt 12, die Maschine
  plan dreht. Beim Einbau: Lage 1 befragt den Rest nicht (`vierachs_bahn`, „lage > 1“) und führe
  im Freivorschub auf dem gedrehten Ø entlang – das muss weg. Frage 3.
- **Loch im Boden (Tasche 40 × 30 × 15 mit Bohrung Ø 13; Stufentasche):** Das Räumen nutzt ein
  Loch des Teils nicht als Einstieg, und es wäre auch nichts zu holen: Die Helix räumt 36 % der
  Tasche selbst (19 cm³/min, schneller als der Rest der Bahn), ein Schacht für die Stufentasche
  ist so lang wie beide Helixe zusammen. Keine Frage an Manuel. Gefunden dabei: Mit Vorbohren
  wurde am Anfang der Morph-Helix auf ihrem Kreis gebohrt, nicht in ihrer Mitte, und mit dem Loch
  fiel der Morph weg (2,1 statt 1,6 min, die Rampe blieb) – *behoben, P-2026-11-12-04*.

### 13.8 Ringnut fräsen – hinter der Kante (2026-11-14)

Anlass: das Lagerschild einer Pumpe, in der Lagerbohrung Ø 62 die Sicherungsringnut Ø 65,1 × 2,13
breit, 1,55 tief. Bis 0.371.2 blieb sie im Assistenten unbearbeitet – oder schlimmer: Klickte man
sie an, nahm „Bohrung fräsen“ die Nutwand als Bohrung Ø 65 und hätte den Rand darüber bis auf
Ø 65 aufgefräst (am Beispielteil `beispiele/ringnut_lagersitz.FCStd` nachgerechnet: die Helix mit
dem Ø 12 bis an R 32,2 von z 30 bis 23,85). Code: `camaddon/ringnut_bahn.py` (Erkennen,
Werkzeug, Bahn, eigene Prüfung), `camaddon/ringnut.py` (Operation), Block `_Ringnut` in
`gui_bearbeitung.py`; Prüfung `tests/test_ringnut.py`, Szenario `tests/gui/szenario_ringnut.py`.

**Erkennen.** Eine senkrechte Zylinderfläche mit Material außen, ganz herum (auch aus Teilflächen
– ein STEP teilt Zylinder in Hälften), deren Radius R größer ist als der kleinste Radius
r_zugang der Bohrungsabschnitte derselben Achse über ihr bis zur Oberkante. Darunter: eine
kleinere Bohrung (durch oder mit Boden) oder ein Boden (Hinterstich am Grund). **Nach unten
offen ist keine Ringnut** (Zweifler, Nacharbeit 14.11.): Eine Gegenbohrung, Senkung oder ein
Lagersitz von unten (Ø 10 durch, Ø 20 × 12 von unten) hieß zuerst Ringnut, mit der Unterseite des
Teils als „Ringfläche“ – sie verlor „unerreichbar“ und damit das Umspannen. Jetzt bleiben Zugang,
„unerreichbar“ und `bohrungen` dort wie bis 0.371 (an allen 54 Körpern der Beispielteile
gleich); die Ringflächen sind nur Ebenen ganz im Kreis R. Geht die Nutwand nicht ganz herum (eine
Querbohrung Ø 6 teilt sie in 2 × 2,67 rad), ist sie eine Ringnut, wenn der Ring zwischen der
Bohrung darüber und R frei von Material ist (OpenCascade-Schnitt ≤ 0,001 mm³); ein Steg darin
sperrt sie. Am Grund fräst „Bohrung fräsen“ die Wand darüber als Sackbohrung bis auf den Boden
der Nut (sonst blieb der Kern bis z 9,5 stehen, und „Ringnut fräsen“ wartete auf eine Bohrung,
die keine Strategie fertig macht). Kommt an eine Nut kein üblicher Scheibenfräser
(vorschlag_werkzeug: keiner), bleibt sie für den Zugang „unerreichbar“. Ragt
zwischen Nut und Oberkante etwas in die Bohrung, das nicht rund um die Achse ist (Steg, Nase:
OpenCascade-Schnitt der Abschnitte, 0,01 mm eingezogen, mit dem Teil > 0,001 mm³), oder ist die
Bohrung oben zu, ist sie nicht erreichbar – mit Grund. Solche Flächen nimmt keine andere
Strategie (`bohrung_bahn.bohrungen` lässt Wände unter einem Rand aus, im Assistenten bekommt nur
„Ringnut fräsen“ sie); der Zugang (`zugang`) zählt die erreichbaren zu „von oben“.

**Werkzeug** (Nutenfräser – Scheiben-, T-Nuten-, Keilnutfräser; seit diesem Patch mit Feld
Halslänge; ein Keyway aus FreeCAD bringt sie als NeckHeight mit). **Nur eingetragene Maße**: Ohne
Breite der Scheibe passt er nicht („eintragen“); ohne Halslänge kein Hals, der Schaft gleich über
der Scheibe („Halslänge eintragen“, wenn das anstößt); ohne Hals-Ø so dick wie der Schaft, ohne
Schaft-Ø so dick wie die Scheibe. Geschätzt (0,3 · D × 0,25 · D) hieß ein Keyway Ø 19 mit Hals Ø 6 ×
3 und Schaft Ø 16 passend – der Schaft lag 1 mm im Rand. Es passt, wenn – mit SPIEL 0,3 mm je Seite,
SPIEL_OBEN 0,5 mm – die Scheibe mittig durch die Bohrung geht (D/2 ≤ r_zugang − 0,3), der Hals am
Rand nicht anstößt, wenn die Scheibe auf R steht ((D − d_Hals)/2 ≥ Tiefe + 0,3 über jedem Abschnitt
bis zur Kante), die Scheibe nicht breiter ist als die Nut, und was dicker ist als der Hals (Schaft,
Halter) 0,5 mm über dem bleibt, was über der Oberkante innerhalb von e + r steht – nachgerechnet im
Schnitt r–z mit dem Profil des Werkzeugs bei jedem Versatz e. Von mehreren der, der die meisten
Nuten kann, dann der größte Ø. Je Werkzeug der Grund, warum es nicht passt. Passt keins:
„Scheibenfräser Ø höchstens …, Scheibe höchstens … breit; bei Ø … der Hals höchstens Ø …, mindestens
… lang (Schaft Ø …)“ – Hals und Länge gelten für den Ø und Schaft des Vorschlags –, dazu ein
passender aus dem Katalog der Hersteller (1 900 Nutenfräser, Hals geschätzt) und ein Knopf, der den
Vorschlag anlegt: der größte übliche Ø (Reihe 6 … 100), Scheibe so breit wie die schmalste Nut, Hals
so dick wie es geht (höchstens D/2), 2 mm länger als nötig.

**Bahn.** Eilgang über die Achse, knapp über die Oberkante, dann mittig hinab bis auf Nuthöhe. Die
Bohrung muss fertig sein: Steht im Materialstand davor innerhalb D/2 + 0,3 (höchstens bis 0,05 vor
die Wand) noch etwas über der Nut, geht es nicht – „erst die Bohrung fertig fräsen“ (mit 0,5 mm
Wandaufmaß lag die Scheibe Ø 19,4 in der Ø 20 sonst 0,2 mm in der Wand). Im **Eilgang** hinab nur
mit Materialstand und mindestens 1 mm Luft rundum (EILGANG_LUFT = kollision.WARNABSTAND – mit 0,3 mm
meldete „Kollision prüfen“ jede Ringnut mit dem eigenen Vorschlag Ø 19 in der Ø 20); der Eilgang
endet den Sicherheitsabstand (2 mm) über der Nuthöhe, den Rest und alles andere – ohne
Materialstand, mit wenig Luft – fährt der Eintauchvorschub. Am Grund läge die Scheibe sonst im
Eilgang auf dem Boden; von Höhe zu Höhe einer breiten Nut ebenfalls im Vorschub. Je Höhe: Halbkreis
aus der Mitte tangential auf den ersten Kreis, je radiale Stufe (ae: das des Einsatzes, höchstens
0,1 · D – die Vollnut-Richtwerte nennen ae = D) ein Halbkreis hinüber und ein voller Kreis, bis R −
0,1, dann der **Kreis auf Maß** (Sicherungsringnuten sind toleriert, DIN 472 d2 H12/H13), Halbkreis
tangential zurück zur Mitte. Ist die Nut breiter als die Scheibe, mehrere Höhen, je um 20 % der
Scheibenbreite überlappt, von oben nach unten (jede weitere schneidet unten und am Umfang, die Späne
fallen in die Bohrung). Gleichlauf G3, Vollkreise in Vierteln wie `bohrung_bahn`. Der Vorschub der
Mitte ist e ÷ (e + D/2) des Vorschubs an der Schneide (Innenkreis: am Beispiel 0,71). Mehrere Nuten:
je Bohrung von oben nach unten, ohne herauszufahren; die Bohrungen nach dem kürzesten Weg. Im Job
nach dem Fertigbearbeiten der Bohrung (STRATEGIEN nach „Reiben“, Abschnitt „Schlichten“).

**Prüfen.** Die Höhenfeld-Prüfer sehen das Teil von oben und kennen keinen Überhang. Darum: der
Materialstand und der Abtrag im Quader (Abfahren) nehmen die Ringnut nicht – von oben nimmt sie
nichts weg; der räumliche Materialstand der 3+2-Ebenen lässt die Nut stehen (kein vorgetäuschter
freier Raum). Die Bahn prüft sich selbst (`ringnut_bahn.pruefen`): jeder Punkt, Bögen alle 5°,
jedes Stück des Werkzeugs gegen die Abschnitte der Bohrung. Die Kollision rechnet die Körper
räumlich; ihr Kern der Scheibe ist in einer Operation „Ringnut fräsen“ auch oben um EINDRINGEN
kleiner (die Scheibe so breit wie die Nut liegt oben an) – andere Operationen mit Nutenfräser
prüfen wie bis 0.371. Die Abtragform der Simultan-Messung (`simultan_abtrag`) überspringt die
Ringnut wie der Materialstand. Unabhängig in `tests/test_ringnut.py`, ohne ringnut_bahn,
kollision oder reichweite: das Werkzeug als Zylinder aus den eingetragenen Maßen, die Stellen aus
dem Programm (G0–G3, Bögen aus I, J); im Vorschub die Scheibe gegen das fertige Teil, Hals und
Schaft gegen das Teil vor der Nut, im Eilgang alles mit 0,2 mm Zugabe gegen das Teil vor der Nut
(je 0 mm³) – an der Platte, mit 2 mm Luft im Eilgang, am Grund und mit Querbohrung; Abstand Hals –
Rand aus dem Dreiecksnetz, und die Nutflächen im Hüllkörper der Scheibe.

**Am Beispielteil** (Vorschlag für beide Nuten: Scheibenfräser VHM Ø 19 × 2,15, Hals Ø 9,5 × 11,
Schaft 10; Richtwerte vc 140, fz 0,076, vf 1 070 mm/min an der Schneide):

| Nut | Höhen | Kreise | Zeit | Hals – Rand | Rest | Übermaß |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ø 65 × 2,15, 1,5 tief (Lagersitz Ø 62) | 1 | 2 | 0,60 min | 3,25 mm | 0,003 mm | 0 |
| Ø 24 × 3, 2 tief (Bohrung Ø 20) | 2 | 4 | 0,49 min | 2,75 mm | 0,0001 mm | 0 |

Zusammen 1,11 min (mit fertigen Bohrungen im Materialstand): in den Lagersitz im Eilgang bis 2 mm
über die Nut, in die Ø 20 (0,5 mm Luft) mittig im Eintauchvorschub (353 mm/min, 12 mm).

Allein: für die Lagernut ein Ø 50 × 2,15 (Hals Ø 25 × 7), für die O-Ring-Nut ein Ø 19 × 3.

**Ohne Materialstand** (davor eine Simultan-Operation oder eine gedrehte Rundachse –
`materialstand.fuer` gibt None) sieht niemand, ob die Bohrung über der Nut fertig ist. Dann rechnet
die Operation nur, wenn eine aktive Operation davor im Job eine Wand der Bohrung über der Nut
fräst (`ringnut._bohrung_davor`, `ringnut_bahn.waende_ueber`); sonst der Satz „die Bohrung im
selben Job davor fräsen“. Hinab geht es dann mittig im Vorschub, nicht im Eilgang.

**Fehlt einem Nutenfräser nur ein Maß** (Breite der Scheibe, Halslänge – für die Zusage zählen nur
eingetragene Maße, keine Schätzung), bietet „Nicht fertig“ den Knopf „T… öffnen …“ statt eines
zweiten Fräsers (`ringnut_bahn.mass_fehlt`). Seit 0.372.0 liest der Import aus FreeCAD die
Halslänge (NeckHeight) auch beim Keyway – das gilt für alle Operationen mit diesem Werkzeug
(Reichweite, Kollision).

**Grenzen:** Eine Nut mit Radien im Grund oder Fasen an den Kanten wird noch nicht erkannt (die
Torus-/Kegelflächen unterbrechen die Kette der Wände) – ihre Flächen bleiben wie bisher.

**Nicht gebaut (spätere Erweiterung):** Außennuten an Wellen und Zapfen, T-Nuten an geraden
Wänden, Rückwärtssenken (nach unten offene Erweiterungen bleiben „unerreichbar“: umspannen).

### 13.9 Zwei gleiche Schlichtschnitte, Messen dazwischen, Leerfahrten (2026-11-14)

Manuel, 2026-11-14: „schruppen .. erstes vorschlichten ... und danach nochmal erstes vorschlichten ....
dann messsen ... dann vertigschlichten ... und dann nochmal vertig schlichten ... dann hat man immer
100 % das richtige mass ... aber klar alles als option und auch die 0.3 sind optionen“.

- **Die Folge** (`camaddon/gangfolge.py`, aus „Weiter bearbeiten“ → Schlichten): Schnitt mit dem halben
  Aufmaß → [Leerfahrt] → [Messstopp] → derselbe Schnitt auf das Ende → [Leerfahrt]. Die Hälfte liegt
  mitten zwischen dem, was davor steht, und dem Ende im Feld (0,3 → 0,15 → 0; 0,5 → 0,3 → 0,1).
- **Derselbe Schnitt:** Der zweite ist eine Kopie der Operation des ersten (FreeCADs „Operation
  kopieren“), nur das Gang-Aufmaß anders – Fräser, Tiefe, Vorschub, Ein- und Ausfahren gleich. Das
  Gang-Aufmaß je Art (`leerfahrt.gang_feld`): beim Schlichtzug der Kontur „Schlichtrest“ (ihr „Aufmass“
  ist das des Schruppens davor), beim Räumen der Boden („AufmassBoden“), sonst „Aufmass“.
- **Schlichtrest:** Der Schlichtzug der Kontur fährt um den Rest vor der Wand (`Konturwerte.rest`,
  Versatz R + Rest) – mit der Radiuskorrektur der Steuerung trägt er die Kontur um den Rest versetzt.
  Bis 0.464 stimmte das nicht: Nur der Zug auf Maß bekam G41, der gemessene fuhr mit dem Nennradius.
- **Korrigieren nur, was gemessen ist** (`messstopp.korrektur_grund`): KORR nur, wenn der gemessene
  Schnitt (oder sein Leergang) und der danach dasselbe Werkzeug haben und beide mit G41/G42 fahren;
  „Messstopp davor“ gleich nach dem Schruppen misst deshalb nur. Geprüft beim Anlegen
  (`gangfolge.korrektur_setzen`, der Grund als „OhneKorrektur“ am Messstopp) und noch einmal am
  Programm (`postprozessor._korrektur_grund`). Gerechnet an Tasche und Zapfen 60 × 40, Ø 12, Siemens,
  Fanuc, Haas, Heidenhain, 4 Teile, mit und ohne Leergang, der Fräser im Radius bis 0,1 kleiner und
  0,02 größer als Nenn: 60,000 an jedem Teil, ab Teil 2 kein Eintrag (vorher bis 60,8). Angenommen: Der Zyklus zählt
  zum Verschleiß dazu.
- **Leerfahrt** (`camaddon/leerfahrt.py`): eine Operation mit Verknüpfung `Quelle`; sie fährt deren
  Fahrsätze mit den Notizen für G41/G42 noch einmal (ohne FreeCADs angehängtes „G0 Z
  Freifahrhöhe“) und rechnet mit, wenn die Quelle sich ändert. Sie nimmt im Materialstand nichts weg, was die Quelle nicht nahm.
- **Messstopp:** zwischen den beiden Schnitten, nach der Leerfahrt des ersten (`messstopp.py`; mit
  Taster und Zyklus misst die Maschine selbst, „korrigiert den Schlichtfräser selbst“ gilt für den
  zweiten Schnitt).
- **Vorbelegung:** „In zwei gleichen Schnitten“ angehakt, sobald davor höchstens 1 mm steht (`ZWEI_AB`);
  „Leerfahrt nach jedem Schnitt“ aus. Alles einstellbar, auch das Ende.
- Prüfung `tests/test_gangfolge.py`; im Fenster `tests/gui/szenario_beta_schritte.py`, Schritt 4c.

### 13.10 Dichtnut hobeln – Recherche und Bau (2026-11-14; Schritte 1–5 und Assistent gebaut)

Manuel, 2026-11-14: „eine nut in einem deckel die mit einem "stech" oder "scharb" werkzeug sozusagen
rausgekratzt wird … da man dadurch unten am grund auch ne dichtfläche hinbekommen würde und nicht wie
beim fräse querrillen in de nut hat“. Vier Recherchen (Verfahren, Steuerungen, Markt, Bestand im Addon),
zusammengeführt; die ganzen Ergebnisse mit Belegstand je Aussage liegen bei Manuel in
`~/freecad_cam/wip/strategien/schaben_vorschlag.md` und `schaben_recherche.json`. Gelesen heißt: in der
Quelle selbst gelesen.

- **Namen:** Hobeln / „Speed-Forming“ (Horn, System Supermini 105: höchstens 0,3 mm je Hub, Hub bis
  60 m/min, Nuten 2–3 mm breit, bis 20 mm tief; mit Zyklus auch bogenförmig – gelesen, Horn „World of
  Tools“ 1/22); Interpolationsdrehen für runde Nuten (Spindel lagegeregelt synchron zur Kreisbahn, 0,1 bis
  0,15 mm je Umdrehung, danach ein bis zwei Kreise ohne Zustellung – gelesen, MAPAL Technologie-Report
  01, mit Beispielprogramm für eine 840D: M70, SP=… im G2-Satz); Planstechen mit Stechplatte im Bohrkopf
  (gelesen, Production Machining „A New Face Grooving Technique for Mills“). „Schaben“ meint in der
  Fachsprache das Tuschierschaben.
- **Der Grund stimmt:** Riefen in Bearbeitungsrichtung dichten auch bei rauer Fläche, Fräsriefen quer zum
  O-Ring nur mit gerundetem Profil (gelesen, ERIKS O-Ring-Handbuch); Nutgrund axial-statisch Ra ≤ 1,6,
  Rz ≤ 6,3 (gelesen, Trelleborg). Ob Hobeln diese Werte erreicht, ist nicht belegt.
- **Steuerungen:** Siemens Tangentialsteuerung TANG/TANGON/TLIFT/TANGOF/TANGDEL führt eine Rundachse der
  Bahntangente nach (gelesen, Funktionshandbuch Sonderfunktionen); auf der 840D powerline (NCU 572/573)
  eine **Option** (gelesen, Ausgabe 11/2006); nicht mit gedrehtem Koordinatensystem (kein ROT, kein
  CYCLE800). Ob die Hauptspindel im Achsbetrieb Folgeachse sein darf, ist offen. Heidenhain: Zyklus 291
  (Option 96) nur für Kreise, keine tangentiale Nachführung gefunden; die Steuerung kann Vorschub bei
  stehender Spindel sperren. Fanuc: Normalenrichtungssteuerung G41.1/G42.1 (mit der Spindel unbelegt).
  Ohne Option: Der Postprozessor rechnet den Spindelwinkel je Satz selbst.
- **Markt:** Kein gefundenes CAM zieht ein stehendes Werkzeug tangential längs einer nicht runden
  Planflächennut (Negativbefund der Suche, kein Beweis).
- **Im Addon fehlt** alles für ein stehendes Werkzeug: ein Spindelwinkel je Punkt (`bahn.Punkt`), die
  Fähigkeit „Spindel als Achse“ in der Maschine, die Sätze je Steuerung, eine Prüfung „Klinge gegen
  Nutwände“ (Vorbild `ringnut_bahn.pruefen`), die Werkzeugart. Da ist: die Nut-Erkennung (`nut_bahn`,
  auch ringförmig), Messstopp und – seit 0.373.0 – Leerfahrten.
- **Stufen** (jede für sich nützlich): 1 runde Nut mit Planstech-Bohrkopf (keine neuen Befehle); 2 runde
  Nut als Interpolationsdrehen (Siemens, Heidenhain); 3 beliebige Nut tangential gehobelt (Siemens mit TANG
  oder Winkel je Satz) – vorher mit dem Fräser geschruppt, Grund und Flanken in Umläufen.
- **Nicht belegt:** die Belastung der stehenden Spindel (keine Herstellerangabe), Schnittdaten in Kurven,
  der kleinste fahrbare Radius (Überlegung: Eindringen der Innenflanke ≈ L² ÷ 2R).
- Bild der drei Wege: `docs/bilder/vorschlaege/dichtnut_drei_wege.png`.

**Manuels Vorgaben (2026-11-14, wörtlich):** „zu der dichtnut .. form muss egal sein wenn ich in einem
teil eine nut zeichne soll diese nachgefahren werden ... (natürlich wenn man spitze ecken hat geht das
nicht man braucht schon rundungen sonst klappt das nicht) am liebsten wäre mir es einfach mit xyz und
winkel der spindel ... man muss natürlich vorher das werkzeug einstellen so das es die richtige richtung
.. die vorschläge die du da gegeben hast mit den funktionen finde ich dennoch wichtig das du die einbaust
und als option beim generieren des programs mit anbietest .. aber ich brauch das auch für heidenhein für
eigentlich alle steuerrungen .. daher ists immer sinnvoll das auch in minischritten ausgeben zu können“.

Daraus (Lesart, nach der gebaut wird):

1. **Jede gezeichnete Nut** wird nachgefahren – rund, Rechteck mit Radien, der Kontur nach, offen oder
   geschlossen. Spitze Ecken gehen nicht: Dann sagt der Block, welcher Radius fehlt.
2. **Der Grundweg der Ausgabe ist X, Y, Z und der Winkel der Spindel je Satz**, in kleinen Schritten
   (Bögen in kurze Stücke geteilt, Schrittlänge einstellbar) – das geht auf jeder Steuerung, auch
   Heidenhain.
3. **Die Funktionen der Steuerungen als Option beim Programm schreiben:** Siemens TANG/TANGON (die
   Steuerung führt nach), bei runden Nuten Interpolationsdrehen (Siemens M70 + SP=, Heidenhain Zyklus
   291), Fanuc G41.1/G42.1.
4. **Das Werkzeug wird vorher eingestellt**, sodass die Schneide richtig steht: ein Wert am Werkzeug
   (bei welchem Spindelwinkel zeigt die Schneide nach +X).

**Bauplan – „Dichtnut hobeln“ (nächste Woche, in dieser Reihenfolge; je Schritt eine Prüfdatei):**

1. *Mittellinie und Maße der Nut* – **gebaut (2026-11-15):** `camaddon/hobeln_bahn.py`
   (`hobelnuten`, `Hobelnut`, `klinge_pruefen`, `kleinster_radius_fuer`), Prüfung `tests/test_hobeln.py`:
   umlaufende Nuten jeder Form (Rechteck mit Radien, Kreis, Ellipse), spitze Ecke und wechselnde Breite
   mit Grund abgelehnt. Offen aus diesem Schritt: Nuten mit Enden (Langloch, zum Rand offen). Der Plan
   dazu war – neben `camaddon/nut_bahn.py`: aus den zwei Wänden und dem Boden
   einer beliebigen Nut die Mittellinie als Strecken und Bögen, Breite, Tiefe, kleinster Radius, offen
   oder geschlossen (die ringförmige Nut kennt `nut_bahn` schon; `kontur_bahn.konturen` und der Versatz
   dort liefern Wandzüge). Ablehnen mit Satz: spitze Ecke, wechselnde Breite, Radius zu klein für die
   Klinge (Eindringen der Innenflanke ≈ L² ÷ 2R gegen das Spiel Nutbreite − Klingenbreite).
2. *Spindelwinkel in der Bahn* – **gebaut (2026-11-15):** `hobeln_bahn.planen` (`Hobelwerte`,
   `Hobelbahn`): die Mittellinie in Sätzen von SCHRITT (0,5 mm), je Satz der Spindelwinkel als Notiz
   „(SPINDEL …)“ (Richtung + Versatz, fortlaufend); Umläufe mit über den Umlauf verteilter Zustellung,
   ein ebener Umlauf, Leerumläufe; ist die Klinge schmaler, Spuren nebeneinander, die in Kurven so weit
   nach innen ausweichen, dass die hintere Ecke vor der Außenwand bleibt (weich, höchstens 2°). Geprüft
   unabhängig: die Klinge als Rechteck in jeder Stellung ganz im Grund. Statt eines neuen Felds am
   `bahn.Punkt` (Plan unten) trägt die Notiz den Winkel – das Programm (Schritt 5) liest sie. Der Plan
   war – `camaddon/bahn.py`: `Punkt` bekommt einen Winkel (None: wie bisher);
   `bahn.befehle` gibt ihn weiter. Neue Bahn `camaddon/hobeln_bahn.py`: tangential in der Luft anfahren,
   Umläufe mit Zustellung je Umlauf (als Rampe über einen Umlauf, damit kein Absatz bleibt), Leerumläufe
   am Ende, bei offener Nut der Rückweg abgehoben; Winkel = Richtung der Bahn + Versatz des Werkzeugs.
   Zahlen fürs Fenster: Umläufe, Zustellung, Bahnlänge, Zeit – neben der Fräszeit derselben Nut.
3. *Werkzeug* – **gebaut (2026-11-14):** Art „Stoßwerkzeug (steht in der Spindel)“
   (`werkzeuge.STOSSWERKZEUG`, Felder Schneidenbreite, `klingenlaenge`, `spindelwinkel`), an FreeCAD
   als Schaftfräser in Schneidenbreite (für Materialstand und Abfahren von oben gesehen gleich); noch
   ohne Einsatz – Zustellung und Vorschub stehen an der Operation. Der Plan war – `camaddon/werkzeuge.py`: Art „Hobelklinge“ (Breite, Länge hinter der Schneide,
   Winkelversatz); Schnittwerte ohne Drehzahl: Zustellung je Umlauf (Vorgabe aus Horns Grenze 0,3 mm,
   vorsichtig 0,05) und Vorschub.
4. *Operation und Block* – **Operation gebaut (2026-11-14):** `camaddon/hobeln.py`
   (`DichtnutHobeln`, `lege_an`, `controller` – Spindel „None“, 0 U/min, Vorschub = Hub 6000 mm/min;
   Eigenschaften Zustellung 0,05, Rest 0,2, Aufmaß, Leerumläufe, Satzlänge); Beispielteil
   `beispiele/dichtnut_deckel.FCStd`. **Block im Assistenten gebaut (2026-11-14):** `_Hobeln` in
   `gui_bearbeitung` nach der Ringnut, nie von sich aus angehakt; fehlt ein Stoßwerkzeug, legt es
   ein Knopf an (mit Richtwerten) und hakt den Block an. Gehobelt wird nur ein Grund, den ein Block
   davor bis auf den Rest fräst (Räumen lässt ihn nur dort stehen; die Operation prüft es an den
   Bahnen davor – das Raster-Räumen fährt in den Bögen einer 3 mm breiten Nut nicht hinab, erst die
   Kontur der Wände deckt sie), und nur zwischen fertigen Wänden. Danach fährt der Fräser der Wände
   sie unten im Rest nach (bis 0,02 über den Grund): Die Klinge kommt nicht ganz an die Wand.
   Manuel, 2026-11-14, zur Einfahrt: „Die Einfahrt muss flach passieren also an einem geraden Stück
   in einer Rampe ins Bauteil also 0.3 mm vor Oberkante anfangen und in Richtung der Nut fahren und
   dabei auf zustelltiefe runter Fahren...“ – dann: „Ja man kann die Zustellung auch über die
   komplette Nut machen ist sinnvoller ja auch die erste Zustellung einfach so machen .... Das es
   sozusagen eine stetiges gefallen durch die Nut geht... Die Zustellung sind ja eh sehr gering je
   Durchlauf ich glaube 0.08 mm span ist da angesagt beim Nut räumen“ und „Die Zustellung ist ja
   Werkzeug abhängig ...“. Gebaut: senkrecht bis 0,3 über das Material, in der Luft flach über die
   erste Hälfte des längsten geraden Stücks bis aufs Material (ohne Gerade: 5 mm vor der flachsten
   Stelle), von dort stetiges Gefälle Zustellung ÷ Umlauflänge; die Zustellung ist das ap des
   Einsatzes „Hobeln“ (Richtwert 0,08 in P1 × fz-Faktor der Klasse, höchstens 0,3). Mehrere Spuren
   je Umlauf im Wechsel, die äußeren bis an die Wände. Die Klinge wird mit dem Schwenk der
   Steuerungen geprüft, die vor dem Satz drehen (sie bekommen die Mitte zweier Winkel), und mit 0,5°
   Winkelfehler (Fanuc in ganzen Grad) – der Vorschlag für den Deckel wird dadurch 3,5 × 0,8 statt
   3,5 × 1,1.
   **Aus dem Vollen (Manuel, 2026-11-14, 16:2x):** „Ne das hobeln sollte auch bei nicht vor
   gefraeseter Nut funktionieren oder?? Also das ja Sinn der Sache das man es nicht fräst“ – und zu
   den Spuren: „Naja das mit der nurbreite und dem versetzen muss schon so sein das man die schmale
   Nut fährt auf der einen Seite und dann wieder oben anfängt und dann an der anderen Seite entlang
   die selbe Nut fährt.“ Gebaut: Vorgabe ist die Nut aus dem Vollen ab der Oberkante des Materials
   (Rohteil, nach dem Planfräsen das Teil; Operation: StartDepth, Eigenschaft „Vorgefraest“ aus).
   Angehakt lassen Räumen, „Schlichten danach“, Kontur und Nut Grund und Wände der Nut aus; bleibt
   ihnen nichts, treten sie nicht an. Jede Spur ist eine eigene schmale Nut von oben bis unten, die
   nächste beginnt wieder oben. Die Klinge muss so tief reichen wie die Nut ab der Oberkante + 0,5
   (Stechtiefe, sonst rot; der Knopf schlägt sie so vor). Der bisherige Weg ist der Haken „Vorher
   fräsen, Rest hobeln“ (Vorgabe aus); nur dann gilt die Sperre „nur vorgefräst“ und das Nachfahren
   der Wände unten im Rest. Offen: Die Wände macht die Klinge – sie bleibt so weit davon weg, dass
   sie auch geschwenkt nicht hineinstößt (gerade 0,005–0,02, in Kurven bis 0,04 mm je Seite am
   Deckel); ob das für die Nutbreite reicht oder ein Fräser die Wände nachfahren soll, entscheidet
   Manuel.
5. *Programm* – **Grundweg gebaut (2026-11-14):** je Satz der Winkel aus der Notiz „(SPINDEL w)“,
   je Steuerung zwei neue Befehle (`spindel_winkel_vor`: Zeilen vor dem Satz, `spindel_winkel_satz`:
   am Satz), im Fenster „Befehle“ änderbar: Siemens `SPOS=DC(w)` im Bewegungssatz, Heidenhain Zyklus 13
   ORIENTIERUNG + `L M19` davor, LinuxCNC und Haas `M19 R` davor; Fanuc, Mazak, Mach und GRBL ohne
   Vorgabe – dann sagt das Programm, dass sie fehlt. Die Spindel dreht schon über der Nut in Richtung
   (nicht erst in der gefrästen Nut, wo die Klinge an die Wände stieße). **So hält die Bahn je Satz
   an** (der nächste Satz erst, wenn die Spindel steht).
   **5b Ohne Halt je Satz – gebaut (2026-11-15):** Haken „Spindel als Rundachse mitführen (ohne Halt
   je Satz)“ in der Gruppe „Dichtnut hobeln“ im Fenster „Programm schreiben“ (die Gruppe steht nur
   da, wenn der Job hobelt), vorbelegt aus; drei Befehle `spindel_achse_ein`, `_satz`, `_aus`
   ({w} 0 … 360, {wf} fortlaufend, {w0} ganze Grad). Je Satz der Winkel der Notiz selbst (keine
   Mitte – die Achse dreht im Satz linear vom Winkel davor auf den des Satzes). Prüfung
   `test_hobeln` (Deckel, 76 263 Sätze mit Winkel, 28 800° gesamt, höchstens 0,57° je Satz): Siemens
   je Satz die Drehung der Bahn genau (kein Sprung um 360°), kein SPOS, kein M3; Fanuc X/Y/Z im
   Vorschub der Bahn (F bis 6-mal so groß); ohne Haken jedes Programm aller elf Steuerungen Zeile
   für Zeile wie in 0.382.0. Belegt (gelesen):
   - *Siemens 840D:* `M70`, je Satz `C=DC({w})`, danach `M5`. Programmierhandbuch Grundlagen 03/2013
     (6FC5398-1BP40-3BA1), Kap. 7.4, S. 115–120: Die Spindel fährt im Achsbetrieb „as a path axis,
     synchronized axis or positioning axis at the address defined in the machine data“, „M70
     switches the spindle directly to axis mode“, Beispiel „N90 M2=70 / N100 X50 C180 ; … linear
     interpolation synchronous to X“; Kap. 8.3.4, S. 163–164: DC „on the shortest path … a
     maximum range of 180°“, Wert 0 … 360; Kap. 7.1, S. 105: F gilt den Geometrieachsen
     (FGROUP-Grundstellung). Den Achsnamen legt die Maschine fest (gelb). Offen: das Zurückschalten
     mit M5 („To terminate axis mode, M3, M4 or M5 can be used“, S1 Spindeln) nur als Suchtreffer
     gelesen, die Seite war nicht abrufbar.
   - *Fanuc 16i/18i-MB:* die Spindel als Cs-Konturachse, je Satz `C{wf}`; das Umschalten macht ein
     M-Befehl des Maschinenherstellers über das PMC-Signal CON (Alarm 197, B-63534EN/02 Anhang G) –
     „ein“/„aus“ sind leer und gelb, ohne Eintrag bleibt der Grundweg (Hinweis). F zählt die
     Rundachse in Grad wie mm (4.4, S. 46) – darum je Satz F = F · √(L² + ΔC²) ÷ L (mit den
     gerundeten Zahlen des Programms). Roll-over (20.2.1/20.2.2, S. 531): nur mit RABx = 0,
     RAAx = 0 (kürzester Weg) – mit RAAx = 1 gibt das Vorzeichen die Richtung, und wo der Winkel
     fällt (nach innen gewölbtes Stück), drehte die Klinge fast eine Umdrehung in der Nut. Das sagt
     das Programm als Hinweis, als Kommentar vor dem Einschalten und im Tooltip von „… im Satz“
     (`spindel_achse_warnung`; Prüfung `test_hobeln`: Bogen im Uhrzeigersinn, C von 365 auf 355
     fallend, Siemens DC über 0 auf 359,5). F über dem höchsten Schnittvorschub (Parameter
     1422/1430, „clamped to the upper limit“, S. 101) fährt langsamer – nur die Zeit stimmt dann
     nicht (am Deckel F bis rund 36 000 mm/min).
   - *LinuxCNC, Haas, Mach, Mazak:* kein Satz belegt – Haken da, Befehle leer (selbst eintragen).
     LinuxCNC: Spindel als C ist eine HAL-Verdrahtung der Maschine (nur Forum).
   - *Heidenhain:* der Haken grau mit Grund – im Klartext keine Werkzeugspindel als Achse gefunden.
     Zyklus 291 (Option 96; TNC 640 Zyklenhandbuch 10/2022, 1303406-22, 13.6, S. 428–433, Beispiel
     S. 491: `CYCL DEF 291 … Q560=1 Q336=… Q216/Q217=Mitte Q561=0`, `CYCL CALL`, Kreis, Ende mit
     Q560=0) koppelt die Spindel an die Lage zum Kreismittelpunkt – für die runde Nut; **offen**,
     nicht gebaut: wie Q336 auf den Versatz des Stoßwerkzeugs abzubilden ist (das Handbuch richtet
     die Schneide zur Mitte aus, die Klinge muss tangential stehen) – nur an der Maschine zu klären.
   - *Interpolationsdrehen Siemens* (MAPAL: M70, SP=… im G2-Satz) ist mit dem Haken schon
     abgedeckt: Die Achse dreht in jedem Satz mit, auch auf der runden Nut – ein eigener Haken
     bräche nur die Sätze zu G2 zusammen.
   - *Nicht gebaut, weil nicht belegt:* Siemens TANG/TANGON (Funktionshandbuch Sonderfunktionen
     08/2018, 6FC5397-2BP40-6BA2, T3, S. 649–660: „The following axis … must be a rotary axis“,
     nicht mit gedrehtem BKS/CYCLE800) und Fanuc G41.1/G42.1 (14.11, S. 373–376: an jedem Satz ein
     eingeschobener Drehsatz, also auch ein Halt bei Ketten kurzer Geraden) – ob die Hauptspindel
     deren Achse sein darf, sagt keins der Handbücher.
   Der Plan war – `camaddon/postprozessor.py`, `klartext.py`: Spindel **steht** (kein M3, auch
   nicht nach dem Messstopp), vor dem ersten Schnitt orientieren; je Satz der Winkel. **Vorher je
   Steuerung im Handbuch nachlesen, wie der Winkel im Bewegungssatz mitfährt, ohne dass die Bahn
   je Satz anhält**
   (Siemens: Spindel im Achsbetrieb als Rundachse im Satz; Heidenhain: nachlesen – M19/Zyklus 13 halten
   an, und die Steuerung kann Vorschub bei stehender Spindel sperren; Fanuc: Cs-Achse). Wo das nicht
   geht: Halt je Satz, und der Block sagt es. Optionen im Fenster „Programm schreiben“: TANG-Verband
   (Siemens), Interpolationsdrehen bei runder Nut, Fanuc-Normalenrichtung. Schrittlänge einstellbar.
6. *Prüfen* – eigene Prüfung „Klinge gegen Nutwände“ (Vorbild `ringnut_bahn.pruefen`); Materialstand,
   Abfahren und Kollision behandeln die Klinge nicht als Rotationskörper (wie bei der Ringnut: ehrlich
   ausnehmen, eigene Prüfung zählt). Vorschau: die Klinge als Strich an einigen Stellen.
7. *Rest* – Beispielteil (Deckel mit umlaufender Nut, Radien), Hilfe de/en, Szenario, Bild.

8. *An der Drehmaschine* – **gebaut (2026-11-27):** Manuel, 2026-11-15 (Frage 5): „bei mir auf der
   maschine muss eine auser mittige eckige nut auch hobeln gehen .. und da sollte man einfach die c4
   (hauptspindel) und die C1 (werkzeug spindel) berechnen“. Die Bahn bleibt die der Fräse (X, Y, Z
   im Teil, „(SPINDEL w)“); `camaddon/hobeln_drehmaschine.py` macht daraus die Sätze der
   Drehmaschine – im Programm (postprozessor, statt `stirnseite.befehle`) und im Prüffenster
   (reichweite) gleich. Zwei Wege: **Y** – passt die konvexe Hülle der Bahn in einer festen
   Stellung der Hauptspindel in den Rahmen von X und Y (`stirnseite.Rahmen`, Y bis zum
   eingestellten Anteil), steht C4 dort (die nächste an 0, in 0,5°-Schritten gesucht), X/Y fahren
   die Nut; **polar** – sonst (ohne Y, Y zu kurz): X = r, C4 = −α, Y auf der Drehachse; Sätze so
   geteilt, dass die Schneide im Teil höchstens 0,001 mm neben der Sehne liegt; G93 mit der Zeit
   aus dem Hub im Teil, nie kürzer als C4 mit seiner Höchstgeschwindigkeit dreht (Hinweis, wo
   gebremst); näher als 1 mm an der Drehmitte (und durch sie) abgelehnt. Mehrere feste Stellungen
   nacheinander nicht – dazwischen tauchte die Klinge mitten in der Nut senkrecht ein. Der Winkel
   von C1 = Richtung im Teil + Drehung des Teils (ein Kreis um die Drehmitte: C1 steht). Im
   Programm eigene Befehle für den Werkzeugantrieb (`werkzeug_winkel_vor/_satz`,
   `werkzeug_achse_ein/_satz/_aus`, {n} Nummer des Antriebs, {achse} seine C-Achse aus der
   Maschine): Siemens `SPOS[n]=DC(w)`, als Achse `M n=70`, `C1=DC(w)`, `M n=5`
   (Programmierhandbuch Grundlagen 03/2013, Kap. 7.4: Spindeln mit Nummer adressiert, „N90 M2=70 /
   N100 X50 C180“); die anderen Steuerungen ohne belegten Satz für den Antrieb einer Drehmaschine:
   leer – dann lässt das Programm die Bearbeitung aus (Kommentar und Hinweis), statt die
   Schnittsätze ohne Winkel zu schreiben (Klinge 2,9 in der Nut 3: in die Wand). Kein TRANSMIT
   fürs Hobeln (die Steuerung wählte C4, der Winkel hinge davon
   ab). Zählt die C-Achse des Antriebs gegen DIN 66217 (Haken aus), dreht das Vorzeichen um. Im
   Assistenten (an der Stange der Drehmaschine, „Bearbeitung“ von vorn) eine Zeile im Block,
   welcher Weg. Prüfung `tests/test_hobeln_drehmaschine.py` (Rechteck 40 × 25 R 6 8 mm
   außermittig, Kreis R 12 außermittig; mit Y, ohne Y, kurzes Y; das Siemens-Programm mit eigener
   Kinematik gelesen: Schneide ≤ 0,0009 mm neben der Bahn, Klinge ≤ 0,005° neben der Richtung,
   Luft zur Wand ≥ 0,009 mm; Gegenprobe ohne C4 im Winkel: 180°, 0,15 mm in der Wand), Szenario
   `tests/gui/szenario_hobeln_drehmaschine.py`. Offen: ob C1 an Manuels CLX mit steigender Zahl
   gegen den Uhrzeigersinn dreht (von vorn gesehen, DIN) – das sagt nur die Maschine.

**Vorsicht (nicht belegt):** wie viel die stehende Spindel aushält – in die Hilfe schreiben, nicht
verschweigen. Ob die 840D powerline TANG hat und die Spindel als Folgeachse nimmt, zeigt nur die
Maschine; der Grundweg (Winkel je Satz) braucht beides nicht.

### 13.11 Suche nach besseren Strategien und nach Fehlern in den Bahnen (2026-12-25/26)

Gesucht von Helfern am Code, an gespeicherten Programmen und mit eigenen Rechnungen, jeder Fund danach
von einem zweiten nachgerechnet. An der Maschine ist nichts davon gelaufen.

**Gebaut** (Zahlen im Verlauf ab P-2026-12-25-01): Zeilen fahren nicht mehr die Taschenwand hinauf;
Schrittweite des Torusfräsers folgt der Neigung der Flächen; vier Korrekturen am Umfang ohne Y.

Dazu die bestätigten Fehler, alle behoben und veröffentlicht (bis 0.477.1): Kontur und Restmaterial tauchen
nicht mehr ins Volle, der Eintauchwinkel des Fräsers gilt überall, Kontur neben Inseln, Rundgewinde nach „Rundum
schruppen“, Bleistift an steilen Wänden, Kugel mit dem Radius der Bodenrundung, Heidenhain, G93 und alte 840D,
Zentrieren unter einer Ansenkung, Kernlöcher für M8 und M12, Gewindeformer; „Auf der Maschine prüfen“ meldet
Halter, Schaft, Hals und Spindelnase im stehenden Rohteil.

**Gefunden, noch nicht behoben** (Stand 2026-12-26, 23:30; nichts davon ist angefangen):
- **„Rundum schruppen“ neben einem hohen Bund:** Der Bahnplaner rechnet nicht damit, dass dort noch Rohteil
  steht; in `szenario_pruefen_ausspannen` fährt der Halter bei 30 mm Ausspannung im Eilgang 20 mm tief hinein. Die
  Prüfung meldet es jetzt, angelegt wird die Bahn weiter so.
- Kontur: Ø 10 in einer Bohrung Ø 11 geht senkrecht hinab (Mitte und 84 % der Stirn frei); mitten in der Tasche
  kann ein schmaler Steg ohne Meldung stehen bleiben; außerhalb des Rohteils fährt sie im Vorschub auf Tiefe
  (bis 20 mm); rechnet rund ein Drittel länger als vor 0.476.1; in einer L-Tasche bis 40 % mehr Weg.
- Räumen lässt einen Kanal von 8 mm still stehen und neben Inseln Reste.
- Bleistift mit zwei Bahnen je Seite: kurzer Eilgang bis 1,57 mm durch stehendes Material.
- Körper aus STL: Die Erkennung der Rundungen greift nicht.
- Bohren: Eine frisch angelegte Operation verschwindet beim ersten Doppelklick und „Abbrechen“ (Vorschlag:
  `deleteOnReject = False` in `bohren.lege_an`; `gewinde` und `senken` ansehen).
- „Teil geändert“: Eine Reihe, die um genau eine Teilung verschoben ist, wird nicht erkannt; Simultanbahnen
  melden nichts; die Eintauchstellen der Nut gehen nicht mit.
- Prüfen: Ein Schaft bis 0,5 mm dicker als die Schneide bleibt schräg und an der Stange ungemeldet; ein Halter
  zählt bei „Spannmittel höchstens bis Z“ nicht mit. (Übergänge zwischen zwei Operationen: seit 0.478.0 geprüft.)

**Braucht erst Manuels Ja** (mit Bild und Zahlen, Vorwahl bleibt bis dahin):
- Rundung des Rundgewindes mittig, je Stufe eine Bahn statt mehrerer: rund 91 statt 260 min bei gleichen
  Schnittwerten; die größte Last je Bahn steigt von 1,93 auf 2,00 mm².
- Rundum schlichten mit der Stirn des Schaftfräsers und Y-Versatz statt enger Kugelspirale.
- Aufspannung vorschlagen; Unterkanten von oben rückwärts brechen – beides erst an Teilen zählen.

**Später:** leere Strecken beim Rundum schruppen mit Y (Geist 7–10 von 118 min, nach den Korrekturen mit
Y); neben Wänden im Schnittvorschub statt im Eintauchvorschub hinab (Geist 3,6 min, nur Kugeln); Kugel
Ø 5 in einer Bodenrundung R 3 lässt neben der Wand 0,12 mm stehen statt der Grathöhe 0,01.

**Verworfen, nicht noch einmal versuchen:**
- „Äquidistant“ mit den Wänden über 78° als Höhenlinien vorweg, auch Wand für Wand: am Geist Rohbahn 144
  statt 56 min, 2360 statt 673 Eilgänge. Offen bleibt ein anderer Weg gegen die 8–10 min doppelter
  Wandwege.
- Halte an Knicken (1,9 von 59,7 min), Glätten der Ringe (unter 1 min), kurze Ringstücke verbinden
  (0,1 min), Bohrreihenfolge und Werkzeugwechsel in 3 Achsen (unter 30 s je Teil).
- Ebene R beim Bohren aus dem Materialstand: meist 1–30 s je Teil, dafür Gefahr beim Queren.

## 13b. Im Freien schnell – alle Strategien (P-2026-10-04-39)

Manuel (2026-10-04): „wenn es frei ist und da kein Material ist … muss ich nicht langsam fahren,
gib Gas bis kurz davor, bevor es wieder langsam weiter geht .. bei allen Strategien .. egal was
das ist“; die Geschwindigkeit dafür gehört zur Maschine.

- `freiwege.schneller`: Die Bahn der Operation wird im Materialstand vor ihr abgefahren (Sehnen
  von 1 mm, `restmaterial.Quader`). Eine Sehne auf gleicher Höhe im Vorschub ist frei, wenn im
  Umkreis R + 1 mm nichts über der Spitze steht – das Teil zählt als Material, an Wänden und über
  dem Aufmaß bleibt der Schnittvorschub; geprüft wird gegen den Stand vor dem Satz (was er selbst
  wegnimmt, zählt noch). Wege, die die Strategie schon als frei schneller fährt (Rückwege mit
  3 × F), gelten als frei. Freie Stücke ab 5 mm fahren mit dem Freivorschub – G1, nicht G0
  (der fährt auf vielen Steuerungen keine Gerade) –, die letzten 2 mm vor dem nächsten Material
  langsam (das Bremsen davor macht die Vorausschau der Steuerung). Eilgänge, Eintauchen und
  Rampen bleiben; ein Bogen nur ganz.
- **Das Fertigteil (P-2026-11-06-16, berichtigt P-2026-11-13-02):** Mit `quader.soll` zählt für
  den Freivorschub nur, was über dem Fertigteil steht – eine fertige Wand daneben ist kein
  Material. Zwei Grenzen dazu, beide in der Gegenprüfung vom 13.11. gefunden: (1) Kommt der Fräser
  bis auf eine Zelle des Rasters an eine fertige Wand heran (Abstand ≤ R + Raster), zählt sie doch
  – ein Aufmaß, das schmaler ist als das Raster, steht zwischen zwei Knoten und ist nicht zu sehen
  (Wand bei x 50, Raster 0,5, Aufmaß 0,3: der Schlichtzug lief 120 mm im Freivorschub). (2) Für
  einen neuen Weg (unten bleiben) zählt das Fertigteil immer ganz als Hindernis – sonst ging er in
  der Tiefe quer durch eine fertige Rippe.
- Der Freivorschub: der kleinste Höchstvorschub der Linearachsen der Maschine des Jobs (die
  gemerkte, aus dem Maschinen-Speicher – ohne die Datei zu öffnen); ohne Maschine oder Wert
  10 m/min. Eine neue Linearachse bekommt beim Anlegen 10 m/min, solange keiner eingetragen ist
  (`maschine.VORSCHUB_MAX_VORGABE`; Manuel: „wenn nichts drinnen steht .. dann halt 10 m/min als
  Standard setzen in der Maschine beim Anlegen“, P-2026-10-04-40). Mit „Adaptiv – schneller
  Freivorschub“ am Räumen gilt dessen Wert, höchstens der der Maschine.
- Gilt beim Rechnen der Operation (Räumen, Planfräsen, Kontur, Nut, 3D-Schruppen; seit
  P-2026-10-04-44 auch 3D-Schlichten – nicht gekippt –, Bleistift, Entgraten). Seit
  P-2026-10-04-45 rechnen die Zeiten im Assistenten ihn mit (`gui_bearbeitung._zeit_im_freien`,
  im Materialstand, den der Assistent dem Block gibt; ohne ihn wie bisher) – der Wettbewerb
  vergleicht so die Zeiten der Operationen. Am Testteil: Räumen 1,36 → 1,30 × Ziel, Planfräsen
  127 → 103 % langsamer.
- **Unten bleiben, knapp abheben (P-2026-10-04-59):** Hebt eine Bahn am Ende eines Laufs im
  Eilgang ab, fährt hinüber und taucht senkrecht auf derselben Höhe oder tiefer wieder ein, fährt
  sie auf ihrer Höhe hinüber, wenn der Weg dort im Umkreis R + 1 mm frei ist; sonst nur 2 mm
  (`LINK_LUFT`) über das höchste Material in diesem Umkreis statt bis zur Sicherheitshöhe – beides
  nur ganz über dem Rohteil (daneben könnten Spannmittel stehen). Am Testteil beim 3D-Schruppen
  (jeder Lagenwechsel in der Mulde: 15–23 mm hinauf für 3–10 mm hinüber): Hub 315 → 37 mm,
  Eilgang 417 → 143 mm, 0,53 → 0,50 min; Räumen und Kontur je ein Abheben niedriger.
- **Tiefer im Eilgang (P-2026-10-04-61):** Endet ein Eilgang über einem senkrechten Eintauchen,
  geht er senkrecht weiter hinab bis 2 mm über das Material unter der Stirn (Radius und eine
  halbe Zelle des Rasters – eine Wand mit Aufmaß daneben zählt nicht). Die Bahn weiß nicht, was
  sie selbst schon geräumt hat: An der Platte (Räumen über Oberseite und Tasche in einer Bahn)
  tauchte sie viermal 23 mm mit 298 mm/min durch die schon geräumte Tasche – Eintauchen durch
  Luft 133 → 89 mm (an zwei Stellen ohne Aufmaß zur Wand bleibt es vorsichtig).
  **Auch am Rand und neben dem Rohteil (P-2026-10-18-100):** Bis dahin nur ganz über dem Rohteil
  („daneben könnten Spannmittel stehen“). Manuel, 2026-10-18: „was hilft da langsames fahren ..
  wenn der bediener diesen wert nicht angibt .. ??? muss er es soweit ausspannen das man da fahren
  kann ... im einstellblatt muss natürlich vermerkt werden maximal entfernung von z0 … ein wert
  für jeden fräser“. Jetzt geht der Eilgang auch dort hinab; das Einrichtblatt nennt je
  Aufspannung „Neben dem Rohteil: T1 bis Z … (… mm unter der Oberkante) – Spannmittel und Backen
  dort höchstens bis Z …“ (`spannung.neben_dem_rohteil`, `einrichtblatt.neben_text`) und weist
  darauf hin, wenn „gespannt“ höher eingetragen ist. Am Geist (3 Achsen, 3D-Schlichten): der
  längste Abstieg im Vorschub 86 → 42,5 mm (der Rest ist Schneiden an steilen Wänden).
  **Unten bleiben auch am Rand (P-2026-10-25-12):** Ein Weg hinüber auf derselben Höhe ragt nur
  über den Rand, wenn sein Anfang oder sein Ende schon hinausragt (Quader, Zylinder) – deren Tiefe
  steht schon im Einrichtblatt. Am Geist beim 3D-Schruppen von oben: 495 Abheben bis über das
  Rohteil fielen so weg, Hub 45,4 → 23,7 m, Eilgang 69,3 → 45,7 m.
- Gemessen: Testteil Räumen T1 10,27 → 9,59 min (2,8 m schnell); Zapfen Planfräsen 3,29 → 2,85
  min. Im Schnellen nichts abgetragen (nachgefahren, 0 mm³).

## 14. Manuels Räumen: Stiche und Ringe, Nut und Schleifen (2026-10-03)

Manuel sah die Bahn des Räumens am Testteil (Bild je Lage: Reihenfolge in Farbe, Eilgang rot,
Eintauchen grün) und zeichnete, wie er fahren würde. Zwei Bilder, zwei Muster:

- **Lage 10, um die Insel** (adaptiv: die Spirale vom Rohteilrand her, links im schmalen Band
  wellig – „das versteh ich nicht, warum macht man das?“): *Rot* die Ecken und Streifen des
  Rohteils Stich für Stich wegräumen, „so dass die Entfernung zur Kontur die gleiche ist wie die
  kleinste Stelle von der Kontur zum Rohteil“; *blau* dann Ringe exakt der Kontur entlang,
  Schritt ae, bis zum Aufmaß; die Wellen „schön mit Schnellvorschub“ zurück.
- **Lage 22, die Insel oben** (adaptiv: Spirale zur Stufe hin, der letzte Gang an der Stufenwand
  wellig): *Blau* zuerst eine Nut an der Stufenwand entlang, in Halbkreisen wie die offene Nut;
  *rot* dann geschlossene Schleifen, die von beiden Rändern – Inselkante und Nut – nach innen
  wandern, bis die Mitte frei ist; *schwarz* die Mulde dabei mitnehmen, so weit Rampe und ap
  erlauben. (Den ersten Anlauf – Versätze der Stufe mit Enden in der Luft – hatte ich falsch
  verstanden.)

Ihn interessierte die Zeit. Prototyp (Raster, eigene Zeichnung, derselbe Prüfstand): Lage 10
6,91 statt 6,65 min (+4 %), Lage 22 3,44 statt 3,35 (+3 %), Eingriff höchstens 1,1 statt
1,7 ae auf der Insel oben. Manuel: „wir nehmen sie mit auf … definitiv“.

### 14.1 Die Regeln (gebaut, P-2026-10-03-31 und -32, Variante „stiche“ in `raeumen_bahn`)

Je Lage (`_ringe_stiche`), auf dem Raster des Feldes (`_Feld`, 0,5 mm) mit dem Materialstand:

1. **Alles Gesperrte ist eine „Insel“** – die Insel auf der Platte wie die Stufe am Rand der
   Insel: Die Stiche sind die Versätze des Gesperrten, von außen nach innen. (P-31 unterschied
   Inseln und Seitenwände und fuhr an Seitenwänden Manuels zweites Muster – Nut in Bögen,
   Schleifen nach innen –; verworfen in P-32, siehe 14.2.) Material, das die Stiche wegnehmen
   können: Rohteil, das die Stirn von einer erlaubten Stelle aus trifft, ohne das Aufmaß an der
   Wand und eine Zelle – sonst zählt die Wand selbst im Raster als Streifen, und ein Stich führe
   an einer bündigen Wand in der Luft entlang.
2. **Ohne Gesperrtes** (die Oberseite eines Klotzes): die Ringe vom Rohteilrand her
   (`_ringe_vom_rohteil`, genau, mit Bögen).
3. **Stiche und Ringe** (`_stiche_um_inseln`): die Höhenlinien des Abstands zum Gesperrten bei
   j · ae (die Ringe davor um eine Zelle nach innen, damit der Schritt auf den genauen Ring am
   Aufmaß ae bleibt), von außen nach innen. Je Höhenlinie die Stiche: die Läufe, unter deren
   Stirn in ihrem eigenen Streifen [L − R, L − R + ae] noch Material steht (Lücken bis 2 R im
   Vorschub durchfahren). Ist der ganze Ring so ein Lauf, ein Ring. Ein Stich ist dran, wenn
   kein Stich weiter außen (bis 2 R + ae) mehr offen ist, dessen Streifen unter seiner Stirn
   liegt (`blockiert`); von den fertigen der nächste am Weg, ein Ring beginnt an der Stelle, die
   der Spitze am nächsten liegt, gleitend über 2 R (`_schwenke_ein`) statt quer in den
   Streifen. Die Läufe fährt `_Lage._lauf` wie bisher (Anfahrt als kleiner Bogen,
   STICHE_ANFAHRT · R statt des Viertelkreises mit R; der Schritt auf den genauen Ring darf
   das Band dort unter der Stirn haben, das er gleich nimmt).
4. *(entfällt – die Schleifen, P-32)*
5. **Rücklauf unten** (`_Lage._rueckweg_aussen`, `_rueckweg_frei`): Ist im Kasten um die Spitze
   und den Anfang des nächsten Stichs (um R breiter) nichts mehr und nichts gesperrt, gerade im
   Eilgang auf der Lage. Sonst, wenn beide neben dem Rohteil stehen, außen herum auf dem
   Rechteck R + 2 mm neben dem Rohteil, achsparallel (auch ein Eilgang, der die Achsen einzeln
   fährt, bleibt so draußen). Sonst der kürzeste Weg durchs Freie im Raster (`_geodaetisch`),
   in so wenige gerade Sätze gefasst, wie der Korridor frei bleibt – im Eilgang, wo der Kasten
   frei ist, sonst im Schnellvorschub (3 × F, G1 wie in der Nut); wird der Weg im Schnellvorschub
   länger als 3 D, hinauf, hin, hinab (das ist dann schneller). Auf der Insel oben liegt
   zwischen zwei Stichen die Insel: dort hebt es ab, rund 25-mal.
6. **Eckenbögen** (`_Lage._bahn_mit_ecken`): An einer scharfen Ecke zur Materialseite (ab 45°,
   Richtung über 2 mm vor und nach der Ecke gemessen – die Höhenlinien wellen sich im Raster um
   Hundertstel) schnitte der Fräser beim Drehen auf der Stelle die Sichel zwischen der Ecke des
   Rings davor (C1, d = ae ÷ sin(α/2) außen) und dieser (C2) auf einmal (Last bis 3 ae).
   Stattdessen hält er vor der Ecke bei Q1 (Lot von C1 auf die Gerade), fährt über C1 nach innen
   und um C1 Bögen, je ae weiter hinaus bis d, von der Normalen der zweiten Geraden zu der der
   ersten (Gleichlauf), zurück über die Innenseite im Schnellvorschub, dann zur Ecke und weiter.
   Nur, wenn in der Sichel noch Material steht (`_sichel_leer`), und nicht in der dünnen Lage
   (ae = R). Am Testteil kommt keine Ecke dran: Die Spitzen der Versätze an der Innenrundung
   liegen in der Luft, die Ecken der Schleifen in der Nut.
7. **Enge Bögen von dem Material weg** (`_enge`): Biegt der Ring mit dem Radius ρ nach links
   (Material rechts), ist der Streifen außen (ρ + R − ae/2) ÷ ρ mal so lang wie der Weg der Mitte
   – an der Innenrundung R 16,4 des Testteils das 2,2-Fache. Dort fährt der Satz mit so viel
   weniger Vorschub, dass die Last je Zeit bei 1,25 ae bleibt (`anteile` in
   `kontur_bahn._bahnpunkte`); `last()` rechnet den Vorschubanteil mit (Volumen je mm ×
   Anteil). Zwischenstiche (halbes ae, nur an der engen Stelle) waren schlechter: 62-mal
   abheben, 14,4 min.
8. **Zuletzt** der Ring am Gesperrten, wo noch etwas steht (`_ringe_um_inseln`, `nur_rest`).
9. **Wahl:** nur auf Vorgabe (Eigenschaft „Variante“ = „stiche“; D-1). Taschen (geschlossene Kontur) bleiben bei den Ringen von innen nach außen
   (`_flaeche`: Tasche → „inseln“).

### 14.2 Gemessen (Testteil, Ø 12, ae 1,5, drei Höhen, Prüfstand)

| | adaptiv | stiche (P-32) | P-31: Nut + Schleifen | Prototyp |
| --- | ---: | ---: | ---: | ---: |
| Lage 10 (um die Insel) | 6,64 min, Luft 4 %, Halte 172 | 8,18 min, Luft 6 %, Halte 540, Vorschub 5,82 statt 6,63 m | 8,18 | 6,91 min, Halte 181 |
| Lage 22 (Insel oben) | 3,35 min, Luft 12 %, Eingriff bis 1,7 ae | 3,79 min, Luft 13 %, Halte 304, 25-mal hinauf, Eingriff bis 1,47 ae | 4,07 min, Luft 21 %, Halte 790 (≈ 100 Bögen), Schleifen zackig | 3,38 min, Eingriff bis 1,1 ae |
| Lage 32 (Stufe, 1 mm) | 0,29 min | 0,40 min | 0,40 | – |
| zusammen | 10,28 min, Last bis 1,42 ae | 12,37 min (+20 %), Last bis 1,47 ae, 0 Rampen, Rest 0, nichts ins Teil | 12,56 min | ≈ 10,6 min |

Manuel zu P-31, Bild der Insel oben: „warum fährt das so seltsam“ – die Schleifen aus dem
Raster zackig (Treppen aus 0,5-mm-Sätzen entlang der schrägen Kante, springender Vorschub),
die Nut ein dicker Schlauch aus 100 D's, die ersten vier Schleifen in der Luft neben der
Kante; „müssen wir nicht verwenden, wenn's länger dauert und nicht schonender ist“. Darum P-32:
an der Stufe dieselben Stiche wie um die Insel (Versätze der Stufe von der Inselkante her, aus
der Luft hinein, in die Luft hinaus) – 3,79 statt 4,07 min, Eingriff 1,47 statt 1,67 ae, ohne
Zickzack. Die Nut und die Schleifen sind aus dem Code (git: P-2026-10-03-31).

Wo die 20 % bleiben: Der Vorschubweg ist kürzer als bei adaptiv; die Zeit kostet das
Zeitmodell (`fahrzeit`: Halt vor und nach jedem Eilgang, 540 statt 172 Halte auf der Lage 10 –
je Stich die Anfahrt, der Rücklauf außen herum in 3–4 Sätzen; auf der Insel oben je Stich
hinauf und hinab) und der kleinere Vorschub an der Innenrundung. Eine Steuerung mit
Vorausschau im Eilgang (Siemens G64, LinuxCNC) hält an den Ecken des Rücklaufs nicht; das
Modell rechnet zu Manuels Ungunsten (W-001, Stufe 4d: „die Achsen fahren einzeln, jede hält“).
Zapfen 50 × 50: 3,74 statt 2,43 min (adaptiv gewinnt).

### 14.3 Offen (Entscheidungen für Manuel)

- **D-1 Der Vorzug – entschieden** (Manuel, 2026-10-03, nach dem Bild der Insel oben: „nimm
  das wieder raus, wir lassen adaptiv … und es nächste Mal bitte erst mit mir besprechen“):
  kein Vorzug, ohne Vorgabe rechnet „stiche“ nicht mit (P-2026-10-03-33). Die Variante bleibt
  als Wahl in der Eigenschaft „Variante“; die Regel: Was das Addon von sich aus wählt, wird
  vorher mit Manuel besprochen.
- **D-2 Das Zeitmodell im Eilgang:** Hält Manuels Steuerung vor und nach jedem G0? Wenn nicht,
  sollte `fahrzeit` Eilgänge wie Vorschubsätze durchfahren lassen (Ecke ab 15°) – das nähme
  der Variante den größten Teil der 22 %.
- **D-3 Die Mulde** (schwarz in Bild 2): Die Stiche über der Mulde hinab, so weit Rampe und ap
  erlauben – nicht gebaut.
- **D-4 Taschen:** Welches Muster in einer geschlossenen Tasche – Helix in die Mitte, dann
  Ringe nach außen (heute), oder Stiche von der Wand her? Mit Bild 2 (die Tasche mit dem Ø 6).
- **D-5 Scharfe Linkskurven** (eine Insel mit einspringender Ecke): Dort bleibt in der Ecke des
  Streifens ein Rest, den der nächste Ring mit einem Schlag nimmt – noch ohne Eckenbögen.
- **D-6 Rücklauf auf der Insel oben:** Heute hebt es zwischen den Stichen ab (Weg im
  Schnellvorschub länger als 3 D). Gerade im Eilgang unten durchs Freie wäre schneller
  (Prototyp 3,38 min) – sicher nur, wenn die Steuerung G0 gerade fährt (Siemens, LinuxCNC:
  ja; Fanuc: nicht immer). Als Einstellung an der Maschine?

## 15. 5 Achsen (W-014, 2026-10-03, Nacht)

Manuel, 2026-10-03 abends: „es gibt noch genug zum Bauen … fang von mir aus mit 5-Achs-Strategien
an … mach einfach weiter, bis ich guten Morgen sage“. Begonnen mit 4.4 Punkt 1 – **3+2 indexiert**
–, weil alles Weitere (simultan, Anstellwinkel) darauf aufbaut und weil damit jede Strategie, die
das Addon schon hat, auf schrägen Flächen fräsen kann. Was das Addon ohne Vorgabe wählt, bleibt
unberührt (Manuel, 2026-10-03: „es nächste Mal bitte erst mit mir besprechen“): 3+2 entsteht nur,
wenn jemand eine Ebene schwenkt.

### 15.1 Das Bild

Ein Zerspaner an einer 5-Achs-Fräse spannt das Teil einmal und **schwenkt die Ebene**: Die
Rundachsen drehen das Teil (oder den Kopf), bis das Werkzeug senkrecht auf der schrägen Fläche
steht; dann fräst er dort wie an einer 3-Achs-Maschine – planen, räumen, Kontur, bohren. Das ist
im Addon schon fast da: Der Assistent „Bearbeitung“ kann das Teil im Job drehen („Unten liegt“,
12.6) und eine zweite Aufspannung anlegen. **Eine geschwenkte Ebene ist eine Aufspannung, die
die Maschine selbst dreht** – ein eigener Job, dessen Modell so liegt, dass die gewählte Fläche
nach oben zeigt. Darin rechnet jede Strategie unverändert (auch FreeCADs Bohren), der
Materialstand gilt, der Prüfstand misst.

Was der Job dazu weiß (Eigenschaften in der Gruppe „5-Achs“):
- **Grundjob** – der Job, in dem das Teil auf dem Tisch liegt, wie es gespannt ist;
- **Ebene** – die Lage der Ebene im Grundjob (Placement: Ursprung und Achsen der Ebene in
  Koordinaten des Grundjobs; Z der Ebene = die Außennormale der Fläche = die Werkzeugachse);
- **Rundachsen** – die Stellung der Rundachsen dafür („A30 C90“), aus der Maschine gerechnet.

### 15.2 Was gerechnet wird (`schwenken.py`)

- **Ebene aus einer Fläche:** Z = Außennormale; X = die Richtung von X des Grundjobs in der Ebene
  (steht X senkrecht auf der Fläche: Y); der Ursprung auf der Fläche (die Projektion des
  Ursprungs des Grundjobs, oder der Punkt der Fläche, der ihm am nächsten liegt).
- **Rundachsen:** die Stellung, in der die Werkzeugachse gegen das Werkstück die Normale der
  Ebene ist – aus der Kette der Maschine (`reichweite.Pruefung`), numerisch über beide
  Rundachsen (grob im Raster, dann genau); von mehreren Lösungen die innerhalb der Grenzen mit dem
  kleinsten Schwenkwinkel. Ohne Maschine: Tisch/Tisch A (um X), C (um Z), Drehpunkt im Nullpunkt
  des Grundjobs – A = arccos n_z, C = atan2(n_x, n_y).
- **Programm ohne Schwenkzyklus** (für Steuerungen ohne: LinuxCNC, Mach): je Punkt der Ebene q →
  p = Ebene · q im Grundjob → die Stellung der Achsen mit den Rundachsen der Ebene → der Punkt im
  Programm, wie eine Steuerung ohne TCPM ihn liest (`kinematik`: X, Y, Z wie mit den Rundachsen
  auf 0). Bögen bleiben Bögen, wenn die Ebene im Programm in XY liegt (Tisch/Tisch), sonst
  Geraden.
- **Programm mit Schwenkzyklus** (Siemens 840D: CYCLE800, Arbeitsvorbereitung 10/2015,
  S. 678–681): `CYCLE800(1,"<Schwenkdatensatz>",0,27,X0,Y0,Z0,A,B,C,0,0,0,-1,0,1)` – Freifahren Z,
  neu, Modus 27 = achsweise in der Reihenfolge Z, Y, X, Bezugspunkt = Ursprung der Ebene im
  Grundjob, die Winkel aus der Lage der Ebene; danach die Sätze der Ebene, wie sie sind; am Ende
  `CYCLE800()`. Die Steuerung rechnet Rundachsen und Werkzeuglänge selbst (TCARR aus dem
  Schwenkdatensatz) – der Nullpunkt bleibt am Teil, wie der Bediener ihn kennt.

### 15.3 Stufen (je ein Patch)

- **F1 Rechenkern** (`schwenken.py`): Ebene aus Fläche, Rundachsen aus der Maschine und ohne,
  Punkte ins Programm ohne Zyklus, CYCLE800-Winkel; Prüfung an einem Teil mit 30°-Schräge.
- **F2 Ebene als Job:** `lege_an(grundjob, flaeche)` – Klon des Modells gedreht, Rohteil als
  gedrehter Quader (der Materialstand liest ihn als Körper), Eigenschaften „5-Achs“. Jede
  Strategie rechnet darin; Prüfung: Räumen der Schräge, im Grundjob nachgemessen.
  **Gebaut:** P-2026-10-03-36 – das Rohteil ist ein Klon des Rohteils des Grundjobs, mit der
  Ebene gedreht (`createResourceClone`); ein gedrehter Kasten zählt im Materialstand als Körper
  (`materialstand._ist_quader`). Am Block mit 30°-Schräge: Räumen der Schräge 2,9 min, kein Rest,
  kein Einschnitt.
- **F3 Programm:** „Programm schreiben“ für einen Job mit Ebene – Siemens mit CYCLE800, die
  anderen ohne Zyklus; der Grundjob mit seinen Ebenen in einem Programm.
  **Gebaut:** P-2026-10-03-37 – `Steuerung.schwenken`/`schwenken_aus` (Siemens
  `CYCLE800(1,"",0,27,…,-1,0,1)` / `CYCLE800()`, editierbar wie jeder Befehl), Haken
  „Mit dem Schwenkzyklus der Steuerung“; ohne Zyklus vorher zum Wechselpunkt, `G0 A… C…`, die
  Sätze gerechnet, danach die Rundachsen auf 0. `abschnitte(grundjob)` nimmt die Ebenen des
  Grundjobs mit (D-4 unten).
  **Nachgezogen:** P-2026-10-03-43 – „Programm schreiben“ rechnet die Ebenen ohne Zyklus mit
  der gewählten Maschine, je Werkzeug mit seiner Länge (`gui_programm.abschnitte_mit_maschine`,
  `pp.abschnitte(job, Operation → Maschine)`): bis dahin rechnete es ohne Maschine (Tisch A, C um
  den Nullpunkt), „Auf der Maschine prüfen“ aber mit ihr – Prüfung und Programm konnten
  verschiedene Zahlen haben. Passen die Rundachsen am Job nicht zur Maschine, neu gelöst
  (`passende_rundachsen`). Am Schwenkkopf (die Ebene im Programm nicht in XY) schreibt die
  Umrechnung Bohrzyklen aus (G73, G81, G82, G83, G85, G89; G83 in Hüben, 0,5 mm vor der letzten
  Tiefe wieder an) statt abzulehnen; nach einem Zyklus steht das Werkzeug auf seiner
  Rückzugshöhe (G98/G99) – bis dahin auf der Tiefe, ein folgendes „G0 X Y“ wäre dort quer
  gefahren. Kopf/Kopf geprüft: Programm und Prüfen fahren dieselben Sätze, die Spitze erreicht
  den Bohrungsgrund.
  Rechnet das Fenster eine Ebene ohne die Kette einer Maschine mit zwei Rundachsen (keine
  gewählt, eine 3-Achs-Fräse), sagt ein Hinweis unter der Vorschau, dass der gedachte Tisch A, C
  um den Nullpunkt gilt (P-2026-10-04-04).
  **Nachgezogen:** P-2026-10-03-52 – steht die Maschine nach dem Wechselpunkt mit Z in MKS ganz
  oben (oder einem Befehl wie F_HOME), schwenkt sie dort: kein „G0 Z…“ mehr hinunter auf die
  Schwenkhöhe davor, beim Zurückschwenken ebenso (`postprozessor._wechselpunkt_oben`,
  `befehle_ohne_zyklus(…, schon_oben=)`). In WKS bleibt die Schwenkhöhe.
- **F4 Auf der Maschine prüfen:** Reichweite, Abfahren, Kollision für einen Job mit Ebene – die
  Sätze ohne Zyklus gerechnet, mit den Rundachsen der Ebene.
  **Gebaut:** P-2026-10-03-38 – `reichweite.operationen_mit_ebene` (der Grundjob mit seinen
  Ebenen), `Pruefung.befehle` (die Sätze ohne Zyklus mit dieser Maschine und diesem Werkzeug;
  passen die Rundachsen am Job nicht zur Maschine, neu gelöst), `grundjob_von` für Nullpunkt,
  Modell und Rohteil (Abfahren, Kollision). Am Tisch/Tisch-Beispiel: A1 auf −30°, die Spitze
  am gedrehten Werkstück genau auf der Bahn der Ebene, nirgends unter der Schräge.
  **Nachgezogen:** P-2026-10-03-41 – an allen drei 5-Achs-Beispielen geprüft (Tisch/Tisch,
  Kopf/Tisch mit B, Kopf/Kopf). Ohne Zyklus fährt das Programm vor dem Schwenken auf die
  Schwenkhöhe (`schwenkhoehe`: die höchste Ecke des Rohteils in allen Zwischenstellungen der
  Rundachsen + 20 mm), auch ohne Wechselpunkt; der erste „G0 Z…“ einer Operation ohne X, Y
  erfindet keinen Punkt X0 Y0 der Ebene mehr (er fuhr quer durchs Teil) – auf der Schwenkhöhe
  über den ersten bekannten Punkt, dann die Achse der Ebene entlang hinunter. „Auf der Maschine
  prüfen“ fährt das Hochfahren und Schwenken mit (`_bahn(start=…)`), die Kollision prüft es.
  Am Beispielteil `beispiele/schwenkteil_5achs.FCStd` (Schräge mit Tasche, 45°-Fläche mit
  Bohrung, Tasche oben; Szenario `szenario_schwenkteil`): nichts stößt an. Fand dabei: Ohne
  Wechselpunkt wechselt die Maschine, wo sie steht – der Bohrer T2 (34 mm länger als T1)
  steckte dann im Teil; der Befund sagt das jetzt dazu (`kb.wechsel_ohne_punkt`, D-5).
  **Im Abspieler:** P-2026-10-03-55 – die Operationen einer Ebene stehen in der Auswahl als
  „Räumen T1 (3) – Ebene A−45 C−90“ (`OperationAbfahrt.ebene`).
  **Kopf/Kopf nachgeprüft:** P-2026-10-03-57 – das Schwenkteil auf der Kopf/Kopf-Maschine: Die
  Kollision meldete beim ausgeschriebenen G83 den Wiedereinstieg zwischen den Hüben („berühren
  sich im Eilgang die Schneide von T2 und das Teil“) – die Bohrung im fertigen Teil ist so groß
  wie der Bohrer. Jetzt zählt die Schneide gegen das Teil nicht in einem Eilgang, der ganz auf
  geraden Vorschubwegen derselben Operation liegt (`kollision._auf_wegen`). Dazu meldet die
  Reichweite dort ehrlich: Z1 bräuchte −263,6 mm, die Grenze ist −250 (die 45°-Ebene mit
  geneigtem Kopf) – eine Grenze der Beispielmaschine.
- **F5 Assistent:** in „Bearbeitung“ Schritt 1 an einer 5-Achs-Maschine „Ebene schwenken:
  Fläche anklicken“ – der neue Job mit der Ebene, die Rundachsen in einem Satz.
  **Gebaut anders:** P-2026-10-03-39 – ein eigener Befehl „Ebene schwenken (3+2) …“ statt eines
  Umbaus am Assistenten: schräge Fläche anklicken, das Fenster nennt Grundjob, Maschine und grün
  „Face3: 30° geschwenkt → A−30 C0“; „OK“ legt den Job an (die Maschine des Grundjobs mit),
  zeigt sein Modell (die Fläche oben) und öffnet „Bearbeitung“ darin, die Fläche gewählt.
  Szenario `szenario_schwenken`: bis „Auf der Maschine prüfen“ auf der Tisch/Tisch-Maschine.
  **Schräge Bohrungen:** P-2026-10-03-42 – statt einer ebenen Fläche geht auch die Wand einer
  Bohrung (eines Zapfens): Z der Ebene ist ihre Achse zum offenen Ende (hinter dem Ende auf der
  Achse, zwei Durchmesser weiter, kein Material; bei Durchgangsbohrungen das Ende, das mehr nach
  oben zeigt), die Ebene geht durch die Mitte dieses Endes (`achse_der_wand`). Für Bohrungen, um
  deren Eintritt keine ebene Fläche ist (in einer Rundung, an einem Zylinder).
  **Im Assistenten:** P-2026-10-03-44 – eine gewählte schräge ebene Fläche (nicht waagerecht,
  keine senkrechte Wand, nicht nach unten) steht in der Liste als „30° schräg – im Job nicht,
  geschwenkt ja“, darunter ein Satz und der Knopf „Ebene schwenken (3+2) …“: schließt den
  Assistenten ohne anzulegen und öffnet „Ebene schwenken“ mit der Fläche, im Grundjob. In einem
  gerade erst entstandenen Job (noch nicht angelegt) stand anfangs nur der Satz: erst „Anlegen“;
  seit P-2026-10-10-40 ist der Knopf auch dort und behält den neuen Job ohne Operationen (Manuel,
  2026-10-10, an einer Bohrung in einer Schräge: „Ich will nur dass Loch da fräsen“;
  `szenario_loch_schraeg`). Dabei
  gefunden: `getStandardButtons` im Fenster „Ebene schwenken“ warf seit P-39 unter PySide6 einen
  TypeError (`int(...)`), FreeCAD zeigte die Knöpfe nicht – die Szenarien riefen `accept()`
  direkt und merkten es nicht. `scripts/oberflaeche_testen.sh` lässt ein Szenario jetzt
  scheitern, wenn im Log ein Traceback aus dem Addon steht.
  **Bestückung:** P-2026-10-03-45 – Grundjob und Ebenen sind ein Programm, also eine
  Bestückung (`bestueckung.aufspannung`): Doppelt belegte Plätze, „Platz für …“ und Umlegen
  sehen alle Jobs der Aufspannung; das Fenster „Bestückung“ sagt es in einem grauen Satz.
  **Im Bild:** P-2026-10-03-46 – öffnet der Assistent in einem Job einer Aufspannung mit Ebenen,
  sind nur dessen Teil und Bahnen sichtbar, die der anderen Jobs nicht (`gui_schwenken.zeige_job`;
  „Abbrechen“ stellt es zurück) – bis dahin lag im Grundjob das gedrehte Teil der Ebene im Bild.
  **Keine doppelte Ebene:** P-2026-10-03-48 – gibt es zur angeklickten Fläche schon eine Ebene
  mit derselben Normalen (dieselbe Fläche, oder eine parallele), sagt das Fenster es, und OK
  öffnet sie (mit „Bearbeitung“ darin), statt einen zweiten Job anzulegen.
  **Ebene aus Winkeln:** P-2026-10-03-50 – ohne passende Fläche Neigung und Richtung
  (`normale_aus_winkeln`, `lege_an(…, winkel=)`), die Ebene durch den Nullpunkt des Grundjobs;
  im Fenster „Oder Winkel“ mit „Übernehmen“. Für einen angestellten Kugelfräser, eine Bohrung
  unter einem Winkel, oder um einen Halter von einer Wand wegzukippen.
- **F6 danach:** der Materialstand über Ebenen hinweg, simultan (Flanke, Anstellwinkel).
  **Materialstand gebaut:** P-2026-10-03-40 – eine Ebene beginnt, wo nach dem Grundjob und den
  Ebenen davor noch Material steht: je Säule ihres Rasters von der Oberkante des gedrehten
  Rohteils hinab der erste Punkt (0,25 mm Schritt), der in allen Höhenfeldern davor unter der
  Höhe liegt; eine Stufe höher als gefunden (lieber Material sehen). Die Kennung trägt die Stände
  davor – ändert sich der Grundjob, rechnet die Ebene neu (gui_materialstand). Am Block: das
  Räumen der Schräge nach dem Räumen der Oberseite 2,8 statt 3,2 min. Simultan: zu besprechen.

### 15.4 Zu entscheiden (Manuel)

- **D-1 Schwenkdatensatz:** Wie heißt er an einer Siemens mit Schwenkkopf/-tisch („TC1“)? Heute
  eine Einstellung beim Postprozessor, vorbelegt leer (ein Datensatz).
- **D-2 Richtung:** CYCLE800 `_DIR` −1 (kleinerer Wert der ersten Rundachse) – oder +1?
  Nachgedacht (2026-10-04 nachts): Mit `_DIR` wählt die Steuerung zwischen den zwei Stellungen
  (etwa A−20 C10 oder A+20 C190); „Auf der Maschine prüfen“ fährt die Stellung, die das Addon
  rechnet (der kleinste Schwenk). Fest −1 passt nur, wenn die erste Rundachse dabei den
  kleineren Wert hat. **Vorschlag:** `_DIR` je Ebene passend zur gerechneten Stellung – dafür
  die Frage: Welche Rundachse ist in deinem Schwenkdatensatz die erste (A oder C, bzw. B)?
  Schon gebaut (P-2026-10-04-05): Bei gleich weitem Schwenk wählt `Maschine.loese` den kleineren
  Wert der ersten Rundachse (bisher entschied die Suchreihenfolge) – wie `_DIR` −1.
  Beispiel, wo es auseinanderläuft (2026-10-04 nachts): Kopf/Tisch-Beispiel am Schwenkteil, die
  45°-Fläche – Lösungen B45 C0 und B−45 C−180; das Addon prüft B45 C0 (der kleinere Schwenk),
  mit `_DIR` −1 nähme die Steuerung womöglich B−45 C180 – eine Stellung, die keine Prüfung
  gesehen hat. Ohne zu wissen, welche Achse „Rundachse 1“ ist, lässt sich `_DIR` nicht sicher
  setzen.
- **D-3 Ohne Zyklus:** Drehpunkt der Rundachsen aus der Maschine (die Baugruppe) – stimmt nur,
  wenn der Nullpunkt im Job zur Aufnahme passt wie in „Auf der Maschine prüfen“.
  **Entschieden** durch Manuels Antwort zu TCPM (Status, 2026-10-03 abends: „die G-Sätze ohne
  TCPM geben dasselbe Teil (die Achsstellungen rechnet das Addon)“); seit P-2026-10-03-43
  rechnet auch „Programm schreiben“ mit der gewählten Maschine.
- **D-4 Ein Programm je Aufspannung:** „Programm schreiben“ für den Grundjob schreibt seine
  Ebenen gleich mit (je Ebene einmal geschwenkt) – oder lieber je Ebene ein Programm?
- **D-5 Wechselpunkt der Beispielmaschinen:** Keine Beispielmaschine hat einen (P-2026-10-02-48:
  nicht vorbelegt, sonst hätten sich alle Zeiten verschoben). Ohne ihn meldet die Kollision bei
  jedem Wechsel auf ein längeres Werkzeug eine Berührung, die eine echte Maschine mit M6 nicht
  hat – jetzt mit dem Satz, dass es am Wechsel liegt. Vorschlag: die Beispielmaschinen bekommen
  einen Wechselpunkt Z ganz oben.

**Entschieden (Manuel, 2026-10-04):**
- **D-1, D-2:** Manuel hat keine 5-Achs-Maschine; es muss für alle gehen: „schau dir bitte im
  Netz die typische Konfiguration an und übernehme das“, und `_DIR` „muss je nach Maschine
  entschieden werden … das ist ja in der Maschinenkonfiguration eingerichtet“. → Schwenkdatensatz
  (Name, welche Rundachse die erste ist, worauf sich die Richtung bezieht) gehört an die Maschine,
  vorbelegt wie an Siemens-Maschinen üblich; `_DIR` je Ebene aus der geprüften Stellung.
  **Gebaut** P-2026-10-04-37: An der Maschine „Schwenkdatensatz“ (CYCLE800 _TC; leer – so
  übergibt man ihn, wenn die Maschine nur einen hat; „0“ wählte ihn ab) und „Richtung bezogen
  auf“ Rundachse 1 oder 2 (bei der Inbetriebnahme im Schwenkdatensatz eingestellt), beide in
  „Maschine bearbeiten“ unter „Home und Werkzeugwechsel“, nur an Maschinen mit zwei
  Rundachsen. Rundachse 1 und 2 wie im Siemens-Schwenkdatensatz (`sw.siemens_reihenfolge`):
  Tisch/Tisch und Kopf/Kopf die, die die andere trägt, zuerst; Kopf/Tisch die des Kopfs zuerst.
  `_DIR` je Ebene (`sw.zyklus_richtung`): −1, wenn die geprüfte Stellung unter den erlaubten den
  kleineren Wert der Bezugsrundachse hat (eine endlose in 0 … 360°), sonst +1. Am Kopf/Tisch,
  45°-Fläche: B45 C0 geprüft → `_DIR` +1 (fest −1 hätte B−45 C−180 genommen).
- **D-4:** ein Programm je Job – mit Sprungmarken je Bearbeitung (Siemens: Marken, die sich mit
  GOTOF/GOTOB anspringen lassen; Heidenhain: LBL), sinnvoll benannt. Im Kopf des Programms: die
  Marken mit ihrer Bearbeitung, die Werkzeuge mit Auskragung und Halter, Hinweise, wo es knapp
  wird. Einzelne Programme je Bearbeitung fände Manuel „unglücklich“. **Gebaut** P-2026-10-04-38
  (Spezifikation Steuerung, Abschnitt 12): jede Marke ein vollständiger Einstieg (Manuel: „Ja,
  jede Marke vollständig“).
- **Verkettung:** Muss der Tisch zwischen zwei Bearbeitungen stark schwenken, erst zum
  Wechselpunkt, dort schwenken, dann wieder hin – die Wege dazu geprüft.
- **D-5:** ja – die Beispielmaschinen bekommen einen Wechselpunkt, angefahren ohne Kollision.
  **Gebaut** P-2026-10-04-36: Fräsen (3 Achsen und die drei 5-Achs-Bauarten) Z ganz oben (Ende
  des Verfahrwegs, die Spindelnase 100 … 300 mm höher), die Drehmaschine X ganz außen; die anderen
  Achsen bleiben stehen. Angefahren wie bisher (Spezifikation Simulation 13): erst die Achse vom
  Teil weg, zurück zuerst die anderen. Gilt für neu angelegte Beispielmaschinen.
- **Abfahren:** Am Ende jeder Bearbeitung fährt der Fräser ins Freie, von dort darf er überallhin.
  Die Zeit zählt bis zum Ende der Zerspanung.
- **Eilgang durchs Rohteil** (Simulation 4c): bleibt so (Manuel: „habe ich ja eigentlich vorher
  schon geklärt“).

### 15.5 Aus der Aufspannung: alles Erreichbare nach Richtungen (Frage 14, 2026-10-11)

Manuel, 2026-10-11 abends: „ich gebe eine Fläche an, die in dem Spannmittel ist .. und dann wird
bearbeitet … vll kann man ja so machen, dass man Flächen anklicken kann im zweiten Auswahlfenster,
welche man bearbeitet haben will … oder Bereiche“ – auf den Vorschlag mit Bild: „ja das ist ein
toller Ablauf“; dazu „das Wort Spannmittel kann man vll noch irgendwo mit beischreiben“.

1. Schritt 1 des Assistenten „Bearbeitung“: „Unten im Spannmittel: Fläche anklicken …“.
2. `zugang.zugang` ordnet jede andere Fläche einer Richtung der Werkzeugachse zu: Stirnflächen
   ihrer Normalen, Wände (Normale quer zur Richtung) dem Mantel – senkrechte von oben, ohne Schwenk –,
   Zylinder und Kegel (Bohrung, Ecke, Zapfen) ihrer Achse, Freiform einer Richtung ohne Hinterschnitt;
   nie ins Spannmittel; freie Sicht längs der Achse (Strahlen gegen das vernetzte Teil). Oben zuerst,
   dann die Richtung mit den meisten übrigen Flächen. Eine Wand geht mit ihrem Boden (Nachbar an einer
   Innenkante), auch wenn der unerreichbar ist. Mit der Maschine nur Richtungen, in die sie schwenkt,
   die Stellung der Rundachsen wie an der Steuerung. Unerreichbar mit Grund: Maschine, Spannmittel,
   Sicht.
3. Schritt 2: das Teil eingefärbt nach Richtung, ein Klick nimmt eine Fläche heraus oder hinein,
   vorbelegt alle erreichbaren; Rot mit Grund.
4. Je Richtung eine Ebene (wie „Ebene schwenken“), darin die Strategien wie heute.

Am Schwenkteil (Unterseite im Spannmittel): alle 27 übrigen Flächen aus drei Richtungen – oben 14,
30° 10, 45° 3; Tisch/Tisch A0/A30/A45 C90, G550 A−90/A−60/A−45 B90; auf der 3-Achs-Fräse oben 14, 13
„Maschine schwenkt nicht so weit“. 0,07 s.

**Gebaut:** Schritt 1 (Beschriftung) und 2 (`zugang.py`, `tests/test_zugang.py`, P-2026-10-11-93);
Schritt 3 als Knopf „Alles aus dieser Aufspannung“ in Schritt 2 des Assistenten: wählt alles von oben,
je weitere Richtung eine Zeile in ihrer Farbe mit „Ebene schwenken (3+2) …“ (öffnet mit ihrer
Stirnfläche), Rot mit Grund; ohne 5-Achs-Maschine nur von oben (P-2026-10-11-94,
`szenario_bearbeitung_aufspannung`). Schritt 4 (P-2026-10-11-95, Manuel: „ja mach“): „Anlegen“
legt die Operationen von oben an, dann je weitere Richtung die Ebene (`schwenken.lege_an` mit der
Maschine des Jobs und seinem ersten Werkzeug, ein Schritt Rückgängig) und öffnet den Assistenten
für die erste, ihre Flächen gewählt („Ebene 1 von 2 … – 30° geneigt“); nach ihrem „Anlegen“ die
nächste, „Abbrechen“ hört auf. Vorgewählt nur, was eine Strategie nimmt – eine ebene, zylindrische
oder kegelige Fläche nicht über die Freiform-Strategien (die Spitze einer Bohrung gehört zu ihr).
`szenario_bearbeitung_aufspannung_folge`. **Offen:** die Stellungen der Rundachsen an den Zeilen
(dafür die Maschine schon in Schritt 2 öffnen).

## 16. 5 Achsen simultan (W-015)

Die gebauten Schritte stehen in 16.3. Simultan ändert, wie Bahnen entstehen und was im
Programm steht. 3+2 (Abschnitt 15) ist die Grundlage: Rundachsen zu einer Werkzeugachse
(`schwenken.Maschine.loese`), Achsen zu einem Punkt ohne TCPM (`Abbildung`), Abfahren und
Kollision mit Rundachsen je Station.

### 16.1 Wofür

- **Kugelfräser angestellt:** Senkrecht schneidet ein Kugelfräser auf flachen Stellen mit der
  Spitze – dort ist die Schnittgeschwindigkeit 0. Um 10–15° angestellt schneidet er auf dem
  Umfang: bessere Oberfläche, und er darf kürzer gespannt sein.
- **Flanke (Swarf):** eine schräge, gerade oder verwundene Wand mit dem Mantel des Fräsers in
  einem Zug statt in vielen Zeilen mit der Spitze.
- **Kanten in 3D:** entgraten oder fasen, die Fase immer senkrecht zur Kante, auch wo die Kante
  steigt.
- **Wegkippen:** tiefe Taschen und steile Wände mit kurzem Werkzeug – der Halter kippt von der
  Wand weg.

### 16.2 Was dafür gebraucht wird

- **Eine Bahn mit Achse:** je Punkt die Spitze und die Werkzeugachse (im Job). Neu gegenüber 3+2:
  die Rundachsen *entlang* der Bahn stetig – keine Sprünge um 180° in C, am Pol (Achse
  senkrecht) C halten –, innerhalb der Grenzen.
- **Ins Programm, zwei Wege:**
  - *Mit TCPM* – Siemens `TRAORI`: X, Y, Z sind die Spitze im Werkstück, die Orientierung als
    Richtungsvektor `A3= B3= C3=` (oder Rundachsen); Drehpunkt und Werkzeuglänge rechnet die
    Steuerung (Arbeitsvorbereitung 10/2015, S. 301 und 315–316; dort auch `LEAD=`/`TILT=`,
    Voreil- und Seitwärtswinkel). Fanuc `G43.4`, Heidenhain `M128`; LinuxCNC hat es nicht von
    Haus aus.
  - *Ohne TCPM* – je Punkt die Achsen aus der Kette der Maschine, wie „Auf der Maschine prüfen“
    sie schon rechnet. Das Programm gilt dann nur für diese Maschine, diese Werkzeuglänge und
    diesen Nullpunkt.
- **Vorschub:** G93 (1 ÷ Zeit) wie bei 4 Achsen.
- **Prüfen:** Abfahren und Kollision haben die Rundachsen schon je Station; dazu die Lesart mit
  TCPM (X, Y, Z = Spitze im Werkstück).

### 16.3 Stufen (Vorschlag)

- **S1 Kern:** Bahn mit Achse → Rundachsen stetig, Achsen ohne TCPM; Programm mit `TRAORI` und
  ohne. Prüfung: eine Gerade mit kippender Achse an den drei 5-Achs-Beispielen – die Spitze bleibt
  am gedrehten Werkstück auf der Bahn.
  **Gebaut ohne TCPM (P-2026-10-03-49), ohne Oberfläche:** `simultan.py` – `rundachsen_entlang`
  (der erste Punkt die beste Stellung, jeder weitere gedämpft nach Gauß-Newton vom Punkt davor
  aus: am Pol bleibt die freie Achse stehen, endlose Achsen laufen über ±180° weiter),
  `programm_ohne_tcpm`. `tests/test_simultan.py`: an allen drei Beispielen kippt die Achse von
  −20° über die Senkrechte auf +20° ohne Umschlag (Tisch/Tisch: A −20 → 20, C bleibt 90) und
  läuft 120° auf einem Kegel (C stetig bis −210°); die Spitze liegt am gedrehten Werkstück unter
  0,001 µm neben der Bahn, keine Rundachse springt. `TRAORI` (E-1) seit P-2026-10-04-55 als
  Haken „TCPM“ in „Programm schreiben“ (Spezifikation Steuerung, 12). Offen: ob C über ±180°
  hinaus programmiert werden darf (Modulo-Achse an der Steuerung?), die Strategien.
  **G93 (P-2026-10-03-56):** `programm_ohne_tcpm(…, g93=True)` – je Satz 1 ÷ Zeit aus dem Weg der
  Spitze am Werkstück (dreht sich nur die Achse: der größte Winkel in Grad wie mm); am Beispiel
  40 mm mit 10 mm/s → 4,0 s in „Auf der Maschine prüfen“.
  **Verdichten (P-2026-10-04-13):** Ohne TCPM fährt die Maschine zwischen zwei Sätzen jede Achse
  linear; dreht sich eine Rundachse, wandert die Spitze am Werkstück von der Geraden weg (ein
  Satz von 20 mm, in dem die Achse um 40° kippt: in der Mitte 5,5 mm am Tisch/Tisch, 21,7 am
  Kopf/Tisch, 18,7 am Kopf/Kopf). `programm_ohne_tcpm` halbiert solche Sätze (`verdichtet`,
  `abweichung`: die Spitze in der Satzmitte über die umgekehrte `Abbildung`), bis sie höchstens
  `TOLERANZ` 0,005 mm daneben liegt – dort 65 bzw. 129 Punkte, bis 0,0046 mm, auch bei einem und
  drei Vierteln des Satzes. G93 zählt je Teilsatz; zusammen bleibt die Zeit.
- **S2 Kugelfräser angestellt** (Vorschlag für zuerst): das 3D-Schlichten, das es gibt, mit
  Anstellwinkel. Beim Kugelfräser bleibt der Mittelpunkt der Kugel, wo er ist – nur die Achse
  kippt um ihn; die Bahn muss nicht neu gerechnet werden, nur die Achse je Punkt (voreilend in
  Vorschubrichtung, seitwärts quer dazu). Kleinstes Risiko, gleich nützlich; der Prüfstand misst
  wie bisher.
  **Als 3+2 schon nutzbar (P-2026-10-03-50):** mit fester Neigung braucht es kein Simultan – eine
  Ebene aus Winkeln („Ebene schwenken“ → „Oder Winkel“: Neigung, Richtung) und darin das
  3D-Schlichten, das es gibt. Versuch an der Kuppel aus `test_schlichten3d` (Kugel Ø 6,
  Grathöhe 0,01): senkrecht 3,43 min, Rest im Mittel 0,0037 mm; 15° nach +Y 3,45 min, 0,0035 mm
  – dieselbe Fläche; auf der Kuppelspitze schneidet die Kugel mit Ø 1,55 statt mit der Spitze.
  Simultan bliebe für eine Neigung, die der Vorschubrichtung folgt.
  Szenario `szenario_angestellt` (P-2026-10-03-51): die Kuppel auf der Tisch/Tisch-Maschine, A15
  die ganze Bahn, 5,4 min, Kollision frei.
  **Gebaut simultan (P-2026-10-04-21; Manuel, 2026-10-04: „Ja, so bauen“):** `angestellt.py` –
  „3D-Schlichten“ mit der Eigenschaft `Anstellen` (dazu `Anstellwinkel` 15°, `Kippachse` X oder
  Y). Die Kugel bleibt, wo sie ist: Die Operation speichert die senkrechte Bahn (in Sätzen zu
  höchstens 0,5 mm, ohne Bögen) und je Satz die Werkzeugachse (`Werkzeugachsen`) – Restmaterial,
  Materialstand, das Bild und ein Programm für eine 3-Achs-Maschine bleiben richtig. Im Vorschub
  kommt die Achse aus der Normale am Berührpunkt (`distToShape` von der Kugelmitte): verboten
  ist jede Neigung, bei der die Achse der Normale näher steht als der Winkel (`verboten`), die
  Neigung bleibt so nah an 0 wie erlaubt und ändert sich höchstens um 2° je mm (`neigungen`);
  muss sie schneller, springt sie um die ruhende Mitte. Ein Eilgang hinauf behält die Achse,
  jeder andere nimmt die des nächsten Schnitts (die Achse dreht über dem Teil, die Spitze bleibt
  auf der Geraden). Prüfen, Abfahren, Kollision und Programm setzen die Spitze um (Mitte − R ·
  Achse) und rechnen die Rundachsen (`simultan.programm_ohne_tcpm` mit `bezug` = R: die Mitte
  der Kugel bleibt beim Verdichten auf der Geraden, G93 nach ihrem Weg); davor auf die
  Schwenkhöhe, schwenken, darüber; danach hinauf, die Rundachsen auf 0. „Programm schreiben“
  ohne Maschine mit zwei Rundachsen: senkrecht, mit einem Satz. An der Kuppel (Tisch/Tisch, Ø 6):
  A 0 … 29,4°, C steht, 4,50 statt 4,25 min, kleinster Winkel zur Normale 15,000°, „Kollision
  prüfen“ frei. **Im Assistenten (P-2026-10-04-22):** beim 3D-Schlichten (und Restschlichten)
  der Haken „Anstellen (5 Achsen simultan)“ – frei an einer 5-Achs-Maschine mit Kugelfräser,
  sonst gesperrt mit dem Grund hinter der Beschriftung; die Kippachse aus der Maschine (A → X,
  B → Y). Szenario `szenario_kugel_angestellt`.
- **S3 Flanke:** eine Regelfläche (schräge oder verwundene Wand) mit dem Mantel.
  **Versuch (2026-10-04 morgens, für Manuel):** Block 80 × 60 × 30, Tasche 40 × 24, 20 tief, Wände
  mit 10° Formschräge, Ecken R 6 → R 9,5 (Kegel), gleicher Vorschub 1000 mm/min: 3-Achs mit dem
  3D-Schlichten des Addons, Kugel Ø 6 in 36 Höhenlinien 4,26 min (Ø 10: 25, 2,68 min); Flanke mit
  Schaftfräser Ø 10 ein Umlauf, 0,45 min auf der Tisch/Tisch-Maschine (A −10° fest, C einmal
  herum), in den Kegel-Ecken höchstens 0,0012 mm daneben, „Kollision prüfen“ frei; am Fuß bleibt
  keine Rundung der Kugel stehen. 3-Achs ginge es auch in einem Umlauf – nur mit einem
  Konikfräser von genau 10°. Manuel: „Ja, so bauen“, und „selbst anhaken, wenn schneller“.
  **Gebaut (P-2026-10-04-24):** `flanke_bahn.py` – Wände (`ist_wand`): Ebene (auch als B-Spline,
  `findPlane`), Kegel, schräger Zylinder oder eine Fläche mit gerader Parameterlinie, nach oben
  offen, 0,5° bis 45° aus der Senkrechten. Die Mantellinie: an der Ebene die Fallinie, am Kegel zur
  Spitze, am Zylinder die Achse. Die unteren Kanten der Wände zu Zügen (`zuege`); Normalen mehr als
  1° auseinander teilen den Umlauf. Je Stelle (alle 0,2 mm an gekrümmten, 2 mm an geraden Kanten
  einer Ebene) die Spitze um Radius und Aufmaß vor dem Fuß, die Stirn nie tiefer als er; schnitte
  der Fräser (0,002 mm kleiner) dort ins Teil – eine scharfe Innenecke –, fällt die Stelle weg, die
  Grenze wird halbiert. Gleichlauf (das Material rechts), Lagen, wenn die Wand länger ist als die
  Schneide; An- und Abfahren die Achse entlang 2 mm vor der Wand. Ist der Weg die Achse entlang
  dort nicht frei – unter einem Rand hängt an der Ecke die Nachbarwand über –, taucht der Fräser
  an der ersten freien Stelle ein und fährt 2 mm vor der Wand zum Anfang zurück, am Ende ebenso
  (`_zugaenge`, P-2026-10-25-34); in einer unteren Lage prüft `_geht` auch Hals und
  Schaft bis über die Wand. `flanke.py` – die Operation
  speichert die Spitzen und je Satz die Achse; „Auf der Maschine prüfen“, die Kollision und das
  Programm rechnen die Rundachsen (`simultan.befehle_auf_maschine`, die Spitze und das obere Ende
  der Schneide auf der Geraden; `simultan_operation` ist die Weiche für Anstellen und Flanke).
  Ohne Maschine mit zwei Rundachsen schreibt das Programm die Flanke nicht – senkrecht gefahren
  schnitte sie falsch. Die Tasche auf der Tisch/Tisch-Maschine: 0,69 min mit Anfahren und
  Schwenken. **Im Assistenten (P-2026-10-04-25):** der Block „Flanke (5 Achsen simultan)“ hinter
  dem 3D-Schlichten – möglich nur an einer 5-Achs-Maschine, vorgeschlagen, sobald eine passende
  Wand gewählt ist, im Wettbewerb mit dem 3D-Schlichten (die Zeit zählt das Drehen der Achse in
  Grad wie mm); hat das 3D-Schlichten noch andere Flächen (eine Kuppel), gibt es ihr die Wände ab.
  Die Flanke ohne Aufmaß macht ihre Wände fertig; „Ebene schwenken“ bietet der Assistent für sie
  nicht an. Szenario `szenario_flanke`: die Tasche – Flanke 1 min, 3D-Schlichten 690 % langsamer.
- **S4 Wegkippen**, wenn der Halter sonst anstößt.
  **Versuch (2026-10-04 morgens, nicht im Addon):** Kavität 30 tief mit Boden-Rundung R 8 (Ecken
  R 10), Kugel Ø 6, das 3D-Schlichten des Addons auf den Rundungen; je Stelle (jede 15., 267) die
  kleinste Auskragung, bei der der Halter (1 mm Spiel) und der Schaft nirgends anstoßen – die Achse
  um die Kugelmitte zur Mitte der Kavität gekippt, nur so weit wie nötig. Senkrecht immer gut
  30 mm (31,0): Der Halter muss über den Rand, wie schlank er auch ist. Spannzangenfutter ER16
  (Mutter Ø 28) bis 30° gekippt: 28,0 / 27,4 / 27,0 mm bei 80 / 50 / 36 mm Breite – 1,45-mal so
  steif (∝ 1/L³). Schrumpffutter Ø 21 (Vorlage „schrumpf_6“), 50 × 50, bis 30°: 21,7 mm – 2,9-mal
  so steif. Das Rechnen: 90 s für 267 Stellen (je Stelle eine Suche mit `distToShape` des
  Halters) – für eine ganze Bahn (4 000 Punkte) etwa 20 min; gebaut bräuchte es eine schnellere
  Prüfung (Höhenfeld des Teils statt Körper). Die Zeit mit Kippen ist nicht gemessen. Bild
  `22_wegkippen.png` an Manuel; Empfehlung: jetzt nicht bauen – es lohnt sich nur mit schlankem
  Halter, und eine Bahn rechnete zu lange.
  **Gebaut (Manuel: „Ja, bauen“; P-2026-10-04-29/-30):** `wegkippen.py` – das Teil als Höhenfeld
  (`Huelle`: hoehenfeld.hoehen, 0,5 mm, auf ganzen Vielfachen; gefragt das Höchste der vier
  Rasterpunkte, für das Spiel im Kreis um es verbreitert – sonst kam der Halter neben einer
  senkrechten Wand bis 0,02 mm heran), Halter und Schaft als Punkte auf Ringen (`koerper`, über
  dem Teil weggelassen); je Stelle die kleinste Neigung ins Freie (die Richtungen zu den
  Rasterpunkten im Umkreis des Halters, nach ihrer Tiefe gewichtet) oder den Abfall hinab, was
  weniger braucht (`noetig`, 5°-Schritte, dann 1°); senkrecht zählt der Schaft nicht.
  Geglättet über gemittelte Kippvektoren (die Richtung dreht stetig) und nachgeprüft (`pruefen`):
  jede Stelle, und die Mitte zwischen zwei Stellen mit der gemittelten Achse – dort setzt das
  Maschinenprogramm Punkte ein, und dort hatte der Halter das Teil berührt, als die Richtung
  sprang. `kuerzeste_auskragung` sucht halbierend. An der Kavität (30 tief): senkrecht 31,0;
  bis 30° ER16 28,3, Schrumpffutter 21,9 mm; am Maschinenprogramm nirgends näher als 0,8 mm.
  „3D-Schlichten“ mit der Eigenschaft `Wegkippen` (und `WegkippenBis`, 30°): Halter und
  Auskragung wie „Auf der Maschine prüfen“ (Werkzeugverwaltung, sonst der vorgeschlagene); reicht
  auch der größte Winkel nicht, ein Satz im Bericht. Im Assistenten der Haken „Wegkippen (5 Achsen
  simultan)“ (5-Achs-Maschine, Kugelfräser), hinter dem Ergebnis der Bedarf: „– weggekippt
  reichen 22 mm Auskragung (senkrecht 31); dein Fräser steht 23,5 heraus“. Auf der Tisch/Tisch-
  Maschine dreht C bei jedem Ring einmal herum – rechnerisch 19 statt 8 min. **Geklärt
  P-2026-10-04-42:** Nicht die Maschine bremste (C 50 U/min, viermal so schnell: gleiche Zeit),
  sondern das Programm: Im G93 zählte 1° Drehung wie 1 mm beim Schnittvorschub – an einer Ecke
  dreht der Tisch 90°, die Spitze fährt 15 mm. Jetzt die längere Zeit aus Spitze ÷ Vorschub und
  Winkel ÷ halber Geschwindigkeit der Rundachse aus der Maschine (`simultan.DREHANTEIL`,
  `drehgeschwindigkeiten`; Manuel: „Ja, mit halber Geschwindigkeit“) – die Spitze fährt nie
  schneller als der Vorschub. Rechte Kavitätenseite: 3,00 → 1,52 min (senkrecht 1,03); der Rest
  waren Eilgänge (0,48 min): Ein Eilgang mit drehender Achse wurde verdichtet (gut 30 G0), und an
  jedem G0 hält die Maschine an – jetzt G1 im G93 mit dem Eilgang der Maschine und der vollen
  Geschwindigkeit der Rundachse (`simultan.eilganggeschwindigkeit`; P-2026-10-04-47); und das
  Abfahren rechnete einen für die Kollision in 1°-Schritte geteilten G0 so, als hielte die
  Maschine an jedem Schritt (das Zurückschwenken 15,8 statt 1,7 s). Jetzt: 1,09 min.
- **S5 Entgraten in 3D.** *Prototyp (2026-10-04, nicht im Addon – zum Besprechen):* am
  Schwenkteil, Fasenfräser 90° (Ø 10, Spitze 0), Fase 0,5 mm. Je Punkt der Kante (alle 0,5 mm)
  die Achse senkrecht zur Kante und 45° neben der Winkelhalbierenden der beiden Flächen (von den
  zwei Lösungen die steilere), die Mitte der Fase 2 mm neben der Achse auf der Kegelflanke – die
  Flanke liegt überall genau parallel zur Fase, die Fase auf beiden Flächen 0,5 mm, auch wo die
  Kante steigt oder die Flächen nicht rechtwinklig stehen. 49 konvexe Kanten (ohne die
  Unterkanten auf dem Tisch): 15 kann das heutige Entgraten (waagerecht, oben eben, Wand
  senkrecht), 24 gingen neu ohne Verletzung (die 30° steigenden Kanten an der Schräge, die
  Bohrungsränder darauf, die Kanten mit 45°/60°/120° Flächenwinkel, die senkrechten Ecken), an
  10 in engen Nuten und kleinen Bohrungen stieße der Kegel Ø 10 bis 3,25 mm in die Gegenwand
  (dort ein kleinerer Fräser oder die Fase weiter zur Spitze). Tisch/Tisch: A −90…90°, C 0…270°,
  946 mm im Vorschub, 1,7 min mit 600 mm/min (G93). Offen für einen Bau: Kanten wählen (oder
  Flächen, deren Kanten), Reihenfolge und Wege zwischen den Kanten, Kollision von Schaft und
  Halter, das Prüffenster (die Fase im Abtrag), die Ecken am Ende einer Kante. Bild:
  `entgraten_3d.png` (an Manuel geschickt). **Frage an Manuel:** so bauen – als eigene Operation
  „Entgraten 3D (5 Achsen)“ für gewählte Kanten, im Assistenten ohne Haken?
  **Manuel (2026-10-04):** „es gibt ja auch 90-Grad-Fräser, mit welchen man schon fast überall
  hinkommt, und ja, es muss schon so sein, dass man nicht das Werkstück beschädigt“; „grundlegend
  auf der 5-Achs sollte das ja mit jedem Fräser möglich sein, der unten flach ist … also bau das
  nicht nur auf den 45-Grad-Fräser … aber mit einem 45-Grad-Fräser kann man schon sehr viel auch
  auf einer Dreiachs-Maschine machen“.
  **Gebaut (P-2026-10-04-65): Kern und Operation** – `entgrat3d_bahn.py`, `entgraten3d.py`
  („Entgraten 3D T3“). Drei Wege: 5 Achsen mit Fasenfräser (jeder Spitzenwinkel; die Achse ⟂
  Kante, 90° − α neben der Winkelhalbierenden, die Fase auf der Flanke) oder mit ebener Stirn
  (Schaft, Torus – ihr ebener Teil –, Plan, Nut; die Achse auf der Fasenebene, die Fase neben der
  Mitte der Stirn), beide symmetrisch mit der Breite auf jeder Fläche; 3 Achsen mit dem
  Fasenfräser senkrecht – die Fase ist die Tangentialebene des Kegels durch die Kante (geht, bis
  die Kante so steil steigt wie die Flanke), die Breite auf der Fläche, die nach oben schaut, der
  andere Schenkel steht im Ergebnis. Das Werkstück wird nicht beschädigt: Die Flächen um die
  Kanten werden dicht abgetastet (0,25 mm, Raster in numpy); an jeder Stelle (alle 0,5 mm) darf
  kein Punkt im Werkzeug liegen (Schneide und 15 mm darüber) außer im Fasenstreifen der beiden
  Flächen zwischen den Kantenenden, und nichts unter dem Tisch (die Unterkante des Teils); sonst
  rutscht die Fase zur Spitze bzw. auf die andere Seite der Stirn, sonst bleibt die Stelle aus
  (`Ausgelassen`, mit Grund im Ausgabefenster). Springt die Achse um mehr als 5°, beginnt ein
  neuer Lauf; angefahren längs der Achse bis frei plus Sicherheitsabstand, vorher senkrecht von
  der sicheren Höhe (geprüft), im Gleichlauf. Unabhängig nachgeprüft (`test_entgraten3d`): Der
  Fräser schneidet das Teil (OpenCascade, 0,02 mm zurück) nur im Keil an der Kante. Am Schwenkteil
  (alle Flächen, Fase 0,5): 5 Achsen Kegel 90° Ø 10 – 33 Kanten, 826 mm, 359 mm zu eng; Ø 6
  834 mm; Schaftfräser Ø 10 – 31 Kanten; 3 Achsen – 23 Kanten, 535 mm, Schenkel 0,13 … 1,87.
  Programm, „Auf der Maschine prüfen“, Kollision (darf ins Teil – die Fase steht nicht im Modell),
  TCPM wie die Flanke. **Im Assistenten (P-2026-10-04-66):** der Block „Entgraten 3D“ nach dem
  Entgraten, nie von selbst angehakt (welche Kante eine Fase bekommt, sagt die Zeichnung);
  Fasenfräser vorgewählt (mit dem Haken auch ein Fräser mit ebener Stirn), Fasenbreite (grau 0,5),
  der Haken „Angestellt (5 Achsen)“ nur an einer 5-Achs-Maschine und dort angehakt – ein Haken,
  den der Assistent selbst abgehakt hat, weil er nicht ging, kommt zurück, wenn er wieder geht.
  Die Vorschau gröber (Stellen alle 1 mm, Punkte alle 0,35 mm): „→ 8 Kanten mit Fase, etwa 1 min.
  48 mm Kante ohne Fase: 48 mm zu eng …“. Hilfe „Bearbeitung“, Abschnitt 9.
  **Schaft, Halter, Spindel (P-2026-10-04-67):** „Kollision prüfen“ am Schwenkteil (Tisch/Tisch)
  fand 2 Berührungen und 4 Stellen unter 1 mm: Spindel und Halter im Rundtisch, wo der Kegel an
  einer senkrechten Kante dicht über dem Tisch waagrecht lag, der Halter 0,79 mm am Teil. Jetzt
  rechnet die Bahn den Aufbau mit (`Aufbau`: Schaft und Halter als Kegelstümpfe aus der
  Werkzeugverwaltung wie die Kollision – `wegkippen.einspannung`, ohne gewählten der
  vorgeschlagene; darüber die Spindel, Radius 60 mm, nur gegen den Tisch): Schaft und Halter
  bleiben 1,5 mm vom ganzen Teil (grob abgetastet, 1 mm), alles samt Spindel 1,5 mm über dem
  Tisch. Der Kegel darf dafür um die Normale der Fase kippen (in 5°-Schritten bis 60°, nach oben
  zuerst, stetig von Stelle zu Stelle): Seine Mantellinie läuft dann schräg über die Fase, die
  Ebene bleibt dieselbe – gekippt wird nur für Tisch und Halter, nicht wo schon die Schneide
  anstößt. Neue Gründe „zu nah am Tisch (das Teil höher spannen)“ und „Schaft oder Halter
  stieße an“. Danach am Schwenkteil: 33 Kanten, 768 mm (vorher 826 mm, davon einige nur mit
  Kollision), 70 mm zu nah am Tisch; „Kollision prüfen“ ohne Befund. 11,7 s für alle Flächen
  (vorher 5 s ohne den Aufbau). Steht das Werkzeug nicht in der Werkzeugverwaltung, ist seine
  Länge die Gesamtlänge des CAM-Werkzeugs (nicht ab Spindelnase) – dann ragt es mindestens die
  Schneide und 5 mm aus dem Halter wie beim vorgeschlagenen.
  **Ecken und Innenkanten (P-2026-10-04-68):** Die Fase hörte an jedem Kantenende vor der Ecke
  auf (am Klotz 0,75 mm mit dem Fasenfräser, 3,25 mm mit dem Schaftfräser) – dort blieb der Grat.
  Jetzt darf der Fräser an einer Ecke die Fläche anschneiden, die die Kante abschließt
  (`_kappen`: ihre Außennormale zeigt am Ende über die Kante hinaus, cos > 0,2), jenseits der
  Fasenebene und nahe dem Ende – das Dreieck, das jede Fase bis zur Ecke herausnimmt. Endet die
  Kante an einer Wand (Normale zurück zur Kante), bleibt alles wie zuvor: Die Fase hört davor
  auf. Nachgeprüft an einer Stufe (`test_entgraten3d`): links bis x 0,00, rechts vor der Wand bei
  35,5 (Kegel) bzw. 37 mm (Stirn), der Block darüber unberührt (OpenCascade). Dabei gefunden: Die
  Erkennung der Innenkanten griff nie (die Probe auf der Winkelhalbierenden der Normalen liegt an
  beiden Kantenarten im Freien) – Innenkanten standen als „zu eng“ im Ergebnis. Jetzt die Probe
  ±(n1 − n2): an einer konvexen Kante beidseits Luft. Am Schwenkteil danach 33 Kanten, 784 mm,
  73 mm zu eng (vorher 341 mm, fast alles Innenkanten), 70 mm zu nah am Tisch; Kollision ohne
  Befund.
  **Ruhige Spitze (P-2026-10-04-69):** Im Screenshot des Szenarios sprang die Spitze unten an der
  Schräge des Klotzes von Stelle zu Stelle zwischen zwei Anteilen hin und her (0,9 mm, ein
  Sägezahn) – die Halterprüfung hielt dort knapp mal und mal nicht. Jetzt kommt die Lage der
  Stelle davor zuerst dran: ihre Achse, ihr Anteil (bei der Stirn auch die Seite). Am Schwenkteil
  358 statt 555 Sätze, 4,0 statt 4,3 min, Kollision ohne Befund. `test_entgraten3d` zählt je Lauf,
  wie oft die Spitze quer zur Laufrichtung umkehrt (höchstens 2 – an den Ecken gleitet die Fase
  zur Spitze); mit dem alten Stand bis 15.
  **Geschlossene Ränder, glatte Nachbarn (P-2026-10-04-70):** An Manuels Testteil (3 Achsen,
  Fasenfräser 90° Ø 10) war der ganze Rand der Kugelmulde „zu eng“ – zwei Fehler: Ein
  geschlossener Rand (Kreis) hat Anfang und Ende im selben Punkt, „zwischen den Enden“ ließ
  fast nichts der eigenen Flächen zu (gilt für jeden Bohrungs- und Taschenrand als voller Kreis);
  und unter dem Rand liegt dort ein Zylinderband von 0,01 mm, erst darunter die Kugel – sie zählte
  nicht zur Kante. Jetzt hat ein geschlossener Rand keine Enden, und Flächen, die glatt an die
  beiden der Kante anschließen (Normalen weniger als 15° auseinander, bis zwei Flächen weit),
  gehören zur Fase; ein Lauf über die Naht des Kreises bleibt einer. Testteil danach: 20 von 30
  Außenkanten, 717 mm (vorher 19, 677 mm); am Muldenrand nur noch, wo die Insel daneben steht,
  keine Fase (mit dem vorgeschlagenen Halter: 10 mm Auskragung). Am Prüfklotz bekommt auch der
  Rand der Bohrung seine Fase. Die Halterprüfung siebt erst mit einer Hülle je Höhe und sucht je
  Stück (Testteil 10,2 → 7,1 s).
  **Senkrecht heraus im Eilgang (P-2026-10-04-71):** Am Ende jedes Laufs fuhr das Werkzeug längs
  der Achse im Vorschub heraus – am Testteil 21 Läufe, 52 mm Luft im Vorschub (etwa 10 s). Steht
  die Achse senkrecht (3 Achsen), ist es ein reiner Z-Weg: jetzt gleich im Eilgang hinauf.
  Schräg bleibt es im Vorschub – ein Eilgang fährt nicht an jeder Steuerung gerade (Fanuc ohne
  lineare Eilganginterpolation), und der Fräser steht noch an der Fase. Eintauchen bleibt im
  Vorschub ab dem Sicherheitsabstand.
  **Tief hinüber (P-2026-10-04-72):** Zwischen zwei Läufen ging es jedes Mal auf die sichere
  Höhe. Mit senkrechter Achse jetzt nur so hoch, wie Schneide, Schaft und Halter über allem auf
  dem Weg ABSTAND haben: je Punkt der groben Wolke aus seinem Abstand zum Weg und dem Umriss des
  Werkzeugs (ab welcher Höhe über der Spitze es so breit ist), der Weg dann mit der vollen
  Prüfung nachgeprüft. Nicht über `freiwege` – das rechnet nur mit dem Fräserradius, der Halter
  (am vorgeschlagenen 10 mm über der Spitze) striche dort an der Insel vorbei. Testteil: Eilgang
  728 → 411 mm, 2,88 → 2,84 min; „Kollision prüfen“ an der 3-Achs-Beispielmaschine ohne Befund.
  **Was hilft (P-2026-10-04-73):** „Schaft oder Halter stieße an“ sagte nicht, was man tun kann.
  Jetzt zwei Gründe: „der Schaft käme dem Teil zu nah (ein schlankerer Fräser)“ – länger
  ausspannen hilft nicht, der Schaft wird nur länger – und „der Halter stieße an“; dafür probiert
  die Bahn 5, 10, 15, 20, 30 mm mehr Auskragung und nennt die erste, mit der alle diese Stellen
  eine Fase bekämen („– mit 15 mm Auskragung ginge es“). Testteil (vorgeschlagener Halter, 10 mm
  ausgespannt): 40 mm Halter – mit 15 mm ginge es –, 8 mm Schaft. Mit 3 Achsen heißt, was der
  senkrechte Kegel nicht fasen kann (keine seiner Tangentialebenen durch die Kante schneidet beide
  Flächen ab), jetzt so: „mit dem senkrechten Kegel nicht zu fasen (Kante unten am Teil oder für
  seinen Winkel zu flach geknickt)“ – vorher „ohne passende Stellung“ (Schwenkteil: 281 mm).
  **Kanten anklicken (P-2026-10-05-02; Manuel, 2026-10-05: „ja, Kanten anklicken muss sein“):**
  Im Assistenten lassen sich mit Job auch Kanten anklicken (das Auswahltor lässt „Edge…“ des
  Teils im Job durch). Sie stehen in einer eigenen Liste (`kanten`) neben den Flächen – nur
  „Entgraten 3D“ bekommt sie (`nimmt_kanten`), alle anderen Strategien sehen weiter nur Flächen;
  in der Liste „Edge12 Kante, 20 mm – Fase mit „Entgraten 3D““ (grün) bzw. „keine Kante zum Fasen
  – innen, glatt oder unten auf dem Tisch“ (rot), im 3D die Kante grün (LineColorArray). Sind
  Kanten angeklickt, ist der Block angehakt; nur Kanten und keine Fläche: die anderen Blöcke nicht.
  In der Operation stehen sie unter `Flaechen` („Edge12“), beim Ändern kommen sie zurück.

**Versuch an der Kuppel (2026-10-04 nachts, nicht im Addon):** Kuppel R 25 aus `test_schlichten3d`,
Kugelfräser Ø 6, die Bahn, die das Addon wählt (eine Spirale, 46 Umläufe, 10 660 Punkte zu je
0,5 mm). Die Kugel bleibt in allen Varianten, wo sie ist – nur die Achse kippt um ihre Mitte;
je Punkt der Schnitt-Ø am Berührpunkt (2R · sin φ, φ = Winkel zwischen Achse und
Flächennormale) und für die simultanen Varianten die Rundachsen der Tisch/Tisch-Maschine
(`simultan.rundachsen_entlang`), die Zeit aus dem Abfahren mit G93 und Beschleunigung:

| Werkzeugachse | Zeit | Bahn mit Schnitt-Ø < 1 mm | Rundachsen |
|---|---|---|---|
| senkrecht (heute) | 3,35 min | 5,4 % (bis Ø 0 auf dem Gipfel) | – |
| 3+2 fest 15° nach +Y | 3,35 min | 5,3 % (bis Ø 0,06 – die Stelle wandert nur) | A 15 fest |
| simultan, 15° zur Fläche voreilend | 21,5 min | 0 % (überall Ø 1,55) | C dreht je Umlauf einmal herum (21 169°), A 2 314° |
| simultan, so wenig wie nötig, Richtung frei | 7,9 min | 0 % | in der Mitte (Ø 13) dreht C je Umlauf herum (4 860°) |
| simultan, so wenig wie nötig, **nur A** (immer in der Ebene YZ) | **3,54 min** | 0 % | A 0 … 29,5°, C steht |

„So wenig wie nötig“: Ist die Fläche steiler als 15°, bleibt die Achse senkrecht; sonst kippt
sie gerade so weit, dass zwischen Achse und Normale 15° liegen. Die Variante „nur A“ kostet 6 %
Zeit und schneidet nirgends mit der Spitze; ihre größte Änderung je Satz war 4,5° (eine stetige
Fassung, A = min(0, β − 15°), braucht 4,9 min). Ohne TCPM fährt die Maschine zwischen zwei
Punkten jede Achse linear – bei 4,5° je Satz weicht die Spitze am Tisch/Tisch bis etwa 0,08 mm
ab; seit P-2026-10-04-13 verdichtet der Kern solche Sätze selbst. Kollision nicht geprüft. Bilder:
Draufsicht nach Schnitt-Ø je Variante, Seitenansicht mit dem Werkzeug (im Bericht an Manuel).

### 16.4 Zu entscheiden (Manuel)

- **E-1 TCPM:** ~~Hat deine Maschine `TRAORI`?~~ Schon beantwortet (Status, „Beantwortet am
  2026-10-03 abends“): „TCPM bleibt aus. Es soll auf allen Maschinen gehen; die G-Sätze ohne TCPM
  geben dasselbe Teil … TCPM später als Haken.“ Der Kern S1 rechnet ohne TCPM.
- **E-2 Zuerst:** ~~S2 (Kugelfräser angestellt) oder S3 (Flanke)?~~ **Entschieden** (Manuel,
  2026-10-04): S2 – gebaut (P-2026-10-04-21).
- **E-3 Anstellwinkel:** ~~fest mit einem Feld – oder aus der Neigung der Fläche?~~
  **Entschieden** (Manuel, 2026-10-04: „Ja, so bauen (Empfehlung)“): aus der Neigung der Fläche,
  nur so viel wie nötig (Feld: der kleinste Winkel zwischen Achse und Flächennormale, 15°), nur in
  einer Ebene (eine Rundachse) – 6 % mehr Zeit statt 136 % (Richtung frei) oder 540 % (fest
  voreilend auf der Spirale).
- **E-4 Orientierung im Programm:** ~~als Richtungsvektor oder als Rundachsen?~~ Mit E-1
  entschieden: ohne TCPM gehen nur Rundachsen (A, C) – Richtungsvektoren (`A3= B3= C3=`)
  brauchen TRAORI.

### 16.5 Komplexe Freiformteile: Bahn, Werkzeug und Anstellung gemeinsam wählen

Manuel, 2026-10-07: „… eine 5 achs Strategie … die ein komplex Teil in der best möglichen
Art und Weise abbilden kann?“ → „Dann Fang an!“ Das G550-Flankenbeispiel allein belegt
das nicht. Der erste konkrete Schritt ist ein Vergleich am bestehenden 3D-Schlichten.

Heute entscheidet die senkrecht gerechnete Bahnlänge über die Wahl; Anstellung und
Maschinenzeit kommen danach. Das berücksichtigt nicht, ob ein großer Fräser enge
Freiformbereiche erreicht oder welche Rundachsbewegung eine kurze Bahn verlangt.

Geplanter Klickweg:

```text
3D-Schlichtoperation wählen → CAM-Addon → 5-Achs-Schlichten vergleichen …
Werkzeug       Bahn               Anstellung     Zeit       Prüfung
Kugel 12       Zeilen X           um X           –          Fläche nicht erreicht
Kugel 6        entlang Fläche     Richtung frei  …          Kollisionsprüfung offen
…
[Varianten berechnen und prüfen]
[5-Achs-Schlichtvariante übernehmen]  erst nach vollständiger Prüfung
```

**Akzeptanzkriterium:** An der Freiformfläche mit Mulde, Sattel und Erhebung den Vergleich
starten → ungeeignete Fräser und Bahnen werden begründet abgewiesen, die schnellste vollständig
geprüfte Kombination unter den angebotenen Varianten wird rückgängig machbar übernommen.

- Alle Kugelfräser, die bereits als Controller im Job eingerichtet sind; gleiche Grathöhe.
- Zeilen X/Y, Spirale, entlang der Fläche und gleicher Abstand; Anstellung um X/Y oder
  frei mit beiden Kippkomponenten. Kein Zwang, beide Rundachsen ständig zu bewegen.
- Vor der Zeitwahl: Oberflächen-Stichproben, Mindestwinkel zur Kontaktfläche auch zwischen
  Bahnpunkten, erreichbare Maschinenfahrt und Verfahrgrenzen. Dann genaue Kollisionsprüfung
  einschließlich An-/Abfahren, weiterer Joboperationen und Eilgang durch Rohteil.
- Nur innerhalb dieser endlichen Varianten: keine globale Optimalität und keine vollständige
  Oberflächenzertifizierung durch die Stichproben. Gewählte Flächen bleiben heute die von oben
  erreichbaren Flächen der vorhandenen 3D-Strategie; Hinterschnitte und zusätzliche Aufspannungen
  brauchen weitere Arbeit. Das ist der Beginn der Erweiterung für komplexe Teile.

**Gebaut (P-2026-10-07-02, 0.197.0):** `simultan_planung.py` vergleicht eingerichtete
Kugelfräser, fünf Bahnrichtungen und Anstellung um X/Y oder frei. `schlicht_rand.py`
führt die Kugel genau an offenen Flächenrändern; zu große Fräser werden vor Gegenflächen
abgewiesen. `anstellung_frei.py` behält die Richtung, solange der Kontaktwinkel reicht,
sonst folgt sie dem Rand des erlaubten Kegels; die Luftsätze bereiten den nächsten Kontakt vor.
Die gespeicherte Operation erhält `Randgang`, die freie Kippachse und den gewählten Controller.
Der Vergleich berücksichtigt auch FreeCADs abschließenden Rückzug auf die Freifahrhöhe.

**Erster Versuch (P-2026-10-07-02, durch 16.6 ersetzt):** Quader 50 × 40 × 30 → B-Spline-Fläche mit Mulde, Sattel und
Erhebung, D12 schruppen mit 0,3 mm Aufmaß, danach Kugel schlichten. 45 Kombinationen,
Kugel Ø 4/Zeilen X/frei gewinnt: gesamter Job 581,34 s; größte Oberflächenprobe 0,0298 mm,
kleinster Kontaktwinkel 16,03°; 167 Vorschubbewegungen ändern alle fünf Achsen zusammen,
Modellprüfung ohne Befund. [Beispiel und vollständiger Bericht](../beispiele/grob_g550_freiform/README.md).
Übernahme, identische gespeicherte Bahn, Rückgängig und Schutz vor veralteten Eingaben
in FreeCAD 1.1.4 geprüft. Der Mittelpunkt der Kugel bleibt beim Anstellen erhalten.

**Sinnvolle Varianten (P-2026-10-09-04, 0.203.5):** Manuel, 2026-10-09: „Die Durchmesser 4
Variante warum müssen wir die Prüfen??“ → „Ja, mach das so.“ Der Vergleich rechnete jede
Kombination voll durch – am Beispiel 60, davon 58 abgewiesen, 16 min auf 24 Kernen (Befund 4 der
Durchsicht von Codex' Beispiel). Jetzt in Runden (`_runden`): je Kugel, die größte zuerst – mit
den weitesten Zeilen die schnellste, wenn sie überall hinkommt –, drei Stufen: entlang der Fläche
mit den Anstellungen Frei und Frei – ganze Bahn, dann die übrigen Richtungen frei, dann alle
Richtungen mit den festen Anstellungen um X/Y. Die Zulassung (Kugelschnitt am Teil, Maschinenbahn,
Kontaktwinkel, Material, Kollision) läuft nach jeder Runde; die erste zugelassene Variante beendet
den Vergleich, eine Kugel, die den Flächenrand nicht erreicht, wird nicht weiter versucht, und erst
ohne Zulassung kommt die nächste kleinere Kugel. An der Kuppel des Szenarios schneidet „entlang der
Fläche“ 0,036 mm ins Teil – die zweite Stufe findet Zeilen X/Y und Äquidistant frei wie der volle
Vergleich. Der Haken
„Alle Kombinationen vergleichen“ im Dialog rechnet wie bisher alles in einer Runde (`alle=True`
in `simultan_planung.vergleichen` und `simultan_folge.vergleichen`). Die Tabelle zeigt nur die
gerechneten Varianten; am Beispiel zwei Abweisungen am Flächenrand und zwei Ø-4-Varianten mit
demselben Gewinner, die goldenen Referenzen bleiben gleich.

**Rechenzeit (Befund 2026-10-09):** Manuel: „Wir müssen auch noch schauen, dass die Rechenzeit im
Betrieb weniger wird … oder eben mehr CPUs zum Rechnen verwendet werden.“ Das Addon rechnet auf
einem Kern – im ganzen Code gibt es keinen zweiten Prozess und keinen Thread; Codex' 24 Kerne haben
dem Vergleich nichts gebracht, und eine einzige Ø-4-Variante am Freiformbeispiel (50 × 40 mm,
0,02 mm Grat, 550 000 Flächenzellen) braucht hier 30 min. Gemessen mit cProfile an der Kuppel des
Szenarios (20 × 16 mm, Kugel Ø 4, 0,018 mm, eine Variante Zeilen X frei, 181 s auf einem
ausgelasteten Rechner):

| Phase | Zeit | Was darin teuer ist |
| --- | --- | --- |
| Kollision (Zulassung) | 93 s, 51 % | 18 836 Stellen, 12 394 davon genau mit OpenCascade `distToShape` (40 563 Aufrufe, 2,2 ms je Aufruf) – Halter und Spindel nah am Teil, wie bei 5 Achsen immer |
| Bahn (Höhenfeld) | 39 s, 21 % | `_kanten_kugel` 24 s: jede Kante auf alle Rasterstellen ausgebreitet, die sie erreichen kann |
| Materialprüfung | 19 s, 11 % | `deckung` 15 s (Flächenzellen in der Kapsel) |
| Normalen | 15 s, 8 % | ein `distToShape` je Bahnpunkt (`angestellt.normalen`) |
| Kugelschnitt, Maschinenbahn, Winkel, Programm | 15 s, 8 % | – |

Am Freiformbeispiel selbst (eine Ø-4-Variante, 1 707 s auf einem Kern, aus den
Fortschrittsmeldungen des Referenztests alle 30 s): Kollision 12 min (42 %), Material
(`deckung` und `fahren`) 5 min (18 %), Bahn etwa 5 min (17 %), Normalen 4 min (14 %),
Kugelschnitt 2 min (7 %), Maschinenbahn unter einer Minute; Spitzenspeicher 4,6 GB.

Hebel, in der Reihenfolge des Nutzens (Schätzungen, nicht gemessen):

1. **Kollision auf mehrere Prozesse verteilen** – T-006 im Snapshot (Manuel, 2026-10-04: „es
   rechnen nur maximal 5 von meinen 24 Kernen“): die Stationen in Stücke mit Vorlauf an jeder
   Grenze, jeder Prozess lädt die Maschine einmal. **Gebaut (P-2026-10-09-07/-08):**
   `nebenrechner.py` (ein Pool eigener FreeCADCmd-Prozesse) und `kollision.kollision_parallel`.
   Gemessen am Freiformbeispiel auf Manuels Rechner (24 Kerne, 12 physische): die Kollision
   des ganzen Jobs (45 683 Stationen) 306,6 s in einem Prozess → 53,8 s mit 24 Arbeitern,
   55,6 s mit 12 – SMT bringt nichts, und die letzten 10 % der Stationen (das Ende des
   Schlichtens) brauchen ein Viertel der Zeit. Mehr geht nur noch über die Kosten je Stelle
   (Hebel 2).
2. **Halter und Spindel gegen das vernetzte Teil mit numpy** statt OpenCascade – so, wie der
   Materialprüfstand den Kugelschnitt rechnet; die genauen OpenCascade-Aufrufe bleiben nur für
   die Stellen, die die Schätzung nicht entscheidet. Trifft die 51 % direkt. **Gebaut
   (P-2026-10-10-27):** Vorher gezählt – die 51 % waren nicht Halter und Spindel, sondern der
   Kern der Schneide gegen das Teil (9 246 von 10 374 Aufrufen an der Kuppel): Er liegt im
   Vorschub immer 0,05 mm unter der Oberfläche, der Hüllquader entscheidet das nie, und die
   Schrittrechnung fragte an jeder Stelle genau nach. Jetzt `netzabstand.py`: das Teil, die
   Backen und die Bauteile der Maschine einmal vernetzt (Teil 0,01 mm), die Dreiecke in einem
   Gitter; jedes Werkzeugteil als Kapseln (Strecke auf der Werkzeugachse mit Radius, beim
   Kugelfräser genau) – der Abstand Strecke–Dreieck als Vektorrechnung, die Sehnenabweichung
   abgezogen, nie mehr als der wahre Abstand. Kuppel, ein Prozess: 841 statt 10 374 genaue
   Abstände, 3,7 statt 21,4 s; mit 24 Arbeitern 5,0 statt 7,0 s. Ein Schaftfräser am Boden
   gewinnt nichts (die Kapsel reicht unter der Stirn um r zu tief; nach drei vergeblichen
   Versuchen fragt das Paar nur noch OpenCascade).
6. **Gemerkt statt neu gerechnet (P-2026-10-10-29):** Der Vergleich rechnet je Variante und
   Feinheitsstufe dieselbe Form neu: das Netz des Teils (0,001 mm, 13 s je Bahn am
   Freiformbeispiel), das Soll-Höhenfeld des Prüfstands, die Randzüge (`schlicht_rand`, 12 s je
   Bahn, davon 8 s `isInside`). Jetzt gemerkt je Kennung der Form (FreeCADs `hashCode` der
   Körper samt Lage) – Freiform 376 → 243 s bei gleichem Ergebnis. **Nicht genommen:**
   `MeshPart.meshFromShape` vernetzt achtmal schneller als `Shape.tessellate` (gleiche
   Sehnenabweichung, halb so viele Dreiecke), aber die Deckung zählt Flächenzellen am Rand
   anders – an der Kuppel kippte eine Variante. Ein anderes Netz nur mit neuen Referenzen und
   Manuels Ja.
7. **Deckung auf feinem Gitter (P-2026-10-10-30):** Die Flächenzellen gegen die Kapseln in
   Gitterzellen von 0,5 mm statt r – je Gruppe 25 statt 195 Kandidaten –, erst die nahen Kapseln
   (die nächste Bahn), dann alle; die Vierteilung unentschiedener Zellen rechnet so gegen wenige.
   Dieselben Urteile; am Freiformbeispiel 59 → 26 s, der Vergleich 243 → 201 s.
8. **Netzschranke mit Stirnebene (P-2026-10-10-34):** Für Zylinder (Schaft, Hals, Halter,
   Schaftfräser samt Kern) zählt unter und über den Stirnebenen der Abstand zur Ebene – so
   entscheidet der Kern 0,05 mm über dem Boden ohne OpenCascade. Manuels 3-Achs-Testteil:
   „Kollision prüfen“ 21,8 → 9,3 s, genaue Abstände 30 769 → 684, dieselben Befunde.
9. **Kegel in Stufen, dann das feine Netz (P-2026-10-30-02):** Ein kegeliger Abschnitt des
   Halters wird in Kapseln zu Stufen geteilt, je höchstens `KEGEL_FEHLER` (0,25 mm) dicker als der
   Kegel – als eine Kapsel mit dem größten Radius war das Schrumpffutter Ø 24 → 31,5 an der
   Spitze 3,8 mm zu dick. Sagt die grobe Schranke (Netz 0,3 mm) „vielleicht ein Befund“, fragt sie
   erst das feine Netz, dann OpenCascade. Manuels tiefe Tasche, Halter von T3 1,9 mm vom Teil:
   Schranke −2,4 → grob 0,9 → fein 1,2 mm; „Kollision prüfen“ 167 → 110 s, dieselben sechs
   Befunde. Nur eins von beiden: 163 s; Stufen von 0,1 mm: 161 s (die Kapseln kosten mehr).
10. **Zylinder an den Stirnkanten (P-2026-10-30-03):** Liegt ein Dreieck schräg unter oder über
   der Stirnkante eines Zylinders, sagt die Kapsel (Strecke plus Radius) zu wenig – an der Spitze
   des Futters gut 0,4 mm. `netzabstand.zylinder_schranke`: für jede Richtung n quer zur Achse
   ist ρ ≥ n·(q − a), für jeden Winkel φ √(x² + e²) ≥ x cos φ + e sin φ (x: über den Radius, e:
   über die Stirnebene); rechts eine auf dem Dreieck stückweise lineare Funktion – ihr Kleinstes an
   den Ecken und den Schnitten der Kanten mit den Stirnebenen; n die Normale des Dreiecks quer zur
   Achse, φ in 15°-Schritten, die größte gilt. Gegen OpenCascade an 5000 zufälligen Dreiecken nie
   darüber, in einem Fünftel schärfer als die Kapsel. **Nur, wo sie das Dreieck draußen sieht
   (> 0):** Negative Werte lesen Flanke, Empfehlung und Schlichten unter dem Rand als Tiefe im Teil
   (HALTER_TIEFER) – überall angewandt hob sie −7,6 auf 0, und `test_empfehlung` empfahl ein ER16,
   dessen Mutter 1700 mm³ ins Teil ragte. Halter T3 an der tiefen Tasche: grob 0,9 → 1,2–1,3 mm;
   „Kollision prüfen“ 110 → 85–89 s mit `KEGEL_FEHLER` 0,5 mm (0,25: 92 s, 1 mm: 150 s), dieselben
   Befunde; das G550-Simultanbeispiel 2,3–2,5 → 2,7 s.
3. **Varianten und Zwischenlagen parallel** – sie sind unabhängig: mit dem Haken „Alle
   Kombinationen“ und im gemeinsamen Vergleich (drei Lagen → drei Prozesse) sofort ein Vielfaches.
4. **Höhenfeld:** Kanten nur auf die Stellen ausbreiten, die sie unter dem Kugelradius wirklich
   erreichen (heute Kante × alle Stellen ihres Intervalls), `np.maximum.at` durch sortiertes
   `reduceat` ersetzen. **Gebaut anders (P-2026-10-09-11):** `np.maximum.at` kostete
   nichts (0,5 s); teuer war der Gang durch den Speicher – alle Paare einer Zeile auf einmal.
   Jetzt in Blöcken von 8192 Paaren (Cache), Dreiecke zuerst, Ecken und Kanten nur, wo sie höher
   kommen können, und die Zeilen auf den Nebenrechnern: an der Kuppel 60 → 2,6 s für die
   Hüllfläche, der Vergleich einer Variante 131 → 44 s.
5. **`deckung` vektorisieren** (6 s reines Python an der Kuppel). **Gebaut anders
   (P-2026-10-09-12):** Deckung, Kugelschnitt und Normalen in Stücken auf den Nebenrechnern –
   je Zelle, je Prüfstrecke, je Spitze unabhängig; der Kuppelvergleich damit 44 → 23 s.

Stand nach P-2026-10-09-07 bis -12 (Kuppel, eine Variante Ø 12 Zeilen X frei, 24 Kerne):
131 s → 23 s, bitgleiche Bahn. Was bleibt, ist in einem Prozess: `fahren` (Materialstand),
Maschinenbahn, das Programm – und die Kosten je Stelle der Kollision (Hebel 2). Am
Freiformbeispiel (Ø 4, entlang der Fläche, frei): eine Variante 670 → 211 s, die ganze Bahn
1 067 → 209 s (P-2026-10-09-13) – aus den 30 Minuten sind dreieinhalb geworden.


### 16.6 Qualitätsprüfung des Simultanvergleichs (gebaut, P-2026-10-07-03)

Manuel fragt nach allen geltenden Prüfkriterien und beauftragt, die Lücken zu schließen.
Die bisherige Zulassung durch 19 × 19 Proben mit zusätzlicher Toleranz von 0,05 mm
belegt die verlangte Grathöhe nicht; auch `kollision(..., rohteil=True)` liefert für den
angestellten Kugelfräser bisher keinen Materialvergleich. Der Versionscheck für 1.1.4
war bereits mit P-2026-10-02-85 durchgeführt; ein erneuter Versionswechsel liegt nicht vor.

**Akzeptanzkriterium:** Freiformjob wählen → „5-Achs-Schlichten vergleichen“ → nur eine
Variante ohne Abtrags-, Oberflächen-, Eintritts-, Last- oder Kollisionsbefund übernehmen,
dabei die verlangte Grathöhe ohne zusätzliche Toleranz einhalten und Rückgängig erhalten.

Die unabhängige Prüfung verfolgt den Quader nach den vorherigen Operationen; sie prüft
den kontinuierlichen Kugelschnitt, ganze Flächenzellen einschließlich der Ränder,
BRep-Abstand der Schnittstrecken und die tatsächliche Maschineninterpolation. Die
Vernetzungsunsicherheit verbraucht Qualitätsbudget, statt es zu erhöhen. Nicht darstellbare
Rohteile, Hinterschnitte oder fehlende Einsatzwerte bleiben ausdrücklich ungeprüft.
Im Dialog bleibt die Tabelle; „Restprobe“ wird „Restgrenze“, „vollständig geprüft“ wird
„Material und Modellkollision geprüft“. Eingabeschutz umfasst auch Maschine und Halterbibliothek.

**Gebaut:** Materialraster 0,1 mm, unabhängige Vernetzung höchstens 0,001 mm, bei dünnen
Randzellen bis 0,00025 mm. Ganze Dreiecke müssen innerhalb einer konservativ verkleinerten
Kugelkapsel liegen; überlappende Schnitte werden mit unterteilten Zellen geprüft,
unbewiesene Zellen abgewiesen. Zusätzlich genauer BRep-Abstand der vollständigen
Schnittstrecken, tatsächliche Maschinenstellungen und ihre Zwischenstellungen.
Die Herkunft von Eilgang/Freivorschub bleibt auch nach Verdichtung und G1/G93-Umwandlung
erhalten. Ganze Vorschubzüge ohne Abtrag werden unabhängig von der Luftquote abgewiesen.
Die frühere Zugabe von 0,05 mm zur verlangten Grathöhe entfällt.
Fein geprüfte Bahnen werden mit sechs Koordinatenstellen geschrieben, auch Moduloachsen
und bei der Klartext-Übersetzung;
die Glättungstoleranz beträgt höchstens 0,0001 mm. 0,00011 mm bleiben dafür im Qualitätsbudget
reserviert. Der NC-Rücklesetest prüft die ausgeschriebenen Wörter mit Achsnamen,
Vorzeichen und Modulo-Drehrichtung; die alte Rundung auf drei Stellen erzeugte hier
0,0019 mm Einschnitt und sechs offene Flächenzellen.

Der neue optionale Rampenanlauf korrigiert die senkrechten Einfahrten des Beispiel-Schruppens,
mit dem tatsächlichen Werkzeug-Eintauchwinkel und Freivorschub nur im nachgewiesenen Freien.
Alte Schruppjobs behalten ohne diesen Haken ihre bisherige Bahn. Der Simultanvergleich
rechnet feiner und mit eigenem Qualitätsbudget; alte ungeprüfte Schlichtjobs bleiben erhalten.

**Historischer Beleg vor P-2026-10-08-01; aktuelle Werte in 16.9:** 45 Varianten, Kugel Ø 4/entlang der Fläche/frei; ganzer Job
682,84 s. Restgrenze mit Vernetzungsreserve 0,01694 mm bei verlangten 0,02 mm, 550.457
vollständig abgedeckte Flächenzellen, mindestens 16,82° Kontaktwinkel, Last beim Schlichten
2,756 mm² unter ae × ap = 7,5 mm². Achsgrenzen, Modellkollision und 1 mm Warnabstand ohne
Befund; 54.082 Bewegungen im nachgelesenen Siemens-Beispielprogramm. Die gelesene NC-Bahn
erreicht mit Vernetzungs-, Rundungs- und Glättungsreserve 0,01705 mm Restgrenze und eine
konservative BRep-Abstandsuntergrenze von 0,000383 mm, ohne offene Zelle.
Der frühere Sieger „Zeilen X“ fällt an der vollständigen Flächenprüfung durch.

**Historische Referenz und Leistung vor P-2026-10-08-01:** `tests/golden/freiform_simultan.json` hält 41.135 Punkte mit
Werkzeugachsen/Eilgang und 41.463 Maschinenbefehle mit sechs Nachkommastellen, dazu eine Zeitbestmarke
682,84 s (+0,5 %), gemessene Vergleichszeit 1.220,90 s und Python-Spitzenspeicher 401,89 MiB
(je ×2 Budget). Der Referenztest prüft zusätzlich Materialraster 0,05 mm, Übernahme,
identische neu berechnete Bahn/NC-Sätze, Rückgängig und veraltete Eingaben.
Der Vollvergleich benötigt hier 20 min 15 s und nativ 3,65 GiB Prozess-Spitzenspeicher;
die instrumentierte Referenzprüfung dauert länger als der uninstrumentierte Lauf.
Das Szenario rechnet, übernimmt und macht rückgängig; sichtbar auf dem zweiten Bildschirm.
`test_simultan_nc.py` ergänzt die Referenz des tatsächlichen Siemens-Programmtexts und
prüft die nachgelesene Maschinenbahn mit reservierter Glättungs- und Interpolationstoleranz.
Beide Referenzen anschließend ohne Schreibflag verglichen: keine Bahn-/NC-Abweichung,
Maschinenzeit innerhalb +0,5 %, 1.242,78 s und 401,884 MiB unter den Budgets; abschließender
Vergleich mit NC-Reserve ohne Speicherinstrumentierung 754,81 s.
Das belegt die angebotenen Varianten und die eingerichtete Modellmaschine; eine echte
G550 wurde damit nicht betrieben. Hinterschnitte, weitere Aufspannungen und beliebige
Rohteilformen sind weiterhin offen.

**Eichung (P-2026-10-09-03, `tests/test_simultan_eichung.py`):** An der ebenen Fläche mit der
Kugel Ø 4 und Zeilen im genauen Abstand für 0,02 mm (0,564 mm) misst `fahren()` den Kamm richtig
(0,0195 mm im 0,1- und 0,05-mm-Raster). `deckung()` dagegen lehnt diesen Abstand ab: Ihre
Prüfkugel ist um NETZ + SEHNENFEHLER (0,002 mm) kleiner, dazu die Unterteilung der Zellen – sie
nimmt Zeilen bis 0,52 mm an, wenn die Dreiecke höchstens 1 mm groß sind, bis 0,50 bei 2 mm, und
Dreiecke ab 5 mm Kantenlänge nie (auch nicht bei halbem Abstand). Der Vergleich rechnet darum
jede Variante fester mit Grathöhe ÷ 4 (`simultan_planung.py`, `feinheit`): Zeilen 0,28 statt
0,56 mm, am Freiformbeispiel 153 statt 77 Zeilen, das Schlichten 3,0 statt rund 1,7 min.
`simultan_abtrag.bahn_grathoehe` (0,75 · Grathöhe, Zeilen 0,49 mm) ist die an der ebenen
Fläche geeichte Feinheit. **Sie gilt nicht für jedes Teil (P-2026-10-09-14/-15):** Die Kuppel
nimmt 75 % an (Ø 12, 98 → 74 s), die Freiform mit ihrer gewölbten Erhebung lässt bei 75 % 0,026 mm
stehen, bei 50 % bleiben 1 074 Zellen ungedeckt, erst 25 % besteht. Darum rechnet der Vergleich
ohne Angabe in Stufen (`STUFEN`: 75, 50, 25, 12,5 % – dieselbe Variante feiner, wenn nur die
Materialprüfung ablehnt), und das Feld „Bahn gerechnet für“ im Dialog (sichtbar auch als
`BahnGrathoehe` an der Operation) legt die Feinheit fest, wer sie kennt. Offen: `deckung()` für große ebene
Dreiecke (tiefer unterteilen oder die Zellen vor der Prüfung auf 1 mm teilen).

### 16.7 Rohteil/Fertigteil beim Simultanschlichten (gebaut, P-2026-10-07-04)

Manuel: Der Vergleich ist bei vier Achsen deutlich schöner. Dort wird das Rohteil beim
Abfahren abgetragen und am Ende mit Materialfarben über dem Sollteil gezeigt; bei fünf
Achsen blieb bisher wegen der Rundachsbewegung nur der unveränderte transparente Kasten.
Die vorhandene Darstellung und Bedienung werden wiederverwendet: Schieber, „Bahn“ und
„Teil“, am Ende grün/gelb/rot/blau mit der vorhandenen Legende. Die Kugelmitten kommen
aus der tatsächlichen Maschinenkinematik; die Werkzeugspitze darf bei einer angestellten
Kugel nicht als Mitte eines senkrechten Werkzeugs gelesen werden. Ungeeignete
Voroperationen/Hinterschnitte bekommen damit keinen falschen Materialnachweis.

Die vorhandene Oberfläche bleibt gleich:

```text
[Abspielen]  [<]  ======== Schieber ========  [>]
[x] Bahn  [x] Teil
Am Ende bleiben … mm …  Grün: Aufmaß · Gelb: mehr · Rot: Rest · Blau: im Teil
Die Farben zeigen die Materialvorschau; die genaue Grathöhe prüft der Vergleich.
```

**Akzeptanzkriterium:** Den geprüften Freiformjob auf der Maschine öffnen → zum Ende fahren
→ abgetragenes Rohteil mit Materialfarben und Sollteil wie beim 4-Achs-Vergleich sehen,
mit „Teil“/„Bahn“ umschalten und zum Anfang zurückgehen können.

`simultan_restbild` nutzt den vorhandenen Quader-Abspieler und seine Materialfarben mit
0,5-mm-Anzeigeraster; die Kugelmitte kommt aus der Spitze und der tatsächlichen Achse.
Das ist ein Bild, keine zusätzliche Qualitätszulassung oder Erweiterung der allgemeinen
Kollisionsprüfung. Die feinere Material-/NC-Prüfung aus 16.6 bleibt maßgebend.

### 16.8 Anstellung über die ganze Bahn voraussehen (P-2026-10-07-05, qualifiziert mit P-2026-10-08-01)

Manuel fordert eine globale optimale Bearbeitung beliebiger Teile. Physische Erreichbarkeit,
Werkzeuge, Aufspannung und Qualitätsgrenze müssen das Problem begrenzen; geschlossene
Innenräume und nicht erreichbare Hinterschnitte können keine Fräsbahn erhalten. Der bisherige
freie Kandidat hält örtlich seine vorige Richtung, bis der Kontaktwinkel sie verbietet,
ohne spätere Flächenneigungen zu berücksichtigen.

Als zusätzlicher Kandidat wird die ganze Folge gemeinsam geplant: acht Richtungen um den
Kontaktkegel, die bisherige freie Folge, eine vom Ende aus geplante freie Folge und senkrecht,
wo der Kontaktwinkel dies erlaubt. Dynamische Programmierung minimiert die Summe der
Richtungsänderungen in diesem endlichen Graphen; unzulässige End- und Zwischenwinkel sperren
Verbindungen. Das ist keine globale Minimierung der realen Maschinenzeit. Die vollständige
Maschinenzeit entscheidet danach zwischen diesem und den bisherigen Kandidaten; die gleichen
Material-, BRep-, Kinematik-, Last- und Kollisionsprüfungen bleiben die Zulassung.
Eine zusätzliche Tabellenzeile je Werkzeug/Bahnrichtung zeigt „Frei, ganze Bahn“.

Die neue erste Anstellung deckte bei der NC-Nachprüfung eine bislang immer positiv
geschriebene erste Modulo-Rundachsbewegung auf: −39° wurden von der Nullstellung aus
als +321° ausgegeben. Ohne bereits bekannte Rundstellung muss die erste Ausgabe daher
das Vorzeichen des geplanten Winkels berücksichtigen; danach entscheidet der tatsächliche
Winkel davor. Der vollständige Programmtext muss dieselbe Anfahrt wie das Zeitmodell haben.

```text
Werkzeug | Bahnrichtung | Anstellung        | Jobzeit | Befund
Kugel …  | entlang …    | Richtung frei     | …       | …
Kugel …  | entlang …    | Frei, ganze Bahn  | …       | …
```

**Akzeptanzkriterium:** 3D-Schlichten wählen → „5-Achs-Schlichten vergleichen“ → auch
„Frei, ganze Bahn“ mit vollständiger Maschinenzeit und denselben Zulassungsprüfungen
vergleichen, die schnellste zugelassene Variante rückgängig machbar übernehmen und ihre
geplante Anfahrt im NC erhalten können.

**Messung vor der verbesserten Schruppfolge; aktuelle Werte in 16.9:**
Gegen vollständiges Auszählen des Richtungsgraphen geprüft; eine örtliche Sackgasse mit
wechselnder Flächenneigung kostet 68° statt der vorausschauenden 34°. Am komplexen
Freiformbeispiel reduziert die zusätzliche Variante die Maschinenzeit nur von 682,84391 s
auf 682,54859 s. Alle 550.457 Flächenzellen abgedeckt, Restgrenze 0,01694 mm bei 0,02 mm;
Übernahme, Neuberechnung und Rückgängig stimmen mit der geprüften Richtungsfolge überein.
Separate Referenz `tests/golden/freiform_simultan_gesamt.json`, instrumentiert 1288,57 s
und 401,89 MiB Python-Spitzenspeicher, innerhalb der bisherigen Budgets.
Die gespeicherten Achswerte und der tatsächliche Siemens-Export erhalten zusätzlich eine
eigene Referenz; 53.916 Bewegungen, ausgeschriebene Restgrenze mit allen Reserven
0,01704942 mm und BRep-Mindestabstand 0,00038221 mm bei reservierten 0,00036 mm.

### 16.9 Schruppfolge des Freiformbeispiels verbessern (P-2026-10-08-01)

Manuel lehnt die gespeicherte Bahn ausdrücklich ab: im Abspieler „3D-Schruppen T1“,
viele kreuzende Leerwege und Anläufe. Die alte Folge hat 82 getrennte Schnittzüge,
8,28 min Schruppzeit und im 0,25-mm-Prüfraster 30,69 % Luft im normalen Vorschub.
Eine goldene Prüfsumme bestätigt ihre Wiederholbarkeit, keine gute Strategie.

Die Auswahl erfolgt nun nach Rampen und freien Verbindungen. Bereits geräumte Stellen
bekommen keine zusätzliche 0,1-mm-Rampe; auch beim Rampenanlauf gelten die vorhandenen
materialgeprüften Freiwege. Das Beispiel nutzt Manuels ap 25 mm und 3-mm-Zwischenlagen.
1/2/3/4 mm wurden gemeinsam mit dem Schlichtrest untersucht: 3 mm hält die Last beider
Fräser, 4 mm überlastet beide. Mit neu gerechneten Schlichtanfahrten bestehen Eintritt,
Freivorschub und Last auch im halbierten 0,05-mm-Prüfraster. Die vollständige Flächen-,
Modell-/Kollisions- und ausgeschriebene NC-Zulassung beider freien Richtungsfolgen ist
bestanden: 357,52 s Gesamtzeit, 0,01694 mm Restgrenze, alle 550.457 Zellen abgedeckt;
auch im 0,05-mm-Raster, exakter frischer NC-Export und konservative BRep-Untergrenze
0,00038208 mm bei reservierten 0,00036 mm. Alle 60 aktuellen Kombinationen wurden
am neuen Materialstand verglichen: Ø 4/entlang der Fläche/ganze Richtungsfolge bleibt
der schnellste zugelassene Kandidat; Vergleichszeit 1060,40 s. Die separate
instrumentierte Qualitätsprüfung benötigt 1111,21 s und 401,26 MiB Python-Spitze.

Vollständige Ringe und ein Adaptiv-Versuch wurden verworfen: längere Zeit bzw. ein
Freivorschubabtrag. Die Änderung ist eine geprüfte Verbesserung dieses Beispiels und
des Anlaufvergleichs; allgemeine Hinterschnitte, Aufspannungswahl und globale
Optimalität beliebiger Teile bleiben ungelöst.

**Akzeptanzkriterium:** Freiformbeispiel öffnen, „3D-Schruppen T1“ neu berechnen und
abfahren → die geprüfte Bahn bearbeitet dasselbe Rohteil mit weniger Leerwegen und
kürzerer Gesamtzeit, ohne Einschnitt, Abtrag im Eil-/Freivorschub oder unzulässigen
Eintritt und Werkzeuglast.

### 16.10 Schruppen und Schlichten gemeinsam planen (P-2026-10-08-03)

Manuel fordert die globale Bearbeitungsoptimierung erneut. Bislang ist nur das
Schlichten variabel; der feste Materialstand nach dem Schruppen kann den Sieger
bestimmen. Ein kleinerer Schruppaufwand kann den Schlichtanlauf und seine Last
vergrößern. Daher werden beide gemeinsam verglichen, statt die Schruppzeit zuerst
allein zu minimieren.

Der bestehende Dialog erhält eine Wahl für die direkt vorhergehende 3D-Schruppoperation.
Ihr eingerichteter Fräser, ap, ae und Aufmaß bleiben Vorgaben; innerhalb eines sichtbaren
Zwischenlagenbereichs werden alle festgelegten Werte einschließlich der aktuellen
Einstellung mit allen bisherigen Schlichtwerkzeugen/-richtungen/-anstellungen geprüft.
Der Schlichtanlauf beginnt jeweils beim tatsächlichen Material dieser Vorbearbeitung.
Unzulässiges Schruppen weist den gesamten Zweig ab. Die vollständige Maschinenfahrt
samt Werkzeugwechseln entscheidet über die schnellste zugelassene Folge.

```text
[ ] Schruppen mit vergleichen
Zwischenlagen: von [1,0 mm] bis [4,0 mm]
Schritt [0,5 mm]
Zwischenlage | Schlichtwerkzeug | Bahn | Anstellung | Jobzeit | Restgrenze | Prüfung
[Varianten berechnen und prüfen]             [Geprüfte Folge übernehmen]
```

Alle Zweige verwenden Objektansichten; der Vergleich ändert weder Dokument noch
Bibliothek. Übernehmen aktualisiert beide Operationen in einer Transaktion und
vergleicht die neu berechneten Bahnen mit der geprüften Folge. Änderungen an Eingaben,
Maschine oder Werkzeugdaten sperren veraltete Ergebnisse. Abbrechen darf niemals eine
unvollständige Auswahl freigeben.

Duplicate-/FreeCAD-Check: kein gemeinsamer Schrupp-/Schlichtvergleich im Projekt oder
Git-Verlauf. FreeCADs Surface-/Adaptive-Operationen erzeugen einzelne Bahnen; die
vorhandenen Addon-Material-/Maschinen-/Kollisionsprüfer werden weiterverwendet.
Der Suchraum ist endlich und angegeben. Das Ergebnis ist dessen schnellste zugelassene
Folge, kein Nachweis über unbekannte Werkzeuge, andere Aufspannungen oder beliebige
kontinuierliche Bahnen. Räumlicher Materialstand, Zugänglichkeit und Aufspannungsplanung
bleiben weitere erforderliche Teile der allgemeinen Forderung.

**Akzeptanzkriterium:** Schlichtoperation wählen → „5-Achs-Schlichten vergleichen“ →
„Schruppen mit vergleichen“ und den Zwischenlagenbereich wählen → die schnellste
vollständig geprüfte Gesamtfolge aus diesem Bereich gemeinsam übernehmen und mit
Strg+Z beide Operationen auf ihren vorherigen Stand zurücksetzen können.

**Gebaut und geprüft:** Unverändernde verschachtelte Jobansichten, aktueller Wert zusätzlich
zum Bereich, Gesamtzeitvergleich, früh begrenzte Zulassung nach der Bestzeit und gemeinsame
atomare Übernahme. Eingabeschutz erkennt auch noch nicht neu berechnete Schruppänderungen;
der alte reine Pfadvergleich übersah sie. Die neu berechneten Pfade und der tatsächliche
NC-Export stimmen mit dem geprüften Kandidaten überein. Am Standardfräser-Test mit Kuppel
58,61 → 46,47 s, Zwischenlagen 2 statt 1 mm; Raster 0,05 mm, Fehler-Rollback und ein Undo
für beide Schritte bestanden. Frische Referenz ohne Schreibflag: 211,24 s und 240,43 MiB
Python-Spitze. Dialog auf DP-1 geprüft, kompakte Bereichsfelder und beide Knöpfe erreichbar.
Der große Freiformvergleich wird separat archiviert; diese Zahlen sind kein neues Optimum
für beliebige Teile oder Aufspannungen.

### 16.11 Ergebnis der gemeinsamen Freiformplanung übernehmen (P-2026-10-08-04)

Die gemeinsame Planung findet für den großen G550-Job einen weiteren zulässigen
Materialzweig: 3,5-mm-Zwischenlagen statt 3 mm, vollständige Folge 316,63 statt 357,52 s.
Das Schlichten verarbeitet mehr Rest, hält aber mit 6,82 mm² die Grenze von 7,5 mm².
2,5 mm kostet 380,85 s, 4 mm überschreitet beim Schruppen 46,72 statt erlaubten
37,5 mm². Dieselben 550.457 Flächenzellen sind abgedeckt; kein schneller Abtrag,
kein unzulässiger Eintritt und keine Modellkollision. Dies ist zunächst der gemeinsame
Vergleich von vier Zwischenlagen mit beiden freien Anstellungen entlang der Fläche.

Vor Aktualisierung der Beispieldateien mussten beide Richtungsfolgen erneut ihre
Material-/Modell-, feineres-Raster-, Übernahme-/Undo-, NC- und exakten Referenzprüfungen
bestehen. Diese Prüfungen sind abgeschlossen. Der zusätzliche Vergleich aller 60
Schlichtkombinationen am 3,5-mm-Materialstand bestätigt den Sieger in 982,09 s;
örtliche Folge 317,17 s, ganze Richtungsfolge 316,63 s. Schruppen 2,16 statt 2,86 min;
die Last im zusätzlichen 0,05-mm-Raster beträgt 37,3222 mm² unter 37,5 mm².
Die feine Vorbearbeitung ist jetzt ausdrücklich Teil der Qualitätsprüfung.

Die gespeicherten NC-Exporte haben 45.170 bzw. 45.682 Bewegungen, keine offene
Flächenzelle und keinen schnellen Abtrag; BRep-Untergrenze 0,00038270 mm bei reservierten
0,00036 mm. Beide frisch geladenen tatsächlichen Exporte sind ohne Schreibflag exakt
gegen die neuen Referenzen geprüft. Instrumentierte Qualitätsprüfung der ganzen Folge:
1066,58 s und 401,22 MiB Python-Spitze. Die vorherigen Bestmarken bleiben im lokalen
Archiv nachvollziehbar. Maschinenansicht/-stellung und persönliche Bibliothek unverändert.
Das Ergebnis gilt für die untersuchten Zweige; räumlicher Materialstand, Hinterschnitte
und zusätzliche Aufspannungen sind damit weiterhin nicht gelöst.

**Akzeptanzkriterium:** Freiformbeispiel neu berechnen und abfahren → der gemeinsame
Schrupp-/Schlichtjob mit 3,5-mm-Zwischenlagen erreicht die kürzere geprüfte Gesamtzeit,
bei unveränderten Werkzeug-, Qualitäts- und Lastgrenzen und identischer geprüfter NC-Bahn.


### 16.12 Räumlicher Materialstand zwischen 3+2-Richtungen (P-2026-10-08-05)

Manuel verlangt Weiterarbeit bis zur allgemeinen Gesamtplanung. Die bisherige
Materialübernahme zwischen geschwenkten Ebenen schneidet Höhenfelder ineinander:
Eine Säule kennt nur Boden und Oberkante. Ein seitlicher Schnitt unter einem
Überhang darf aber Material oberhalb und unterhalb stehen lassen. Solche Hohlräume
müssen für die nächste Richtung erhalten bleiben.

Der neue Kern speichert mehrere getrennte Z-Abschnitte je XY-Strahl. Die Abschnitte
des tatsächlichen Rohteilkörpers stammen blockweise aus FreeCADs öffentlicher
BRep-Schnitt-API, ohne Ersatz des Körpers durch seinen Begrenzungsquader.
Kugelbewegungen und endliche Schaftfräser mit fester, beliebiger Richtung schneiden
kontinuierliche Intervalle; eine neue 3+2-Ebene liest den gemeinsamen Rest in ihrem
Koordinatensystem. Schneidenlänge, Rohteilgeometrie, Ebene und tatsächliche Pfade gehören
zur Kennung. Nicht unterstützte Werkzeugformen oder wechselnde Achsen erhalten
konservativ das ursprüngliche Rohteil statt erfundener Freiräume.

Duplicate-/FreeCAD-Check: kein mehrschichtiger räumlicher Materialstand im Projekt;
`materialstand._von_oben_in_der_ebene` verwendet bisher Höhenfelder. FreeCADs native
`Shape.common` mit senkrechten Strahlen liefert die getrennten BRep-Abschnitte; sein
vorhandener Simulator stellt die Fräser im Python-Ablauf mit fester Z-Richtung.
Vorprobe: 320 Strahlen durch einen Körper mit Seitenhöhlung liefern 480 Abschnitte,
bei x/y 0,5 getrennt Z 0…5 und 11…18.

Das XY-Raster bleibt ein Materialmodell mit ausgewiesener Auflösung. Die vorhandene
feine Simultan-/NC-Qualitätszulassung wird dadurch nicht ersetzt. Kontinuierliches
Umorientieren des Schaftfräsers und automatische Aufspannungswahl sind weitere Schritte.

**Akzeptanzkriterium:** Nach einer seitlichen 3+2-Bearbeitung eine weitere geschwenkte
Ebene anlegen → der Materialstand erkennt den geräumten Hohlraum und erhält das Dach
und den Boden darüber bzw. darunter, auch nach Ändern der Schneidenlänge und Neuberechnen.


**Gebaut und geprüft:** BRep-Abschnitte blockweise ohne Vernetzung des Rohteils,
kontinuierliche gerichtete Zylinder- und Kugelschnitte, endliche Schneidenlänge und
atomare unabhängige Materialzweige. Beide Sweeps gegen native BRep-Boolean-Sweeps
und der Zylinder zusätzlich gegen dichte unabhängige Zeitstellungen geprüft.
Im echten 3+2-Job liegt die nächste Wand bei X 40 mm: vorher falsch X 20,75,
jetzt konservativ X 39,5 bei 0,5-mm-XY-Raster und 0,25-mm-Höhenschritt.
Dach und Boden bleiben erhalten. Schneidenlänge, aktive Vorgänger und veränderte
Rohteilgeometrie invalidieren den Stand. Frische Referenz ohne Schreibflag:
46,46 s und 218,32 MiB Python-Spitze, innerhalb 120 s / 250 MiB.
Vorhandene 3+2- und Sprachprüfung bestanden; der ursprüngliche G550-NC-Export
bleibt exakt. Diese Materialübernahme ist keine neue Grathöhenzulassung für beliebige
Simultanflächen; dafür bleiben die bestehenden feineren Modell-/NC-Prüfungen maßgebend.


**Maschinenweite Vorgabe von Manuel (2026-10-08):** Alle Strategien müssen die
gewählte eingelesene Maschine verwenden, einschließlich ihrer Achsanordnung,
Verfahrwege und tatsächlichen Schwenkbereiche. Erreichbare Richtungen werden daraus
abgeleitet; unerreichbare Bereiche werden mit Grund ausgelassen und ausdrücklich
als unbearbeitet ausgewiesen. Sie zählen niemals als abgetragen oder als fertiges
Teil. Die folgende Zugänglichkeits-/Gesamtplanung darf keine G550-Vorgaben festlegen.


### 16.13 Gewählte Maschine und ihre Grenzen verbindlich verwenden (P-2026-10-08-06)

Manuel fordert maschinenneutrale Strategien aus den tatsächlichen Achsen und
Schwenkbereichen, mit ausdrücklich unbearbeiteten nicht erreichbaren Bereichen.
Der bestehende Schwenkdialog überspringt jedoch eine Maschine mit weniger als zwei
Rundachsen und kann dann eine andere offene Maschine oder einen fiktiven A/C-Tisch
verwenden. Eine 3-Achs-Fräse kann ihre feste Spindelrichtung bearbeiten; eine
4-Achs-Maschine nur ihre tatsächlich erreichbaren Richtungen. Beide dürfen keine
zusätzlichen Rundachsen erhalten.

Die gewählte/gespeicherte Maschine bleibt verbindlich. Ohne Zuordnung kommt nur
eine eindeutig einzelne offene Maschine in Frage; fehlt sie oder ist die Definition
unlesbar, bleibt Übernehmen gesperrt. Rundachsen samt eingelesenen Grenzen werden
im Dialog gezeigt. Eine feste passende Spindelrichtung braucht keine Schwenkbewegung;
andere Richtungen werden mit Grund abgewiesen. Neigung/Richtung beschreiben die
Werkzeugrichtung im Job, nicht ein pauschales Maschinenlimit; die volle Kugel ist
0…180° möglich, die reale Achskette und ihre Grenzen entscheiden über die Zulassung.

```text
Maschine: [tatsächlich dem Job zugeordnete Maschine]
Rundachsen: [A von … bis … / B …] oder [Feste Spindelrichtung]
Fläche / Werkzeugrichtung wählen
[Erreichbar ohne Schwenken / Erreichbar mit … / Nicht erreichbar: …]
[OK nur bei zugelassener Richtung]
```

Duplicate-/FreeCAD-Check: der Ausschluss `len(rundachsen) >= 2` ist weiterhin im
aktuellen Helper; kein verbindlicher Mehrmaschinen-Test. Die vorhandene Achskette,
Grenzen und inverse Kinematik werden verwendet, keine Maschinenannahmen neu gebaut.

**Akzeptanzkriterium:** Job mit gewählter 3-/4-/5-Achs-Maschine bei zusätzlich offener
anderer Maschine öffnen → der Schwenkdialog behält die Jobmaschine, zeigt deren echte
Rundachsen/Grenzen und erlaubt ausschließlich mit ihr erreichbare Richtungen.

Ohne positionierende Rundachsen schreibt ein nur anders ausgerichteter CAM-Bezug
seine realen XYZ-Punkte ohne Schwenkzyklus und ohne erfundenen Z-Schwenkanlauf.
Eine passende bereits waagerechte Richtung verwendet den Grundjob.


**Gebaut und geprüft:** Native Gegenprobe bestätigt zuvor die unerlaubte Ersatzwahl
G550 statt gespeicherter 3-Achs-Fräse. Jetzt bleibt die echte Zuordnung auch mit
0/1 Rundachsen erhalten; fehlende oder mehrdeutige Zuordnung gesperrt. Alle sechs
Beispielmaschinen samt realen Richtungen/Grenzen geprüft. Neuer und bisheriger
vollständiger Dialog auf DP-1 OK; Anschlagänderung vor OK wirksam, kein halber Job.
Echter 3-Achs-Ebenenjob mit Standardfräser schreibt nur transformierte XYZ, Siemens
und LinuxCNC nachgelesen; der bisherige G550-Export bleibt exakt referenzgleich.
Das alte GUI-Szenario verwendete bloß generische Maschineninformationen und ein
festes falsches NC-Vorzeichen; alter und neuer Abschnittsexport waren bytegleich.
Die Prüfung liest jetzt reale Definition, NC-Drehsinne und das ganze Programm.
Automatische Zugänglichkeit und unbearbeitete Teilbereiche sind weiterhin der nächste
Baustein; die jetzige Freigabe prüft eine einzelne vorgegebene Werkzeugrichtung.


### 16.14 Tatsächliches Werkzeug für den Maschinenzugang (P-2026-10-08-07)

Die Jobmaschine bleibt nun verbindlich. Ihr Richtungsplaner verwendete jedoch die
Z-Achse der Aufnahme und im Dialog grundsätzlich Aufnahme/Nummer 1, ohne die
gewählte Einspannung. Bei einem gewinkelten Halter stimmt das nicht mit der echten
Werkzeugachse überein. Native Gegenprobe an der 3-Achs-Fräse: Richtungsplaner Z,
Vorwärtskinematik X, 90° Unterschied.

Die Werkzeugrichtung verwendet dieselbe Einspannung mit Halterlage wie die
Kinematik. Im Schwenkdialog steht das tatsächlich gewählte Jobwerkzeug; seine Nummer
bestimmt die Aufnahme, seine reale Länge und Halterlage gehen in den Maschinenzugang
ein. Wechseln des Werkzeugs rechnet die Freigabe neu. Vor OK werden aktuelle Werkzeug-,
Halter- und Maschinenwerte gelesen. Ohne Jobwerkzeug ist die Richtung nicht freigegeben.
Das ist die Voraussetzung für den folgenden Bericht über bearbeitbare und ausgelassene
Bereiche; ein nomineller Spindelzugang darf kein falscher Werkzeugzugang sein.

```text
Maschine: [Jobmaschine]
Werkzeug: [T… tatsächlich eingespanntes Werkzeug ▼]
Positionierende Rundachsen: [eingelesene Grenzen / feste Spindelrichtung]
Fläche / Werkzeugrichtung
[Erreichbar mit diesem Werkzeug / nicht erreichbar]
```

Duplicate-Check: vorhandene Einspannung kennt ihre Achse, aber `Maschine.richtung`
verwendet sie nicht; keine Werkzeugwahl im Schwenkdialog. Die bestehende öffentliche
FreeCAD-Kinematik und Addon-Einspannung werden verwendet, ohne neue Winkelannahmen.

**Akzeptanzkriterium:** Im Job ein gerades und ein gewinkelt eingespanntes Werkzeug
wählen → der Schwenkdialog verwendet jeweils dessen Aufnahme und tatsächliche Achse,
zeigt entsprechend verschiedene erreichbare Richtungen und prüft vor OK die aktuelle
Halterlage statt der nominellen Spindelrichtung.


**Gebaut und geprüft:** Alle sechs Maschinenarten mit 0/45/90°-Einspannung und
Achsenstellungen 0/20° gegen die tatsächliche Vorwärtskinematik geprüft. GUI auf
DP-1: Werkzeugwechsel, aktuelle externe Halteränderung, echte seitliche Ebene ohne
fiktive Rundachse, Job-Undo, getrennte Revolverplätze 1/8 und fehlendes Werkzeug.
Beim Job-Undo bleibt ein unbenutzter nativer Rohteilklon übrig; der Ebenenjob selbst
wird entfernt, diese Ressourcenbereinigung ist gesondert offen. Sprachprüfung und
frischer G550-Export referenzgleich, persönliche Werkzeugbibliothek unverändert.

### 16.15 Simultan mit tatsächlichen Maschinenachsen (P-2026-10-08-08)

Native Gegenprobe: Ein Job mit 30°-Werkzeugrichtung an der festen 3-Achs-Fräse
schreibt dieselbe senkrechte Bahn ohne Hinweis. Im Kern wurden Maschinen mit
weniger als zwei Rundachsen pauschal auf senkrecht zurückgesetzt; nach einem
Richtungs-/Grenzfehler machte der Postprozessor dieselbe Ersatzbewegung.
Das widerspricht Manuels Vorgabe, nicht erreichbare Bearbeitung auszulassen.

Die tatsächliche Richtungsauflösung entscheidet auch mit null oder einer
Rundachse. Eine feste Werkzeugrichtung wird in ihre echten XYZ-Punkte umgerechnet,
ohne erfundenen Schwenkanlauf. Ein Rundkreis mit einer realen Rundachse ist möglich,
wenn jede Richtung und deren Anschläge passen. Nicht erreichbare Operationen
werden ausdrücklich als unbearbeitet ausgelassen, niemals senkrecht ersetzt.
Der Gesamtvergleich nimmt ebenfalls keine bestimmte Rundachsenzahl an; nur
vollständig zugelassene Varianten sind weiterhin übernehmbar. Das Auslassen
sicher getrennt fahrbarer Teilbereiche folgt als eigener Schritt.

```text
Programm / Maschinenprüfung
[Operation]: [erreichbar mit tatsächlichen Achsen]
[Operation]: unbearbeitet – ausgelassen: [Richtung / eingelesener Anschlag]
```

Duplicate-Check: Das senkrechte Ausweichen stammt aus dem bestehenden Simultan-
Adapter, ist kein vorhandenes maschinenbezogenes Auslassen. FreeCAD stellt die
Kinematik bereit; ihr gelesener Achsbaum und die vorhandene Richtungsauflösung
werden verwendet, keine pauschalen Maschinenmodelle.

**Akzeptanzkriterium:** Dieselbe Operation an einer festen, einer einrundachsigen
und einer zweirundachsigen Maschine prüfen und exportieren → jede erreichbare
Werkzeugrichtung wird mit deren echten Achsen gefahren, eine unerreichbare
Operation bleibt ausdrücklich unbearbeitet und erzeugt keine senkrechte Ersatzbahn.


**Gebaut und geprüft:** Alle sechs Maschinen mit tatsächlichen 0/1/2 Rundachsen
und Kugelmitte gegen unabhängige Vorwärtskinematik; einzelne C-Achse mit gewinkelter
Einspannung fährt tatsächlich, gelesener ±2°-Anschlag sperrt die angeforderte 30°-Lage.
Keine fiktiven Achsen, keine senkrechte Ersatzbahn, Quelldaten unverändert.
2,11 s / 33,80 MiB Python für die kleine Richtungsgegenprobe; kein Zerspanungsbenchmark.
Bestehender Simultankern und native Anstellbahn bestanden, G550-Kaltexport exakt
referenzgleich. GUI auf DP-1 mit echter Freiformoperation: unbearbeitet sichtbar,
null Bewegungssätze bei ausgelassener Operation; 3-/4-Achs-Zuordnung bleibt erhalten.
Die erste GUI-Probe hatte eine ebene statt einer Freiformfläche und damit keine
Schnittbahn; der abschließende Lauf verwendet eine echte gewölbte Fläche.

### 16.16 Ausgelassene Ebenen bleiben im Material (P-2026-10-08-09)

Native Gegenprobe: Eine gespeicherte 30°-Stellung gilt im gemeinsamen Ebenenhelper
weiterhin als passend, obwohl die gelesene A-Grenze inzwischen nur ±10° beträgt.
Der Postprozessor darf diese Fläche nicht bearbeiten. Auch der Materialstand darf
ihre nicht gefahrenen Schnitte nicht als Abtrag der Vorbearbeitung übernehmen.

Jede gespeicherte und neu gelöste Rundstellung muss die aktuellen Anschläge
bestehen. Die gemeinsame Ausgabe lässt einen nicht mehr erreichbaren Ebenenbereich
mit allen darin verwendeten Strategien ausdrücklich unbearbeitet aus; andere
Ebenen bleiben im Programm. Der räumliche Rest prüft dieselbe tatsächliche
Jobmaschine und Einspannung, lässt diesen Bereich stehen und invalidiert seinen
Cache bei geänderter Erreichbarkeit. Ohne zugewiesene Maschine bleibt der bisherige
rein geometrische Materialentwurf bestehen; eine nicht lesbare tatsächliche
Zuordnung erlaubt keinen angenommenen Abtrag.

```text
Programm / Bereich
Ebene 1: [erreichbare Operationen]
Ebene 2: unbearbeitet – ausgelassen: [eingelesene Schwenkgrenzen]
Ebene 3: [erreichbare Operationen]
Restmaterial: Ebene 2 bleibt stehen
```

Duplicate-Check: Der Ebenenhelper existiert, prüft bei gespeicherter passender
Richtung aber keine Grenzen; der räumliche Replay kennt bisher keine Maschinen-
zuordnung. FreeCAD liefert die tatsächliche Gelenkkinematik; diese wird benutzt.

**Akzeptanzkriterium:** Mehrere Ebenen mit beliebigen Strategien anlegen, dann einen
Schwenkbereich so begrenzen, dass eine Ebene nicht mehr erreichbar ist → das Programm
lässt nur diesen Ebenenbereich ausdrücklich unbearbeitet aus, erreichbare Ebenen
bleiben fahrbar und der Vergleich zum Fertigteil zeigt sein Material weiterhin.


**Gebaut und geprüft:** Native Gegenprobe bestätigt die zuvor wiederverwendete
30°-Stellung trotz ±10°-Anschlag. Jetzt gespeicherte und neu gelöste Stellung
innerhalb echter Grenzen; unerreichbare Ebene ohne Schwenk-/Schnittsätze, andere
Ebene weiterhin im Siemens-/LinuxCNC-Programm und nachgelesen. Räumlicher Rest
behält 4318,352 mm³ ausgelassenes Material, Dach/Boden bleiben; aktueller Anschlag
invalidiert den Cache, erweiterter Anschlag stellt den geometrischen Abtrag wieder
her, fehlende tatsächliche Maschinendatei rechnet keinen Abtrag. 48,95 s / 230,58 MiB
Python kalt (Gegenprobe des Materialkerns, kein Zerspanungsvorschlag). Bestehender
Raumkern referenzgleich; bestehende Ebenenprüfung mit echter Maschine und ihrer
DIN-Vorzugsausgabe bestanden. GUI DP-1: beide nativen Materialmodelle, wirklich
ausgelassenes Material separat rot und expliziter Programmhinweis bei weiter
enthaltener anderer Ebene. Erste Aufnahme zeigte die alte aktive Ansicht; jetzt
die eigene 3D-View erfasst und das MDI-Vergleichsfenster sichtbar ausgewählt.
Sprachprüfung und G550-Kaltexport referenzgleich.

### 16.17 Gemeinsame Bahnprüfung für tatsächliche Achsen (P-2026-10-08-10)

Native Gegenprobe: Ein gewöhnlicher Abschnitt mit A30 wird für eine tatsächlich
C-positionierende Maschine unverändert und ohne Hinweis ausgegeben. Einzelne
Strategien dürfen sich nicht auf die Prüfung der Simultan- oder Ebenenart verlassen.

Die gemeinsame Ausgabe prüft die tatsächlich gefahrenen Sätze gegen dieselbe
Kinematik und die eingelesenen Achsgrenzen wie „Auf der Maschine prüfen“. Nicht
vorhandene Rundachsen und unerreichbare Stellungen lassen den zugehörigen Bereich
als ganze Operation ausdrücklich unbearbeitet aus. Andere Operationen bleiben.
Kreisbögen prüfen auch die inneren Achsextrema. Dieselbe Entscheidung geht in den
Materialstand ein; ein nicht ausgegebener Schnitt erzeugt keinen angenommenen
Abtrag. Für gültige Bahnen bleibt die Ausgabe identisch. Feinere Unterteilung einer
zusammenhängenden Schnittbahn verlangt eigene qualifizierte An- und Rückzüge.

```text
Operation 1: [gültige vorhandene Achsen und Stellungen]
Operation 2: unbearbeitet – ausgelassen: [fremde Achse / Verfahrgrenze]
Rest: Bereich der Operation 2 bleibt stehen
```

Duplicate-Check: Gemeinsame Reichweitenprüfung ist vorhanden, der normale Export
wendet sie bislang nicht an. Ihre vorhandenen Bahn-/Kreis- und Bereichskerne werden
wiederverwendet; kein eigener Maschinen- oder Bogenersatz.

**Akzeptanzkriterium:** Gewöhnliche, Rundum- und Simultanoperationen mit einer
zugeordneten Maschine exportieren → ausschließlich vorhandene, innerhalb der
aktuellen Grenzen liegende Achsbewegungen werden geschrieben, andere Operationen
bleiben ausdrücklich unbearbeitet und ihr Material wird nicht als entfernt gezählt.


**Gebaut und geprüft:** Alle sechs Maschinen, gültige gewöhnliche Bahnen unverändert,
fremde Rundachse als unbearbeitet ausgelassen; reale C-Grenze, lineare Achse und
innere Kreisextrema geprüft. Absolute/relative Rundbewegungen werden schon vor
bekannter XYZ-Lage gegen die gelesenen Grenzen geprüft. Jobzuordnung wird auch im
direkten Export benutzt; unlesbare Zuordnung erlaubt keine gedachte Bewegung.
Export/Abspieler/Materialfolge teilen dieselbe Prüfung. Ausgelassene Operationen
fehlen im Abspieler und senken kein Material. Materialnachrechnen verwendet denselben
Zugangsschlüssel; bestehende Material-/Ebenen-/Simultanprüfungen bestanden.
GUI DP-1 mit zwei gewöhnlichen Bereichen: fehlende A-Achse sichtbar ausgelassen,
anderer Bereich im Programm und Abspieler. G550-Kaltexport exakt referenzgleich.
Gemeinsame Schrupp-/Schlichtfolge einschließlich goldenem NC, feiner Zulassung,
Übernahme/Undo/Abbruch unverändert: 46,470 s Bearbeitung, 6181 NC-Sätze; Rechnung
213,721 s / 240,444 MiB Python, Referenz 210,395 s / 240,434 MiB. Keine neue
Referenz geschrieben. Granularität bleibt ganze Operation/Ebene; automatische
sichere Teilbahnunterteilung und allgemeine kontinuierliche Materialfolge offen.

### 16.18 Getrennte Simultanschnittzüge (P-2026-10-08-11)

Manuel beauftragt das Weiterbauen der Teilbereiche. Heute verwirft bereits ein
unerreichbarer Schnittzug alle anderen Schnittzüge derselben Operation. Künftig
bleiben vollständig erreichbare Züge zwischen vorhandenen Eilgängen erhalten.
Ein Zug mit einer unerreichbaren Stelle bleibt vollständig unbearbeitet; es wird
keine neue Einfahrt mitten im Material erfunden. Neu entstehende Verbindungen
zwischen den vorhandenen Rückzugspunkten müssen reale Achsgrenzen und die bestehende
kontinuierliche BRep-Kollisionsprüfung gegen das ganze ursprüngliche Rohteil,
Werkzeug, Halter, Spannung und Maschinenmodell bestehen. Fehlt eine sichere
Verbindung, gibt es weiterhin keine Teilbahnfreigabe. Der Materialvergleich spielt
die tatsächlich ausgegebene Bahn ab; fehlende Schnitte bleiben stehen. Ein
Teilprogramm gilt weiterhin nicht als vollständig qualifizierte Fertigbearbeitung.

```text
Programm / Abfahren
3D-Schlichten: 2 von 3 Schnittzügen erreichbar
Unbearbeitet: Schnittzug 2 – A außerhalb des eingelesenen Bereichs
Rohteil / Fertigteil: ausgelassenes Material bleibt farbig sichtbar
```

Duplicate-Check: `git log -S 'Teilbereiche' -- camaddon` enthält keine fertige
Unterteilung; vorhandene Simultanadapter werfen beim ersten Richtungsfehler ab.
Native FreeCAD Surface/Waterline liefern Bahn und Höhen, aber keine maschinenbezogene
Teilbereichsfreigabe. Verwendet werden die vorhandenen Kinematik-, Bereichs- und
Kollisionskerne; keine FreeCAD-Datei wird verändert.

**Akzeptanzkriterium:** Eine Simultanoperation mit mehreren getrennten Schnittzügen
an einer Maschine mit begrenztem Schwenkbereich exportieren und abfahren → erreichbare
Züge bleiben enthalten, unerreichbare Züge sind mit Grund ausdrücklich unbearbeitet,
jede neue Verbindung ist geprüft und ihr fehlender Abtrag bleibt im Materialbild stehen.

**Gebaut und geprüft:** Drei getrennte native Kugelschnittzüge: erster und dritter
bleiben, der mittlere ist ausdrücklich unbearbeitet; tatsächliche NC nachgelesen,
Quelle unverändert, Materialrest 11,2 statt 10 mm im mittleren Zug. Unabhängiges
0,05-mm-Materialraster: kein Eil-/Schnellvorschubabtrag, keine Überlast oder Verletzung
des Fertigteils; BRep-Kollision bestanden. Ein Hindernis nur im neuen Zwischenweg
sperrt das Teilprogramm. Modaler Vorschub aus ausgelassenem Zug bleibt wirksam.
Alle sechs gelesenen Maschinen, bei den zweirundachsigen auch eine wirklich drehende
Verbindung; TCPM darf keine ausgelassenen Schnitte wieder einführen. Der vorhandene
vollständige Optimierer lehnt Teilprogramme ab, statt sie als schnellere Fertigbahn
zu bewerten. Ganze nicht trennbare Züge bleiben konservativ aus; allgemeine Einfahrten
mitten im Material und kontinuierlicher räumlicher Materialstand bleiben offen.

G550-Gegenprobe: Die flache Aufspannung berührt auf der neuen Verbindung Z-Schlitten
und Rundtisch; auch zusätzliche Höhe reicht nicht. Mit der vorhandenen qualifizierten
Winkelaufnahme besteht dieselbe Prüfung. Die Sperre wurde nicht abgeschwächt (B-015).
Die ältere Richtungsprobe lag mit 45°-Drehwerkzeug außerhalb X1; jetzt stammen ihre
Punkte aus wirklichen mittleren Linearstellungen statt außerhalb des Verfahrwegs.

Teilbahnreferenz: acht NC-Bewegungen, SHA
`972d7fdb8bc5bafccdceeb7b1e51048f2078ccbbaed13b93cfc22b9fc00442c4`,
10,717 s Bearbeitung; Rechnung etwa 13,5 s / 44,45 MiB Python, mit Zeit-/Speichergrenzen.
Goldene gemeinsame Folge exakt unverändert: 6181 NC-Bewegungen, 46,470163 s;
212,256 s / 240,438 MiB Python gegenüber 210,395 s / 240,434 MiB Referenz.
Feine Zulassung, Übernahme/Undo/Abbruch und G550-Kaltexport bestanden, keine bestehende
Referenz neu geschrieben. GUI DP-1: Programmgrund, beide tatsächlichen Schnittzüge,
ausgelassener Rest und Zurückspulen. Zunächst 0,05 mm Rest unter der vorhandenen
grünen Vorschaugrenze; die abschließende Gegenprobe mit 1,2 mm Rest macht ihn sichtbar.
Die Materialfarben selbst wurden nicht verändert. Prüfbelege:
`../../ergebnisse/teilbereiche-2026-10-08/`; Manuels Verständlichkeitsprüfung steht aus.

### 16.19 Räumlicher Rest nach Simultanbewegungen (P-2026-10-08-12)

Heute fällt der gemeinsame räumliche Materialstand bei jedem Simultanvorgänger
auf das ursprüngliche Rohteil zurück. Auch tatsächlich ausgegebene und erreichbare
Schnitte fehlen dann als Vorbearbeitung der nächsten Ebene. Künftig werden ihre
wirklichen NC-Achsstellungen in den gemeinsamen Grundjob zurückgerechnet, einschließlich
Zwischenstellungen. Kugel und endliche zylindrische Schneide bleiben räumliche Körper.
Kurze Schwenksegmente verwenden einen nach innen verkleinerten Sweep mit berechneter
Bewegungsschranke; unbekannte Daten, Eilgangabtrag und überschrittene Ressourcenbudgets
dürfen weiterhin keine Freigabe eines vermeintlich leeren Raums erzeugen.
Ausgelassene Züge erzeugen keinen Abtrag. Der Cache berücksichtigt das tatsächliche
ausgegebene Teilprogramm und die wirksame Maschinenkinematik. Das XY-Strahlraster
bleibt eine Näherung; der Replay ersetzt keine genaue BRep-Zulassung der Fertigbahn.

```text
Vorbereitung der nächsten Ebene
Materialstand: tatsächliche vorherige NC-Bahnen
[Schneidenkörper während der Werkzeugschwenkung]
Unbearbeitete Züge: [bleiben im Rohteil]
Unbekannte / unsichere Bewegung: [ursprüngliches Rohteil verwenden]
```

Duplicate-Check: Der bisherige Raumkern hat feste gerichtete Sweeps, aber verwirft
Simultanoperationen. Native CAM-Simulatoren rechnen eigene XYZ-/Werkzeugpfade;
der vorhandene Addon-Kinematikbaum bleibt die Quelle für die Maschinenbewegung.
Keine FreeCAD-Dateien oder persönlichen Werkzeugdaten werden geändert.

**Akzeptanzkriterium:** Nach einer Simultanvorbearbeitung eine weitere 3+2-Ebene
anlegen → der Materialstand übernimmt ausschließlich die wirklich gefahrenen
räumlichen Schnitte samt endlicher Schneide, lässt ausgelassene Bereiche stehen
und täuscht bei unsicherer Bewegung keinen freien Raum vor.


**Gebaut und geprüft:** Räumlicher Replay der wirklich ausgegebenen NC mit den
beiden gelesenen Maschinenzweigen, Werkzeugaufnahme, Einspannung und Jobnullpunkt.
Originaler Eilgang bleibt auch nach G93-Verdichtung erkennbar. Eine berechnete
Bewegungsschranke erodiert Vorschubsweeps und erweitert Eilganghüllen; unsichere
Geometrie, unbekannte Achsstellungen, Abbruch oder Ressourcenlimit veröffentlichen
keinen halben Materialstand. Cache berücksichtigt tatsächliche NC, Herkunft und
Kinematikzustand. Die Grenzen werden nicht aufgeweicht und es gibt keine
G550-Sonderformel.

Native Gegenprobe mit altem Raumkern: keine Übernahme eines Simultanvorgängers.
Jetzt behalten zwei erreichbare Kugelschnittzüge ihren Abtrag, der mittlere
unerreichbare Zug bleibt mit 1,2 mm Rest stehen; geänderte Richtungen ändern den
Cache. Wirklich bewegte endliche D12-Schneide am Hohlraum erhält fernes Dach und
Boden. Unabhängige FK/Randkörperprobe über Zwischenstellungen und native
BRep-Gegenprobe: innere Sweeps enthalten, äußere Hüllen umfassen den Körper.
Dieselbe Bewegungsschranke an allen sechs gelesenen Bauarten, auch fester Spindel
und Drehmaschine. Native Flankenoperation als Vorgänger der nächsten Ebene
integriert. Identische Schneidenfahrt als Eilgang gesperrt; Abbruch/Budget geprüft.

Neue feste Referenz: 91 Sweeps, zusätzliche Bewegungsschranke höchstens
0,033371 mm, Rest 10721,318696 mm³ mit vier statt zwei Strahlintervallen; SHA
`bc94ec4b42a5379f90b1d628ccea6cd0d19764e9eed8b457704df703bbab7709`.
Rechnung zuletzt 44,515 s / 231,632 MiB Python gegenüber 49,941 s / 231,715 MiB Referenz;
Zeit-/Speichergrenzen bestanden. Bestehende feste Materialreferenz unverändert.
GUI auf DP-1, tatsächlicher Fensterrahmen 0/56/1280/996: ursprünglicher Hohlraum
und Material nach bewegter Schneide. Zunächst verdeckte die ungeschnittene Vorderseite
den Abtrag; der abschließende Schnitt durch die Vorschau zeigt Kanal, Dach und Boden.

Die alte Anstellprobe lag mit nur geschätzten 24 mm Werkzeuglänge außerhalb Z1;
auch unverändertes 0.202.0 verwirft sie. Probe mit festgelegter 50-mm-Gesamtlänge
besteht, tatsächliche Maschinenanschläge unverändert. Im ersten Rest-Entwurf löschte
das Anlegen der Ebene durch Nachrechnen die gespeicherte Testbahn; die Gegenprobe
bewahrt jetzt ihre Quelle ausdrücklich. Prüfbelege:
`../../ergebnisse/bewegter-rest-2026-10-08/`. Die Vorschau ist weiterhin ein
XY-Strahlraster; weitere Schneidenformen (seit P-2026-10-11-90: jede Schneide als Kugeln und
Zylinder, `raum_material.koerperteile`), qualifizierte Einfahrten innerhalb eines
Zugs und automatische Aufspannungen bleiben offen.

Goldene gemeinsame Schrupp-/Schlichtfolge unverändert: 46,470163 s Bearbeitung,
5948 Punkte, 6181 NC-Bewegungen, bisheriger NC-SHA identisch; Rechnung
231,462 s / 240,434 MiB Python gegenüber 210,395 s / 240,434 MiB Referenz innerhalb
der festen Zeit-/Speichergrenzen. Feine Zulassung, tatsächlicher Export,
Übernahme/Undo/Abbruch und G550-Kaltexport bestanden. Keine vorhandene Referenz
neu geschrieben. Eigene Profile und Speicherdeckel; persönlicher Werkzeugbestand
seit Manuels Änderung unverändert. Kein Push, Manuels Klickprüfung steht aus.

### 16.20 Die Wand unter dem Rand mit der Kugel (W-038, P-2026-10-25-22)

Manuel, 2026-10-25, zu seiner tiefen Tasche (`testteil5achstief`, die Wände hängen gut 8° über,
unten eine Rundung R ≈ 6 zum Boden): „… und dann muss mit einem kurgelfräser die wand geschlichtet
werden .. wie immer ?“ – nach dem Schruppen von oben und der Flanke an den Kanten.

**Was es ist:** Im 3D-Schlichten der Haken „Unter dem Rand mit gekippter Kugel (5 Achsen
simultan)“ – an einer 5-Achs-Maschine, mit einem Kugelfräser, vorbelegt an (die Operation:
`Richtung` „hinterschnitt“). Er wirkt nur, wenn eine gewählte Fläche unter dem Rand liegt (ein
Strahl senkrecht nach oben trifft das Teil, `hinterschnitt_bahn.ueberdeckt`); sonst schlichtet das
3D-Schlichten wie immer. An einer Maschine mit waagerechter Spindel bleiben diese Flächen im
Grundjob (simultan) wie die der Flanke.

**Die Bahn** (`hinterschnitt_bahn.planen`):
- Höhenlinien von oben nach unten, der Abstand längs der Fläche aus der Grathöhe; die Höhen
  stehen vorher fest (aus einem Raster je Fläche), die Schnitte rechnen die Nebenrechner.
- Die Kugelmitte Radius + Aufmaß vor der Fläche, gegen das ganze Teil geprüft (Netz, knappe Stellen
  genau mit OpenCascade). Höhen, deren Kugelmitten alle schon die Höhe davor fuhr, fallen weg – in
  der Rundung mit dem Radius der Kugel liegt sie in jeder Höhe gleich (an Manuels Tasche 13 → 1).
- **Die Achse je Stelle:** die kleinste Neigung (bis 40°), bei der Schneide über der Kugel, Schaft
  und Halter um ihr Spiel (0,2 / 1,0 mm) vom Teil bleiben – Halter und Schaft aus der
  Werkzeugverwaltung wie bei „Kollision prüfen“. Gesucht an Stützstellen alle 3 mm, erst in
  8°-Schritten, dann in 2°: erst von der Wand weg, dann zur Mitte der Tasche, dann dazwischen –
  in einer Ecke hängen zwei Wände über, dort kippt sie schräg hinein. Dazwischen gemittelt, die
  größte Neigung im Umkreis von 5 mm; dann jede Stelle nachgeprüft. Wo auch 40° nicht reichen,
  fällt die Stelle weg und zählt als „stößt an“.
- **Hinein und hinaus längs der Achse:** über die Mitte der Tasche stieße eine stark gekippte
  Achse drüben an den Rand. Eilgang nur bis über das Teil (Rohteil), dann im Vorschub längs der
  Achse bis 2 mm vor die Wand, eintauchen, an die Wand. Von Zug zu Zug auf der Geraden, wenn Kugel,
  Schaft und Halter dort frei bleiben, sonst hinaus und wieder hinein.
- **Stößt etwas an:** wie weit das Werkzeug heraussteht und wie weit es müsste (Halbierung an
  40 der Stellen); geht gar nichts, sagt es der Assistent rot mit „T… auf … mm ausspannen“.
- **Als Spirale hinab (P-2026-10-25-35).** Manuel, 2026-10-25: „sozusagen abzeilen mit halt einer
  spirale nach unten .. wie beim 4 achs ausen eine spirale entlang laeuft“. Haken „Unter dem Rand
  als Spirale hinab“, vorbelegt an (die Operation: `UnterRandSpirale`; gespeicherte ohne die
  Eigenschaft bleiben bei den Linien). Je Höhe werden die Züge zu einem Umlauf gekettet – an einer
  Ecke, in die die Kugel nicht passt, enden zwei Züge fast an derselben Stelle (die Kugel liegt
  dort an beiden Wänden an), bis 2 mm Lücke, die Gerade frei geprüft. Aufeinanderfolgende Höhen,
  die rundum gehen, werden eine Spirale: einmal rundum in der oberen, je Umdrehung gleichmäßig
  zur nächsten hinab – der Partner jeder Stelle ist ihr nächster Punkt auf der unteren Höhe (im
  Fenster um dieselbe Stelle der Länge, nie zurück), dazwischen Kugelmitte, Achse und Normale
  gemittelt –, zuletzt einmal rundum in der untersten. Sie beginnt mitten auf der längsten Wand.
  Jede Stelle dazwischen wird wie die der Linien geprüft; wo die gemittelte Achse anstößt, wird
  die Neigung dort neu gesucht, geht eine Umdrehung nicht, endet die Spirale davor. An Manuels
  Tasche: eine Spirale über alle 79 Höhen, weggelassen 1101 statt 2045 Stellen, 12,3 statt
  12,1 min; Bild `docs/bilder/vorschlaege/spirale_unter_dem_rand.png`.

**Gemessen an einer Kopie von Manuels Tasche** (alle 16 Flächen, Kugel D12 = T3 aus seiner
Werkzeugliste mit Halter, Grathöhe 0,01, Vorschau-Schritt 1 mm): 79 Höhenlinien, die Achse in der
Wandmitte 14°, in den Ecken bis 20°, 21,7 s mit drei Nebenrechnern (vorher 138 s auf einem Kern);
Gegenprobe gegen das echte Teil: Schaft mindestens 0,37 mm frei, kein Halterzylinder im Teil (187
geprüft). T3 steht 45 mm heraus – unten in der Tasche stößt sein Halter auch bis 40° gekippt an
den Rand; es bräuchte mindestens 64 mm. Die Rundungen allein gehen mit 45 mm gar nicht.

**Empfehlung, wenn das Magazin nicht reicht (P-2026-10-25-24).** Manuel, 2026-10-25: „hey mit dem
aktuellen magazin sehe ich keine changse das komplett zu bearbeiten .. aber wenn du diese aufnahme /
halter nimmst und diesen fräser soweit ausspannst .. dann klapts“ – „das muss mit rein“.
Stößt unter dem Rand etwas an und reicht Ausspannen mit dem Halter des Fräsers nicht
(`reichweite.ausspannen_auf`), sucht `empfehlung.empfehlen` ein Paar aus Fräser und Halter – auch
was nicht im Magazin steht und Halter, die es in der Werkzeugverwaltung noch nicht gibt:
- **Fräser:** der gewählte und die derselben Art und desselben Ø, die länger sind.
- **Halter:** die geraden Halter der Werkzeugverwaltung an der Aufnahme der Maschine, dazu die
  Normreihen für den Schaft, in jeder Länge: Schrumpffutter, Hydrodehn und die zwei kleinsten
  ER-Größen, die ihn fassen.
- **Je Paar die kürzeste Auskragung,** bei der an den Stellen der Prüfung eine gekippte Achse frei
  bleibt. Die Prüfung nimmt bis 200 anstoßende und 60 freie Stellen. Erst rechnet eine grobe Runde
  alle Paare (60 Stellen), dann die besten drei mit allen Stellen, dazu 2 mm Reserve. Jedes Paar
  ist ein Auftrag für die Nebenrechner.
- **Empfohlen wird das kürzeste Paar ab Spindelnase,** am steifsten. Ein Paar, das es schon gibt,
  zählt 5 mm kürzer.

Im Assistenten steht dann: „Mit dem Magazin, wie es ist, geht es hier nicht ganz – so ginge es: T3
im Halter „…“, 30 mm heraus (… ab Spindelnase). Dazu: den Halter gibt es in deiner
Werkzeugverwaltung noch nicht …“, dahinter der Knopf **„So einrichten“**. Er legt den Halter an,
setzt ihn beim Fräser (im Magazin an seinem Platz), trägt die Auskragung ein und rechnet neu. Geht
gar nichts, sagt er das auch.

### 16.21 Wie willst du vorgehen? – die Wände unter dem Rand (W-039, P-2026-10-25-55)

Manuel, 2026-10-25, zu Frage 7 („Flanke grob, Spirale fertig“), dann: „bau einfach beides .. und
lass den user entscheiden wie er es haben will .. fertig .. mach die geschichte mit der vorschau
..“ – „die vorschau muss die werkzeugwege halt nur sehr schnell berechnen grob .. auf +-0.3mm oder
so“; zu Frage 6: „mehr abfragen wie der benutzer das teil bearbeiten wollen würde … aber wirklich
als frage ;) … "weg 1 ist so und so [vorschau button] weg 2 ist so und so [vorschau button]"“.

- **Die Frage:** In Schritt 2 über den Strategien „Die Wände unter dem Rand – wie sollen sie
  fertig werden?“, sobald Flanke und 3D-Schlichten (Kugel, „Unter dem Rand“, „als Spirale“)
  angehakt sind und alle Wände der Flanke unter dem Rand liegen. Je Weg ein Auswahlknopf, ein
  Satz, seine Zeit und „Vorschau“:
  - **Flanke fertig** (vorbelegt, wie bisher): die Flanke ohne Aufmaß, die Kugel nur die
    Freiformflächen unter dem Rand.
  - **Flanke grob, Spirale fertig:** die Flanke mit 0,3 mm Aufmaß (`FLANKE_VOR_SPIRALE`, nur wenn
    keins von Hand eingetragen ist), die Spirale nimmt die Wände der Flanke dazu
    (`_spirale_nach_flanke`); die Flanke zählt dann nicht als fertig, die Spirale schon.
- **Die Zeiten:** der gewählte Weg aus den Blöcken, der andere im Nebenrechner, grob wie die
  Vorschau (`_weg_rechnen`); geht ein Weg nicht, „geht hier nicht“. An Manuels tiefer Tasche
  (G550, T1 54 mm heraus, Kugel im Schrumpffutter): Flanke fertig etwa 11 min, Flanke grob +
  Spirale etwa 32 min (Spirale über alle Wände 79 Höhenlinien, 27 min).
- **Vorschau:** die Wege des Wegs als Linien im 3D (`gui_bahnvorschau`), vor dem Teil gezeichnet
  (sonst verdeckt der Rand sie), je Operation eine Farbe, Eilgang grau; vom Job ans Teil
  (Original · Klon⁻¹); noch ein Klick nimmt sie weg, beim Schließen des Fensters fällt sie weg.
- **Die Folge im Job:** Bei „Flanke grob, Spirale fertig“ kommt die Flanke vor das 3D-Schlichten
  (`_in_anlege_reihe` mit der Form; in `STRATEGIEN` steht das 3D-Schlichten davor – bis
  P-2026-10-25-61 schlichtete die Spirale, bevor die Flanke schruppte).
- **Die Zeiten je Weg** sind die für alles, was angehakt ist (`_zeit_ohne` + die Blöcke der
  Frage): Ein Weg kann den Wettbewerb verschieben – am Gehäuseunterteil nimmt das Räumen ohne
  Vorbohren dem Planfräsen die Oberseite ab, nur Räumen und Nut gezählt hieß es „11 min“, danach
  13 (P-2026-10-25-62).

### 16.22 Wo der Fräser ins Volle eintaucht – erst vorbohren? (W-039, P-2026-10-25-62)

Manuel, 2026-10-25: „hey wie willst du vorgehen sollen wir erst vorborhren (bei egal welchem teil
immer wenn man eintauchen muss ists gut wenn vorgebohrt ist oder?) und dann weiter machen“.

- **Die Frage** über den Strategien, sobald Räumen oder Nut angehakt sind, ins Volle eintauchen und
  ein Bohrer im Magazin passt (ihr Haken „Vorbohren“ geht): „Erst vorbohren“ (vorbelegt, wie der
  Haken) – der Satz nennt Löcher, Ø und Tiefe, beim Adaptiv-Räumen, dass die Helix bleibt und nur
  den Ring um das Loch nimmt; „Schraubend eintauchen“ – Helix, in einer sehr schmalen Nut die
  Rampe, kein Bohrer, kein Werkzeugwechsel.
- **Wählen** setzt „Vorbohren“ bei Räumen und Nut (die Haken bei den Einstellungen sagen
  dasselbe; ändert man sie dort, zeigt die Frage es).
- **Zeiten ohne doppeltes Rechnen:** Vorgebohrt hat das Räumen (die Nut) die Bahn ohne Löcher
  schon gerechnet – `raeumen.Vorbohren.ohne_punkte`, ihre Zeit im Freien `ohne_frei` (im
  Nebenrechner: `bearbeitung_vorschau._frei`). Ist „Schraubend“ gewählt, rechnet der Nebenrechner
  den Weg mit Vorbohren dazu (mit dem Materialstand und dem Bohrer, die der Block zuletzt bekam,
  `zusatz_zuletzt`). Der Weg mit Vorbohren zählt die Bohrzeit mit, Werkzeugwechsel noch nicht.
- **Vorschau:** die Löcher als senkrechte Linien (`_Bohrlinien`), dazu die Bahnen.
- **Zeiten aller Fragen** (seit P-2026-10-25-63): alles Angehakte mit seinem Vorbohren, dazu je
  Werkzeugwechsel der Folge im Job die Wechselzeit der Maschine (`_gesamt`, W-040) – beim Weg
  „vorbohren“ mit den Bohrern vor dem Block.

### 16.23 In welcher Reihenfolge – erst alles schruppen, dann schlichten? (W-039, P-2026-10-25-63)

Manuel, 2026-10-25: „oder sollen wir alles rausschruppen und dann schlichten usw“; abends auf die
Frage, wohin Bohren, Senken und Gewinde gehören: „Zwischen Schruppen/Schlichten“.

- **Die Frage** über den anderen, wenn „Erst alles schruppen“ eine andere Folge ergäbe als die
  vorgeschlagene: „Wie vorgeschlagen“ (vorbelegt – die Folge aus `STRATEGIEN`, „Schlichten
  danach“ gleich hinter dem, was die Wände schruppt) und „Erst alles schruppen, dann schlichten“.
  Je Weg die Folge als Satz („Planfräsen T1 → Vorbohren T5 → Räumen T1 → …, 2
  Werkzeugwechsel“) und die Zeit für alles mit den Wechseln dieser Folge; keine Vorschau – die
  Bahnen sind dieselben.
- **Schruppen zuerst** (`SCHRUPPEN_ZUERST`): Planfräsen, Räumen, Rest räumen, Nut, Kontur,
  3D-Schruppen, Restschruppen; dann Zentrieren, Bohren, Bohrung fräsen, Senken, Reiben, Gewinde,
  Gewindefräsen; dann Schlichten danach, Restmaterial, 3D-Schlichten, Flanke, Restschlichten,
  Bleistift; zuletzt Fase und Entgraten. Innerhalb eines Abschnitts die Folge aus `STRATEGIEN`.
  Dieselbe Folge gilt für den Materialstand der Vorschau (`_in_anlege_reihe`).


### 16.24 Schaft frei: in unteren Lagen weiter anstellen (W-038, P-2026-10-26-12)

Manuel, 2026-10-26, auf Frage 1 (der Schaft der Flanke streift in der unteren Lage die Wand): „kann
man nicht weiter anstellen einfach ? und so vorschliechten oder nach schruppen ??“

- In einer unteren Lage liegt der Schaft über der Schneide (so dick wie sie) auf der Mantellinie,
  die oben die fertige Wand ist – mit Aufmaß 0 berührte er sie, mit 0,3 mm schliff er in der Ecke
  bis 0,01 mm heran (Manuels tiefe Tasche, „Kollision prüfen“).
- `flanke_bahn._weiter_anstellen` (Haken `Flankenwerte.schaft_frei`, an der Operation `SchaftFrei`,
  vorbelegt an, gespeicherte Flanken angehakt): je Stelle einer unteren Lage, die geht, der Schaft
  ab der Schneide bis über die Wand mit Radius + Aufmaß + `SCHAFT_LUFT` (0,1 mm) gegen das Teil.
  Stößt er an, in Schritten `WEITER_SCHRITT` (0,25°) bis `WEITER_MAX` (4°) gekippt
  (`_gekippt`): starr um den Punkt, an dem die Schneide unten an der Wand anliegt, die Stirn nie
  unter dem Fuß; je Schritt drei Richtungen – die Normale, weg vom nächsten Punkt des Teils
  (`_fluchtrichtungen`, in einer Ecke die Nachbarwand), die Mitte –, die erste, bei der der Schaft
  frei ist und der Fräser nirgends schneidet. Längs der Wand geglättet (`WEITER_JE_MM`, 0,5° je
  mm; nur mehr, nachgeprüft). Reicht auch 4° nicht: die Stelle aus (ohne `_grenze`).
- An der Wand bleibt ein Keil, oben in der Lage höchstens Lagenhöhe · sin(weiter);
  `Flankenbahn.weiter_stellen`, `weiter`, `keil`, `streift` (ausgelassen); der Block sagt es.
- Manuels Tasche (Kopie, T1 Ø 12, Schneide 26, zwei Lagen à 22 mm): ohne Aufmaß 1236 Stellen
  weiter (1020 mit 0,25°, 184 mit 0,5°), Keil bis 0,19 mm, 16 ausgelassen – „Kollision prüfen“:
  der Schaft 0,10 mm an der Wand (vorher berührt); mit 0,3 mm Aufmaß 1508 Stellen bis 1,25°, Keil
  bis 0,48 mm – der Schaft 0,41 mm (vorher 0,01). Zeit der Flanke gleich (etwa 5 min). Erst nur
  längs der Normalen: in den Ecken bis 4° und 1,54 mm Keil, 48 Stellen trotzdem zu nah.
- Ob die Kugel den Keil (mit Aufmaß bis 0,78 mm) in einem Gang nimmt: Manuel, 2026-10-30, auf
  Frage 1: „vorschlichten“ – siehe 16.25.

### 16.25 Vorschlichten unter dem Rand, wo die Flanke einen Keil ließ (W-038, P-2026-10-30-01)

- Nur bei „Flanke grob, Spirale fertig“ (Frage „Wände“): Haken `vorschlichten` am 3D-Schlichten
  (KIPPHAKEN, vorbelegt an, sichtbar nur mit diesem Weg). Die Flanke merkt sich je weiter
  angestellter Stelle z oben in ihrer Lage und den Keil dort (`Flankenbahn.keil_stellen`);
  `flanke_bahn.vorschlichten_bis(bahn, aufmass, mehr_als)` gibt die höchste, an der Keil +
  Aufmaß der Flanke mehr als `schlichten3d.VORSCHLICHTEN_AB` (0,4 mm) sind – sonst None.
- Der Assistent rechnet bei diesem Weg die Flanke vor dem 3D-Schlichten (`_vorschau_schritte`,
  auch `_weg_rechnen` für den anderen Weg mit dessen Flanke) und gibt ihm `vorschlichten_bis`
  (`_vorschlichten_zusatz`, auf 0,1 mm gerundet). Die Operation: `Vorschlichten`,
  `VorschlichtenBis`, `VorschlichtenAufmass` (0,1 mm); gespeicherte ohne.
- `schlichten3d.bahn_fuer` mit `vorschlichten_bis`: unter dem Rand erst `hinterschnitt_bahn.planen`
  mit Aufmaß + 0,1 mm, Grathöhe mindestens `VORSCHLICHTEN_GRATHOEHE` (0,03 mm: mit Ø 12 die Linien
  1,2 statt 0,5 mm auseinander) und nur den Höhen bis z (`Werte.bis`), dann die fertige;
  `hintereinander` hängt beide aneinander (Zeit und Länge zusammen), `geplant_merken` merkt beide
  einzeln (Vorschau, Vorabrechnung „genau“ und Operation treffen sich). Geht das Vorschlichten
  nicht (keine Höhe darunter), bleibt die fertige allein.
- Die Schwelle 0,4 mm und das Aufmaß 0,1 mm hat Claude gewählt (Manuel nannte kein X): 0,3 mm
  Aufmaß der Flanke allein schlichtet die Kugel wie bisher in einem Gang.