# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46229563098, commit 1c88c8b7 | `e59220d7cf6f912049c22b00c42c31f3640b6a98e90d0e3ff3e6b1a1164b5cac` |
| `windows-x86_64/cam-kernel.exe` | run 46229563098, commit 1c88c8b7 | `bc67b38e28bcb101d3ee9696f337bc06c6b6834b0801d29ff556e29c1933f99e` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
