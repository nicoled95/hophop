# Copyright (C) 2026 @nicoled95
# SPDX-License-Identifier: GPL-3.0-or-later
# Este archivo es parte de hophop. Ver LICENSE para los términos de la licencia.

"""Ejecuta hophop desde el código fuente, sin instalarlo: python3 run.py

Pasa por ``main()`` igual que el comando ``hophop``, así el config se valida
antes de abrir la TUI.
"""

from ssh_facility.main import main

main()
