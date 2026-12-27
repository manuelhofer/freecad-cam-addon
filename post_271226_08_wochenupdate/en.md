# Weekly update: holder against the stock still standing, “part changed – recalculate”, many toolpath bugs fixed, older Siemens 840D (0.477.1)

*2026-12-27*

Current version 0.477.1 (“Check for updates” offers it). About 150 changes since the last update. This week was mostly about measuring the toolpaths and the finished program again with a critical eye – and that turned up several bugs that would have cut into the part.

**Please do this after updating:** recalculate operations made with older versions before you write a program from them. This matters most for contour, rest material, chamfer, deburring, pencil, 3D finishing and everything around the 4th axis. Saved toolpaths otherwise stay as they were.

**If you find a bug or need something: please open an issue** – https://github.com/manuelhofer/freecad-cam-addon/issues (“New issue”). German or English, both are fine. A screenshot or the file helps most.

## “Check on the machine” now also sees the stock that is still standing

Until now the collision check looked at the finished part, the fixtures and the machine. A deep slot with too little stick-out counted as clear, although the holder would have run into the stock at the top.

Now material removal is taken into account, and holder, shank and neck are checked against whatever is still standing at that moment – in feed and in rapid, also on bar stock, with tilted tools and with angle heads. The message names the place, the depth and the minimum stick-out. One click sets the tool to that stick-out.

![](halter_im_rohteil_en.png)

![](pruefen_meldung.png)

*The message in the add-on (German screenshot): the holder of T1 goes 5 mm deep into stock that is still standing; 40 mm stick-out, at least 45 mm needed.*

Also new in the check:

- Rapids with a tilted tool (3+2) through standing stock are reported.
- A yellow note when a drill goes into solid material of the finished part.
- The verdict also says what was **not** checked, instead of simply being green.
- It finishes on free-form parts: on the test part only 4 % of the toolpath was checked after 100 s, now the whole toolpath is done in 23 s.

## Part changed? The add-on notices

If you changed the part after creating the operations – a deeper pocket, a thicker plate – you had toolpaths from the old state, and nothing told you. Now every operation remembers which part and stock it was calculated from. “Write program” shows a red line with the names and a **“Recalculate”** button. It updates faces, depths and holes. Whatever cannot be found again with certainty is reported, not guessed.

![](teil_geaendert.png)

*German screenshot: “Part or stock changed: 2 operations still from the old state” – with the button to recalculate.*

## Toolpaths: what is fixed

- **3D finishing** cut into the part on steep walls between two toolpath points, up to 0.23 mm on an STL part. Every move is now checked along its whole length.
- **Finishing around the circumference with Y** (4th axis) cut up to 0.72 mm into the part with the default settings. Fixed.
- **Contour** no longer plunges straight into solid material, not even in small round or square pockets. Next to islands it no longer skips a wall. If the cutter is too wide for the pocket, it says so.
- **Rest material** no longer plunges where the larger cutter never got to, and says where something is left standing.
- **Chamfer and deburring on inside edges:** the chamfer was too wide by the diameter of the cutter tip, and in narrow slots the cutter could run into the top face. Fixed.
- **Fillets with exactly the radius of the ball** (R 3 with a Ø 6 ball) were reported as “nothing to mill” and left standing. They are now finished in a single pass.
- **Forming taps** have their own core hole (M10: Ø 9.3 instead of 8.5). Before, they were treated like cutting taps.

## Toolpaths: what got faster

- **3D finishing with a ball cutter:** new checkbox “Leave out double passes” (on for new operations). On steep walls the rings are often only hundredths of a millimetre apart; whatever other rings finish anyway is dropped. On the STL part 61.6 → 55.5 min, at most 0.007 mm more left standing.
- **All-round roughing without Y:** slot by slot, instead of retracting and turning in every row. On a ring with three slots 46 → 22 min, retracts 452 → 120.
- **Roughing selected faces on the circumference:** no more passes through air. On a flat 13.1 → 7.8 min.

All times are calculated, not measured on a machine.

## Programs

- New controller **“Siemens 840D (alt)”** (“alt” = old) for machines without SINUMERIK Operate: without the commands an older 840D does not know (`CTOL`, `WORKPIECE`, `CYCLE800` with 16 values). “Siemens 840D” is unchanged.
- Tilted planes without a tilt cycle (LinuxCNC, Mach, Haas, Mazak …): the program header and the setup sheet now state where the zero point must be relative to the rotary axes. Clamping 1 mm off already means a 1.4 mm error at 90°.
- The rotary axis no longer unwinds between two all-around operations.
- Heidenhain: after a tool change and after tilting, X, Y and Z are written again; every drilling cycle belongs to its own tool.
- The feed in the job is at most what the configured machine can do – and it says so.

I have not run the new programs on a real machine yet. Please run the first part in single block.

## 4 axes made simpler

- If the document contains just one part with a clear axis of rotation, it is placed in the bar automatically.
- Time per operation and in total; after creating, you get the same summary window as elsewhere, with “Check on the machine”, “Write program” and the setup sheet.
- No more accidental second job, and shorter texts.

## Computing and memory

- The compute kernel now knows 42 calculations instead of 35. Finishing all around: twelve toolpaths in 17 instead of 51 s. 3D finishing along the surface: 3.3 instead of 12.6 s. Clearing a large plate: 27 instead of 52 s.
- “Everything from this setup” on an STL part: the window is blocked for 5 instead of 26 s, for a rotated part in an octagonal bar 10 instead of 163 s.
- Closed windows give their memory back (before, about 160 MB stayed behind each time with a large STL), and shortly after each calculation free memory goes back to the system.

## Still open

- “All-round roughing” next to a high collar: planning does not yet take into account that stock is still standing there. The check reports it now, but the toolpath is still created that way. So always use “Check on the machine” there.
- The add-on does not yet check the moves between two operations.
- I tested the changes in the FreeCAD weekly build on Linux, not all of them in the stable version 26.3 as well. I have not seen this version run on Windows – **if you use Windows:** menu CAM add-on → “Check computing …” and send the report as an issue.
