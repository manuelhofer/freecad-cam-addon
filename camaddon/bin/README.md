# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 50493365115, commit 95e6b1e7 | `1b68f222bca9b2d1317a358ac14add76ba39fe0a8b988e934da715c58fc8e5a2` |
| `windows-x86_64/cam-kernel.exe` | run 50493365115, commit 95e6b1e7 | `08b14827923c687e57991e0d21480b05464d11a223fbcce97915f83b6cb3c85e` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
