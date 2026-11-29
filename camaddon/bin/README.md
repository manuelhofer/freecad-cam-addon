# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46255728065, commit d18cb162 | `063f19d5670c5c41082b879e4fef3af7ad13b8330848f8351687874625d04933` |
| `windows-x86_64/cam-kernel.exe` | run 46255728065, commit d18cb162 | `5caf3d3cdcbac69b9ca17347bd73ce1a71ebff89a9804ccaad7ce40c5fde5617` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
