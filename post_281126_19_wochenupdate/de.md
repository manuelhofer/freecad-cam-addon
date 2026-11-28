# Wochen-Update: Schrägen entlang fahren, jede Bahn mit dem Blick des Fräsers, Kehlnut, Querbohrungen am Drehteil entgraten (0.412.0)

*2026-11-28*

Aktuelle Version 0.412.0 („Nach Updates schauen“ bietet sie an). Eine volle Woche: viel an den Bahnen selbst, ein Sicherheitsfehler im Programm behoben, und eine Aufgabe aus dem Forum möglich gemacht.

## Schrägen entlang fahren statt in Höhenstufen
Eine Leiste mit schrägem First, Fasen und Rundungen längs: Bisher schlug das Addon 3D-Schruppen in waagerechten Lagen vor – Runden ums Teil, 46-mal abgehoben. So fräst das niemand. Jetzt erkennt es, wenn alles Gewählte gerade in einer Richtung durchläuft, und fährt **gerade Bahnen entlang der Schräge** (X und Z zugleich), als U im Gleichlauf um die Enden, erst grob in Zustellungen parallel zur Fläche, dann fein. Mit einem Radienfräser im Magazin (Torus Ø 12 R 3) nimmt es den.

- „Alles vorschlagen“ legt dafür eine Operation an statt Schruppen plus Schlichten. Der Haken „Entlang fahren, in Zustellungen“ ist vorbelegt an; abgehakt gibt es den alten Weg.
- An offenen Schrägen fragt der Schritt „Schruppen“ jetzt: schön (abzeilen), schnell (Fasenfräser, wenn der Winkel passt) oder gekippt spannen – je mit Bild und Zeit.

![](schraege_vorher_nachher.png)

![](schraege_entlang.png)

## Jede Bahn mit dem Blick des Fräsers
Bisher wurden Bahnen an Zahlen geprüft: bleibt Rest, stößt etwas an, wie lange dauert es. Das reicht nicht – eine Bahn kann all das bestehen und trotzdem unnötig abheben, hin und her fahren oder durch die Luft fräsen. Neu ist eine feste **Durchsicht**: je Operation ein Bild von oben, vorn und der Seite und Kennzahlen (unnötiges Abheben, Luft im Vorschub, schnell im Material, Hin-und-her, Gegenlauf, senkrecht ins Volle). Sie lief über 46 Jobs; was sie fand, ist behoben:

- **Sicherheit:** Beim Räumen konnte der letzte Ring mit dem Freivorschub durch Material fahren (68 mm durch 1,5 mm Rest bei 20 mm Tiefe) – nur wenn die Freiwege auf mehreren Kernen gerechnet wurden. Behoben.
- **Bohrung fräsen** kannte nicht, was vorher schon geräumt war: Senkung und Bohrung darunter fuhren doppelt durch die Luft, zwischen den Lagen hob der Fräser ab. An einer Klemmplatte: Luft im Vorschub 672 → 26 mm, 7 → 0-mal unnötig abgehoben, 3,0 → 2,2 min.
- Statt über das Teil abzuheben, fährt der Fräser außen um das Rohteil herum, wo das frei ist; Eintauchen neben dem Rohteil läuft schnell und endet 2 mm über dem Material.
- Planfräsen nimmt den Messerkopf, wenn einer da ist (vorher plante ein Ø 12 in 110 Zeilen).

![](bohrung_vorher.png)

![](bohrung_nachher.png)

Jede dieser Änderungen hat ein zweiter, unabhängiger Agent mit eigener Rechnung nachgeprüft. Er fand dabei drei Fehler, die der Umbau selbst eingeführt hatte (ein Eilgang in einen Zapfen, ein Eintauchen ohne Abstand) – behoben, bevor sie herausgingen.

## Kehlnut (runde Rinne)
Eine Rinne mit rundem Grund: Der Assistent fragt „Wie soll die Rinne werden?“ – von oben abzeilen mit einer Kugel, die kleiner ist als die Rinne (Lage für Lage längs, dann fein), mit einer Kugel genau im Rinnenradius einmal durchfahren (ein Schaftfräser fräst vor; ohne Vorfräsen nur, wenn der Fräser Vollnut darf), oder das Teil auf die Seite legen. Fehlt das Werkzeug, legt ein Knopf es an.

![](kehlnut_frage.png)

## Querbohrungen an einem Drehteil entgraten (C und Y)
Im deutschen FreeCAD-Forum fragte jemand, wie man an einem Drehteil radiale Bohrungen mit dem Kugelfräser außen und innen entgratet – die Antwort war, mit FreeCAD gehe das nicht einfach. Jetzt geht es unter „Rundum entgraten“: Die C-Achse steht je Bohrung, X, Y und Z fahren den Rand rundum (eine Sattelkurve).

- Außen: Kugel, Fasenfräser (Breite einstellbar), Radienfräser (sein Profilradius), oder ein Radius, den die Kugel in mehreren Runden abzeilt.
- Innen, durch die Bohrung hindurch von unten: Kugel am Hals (Lollipop) oder ein Fräser, der rückwärts schneidet.
- Neue Werkzeugart **Vor- und Rückwärtsentgrater** (Doppelkegel): außen und innen mit einem Werkzeug in einer Operation.
- Ist die Fase im Modell schon gezeichnet, wird so breit gefast wie dort.

Am Teil aus dem Forum (Rohr Ø 40 / Ø 26, sechs Bohrungen Ø 6, Fase 0,1) fährt ein Entgrater Ø 5 alle zwölf Ränder. Noch an keiner Maschine gelaufen.

![](querbohrung_bahn.png)

![](entgrater.png)

## Programm: nach dem Werkzeugwechsel erst X/Y, dann Z
Ein Nutzer hat gemeldet (danke!), dass nach dem Werkzeugwechsel zuerst Z bis knapp über das Teil hinunterfuhr und dann erst X/Y – quer über Spannmittel und Messeinrichtung. Das war ein echter Sicherheitsfehler und ist für alle Steuerungen behoben (wenn die Maschine einen Wechselpunkt mit Z in Maschinenkoordinaten hat; ohne ihn weiß das Programm nicht, wo Z steht). Wichtig zu wissen: Bisher ist kein Programm an einer echten Maschine bestätigt – alles ist am Rechner nachgefahren. Eine gründliche Prüfung jeder Steuerung gegen ihr Handbuch läuft.

## Außerdem
- Bohrungen wie in der Werkstatt: Wofür ein Bohrer im Magazin steht, wird gebohrt; der Rest wird gefräst, je Bohrungsgröße mit eigenem Fräser (ein Flansch: 16:24 → 6:10 min). Haken „Passung – vorbohren, dann fräsen“, an der Außenwand „Passung – erst vorfräsen“.
- Rundgewinde fräsen an der Drehmaschine (Steigung 5: Rundung in Stufen, Kanten mit Radienfräser oder Kugel).
- Dichtnut hobeln an der Drehmaschine (Hauptspindel und Werkzeugantrieb als C-Achsen).
- Schräge Bohrung an der 3-Achs-Fräse: vorbohren, vorarbeiten, fertig mit einem Werkzeug, das unter den Rand reicht.
- Rohr im Futter auf dem Rundtisch ungeschwenkt einrichten unter TRAORI / M128 / FUNCTION TCPM.
- Fasenfräser mit freiem Winkel, Plateau und Eckenradius der Platte (verstellbare Fasenfräser).
- Schritt 1: Das gewählte Spannmittel steht sofort um das Teil im Bild. In jeder Fräser-Liste: „Anderer Fräser …“.
- 35 Korrekturen aus dem Durchspielen von rund 40 Alltagsteilen (Umspannen, Ringnut, Gravur, Starterkiste je Werkstoff …).
- Der 4-Achs-Assistent steht an großen Teilen nicht mehr (43,5 → 0,4 s beim Öffnen).
