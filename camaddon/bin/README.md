# Shipped builds of cam-kernel

The compute kernel of the addon (source: `kernel/`, reasons: `kernel/README.md`), ready to
run – nobody has to build anything. `camaddon/kern.py` picks the folder for the running
system; where there is none, the addon computes in Python as before.

These files are not built on a developer's machine. They are the artifacts of the public
CI job `.github/workflows/kernel.yml`, copied here unchanged:

| File | Built by | SHA-256 |
|---|---|---|
| `linux-x86_64/cam-kernel` | run 46224408247, commit 59c6afcc | `e2f475255421c5ebd90fa586d55b9cb6ad8c9e8603a02a5d78cce2b3aaa8fc5d` |
| `windows-x86_64/cam-kernel.exe` | run 46224408247, commit 59c6afcc | `2379f294b287433b42635e03f61650ee1f89c3c7cb29e0e26c27e5f5139dc319` |

To update them after a change in `kernel/`: wait for the CI run of that commit, then
`gh run download <run> -D <folder>`, copy both files here and update this table.
