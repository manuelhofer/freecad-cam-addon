# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Vorschau des 4-Achs-Assistenten (gui_vierachs) als Aufträge für die Nebenrechner.

Je Bearbeitung eine Funktion, die aus dem Dokument – der Kopie im Nebenrechner oder dem Dokument
selbst im eigenen Prozess – und dem Namen des Jobs die grobe Bahn rechnet, wie die Operationen
sie rechnen: vierachs_operation.bahn_fuer (Schruppen), vierachs_schlichten.vorschau,
vierachs_plan.vorschau (auch für den Bohrer daneben), vierachs_entgraten.vorschau. Richtungen
kommen als Tupel, die Ergebnisse (Bahn, Schlichtbahn, Planbahn, Entgratbahn) sind reine Daten –
so gehen sie durch die Verbindung. Ein ValueError mit einem Satz für den Menschen kommt, wie bei
den Funktionen dahinter, wenn es nicht geht; der Assistent zeigt ihn.

Warum: Manuel, 2026-10-09 – beim Ändern der seitlichen Zustellung „kommt ein Lag zustande, wo ich
nichts klicken kann … lass das im Hintergrund rechnen, aber so, dass ich die Oberfläche weiter
bedienen kann“. Läuft ohne Oberfläche.
"""

import FreeCAD
import numpy as np

from . import vierachs_entgraten as vent
from . import vierachs_operation as vo
from . import vierachs_plan as vplan
from . import vierachs_schlichten as vs
from . import voxelstange as vx

REST_VOXEL = 1.0  # mm: so fein rechnet rest() die Stange nach


def _job(dokument, name):
    job = dokument.getObject(name)
    if job is None:
        raise ValueError(f"Job „{name}“ fehlt im Dokument {dokument.Name}")
    return job


def schruppen(dokument, job_name, laengs, radial, *args, **kwargs):
    """Die Schruppbahn (vierachs_bahn.Bahn) – vierachs_operation.bahn_fuer."""
    job = _job(dokument, job_name)
    bahn = vo.bahn_fuer(
        job, job.Model.Group, FreeCAD.Vector(*laengs), FreeCAD.Vector(*radial), *args, **kwargs
    )
    # Nimmt sie nur eine Scheibe vor einer Stirnfläche weg (Manuel: „das teil hat aussen
    # durchmesser schon den richtigen“), sagt es der Assistent und nimmt die Haken heraus.
    try:
        from . import vierachs_flaechen as vf

        radius, _hinten, _vorne = vo.stange(job, FreeCAD.Vector(*laengs))
        bahn.nimmt_nichts = vf.rundum_nichts(bahn, radius)
        bahn.vor_stirn = not bahn.nimmt_nichts and vf.nur_vor_stirn(
            vs._teil(job.Model.Group),
            FreeCAD.Vector(*laengs),
            FreeCAD.Vector(*radial),
            bahn,
            radius,
        )
    except Exception as fehler:  # noqa: BLE001 – ein Hinweis weniger, die Bahn gilt
        FreeCAD.Console.PrintLog(f"CAM-Addon, Rundum vor der Stirn: {fehler!r}\n")
        bahn.vor_stirn = bahn.nimmt_nichts = False
    return bahn


def schlichten(dokument, job_name, laengs, radial, *args, **kwargs):
    """Die grobe Schlichtbahn (vierachs_bahn.Schlichtbahn) – vierachs_schlichten.vorschau."""
    job = _job(dokument, job_name)
    return vs.vorschau(
        job, job.Model.Group, FreeCAD.Vector(*laengs), FreeCAD.Vector(*radial), *args, **kwargs
    )


def plan(dokument, job_name, laengs, radial, *args, schrupp=None, **kwargs):
    """Die grobe Bahn „Plan indexiert“ (vierachs_planbahn.Planbahn) – vierachs_plan.vorschau,
    mit dem Fräser oder dem Bohrer für die Querbohrungen. `schrupp`: vom Rest nach dem Schruppen
    aus – (Argumente, Schlüsselwörter) wie für schruppen() (das Schruppen, das der Assistent
    anlegt) oder "job" (die „Rundum schruppen“ im Job); sonst von der Stange aus. So sagt die
    Vorschau Lagen und Zeit wie die Operation (am Nasen-Testteil bis dahin 100 Lagen, etwa 12 min
    statt 39 Lagen, 1,2 min)."""
    job = _job(dokument, job_name)
    if schrupp == "job":
        kwargs["schruppen"] = vs.schruppbahnen(job, job.Model.Group)
    elif schrupp is not None:
        schrupp_args, schrupp_kwargs = schrupp
        bahn = schruppen(dokument, job_name, *schrupp_args, **schrupp_kwargs)
        fraeser = schrupp_kwargs.get("form") or schrupp_args[2]
        kwargs["schruppen"] = [(bahn, fraeser, schrupp_args[5])]
    return vplan.vorschau(
        job, job.Model.Group, FreeCAD.Vector(*laengs), FreeCAD.Vector(*radial), *args, **kwargs
    )


def entgraten(dokument, job_name, laengs, radial, *args, **kwargs):
    """Die grobe Bahn „Rundum entgraten“ (vierachs_entgratbahn.Entgratbahn) –
    vierachs_entgraten.vorschau."""
    job = _job(dokument, job_name)
    return vent.vorschau(
        job, job.Model.Group, FreeCAD.Vector(*laengs), FreeCAD.Vector(*radial), *args, **kwargs
    )


def wendel(dokument, job_name, laengs, radial):
    """Die Wendelnut am Teil des Jobs (vierachs_wendel.Wendel) oder None – für den Vorschlag
    „der Wendel nach“ im Assistenten (W-030)."""
    from . import vierachs_huelle as vh
    from . import vierachs_wendel as vw

    job = _job(dokument, job_name)
    netz = vh.vernetze(vs._teil(job.Model.Group), vs.VORSCHAU_TOLERANZ)
    return vw.erkennen(netz, laengs, radial)


def rundgewinde(dokument, job_name, laengs, radial):
    """(Gewinde, Kennung des Modells) am Teil des Jobs (rundgewinde.Gewinde oder None) – für das
    Angebot „Rundgewinde“ im Assistenten (W-043). Die Schnitte verteilt auf die Nebenrechner
    (rundgewinde.erkennen_verteilt; hier ein Unterpool)."""
    from . import rundgewinde as rg
    from . import rundgewinde_operation as ro

    job = _job(dokument, job_name)
    form = vs._teil(job.Model.Group)
    return rg.erkennen_verteilt(form, laengs, radial), ro.modellkennung(form)


def rest(
    dokument,
    job_name,
    laengs,
    schruppen,
    schrupp_form,
    schlichten,
    schlicht_form,
    schwelle,
    h=REST_VOXEL,
    vor=None,
    vor_form=None,
):
    """Was nach dem Schruppen für die Kugel stehen bleibt (Manuel, 2026-10-11, Frage 8:
    „vorher sagen, wenn viel stehen bleibt“): die Stange als Voxel, erst die Schruppbahn, dann
    die Schlichtbahn nachgefahren (auf den Nebenrechnern) – `schruppen`, `schlichten`: (Sätze
    (n, 4) aus voxelstange.als_feld, Eilgänge [bool]). Der Fräser des Modells liegt ganz im
    echten (voxelstange.fraeser): Das Schruppen nimmt eher weniger, die Zahl hält nach oben.
    {hoechstens, a, a_von, a_bis, strecke, volumen}: das Meiste, was die Kugel je mm Weg nimmt
    (mm³/mm, über JE_MM_STRECKE gemittelt) und wo längs; von wo bis wo sie mehr als `schwelle`
    nimmt und auf wie viel Weg (mm); was sie insgesamt nimmt (mm³). Mit `vor` (Sätze, Eilgänge)
    und `vor_form` fährt dazwischen das Vorschlichten (W-031) – dann gilt das alles nach ihm, und
    "vor_hoechstens" sagt, wie viel das Vorschlichten selbst höchstens nimmt (mm³/mm). None, wenn
    ein Fräser nicht ins Voxelmodell passt."""
    job = _job(dokument, job_name)
    schrupp_fraeser, schlicht_fraeser = vx.fraeser(schrupp_form), vx.fraeser(schlicht_form)
    if schrupp_fraeser is None or schlicht_fraeser is None:
        return None
    achse, radius, _a_vorne, _a_futter = vs._stange(job, FreeCAD.Vector(*laengs))
    teil = vs._teil(job.Model.Group)
    a_teil = [v.Point.dot(achse) for v in teil.Vertexes]
    stange = vx.Voxelstange(radius, min(a_teil) - h, max(a_teil) + h, h)
    stange.fahre(schruppen[0], *schrupp_fraeser, je_satz=False)
    vor_hoechstens = None
    if vor is not None:
        vor_fraeser = vx.fraeser(vor_form)
        if vor_fraeser is None:
            return None
        vor_saetze, vor_eilgang = vor
        vor_weg = stange.fahre(vor_saetze, *vor_fraeser)
        vor_last, _a = vx.je_mm(vor_saetze, vor_weg, h, vor_eilgang)
        vor_hoechstens = float(vor_last.max()) if len(vor_last) else 0.0
    saetze, eilgang = schlichten
    weg = stange.fahre(saetze, *schlicht_fraeser)
    last, a = vx.je_mm(saetze, weg, h, eilgang)
    if not len(last):
        return None
    am_meisten = int(np.argmax(last))
    viel = last > schwelle
    d = np.diff(np.asarray(saetze, dtype=float), axis=0)
    r_mitte = np.abs(saetze[1:, 1] + saetze[:-1, 1]) / 2
    laenge = np.sqrt((d[:, :3] ** 2).sum(axis=1) + (r_mitte * np.radians(d[:, 3])) ** 2)
    return {
        "hoechstens": float(last[am_meisten]),
        "a": float(a[am_meisten]),
        "a_von": float(a[viel].min()) if viel.any() else None,
        "a_bis": float(a[viel].max()) if viel.any() else None,
        "strecke": float(laenge[viel].sum()),
        "volumen": float(np.sum(weg)) * h**3,
        "vor_hoechstens": vor_hoechstens,
    }


def halter(dokument, job_name, laengs, radial, bahnen):
    """Stoßen Hals, Schaft oder Halter ans Teil (vierachs_halter.pruefen; Frage 7)? `bahnen`:
    {Name: (Sätze (n, 4), Eilgänge [bool], Körper, Schneidenradius)} – je Name (Stellen, heraus,
    mindestens, a von, a bis) oder None."""
    from . import vierachs_halter as vhalter

    job = _job(dokument, job_name)
    teil = vs._teil(job.Model.Group)
    return {
        name: vhalter.pruefen(teil, saetze, eilgang, laengs, radial, koerper, radius)
        for name, (saetze, eilgang, koerper, radius) in bahnen.items()
    }
