# Offene Fragen an Manuel

Hier steht jede Frage, die **nur Manuel** beantworten kann – mit dem Grund, warum Claude sie
nicht selbst beantwortet, und dem, was die Antwort ändert. Beantwortet: Eintrag raus, die Antwort
kommt in den Verlauf (`archiv/DEV_PROMPT_HISTORY.md`) oder in die Spezifikation. Nichts davon wird
durch Prüfläufe ersetzt: Was Manuel entscheiden muss, wird hier gefragt, nicht nachgemessen
(Arbeitsregeln, Abschnitt 0; Manuel, 2026-10-10).

Je Frage: **die Frage** – *Warum nur Manuel* – *Was die Antwort ändert* – seit wann.

1. **Rundgewinde: Soll die Kugel die Rundung mittig ausfahren, je Tiefe eine Bahn statt mehrerer nebeneinander?**
   Bild: [heute und Vorschlag](bilder/frage_rundung_mittig.png). Am Beispiel (Ø 110, Steigung 5, 3 mm tief, Kugel Ø 4,
   0,5 mm Zustellung) wären es 6 statt 17 Bahnen und rund 91 statt 260 min. Das Fertigteil wird gleich, die Kanten
   macht wie bisher der zweite Schritt. Die größte Last einer Bahn bleibt gleich (2,0 mm²), aber die Kugel
   schneidet in vier Tiefen fast voll statt in zwei. Mit größerem ae in der Werkzeugtabelle ist der Gewinn
   kleiner (ae 2,0: rund 60 min). Mein Vorschlag: mittig als Vorwahl, der heutige Weg bleibt wählbar.
   – *Warum nur Manuel:* Es ändert das Vorgehen, und ob die Kugel das im Werkstoff aushält, weiß nur die Werkstatt
   (zur Kehlnut sagte er: voll durchfahren nur, wenn die Werte der Kugel eine Vollnut erlauben; die letzten zwei
   Bahnen tun das heute schon). – *Was die Antwort ändert:* die Vorwahl in „Rundgewinde“. – Seit 2026-12-26.
2. **Soll „Auf der Maschine prüfen“ auch melden, wenn Halter oder Schaft in noch stehendes Rohteil fahren?**
   Bild: [heute wird links nichts gemeldet](bilder/frage_halter_im_rohteil.png). Beispiel: Nut 45 mm tief, Halter Ø 40.
   Schaut der Fräser 40 mm heraus, steckt der Halter in der letzten Lage 5 mm im Rohteil; mit 50 mm ist er frei, in
   einer breiten Tasche auch mit 40 mm. Schon Weggefrästes zählt als weg, im Beispiel gab es keinen Fehlalarm. Mein
   Vorschlag: rot melden wie jede andere Kollision, mit dem Satz, wie weit der Fräser herausschauen müsste.
   – *Warum nur Manuel:* Es ändert seine Entscheidung vom 2026-09-26 (Spezifikation Simulation, Abschnitt 9, Nr. 7:
   nur gegen fertiges Teil, Spannmittel und Maschine, damit es in gefrästen Taschen keinen Fehlalarm gibt). Der
   Grund von damals – das Addon trägt kein Material ab – gilt nicht mehr. – *Was die Antwort ändert:* die
   Kollisionsprüfung; gerechnet ist bisher nur dieses Beispiel, nicht eingebaut. – Seit 2026-12-26.
