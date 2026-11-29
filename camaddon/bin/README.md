# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46230969583, commit a824ba3b | `be7f96c62501e7f34543ee4ac5a5a476cdebca82dc736f96313ec72030f6cba3` |
| `windows-x86_64/cam-kernel.exe` | run 46230969583, commit a824ba3b | `854ead36ddbe3107563d2a6056d352a441439a4c480f03a4b6a49ce540199d7d` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
