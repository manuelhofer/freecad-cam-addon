# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46232026787, commit 84fb748e | `fda6c1755716ba5e20118f29e2d53ff46e7dc63a97cb08917a3f7898a4e39f9c` |
| `windows-x86_64/cam-kernel.exe` | run 46232026787, commit 84fb748e | `4babe7c14c829f9d25d487c89d577e0b1968e07e02137ef3cae9dd63fa4c9eec` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
