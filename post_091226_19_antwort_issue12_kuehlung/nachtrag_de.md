Hallo @Hamsterberg,

ein Nachtrag: In deinem Programmkopf steht hinter dem Werkzeug kein „beladen auf …“, du hast also kein Magazin angelegt – dann hilft dir die Spalte aus meiner letzten Antwort nicht. Seit **0.443.2** braucht die Kühlung kein Magazin mehr.

- **Neue Jobs:** Jedes Werkzeug kommt mit der Vorgabe „außen“. Ohne weiteren Handgriff steht nach `M3` ein `M8` und am Ende der Bearbeitung ein `M9`. Ein Werkzeug mit Innenkühlung laut Werkzeugliste kommt mit „innen“.
- **Beim Anlegen ändern:** Im Assistenten „Bearbeitung“ steht in Schritt 3 unter „Einsatz“ die neue Zeile „Kühlung“:

![](https://raw.githubusercontent.com/manuelhofer/freecad-cam-addon/forum/post_091226_19_antwort_issue12_kuehlung/4_assistent_kuehlung.png)

- **Bestehende Jobs** wie dein `test_fraesen`: „Bestückung“ → „Kühlung je Werkzeug“, dort für jedes Werkzeug die Kühlart wählen. Bis du dort etwas wählst, gilt in alten Jobs weiter der Coolant Mode an der Operation.

![](https://raw.githubusercontent.com/manuelhofer/freecad-cam-addon/forum/post_091226_19_antwort_issue12_kuehlung/5_bestueckung_kuehlung.png)

Der Haken „Kühlung“ unter „Programm schreiben“ schaltet alle Kühlbefehle weiterhin an oder aus.

---

**English:** A follow-up: your program header shows no "loaded on …" after the tool, so you have no magazine and the column from my last reply does not help you. Since **0.443.2** coolant no longer needs a magazine. New jobs: every tool starts with "flood", so `M8` follows `M3` and `M9` ends the operation without any extra step (through-spindle for a tool with internal coolant in the tool list). To change it while creating: the new "Coolant" row under "Cutting data" in step 3 of the "Machining" assistant. Existing jobs such as your `test_fraesen`: "Tool loading" → "Coolant per tool"; until you choose there, old jobs keep using the operation's Coolant Mode. The "Coolant" box under "Write program" still switches all coolant commands on or off.
