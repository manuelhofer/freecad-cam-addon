# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46239284206, commit c7112727 | `70cfcc07badd1e7333bf1e73a0d73f46c5de388d7da33c01bd4f3155653c8f67` |
| `windows-x86_64/cam-kernel.exe` | run 46239284206, commit c7112727 | `78f078f2709cc04cf23d0d58a8743427730d09c8815472c48021820a266b9a5a` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
