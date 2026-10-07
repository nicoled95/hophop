#!/usr/bin/env bash
# Copyright (C) 2026 @nicoled95
# SPDX-License-Identifier: GPL-3.0-or-later
# Este archivo es parte de hophop. Ver LICENSE para los términos de la licencia.

# Genera los archivos de un release de hophop en dist/.
#
# Qué genera:
#   dist/hophop-linux-<arch>               binario único (PyInstaller). No necesita
#                                          Python ni pipx en la máquina destino.
#   dist/hophop-<versión>-py3-none-any.whl wheel para instalar con pipx.
#   dist/SHA256SUMS                        checksums para verificar las descargas.
#
# Usa un entorno virtual propio (.venv-build/) que reutiliza entre corridas.
# Lo usa también el workflow de GitHub Actions (.github/workflows/release.yml).
#
# Uso:
#   ./build.sh           genera todo en dist/ (borra lo que hubiera)
#   ./build.sh --clean   además recrea .venv-build/ desde cero
#   ./build.sh -h        muestra esta ayuda
#
# El binario depende de la versión de glibc del sistema donde se compila:
# funciona en esa versión de Linux y en las más nuevas, no en las más viejas.
# Por eso los releases se compilan en Ubuntu 22.04 (ver el workflow).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VENV=".venv-build"
WORK="build/pyinstaller"

ok()   { echo "✓ $*"; }
info() { echo "→ $*"; }
fail() { echo "✗ $*" >&2; exit 1; }

usage() { sed -n '/^# Genera/,/^$/p' "$0" | sed 's/^# \{0,1\}//'; }

CLEAN=0
for arg in "$@"; do
  case "$arg" in
    --clean)   CLEAN=1 ;;
    -h|--help) usage; exit 0 ;;
    *)         usage; echo; fail "Opción desconocida: $arg" ;;
  esac
done

VERSION="$(python3 -c 'import re,pathlib; print(re.search(r"__version__\s*=\s*\"(.+?)\"", pathlib.Path("ssh_facility/__init__.py").read_text()).group(1))')"
case "$(uname -m)" in
  x86_64|amd64)  ARCH="x86_64" ;;
  aarch64|arm64) ARCH="arm64" ;;
  *)             ARCH="$(uname -m)" ;;
esac
BINARY="hophop-linux-$ARCH"

echo "=== hophop $VERSION — Build ($ARCH) ==="
echo

# ─── Entorno de build ────────────────────────────────────────────────────────
python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" \
  || fail "Se requiere Python 3.10 o superior para compilar."
python3 -c "import venv, ensurepip" 2>/dev/null \
  || fail "Falta el módulo venv. En Ubuntu/Debian: sudo apt install python3-venv"

if [ "$CLEAN" -eq 1 ] && [ -d "$VENV" ]; then
  info "Borrando $VENV/..."
  rm -rf "$VENV"
fi
if [ ! -x "$VENV/bin/python" ]; then
  info "Creando entorno de build en $VENV/..."
  python3 -m venv "$VENV"
fi
info "Instalando hophop y PyInstaller en el entorno de build..."
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet --upgrade . pyinstaller
ok "Entorno listo ($("$VENV/bin/pyinstaller" --version | sed 's/^/PyInstaller /'))"

# ─── Limpieza ────────────────────────────────────────────────────────────────
rm -rf dist "$WORK" ./*.egg-info
mkdir -p dist

# ─── Wheel ───────────────────────────────────────────────────────────────────
info "Generando wheel..."
"$VENV/bin/pip" wheel --quiet --no-deps --wheel-dir dist .
ok "$(cd dist && ls ./*.whl | sed 's|^\./||')"

# ─── Binario ─────────────────────────────────────────────────────────────────
# --collect-all textual: Textual carga archivos que no son código (CSS, datos),
# que PyInstaller no detecta solo. --add-data: la plantilla del config, que
# hophop copia a ~/.config/hophop/ en el primer arranque. El .spec se genera dentro de build/ para no
# ensuciar la raíz del proyecto.
info "Generando binario con PyInstaller (tarda un par de minutos)..."
"$VENV/bin/pyinstaller" \
  --onefile \
  --name hophop \
  --collect-all textual \
  --add-data "$SCRIPT_DIR/ssh_facility/config.example.yaml:ssh_facility" \
  --noconfirm \
  --clean \
  --log-level ERROR \
  --distpath "$WORK/dist" \
  --workpath "$WORK/work" \
  --specpath "$WORK" \
  "$SCRIPT_DIR/run.py"
mv "$WORK/dist/hophop" "dist/$BINARY"
chmod +x "dist/$BINARY"

# ─── Verificación ────────────────────────────────────────────────────────────
GOT="$("dist/$BINARY" --version 2>&1 || true)"
[ "$GOT" = "hophop $VERSION" ] \
  || fail "El binario no respondió bien a --version (esperado: 'hophop $VERSION', obtenido: '$GOT')."
ok "$BINARY ($(du -h "dist/$BINARY" | cut -f1)) — responde: $GOT"

# Primer arranque en un HOME vacío: tiene que crear el config con la plantilla.
TMP_HOME="$(mktemp -d)"
HOME="$TMP_HOME" "dist/$BINARY" >/dev/null 2>&1 || true
if cmp -s "$TMP_HOME/.config/hophop/config.yaml" ssh_facility/config.example.yaml; then
  ok "Primer arranque: crea el config con los servidores de ejemplo"
  rm -rf "$TMP_HOME"
else
  rm -rf "$TMP_HOME"
  fail "El binario no creó el config a partir de config.example.yaml (¿falta la plantilla en el binario?)."
fi

# Restos del build del paquete que no hacen falta (dist/ y build/ quedan).
rm -rf ./*.egg-info

# ─── Checksums ───────────────────────────────────────────────────────────────
(cd dist && sha256sum -- * > SHA256SUMS)
ok "SHA256SUMS"

echo
echo "=== Build completo ==="
echo
ls -1 dist | sed 's/^/  dist\//'
echo
echo "  Probalo antes de publicar:  ./dist/$BINARY"
echo "  Para publicar un release, ver la sección \"Releases\" del README."
echo
