# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46234291817, commit 74ce212b | `a393117f58cb9de85955cd77383ded26809f235fb9bd24a60cfde3ce00362654` |
| `windows-x86_64/cam-kernel.exe` | run 46234291817, commit 74ce212b | `9ebd5bc4c28518fd6dcc29a347b194f5d6db5810e02631024dd39b97c4e756ee` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
