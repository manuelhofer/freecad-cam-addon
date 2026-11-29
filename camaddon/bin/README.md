# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46219139180, commit e2fea5f0 | `dbb8848b9d79526ea596f5af79fc25444676fd4f7ecd09890d465a9fe7bc8ce0` |
| `windows-x86_64/cam-kernel.exe` | run 46219139180, commit e2fea5f0 | `a4499a0783bd34bf07fef6bfa0af806fb30e1f88e0458d2c9b5d1da043f4fd45` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
