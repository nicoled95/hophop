# Copyright (C) 2026 @nicoled95
# SPDX-License-Identifier: GPL-3.0-or-later
# Este archivo es parte de hophop. Ver LICENSE para los términos de la licencia.

"""Carga y validación de la configuración de servidores.

El config vive en ``~/.config/hophop/config.yaml``. Este módulo lo lee, lo
valida y, si algo está mal, lanza excepciones con mensajes pensados para
mostrarle al usuario tal cual (en la terminal al arrancar, o como
notificación en la TUI al recargar con ``R``).

Flujo de errores:

- ``ConfigNotFound``: el archivo no existe. ``load_config()`` **no** lo crea;
  eso lo decide quien llama (``main.py`` lo crea con ``create_default_config()``
  en el primer arranque, a partir de la plantilla ``config.example.yaml``; la
  TUI solo avisa).
- ``ConfigError``: el archivo existe pero no se puede usar (YAML mal escrito,
  vacío o con datos faltantes). El mensaje dice qué está mal y dónde.
"""

from importlib.resources import files
from pathlib import Path

import yaml


CONFIG_DIR = Path.home() / ".config" / "hophop"
CONFIG_FILE = CONFIG_DIR / "config.yaml"

TEMPLATE_NAME = "config.example.yaml"
"""Plantilla del config, empaquetada dentro de ``ssh_facility`` (package-data en
``pyproject.toml``, ``--add-data`` en ``build.sh``). Tiene servidores de
ejemplo y comentarios que explican cada campo."""


_REQUIRED_SERVER_FIELDS = ("name", "host", "user")


class ConfigNotFound(Exception):
    """El archivo de configuración no existe.

    Attributes:
        path: Ruta donde se esperaba el config.
    """

    def __init__(self, path: Path):
        super().__init__(f"No existe el archivo de configuración: {path}")
        self.path = path


class ConfigError(Exception):
    """El archivo de configuración existe pero no se puede usar.

    El mensaje (``str(error)``) está listo para mostrarle al usuario: incluye
    el archivo y, cuando se puede, la línea o el grupo/servidor con problemas.

    Attributes:
        path: Ruta del config.
        problems: Lista de problemas encontrados, uno por elemento.
    """

    def __init__(self, path: Path, problems: list[str]):
        self.path = path
        self.problems = problems
        detail = "\n".join(f"  • {p}" for p in problems)
        super().__init__(f"Hay errores en {path}:\n{detail}")


def config_template() -> str:
    """Devuelve el contenido de la plantilla ``config.example.yaml``.

    Se lee con ``importlib.resources``, así funciona igual instalado con pipx,
    desde el código o dentro del binario de PyInstaller.
    """
    return files("ssh_facility").joinpath(TEMPLATE_NAME).read_text(encoding="utf-8")


def create_default_config() -> Path:
    """Crea el config a partir de la plantilla si todavía no existe.

    El config queda con los servidores de ejemplo de ``config.example.yaml``.
    No pisa un config existente.

    Returns:
        La ruta del config.
    """
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(config_template(), encoding="utf-8")
    return CONFIG_FILE


def load_config() -> dict:
    """Lee y valida el config.

    Returns:
        El config como dict, con la forma ``{"groups": [...]}``. Cada grupo
        tiene ``name`` y ``servers`` (lista, puede estar vacía), y cada
        servidor tiene al menos ``name``, ``host`` y ``user``.

    Raises:
        ConfigNotFound: Si el archivo no existe.
        ConfigError: Si el YAML está mal escrito, el archivo está vacío o
            falta algún dato obligatorio. Se reportan todos los problemas
            juntos, no solo el primero.
    """
    if not CONFIG_FILE.exists():
        raise ConfigNotFound(CONFIG_FILE)

    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            config = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ConfigError(CONFIG_FILE, [_describe_yaml_error(e)]) from e

    problems = _validate(config)
    if problems:
        raise ConfigError(CONFIG_FILE, problems)
    for group in config["groups"]:
        if group.get("servers") is None:
            group["servers"] = []
    return config


def _describe_yaml_error(error: yaml.YAMLError) -> str:
    """Arma un mensaje legible a partir de un error de sintaxis de YAML.

    Args:
        error: Excepción lanzada por ``yaml.safe_load()``.

    Returns:
        Por ejemplo ``"Línea 3, columna 4: error de sintaxis (expected
        <block end>, but found '?')"``. Si PyYAML no informa la posición,
        solo el texto del error.
    """
    mark = getattr(error, "problem_mark", None)
    problem = getattr(error, "problem", None) or str(error)
    if mark is not None:
        return f"Línea {mark.line + 1}, columna {mark.column + 1}: error de sintaxis ({problem})"
    return f"Error de sintaxis: {problem}"


def _validate(config) -> list[str]:
    """Revisa que el config tenga la estructura que necesita la app.

    Chequea que haya una lista ``groups``, que cada grupo tenga ``name`` y
    una lista ``servers`` (o nada), que cada servidor tenga ``name``,
    ``host`` y ``user``, y que cada comando personalizado tenga ``name`` y
    ``cmd``. Los campos opcionales (``password``, ``docker_compose_path``)
    no se validan.

    Args:
        config: Lo que devolvió ``yaml.safe_load()``.

    Returns:
        Lista de problemas encontrados; vacía si el config es válido.
    """
    if config is None:
        return ["El archivo está vacío. Tiene que tener al menos la línea: groups: []"]
    if not isinstance(config, dict):
        return ["El archivo tiene que empezar con la clave 'groups:'."]
    if "groups" not in config:
        return ["Falta la clave 'groups:'."]
    groups = config["groups"]
    if groups is None:
        return ["'groups:' está vacío. Si todavía no tenés servidores, usá: groups: []"]
    if not isinstance(groups, list):
        return ["'groups:' tiene que ser una lista (cada grupo empieza con '- name:')."]

    problems: list[str] = []
    for gi, group in enumerate(groups, start=1):
        if not isinstance(group, dict):
            problems.append(f"Grupo #{gi}: tiene que tener 'name:' y 'servers:'.")
            continue
        gname = group.get("name")
        glabel = f"Grupo '{gname}'" if gname else f"Grupo #{gi}"
        if not gname:
            problems.append(f"{glabel}: falta 'name'.")
        servers = group.get("servers")
        if servers is None:
            continue
        if not isinstance(servers, list):
            problems.append(f"{glabel}: 'servers:' tiene que ser una lista.")
            continue
        for si, server in enumerate(servers, start=1):
            if not isinstance(server, dict):
                problems.append(f"{glabel}, servidor #{si}: formato inválido.")
                continue
            sname = server.get("name")
            slabel = f"{glabel}, servidor '{sname}'" if sname else f"{glabel}, servidor #{si}"
            missing = [k for k in _REQUIRED_SERVER_FIELDS if not server.get(k)]
            if missing:
                problems.append(f"{slabel}: falta {', '.join(missing)}.")
            commands = server.get("commands")
            if commands is None:
                continue
            if not isinstance(commands, list):
                problems.append(f"{slabel}: 'commands:' tiene que ser una lista.")
                continue
            for ci, command in enumerate(commands, start=1):
                if not isinstance(command, dict) or not command.get("name") or not command.get("cmd"):
                    problems.append(f"{slabel}, comando #{ci}: tiene que tener 'name' y 'cmd'.")
    return problems


def save_config(config: dict) -> None:
    """Escribe el config al archivo, reemplazando el contenido.

    **Sin uso**: ninguna parte de la app lo llama. Si se usara, perdería los
    comentarios del archivo, porque PyYAML no los conserva.

    Args:
        config: Config a guardar.
    """
    with open(CONFIG_FILE, "w") as f:
        yaml.dump(config, f, default_flow_style=False, allow_unicode=True)


def config_path() -> Path:
    """Devuelve la ruta del config.

    **Sin uso**: la app usa ``CONFIG_FILE`` directamente.
    """
    return CONFIG_FILE
