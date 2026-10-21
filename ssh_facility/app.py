# Copyright (C) 2026 @nicoled95
# SPDX-License-Identifier: GPL-3.0-or-later
# Este archivo es parte de hophop. Ver LICENSE para los términos de la licencia.

"""TUI de hophop: todas las pantallas de la aplicación.

Estructura de pantallas::

    HophopApp
    └── MainScreen                 árbol de servidores + panel de info/acciones
        ├── DockerMenuScreen       menú Docker a pantalla completa (tecla D)
        │   ├── ConfirmScreen      confirmar opciones [4], [5] y [8]
        │   └── ContainerSelectScreen   elegir contenedor para docker exec
        ├── CommandMenuScreen      comandos personalizados del config (tecla X)
        └── ResultScreen           output de probar conexión / copiar clave

Este módulo solo maneja la interfaz: toda la comunicación con los servidores
está en ``ssh_ops``. Hay dos patrones para llamarlo:

- **Operaciones no interactivas**: se ejecutan en un worker de hilo
  (``@work(thread=True)``) para no congelar la interfaz, y el resultado se
  devuelve al hilo de la UI con ``self.app.call_from_thread()``.
- **Operaciones interactivas** (shell, nano, docker exec, logs, comandos
  personalizados): se ejecutan dentro de ``with self.app.suspend():``, que
  libera la terminal mientras dura la sesión y redibuja la TUI al volver.

Los servidores se manejan como el ``dict`` que viene del config
(``name``, ``host``, ``user``, ``password``, ``docker_compose_path``,
``commands``).

Todo texto que viene del config o de un servidor se muestra escapado
(``rich.markup.escape``) o en widgets con ``markup=False``, para que los
corchetes se vean tal cual y no se interpreten como markup de Rich.
"""

from __future__ import annotations

import shutil
from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from rich.markup import escape
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import (
    Button, Footer, Header, Input, Label, ListItem, ListView,
    RichLog, Static, Tree,
)

from ssh_facility import config as cfg
from ssh_facility import ssh_ops


# ─── Menú de comandos personalizados ─────────────────────────────────────────

class CommandMenuScreen(ModalScreen[None]):
    """Modal con los comandos personalizados del servidor (tecla ``X``).

    Lista los comandos de la clave ``commands`` del servidor en el config. Al
    elegir uno, cierra el modal y ejecuta el comando en una sesión interactiva
    con ``ssh_ops.run_interactive_command()``: la salida se ve en vivo y al
    terminar el usuario queda en una shell del servidor. Vuelve a la TUI con
    ``exit`` o ``Ctrl+D``.

    Si el servidor no tiene comandos definidos, muestra un mensaje explicando
    cómo agregarlos.

    Atajos: ``Esc`` cierra el modal.
    """

    CSS = """
    CommandMenuScreen { align: center middle; }
    #cmd-box {
        width: 80;
        height: auto;
        padding: 1 2;
        border: round $accent;
        background: $surface;
    }
    #cmd-title { text-align: center; color: $accent; text-style: bold; margin-bottom: 1; }
    #cmd-empty { color: $text-muted; margin-top: 1; }
    ListView { height: auto; border: none; }
    ListItem { padding: 0 1; }
    """

    BINDINGS = [Binding("escape", "dismiss", "Volver")]

    def __init__(self, server: dict):
        """Prepara el modal para un servidor.

        Args:
            server: Dict del servidor tal como viene del config. Si no tiene
                ``commands``, se usa una lista vacía.
        """
        super().__init__()
        self.server = server
        self._commands = server.get("commands", [])

    def compose(self) -> ComposeResult:
        """Arma el título y la lista de comandos, o el mensaje de lista vacía.

        Cada ítem tiene id ``cmd-<índice>``, que después se usa para saber qué
        comando se eligió. Se muestra solo el ``name`` de cada comando.
        """
        with Vertical(id="cmd-box"):
            yield Label(f"⚡ Comandos: {escape(str(self.server['name']))}", id="cmd-title")
            if not self._commands:
                yield Label(
                    "No hay comandos definidos para este servidor.\n"
                    "Agregá una sección 'commands' en config.yaml.",
                    id="cmd-empty",
                )
            else:
                yield ListView(
                    *[
                        ListItem(Label(f"[{i+1}] {escape(str(c['name']))}"), id=f"cmd-{i}")
                        for i, c in enumerate(self._commands)
                    ],
                    id="cmd-list",
                )

    @on(ListView.Selected)
    def on_selected(self, event: ListView.Selected) -> None:
        """Ejecuta el comando elegido.

        Cierra el modal y difiere la ejecución con ``call_after_refresh``:
        ``dismiss()`` es asíncrono y llamar ``suspend()`` inmediatamente
        después falla, porque el modal todavía no terminó de cerrarse.

        Args:
            event: Evento de selección; el índice del comando se saca del id
                del ítem (``cmd-<índice>``).
        """
        index = int(event.item.id.removeprefix("cmd-"))
        cmd = self._commands[index]["cmd"]
        self.dismiss()
        self.app.call_after_refresh(lambda: self._run_interactive(cmd))

    def _run_interactive(self, cmd: str) -> None:
        """Suspende la TUI y ejecuta el comando en una sesión SSH interactiva.

        Args:
            cmd: Comando remoto, tal como está en el campo ``cmd`` del config.
        """
        with self.app.suspend():
            ssh_ops.run_interactive_command(
                self.server["host"], self.server["user"],
                self.server.get("password"), cmd,
            )


# ─── Menú Docker ─────────────────────────────────────────────────────────────

class DockerMenuScreen(ModalScreen[None]):
    """Menú Docker a pantalla completa para un servidor (tecla ``D``).

    Muestra las ocho opciones del menú, campos de texto que aparecen solo
    cuando una opción necesita datos, y un área de output donde se ven los
    resultados de las operaciones no interactivas.

    Opciones y cómo se ejecutan:

    ===  ===============================================  =====================
    #    Acción                                           Ejecución
    ===  ===============================================  =====================
    1    Editar ``docker-compose.yml`` con nano           interactiva
    2    ``docker ps | grep <filtro>``                    worker, output en TUI
    3    ``docker compose logs -f`` con grep opcional     interactiva
    4    ``docker compose up --force-recreate -d <svc>``  confirmación + worker
    5    ``docker compose up -d``                         confirmación + worker
    6    ``docker exec`` en un contenedor                 abre ContainerSelect
    7    ``docker ps``                                    worker, output en TUI
    8    ``docker compose restart``                       confirmación + worker
    ===  ===============================================  =====================

    Los inputs de las opciones [2], [3] y [4] se muestran al elegir la opción
    y se ocultan (y vacían) al confirmar o al elegir otra opción.

    Atajos: ``Esc`` cierra el menú.
    """

    CSS = """
    DockerMenuScreen {
        align: center middle;
    }
    #docker-box {
        width: 100%;
        height: 100%;
        padding: 1 2;
        border: round $accent;
        background: $surface;
    }
    #docker-title {
        text-align: center;
        color: $accent;
        text-style: bold;
        margin-bottom: 1;
    }
    #docker-output {
        width: 100%;
        height: 1fr;
        border: round $primary;
        margin-top: 1;
        padding: 1;
        background: $background;
    }
    #grep-input { margin-top: 1; display: none; }
    #grep-input.visible { display: block; }
    #recreate-input { margin-top: 1; display: none; }
    #recreate-input.visible { display: block; }
    #logs-service-input { margin-top: 1; display: none; }
    #logs-service-input.visible { display: block; }
    #logs-grep-input { margin-top: 1; display: none; }
    #logs-grep-input.visible { display: block; }
    ListView {
        height: auto;
        border: none;
    }
    ListItem { padding: 0 1; }
    #docker-error { color: $error; margin-top: 1; }
    """

    BINDINGS = [Binding("escape", "dismiss", "Volver")]

    def __init__(self, server: dict):
        """Prepara el menú para un servidor.

        Args:
            server: Dict del servidor tal como viene del config.
        """
        super().__init__()
        self.server = server
        self._logs_service = ""
        """Servicio elegido en el primer paso de la opción [3], guardado
        mientras se espera el filtro grep del segundo paso."""

    def compose(self) -> ComposeResult:
        """Arma el título, la lista de opciones, los inputs y el área de output.

        Los cuatro ``Input`` arrancan ocultos (``display: none``) y se muestran
        agregándoles la clase ``visible``. El output es un ``RichLog`` porque
        en textual 8.x un ``Static`` dentro de un ``ScrollableContainer`` no
        hace scroll con el teclado.
        """
        name = self.server["name"]
        host = self.server["host"]
        with Vertical(id="docker-box"):
            yield Label(f"🐳 Docker: {escape(str(name))} ({escape(str(host))})", id="docker-title")
            yield ListView(
                ListItem(Label("[1] Editar docker-compose.yml (nano)"), id="item-nano"),
                ListItem(Label("[2] docker ps | grep <nombre>"), id="item-grep"),
                ListItem(Label("[3] docker compose logs -f --tail 100 <servicio> | grep <filtro>"), id="item-logs"),
                ListItem(Label("[4] docker compose up --force-recreate -d <servicios>"), id="item-recreate"),
                ListItem(Label("[5] docker compose up -d"), id="item-up"),
                ListItem(Label("[6] docker exec — entrar a contenedor"), id="item-exec"),
                ListItem(Label("[7] docker ps — listar contenedores"), id="item-ps"),
                ListItem(Label("[8] docker compose restart"), id="item-restart"),
                id="docker-list",
            )
            yield Input(placeholder="Servicios a recrear (ej: web worker)...", id="recreate-input")
            yield Input(placeholder="Nombre de servicio para filtrar...", id="grep-input")
            yield Input(placeholder="Servicio para logs (ej: web)...", id="logs-service-input")
            yield Input(placeholder="Filtro grep (opcional — Enter para omitir)...", id="logs-grep-input")
            yield RichLog(id="docker-output", auto_scroll=False, markup=False, highlight=False)
            yield Label("", id="docker-error")

    @on(ListView.Selected)
    def on_selected(self, event: ListView.Selected) -> None:
        """Responde a la opción elegida en la lista.

        Primero oculta cualquier input que haya quedado abierto de otra
        opción. Las opciones que necesitan datos ([2], [3] y [4]) muestran su
        input y le pasan el foco; la acción se ejecuta recién cuando el
        usuario confirma con ``Enter``. El resto va directo a
        ``_run_action()``.

        Args:
            event: Evento de selección; la opción se identifica por el id del
                ítem (``item-...``).
        """
        item_id = event.item.id
        self._hide_inputs()
        if item_id == "item-grep":
            gi = self.query_one("#grep-input", Input)
            gi.add_class("visible")
            gi.focus()
            return
        if item_id == "item-recreate":
            ri = self.query_one("#recreate-input", Input)
            ri.add_class("visible")
            ri.focus()
            return
        if item_id == "item-logs":
            li = self.query_one("#logs-service-input", Input)
            li.add_class("visible")
            li.focus()
            return
        self._run_action(item_id)

    def _hide_inputs(self) -> None:
        """Oculta y vacía los cuatro inputs del menú.

        Se vacían para que, al volver a elegir una opción, no quede cargado el
        valor anterior (en la opción [4] eso podría recrear servicios sin
        querer).
        """
        for inp in self.query(Input):
            inp.remove_class("visible")
            inp.value = ""

    @on(Input.Submitted, "#grep-input")
    def on_grep_submit(self, event: Input.Submitted) -> None:
        """Opción [2]: ejecuta ``docker ps`` filtrado por el texto ingresado.

        Oculta el input y muestra el resultado en el output. Un filtro vacío
        muestra todos los contenedores.

        Args:
            event: Evento con el texto ingresado en ``event.value``.
        """
        grep = event.value
        self._hide_inputs()
        self._run_docker_ps(grep=grep)

    @on(Input.Submitted, "#recreate-input")
    def on_recreate_submit(self, event: Input.Submitted) -> None:
        """Opción [4]: pide confirmación y recrea los servicios ingresados.

        Oculta el input y abre un ``ConfirmScreen``. Si el usuario confirma,
        ejecuta ``docker compose up --force-recreate -d <servicios>``; si
        cancela, no hace nada y el foco vuelve a la lista.

        Si el input se deja vacío, se recrean **todos** los servicios del
        compose, y el mensaje de confirmación lo dice explícitamente.

        Args:
            event: Evento con los nombres de servicio separados por espacio en
                ``event.value``.
        """
        compose = self.server.get("docker_compose_path", "~")
        services = event.value.strip()
        action = f"up --force-recreate -d {services}".rstrip()
        self._hide_inputs()
        target = f"los servicios: {services}" if services else "TODOS los servicios del compose"
        self._confirm_compose("Confirmar recreación", f"¿Recrear {target}?", action, compose)

    def _confirm_compose(self, title: str, question: str, action: str, compose_path: str) -> None:
        """Pide confirmación y, si el usuario acepta, ejecuta ``docker compose <action>``.

        Usado por las opciones [4], [5] y [8]. El mensaje incluye la pregunta,
        el servidor y el comando exacto que se va a ejecutar. Si el usuario
        cancela, no se ejecuta nada: el output lo informa ("Cancelado: ...")
        y el foco vuelve a la lista de opciones.

        Args:
            title: Título del modal de confirmación.
            question: Pregunta que se muestra primero, por ejemplo
                ``"¿Reiniciar TODOS los servicios del compose?"``.
            action: Subcomando y argumentos de ``docker compose``.
            compose_path: Carpeta remota del compose.
        """
        message = (
            f"{question}\n\n"
            f"Servidor: {self.server['name']} ({self.server['host']})\n"
            f"Comando:  docker compose {action}"
        )

        def on_answer(confirmed: bool | None) -> None:
            if confirmed:
                self._run_compose(action, compose_path)
            else:
                self._update_output(f"Cancelado: no se ejecutó docker compose {action}.", False)
                self.query_one("#docker-list", ListView).focus()

        self.app.push_screen(ConfirmScreen(title, message), on_answer)

    @on(Input.Submitted, "#logs-service-input")
    def on_logs_service_submit(self, event: Input.Submitted) -> None:
        """Opción [3], primer paso: guarda el servicio y pide el filtro.

        Oculta el input de servicio y muestra el del filtro grep. Si el
        servicio está vacío, no hace nada y el input sigue esperando.

        Args:
            event: Evento con el nombre del servicio en ``event.value``.
        """
        service = event.value.strip()
        if not service:
            return
        self._logs_service = service
        self.query_one("#logs-service-input", Input).remove_class("visible")
        lg = self.query_one("#logs-grep-input", Input)
        lg.add_class("visible")
        lg.focus()

    @on(Input.Submitted, "#logs-grep-input")
    def on_logs_grep_submit(self, event: Input.Submitted) -> None:
        """Opción [3], segundo paso: abre los logs con el filtro ingresado.

        Oculta el input del filtro y llama a ``_run_logs()`` con el servicio
        guardado en el paso anterior. El filtro es opcional: ``Enter`` con el
        campo vacío muestra los logs sin filtrar.

        Args:
            event: Evento con el filtro grep en ``event.value``.
        """
        grep_filter = event.value.strip()
        service = self._logs_service
        self._logs_service = ""
        self.query_one("#logs-grep-input", Input).remove_class("visible")
        self._run_logs(service, grep_filter)

    def _run_action(self, action_id: str) -> None:
        """Ejecuta las opciones del menú que no necesitan datos del usuario.

        Maneja [1] nano, [5] up, [6] exec, [7] ps y [8] restart. Las
        opciones [5] y [8] piden confirmación antes de ejecutarse.

        Si el servidor no tiene ``docker_compose_path``, usa ``~``.

        Args:
            action_id: Id del ítem elegido en la lista (``item-...``).
        """
        compose = self.server.get("docker_compose_path", "~")
        if action_id == "item-ps":
            self._run_docker_ps()
        elif action_id == "item-exec":
            self.app.push_screen(ContainerSelectScreen(self.server))
        elif action_id == "item-up":
            self._confirm_compose(
                "Confirmar up", "¿Levantar los servicios del compose?", "up -d", compose,
            )
        elif action_id == "item-restart":
            self._confirm_compose(
                "Confirmar reinicio", "¿Reiniciar TODOS los servicios del compose?", "restart", compose,
            )
        elif action_id == "item-nano":
            with self.app.suspend():
                ssh_ops.open_nano_compose(
                    self.server["host"], self.server["user"],
                    self.server.get("password"), compose,
                )

    def _run_logs(self, service: str, grep_filter: str) -> None:
        """Suspende la TUI y sigue los logs de un servicio en vivo.

        Ejecuta ``cd <compose> && docker compose logs -f --tail 100
        <servicio>``, y si hay filtro le agrega ``| grep --line-buffered
        '<filtro>'`` (``--line-buffered`` hace que grep muestre cada línea
        apenas llega en vez de acumularlas). Se sale de los logs con
        ``Ctrl+C`` y después con ``exit`` de la shell para volver a la TUI.

        El menú Docker sigue abierto debajo, así que al volver se ve de nuevo.

        Args:
            service: Nombre del servicio del compose.
            grep_filter: Texto a filtrar, o ``""`` para no filtrar. Se inserta
                entre comillas simples sin escapar.
        """
        compose = self.server.get("docker_compose_path", "~")
        path = ssh_ops.expand_path(compose)
        if grep_filter:
            cmd = f"cd {path} && docker compose logs -f --tail 100 {service} | grep --line-buffered '{grep_filter}'"
        else:
            cmd = f"cd {path} && docker compose logs -f --tail 100 {service}"
        with self.app.suspend():
            ssh_ops.run_interactive_command(
                self.server["host"], self.server["user"],
                self.server.get("password"), cmd,
            )

    @work(thread=True)
    def _run_docker_ps(self, grep: str = "") -> None:
        """Worker: ejecuta ``docker ps`` y muestra la tabla en el output.

        Usado por las opciones [2] (con filtro) y [7] (sin filtro). Si el
        filtro no encuentra nada, el output queda vacío sin ningún mensaje.

        Args:
            grep: Texto para filtrar, o ``""`` para mostrar todos.
        """
        out, err = ssh_ops.docker_ps(
            self.server["host"], self.server["user"],
            self.server.get("password"), grep,
        )
        self.app.call_from_thread(self._update_output, out or err, bool(err))

    @work(thread=True)
    def _run_compose(self, action: str, compose_path: str) -> None:
        """Worker: ejecuta un subcomando de ``docker compose`` y muestra el resultado.

        Muestra primero "Ejecutando docker compose <action>..." y lo
        reemplaza con la salida cuando el comando termina. Puede tardar hasta
        ``ssh_ops.COMPOSE_TIMEOUT`` segundos.

        Args:
            action: Subcomando y argumentos, por ejemplo ``"up -d"``.
            compose_path: Carpeta remota del compose.
        """
        self.app.call_from_thread(
            self._update_output,
            f"Ejecutando docker compose {action}...\n(puede tardar varios minutos; esperá el resultado acá)",
            False,
        )
        out, err = ssh_ops.docker_compose_action(
            self.server["host"], self.server["user"],
            self.server.get("password"), action, compose_path,
        )
        self.app.call_from_thread(self._update_output, out or err, bool(err))

    def _update_output(self, text: str, is_error: bool) -> None:
        """Reemplaza el contenido del área de output y le pasa el foco.

        Se llama siempre desde el hilo de la UI (vía ``call_from_thread``).
        El foco va al output para poder hacer scroll con el teclado.

        Si ``is_error`` es ``True``, además muestra los primeros 200
        caracteres en la etiqueta de error; si es ``False``, la vacía, para
        que no quede el error de una operación anterior.

        Args:
            text: Texto a mostrar.
            is_error: Si el texto corresponde a un error.
        """
        log = self.query_one("#docker-output", RichLog)
        log.clear()
        log.write(text)
        error_label = self.query_one("#docker-error", Label)
        error_label.update(f"Error: {escape(text[:200])}" if is_error else "")
        log.focus()


# ─── Confirmación genérica ───────────────────────────────────────────────────

class ConfirmScreen(ModalScreen[bool]):
    """Modal de confirmación Sí/No.

    Devuelve ``True`` si el usuario confirma y ``False`` si cancela. Se usa
    con ``app.push_screen(ConfirmScreen(...), callback)``: el callback recibe
    el resultado.

    El foco arranca en "No" para que un ``Enter`` apurado no confirme.

    Atajos: ``S`` o ``Y`` confirman; ``N`` o ``Esc`` cancelan.
    """

    CSS = """
    ConfirmScreen { align: center middle; }
    #confirm-box {
        width: 70;
        height: auto;
        padding: 1 2;
        border: round $warning;
        background: $surface;
    }
    #confirm-title { text-align: center; color: $warning; text-style: bold; margin-bottom: 1; }
    #confirm-buttons { height: auto; margin-top: 1; align: center middle; }
    #confirm-buttons Button { margin: 0 1; }
    """

    BINDINGS = [
        Binding("s", "confirm", "Sí"),
        Binding("y", "confirm", "Sí", show=False),
        Binding("n", "cancel", "No"),
        Binding("escape", "cancel", "Cancelar"),
    ]

    def __init__(self, title: str, message: str):
        """Prepara el modal.

        Args:
            title: Título que se muestra arriba.
            message: Texto de la pregunta. Se muestra sin interpretar markup.
        """
        super().__init__()
        self._title = title
        self._message = message

    def compose(self) -> ComposeResult:
        """Arma el título, el mensaje y los botones Sí/No."""
        with Vertical(id="confirm-box"):
            yield Label(self._title, id="confirm-title")
            yield Static(self._message, markup=False)
            with Horizontal(id="confirm-buttons"):
                yield Button("Sí", variant="warning", id="confirm-yes")
                yield Button("No", variant="primary", id="confirm-no")

    def on_mount(self) -> None:
        """Pone el foco en "No"."""
        self.query_one("#confirm-no", Button).focus()

    @on(Button.Pressed, "#confirm-yes")
    def action_confirm(self) -> None:
        """Cierra el modal devolviendo ``True``."""
        self.dismiss(True)

    @on(Button.Pressed, "#confirm-no")
    def action_cancel(self) -> None:
        """Cierra el modal devolviendo ``False``."""
        self.dismiss(False)


# ─── Selección de contenedor para docker exec ─────────────────────────────────

class ContainerSelectScreen(ModalScreen[None]):
    """Modal para elegir un contenedor y entrar con ``docker exec``.

    Se abre desde la opción [6] del menú Docker. Al montarse carga en segundo
    plano los contenedores en ejecución; al elegir uno, cierra el modal y abre
    una shell ``bash`` dentro del contenedor con
    ``ssh_ops.open_docker_exec()``.

    Atajos: ``Esc`` cancela y vuelve al menú Docker.
    """

    CSS = """
    ContainerSelectScreen {
        align: center middle;
    }
    #csel-box {
        width: 60;
        height: auto;
        max-height: 30;
        padding: 1 2;
        border: round $primary;
        background: $surface;
    }
    #csel-title { text-align: center; color: $accent; text-style: bold; margin-bottom: 1; }
    #csel-status { color: $text-muted; }
    """

    BINDINGS = [Binding("escape", "dismiss", "Cancelar")]

    def __init__(self, server: dict):
        """Prepara el modal para un servidor.

        Args:
            server: Dict del servidor tal como viene del config.
        """
        super().__init__()
        self.server = server

    def compose(self) -> ComposeResult:
        """Arma el título, la etiqueta de estado ("Cargando...") y la lista vacía."""
        with Vertical(id="csel-box"):
            yield Label(f"Contenedores en {escape(str(self.server['name']))}", id="csel-title")
            yield Label("Cargando...", id="csel-status")
            yield ListView(id="csel-list")

    def on_mount(self) -> None:
        """Arranca la carga de contenedores apenas se muestra el modal."""
        self._load_containers()

    @work(thread=True)
    def _load_containers(self) -> None:
        """Worker: obtiene los nombres de los contenedores en ejecución."""
        names, err = ssh_ops.list_containers(
            self.server["host"], self.server["user"], self.server.get("password")
        )
        self.app.call_from_thread(self._show_containers, names, err)

    def _show_containers(self, names: list[str], err: str) -> None:
        """Completa la lista con los contenedores o muestra el error.

        Cada ítem tiene id ``c-<nombre>``, que después se usa para saber qué
        contenedor se eligió (en textual 8.x no se puede leer el texto de un
        ``Label`` con ``.renderable``).

        Args:
            names: Nombres de los contenedores.
            err: Mensaje de error, o ``""`` si la carga funcionó.
        """
        status = self.query_one("#csel-status", Label)
        lv = self.query_one("#csel-list", ListView)
        if err:
            status.update(f"Error: {escape(err)}")
            return
        if not names:
            status.update("No hay contenedores corriendo")
            return
        status.update("Seleccioná un contenedor:")
        for name in names:
            lv.append(ListItem(Label(name, markup=False), id=f"c-{name}"))

    @on(ListView.Selected)
    def on_selected(self, event: ListView.Selected) -> None:
        """Cierra el modal y abre la shell dentro del contenedor elegido.

        Difiere la apertura con ``call_after_refresh``: ``dismiss()`` es
        asíncrono, y llamar ``suspend()`` inmediatamente después suspende la
        TUI con el modal todavía cerrándose. Es el mismo patrón que usa
        ``CommandMenuScreen``.

        Args:
            event: Evento de selección; el nombre se saca del id del ítem
                (``c-<nombre>``).
        """
        container = event.item.id.removeprefix("c-")
        self.dismiss()
        self.app.call_after_refresh(lambda: self._open_exec(container))

    def _open_exec(self, container: str) -> None:
        """Suspende la TUI y abre una shell ``bash`` dentro del contenedor.

        Args:
            container: Nombre del contenedor.
        """
        with self.app.suspend():
            ssh_ops.open_docker_exec(
                self.server["host"], self.server["user"],
                self.server.get("password"), container,
            )



# ─── Pantalla de resultado genérica ──────────────────────────────────────────

class ResultScreen(ModalScreen[None]):
    """Modal genérico para mostrar un texto con título y botón de cerrar.

    Usado por la pantalla principal para el resultado de probar conexión
    (``T``) y copiar clave SSH (``P``).

    El contenido se muestra en un ``RichLog`` sin markup: hace scroll con las
    flechas, ``PgUp``/``PgDn`` y el mouse, y los corchetes del texto se ven
    tal cual. El área se ajusta al contenido hasta 20 líneas; más allá hace
    scroll (``RichLog`` no soporta ``height: auto``, por eso la altura se
    calcula en ``on_mount()``). El foco arranca en el contenido, así el scroll funciona sin
    hacer nada; ``Tab`` lo pasa al botón.

    Atajos: ``Esc`` o el botón "Cerrar" cierran el modal.
    """

    CSS = """
    ResultScreen { align: center middle; }
    #result-box {
        width: 70; max-height: 30; padding: 1 2;
        border: round $primary; background: $surface;
    }
    #result-title { text-align: center; color: $accent; text-style: bold; margin-bottom: 1; }
    #result-log { height: 20; border: round $primary; padding: 0 1; }
    Button { margin-top: 1; width: 100%; }
    """
    BINDINGS = [Binding("escape", "dismiss", "Cerrar")]

    def __init__(self, title: str, content: str):
        """Prepara el modal.

        Args:
            title: Título que se muestra arriba. Se muestra sin interpretar
                markup.
            content: Texto a mostrar, tal cual.
        """
        super().__init__()
        self._title = title
        self._content = content

    def compose(self) -> ComposeResult:
        """Arma el título, el área con el contenido y el botón de cerrar."""
        with Vertical(id="result-box"):
            yield Label(self._title, id="result-title", markup=False)
            yield RichLog(id="result-log", markup=False, highlight=False, wrap=True, auto_scroll=False)
            yield Button("Cerrar", variant="primary", id="close-btn")

    _MAX_LOG_HEIGHT = 20
    _TEXT_WIDTH = 60
    """Ancho aproximado de texto dentro del área (caja de 70 menos bordes y
    padding), para estimar cuántas líneas ocupa el contenido."""

    def on_mount(self) -> None:
        """Escribe el contenido, ajusta la altura del área y le pasa el foco."""
        text = self._content.rstrip("\n") or "(sin salida)"
        log = self.query_one("#result-log", RichLog)
        log.write(text)
        visual_lines = sum(max(1, -(-len(line) // self._TEXT_WIDTH)) for line in text.splitlines())
        log.styles.height = min(visual_lines + 2, self._MAX_LOG_HEIGHT)
        log.focus()

    @on(Button.Pressed, "#close-btn")
    def close(self) -> None:
        """Cierra el modal al presionar el botón."""
        self.dismiss()


# ─── Pantalla principal ───────────────────────────────────────────────────────

class MainScreen(Screen):
    """Pantalla principal: árbol de servidores a la izquierda, info y acciones a la derecha.

    El árbol agrupa los servidores según los ``groups`` del config, y cada
    hoja guarda el dict completo del servidor en ``node.data``. Al seleccionar
    un servidor se muestran sus datos en el panel derecho, y las acciones de
    teclado operan sobre él. Si no hay servidor seleccionado, las acciones no
    hacen nada.

    El panel derecho es un ``VerticalScroll`` para que se pueda hacer scroll
    en terminales chicas.

    Atajos:

    =========  =========================================================
    Tecla      Acción
    =========  =========================================================
    ``Enter``  Seleccionar el servidor resaltado (lo maneja el ``Tree``)
    ``C``      Shell SSH interactiva
    ``D``      Menú Docker
    ``X``      Comandos personalizados
    ``T``      Probar conexión
    ``P``      Copiar clave SSH pública
    ``R``      Recargar config
    ``Q``      Salir
    =========  =========================================================
    """

    CSS = """
    MainScreen {
        layout: horizontal;
    }
    #main-layout {
        height: 1fr;
    }
    #sidebar {
        width: 1fr;
        height: 1fr;
        border-right: solid $primary;
        padding: 1;
    }
    #sidebar-title {
        text-align: center;
        color: $accent;
        text-style: bold;
        margin-bottom: 1;
    }
    #server-tree {
        height: 1fr;
    }
    #main-panel {
        padding: 1 2;
        width: 1fr;
        height: 1fr;
    }
    #server-info {
        border: round $primary;
        padding: 1 2;
        margin-bottom: 1;
        height: auto;
    }
    #info-title {
        color: $accent;
        text-style: bold;
        margin-bottom: 1;
    }
    #actions-box {
        border: round $primary;
        padding: 1 2;
        height: auto;
    }
    #actions-title {
        color: $accent;
        text-style: bold;
        margin-bottom: 1;
    }
    #no-sshpass-warn {
        color: $warning;
        margin-top: 1;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Salir"),
        Binding("d", "docker_menu", "Docker"),
        Binding("p", "copy_key", "Copiar clave SSH"),
        Binding("c", "connect_ssh", "Conectar SSH"),
        Binding("t", "test_connection", "Probar conexión"),
        Binding("r", "refresh_tree", "Recargar config"),
        Binding("x", "command_menu", "Comandos"),
    ]

    def __init__(self, config: dict | None = None):
        """Inicializa la pantalla sin ningún servidor seleccionado.

        Args:
            config: Config ya cargado y validado para armar el árbol al
                mostrarse, sin volver a leer el archivo. Si es ``None``, se
                lee en ``on_mount()``.
        """
        super().__init__()
        self._selected_server: dict | None = None
        self._initial_config = config

    def action_quit(self) -> None:
        """Cierra la aplicación (tecla ``Q``).

        Tiene que estar definida acá: en textual 8.x el binding ``quit`` de
        una ``Screen`` no llega al ``quit`` del ``App`` automáticamente.
        """
        self.app.exit()

    def compose(self) -> ComposeResult:
        """Arma el layout: header, árbol, panel de info y acciones, y footer.

        Si ``sshpass`` no está instalado, agrega una advertencia debajo de
        las acciones. El chequeo se hace una sola vez, al armar la pantalla.
        """
        yield Header(show_clock=True)
        with Horizontal(id="main-layout"):
            with Vertical(id="sidebar"):
                yield Label("hophop", id="sidebar-title")
                yield Tree("Servidores", id="server-tree")
            with VerticalScroll(id="main-panel"):
                with Container(id="server-info"):
                    yield Label("Información del servidor", id="info-title")
                    yield Static("Seleccioná un servidor del panel izquierdo.", id="info-content")
                with Container(id="actions-box"):
                    yield Label("Acciones", id="actions-title")
                    yield Static(
                        "[bold]C[/bold]      🖥  Conectar por SSH        [dim]— shell interactiva completa[/dim]\n"
                        "[bold]D[/bold]      🐳  Menú Docker             [dim]— ps, exec, compose, logs...[/dim]\n"
                        "[bold]X[/bold]      ⚡  Comandos del servidor   [dim]— atajos definidos en config.yaml[/dim]\n"
                        "[bold]T[/bold]      📡  Probar conexión         [dim]— hostname · whoami · uptime[/dim]\n"
                        "[bold]P[/bold]      🔑  Copiar clave SSH        [dim]— instala tu clave pública (~/.ssh/id_*.pub)[/dim]\n"
                        "[bold]R[/bold]      🔄  Recargar configuración  [dim]— vuelve a leer config.yaml[/dim]\n"
                        "[bold]Q[/bold]      🚪  Salir",
                        id="actions-help"
                    )
                    if not shutil.which("sshpass"):
                        yield Static(
                            "⚠ sshpass no encontrado. Las sesiones SSH interactivas\n"
                            "  con contraseña requieren: sudo apt install sshpass",
                            id="no-sshpass-warn"
                        )
        yield Footer()

    def on_mount(self) -> None:
        """Carga los servidores en el árbol al mostrar la pantalla.

        Usa el config recibido en el constructor, si lo hay, y lo descarta
        después: las recargas con ``R`` siempre leen el archivo.
        """
        self._populate_tree(config=self._initial_config)
        self._initial_config = None

    def _populate_tree(self, reloading: bool = False, config: dict | None = None) -> int | None:
        """Lee el config y reconstruye el árbol de servidores desde cero.

        Crea un nodo por grupo (expandido) y una hoja por servidor con su
        nombre y host. El dict completo del servidor queda en ``node.data``.

        Si el config no existe o tiene errores (``ConfigNotFound`` o
        ``ConfigError``), **no toca el árbol**: quedan los servidores que
        había, y el problema se muestra en una notificación de error que dura
        15 segundos. La app nunca se cierra por un config inválido.

        Los nombres de grupo, servidor y host se escapan, así que pueden tener
        corchetes.

        Args:
            reloading: ``True`` si se llama desde ``R``; solo cambia el texto
                de la notificación de error.
            config: Config ya cargado y validado. Si se pasa, se usa en vez
                de leer el archivo.

        Returns:
            La cantidad de servidores cargados, o ``None`` si el config no se
            pudo leer.
        """
        try:
            if config is None:
                config = cfg.load_config()
        except (cfg.ConfigNotFound, cfg.ConfigError) as e:
            suffix = "\n\nSe mantienen los servidores que estaban cargados." if reloading else ""
            self.notify(
                f"{e}{suffix}",
                title="Error en la configuración",
                severity="error",
                timeout=15,
                markup=False,
            )
            return None
        tree = self.query_one("#server-tree", Tree)
        tree.clear()
        root = tree.root
        root.expand()
        for group in config.get("groups", []):
            group_node = root.add(f"[bold]{escape(str(group['name']))}[/bold]", expand=True)
            for server in group.get("servers", []):
                label = f"{escape(str(server['name']))}  [dim]{escape(str(server['host']))}[/dim]"
                group_node.add_leaf(label, data=server)
        return sum(len(g["servers"]) for g in config["groups"])

    def _find_server_node(self, name: str, host: str):
        """Busca en el árbol la hoja de un servidor por nombre y host.

        Args:
            name: Nombre del servidor.
            host: Host del servidor.

        Returns:
            El nodo, o ``None`` si no está.
        """
        tree = self.query_one("#server-tree", Tree)
        for group_node in tree.root.children:
            for node in group_node.children:
                if node.data and node.data.get("name") == name and node.data.get("host") == host:
                    return node
        return None

    @on(Tree.NodeSelected)
    def on_node_selected(self, event: Tree.NodeSelected) -> None:
        """Actualiza el servidor seleccionado y muestra sus datos.

        Si se selecciona un grupo o la raíz (nodos sin ``data``), se
        deselecciona el servidor y las acciones dejan de tener efecto.

        Args:
            event: Evento con el nodo seleccionado del árbol.
        """
        node = event.node
        if node.data is None:
            self._selected_server = None
            self.query_one("#info-content", Static).update("Seleccioná un servidor.")
            return
        server = node.data
        self._selected_server = server
        has_pw = bool(server.get("password"))
        pw_status = "✓ Configurada" if has_pw else "✗ No definida en config"
        info = (
            f"[bold]{escape(str(server['name']))}[/bold]\n"
            f"Host:      {escape(str(server['host']))}\n"
            f"Usuario:   {escape(str(server['user']))}\n"
            f"Compose:   {escape(str(server.get('docker_compose_path', '~')))}\n"
            f"Contraseña: {pw_status}"
        )
        self.query_one("#info-content", Static).update(info)

    def action_connect_ssh(self) -> None:
        """Suspende la TUI y abre una shell SSH en el servidor (tecla ``C``).

        Va en ``C`` y no en ``Enter`` porque el ``Tree`` tiene el foco y usa
        ``Enter`` para seleccionar el nodo: un binding de ``Enter`` en la
        pantalla nunca llega a ejecutarse.
        """
        if not self._selected_server:
            return
        server = self._selected_server
        with self.app.suspend():
            ssh_ops.open_ssh_session(server["host"], server["user"], server.get("password"))

    def action_docker_menu(self) -> None:
        """Abre el menú Docker del servidor seleccionado (tecla ``D``)."""
        if not self._selected_server:
            return
        self.app.push_screen(DockerMenuScreen(self._selected_server))

    def action_copy_key(self) -> None:
        """Copia la clave SSH pública al servidor seleccionado (tecla ``P``)."""
        if not self._selected_server:
            return
        self._do_copy_key(self._selected_server)

    @work(thread=True)
    def _do_copy_key(self, server: dict) -> None:
        """Worker: ejecuta ``ssh-copy-id`` y muestra el resultado en un modal.

        Args:
            server: Dict del servidor.
        """
        out, err = ssh_ops.copy_ssh_key(server["host"], server["user"], server.get("password"))
        msg = out if not err else f"Error: {err}"
        self.app.call_from_thread(self._show_result, "Copiar clave SSH", msg)

    def _show_result(self, title: str, message: str) -> None:
        """Abre un ``ResultScreen`` con el título y el mensaje dados.

        Args:
            title: Título del modal.
            message: Texto a mostrar.
        """
        self.app.push_screen(ResultScreen(title, message))

    def action_test_connection(self) -> None:
        """Prueba la conexión con el servidor seleccionado (tecla ``T``)."""
        if not self._selected_server:
            return
        self._do_test_connection(self._selected_server)

    @work(thread=True)
    def _do_test_connection(self, server: dict) -> None:
        """Worker: ejecuta ``hostname``, ``whoami`` y ``uptime`` y muestra el resultado.

        Args:
            server: Dict del servidor.
        """
        out, err = ssh_ops.test_connection(server["host"], server["user"], server.get("password"))
        msg = out if not err else f"Error: {err}"
        self.app.call_from_thread(self._show_result, f"Conexión: {server['name']}", msg)

    def action_command_menu(self) -> None:
        """Abre los comandos personalizados del servidor seleccionado (tecla ``X``)."""
        if not self._selected_server:
            return
        self.app.push_screen(CommandMenuScreen(self._selected_server))

    def action_refresh_tree(self) -> None:
        """Vuelve a leer el config y reconstruye el árbol (tecla ``R``).

        Si la recarga funciona, muestra una notificación con la cantidad de
        servidores y vuelve a seleccionar el servidor que estaba seleccionado
        (si sigue existiendo con el mismo nombre y host), ya con sus datos
        actualizados. Si no sigue existiendo, queda sin selección.

        Si el config tiene errores, no cambia nada: el árbol y la selección
        quedan como estaban y se muestra el error (ver ``_populate_tree()``).
        """
        previous = self._selected_server
        count = self._populate_tree(reloading=True)
        if count is None:
            return
        self.notify(f"Configuración recargada: {count} servidores.", timeout=3)
        self._selected_server = None
        self.query_one("#info-content", Static).update("Seleccioná un servidor.")
        if previous:
            node = self._find_server_node(previous["name"], previous["host"])
            if node is not None:
                tree = self.query_one("#server-tree", Tree)
                self.call_after_refresh(lambda: (tree.move_cursor(node), tree.select_node(node)))


# ─── App principal ────────────────────────────────────────────────────────────

class HophopApp(App):
    """Aplicación Textual de hophop.

    Solo define el título y abre ``MainScreen`` al arrancar; toda la lógica
    está en las pantallas. ``Ctrl+C`` sale de la app (el binding no se
    muestra en el footer).
    """

    TITLE = "hophop"
    CSS_PATH = None

    CSS = """
    App {
        background: $background;
    }
    """

    BINDINGS = [Binding("ctrl+c", "quit", "Salir", show=False)]

    def __init__(self, config: dict | None = None):
        """Prepara la app.

        Args:
            config: Config ya cargado y validado (``main()`` lo pasa para no
                leer el archivo dos veces). Si es ``None``, la pantalla
                principal lo lee al mostrarse.
        """
        super().__init__()
        self._config = config

    def on_mount(self) -> None:
        """Muestra la pantalla principal al iniciar la app."""
        self.push_screen(MainScreen(self._config))
