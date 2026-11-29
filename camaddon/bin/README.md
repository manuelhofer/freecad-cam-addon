# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46240306959, commit 02feed03 | `3954efa9a2cdcd0db1dc96ec4eab1401974372038cba05f0b0581483541c1c5a` |
| `windows-x86_64/cam-kernel.exe` | run 46240306959, commit 02feed03 | `5a462a40ca78f91bbf812e5f7ed6150d1bda031ad5f6125e8133334fcd259363` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
