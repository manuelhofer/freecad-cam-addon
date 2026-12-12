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

## Frage (2026-12-12): Darf der Prüfstand sein feines Netz vom Rechenkern bekommen?

Gemessen am Freiformbeispiel (Wanduhr im echten Betrieb, mit Nebenrechnern, 0.453.0, 76 s): Der
größte Einzelposten ist das Vernetzen für den Prüfstand (`simultan_abtrag.Pruefstand`) – 29 s.
OpenCascade vernetzt erst auf 0,001 mm (9 s, 315 000 Dreiecke; fällt durch, weil eine dünne
Randzelle eine fast senkrechte Normale bekommt), dann auf 0,0005 mm (20 s, 584 000 Dreiecke). Das
fällt einmal je Teil und Sitzung an, danach ist das Netz gemerkt.

**Die Frage:** Soll der Rechenkern dieses feine Netz selbst erzeugen (grobes Netz von OpenCascade
in 0,04 s, dann auf den genauen Flächen verfeinern – geschätzt unter 1 s), oder bleibt der
Prüfstand bewusst bei OpenCascades eigenem Netz?

*Warum nur Manuel:* Der Prüfstand ist die unabhängige Gegenprobe zur Bahn. Mit einem Netz aus dem
Kern hinge die Gegenprobe am selben Kern, der auch die Normalen der Bahn liefert – das ist eine
Frage des Vorgehens (wie unabhängig soll geprüft werden), keine Rechenfrage. Außerdem ändern sich
dann die Zahl der Flächenzellen und damit die Vergleichswerte der Referenzprüfungen.

*Was die Antwort ändert:* Ja → neue Kern-Rechnung „Netz verfeinern“, erste Planung eines Teils
rund 29 s schneller. Nein → ich nehme stattdessen den Kugelschnitt (16 s bei jeder Planung, neue
Rechnung: kleinster Abstand Strecke–Teil); den baue ich so oder so als Nächstes.

