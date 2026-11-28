# Der Vor- und Rückwärtsentgrater in der Werkzeugverwaltung (Manuel, 2026-11-28: „Bau ihn“): Die
# Verwaltung öffnet mit dieser Art, zeigt ihre Felder (Spitzenwinkel, Plateau, Winkel nach oben, Hals)
# und zeichnet den Doppelkegel.
# Bilder: 1_entgrater.
# ZEITLIMIT: 200
NEUES_FENSTER = True


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.accept()
    yield 500

    from camaddon import gui_werkzeuge
    from camaddon import werkzeuge as wz

    doppel = wz.Werkzeug(
        nummer=8, name="Entgrater 8", art=wz.ENTGRATER, durchmesser=8, schneiden=3,
        spitzenwinkel=90, spitzen_d=1, flankenwinkel=45, hals_d=3, hals_laenge=14, schaft=8,
    )  # fmt: skip
    wz.Bibliothek(wz.testkiste() + [doppel]).speichern()
    dialog = gui_werkzeuge.oeffne(8)
    yield 1500
    h.pruefe(dialog is not None and dialog.isVisible(), "die Werkzeugverwaltung öffnet nicht")
    gewaehlt = getattr(dialog, "werkzeug", None)
    print(ascii(f"EG gewaehlt {getattr(gewaehlt, 'art', None)} {getattr(gewaehlt, 'name', None)}"))
    h.pruefe(
        gewaehlt is None or gewaehlt.art == wz.ENTGRATER, f"gewählt: {getattr(gewaehlt, 'art', '')}"
    )
    h.bild("1_entgrater", dialog)
    dialog.close()
    yield 300
