# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 48869724217, commit 87cf60e1 | `ec22ecc85a9d3f1338d0bb78a4e2b5abac5978e9b86ba710c006c1179858b608` |
| `windows-x86_64/cam-kernel.exe` | run 48869724217, commit 87cf60e1 | `309cb949ed4d6741f5dea31b54bdb344d9a52a33eec3d322da936d2d2acf3d75` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
