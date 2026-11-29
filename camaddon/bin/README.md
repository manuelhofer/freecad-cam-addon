# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46221024147, commit 57d3754f | `c5f4d3f42c51f1b079387b6330b0e9756202b4d3cc1337098993657e2c61f962` |
| `windows-x86_64/cam-kernel.exe` | run 46221024147, commit 57d3754f | `b6cb37b3e9f0cea66677f62af895179c6c4439e68bbd88f555f5c3e5f348fe51` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
