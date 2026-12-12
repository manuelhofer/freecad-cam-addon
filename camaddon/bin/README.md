# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 48944534450, commit cdf9eb57 | `56b0efe2360c5090f83a1a79f39f895ac247f30256d9ca209edb2b7dce16c5a4` |
| `windows-x86_64/cam-kernel.exe` | run 48944534450, commit cdf9eb57 | `df0ad4cddebc0c8e75620c829b741468c8037602f1026e5d536fcf7e14bbd0cc` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
