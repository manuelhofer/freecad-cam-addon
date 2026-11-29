# Offene Fragen an Manuel

Hier steht jede Frage, die **nur Manuel** beantworten kann – mit dem Grund, warum Claude sie
nicht selbst beantwortet, und dem, was die Antwort ändert. Beantwortet: Eintrag raus, die Antwort
kommt in den Verlauf (`archiv/DEV_PROMPT_HISTORY.md`) oder in die Spezifikation. Nichts davon wird
durch Prüfläufe ersetzt: Was Manuel entscheiden muss, wird hier gefragt, nicht nachgemessen
(Arbeitsregeln, Abschnitt 0; Manuel, 2026-10-10).

Je Frage: **die Frage** – *Warum nur Manuel* – *Was die Antwort ändert* – seit wann.

Die Fragen vom 28.11. hat Manuel am selben Tag beantwortet (Verlauf P-2026-11-28-02, -03, -08 und -16).

## Frage 1 (2026-11-29): Eigener Adaptiv-Kern für das Räumen im Rechenkern?

**Die Frage:** Soll das Räumen (die adaptive Bahn) künftig im eigenen Rechenkern (Rust) gerechnet
werden statt mit FreeCADs Adaptiv-Kern (`libarea`, C++)?

*Warum nur Manuel:* Am 11.11.2026 als „mögliches späteres Vorhaben“ eingeordnet und im Rechenkern-Plan
(docs/rechenkern_plan.md, Abschnitt 7, Punkt 10) ausdrücklich an sein Ja gebunden. Es ist ein großes
Vorhaben (Wochen), und die Bahnen des Räumens würden sich ändern.

*Was die Antwort ändert:* An seinem Testteil 3-Achs bestimmt jetzt FreeCADs Adaptiv-Kern den Takt im
Assistenten „Bearbeitung“ (gemessen: 56 Rechensekunden, die Räumen-Vorschau wartet auf die langsamste
Variante; ganzer Weg 103 s). Unser Kern hat alles andere darum schon übernommen. Ohne eigenen
Adaptiv-Kern bleibt der Assistent dort etwa so schnell, wie er ist; mit ihm wäre das Räumen auf allen
Kernen rechenbar und könnte die Last selbst halten (heute misst das Addon sie nachträglich, weil
FreeCADs Kern sie seit Clipper2 nicht mehr hält – Notiz „Adaptiv-Kern streut“).

Seit 2026-11-29.
