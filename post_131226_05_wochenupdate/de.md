# Wochen-Update: CAM-Begleiter und Werkstatt als Beta, Kühlung je Werkzeug, Schrägen mit dem Schaftfräser, Rechnen unter Windows (0.455.0)

*2026-12-13*

Aktuelle Version 0.455.0 („Nach Updates schauen“ bietet sie an).

**Wenn ihr einen Fehler findet oder etwas braucht: bitte als Issue melden** – https://github.com/manuelhofer/freecad-cam-addon/issues („New issue“). Deutsch oder Englisch, beides ist recht. Ein Bild oder die Datei dazu hilft am meisten.

## Neu als Beta: CAM-Begleiter, Werkstatt und ein kleines Fenster zur Bearbeitung
Zu sehen nur mit dem Haken „Beta-Funktionen zeigen“ (Einstellungen → CAM-Addon). Ohne den Haken bleibt alles, wie es war.

- **CAM-Begleiter:** ein Seitenfenster mit vier Schritten – Teil, Fräsen, Prüfen, NC. Je Schritt ein Bild und ein Hauptknopf. Darunter alle Bearbeitungen mit Werkzeug und Zeit; ein Klick zeigt nur diese Bahn im Teil.
- **Werkstatt:** Werkzeuge, Halter, Magazine, Spannmittel, Maschinen und Werkstoffe als Seiten eines Fensters. Die Seite „Prüfung“ nennt, was noch fehlt (Werkzeug ohne Halter, ohne Schnittwerte, ohne gemessene Länge) und springt per Doppelklick dorthin.
- **Doppelklick auf eine Bearbeitung** öffnet ein kleines Fenster nur mit ihren Zahlen; „Im Assistenten bearbeiten …“ führt wie gewohnt weiter.

Ob sich das gut bedient, weiß ich erst, wenn es jemand benutzt – Rückmeldungen sind willkommen.

![](beta_begleiter.png)

![](beta_werkstatt_pruefung.png)

## Kühlung je Werkzeug (Issue 12)
- Jedes Werkzeug im Job hat eine Kühlart: keine, außen, innen, Luft oder Nebel. Vorgabe ist außen – auch ohne angelegtes Magazin. Wer ein Magazin hat, stellt sie dort je Platz ein (Spalte „Kühlung“).
- Wählen lässt sie sich im Fenster „Bestückung“ und im Assistenten neben dem Fräser.
- Welcher Befehl je Kühlart ins Programm kommt, ist in „Programm schreiben“ einstellbar. Das Einrichtblatt nennt die Kühlart.
- Behoben: M8 stand doppelt im Programm (einmal vom Addon, einmal aus der Bahn von FreeCAD). Am Programmende kommt M9 nur noch einmal; ein Messstopp schaltet die Kühlung einmal aus und startet die Spindel nicht.

![](kuehlung_je_werkzeug.png)

## Nach dem Werkzeugwechsel erst X/Y, dann Z – jetzt wirklich (Issue 6)
Die Korrektur aus dem letzten Update griff in echten Jobs nicht, nur in meinen Prüffällen. Jetzt ist sie an allen Beispielen und in jeder Steuerung nachgeprüft. Danke für die Datei, ohne die hätte ich das nicht gefunden.

## Schrägen mit dem Schaftfräser
Ist kein Kugel- oder Radienfräser da, wird eine Schräge mit dem Schaftfräser jetzt in zwei Schritten gemacht: erst in Höhenlagen schruppen, dann Zeile an Zeile schlichten – mit Stufen bis 0,1 mm. Vorher plante das Schlichten nur zwei Zeilen oben am Grat, die Schräge blieb stehen.

- Am Testteil: 3,8 min Schruppen + 38 min Schlichten.
- Mit einem Radienfräser Ø 12 R 3 geht es wie bisher in einem Zug in 10 min. Mit Kugel oder Radienfräser wird es glatter und schneller – der Assistent hat einen Knopf, eine Kugel Ø 12 anzulegen.
- Der Haken „Entlang fahren, in Zustellungen“ bleibt als Wahl.

![](schraege_schaftfraeser.png)

## Rechnen: schneller, und unter Windows nachgebessert
- Der Rechenkern übernimmt jetzt 32 Rechnungen statt 17. Beispiele: Die Simultan-Planung an meinem Freiform-Teil braucht 84 statt 95 s; Teile davon, die bisher 16 s dauerten, rechnet der Kern in 0,13 s. Beim 3D-Schruppen ist ein Arbeitsschritt fünfmal schneller (11 → 2 s).
- **Windows:** An meinem eigenen Windows-Rechner lief FreeCAD nur mit 25 % Auslastung, und alles dauerte lange. Gefunden: Unter Windows wurden die Nebenrechner nur alle 30 ms abgefragt und standen oft still. Jetzt werden sie geweckt, sobald sie fertig sind.
- Neu: Menü CAM-Addon → **„Rechnen prüfen …“** misst kurz und zeigt einen Bericht zum Kopieren. Unter Windows habe ich das selbst noch nicht laufen sehen – **wer Windows benutzt: bitte den Bericht als Issue schicken**, das hilft mir sehr.

## Außerdem
- Hobeln: Die Klinge dreht je Satz höchstens 0,5° – so taucht sie in engen Bögen nicht mehr in die Nutwand.
- In den Magazinen sind die Spalten „Kühlung“ und „Halter“ wieder lesbar.
