# Weekly update: little time this week – compute kernel, planing with a shaping tool, three reported bugs fixed (0.440.1)

*2026-12-06*

Current version 0.440.1 (“Check for updates” offers it). I had little time for the add-on this week, so this update is shorter than usual. I am still working on the project – it is just moving more slowly right now.

**If you find a bug or need something: please open an issue** – https://github.com/manuelhofer/freecad-cam-addon/issues (“New issue”). German or English, both are fine. A screenshot or the file helps most. Requests (“I would need …”) belong there too; questions can also go to “Discussions”.

## Much faster computing: the compute kernel
The heavy calculations (envelope surfaces, material removal, collision, stock left after roughing) now run in a small program of their own that ships with the add-on for Linux and Windows. There is nothing to install. If it is missing or does not fit the computer, the add-on computes as before – just more slowly.

- 4-axis planning on a body from an STL (test part with many triangles): 440 → 57 s.
- The same part in 5 axes: 525 → 268 s. Simultaneous planning: 125 → 75 s.
- Checking free moves: 30 → 13 s. Tool catalogues load a third faster.
- The settings have a box “Use compute kernel (faster)” under “Computing”, ticked by default.

![](einstellungen_rechenkern.png)

## Planing with a stopped spindle
- **Seal groove with varying width:** the tracks divide the width anew at every point. It starts outside and works inwards.
- The add-on proposes a shaping tool 4 mm wide; wide grooves are cut in several tracks. If there is none, a button creates it.
- **Planing a face:** draw a sketch on the finished face, select the sketch, “Machining” – the block “Plane face” is there, ticked. Milling comes first and leaves 0.2 mm on the face for the planing tool.
- On a real groove the program is five times smaller (133,000 → 22,700 blocks): on straight lines with the same angle only the end point is written.
- Heidenhain: the spindle is oriented with M19 or M20, your choice (a box in “Write program”).
- Still open: the motion is jerky on machines that orient the spindle only at a standstill. I am working on that on my own machine.

![](flaeche_hobeln_wege.png)

## Fixed after your reports
- **After a tool change X/Y first, then Z** – now also on machines without a tool change point (issue 6). Before, Z could go down first.
- A minus sign can be entered in the zero point offset (issue 9).
- The stock box is visible in the assistant, also in FreeCAD 1.1.4 (issue 10).
- Double-clicking an operation no longer crashes (FreeCAD 26.3 on Windows).

Thanks for reporting – that is how I find the bugs that do not show up on my own parts.

## Also
- Groove as wide as the cutter: the assistant asks “How should the groove be made?” – with the matching cutter in depth steps, or pre-milled with a smaller one if the groove has a fit. Before measuring, a spring pass runs at full depth.
- Finishing after a groove: the walls are now finished after the groove, not before it.
- The forward and back deburring tool counts as a chamfer cutter everywhere.
