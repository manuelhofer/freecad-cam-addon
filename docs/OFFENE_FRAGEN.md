# Offene Fragen an Manuel

Hier steht jede Frage, die **nur Manuel** beantworten kann – mit dem Grund, warum Claude sie
nicht selbst beantwortet, und dem, was die Antwort ändert. Beantwortet: Eintrag raus, die Antwort
kommt in den Verlauf (`archiv/DEV_PROMPT_HISTORY.md`) oder in die Spezifikation. Nichts davon wird
durch Prüfläufe ersetzt: Was Manuel entscheiden muss, wird hier gefragt, nicht nachgemessen
(Arbeitsregeln, Abschnitt 0; Manuel, 2026-10-10).

Je Frage: **die Frage** – *Warum nur Manuel* – *Was die Antwort ändert* – seit wann.

## Offen seit 2026-12-19

1. **Soll „Kontur“ in der Automatik bleiben, obwohl sie an der Schräge bis 5,9 mm stehen lässt – oder nur antreten, wenn danach noch geschruppt wird?**
   Bilder: von oben [schraege_schruppen_von_oben.png](bilder/schraege_schruppen_von_oben.png), von
   vorn [schraege_schruppen_vergleich.png](bilder/schraege_schruppen_vergleich.png) – der Blick von
   vorn auf den Querschnitt des „testteil schräge“ (das Teil aus `tests/test_schruppen3d.py`),
   Schaftfräser Ø 12, Aufmaß 0,3 mm. Alle Bahnen, Zahlen und weitere Bilder:
   `~/freecad_cam/wip/schraege_schruppen/` (Bilder in `bilder/`).

   | | Zeit | Läufe | Eilgang | Rest über dem Fertigteil | größter Eingriff ae / ap |
   |---|---|---|---|---|---|
   | A Kontur (Automatik seit 0.458.0) | 2,1 min | 2 | 0,1 m | 5,0 cm³, bis 5,9 mm dick | 4,6 / 5,6 mm |
   | B Räumen | 4,7 min | 46 | 2,7 m | 1,7 cm³, bis 1,3 mm | 8,1 / 18,7 mm |
   | C entlang der Schräge, Zeilenabstand 1,0, volle Tiefe | 3,6 min | 17 | 0,1 m | 1,7 cm³, bis 1,2 mm | 1,4 / 17,2 mm |

   Kontur ist hier nur deshalb am schnellsten, weil sie zwei Höhenlagen fährt und den Rest
   stehen lässt. „Entlang“ (C) ist dein Weg – Zeilen längs der Schräge, X und Z zugleich, fast
   ganz im Gleichlauf – und lässt so wenig stehen wie Räumen, mit einem Drittel der Läufe. C ist
   gemessen, aber noch nicht als Schruppen eingebaut (heute nur als Haken im 3D-Schlichten).
   Zustellungen in der Tiefe machen C hier 2,7-mal so lang (10 min), weil jede Zustellung alle
   Zeilen wiederholt.
   *Warum nur Manuel:* Ob ein Schlichtgang 5,9 mm Rest verträgt oder ob das ein Fräserbruch ist,
   ist eine Werkstattfrage; und welche Strategie ohne Vorgabe gewinnt, entscheidest du.
   *Was die Antwort ändert:* „Kontur bleibt“ → nichts. „Nur mit Schruppen danach“ → Kontur
   gewinnt in der Automatik nur, wenn sie nicht mehr stehen lässt als Räumen. In beiden Fällen
   baue ich „entlang“ als Schruppen ein; sag dazu, ob es an durchlaufenden Schrägen dann ohne
   Vorgabe gewinnen soll.
