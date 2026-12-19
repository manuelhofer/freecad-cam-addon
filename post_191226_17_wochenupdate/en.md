# Weekly update: roughing slopes “Along”, FreeCAD's adaptive algorithm in the Rust kernel, 1 GB less memory, readable in the dark theme (0.463.0)

*2026-12-19*

Current version 0.463.0 (“Check for updates” offers it). More than 100 changes since the last update – here are the important ones.

**If you find a bug or need something: please open an issue** – https://github.com/manuelhofer/freecad-cam-addon/issues (“New issue”). German or English, both are fine. A screenshot or the file helps most.

## Roughing slopes: new strategy “Along”

Until now, 3D roughing took a slope down in horizontal layers – either as Contour (fast, but left up to 5.9 mm) or as Clearing (thorough, but 46 separate passes with a lot of rapid moves in between). A machinist doing it by hand would do something else: straight rows along the slope, from the free edge inwards, with the full flute length.

That is exactly what the new strategy **“Along”** does:

- straight rows along the slope, each following the gradient (X and Z together),
- from the free edge of the stock inwards, always climb milling,
- stepover = ae, full depth in one go as long as ap and flute length allow – otherwise in layers, none of them deeper than ap or the flute.

On the test part (slope with a fillet, flat end mill Ø 12):

| | Time | Passes | Thickest spot left for finishing |
|---|---|---|---|
| Contour | 2.1 min | 2 | up to 5.9 mm |
| Clearing | 4.7 min | 46 | 1.0 mm |
| **Along** | **1.6 min** | **4** | **1.3 mm** |

All climb milling, no cut into the part, no material removed in rapid.

![](entlang_3d.png)

![](entlang_von_oben.png)

### Automatic picks “Along” by itself – within a limit

On a continuous slope the automatic choice now takes “Along”. What decides is not how much material is left in total, but **how thick it is at the thickest spot** – that is what the finishing cutter has to take in one go. Below 3 mm (measured normal to the surface, above the allowance) it doesn't matter for finishing; above that, Automatic keeps using Clearing or Contour.

I checked whether this breaks down on big parts: the test part scaled 5× and 20×, same Ø 12 – the thickest spot stays at 1.0 to 1.7 mm. The steps between the rows depend on the stepover, not on the size of the part. It only gets thick with a large stepover (Ø 50, ae 6.25: 4.7 mm) – then the limit applies.

If you choose “Along” yourself and go over 3 mm, nothing stops you, but you get a note with the thickness in mm and what to do about it (smaller stepover or Clearing).

When something has already been machined before, “Along” works with the real stock: rows without material are left out. With one flank already done, for example, it takes 0.9 instead of 1.3 min.

![](restdicke.png)

*Top “Along”, bottom Clearing: how thick it still stands after roughing, seen from above, colour = mm normal to the surface.*

### Where “Along” doesn't work, it says so

Not every shape fits: a dome has no continuous direction, on a V-groove or a slope in front of a wall the rows would start inside the stock, and in a valley between two ridges the first row would have to cut with the full diameter. In all these cases “Along” refuses – with a sentence that says why and what to use instead. Automatic picks Clearing or Contour there by itself.

The valley was a find of its own this week: with a large stepover, the check did not trigger at first. That is fixed and covered by test cases.

![](ablehnung_kehle_en.png)

### Selectable in the wizard

In the “Machining” wizard, roughing step, 3D roughing has a **“Strategy”** row: Automatic (default), Along, Clearing, Contour – each with one sentence on what it does, and the time. Below it shows what Automatic has picked right now (“Automatic: Along – 1.4 min”).

![](strategie_assistent.png)

## Compute kernel in Rust: now also FreeCAD's adaptive algorithm

The add-on's compute kernel (a small Rust program that ships with it – nothing to install) now knows **35 calculations** instead of 32:

- **FreeCAD's adaptive algorithm** (adaptive clearing) has been ported to Rust and runs in the kernel. Results match the original except for ties; where they don't, I measured safety and material removal. If you want the old behaviour: untick “Use the compute kernel (faster)” in the preferences.
- Two new calculations for clearing and for re-checking material removal: checking a clearing toolpath takes 12 instead of 23 s.
- Also through the kernel now: 3D contour roughing, the pencil toolpath (36× faster, same path), undercut finishing (37 % faster), 3D deburring (about 3× faster), the cycle time of large toolpaths (2× faster).
- The collision check is 16–19 % faster. The check itself deliberately stays in Python: I measured that the kernel would gain almost nothing there, and different rounding could flip a collision report. The findings are bit-identical before and after.

## Less memory

- The manufacturers' tool catalogues need about **1 GB less** (loaded: 1258 → 504 MB). After closing the tool manager, the add-on gives their memory back while idle, without the window stuttering.
- The helper processes let go of what they don't need when memory is short. On a large STL part, one helper peaks at 0.9 instead of 1.9 GB.
- On the first start after the update, the add-on rebuilds the catalogues once (about 11 s).

## Readable, also in the dark theme

- Grey secondary text, red, green, yellow and links now have enough contrast in light and dark – in the dark theme with a value of its own per colour, so red stays red instead of turning almost white.
- Links (“where?”, “why?”, “open T1 …”) are clearly blue and underlined everywhere.
- Long checkboxes and messages wrap instead of being cut off. Long explanations show a short sentence and “why?” to expand.
- “Edit machine”: the Home/Change fields show their placeholder in full.
- New as beta (checkbox “Show beta functions”): windows with calm cards instead of frames and a blue main button. Without the checkbox everything stays as it was.

![](dunkles_theme.png)

## New FreeCAD versions

- Everything is tested in FreeCAD 26.3 (RC2) and in the weekly build of 16 Dec.
- Fixed: in the weekly build of 16 Dec an open slot came out twice as long and an oblong hole mirrored (FreeCAD now returns the vertices of reversed edges in a different order). And “Set Origin” let part and stock keep moving.

## Also

- Simulation: at a tool change the machine stands still, then continues in rapid.
- STL meshes: your own face colours are back after reopening the file.
- Magazine: an empty pocket reads “not loaded”.
- Confirmations with OK/Cancel in the add-on's language.
- Tilt plane: if the job has no machine, a button leads straight to choosing one.

**If you use Windows:** menu CAM add-on → “Check computing …” and send the report as an issue – I have hardly any feedback from Windows yet.
