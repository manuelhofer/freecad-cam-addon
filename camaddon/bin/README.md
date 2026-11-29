# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46231450078, commit b6a6bc01 | `47cb541529338c0ae7f9fd99682bd7dcdea18ffb447e20e02a93f7207582029f` |
| `windows-x86_64/cam-kernel.exe` | run 46231450078, commit b6a6bc01 | `c409b50447328358d18b660dbfc60330697efc6d406227537a3ecade3d795078` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
