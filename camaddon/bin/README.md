# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46232913413, commit 684dd485 | `b5fbc460c8db1d6f5ab3c4f1dbfe8d238b37b0499d77e6c851e66bdc28d53270` |
| `windows-x86_64/cam-kernel.exe` | run 46232913413, commit 684dd485 | `cca238d0b220663b905ce7b57d259e6de0bcd1adfdbc7600741399edb98b61ea` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
