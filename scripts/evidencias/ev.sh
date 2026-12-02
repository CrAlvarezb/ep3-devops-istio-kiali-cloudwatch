#!/usr/bin/env bash
# Uso: ev.sh <nombre> "<titulo>" "<comando1>" ["<comando2>" ...]
# Ejecuta cada comando, guarda "$ comando + salida" en docs/evidencias/<nombre>.txt
# y genera la captura docs/capturas/<nombre>.png
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; source "$ROOT/scripts/env.sh"; cd "$ROOT"
name="$1"; title="$2"; shift 2
out="docs/evidencias/$name.txt"; : > "$out"
for c in "$@"; do
  echo "\$ $c" >> "$out"
  bash -c "source scripts/env.sh; $c" >> "$out" 2>&1
  echo >> "$out"
done
cat "$out"
python -I scripts/evidencias/captura.py term "docs/capturas/$name.png" "$title" "$out"
