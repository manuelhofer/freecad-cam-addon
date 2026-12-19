# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 50416850803, commit 7a603e4e | `09a0f57056d50411daee3707d0aeda1dbe116a0b8a8f8b06fc31112353fe196e` |
| `windows-x86_64/cam-kernel.exe` | run 50416850803, commit 7a603e4e | `a58a598ff45de2f9709601c581aee4877529a293e162fef48ab6303e6c751773` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
