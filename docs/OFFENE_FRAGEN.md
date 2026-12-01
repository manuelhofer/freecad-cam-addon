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

## Frage 1 (2026-12-01): Eine Erhöhung (Dichtfläche) hobeln – auf welchem Weg?

Manuel, 2026-12-01: „ich möchte einen Bereich, der hoch steht, sozusagen runterhobeln … ich fräse
außenrum eine Vertiefung und habe dann eine Erhöhung. Und diese Erhöhung möchte ich auf das Maß von
der Vertiefung hobeln.“

![Zwei Wege](bilder/flaeche_hobeln_wege.png)

**Die Frage:** Wie soll die Klinge über die Erhöhung fahren?

- **A – Umläufe längs der Kontur** (wie die Dichtnut): außen anfangen, Spur für Spur nach innen,
  jede ganz hinab, immer dieselbe Richtung, Eintauchen auf der längsten Geraden; in der Mitte ein
  schmaler letzter Umlauf mit dem kleinsten Radius, den die Klinge fährt. Die Riefen laufen rundum.
  Im Beispiel 10 Spuren, 3,8 min.
- **B – Gerade Züge** wie eine Hobelmaschine: immer in dieselbe Richtung, zurück in der Luft,
  seitlich versetzt. An den Schmalseiten laufen die Riefen quer über die Dichtung. Im Beispiel
  18 Züge, 5,1 min.

So verstehe ich es (bitte berichtigen, wenn nicht): Im Teil ist die Erhöhung schon auf Endmaß
gezeichnet; die Vertiefung rundum ist der Auslauf für die Klinge. Gehobelt wird die Oberseite der
Erhöhung auf ihr Maß im Teil – das Fräsen davor lässt dort den Rest stehen.

Mein Vorschlag: A als Vorgabe (für eine Dichtfläche dicht, und schneller), B im Assistenten wählbar
– je Weg ein Satz und die Vorschau. Davor fräst es die Erhöhung wie bei der Dichtnut bis auf den
Rest (0,2 mm) herunter.

*Warum nur Manuel:* Eine neue Strategie – welcher Weg an seiner Maschine und für seine Dichtungen
richtig ist, weiß nur er (Notiz „Strategiewahl erst besprechen“).

*Was die Antwort ändert:* Welche Bahn „Fläche hobeln“ fährt und ob es eine Wahl gibt. Die Erkennung
der Erhöhung (Fläche höher als der Grund um sie herum) baue ich schon, sie hängt nicht daran.

Seit 2026-12-01.

## Frage 2 (2026-12-01): Den Programmcode auf Englisch umstellen?

Manuel, 2026-12-01: „was du im Programm machst, sollte ja Englisch sein, also programmiertechnisch,
damit man das auch für alle anderen lesen kann.“

**Die Frage:** Nur neuer Code auf Englisch – oder auch der bestehende Python-Code des Addons?

- **a – Neues auf Englisch:** Der Rechenkern (kernel/) ist es schon. Neue Python-Module schreibe ich
  ab jetzt mit englischen Namen und Kommentaren; das Bestehende bleibt, bis es ohnehin umgebaut wird.
- **b – Alles umstellen:** Etwa 210 Python-Dateien mit deutschen Namen und Kommentaren übersetzen.
  Mehrere Wochen, und Modul- und Klassennamen stehen in jeder gespeicherten FreeCAD-Datei – dafür
  braucht es Umleitungen, sonst öffnen sich alte Jobs nicht mehr.

Mein Vorschlag: a. Die Oberfläche bleibt zweisprachig wie bisher (Deutsch und Englisch).

*Warum nur Manuel:* Es betrifft das ganze Projekt und wie viel Zeit hineingeht.

*Was die Antwort ändert:* In welcher Sprache ich neuen Code schreibe, und ob ein großer Umbau ansteht.

Seit 2026-12-01.
