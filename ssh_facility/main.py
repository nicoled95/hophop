#!/usr/bin/env python3
# Copyright (C) 2026 @nicoled95
# SPDX-License-Identifier: GPL-3.0-or-later
# Este archivo es parte de hophop. Ver LICENSE para los términos de la licencia.

"""hophop — Gestor de servidores SSH con soporte Docker.

Punto de entrada del comando ``hophop`` (declarado en ``pyproject.toml``).
Antes de abrir la TUI valida el config, para que los problemas se vean en la
terminal con un mensaje claro en vez de dentro de la interfaz.
"""

import sys

from ssh_facility.app import HophopApp
from ssh_facility.config import ConfigError, ConfigNotFound, create_default_config, load_config


def main() -> None:
    """Valida el config y abre la TUI.

    - Si el config no existe, lo crea con una plantilla comentada, avisa
      dónde quedó y sale con código 1.
    - Si el config tiene errores, los muestra y sale con código 1.
    - Si está bien, abre la TUI pasándole el config ya cargado, para que no
      lo vuelva a leer.
    """
    try:
        config = load_config()
    except ConfigNotFound:
        path = create_default_config()
        print(f"\n⚙ Configuración creada en: {path}")
        print("  Completá el archivo con tus servidores antes de iniciar hophop.\n")
        sys.exit(1)
    except ConfigError as e:
        print(f"\n✗ {e}\n", file=sys.stderr)
        print("  Corregí el archivo y volvé a ejecutar hophop.\n", file=sys.stderr)
        sys.exit(1)

    app = HophopApp(config)
    app.run()


if __name__ == "__main__":
    main()
