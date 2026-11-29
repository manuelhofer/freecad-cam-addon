# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46233746496, commit e0fbc7c8 | `225ff590d4800a5362b7a2c3a46834725f212b9fe93b89092082c82adad7a914` |
| `windows-x86_64/cam-kernel.exe` | run 46233746496, commit e0fbc7c8 | `d58258a9891049e60dcefeff6d2223a8a641fe792b9f46e0b01598cb6124e052` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
