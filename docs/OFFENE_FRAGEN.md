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

## 2. Hobeln an der CLX: in welche Richtung dreht C1 (Werkzeugantrieb)? (seit 2026-11-27)

**Die Frage:** Seit 0.395.0 kann „Dichtnut hobeln“ an der Drehmaschine. Das Addon rechnet: C1 dreht mit
steigender Zahl nach DIN 66217 (+C rechtsherum um +Z, Z vom Futter zum Werkzeug). Probier es einmal in der
Luft: SPOS[1]=DC(0), dann SPOS[1]=DC(90) – zeigt die Schneide erst nach +X und dann nach +Y?
*Warum nur Manuel:* Das zeigt nur die Maschine; falsch herum stünde die Klinge quer in der Nut.
*Was die Antwort ändert:* Dreht sie andersherum, an der C-Achse des Antriebs den Haken „dreht nach DIN
66217“ ausschalten (oder ich stelle es für deine CLX um) – das Programm dreht dann das Vorzeichen.

## 3. Hobeln an der CLX: Werkzeugantrieb als Achse – stimmt „M1=70“ und heißt die Achse C1? (seit 2026-11-27)

**Die Frage:** Mit dem Haken „Spindel als Rundachse mitführen (ohne Halt je Satz)“ schreibt das Programm
M1=70, dann C1=DC(…) je Satz, am Ende M1=5. Schaltet M1=70 an deiner 840D den Werkzeugantrieb in den
Achsbetrieb, und heißt die Achse dann C1?
*Warum nur Manuel:* Das steht in den Maschinendaten deiner CLX.
*Was die Antwort ändert:* Wenn nein, trage ich die richtigen Befehle für deine Maschine ein. Ohne den Haken
(Vorgabe) fährt es mit SPOS[1]=DC(…) und Halt je Satz – das braucht die Antwort nicht.

## 4. Simtek-Vollradiusplatte: wo sitzt der Plattenkörper? (seit 2026-11-27)

**Die Frage:** Die Platte ist am Rand 2 mm breit (w), ihr Körper 3,5 mm dick (S). Steht der dickere Körper
nach oben (zum Schaft), nach unten oder mittig über? Ein Foto der Platte von der Seite reicht.
*Warum nur Manuel:* Die Maßtabelle sagt es nicht, und geraten könnte der Körper in einem Sackloch in den
Boden fahren.
*Was die Antwort ändert:* Bis dahin fräst die Scheibe nur durchgehende schräge Bohrungen (wie dein
Testteil); bei einer Bohrung mit Boden nimmt der Assistent den Lollipop und sagt warum.
