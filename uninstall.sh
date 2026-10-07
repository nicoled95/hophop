#!/usr/bin/env bash
# Copyright (C) 2026 @nicoled95
# SPDX-License-Identifier: GPL-3.0-or-later
# Este archivo es parte de hophop. Ver LICENSE para los términos de la licencia.

# Desinstalador de hophop.
#
# Qué hace:
#   1. Desinstala hophop de pipx (el comando `hophop` y su entorno virtual),
#      o borra el binario de release de ~/.local/bin/hophop si se instaló así.
#   2. Pregunta si borrar la configuración (~/.config/hophop/), que tiene tus
#      servidores y contraseñas. Por defecto la conserva.
#   3. Borra los archivos generados en la carpeta del proyecto (build/,
#      *.egg-info, __pycache__/).
#
# No desinstala sshpass ni pipx: son herramientas del sistema que pueden usar
# otros programas.
#
# Opciones:
#   --purge        Borra también la configuración, sin preguntar.
#   --keep-config  Conserva la configuración, sin preguntar.
#   -h, --help     Muestra esta ayuda.

set -euo pipefail

CONFIG_DIR="$HOME/.config/hophop"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

ok()   { echo "✓ $*"; }
info() { echo "→ $*"; }
warn() { echo "⚠ $*"; }
fail() { echo "✗ $*" >&2; exit 1; }

usage() {
  sed -n '/^# Desinstalador/,/^$/p' "$0" | sed 's/^# \{0,1\}//'
}

CONFIG_MODE="ask"
for arg in "$@"; do
  case "$arg" in
    --purge)       CONFIG_MODE="delete" ;;
    --keep-config) CONFIG_MODE="keep" ;;
    -h|--help)     usage; exit 0 ;;
    *)             usage; echo; fail "Opción desconocida: $arg" ;;
  esac
done

echo "=== hophop — Desinstalación ==="
echo

# ─── 1. pipx ─────────────────────────────────────────────────────────────────
# Mismo criterio que install.sh: `python3 -m pipx` toma el pipx de ~/.local
# aunque el de apt esté antes en el PATH. Si no está, se prueba con `pipx`.
if python3 -m pipx --version >/dev/null 2>&1; then
  PIPX=(python3 -m pipx)
elif command -v pipx >/dev/null 2>&1; then
  PIPX=(pipx)
else
  PIPX=()
fi

if [ "${#PIPX[@]}" -eq 0 ]; then
  warn "No se encontró pipx: no hay instalación de hophop que quitar."
elif "${PIPX[@]}" list --short 2>/dev/null | grep -q "^hophop "; then
  info "Desinstalando hophop..."
  "${PIPX[@]}" uninstall hophop >/dev/null
  ok "hophop desinstalado (comando y entorno virtual de pipx)"
else
  ok "hophop no estaba instalado con pipx"
fi

# Binario de un release (no es de pipx): pipx deja un symlink en
# ~/.local/bin, el binario descargado es un archivo normal.
STANDALONE="$HOME/.local/bin/hophop"
if [ -f "$STANDALONE" ] && [ ! -L "$STANDALONE" ]; then
  rm -f "$STANDALONE"
  ok "Binario de release borrado ($STANDALONE)"
fi

# ─── 2. Configuración ────────────────────────────────────────────────────────
if [ -d "$CONFIG_DIR" ]; then
  if [ "$CONFIG_MODE" = "ask" ]; then
    if [ -t 0 ]; then
      echo
      echo "  La configuración en $CONFIG_DIR tiene tus servidores y contraseñas."
      read -r -p "  ¿Borrarla? [s/N] " answer
      case "$answer" in
        [sSyY]*) CONFIG_MODE="delete" ;;
        *)       CONFIG_MODE="keep" ;;
      esac
    else
      # Sin terminal (por ejemplo, desde otro script) nunca se borra sin --purge.
      CONFIG_MODE="keep"
    fi
  fi

  if [ "$CONFIG_MODE" = "delete" ]; then
    rm -rf "$CONFIG_DIR"
    ok "Configuración borrada ($CONFIG_DIR)"
  else
    ok "Configuración conservada en $CONFIG_DIR"
    echo "  Si reinstalás hophop, la vuelve a usar tal cual."
  fi
else
  ok "No había configuración en $CONFIG_DIR"
fi

# ─── 3. Archivos generados en el proyecto ────────────────────────────────────
if [ -f "$SCRIPT_DIR/pyproject.toml" ]; then
  rm -rf "$SCRIPT_DIR/build" "$SCRIPT_DIR"/*.egg-info "$SCRIPT_DIR/ssh_facility/__pycache__"
  ok "Archivos generados borrados de $SCRIPT_DIR"
fi

# ─── Restos que no se tocan ──────────────────────────────────────────────────
LEFTOVERS=()
[ -d "$SCRIPT_DIR/.venv" ] && LEFTOVERS+=("$SCRIPT_DIR/.venv/  (entorno de desarrollo o instalación anterior)")
[ -f "$SCRIPT_DIR/ssf" ] && LEFTOVERS+=("$SCRIPT_DIR/ssf  (lanzador de la instalación anterior)")
[ -f "$SCRIPT_DIR/config.yaml" ] && LEFTOVERS+=("$SCRIPT_DIR/config.yaml  (config de la instalación anterior)")
[ -d "$HOME/.ssh_facility" ] && LEFTOVERS+=("$HOME/.ssh_facility/  (vault cifrado de una versión anterior)")
if [ "${#LEFTOVERS[@]}" -gt 0 ]; then
  echo
  warn "Estos archivos no los borra el desinstalador; revisalos y borralos a mano si no los necesitás:"
  for f in "${LEFTOVERS[@]}"; do echo "    $f"; done
fi

echo
echo "=== Desinstalación completa ==="
echo
echo "  sshpass y pipx quedan instalados. Para quitarlos también:"
echo "    sudo apt remove sshpass"
echo "    python3 -m pip uninstall pipx   (o: sudo apt remove pipx)"
echo
echo "  La carpeta del proyecto ($SCRIPT_DIR) no se toca."
echo "  Para volver a instalar: ./install.sh"
echo
