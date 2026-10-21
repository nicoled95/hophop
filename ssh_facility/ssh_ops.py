# Copyright (C) 2026 @nicoled95
# SPDX-License-Identifier: GPL-3.0-or-later
# Este archivo es parte de hophop. Ver LICENSE para los términos de la licencia.

"""Operaciones SSH y Docker sobre servidores remotos.

Este módulo concentra toda la comunicación con los servidores. Usa dos
mecanismos según el tipo de operación:

- **No interactivas** (paramiko): ejecutan un comando, esperan a que termine y
  devuelven stdout/stderr como texto para mostrarlo en la TUI. Se llaman desde
  workers en un hilo aparte (``@work(thread=True)``) para no bloquear la
  interfaz. Ejemplos: ``docker ps``, ``docker compose up -d``, probar conexión.

- **Interactivas** (subprocess + ssh/sshpass): ceden la terminal al proceso
  ``ssh`` para que el usuario interactúe directamente (shell, nano, docker
  exec, logs en vivo). Deben llamarse siempre dentro de
  ``with app.suspend():`` para que Textual libere la terminal mientras dura la
  sesión y la recupere al salir.

Autenticación: si el servidor tiene ``password`` en el config, se usa. Si no,
paramiko prueba el agente SSH y las claves de ``~/.ssh``, y las sesiones
interactivas usan ``ssh`` normal (que también toma las claves). Para las
sesiones interactivas con contraseña hace falta ``sshpass`` instalado en el
sistema; sin él, ``ssh`` pide la contraseña por teclado.
"""

import shutil
import subprocess
import paramiko
from paramiko.ssh_exception import NoValidConnectionsError


DEFAULT_TIMEOUT = 30
"""Segundos sin recibir salida antes de dar por colgado un comando no
interactivo (``docker ps``, probar conexión, listar contenedores)."""

COMPOSE_TIMEOUT = 600
"""Segundos de espera para ``docker compose up``/``restart``. Compose escribe
su progreso solo en stderr, así que el canal de stdout no recibe nada hasta
que el comando termina: con ``DEFAULT_TIMEOUT`` una recreación de más de 30 s
se cortaba aunque siguiera corriendo en el servidor."""

SSH_OPTS = ["-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=10"]
"""Opciones comunes para todas las invocaciones de ``ssh``.

- ``StrictHostKeyChecking=no``: acepta la host key del servidor sin preguntar,
  incluso si cambió desde la última conexión.
- ``ConnectTimeout=10``: abandona el intento de conexión a los 10 segundos.
"""


# ─── Utilidades internas ─────────────────────────────────────────────────────

def _sshpass_available() -> bool:
    """Indica si ``sshpass`` está instalado y accesible en el PATH.

    Returns:
        ``True`` si el ejecutable ``sshpass`` existe, ``False`` si no.
    """
    return shutil.which("sshpass") is not None


def expand_path(path: str | None) -> str:
    """Prepara un path remoto para que el shell del servidor expanda ``~``.

    El ``~`` no se expande cuando forma parte de un argumento armado como
    string, así que se reemplaza por ``$HOME``, que el shell remoto sí resuelve
    al usuario de la conexión.

    Se usa dentro del módulo y desde ``app.py`` (opción de logs del menú
    Docker).

    Args:
        path: Path remoto tal como viene en ``docker_compose_path`` del config.
            Puede ser absoluto (``/opt/app``), relativo al home (``~/app``),
            vacío o ``None``.

    Returns:
        El path con cada ``~`` reemplazado por ``$HOME``, o ``"$HOME"`` si
        ``path`` está vacío o es ``None``.

    Examples:
        >>> expand_path("~/app")
        '$HOME/app'
        >>> expand_path("/opt/app")
        '/opt/app'
        >>> expand_path(None)
        '$HOME'
    """
    if not path:
        return "$HOME"
    return path.replace("~", "$HOME")


def _ssh_command(host: str, user: str, password: str | None, remote_cmd: str | None = None) -> list[str]:
    """Arma la lista de argumentos para invocar ``ssh`` con ``subprocess``.

    Base de todas las operaciones interactivas. Si hay contraseña y
    ``sshpass`` está instalado, antepone ``sshpass -p <contraseña>``; si no,
    usa ``ssh`` solo (que toma las claves de ``~/.ssh`` o pide la contraseña
    por teclado). Siempre agrega ``SSH_OPTS``.

    Args:
        host: IP o hostname del servidor.
        user: Usuario SSH.
        password: Contraseña SSH, o ``None``.
        remote_cmd: Comando a ejecutar en el servidor. Si se pasa, se agrega
            ``-t`` para que tenga una terminal interactiva (necesario para
            nano, docker exec, logs). Si es ``None``, se abre una shell
            normal.

    Returns:
        Los argumentos, listos para ``subprocess.run()``.
    """
    if password and _sshpass_available():
        args = ["sshpass", "-p", password, "ssh"] + SSH_OPTS
    else:
        args = ["ssh"] + SSH_OPTS
    if remote_cmd is None:
        return args + [f"{user}@{host}"]
    return args + ["-t", f"{user}@{host}", remote_cmd]


# ─── Operaciones no interactivas (paramiko) ──────────────────────────────────

def run_remote_command(
    host: str, user: str, password: str | None, command: str,
    timeout: float = DEFAULT_TIMEOUT,
) -> tuple[str, str, int]:
    """Ejecuta un comando en el servidor y espera a que termine.

    Base de todas las operaciones no interactivas del módulo. Abre una conexión
    SSH nueva con paramiko, ejecuta el comando, lee toda la salida y cierra la
    conexión. Nunca lanza excepciones: cualquier error se devuelve como texto
    en stderr con código 1.

    Autenticación: si hay ``password`` se usa; además siempre se intentan el
    agente SSH y las claves de ``~/.ssh``. Acepta automáticamente host keys
    desconocidas (``AutoAddPolicy``).

    Tiempos límite: 10 segundos para conectar y ``timeout`` segundos sin
    recibir salida por stdout. Si se supera, devuelve un error que lo explica;
    el comando puede seguir corriendo en el servidor.

    Args:
        host: IP o hostname del servidor.
        user: Usuario SSH.
        password: Contraseña SSH, o ``None`` para autenticar solo con claves.
        command: Comando a ejecutar. Lo interpreta el shell remoto, así que
            admite pipes, ``&&``, variables, etc.
        timeout: Segundos de espera sin salida. Por defecto
            ``DEFAULT_TIMEOUT``; ``docker_compose_action()`` usa
            ``COMPOSE_TIMEOUT``.

    Returns:
        Tupla ``(stdout, stderr, exit_code)``. Ante un error de conexión o
        autenticación devuelve ``("", <mensaje de error>, 1)``. El mensaje de
        autenticación distingue si se probó con contraseña o solo con claves.
    """
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        connect_kwargs: dict = {
            "hostname": host,
            "username": user,
            "timeout": 10,
            "allow_agent": True,
            "look_for_keys": True,
        }
        if password:
            connect_kwargs["password"] = password
        client.connect(**connect_kwargs)
        stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
        out = stdout.read().decode(errors="replace")
        err = stderr.read().decode(errors="replace")
        code = stdout.channel.recv_exit_status()
        return out, err, code
    except paramiko.AuthenticationException:
        if password:
            msg = f"Error de autenticación: el servidor rechazó la contraseña de {user}"
        else:
            msg = (
                f"Error de autenticación: el servidor no aceptó ninguna clave SSH para {user} "
                "y no hay contraseña configurada"
            )
        return "", msg, 1
    except NoValidConnectionsError:
        return "", f"No se pudo conectar a {host}: el puerto SSH no responde", 1
    except TimeoutError:
        return "", (
            f"El comando no terminó en {timeout:.0f} s y se dejó de esperar. "
            "Puede seguir corriendo en el servidor: revisalo con docker ps o "
            "entrando por SSH."
        ), 1
    except Exception as e:
        return "", f"{type(e).__name__}: {e}" if str(e) else type(e).__name__, 1
    finally:
        client.close()


def test_connection(host: str, user: str, password: str | None) -> tuple[str, str]:
    """Verifica la conexión ejecutando ``hostname``, ``whoami`` y ``uptime``.

    Usado por la tecla ``T`` de la pantalla principal.

    Args:
        host: IP o hostname del servidor.
        user: Usuario SSH.
        password: Contraseña SSH, o ``None`` para autenticar solo con claves.

    Returns:
        Tupla ``(output, error)``. Si la conexión funciona, ``output`` tiene
        las tres líneas de resultado y ``error`` es ``""``. Si falla, ``error``
        tiene el mensaje.
    """
    out, err, code = run_remote_command(host, user, password, "hostname && whoami && uptime")
    return out, err if code != 0 else ""


def list_containers(host: str, user: str, password: str | None) -> tuple[list[str], str]:
    """Obtiene los nombres de los contenedores en ejecución.

    Ejecuta ``docker ps --format '{{.Names}}'``. Usado por
    ``ContainerSelectScreen`` para armar la lista de ``docker exec``. Solo
    incluye contenedores corriendo, no detenidos.

    Args:
        host: IP o hostname del servidor.
        user: Usuario SSH.
        password: Contraseña SSH, o ``None`` para autenticar solo con claves.

    Returns:
        Tupla ``(nombres, error)``. Si funciona, ``nombres`` es la lista de
        nombres (puede estar vacía) y ``error`` es ``""``. Si falla,
        ``nombres`` es ``[]`` y ``error`` tiene el mensaje.
    """
    out, err, code = run_remote_command(
        host, user, password,
        "docker ps --format '{{.Names}}'"
    )
    if code != 0:
        return [], err or "Error al listar contenedores"
    names = [n.strip() for n in out.strip().splitlines() if n.strip()]
    return names, ""


def docker_ps(host: str, user: str, password: str | None, grep: str = "") -> tuple[str, str]:
    """Lista los contenedores en ejecución en formato tabla, con filtro opcional.

    Muestra las columnas nombre, imagen, estado y puertos. ``COLUMNS=300``
    evita que Docker recorte la tabla por el ancho de la terminal remota.
    Usado por las opciones [2] (con filtro) y [7] (sin filtro) del menú Docker.

    Args:
        host: IP o hostname del servidor.
        user: Usuario SSH.
        password: Contraseña SSH, o ``None`` para autenticar solo con claves.
        grep: Texto para filtrar la salida con ``grep``. Vacío muestra todo.
            Se agrega al comando sin comillas ni escapado.

    Returns:
        Tupla ``(output, error)``. ``error`` solo tiene contenido si el
        comando terminó con código distinto de 0. Si ``grep`` no encuentra
        coincidencias, devuelve ``("", "")``: grep sale con código 1 pero sin
        texto en stderr.
    """
    cmd = "COLUMNS=300 docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'"
    if grep:
        cmd += f" | grep {grep}"
    out, err, code = run_remote_command(host, user, password, cmd)
    return out, err if code != 0 else ""


def docker_compose_action(
    host: str, user: str, password: str | None,
    action: str, compose_path: str
) -> tuple[str, str]:
    """Ejecuta un subcomando de ``docker compose`` en la carpeta del proyecto.

    Arma ``cd <compose_path> && docker compose <action>``. Usado por las
    opciones [4] (``up --force-recreate -d <servicios>``), [5] (``up -d``) y
    [8] (``restart``) del menú Docker. Espera hasta ``COMPOSE_TIMEOUT``
    segundos, porque recrear o reiniciar servicios suele tardar más que el
    timeout por defecto.

    Docker Compose escribe su progreso en stderr aunque todo salga bien, por
    eso la salida que se muestra combina stdout y stderr, y el error solo se
    informa si el código de salida es distinto de 0.

    Args:
        host: IP o hostname del servidor.
        user: Usuario SSH.
        password: Contraseña SSH, o ``None`` para autenticar solo con claves.
        action: Subcomando y argumentos de ``docker compose``, por ejemplo
            ``"up -d"`` o ``"restart"``. Se agrega al comando sin escapar.
        compose_path: Carpeta remota donde está el ``docker-compose.yml``.
            Se pasa por ``expand_path()``.

    Returns:
        Tupla ``(output, error)``. ``output`` siempre tiene stdout + stderr
        combinados. ``error`` tiene stderr solo si el comando falló.
    """
    cmd = f"cd {expand_path(compose_path)} && docker compose {action}"
    out, err, code = run_remote_command(host, user, password, cmd, timeout=COMPOSE_TIMEOUT)
    combined = out + ("\n" + err if err else "")
    return combined, err if code != 0 else ""


def copy_ssh_key(host: str, user: str, password: str | None) -> tuple[str, str]:
    """Instala la clave SSH pública local en el servidor con ``ssh-copy-id``.

    Agrega la clave pública por defecto del usuario local (la que elija
    ``ssh-copy-id``, normalmente ``~/.ssh/id_*.pub``) al
    ``~/.ssh/authorized_keys`` del servidor. Después de esto se puede
    conectar sin contraseña. Usado por la tecla ``P``.

    Requiere ``sshpass`` y una contraseña configurada, porque la primera
    conexión todavía no tiene la clave instalada.

    Args:
        host: IP o hostname del servidor.
        user: Usuario SSH.
        password: Contraseña SSH. Obligatoria.

    Returns:
        Tupla ``(output, error)``. Si funciona, ``error`` es ``""``. Si falta
        ``sshpass``, falta la contraseña o ``ssh-copy-id`` falla, ``error``
        tiene el motivo.
    """
    if not _sshpass_available():
        return "", "sshpass no está instalado. Instalalo con: sudo apt install sshpass"
    if not password:
        return "", "Se necesita contraseña para copiar la clave SSH"
    cmd = (
        f"sshpass -p {password!r} ssh-copy-id "
        f"-o StrictHostKeyChecking=no {user}@{host}"
    )
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return result.stdout, result.stderr if result.returncode != 0 else ""


# ─── Operaciones interactivas (subprocess, dentro de app.suspend()) ──────────

def open_ssh_session(host: str, user: str, password: str | None) -> None:
    """Abre una shell SSH interactiva en el servidor.

    Usado por la tecla ``C`` de la pantalla principal. Bloquea
    hasta que el usuario sale de la shell con ``exit`` o ``Ctrl+D``.

    Debe llamarse dentro de ``with app.suspend():``.

    Args:
        host: IP o hostname del servidor.
        user: Usuario SSH.
        password: Contraseña SSH. Si hay contraseña y ``sshpass`` está
            instalado, se pasa automáticamente; si no, ``ssh`` usa las claves
            o la pide por teclado.
    """
    subprocess.run(_ssh_command(host, user, password))


def open_docker_exec(
    host: str, user: str, password: str | None, container: str
) -> None:
    """Abre una shell ``bash`` dentro de un contenedor del servidor.

    Ejecuta ``docker exec -it <container> bash`` con ``ssh -t`` para que haya
    una terminal interactiva. Usado por la opción [6] del menú Docker, después
    de elegir el contenedor en ``ContainerSelectScreen``. Bloquea hasta que el
    usuario sale con ``exit``. Falla en contenedores que no tienen ``bash``
    (por ejemplo, imágenes basadas en Alpine).

    Debe llamarse dentro de ``with app.suspend():``.

    Args:
        host: IP o hostname del servidor.
        user: Usuario SSH.
        password: Contraseña SSH, o ``None`` para autenticar solo con claves.
        container: Nombre del contenedor, tal como lo devuelve
            ``list_containers()``.
    """
    remote_cmd = f"docker exec -it {container} bash"
    subprocess.run(_ssh_command(host, user, password, remote_cmd))


def run_interactive_command(
    host: str, user: str, password: str | None, cmd: str
) -> None:
    """Ejecuta un comando con salida en vivo y deja al usuario en una shell.

    Envuelve el comando en ``bash -c '<cmd>; exec bash'``: primero corre el
    comando y, cuando termina (o se corta con ``Ctrl+C``), reemplaza el proceso
    por una shell interactiva. Así la salida queda visible en pantalla en vez
    de volver a la TUI de inmediato. El usuario vuelve a la TUI con ``exit`` o
    ``Ctrl+D``.

    Usado por los comandos personalizados (tecla ``X``) y por la opción [3]
    de logs del menú Docker.

    Debe llamarse dentro de ``with app.suspend():``.

    Args:
        host: IP o hostname del servidor.
        user: Usuario SSH.
        password: Contraseña SSH, o ``None`` para autenticar solo con claves.
        cmd: Comando a ejecutar. Se inserta entre comillas simples sin
            escapar, así que no puede contener comillas simples.
    """
    remote = f"bash -c '{cmd}; exec bash'"
    subprocess.run(_ssh_command(host, user, password, remote))


def open_nano_compose(
    host: str, user: str, password: str | None, compose_path: str
) -> None:
    """Abre ``docker-compose.yml`` del servidor en ``nano`` para editarlo.

    Usado por la opción [1] del menú Docker. Siempre abre
    ``<compose_path>/docker-compose.yml``; si el proyecto usa otro nombre
    (``compose.yaml``, ``docker-compose.yaml``), nano abre un archivo nuevo
    vacío. Requiere ``nano`` instalado en el servidor. Bloquea hasta que el
    usuario sale de nano.

    Debe llamarse dentro de ``with app.suspend():``.

    Args:
        host: IP o hostname del servidor.
        user: Usuario SSH.
        password: Contraseña SSH, o ``None`` para autenticar solo con claves.
        compose_path: Carpeta remota donde está el ``docker-compose.yml``.
            Se pasa por ``expand_path()``.
    """
    remote_cmd = f"nano {expand_path(compose_path)}/docker-compose.yml"
    subprocess.run(_ssh_command(host, user, password, remote_cmd))
