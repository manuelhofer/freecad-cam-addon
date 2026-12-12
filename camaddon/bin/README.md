# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 48914077331, commit 10239cb3 | `dd7ea8ffb36d3409421d98c6ca3dcdede42adbcd7d4be1f70097f2452b263cb8` |
| `windows-x86_64/cam-kernel.exe` | run 48914077331, commit 10239cb3 | `2fc1aeb547c8d171f3bc6c2006ac95d4dd180bee23cf72e8573570f15db3d049` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
