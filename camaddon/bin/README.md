# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46219703154, commit 5cdaa0f1 | `a10c63544732bc0e3eaa72f8639cfe2875379e929abc28a65ed8e323065f0ac5` |
| `windows-x86_64/cam-kernel.exe` | run 46219703154, commit 5cdaa0f1 | `ec1c4f3f66da07ecffb46cbbff6ff643d6b49eec022f01a8a073fb36e864bc0d` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
