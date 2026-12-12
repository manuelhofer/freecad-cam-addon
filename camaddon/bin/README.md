# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 48965352334, commit 96dacf91 | `60a02fc0681e9c1de705b8d33b1d0d1e8dea000061f598cd28d137787a7993a4` |
| `windows-x86_64/cam-kernel.exe` | run 48965352334, commit 96dacf91 | `0c617612ed415c6554b2aa55e7e3fa7190b4f0c425c0945f9c395545adbf906d` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
