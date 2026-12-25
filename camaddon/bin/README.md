# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 51858141571, commit aae63e12 | `504f0982804df03554cebbdc134b0ac2967a48719ec2c09f1290bc465a0c8ad2` |
| `windows-x86_64/cam-kernel.exe` | run 51858141571, commit aae63e12 | `f40ba95daa26dce478a34592bd2ee0416683b6c239ab929f0ea1e1ce20fbfbf7` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
