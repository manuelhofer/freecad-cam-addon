# Offene Fragen an Manuel

Hier steht jede Frage, die **nur Manuel** beantworten kann – mit dem Grund, warum Claude sie
nicht selbst beantwortet, und dem, was die Antwort ändert. Beantwortet: Eintrag raus, die Antwort
kommt in den Verlauf (`archiv/DEV_PROMPT_HISTORY.md`) oder in die Spezifikation. Nichts davon wird
durch Prüfläufe ersetzt: Was Manuel entscheiden muss, wird hier gefragt, nicht nachgemessen
(Arbeitsregeln, Abschnitt 0; Manuel, 2026-10-10).

Je Frage: **die Frage** – *Warum nur Manuel* – *Was die Antwort ändert* – seit wann.
## Offen seit 2026-12-19

1. **Soll die Automatik „Entlang“ auch nehmen, wenn an der Schräge vorher schon etwas weggefräst wurde – obwohl es dann mehr stehen lässt als Räumen?**
   Bild der Bahn: [schraege_entlang_eingebaut.png](bilder/schraege_entlang_eingebaut.png) („testteil
   schräge“ aus `tests/test_schruppen3d.py`, Schaftfräser Ø 12). Messung:
   `~/freecad_cam/wip/schraege_schruppen/klaer2/`.
   Am unberührten Rohteil ist „Entlang“ seit 0.461.0 der Standard (deine Entscheidung). Ist davor
   schon uneben etwas weggenommen (z. B. die vordere Hälfte oder eine Flanke schon geschruppt),
   nimmt die Automatik heute Räumen. Gemessen in drei solchen Fällen:

   | | Zeit | Rest über dem Fertigteil |
   |---|---|---|
   | Entlang | 1,3–1,7 min | 2,31–2,35 cm³ |
   | Räumen (heute in der Automatik) | 3,6–4,4 min | 1,71–1,94 cm³ |

   Entlang ist also gut doppelt so schnell und lässt rund 20–35 % mehr für das Schlichten stehen –
   dasselbe Verhältnis wie am unberührten Rohteil (dort 28 % mehr). Wählen kann man „Entlang“ in
   beiden Fällen schon.
   *Warum nur Manuel:* Ob das Mehr an Rest dem Schlichtfräser schadet oder egal ist, ist eine
   Werkstattfrage; und was ohne Vorgabe gewinnt, entscheidest du.
   *Was die Antwort ändert:* „Ja“ → die Automatik nimmt „Entlang“ auch bei unebenem Stand. „Nein“
   → es bleibt, wie es ist.
