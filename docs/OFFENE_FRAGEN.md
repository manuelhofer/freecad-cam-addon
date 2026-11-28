# Offene Fragen an Manuel

Hier steht jede Frage, die **nur Manuel** beantworten kann – mit dem Grund, warum Claude sie
nicht selbst beantwortet, und dem, was die Antwort ändert. Beantwortet: Eintrag raus, die Antwort
kommt in den Verlauf (`archiv/DEV_PROMPT_HISTORY.md`) oder in die Spezifikation. Nichts davon wird
durch Prüfläufe ersetzt: Was Manuel entscheiden muss, wird hier gefragt, nicht nachgemessen
(Arbeitsregeln, Abschnitt 0; Manuel, 2026-10-10).

Je Frage: **die Frage** – *Warum nur Manuel* – *Was die Antwort ändert* – seit wann.

Die Fragen vom 28.11. hat Manuel am selben Tag beantwortet (Verlauf P-2026-11-28-02, -03 und -08).

## 1. T-Nut: wie soll der Hals gefräst werden? (seit 2026-11-28)

![Hals einer T-Nut: voll durch, vorher frei wirbeln, oder in Zustellungen](bilder/fragen/tnut_hals.png)

**Die Frage:** An einer Leiste mit T-Nut ist der Hals 12 mm breit und 14 mm tief. Im Magazin steckt ein
Ø 12. Der Assistent fährt den Hals jetzt mit dem 12er **voll und in einem Zug 14 mm tief** aus (eine lange
Rampe hinab, dann zurück). Was soll er vorschlagen?

- **a)** so lassen,
- **b)** erst mit einem kleineren Fräser (Ø 8 oder Ø 10) frei wirbeln, dann mit dem 12er die Wände auf Maß,
- **c)** mit dem 12er, aber in mehreren Zustellungen statt 14 mm auf einmal.

(Den T-Kopf darunter fräst weiter nur ein T-Nutenfräser; den gibt es im Addon noch nicht.)

*Warum nur Manuel:* Ob ein 12er in Stahl 14 mm tief voll durch darf, ist Werkstatt-Erfahrung und hängt an
Maschine und Fräser – die Schnittwerte im Addon sagen nur, was der Hersteller erlaubt.
*Was die Antwort ändert:* was „Alles vorschlagen“ an einer Nut anlegt, die genau so breit ist wie der Fräser.
