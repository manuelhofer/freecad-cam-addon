# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46218244189, commit efa969ae | `86098833ede5e1fd15a2c9106f401b3fdd9da1b36b1ad17241d40d86e4a1196f` |
| `windows-x86_64/cam-kernel.exe` | run 46218244189, commit efa969ae | `fdfbd14db21ba28ee83fb4fcae54def60d1694411e702d4502aea5d05d6af493` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
