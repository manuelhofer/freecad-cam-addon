# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46237546921, commit 0bd30810 | `f3c5b11042d32d5125c76285f73e293ddf2b3a00287dd912bc0f99deef3ff915` |
| `windows-x86_64/cam-kernel.exe` | run 46237546921, commit 0bd30810 | `9f5f094318223ffb24a7e99f23536823c5991f2aa5d4295fe2dc8c7577e00ca3` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
