# Weekly update: CAM Guide and workshop as beta, coolant per tool, slopes with a flat end mill, computing on Windows (0.455.0)

*2026-12-13*

Current version 0.455.0 (“Check for updates” offers it).

**If you find a bug or need something: please open an issue** – https://github.com/manuelhofer/freecad-cam-addon/issues (“New issue”). German or English, both are fine. A screenshot or the file helps most.

## New as beta: CAM Guide, workshop and a small window per operation
Only visible with the checkbox “Show beta functions” (Preferences → CAM add-on). Without it, everything stays as it was.

- **CAM Guide:** a side panel with four steps – part, milling, check, NC. Each step has a picture and one main button. Below, all operations with tool and time; one click shows only that toolpath on the part.
- **Workshop:** tools, holders, magazines, fixtures, machines and materials as pages of one window. The “Check” page lists what is still missing (tool without holder, without cutting data, without measured length) and jumps there on double-click.
- **Double-clicking an operation** opens a small window with just its numbers; “Edit in the wizard …” leads on as usual.

I will only know whether this is pleasant to use once someone uses it – feedback is welcome.

![](beta_begleiter.png)

![](beta_werkstatt_pruefung.png)

## Coolant per tool (issue 12)
- Every tool in the job has a coolant mode: none, flood, through-spindle, air blast or mist. The default is flood – also without a magazine. If you have a magazine, you set it there per pocket (column “Coolant”).
- You can choose it in the “Tool loading” window and in the wizard next to the cutter.
- Which command each coolant mode writes into the program is set in “Write program”. The setup sheet names the coolant mode.
- Fixed: M8 appeared twice in the program (once from the add-on, once from FreeCAD's toolpath). At the end of the program M9 now comes only once; a measuring stop switches coolant off once and does not start the spindle.

![](kuehlung_je_werkzeug.png)

## After a tool change first X/Y, then Z – for real now (issue 6)
The fix from the last update did not take effect in real jobs, only in my test cases. It is now checked on all examples and in every controller. Thanks for the file – without it I would not have found this.

## Slopes with a flat end mill
If no ball or bull-nose cutter is available, a slope is now done with the flat end mill in two steps: rough in Z levels first, then finish line by line – with steps of up to 0.1 mm. Before, finishing planned only two lines at the top of the ridge and the slope was left standing.

- On the test part: 3.8 min roughing + 38 min finishing.
- With a bull-nose cutter Ø 12 R 3 it is one pass in 10 min, as before. A ball or bull-nose cutter gives a smoother surface and is faster – the wizard has a button to create a Ø 12 ball cutter.
- The checkbox “Cut along, in depth steps” stays available as a choice.

![](schraege_schaftfraeser.png)

## Computing: faster, and improved on Windows
- The compute kernel now handles 32 calculations instead of 17. Examples: simultaneous planning on my free-form part takes 84 instead of 95 s; parts of it that used to take 16 s now take 0.13 s in the kernel. In 3D roughing one step is five times faster (11 → 2 s).
- **Windows:** On my own Windows computer FreeCAD ran at only 25 % CPU and everything took long. Found: on Windows the worker processes were only polled every 30 ms and were often idle. Now they wake the add-on as soon as they are done.
- New: menu CAM-Addon → **“Check computing …”** measures briefly and shows a report to copy. I have not yet seen it run on Windows myself – **if you use Windows, please send the report as an issue**, that helps me a lot.

## Also
- Planing: the blade turns at most 0.5° per block – so it no longer dips into the groove wall in tight bends.
- In the magazines, the columns “Coolant” and “Holder” are readable again.
