# Einstieg für KI-Assistenten

Startpunkt für **jede KI und jedes Werkzeug** an diesem Projekt – Claude Code,
Codex, Cursor, Copilot, Aider oder ein beliebiger Chat. `CLAUDE.md` und
`AGENTS.md` sind nur Wegweiser hierher.

**Lies diese Datei ganz. Danach nur das, was zu deiner Aufgabe passt – nicht
alles.**

---

## 1. Was das Projekt ist

Ein **FreeCAD-Addon**, das die **CAM-Oberfläche** bedienbarer macht. Manuel
beschreibt, was ihn stört und wie er es gern hätte („das hätte ich gern so und
so"), die KI setzt es um, Manuel testet es in FreeCAD.

Python mit PySide (Qt), aufgesetzt auf die Python-API von FreeCAD und der
CAM-Workbench. Seit 2026-11-29 dazu der **Rechenkern** `cam-kernel` (Rust, Ordner
`kernel/`): ein eigenes, fertig beiliegendes Programm für die schwere Zahlenarbeit –
ein Prozess, alle Kerne. Das Addon läuft auch ohne ihn (dann rechnet Python).

**Vier Festlegungen, die alles andere bestimmen:**

- **Bedienbarkeit geht vor allem.** Auf dem Bildschirm darf keine Frage
  aufkommen: Alles ist selbsterklärend, wo nötig mit einer kleinen Animation
  erklärt, und hinter jedem Hilfe-Knopf steht ein ausführlicher Text.
  Oberfläche auf Deutsch und Englisch, weitere Sprachen über eine einfache
  Übersetzungsdatei. Details: `docs/arbeitsregeln.md`, Abschnitt 8.
- **Zwei FreeCAD-Versionen:** die aktuelle **stabile** (welche das ist, steht im
  Snapshot) **und** der aktuelle **Wochen-Build**. Geprüft wird,
  was die Änderung braucht (`docs/arbeitsregeln.md`, Abschnitt 5), ganz in
  beiden mit `scripts/alle_tests.sh`. Was es nur im
  Wochen-Build gibt (z. B. die CAM-Maschinendefinition für „An CAM
  übergeben“), erklärt das Addon in der stabilen Version in einem Satz,
  statt einen Fehler zu zeigen. Ältere Versionen werden nicht unterstützt.
- **Betriebssystem egal.** Der Code läuft überall, wo FreeCAD läuft – keine
  Pfade, Shell-Aufrufe oder Bibliotheken, die an ein System gebunden sind.
- **Maschine egal.** Das Addon verbessert die Bedienung, es kennt keine
  bestimmte Fräse und keinen bestimmten Postprozessor.

## 2. Die vier Regeln, die immer gelten

**Verbindlich und vollständig ist [docs/arbeitsregeln.md](docs/arbeitsregeln.md)**
– lies die, bevor du etwas änderst; besprechbar ist jede davon, und der
Arbeitsweg überhaupt (Abschnitt 0).
Hier stehen nur die vier, bei denen ein Verstoß nicht mehr zu reparieren ist:

- **1 Patch = 1 Thema** mit **einem** Akzeptanzkriterium in einem Satz.
- **Patch-ID im Commit-Betreff** (`P-YYYY-MM-DD-XX kurzbeschreibung`), dazu ein
  Eintrag in `docs/archiv/DEV_PROMPT_HISTORY.md` im **selben** Commit.
- **Keine Refactors nebenbei.** Was auffällt, wird notiert, nicht mitgemacht.
- **Gepusht wird nur mit Manuels Freigabe** (für Claude Code steht eine dauerhafte in `CLAUDE.md`).

## 3. Lesekarte – was liest du wann?

**Immer, vor jeder Änderung – diese vier Zeilen, mehr nicht:**

| Datei | Wofür |
| --- | --- |
| [docs/arbeitsregeln.md](docs/arbeitsregeln.md) | Wie gearbeitet wird |
| [docs/STATUS_SNAPSHOT.md](docs/STATUS_SNAPSHOT.md) | Der ganze Stand: nächster Schritt, Wunschliste, offene Bugs |
| [docs/OFFENE_FRAGEN.md](docs/OFFENE_FRAGEN.md) | Was nur Manuel beantworten kann – je Frage der Grund; wird gefragt, nicht nachgemessen |
| `git log --oneline -20` | Was zuletzt passiert ist |

**Je nach Thema – nur das Passende:** Die Tabelle wächst mit dem Projekt. Jede
neue Spezifikation unter `docs/` bekommt hier eine Zeile.

| Du arbeitest an … | Dann lies |
| --- | --- |
| Code allgemein: welches Modul was tut, wie die Daten fließen, Stolpersteine | [docs/aufbau.md](docs/aufbau.md) |
| **Rechenkern** (`kernel/`, `camaddon/kern.py`): schwere Rechnungen beschleunigen, eine Rechnung in den Kern bringen, den Kern ausliefern | **[docs/rechenkern_plan.md](docs/rechenkern_plan.md) ganz lesen** (Grundsätze, Schritt für Schritt, Reihenfolge der nächsten Rechnungen); dann [kernel/README.md](kernel/README.md) (englisch: Begründung, Zugänge) und der Kopf von `kernel/src/wire.rs` (Protokoll) |
| Bahnen finden: nach welchen Regeln, in welcher Rangfolge (die Kurzfassung) | [docs/regelwerk_bahnen.md](docs/regelwerk_bahnen.md); Herleitung in [docs/spezifikation_strategien.md](docs/spezifikation_strategien.md), Abschnitt 5 |
| Beispielmaschine GROB G550 (waagerechte Spindel, Hubtisch Y, A/B) | [docs/spezifikation_grob_g550.md](docs/spezifikation_grob_g550.md); Code: `camaddon/beispielmaschine.py` (`grob_g550`) |
| W-001 Maschine aus Baugruppe (Achsen, Betriebsarten, Export) | [docs/spezifikation_maschine_aus_baugruppe.md](docs/spezifikation_maschine_aus_baugruppe.md); Code: `camaddon/kette.py` (Baugruppe lesen), `camaddon/maschine.py` (Maschinenobjekt), `camaddon/gui_maschine.py` (Dialog; dazu `gui_details.py`, `gui_hilfe.py`, `gui_verteilhilfe.py`, `gui_bericht.py`, `gui_zeigen.py`), `camaddon/export.py` (Übergabe an CAM), `camaddon/verfahren.py` und `camaddon/gui_verfahren.py` (von Hand verfahren), `camaddon/schraege_achse.py` (schräge Achse, Abschnitt 7c), `camaddon/gui_neue_maschine.py` (Neue Maschine), Beispiele: `camaddon/beispielmaschine.py`, `tests/beispielmaschinen.py` |
| W-001 Stufe 4: Werkzeugbahn auf der Maschine abfahren | [docs/spezifikation_simulation.md](docs/spezifikation_simulation.md) – 4a (Reichweite prüfen) gebaut; 4b (Abfahren) gebaut, 0.23.0 (Schritte in Abschnitt 5); 4c (Kollision) gebaut, 0.24.0; 4e (Werkzeugspitze, `camaddon/kinematik.py`) gebaut; 4d Entwurf |
| W-002 Werkzeugverwaltung (Werkstoffe, Werkzeuge, Schnittwerte, Strategien) | [docs/spezifikation_werkzeugverwaltung.md](docs/spezifikation_werkzeugverwaltung.md), die Werkzeugarten (Stufe C) in [docs/spezifikation_werkzeugarten.md](docs/spezifikation_werkzeugarten.md); Code: `camaddon/werkstoffe.py` (Liste aus `daten/werkstoffe.json`), `camaddon/werkzeuge.py` (Bibliothek, Schnittwerte), `camaddon/schnittdaten.py` (Rechnen), `camaddon/gui_werkzeuge.py` (Dialog), `camaddon/gui_schnittwerte.py` (Tabelle), `camaddon/gui_eingriff.py` (Bild), `camaddon/gui_strategie.py` (Vergleich), `camaddon/schruppwerte.py` und `camaddon/gui_schruppwerte.py` (Schruppwerte planen), `camaddon/gui_werkstoffe.py` (Werkstoffliste, eigene), `camaddon/uebergabe_werkzeuge.py` (an CAM), `camaddon/werkzeuge_aus_cam.py` (aus CAM), `camaddon/job_schnittwerte.py` und `camaddon/gui_job_schnittwerte.py` (in den Job) |
| W-002 Stufe D: Halter (für die Kollision, W-001 4c) | [docs/spezifikation_halter.md](docs/spezifikation_halter.md) – mit Manuels Entscheidungen, gebaut (Schritte in Abschnitt 8); Code: `camaddon/halter.py`, `camaddon/gui_halter.py` |
| W-003 4-Achs-Bearbeitung am runden Rohteil (Entwurf mit Manuels Entscheidungen) | [docs/spezifikation_vierachs.md](docs/spezifikation_vierachs.md) – Stufen V1–V9 in Abschnitt 13, Claudes Vorschläge in Abschnitt 15; Code: `camaddon/vierachs_rohteil.py` (Teil in die Stange, Job), `camaddon/gui_vierachs.py` (Assistent) |
| W-004 Bedienung vereinfachen und automatisieren (Durchsicht aller Fenster und Abläufe) | [docs/durchsicht_bedienbarkeit.md](docs/durchsicht_bedienbarkeit.md) – Befunde D-01 bis D-30 je mit Vorschlag und „Fertig, wenn“; Reihenfolge und Fragen an Manuel in Abschnitt 6 |
| W-005/W-041 Programm für jede Steuerung (Postprozessor) | [docs/spezifikation_steuerung.md](docs/spezifikation_steuerung.md) – gebaut für LinuxCNC, Siemens, Fanuc, Mazak, Haas, Mach, GRBL, Heidenhain (Klartext), woodWOP; Code `camaddon/postprozessor.py`, `klartext.py`, `mpr.py`, `programm_pruefen.py`, Fenster `gui_programm.py`. Prüfen: `tests/test_postprozessor.py` (je Befehl), `_nachfahren` (Gegenprobe: jeder Vorschub- und Eilgangsatz wie im Job, jeder Haken jeder Steuerung), `_zufall` (Zufallsprobe), `_grbl`, `test_programm_pruefen`, `test_programmkopf`; offen: Okuma, Brother, Fragen in `OFFENE_FRAGEN.md` |
| W-006 Frässtrategien – besser als das CAM-Modul (2,5D, 3D, rundum, 5 Achsen) | [docs/spezifikation_strategien.md](docs/spezifikation_strategien.md) – Katalog, Grundsätze, Stufen S1–S7 mit Manuels Entscheidungen E1–E7 (a), S3 im Einzelnen in Abschnitt 10; Code 2,5D: `camaddon/hoehenfeld.py` (Hüllfläche von oben), `camaddon/bahn.py` (Bahn mit Bögen), `camaddon/planfraesen_bahn.py` und `camaddon/planfraesen.py` (Planfräsen), `camaddon/kontur_bahn.py` und `camaddon/kontur.py` (Kontur), `camaddon/gui_bearbeitung.py` (Assistent „Bearbeitung (Fräsen)“ für den Quader, je Strategie ein Block); rundum siehe W-003 |
| Bearbeitung in Schritten (Beta, Manuel 2026-10-30: „Einzelschritte … einzeln abfragen“) | [docs/konzept_schritt_assistent.md](docs/konzept_schritt_assistent.md) – was gebaut ist, Vorschläge B1–B7; Code: `camaddon/gui_bearbeitung_beta.py`, `camaddon/taschen_wahl.py` |
| Beta: CAM-Begleiter, Werkstatt, kompaktes Operations-Panel (aus Geminis Fassung, Manuel 2026-12-11: „als Beta“) | Code: `camaddon/gui_cockpit.py`, `camaddon/gui_werkstatt.py`, `camaddon/gui_operation_panel.py`; nur mit Haken „Beta-Funktionen zeigen“ (Leiste „CAM-Addon Beta“, `gui_bearbeitung_beta.WERKZEUGLEISTE`); Hilfe `help/*/cockpit.html`, `werkstatt.html`; Szenarien `tests/gui/szenario_cockpit.py`, `szenario_werkstatt.py`, `szenario_operation_panel.py` |
| Halter und Spannmittel mit eigenem Knopf, Kataloge der Hersteller, Aufspannung auf dem Tisch (W-042) | [docs/konzept_spannmittel.md](docs/konzept_spannmittel.md); Code: `camaddon/spannmittel.py`, `camaddon/gui_spannmittel.py`, `camaddon/katalog.py`, `camaddon/gui_katalog.py`, `camaddon/halter_katalog.py`; Daten: `camaddon/spannmittel_daten/`, `camaddon/halter_daten/` |
| W-013 Manuels Testteil für die 3-Achs-Fräse – sinnvoll bearbeiten, in mehreren Arbeitsschritten | [docs/spezifikation_strategien.md](docs/spezifikation_strategien.md), Abschnitt 13 – das Teil (`beispiele/testteil_3achs_fraese.FCStd`), wie man es fräsen würde, was der Assistent daraus macht (gemessen), Befunde B-006 bis B-009, Schritte T1–T5 |
| W-016 Eckige Teile auf der Drehmaschine fräsen (Quader im Futter, C und Y) – nur aufgeschrieben | [docs/spezifikation_drehmaschine_quader.md](docs/spezifikation_drehmaschine_quader.md) – Befund (Postprozessor und Prüffenster können die Stirnseite schon), Teilaufgaben Q1–Q7, Fragen E1–E5; Code: `camaddon/gui_bearbeitung.py` (`nur_vierachs`), `camaddon/stirnseite.py`, `camaddon/schwenken.py`, `camaddon/spannung.py` |
| Installieren und Update-Suche | `installieren.py` (eine Zeile, ohne Git), `camaddon/aktualisierung.py` und `camaddon/gui_aktualisierung.py` (per Git oder, ohne Git, per HTTPS) |
| Ausführliche Hilfetexte | `help/<sprache>/*.html`, Themen in `camaddon/hilfe.py` |
| Texte der Oberfläche, Übersetzungen | `camaddon/sprache.py` (Kopfkommentar), [translations/README.md](translations/README.md) |
| Oberfläche testen, Screenshots | `scripts/oberflaeche_testen.sh` (Kopfkommentar), Beispiel: `tests/gui/szenario_erster_start.py` |
| Prüfen im Einzelnen: Befehle, Speicherdeckel, Wache, Prüfstand, Referenzen, Anlässe der Regeln | [docs/pruefen.md](docs/pruefen.md) – die Kurzfassung steht in den Arbeitsregeln, Abschnitt 5 |
| Prüfungen ohne Fenster, Testumgebung | `scripts/testumgebung_einrichten.sh`, dann `scripts/tests_ausfuehren.sh` – Aufbau einer Prüfung: `tests/test_umgebung.py` |

`docs/archiv/DEV_PROMPT_HISTORY.md` ist **keine Startlektüre** – ein Eintrag je
Patch. Nur gezielt aufschlagen (`grep -n "P-2026-09-25-01"`), nie am Stück.

## 4. Was du nicht lesen musst

Diese Dinge stehen im Code und sind dort **immer** aktuell – frag lieber das
Repository als eine Dokumentation:

- **Welche Patches es gab** → `git log --oneline`
- **Welche Befehle das Addon anmeldet** → `grep -rn "addCommand" .`
- **Wie FreeCAD selbst etwas macht** → der Quelltext der CAM-Workbench im
  FreeCAD-Repository (`src/Mod/CAM/`), nicht die Erinnerung an ältere Versionen.
