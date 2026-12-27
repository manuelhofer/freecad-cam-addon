# Wochen-Update: Halter im stehenden Rohteil, „Teil geändert – neu rechnen“, viele Bahnfehler behoben, alte Siemens 840D (0.477.1)

*2026-12-27*

Aktuelle Version 0.477.1 („Nach Updates schauen“ bietet sie an). Rund 150 Änderungen seit dem letzten Update. Diese Woche ging es vor allem darum, die Bahnen und das fertige Programm noch einmal kritisch nachzumessen – dabei sind einige Fehler aufgefallen, die ins Teil geschnitten hätten.

**Bitte nach dem Update:** Bearbeitungen aus älteren Versionen einmal neu rechnen lassen, bevor ihr damit ein Programm schreibt. Das gilt vor allem für Kontur, Restmaterial, Fase, Entgraten, Bleistift, 3D-Schlichten und alles rundum an der 4. Achse. Gespeicherte Bahnen bleiben sonst, wie sie waren.

**Wenn ihr einen Fehler findet oder etwas braucht: bitte als Issue melden** – https://github.com/manuelhofer/freecad-cam-addon/issues („New issue“). Deutsch oder Englisch, beides ist recht. Ein Bild oder die Datei dazu hilft am meisten.

## „Auf der Maschine prüfen“ sieht jetzt auch das Rohteil, das noch steht

Bisher zählten bei der Kollisionsprüfung das fertige Teil, die Spannmittel und die Maschine. Eine tiefe Nut mit zu kurz gespanntem Fräser galt damit als frei, obwohl der Halter oben ins Rohteil gefahren wäre.

Jetzt wird der Abtrag mitgerechnet, und Halter, Schaft und Hals werden gegen das geprüft, was in diesem Moment noch steht – im Vorschub und im Eilgang, auch an der Stange, mit schrägen Werkzeugen und mit Winkelköpfen. Die Meldung nennt die Stelle, die Tiefe und wie weit das Werkzeug mindestens heraus muss. Ein Klick spannt es so weit aus.

![](halter_im_rohteil.png)

![](pruefen_meldung.png)

Außerdem neu in der Prüfung:

- Eilgänge mit schrägem Werkzeug (3+2) durch stehendes Rohteil werden gemeldet.
- Ein gelber Hinweis, wenn ein Bohrer in volles Material des fertigen Teils bohrt.
- Das Urteil sagt dazu, was **nicht** geprüft wurde, statt einfach grün zu sein.
- An Freiformteilen wird sie fertig: Am Testteil waren vorher nach 100 s erst 4 % der Bahn geprüft, jetzt ist die ganze Bahn in 23 s durch.

## Teil geändert? Das Addon merkt es

Wer nach dem Anlegen am Teil etwas ändert – eine Tasche tiefer, die Platte dicker –, hatte bisher Bahnen vom alten Stand, ohne dass es irgendwo stand. Jetzt merkt sich jede Bearbeitung, aus welchem Teil und Rohteil sie gerechnet ist. „Programm schreiben“ zeigt eine rote Zeile mit den Namen und dem Knopf **„Neu rechnen“**. Er führt Flächen, Tiefen und Bohrungen nach. Was sich nicht eindeutig wiederfinden lässt, wird gemeldet und nicht geraten.

![](teil_geaendert.png)

## Bahnen: was behoben ist

- **3D-Schlichten** schnitt an steilen Wänden zwischen zwei Bahnpunkten ins Teil, an einem STL-Teil bis 0,23 mm. Jetzt wird jeder Satz auf ganzer Länge geprüft.
- **Umfang schlichten mit Y** (4. Achse) schnitt mit den Vorgaben bis 0,72 mm ins Teil. Behoben.
- **Kontur** taucht nicht mehr senkrecht ins Volle, auch nicht in kleinen runden oder quadratischen Taschen. Neben Inseln lässt sie keine Wand mehr aus. Ist der Fräser zu breit für die Tasche, sagt sie es.
- **Restmaterial** taucht nicht mehr dort ein, wo der große Fräser nie hinkam, und sagt, wo etwas stehen bleibt.
- **Fase und Entgraten innen:** Die Fase war um den Durchmesser der Fräserspitze zu breit, und in schmalen Nuten konnte der Fräser in die Oberseite fahren. Behoben.
- **Rundungen mit genau dem Radius der Kugel** (R 3 mit Kugel Ø 6) hießen „nichts zu fräsen“ und blieben stehen. Jetzt werden sie in einem Zug fertig.
- **Gewindeformer** haben ein eigenes Kernloch (M10: Ø 9,3 statt 8,5). Vorher wurden sie wie Gewindebohrer behandelt.

## Bahnen: was schneller geworden ist

- **3D-Schlichten mit der Kugel:** neuer Haken „Doppelte Wege auslassen“ (für neue Bearbeitungen an). An steilen Wänden liegen die Ringe oft nur Hundertstel nebeneinander; was andere Ringe ohnehin fertig machen, fällt weg. Am STL-Teil 61,6 → 55,5 min, höchstens 0,007 mm mehr Rest.
- **Rundum schruppen ohne Y:** Schlitz für Schlitz fertig, statt in jeder Zeile abzuheben und zu drehen. An einem Ring mit drei Schlitzen 46 → 22 min, Rückzüge 452 → 120.
- **Umfang schruppen über gewählten Flächen:** keine Lagen mehr durch die Luft. An einer Abflachung 13,1 → 7,8 min.

Alle Zeiten sind gerechnet, nicht an der Maschine gestoppt.

## Programme

- Neue Steuerung **„Siemens 840D (alt)“** für Maschinen ohne SINUMERIK Operate: ohne die Befehle, die eine alte 840D nicht kennt (`CTOL`, `WORKPIECE`, `CYCLE800` mit 16 Werten). „Siemens 840D“ bleibt, wie es war.
- Geschwenkte Ebenen ohne Schwenkzyklus (LinuxCNC, Mach, Haas, Mazak …): Programmkopf und Einrichtblatt nennen jetzt, wo der Nullpunkt zu den Drehachsen liegen muss. 1 mm daneben gespannt heißt bei 90° schon 1,4 mm Fehler.
- Die Rundachse dreht zwischen zwei Rundum-Bearbeitungen nicht mehr zurück.
- Heidenhain: Nach Werkzeugwechsel und Schwenken stehen X, Y und Z wieder da; jeder Bohrzyklus gehört zu seinem Werkzeug.
- Der Vorschub im Job ist höchstens so hoch, wie es die eingetragene Maschine schafft – und das steht dabei.

An einer echten Maschine habe ich die neuen Programme noch nicht gefahren. Bitte das erste Teil im Einzelsatz.

## 4 Achsen einfacher

- Liegt nur ein Teil mit eindeutiger Drehachse im Dokument, liegt es von selbst in der Stange.
- Zeit je Bearbeitung und Summe; nach dem Anlegen kommt dasselbe Fenster „Angelegt“ wie sonst, mit „Auf der Maschine prüfen“, „Programm schreiben“ und „Einrichtblatt“.
- Kein zweiter Job mehr aus Versehen, und die Texte sind kürzer.

## Rechnen und Speicher

- Der Rechenkern kennt jetzt 42 Rechnungen statt 35. Rundum schlichten: zwölf Bahnen in 17 statt 51 s. 3D-Schlichten entlang der Fläche: 3,3 statt 12,6 s. Räumen an einer großen Platte: 27 statt 52 s.
- „Alles aus dieser Aufspannung“ an einem STL-Teil: Das Fenster steht noch 5 statt 26 s, bei einem gedrehten Teil in einer Achtkant-Stange 10 statt 163 s.
- Geschlossene Fenster geben ihren Speicher wieder her (vorher blieben mit einem großen STL rund 160 MB je Öffnen liegen), und kurz nach jeder Rechnung geht der freie Speicher ans System zurück.

## Noch offen

- „Rundum schruppen“ neben einem hohen Bund: Die Planung rechnet noch nicht damit, dass dort Rohteil steht. Die Prüfung meldet es jetzt, die Bahn wird aber weiter so angelegt. Dort also immer „Auf der Maschine prüfen“ benutzen.
- Die Übergänge zwischen zwei Bearbeitungen prüft das Addon noch nicht.
- Geprüft habe ich die Änderungen im FreeCAD-Wochen-Build unter Linux, nicht alle auch in der stabilen Version 26.3. Unter Windows habe ich diese Version nicht laufen sehen – **wer Windows benutzt:** Menü CAM-Addon → „Rechnen prüfen …“ und den Bericht als Issue schicken.
