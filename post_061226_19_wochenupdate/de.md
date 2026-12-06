# Wochen-Update: wenig Zeit diese Woche – Rechenkern, Hobeln mit Stoßwerkzeug, drei Fehlermeldungen behoben (0.440.1)

*2026-12-06*

Aktuelle Version 0.440.1 („Nach Updates schauen“ bietet sie an). Diese Woche hatte ich wenig Zeit für das Addon, deshalb ist das Update kürzer als sonst. Ich bin weiter dran am Projekt – es geht nur gerade langsamer.

**Wenn ihr einen Fehler findet oder etwas braucht: bitte als Issue melden** – https://github.com/manuelhofer/freecad-cam-addon/issues („New issue“). Deutsch oder Englisch, beides ist recht. Ein Bild oder die Datei dazu hilft am meisten. Wünsche („ich bräuchte …“) gehören genauso dorthin; Fragen gehen auch unter „Discussions“.

## Rechnen geht deutlich schneller: der Rechenkern
Die schweren Rechnungen (Hüllflächen, Abtrag, Kollision, Rest nach dem Schruppen) laufen jetzt in einem eigenen kleinen Programm, das dem Addon für Linux und Windows beiliegt. Zu installieren ist nichts. Fehlt es oder passt es nicht zum Rechner, rechnet das Addon wie bisher – nur langsamer.

- 4-Achs-Planung an einem Körper aus einem STL (Testteil mit vielen Dreiecken): 440 → 57 s.
- Dasselbe Teil 5-achsig: 525 → 268 s. Simultan-Planung: 125 → 75 s.
- Freiwege prüfen: 30 → 13 s. Werkzeugkataloge werden ein Drittel schneller eingelesen.
- In den Einstellungen unter „Rechnen“ steht der Haken „Rechenkern benutzen (schneller)“, vorbelegt an.

![](einstellungen_rechenkern.png)

## Hobeln mit stehender Spindel
- **Dichtnut mit wechselnder Breite:** Die Spuren teilen die Breite an jeder Stelle neu auf. Angefangen wird außen, dann nach innen.
- Vorgeschlagen wird ein Stoßwerkzeug mit 4 mm Breite; breite Nuten fährt es in mehreren Spuren. Fehlt eines, legt ein Knopf es an.
- **Fläche hobeln:** Skizze auf die Fertigfläche zeichnen, Skizze wählen, „Bearbeitung“ – der Block „Fläche hobeln“ steht angehakt da. Vorher wird gefräst, auf der Fläche bleiben 0,2 mm für den Hobel stehen.
- Das Programm ist an einer echten Nut fünfmal kleiner (133 000 → 22 700 Sätze): Auf Geraden mit gleichem Winkel steht nur noch das Ende.
- Heidenhain: Die Spindel wird wahlweise mit M19 oder M20 orientiert (Haken in „Programm schreiben“).
- Noch offen: Die Bewegung ruckelt an Maschinen, die die Spindel nur im Halt orientieren. Daran arbeite ich an meiner eigenen Maschine.

![](flaeche_hobeln_wege.png)

## Behoben nach euren Meldungen
- **Nach dem Werkzeugwechsel erst X/Y, dann Z** – jetzt auch an Maschinen ohne eingetragenen Werkzeugwechselpunkt (Issue 6). Vorher konnte Z zuerst hinabfahren.
- Im Nullpunkt-Versatz lässt sich ein Minus eingeben (Issue 9).
- Der Rohteil-Quader ist im Assistenten sichtbar, auch in FreeCAD 1.1.4 (Issue 10).
- Doppelklick auf eine Operation stürzt nicht mehr ab (FreeCAD 26.3 unter Windows).

Danke fürs Melden – genau so finde ich die Fehler, die an meinen eigenen Teilen nicht auftreten.

## Außerdem
- Nut so breit wie der Fräser: Der Assistent fragt „Wie soll die Nut werden?“ – mit dem passenden Fräser in Zustellungen, oder mit einem kleineren vorfräsen, wenn die Nut eine Passung hat. Vor dem Messen läuft ein Leergang auf voller Tiefe.
- Schlichten nach einer Nut: Die Wände werden jetzt nach der Nut geschlichtet, nicht davor.
- Der Vor- und Rückwärtsentgrater gilt überall als Fasenfräser.
