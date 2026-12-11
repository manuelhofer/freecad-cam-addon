# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 48861191561, commit 176a8cac | `f9fde580bfd0458b7845eab4e7061db68645f7ec48dbc73a251fa578eff9f914` |
| `windows-x86_64/cam-kernel.exe` | run 48861191561, commit 176a8cac | `0383f6628d1c991995ae296e5fd2f62381b1b5edd74bf5381665abaf1bdf9f4d` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
