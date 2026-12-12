# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 48939610745, commit e128ab3e | `aa4269b6d3ef7bec6a539658c69408c26c67969400cf1cf722a5f4af87a28d07` |
| `windows-x86_64/cam-kernel.exe` | run 48939610745, commit e128ab3e | `4111dbfa333770dabafbc4badfdbc7365af5a8a399b3fdafa39613d1f61fbc99` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
