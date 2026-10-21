#!/usr/bin/env bash
# Copyright (C) 2026 @nicoled95
# SPDX-License-Identifier: GPL-3.0-or-later
# Este archivo es parte de hophop. Ver LICENSE para los términos de la licencia.

# Instalador de hophop.
#
# Qué hace:
#   1. Verifica Python 3.10 o superior.
#   2. Instala sshpass si falta (con apt).
#   3. Se asegura de tener un pipx que sirva (1.2 o superior). El de apt en
#      Ubuntu 22.04 (1.0.0) construye el paquete como UNKNOWN-0.0.0.
#   4. Instala (o reinstala) hophop con pipx.
#   5. Crea ~/.config/hophop/config.yaml (con servidores de ejemplo) si no
#      existe. Nunca pisa uno existente.
#
# Se puede correr las veces que haga falta: también sirve para actualizar
# hophop después de cambiar el código.
#
# Opciones:
#   --pypi       Descarga las dependencias de PyPI (https://pypi.org/simple) en
#                vez del índice configurado en pip. Sirve cuando el índice de
#                una empresa (mirror) no tiene algún paquete completo y pip
#                falla con "pip seemed to fail to build package". Solo afecta
#                esta instalación; no cambia la configuración de pip.
#   -h, --help   Muestra esta ayuda.

set -euo pipefail

PYPI_URL="https://pypi.org/simple"

PIPX_MIN="1.2"
CONFIG_DIR="$HOME/.config/hophop"
CONFIG_FILE="$CONFIG_DIR/config.yaml"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

ok()   { echo "✓ $*"; }
info() { echo "→ $*"; }
warn() { echo "⚠ $*"; }
fail() { echo "✗ $*" >&2; exit 1; }

usage() { sed -n '/^# Instalador/,/^$/p' "$0" | sed 's/^# \{0,1\}//'; }

USE_PYPI=0
for arg in "$@"; do
  case "$arg" in
    --pypi)    USE_PYPI=1 ;;
    -h|--help) usage; exit 0 ;;
    *)         usage; echo; fail "Opción desconocida: $arg" ;;
  esac
done

# sudo solo si no somos root.
if [ "$(id -u)" -eq 0 ]; then SUDO=""; else SUDO="sudo"; fi

APT_UPDATED=0
apt_install() {
  command -v apt-get >/dev/null 2>&1 || return 1
  if [ "$APT_UPDATED" -eq 0 ]; then
    $SUDO apt-get update -qq
    APT_UPDATED=1
  fi
  $SUDO apt-get install -y -qq "$@" >/dev/null
}

# Devuelve 0 si la versión $1 es >= $2 (solo compara mayor.menor).
version_ge() {
  python3 - "$1" "$2" <<'EOF'
import sys
def parse(v): return tuple(int(x) for x in (v.split(".") + ["0"])[:2])
sys.exit(0 if parse(sys.argv[1]) >= parse(sys.argv[2]) else 1)
EOF
}

# Versión de pipx que ve `python3 -m pipx`, o vacío si no hay.
pipx_version() {
  python3 -m pipx --version 2>/dev/null | head -n1 | tr -d '[:space:]' || true
}

echo "=== hophop — Instalación ==="
echo

# ─── 1. Python ───────────────────────────────────────────────────────────────
command -v python3 >/dev/null 2>&1 || fail "No se encontró python3. Instalá Python 3.10 o superior."
python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" \
  || fail "Se requiere Python 3.10 o superior (tenés $(python3 -V 2>&1))."
ok "$(python3 -V)"

# ─── 2. sshpass ──────────────────────────────────────────────────────────────
if command -v sshpass >/dev/null 2>&1; then
  ok "sshpass disponible"
else
  info "Instalando sshpass..."
  if apt_install sshpass; then
    ok "sshpass instalado"
  else
    warn "No se pudo instalar sshpass. hophop funciona igual, pero las sesiones"
    warn "interactivas con contraseña te la van a pedir por teclado."
  fi
fi

# ─── 3. pipx ─────────────────────────────────────────────────────────────────
# Se usa siempre `python3 -m pipx`: así se toma el pipx instalado con pip
# (~/.local) aunque el de apt siga instalado y esté antes en el PATH.
PIPX_VER="$(pipx_version)"
if [ -n "$PIPX_VER" ] && version_ge "$PIPX_VER" "$PIPX_MIN"; then
  ok "pipx $PIPX_VER"
else
  if [ -n "$PIPX_VER" ]; then
    info "pipx $PIPX_VER es muy viejo (hace falta $PIPX_MIN o superior). Actualizando..."
  else
    info "Instalando pipx..."
  fi

  if ! python3 -m pip --version >/dev/null 2>&1; then
    info "Instalando pip..."
    apt_install python3-pip || true
  fi

  # Primero con pip (trae la última versión). En distros con Python
  # "externally managed" (Ubuntu 23.04+, Debian 12+) pip --user falla; ahí
  # el pipx de apt ya es lo bastante nuevo.
  if ! python3 -m pip install --user --upgrade --quiet pipx 2>/dev/null; then
    apt_install pipx || true
  fi

  hash -r
  PIPX_VER="$(pipx_version)"
  if [ -z "$PIPX_VER" ] || ! version_ge "$PIPX_VER" "$PIPX_MIN"; then
    fail "No se pudo conseguir pipx $PIPX_MIN o superior (versión actual: ${PIPX_VER:-ninguna}).
  Instalalo a mano con: python3 -m pip install --user --upgrade pipx"
  fi
  ok "pipx $PIPX_VER"
fi

# ─── 4. hophop ───────────────────────────────────────────────────────────────
info "Instalando hophop..."
rm -rf build ./*.egg-info
PIPX_ARGS=(install . --force)
if [ "$USE_PYPI" -eq 1 ]; then
  info "Usando PyPI ($PYPI_URL) para las dependencias"
  PIPX_ARGS+=(--pip-args="--index-url $PYPI_URL")
fi
if ! python3 -m pipx "${PIPX_ARGS[@]}" >/dev/null; then
  echo >&2
  if [ "$USE_PYPI" -eq 0 ]; then
    fail "pipx no pudo instalar hophop (el detalle está en el log que indicó pip, arriba).
  Si el error dice \"pip seemed to fail to build package\" y usás el índice de pip
  de una empresa (mirror), probá descargar las dependencias de PyPI:
      ./install.sh --pypi
  Otra opción: instalar el binario de un release, que no usa pip."
  fi
  fail "pipx no pudo instalar hophop, ni siquiera desde PyPI. Revisá el log que indicó pip, arriba."
fi
python3 -m pipx ensurepath >/dev/null 2>&1 || true
ok "hophop $(python3 -c 'import re,pathlib; print(re.search(r"__version__\s*=\s*\"(.+?)\"", pathlib.Path("ssh_facility/__init__.py").read_text()).group(1))') instalado"

# ─── 5. Config ───────────────────────────────────────────────────────────────
CONFIG_CREATED=0
if [ -f "$CONFIG_FILE" ]; then
  ok "Config existente en $CONFIG_FILE (no se modificó)"
else
  mkdir -p "$CONFIG_DIR"
  if [ -f "config.yaml" ]; then
    # Instalaciones anteriores dejaban el config en la carpeta del proyecto.
    cp config.yaml "$CONFIG_FILE"
    ok "Config copiado desde ./config.yaml (instalación anterior) a $CONFIG_FILE"
  else
    cp ssh_facility/config.example.yaml "$CONFIG_FILE"
    CONFIG_CREATED=1
    ok "Config de ejemplo creado en $CONFIG_FILE"
  fi
fi

# ─── Restos de la instalación anterior ───────────────────────────────────────
LEFTOVERS=()
[ -d ".venv" ] && LEFTOVERS+=(".venv/")
[ -f "ssf" ] && LEFTOVERS+=("ssf")
[ -f "config.yaml" ] && LEFTOVERS+=("config.yaml")
if [ "${#LEFTOVERS[@]}" -gt 0 ]; then
  echo
  warn "Quedaron archivos de la instalación anterior que hophop ya no usa:"
  for f in "${LEFTOVERS[@]}"; do echo "    $SCRIPT_DIR/$f"; done
  warn "Podés borrarlos cuando verifiques que todo funciona."
fi

# ─── Listo ───────────────────────────────────────────────────────────────────
echo
echo "=== Instalación completa ==="
echo
if [ "$CONFIG_CREATED" -eq 1 ]; then
  echo "  1. Completá tu configuración:"
  echo "     nano $CONFIG_FILE"
  echo
  echo "  2. Iniciá hophop:"
else
  echo "  Iniciá hophop:"
fi
echo "     hophop"
echo
if ! command -v hophop >/dev/null 2>&1; then
  echo "  Si el comando no aparece, abrí una terminal nueva (pipx agregó"
  echo "  ~/.local/bin al PATH) o ejecutalo con: ~/.local/bin/hophop"
  echo
fi
