# Offene Fragen an Manuel

Hier steht jede Frage, die **nur Manuel** beantworten kann – mit dem Grund, warum Claude sie
nicht selbst beantwortet, und dem, was die Antwort ändert. Beantwortet: Eintrag raus, die Antwort
kommt in den Verlauf (`archiv/DEV_PROMPT_HISTORY.md`) oder in die Spezifikation. Nichts davon wird
durch Prüfläufe ersetzt: Was Manuel entscheiden muss, wird hier gefragt, nicht nachgemessen
(Arbeitsregeln, Abschnitt 0; Manuel, 2026-10-10).

Je Frage: **die Frage** – *Warum nur Manuel* – *Was die Antwort ändert* – seit wann.

## 1. Hat deine alte 840D an der 5-Achs-Maschine TRAORI? (seit 2026-11-27)

**Die Frage:** Seit 0.394.0 schreibt „Rohr ungeschwenkt einrichten“ (Rohr im Futter auf dem Rundtisch) das
Programm unter TRAORI – nur so stimmt dein Ablauf (nicht genau mittig spannen, ungeschwenkt antasten, dann
schwenken und drehen). Der Haken ist vorbelegt an. Ist an deiner 840D die 5-Achs-Transformation (TRAORI)
eingerichtet? Du siehst es, wenn irgendein vorhandenes Programm dort TRAORI ruft, oder im Handbetrieb (MDA):
TRAORI eingeben – kommt ein Alarm, fehlt sie.
*Warum nur Manuel:* Das steht nur an der Maschine.
*Was die Antwort ändert:* Fehlt sie, schalte ich den Haken für deine Maschine aus (dann gilt „Nullpunkt
nach dem Schwenken“, und das Rohr muss mittig auf dem Tisch sitzen). Eilt nicht: Ohne TRAORI bricht die
Steuerung beim Satz TRAORI mit einem Alarm ab, bevor etwas fährt.
