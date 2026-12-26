# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 51985387443, commit 6e403614 | `eae63bb6cdc2da163ccabf26bd98bb2240ba5c89bf5872509ae3b961146f4ffd` |
| `windows-x86_64/cam-kernel.exe` | run 51985387443, commit 6e403614 | `be2cc78e80a210194bcd29e2bd8caedd9651bbf59c172db92a864c3ca1b943eb` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
