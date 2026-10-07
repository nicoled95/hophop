#!/usr/bin/env python3
# Copyright (C) 2026 @nicoled95
# SPDX-License-Identifier: GPL-3.0-or-later
# Este archivo es parte de hophop. Ver LICENSE para los términos de la licencia.

"""hophop — Gestor de servidores SSH con soporte Docker.

Punto de entrada del comando ``hophop`` (declarado en ``pyproject.toml``).
Antes de abrir la TUI valida el config, para que los problemas se vean en la
terminal con un mensaje claro en vez de dentro de la interfaz.
"""

import argparse
import sys

from ssh_facility import __version__
from ssh_facility.config import ConfigError, ConfigNotFound, CONFIG_FILE, create_default_config, load_config


def _parse_args() -> argparse.Namespace:
    """Procesa los argumentos de línea de comandos.

    hophop no necesita argumentos para funcionar; solo acepta ``--version``
    (usado también por ``build.sh`` para verificar el binario) y ``--help``.
    """
    parser = argparse.ArgumentParser(
        prog="hophop",
        description="TUI para gestionar conexiones SSH a servidores agrupados, con menú Docker.",
        epilog=f"Configuración: {CONFIG_FILE}",
    )
    parser.add_argument(
        "-V", "--version", action="version", version=f"hophop {__version__}",
        help="muestra la versión y sale",
    )
    return parser.parse_args()


def main() -> None:
    """Valida el config y abre la TUI.

    - ``--version`` / ``--help`` responden y salen sin tocar el config.
    - Si el config no existe, lo crea a partir de ``config.example.yaml``
      (con servidores de ejemplo), avisa dónde quedó y sale con código 1.
    - Si el config tiene errores, los muestra y sale con código 1.
    - Si está bien, abre la TUI pasándole el config ya cargado, para que no
      lo vuelva a leer.

    La TUI se importa recién acá para que ``--version`` y ``--help``
    respondan sin cargar Textual.
    """
    _parse_args()
    try:
        config = load_config()
    except ConfigNotFound:
        path = create_default_config()
        print(f"\n⚙ Configuración creada en: {path}")
        print("  Tiene servidores de ejemplo: reemplazalos por los tuyos y volvé a ejecutar hophop.\n")
        sys.exit(1)
    except ConfigError as e:
        print(f"\n✗ {e}\n", file=sys.stderr)
        print("  Corregí el archivo y volvé a ejecutar hophop.\n", file=sys.stderr)
        sys.exit(1)

    from ssh_facility.app import HophopApp

    app = HophopApp(config)
    app.run()


if __name__ == "__main__":
    main()
