# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 48883984841, commit 559e87ea | `e923e4d72ecdcd7b0a3430b5a363caa5fdc0fb700b48655ecfb48d2ee23c412a` |
| `windows-x86_64/cam-kernel.exe` | run 48883984841, commit 559e87ea | `6646bbee3717fd5cdb004841ec1d414d7caeeea48c89e2c1f3139214f7b900eb` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
