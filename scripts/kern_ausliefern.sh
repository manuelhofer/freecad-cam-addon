#!/bin/sh
# kern_ausliefern.sh [Lauf-Nummer]
# Holt die fertigen Programme des Rechenkerns (cam-kernel) aus dem GitHub-Lauf „kernel“ und legt
# sie ins Addon (camaddon/bin/…), trägt Herkunft und Prüfsummen in camaddon/bin/README.md ein und
# prüft, dass sie antworten. Ohne Nummer: der letzte Lauf – er muss grün sein und zum Commit HEAD
# gehören (sonst liegt ein Kern bei, der nicht zum Quelltext passt).
# Danach selbst: tests/test_kern.py ohne CAMADDON_KERN laufen lassen, Version heben, einchecken.
# Ablauf und Gründe: docs/rechenkern_plan.md, Abschnitt 5.
set -eu
cd "$(dirname "$0")/.."
REPO=${KERN_REPO:-manuelhofer/freecad-cam-addon}
LAUF=${1:-$(gh run list -R "$REPO" --workflow kernel.yml --limit 1 --json databaseId --jq '.[0].databaseId')}
STAND=$(gh run view "$LAUF" -R "$REPO" --json conclusion,headSha --jq '.conclusion+" "+.headSha')
case "$STAND" in
  success*) ;;
  *) echo "Lauf $LAUF ist nicht grün: $STAND" >&2; exit 1 ;;
esac
COMMIT=${STAND#success }
# Der Kern muss aus dem Quelltext stammen, der jetzt im Baum liegt.
if [ -n "$(git diff --stat "$COMMIT" HEAD -- kernel 2>/dev/null)" ]; then
  echo "kernel/ hat sich seit dem Lauf $LAUF ($COMMIT) geändert – erst pushen und den neuen Lauf abwarten." >&2
  exit 1
fi
ZIEL=${KERN_ABLAGE:-$HOME/freecad_cam/wip}/kern_bau_$LAUF
mkdir -p "$ZIEL"
[ -f "$ZIEL/cam-kernel-linux-x86_64/cam-kernel" ] || gh run download "$LAUF" -R "$REPO" -D "$ZIEL"
mkdir -p camaddon/bin/linux-x86_64 camaddon/bin/windows-x86_64
cp "$ZIEL/cam-kernel-linux-x86_64/cam-kernel" camaddon/bin/linux-x86_64/cam-kernel
chmod 755 camaddon/bin/linux-x86_64/cam-kernel
cp "$ZIEL/cam-kernel-windows-x86_64/cam-kernel.exe" camaddon/bin/windows-x86_64/cam-kernel.exe
L=$(sha256sum camaddon/bin/linux-x86_64/cam-kernel | cut -d' ' -f1)
W=$(sha256sum camaddon/bin/windows-x86_64/cam-kernel.exe | cut -d' ' -f1)
K=$(printf %s "$COMMIT" | cut -c1-8)
python3 - "$LAUF" "$K" "$L" "$W" <<'PY'
import re, sys
lauf, commit, linux, windows = sys.argv[1:]
pfad = "camaddon/bin/README.md"
text = open(pfad, encoding="utf-8").read()
text = re.sub(r"\| `linux-x86_64/cam-kernel` \|.*\n", f"| `linux-x86_64/cam-kernel` | run {lauf}, commit {commit} | `{linux}` |\n", text)
text = re.sub(r"\| `windows-x86_64/cam-kernel.exe` \|.*\n", f"| `windows-x86_64/cam-kernel.exe` | run {lauf}, commit {commit} | `{windows}` |\n", text)
open(pfad, "w", encoding="utf-8").write(text)
PY
echo "Linux:   $(camaddon/bin/linux-x86_64/cam-kernel --version), Rechnungen: $(camaddon/bin/linux-x86_64/cam-kernel --operations | tr '\n' ' ')"
if command -v wine >/dev/null 2>&1; then
  echo "Windows: $(wine camaddon/bin/windows-x86_64/cam-kernel.exe --version 2>/dev/null | tr -d '\r'), Rechnungen: $(wine camaddon/bin/windows-x86_64/cam-kernel.exe --operations 2>/dev/null | tr -d '\r' | tr '\n' ' ') (unter Wine)"
else
  echo "Windows: nicht geprüft (kein wine)"
fi
echo "Eingelegt aus Lauf $LAUF (Commit $K). Jetzt: tests/test_kern.py ohne CAMADDON_KERN, Version heben, einchecken."
