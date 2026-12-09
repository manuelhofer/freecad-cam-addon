Hallo @Hamsterberg,

die Abfrage der Kühlung ist jetzt drin – **0.442.1** (Addon-Manager → „Nach Updates schauen“).

Entschieden wird die Kühlung dort, wo man sie an der Maschine auch entscheidet: beim Beladen des Werkzeugs.

**1. Werkzeugverwaltung → „Magazine …“:** Je Werkzeug gibt es eine neue Spalte „Kühlung“ – außen (Kühlschmierstoff), innen (durch das Werkzeug), Luft, Nebel (Minimalmenge) oder keine. Neue Einträge kommen mit „außen“, ein Werkzeug mit Innenkühlung laut Werkzeugliste mit „innen“. „Wie an der Bearbeitung“ nimmt weiter den Coolant Mode der Operation – so bleibt es auch ohne Magazin, dein bisheriger Weg gilt also weiter.

![](https://raw.githubusercontent.com/manuelhofer/freecad-cam-addon/forum/post_091226_19_antwort_issue12_kuehlung/1_magazin_kuehlung.png)

**2. „Programm schreiben“:** Unter „Spindel und Kühlung“ steht je Kühlart ein Befehl zum Ein- und einer zum Ausschalten. Vorbelegt sind außen `M8`, Nebel `M7`, aus `M9`, bei Haas dazu innen `M88`/`M89` und Luft `M83`/`M84`. Das Programm schaltet die Kühlung einmal direkt nach dem Spindelstart ein und am Ende der Bearbeitung mit dem passenden Befehl aus:

![](https://raw.githubusercontent.com/manuelhofer/freecad-cam-addon/forum/post_091226_19_antwort_issue12_kuehlung/2_haas_innen_M88.png)

Für innen und Luft gibt es bei den anderen Steuerungen keinen allgemeinen Befehl, den legt der Maschinenhersteller fest. Dort bleibt das Feld leer, und das Programm sagt oben, unter welchem Feld er einzutragen ist:

![](https://raw.githubusercontent.com/manuelhofer/freecad-cam-addon/forum/post_091226_19_antwort_issue12_kuehlung/3_fanuc_ohne_befehl.png)

Das Einrichtblatt nennt dieselbe Kühlart, und nach einem Messstopp schaltet die nächste Bearbeitung ihre Kühlung selbst wieder ein.

Wenn es für dich so passt, schließ das Issue bitte selbst.

---

**English:** Coolant is now chosen where you decide it on the machine: when loading the tool – **0.442.1**. In the tool manager → "Magazines …" each tool has a new "Coolant" column: flood (external), through-spindle, air, mist (minimum quantity) or none; new entries start with flood, tools with internal coolant (tool list) with through-spindle. "As in the operation" keeps using the operation's Coolant Mode, so your current way still works without a magazine. Under "Write program" → "Spindle and coolant" each coolant type has an on and an off command: flood `M8`, mist `M7`, off `M9`, and on Haas through-spindle `M88`/`M89` and air `M83`/`M84`. Other controllers have no general command for through-spindle and air – the field stays empty and the program tells you where to enter it. If this works for you, please close the issue.
