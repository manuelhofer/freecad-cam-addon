# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 48950380749, commit f44261d1 | `996e8474bf3caf78905dee8cff5fafe55ff649543374a0b67d874b5e1eebb9de` |
| `windows-x86_64/cam-kernel.exe` | run 48950380749, commit f44261d1 | `53d6ee60a911d861bcca36ac9500fc675208d56c1cd06ccd1b56d904a6e983f4` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
