# Wochen-Update: Schrägen schruppen „Entlang“, FreeCADs Adaptiv-Rechnung im Rust-Kern, 1 GB weniger Speicher, lesbar im dunklen Theme (0.463.0)

*2026-12-19*

Aktuelle Version 0.463.0 („Nach Updates schauen“ bietet sie an). Seit dem letzten Update sind es gut 100 Änderungen – hier das Wichtigste.

**Wenn ihr einen Fehler findet oder etwas braucht: bitte als Issue melden** – https://github.com/manuelhofer/freecad-cam-addon/issues („New issue“). Deutsch oder Englisch, beides ist recht. Ein Bild oder die Datei dazu hilft am meisten.

## Schrägen schruppen: neue Strategie „Entlang“

Bisher hat das 3D-Schruppen eine Schräge in waagrechten Lagen abgetragen – entweder als Kontur (schnell, ließ aber bis 5,9 mm stehen) oder als Räumen (gründlich, aber 46 einzelne Läufe mit viel Eilgang dazwischen). Wie ein Zerspaner das von Hand machen würde, ist etwas anderes: gerade Zeilen längs der Schräge, vom freien Rand nach innen, mit der vollen Schneide.

Genau das macht jetzt die Strategie **„Entlang“**:

- gerade Zeilen längs der Schräge, jede mit dem Gefälle (X und Z zugleich),
- vom freien Rohteilrand nach innen, immer im Gleichlauf,
- Zeilenabstand = ae, volle Tiefe in einem Zug, solange ap und Schneidenlänge reichen – sonst in Lagen, von denen keine tiefer greift als ap oder die Schneide.

Am Testteil (Schräge mit Rundung, Schaftfräser Ø 12):

| | Zeit | Läufe | dickste Stelle fürs Schlichten |
|---|---|---|---|
| Kontur | 2,1 min | 2 | bis 5,9 mm |
| Räumen | 4,7 min | 46 | 1,0 mm |
| **Entlang** | **1,6 min** | **4** | **1,3 mm** |

Alles im Gleichlauf, kein Schnitt ins Teil, kein Abtrag im Eilgang.

![](entlang_3d.png)

![](entlang_von_oben.png)

### Die Automatik nimmt „Entlang“ von selbst – mit einer Grenze

An einer durchlaufenden Schräge wählt die Automatik jetzt „Entlang“. Entscheidend ist dabei nicht, wie viel Material insgesamt stehen bleibt, sondern **wie dick es an der dicksten Stelle ist** – das muss der Schlichtfräser auf einmal nehmen. Bleibt es unter 3 mm (senkrecht zur Fläche gemessen, über dem Aufmaß), ist es fürs Schlichten egal; darüber nimmt die Automatik weiter Räumen oder Kontur.

Ich habe nachgemessen, ob das bei großen Teilen kippt: Das Testteil 5- und 20-fach vergrößert, mit demselben Ø 12 – die dickste Stelle bleibt bei 1,0 bis 1,7 mm. Die Treppe zwischen den Zeilen hängt am Zeilenabstand, nicht an der Teilgröße. Dick wird es nur mit großem Zeilenabstand (Ø 50, ae 6,25: 4,7 mm) – dann greift die Grenze.

Wer „Entlang“ selbst wählt und über 3 mm kommt, wird nicht gehindert, bekommt aber einen Hinweis mit der Dicke in mm und dem Weg dazu (kleinerer Zeilenabstand oder Räumen).

Auch wenn vorher schon etwas weggefräst wurde, rechnet „Entlang“ mit dem echten Materialstand: Zeilen ohne Material fallen weg. Ist zum Beispiel eine Flanke schon fertig, sind es 0,9 statt 1,3 min.

![](restdicke.png)

*Oben „Entlang“, unten Räumen: wie dick es nach dem Schruppen noch steht, von oben, Farbe = mm senkrecht zur Fläche.*

### Wo „Entlang“ nicht geht, sagt es das

Nicht jede Form passt: An einer Kuppel gibt es keine durchlaufende Richtung, an einer V-Nut oder Schräge vor einer Wand begännen die Zeilen mitten im Rohteil, und in einer Kehle zwischen zwei Firsten müsste der Fräser die erste Zeile mit vollem Durchmesser fahren. In all diesen Fällen lehnt „Entlang“ ab – mit einem Satz, der sagt, warum, und was stattdessen geht. Die Automatik nimmt dort von selbst Räumen oder Kontur.

Die Kehle war ein eigener Fund dieser Woche: Bei großem Zeilenabstand griff die Sperre zuerst nicht. Das ist behoben und mit Prüffällen abgesichert.

![](ablehnung_kehle_en.png)

### Im Assistenten wählbar

Im Assistenten „Bearbeitung“, Schritt Schruppen, hat das 3D-Schruppen eine Zeile **„Strategie“**: Automatisch (Vorgabe), Entlang, Räumen, Kontur – je mit einem Satz, was sie tut, und der Zeit. Darunter steht, was die Automatik gerade gewählt hat („Automatisch: Entlang – 1,4 min“).

![](strategie_assistent.png)

## Rechenkern in Rust: jetzt auch FreeCADs Adaptiv-Rechnung

Der Rechenkern des Addons (ein kleines Programm in Rust, das beiliegt – nichts zu installieren) kennt jetzt **35 Rechnungen** statt 32:

- **FreeCADs Adaptiv-Rechnung** (das adaptive Räumen) ist nach Rust übertragen und rechnet im Kern. Die Ergebnisse stimmen bis auf Gleichstände mit dem Original überein; wo nicht, habe ich Sicherheit und Abtrag nachgemessen. Wer das alte Verhalten will: Haken „Rechenkern benutzen (schneller)“ in den Einstellungen aus.
- Zwei neue Rechnungen fürs Räumen und fürs Nachrechnen des Abtrags: Die Prüfung einer Räumbahn braucht 12 statt 23 s.
- Außerdem über den Kern: 3D-Kontur-Schruppen, die Bleistift-Bahn (36-mal schneller, gleiche Bahn), das Hinterschnitt-Schlichten (37 % schneller), 3D-Entgraten (etwa 3-mal schneller), die Fahrzeit großer Bahnen (2-mal schneller).
- Die Kollisionsprüfung ist 16–19 % schneller. Sie selbst bleibt bewusst in Python: Ich habe gemessen, dass der Kern dort fast nichts brächte und andere Rundungen eine Kollisionsmeldung kippen könnten. Die Befunde sind vorher und nachher bitgleich.

## Weniger Speicher

- Die Werkzeugkataloge der Hersteller brauchen rund **1 GB weniger** (geladen 1258 → 504 MB). Nach dem Schließen der Werkzeugverwaltung gibt das Addon ihren Speicher im Leerlauf zurück, ohne dass das Fenster stockt.
- Die Nebenrechner lassen bei knappem Speicher los, was sie gerade nicht brauchen. An einem großen STL-Teil braucht ein Nebenrechner in der Spitze 0,9 statt 1,9 GB.
- Beim ersten Start nach dem Update baut das Addon die Kataloge einmal neu auf (etwa 11 s).

## Lesbar, auch im dunklen Theme

- Graue Nebentexte, Rot, Grün, Gelb und Verweise haben jetzt in hell und dunkel genug Kontrast – im dunklen Theme mit einem eigenen Wert je Farbe, damit Rot rot bleibt und nicht fast weiß wird.
- Verweise („wo?“, „warum?“, „T1 öffnen …“) sind überall klar blau und unterstrichen.
- Lange Haken und Meldungen brechen um statt abgeschnitten zu werden. Lange Erklärmeldungen zeigen einen kurzen Satz und „warum?“ zum Aufklappen.
- „Maschine bearbeiten“: Die Felder Home/Wechsel zeigen ihren Platzhalter ganz.
- Neu als Beta (Haken „Beta-Funktionen zeigen“): Fenster mit ruhigen Karten statt Rahmen und einem blauen Hauptknopf. Ohne den Haken bleibt alles, wie es war.

![](dunkles_theme.png)

## Neue FreeCAD-Versionen

- Alles ist in FreeCAD 26.3 (RC2) und im Wochen-Build vom 16.12. geprüft.
- Behoben: Im Wochen-Build vom 16.12. wurde eine offene Nut doppelt so lang und ein Langloch gespiegelt (FreeCAD liefert die Ecken umgekehrter Kanten jetzt in anderer Reihenfolge). Und „Set Origin“ ließ Teil und Rohteil weiterwandern.

## Außerdem

- Abfahren: Beim Werkzeugwechsel steht die Maschine, danach geht es im Eilgang weiter.
- STL-Netze: Eigene Flächenfarben sind nach dem Öffnen der Datei wieder da.
- Magazin: Ein leerer Platz heißt „nicht beladen“.
- Rückfragen mit OK/Abbrechen in der Sprache des Addons.
- Ebene schwenken: Fehlt die Maschine am Job, führt ein Knopf direkt zur Auswahl.

**Wer Windows benutzt:** Menü CAM-Addon → „Rechnen prüfen …“ und den Bericht als Issue schicken – aus Windows habe ich bisher kaum Rückmeldungen.
