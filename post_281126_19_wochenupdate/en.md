# Weekly update: cutting along slopes, every toolpath seen with a machinist's eye, round-bottom grooves, deburring cross holes on turned parts (0.412.0)

*2026-11-28*

Current version 0.412.0 (“Check for updates” offers it). A full week: a lot of work on the toolpaths themselves, a safety bug in the program output fixed, and a task from the forum made possible.

## Cutting along slopes instead of Z levels
A bar with a sloped ridge, chamfers and fillets running lengthwise: until now the add-on proposed 3D roughing in horizontal levels – laps around the part, 46 retracts. Nobody mills it that way. It now recognises when everything selected runs straight in one direction and makes **straight passes along the slope** (X and Z together), as a U in climb milling around the ends, first coarse in depth steps parallel to the surface, then fine. With a bull-nose cutter in the magazine (Ø 12 R 3) it uses that.

- “Propose everything” creates one operation for this instead of roughing plus finishing. The box “Cut along, in depth steps” is ticked by default; unticked you get the old way.
- For open slopes the “Roughing” step now asks: nice (parallel passes), quick (chamfer cutter, if the angle fits) or clamp tilted – each with a picture and a time.

![](schraege_vorher_nachher.png)

![](schraege_entlang.png)

## Every toolpath seen with a machinist's eye
So far toolpaths were checked by numbers: is stock left, does anything collide, how long does it take. That is not enough – a path can pass all of that and still retract needlessly, go back and forth or cut air. New is a fixed **review**: per operation a picture from the top, front and side plus figures (needless retracts, feed in air, fast moves in material, back-and-forth, conventional milling, plunging straight into solid). It ran over 46 jobs; what it found is fixed:

- **Safety:** when clearing, the last ring could run through material at the free feed rate (68 mm through 1.5 mm of stock at 20 mm depth) – only when the free moves were computed on several cores. Fixed.
- **Milling holes** did not know what had been cleared before: counterbore and hole below went through the air twice, and the cutter retracted between levels. On a clamping plate: feed in air 672 → 26 mm, needless retracts 7 → 0, 3.0 → 2.2 min.
- Instead of retracting over the part, the cutter goes around the stock on the outside where that is free; plunging beside the stock runs fast and ends 2 mm above the material.
- Face milling uses the face mill if there is one (before, a Ø 12 faced in 110 passes).

![](bohrung_vorher.png)

![](bohrung_nachher.png)

Each of these changes was checked by a second, independent agent with its own calculation. It found three bugs the rework itself had introduced (a rapid into a boss, a plunge without clearance) – fixed before they went out.

## Round-bottom grooves
A groove with a round bottom: the assistant asks “How should the groove be made?” – parallel passes from above with a ball smaller than the groove (level by level lengthwise, then fine), one pass with a ball of exactly the groove radius (an end mill roughs first; without roughing only if the cutter is allowed to slot), or lay the part on its side. If the tool is missing, a button creates it.

![](kehlnut_frage.png)

## Deburring cross holes on a turned part (C and Y)
Someone asked in the German FreeCAD forum how to deburr radial holes on a turned part with a ball cutter, outside and inside – the answer was that FreeCAD has no simple way. Now it works under “Deburr all around”: the C axis stands still per hole, X, Y and Z run around the rim (a saddle curve).

- Outside: ball, chamfer cutter (width adjustable), corner-rounding cutter (its profile radius), or a radius the ball mills in several laps.
- Inside, through the hole from below: ball on a neck (lollipop) or a cutter that cuts backwards.
- New tool type **front and back deburring cutter** (double cone): outside and inside with one tool in one operation.
- If the chamfer is already modelled, the chamfer is made as wide as in the model.

On the part from the forum (tube Ø 40 / Ø 26, six holes Ø 6, chamfer 0.1) a Ø 5 deburring cutter runs all twelve rims. Not run on a machine yet.

![](querbohrung_bahn.png)

![](entgrater.png)

## Program: after the tool change X/Y first, then Z
A user reported (thank you!) that after the tool change Z went down to just above the part first and only then X/Y moved – across clamps and measuring devices. That was a real safety bug and is fixed for all controllers (when the machine has a tool change point with Z in machine coordinates; without one the program cannot know where Z is). Important to know: so far no program has been confirmed on a real machine – everything is traced on the computer. A thorough check of every controller against its manual is under way.

## Also
- Holes as in the shop: holes with a matching drill in the magazine are drilled; the rest is milled, each hole size with its own cutter (a flange: 16:24 → 6:10 min). Box “Fit – pre-drill, then mill”, on the outer wall “Fit – rough first”.
- Milling round threads on the lathe (pitch 5: the round in steps, edges with a corner-rounding cutter or a ball).
- Planing seal grooves on the lathe (main spindle and driven tool as C axes).
- Tilted hole on a 3-axis mill: pre-drill, rough, finish with a tool that reaches under the edge.
- Tube in a chuck on the rotary table, set up untilted under TRAORI / M128 / FUNCTION TCPM.
- Chamfer cutter with free angle, flat tip and insert corner radius (adjustable chamfer cutters).
- Step 1: the chosen fixture appears around the part immediately. In every cutter list: “Another cutter …”.
- 35 fixes from playing through about 40 everyday parts (re-clamping, ring groove, engraving, starter set per material …).
- The 4-axis assistant no longer freezes on large parts (43.5 → 0.4 s when opening).
