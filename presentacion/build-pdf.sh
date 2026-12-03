#!/usr/bin/env bash
set -euo pipefail

# Genera presentacion.pdf con la imagen oficial de marp-cli.
# Uso: ./presentacion/build-pdf.sh
# Override opcional: MARP_IMAGE=marpteam/marp-cli:latest ./presentacion/build-pdf.sh

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
cd "$SCRIPT_DIR"

echo $SCRIPT_DIR

MARP_IMAGE="${MARP_IMAGE:-marpteam/marp-cli:latest}"
INPUT="presentacion.md"
THEME="securetia.css"
OUTPUT="presentacion.pdf"

command -v docker >/dev/null 2>&1 || {
    echo "Error: docker no está instalado o no está en el PATH." >&2
    exit 1
}
[ -f "$INPUT" ] || { echo "Error: no existe $SCRIPT_DIR/$INPUT" >&2; exit 1; }
[ -f "$THEME" ] || { echo "Error: no existe $SCRIPT_DIR/$THEME" >&2; exit 1; }

# La imagen corre como root y su entrypoint baja a UID 1000 (usuario marp).
# Con un usuario de host UID 1000, el PDF queda a tu nombre. En otros casos
# el archivo se crea igual en este directorio y se puede leer o borrar.
rm -f "$OUTPUT"

docker run --rm --init \
    -e MARP_USER="$(id -u):$(id -g)" \
    --volume "$SCRIPT_DIR:/home/marp/app/" \
    --workdir /home/marp/app/ \
    --env LANG=C.UTF-8 \
    "$MARP_IMAGE" \
    "$INPUT" \
    --pdf \
    --allow-local-files \
    --theme-set "$THEME" \
    --output "$OUTPUT" \

echo "PDF generado: $SCRIPT_DIR/$OUTPUT ($(du -h "$OUTPUT" | cut -f1))"
