# hophop — Contexto del proyecto

## Qué es

TUI en Python para gestionar conexiones SSH a servidores agrupados, con menú Docker integrado y comandos personalizados por servidor. Se instala con `./install.sh` (que usa `pipx install .`) y se ejecuta con `hophop`.

**Instalación:** el `pipx` de `apt` en Ubuntu 22.04 (1.0.0) construye con el setuptools del sistema (59.x), que no lee `[project]` del `pyproject.toml`: el resultado es `Successfully installed UNKNOWN-0.0.0` y no aparece el comando `hophop`. El `pyproject.toml` está bien, el problema es el pipx. Solución: `python3 -m pip install --user --upgrade pipx`, borrar `build/` y `hophop.egg-info/`, y `pipx install . --force`. Después de cada cambio en el código hay que reinstalar (`./install.sh` o `pipx install . --force`), porque pipx usa una copia, no la carpeta del proyecto.

**`install.sh`:** verifica Python ≥ 3.10, instala `sshpass` con apt si falta, se asegura de tener pipx ≥ 1.2 (`PIPX_MIN`; si no, `pip install --user --upgrade pipx`, y si pip está bloqueado por PEP 668 cae al pipx de apt), limpia `build/` y `*.egg-info`, corre `python3 -m pipx install . --force` y crea `~/.config/hophop/config.yaml` desde `ssh_facility/config.example.yaml` solo si no existe (si existe un `./config.yaml` de la instalación vieja, copia ese). Usa siempre `python3 -m pipx` para tomar el pipx de `~/.local` aunque el de apt esté antes en el `PATH`. Opción `--pypi`: pasa `--pip-args="--index-url https://pypi.org/simple"` a pipx; si la instalación falla sin `--pypi`, el script sugiere usarla (nunca sale a PyPI por su cuenta, por las políticas de red de la empresa).

**Mirror de pip de la empresa:** el autor tiene pip configurado con el índice de su empresa (`global.index-url`, `global.extra-index-url`, `global.trusted-host`; no pedir ni mostrar las URLs). En Ubuntu 24.04 con Python 3.12, ese mirror hizo fallar `pipx install .` con `pip seemed to fail to build package: pycparser` (dependencia de paramiko vía cffi); con `--index-url https://pypi.org/simple` funcionó. Es un problema del mirror, no del proyecto. No tocar la configuración de pip del autor. Es idempotente. Avisa, sin borrarlos, de los restos de la instalación vieja (`.venv/`, `ssf`, `./config.yaml`).

**Autor y repositorio:** @nicoled95 (usuario de GitHub). Repo: https://github.com/nicoled95/hophop. Los encabezados de copyright usan `Copyright (C) 2026 @nicoled95`, y las URLs de los README apuntan a ese repo. Usar siempre estos valores en archivos nuevos o actualizados; no volver a poner marcadores como `TU_NOMBRE` o `TU_USUARIO`.

**Licencia:** GPL-3.0-or-later (texto completo en `LICENSE`). Cada archivo de código (`.py`, `install.sh`) empieza con un encabezado de copyright + `SPDX-License-Identifier: GPL-3.0-or-later`; los archivos nuevos tienen que llevarlo también (en scripts con shebang, va después del shebang; en `.py`, antes del docstring). En `pyproject.toml` se declara con `license` + `license-files`, que requieren setuptools ≥ 77.

**Documentación bilingüe:** `README.md` está en inglés (es el que muestra GitHub y el que usa `pyproject.toml` como `readme`) y `README.es.md` en castellano. Tienen el mismo contenido y la misma estructura de secciones, con un selector de idioma arriba (`**English** | [Español](README.es.md)` y al revés). **Cualquier cambio en uno se hace también en el otro, en el mismo paso.** Los comandos, bloques de código, rutas y teclas son iguales en los dos; los ejemplos de config se adaptan al idioma (por ejemplo, grupo "Production" / "Producción"). El README en inglés aclara que la interfaz de la app está en castellano. `CLAUDE.md`, los mensajes de la TUI, los docstrings y `install.sh` siguen en castellano.

**`uninstall.sh`:** desinstala hophop de pipx (`python3 -m pipx`, o `pipx` si no está), pregunta si borrar `~/.config/hophop/` (por defecto **no**; sin terminal nunca borra salvo `--purge`), y borra `build/`, `*.egg-info` y `__pycache__/` del proyecto. Opciones: `--purge`, `--keep-config`, `-h`. No desinstala sshpass ni pipx ni toca la carpeta del proyecto; solo lista los restos viejos (`.venv/`, `ssf`, `./config.yaml`, `~/.ssh_facility/`).

## Releases y binario

- **`build.sh`**: genera en `dist/` el binario único (`hophop-linux-<arch>`, PyInstaller `--onefile --collect-all textual`), el wheel y `SHA256SUMS`. Usa `.venv-build/` (se reutiliza; `--clean` lo recrea). El `.spec` y los temporales de PyInstaller van a `build/pyinstaller/` (`--specpath`), no a la raíz. Al final ejecuta `dist/hophop-linux-<arch> --version` y falla si no responde `hophop <versión>`. Entry point de PyInstaller: `run.py` → `main()`.
- **`.github/workflows/release.yml`**: se dispara con tags `v*`. Verifica que el tag sea `v<__version__>` (o `v<__version__>-<sufijo>`, que se publica como pre-release), corre `bash build.sh` en **ubuntu-22.04** (por la glibc: el binario funciona en 22.04 y posteriores) y crea el release con `gh release create ... --generate-notes`. Necesita `permissions: contents: write`.
- **`hophop --version` / `--help`**: `main.py` usa argparse. `HophopApp` se importa dentro de `main()` para que `--version` no cargue Textual. `build.sh` depende de `--version` para verificar el binario: no quitarlo.
- **`uninstall.sh`** también borra un binario de release en `~/.local/bin/hophop` (archivo normal; el de pipx es un symlink).
- Releases: subir `__version__` en `ssh_facility/__init__.py` → commit → `git tag vX.Y.Z` → `git push origin vX.Y.Z`. Detalle completo en la sección "Releases" de los README.
- La plantilla del config va dentro del binario con `--add-data ssh_facility/config.example.yaml:ssh_facility`. `build.sh` lo verifica: ejecuta el binario con un `HOME` vacío y falla si el config creado no es idéntico a la plantilla. (En el primer release de prueba, `v0.1.0-rc1`, el binario creaba un config vacío porque la plantilla estaba escrita en `config.py`; se corrigió.)
- Probado: el binario (~21 MB) arranca, crea el config con los servidores de ejemplo y abre la TUI en una terminal real sin depender del Python del sistema.

## Stack

- `textual` 8.x — TUI interactivo
- `paramiko` — comandos remotos no interactivos (docker ps, compose, etc.)
- `pyyaml` — configuración de servidores
- `sshpass` (sistema) — sesiones SSH interactivas con contraseña

## Seguridad

**No leer ningún archivo `config.yaml` sea donde sea que esté.** El archivo de configuración con contraseñas e IPs vive en `~/.config/hophop/config.yaml`. Contiene credenciales en texto plano. El `.claudeignore` lo excluye del contexto automático, pero no impide la lectura explícita — esta instrucción es la protección real.

## Configuración de servidores

Las contraseñas van en texto plano en `~/.config/hophop/config.yaml`:

```yaml
groups:
  - name: Producción
    servers:
      - name: web-01
        host: 192.168.1.10
        user: ubuntu
        password: mi_contraseña
        docker_compose_path: /opt/app
        commands:
          - name: Ver logs nginx
            cmd: docker logs -f nginx
          - name: Uso de disco
            cmd: df -h
```

La contraseña se lee con `server.get("password")` en cada operación SSH. El campo `docker_compose_path` indica dónde está el `docker-compose.yml` en el servidor remoto. Si está vacío o ausente, `expand_path()` en `ssh_ops.py` cae a `$HOME`. El campo `commands` es opcional: lista de comandos personalizados con `name` y `cmd`.

### Carga y errores del config

`config.load_config()` lee y valida el config. La plantilla vive en `ssh_facility/config.example.yaml` y se lee con `importlib.resources` (`config.config_template()`); es package-data en `pyproject.toml`. Si se modifica, tiene que seguir pasando la validación (los servidores de ejemplo se cargan tal cual). `load_config()` nunca crea ni modifica el archivo. Lanza dos excepciones, con mensajes listos para mostrar al usuario:

- `ConfigNotFound`: el archivo no existe.
- `ConfigError`: YAML mal escrito (con línea y columna), archivo vacío, o datos faltantes. Valida que haya `groups`, que cada grupo tenga `name`, cada servidor `name`, `host` y `user`, y cada comando `name` y `cmd`. Junta todos los problemas en un solo mensaje (`error.problems` tiene la lista).

Quién maneja cada caso:

- **Al arrancar** (`main.py`): si falta el config, lo crea con `create_default_config()`, que copia la plantilla `ssh_facility/config.example.yaml` (servidores de ejemplo + comentarios por campo), avisa la ruta y sale con código 1. Si tiene errores, los imprime en stderr y sale con código 1. No abre la TUI en ninguno de los dos casos. `run.py` pasa por `main()`, así que se comporta igual. Si el config está bien, se lo pasa a `HophopApp(config)` → `MainScreen(config)`, que arma el árbol con él sin volver a leer el archivo.
- **Al recargar con `R`** (`MainScreen._populate_tree()`): captura las dos excepciones, **no toca el árbol** y muestra el error con `self.notify(..., severity="error", markup=False)`. La app nunca se cierra por un config inválido. Si la recarga funciona, vuelve a seleccionar el servidor que estaba seleccionado (por `name` + `host`) con sus datos actualizados.

`save_config()` y `config_path()` existen pero no se usan.

## Decisión de diseño: contraseñas en texto plano (sin cifrado)

Las contraseñas van en texto plano en el YAML, para simplificar el flujo diario: sin contraseña maestra al iniciar, sin modales para guardar credenciales.

Hubo un módulo `ssh_facility/crypto.py` con un vault cifrado (Fernet + PBKDF2HMAC, contraseñas en `~/.ssh_facility/passwords.enc`, protegidas por una contraseña maestra pedida al arrancar). No se usaba y **se eliminó del proyecto**. `uninstall.sh` solo avisa si queda un `~/.ssh_facility/` de una versión anterior.

**Si en el futuro se quiere cifrar las contraseñas**, la alternativa más simple es la librería `keyring` (llavero del sistema: GNOME Keyring, KWallet): sin contraseña maestra propia ni archivos cifrados que mantener. Reimplementar el vault implicaría:
1. Agregar la dependencia (`cryptography` o `keyring`) a `pyproject.toml`
2. Crear las pantallas para desbloquear el vault y guardar contraseñas en `app.py`
3. En `HophopApp.on_mount()`, pasar por esa pantalla antes de `MainScreen`
4. En `MainScreen`, leer la contraseña del vault en vez de `server.get("password")`
5. Quitar el campo `password` del YAML

Cualquier cambio en esto está dentro de lo que el autor pidió no tocar sin que lo pida (ver Pendientes).

## Estructura de archivos relevantes

```
LICENSE           # GPL-3.0 (texto oficial)
README.md         # README en inglés (principal en GitHub)
README.es.md      # README en castellano; mantener sincronizado con README.md
uninstall.sh      # desinstalador: pipx uninstall + config opcional (--purge / --keep-config)
build.sh          # genera dist/: binario PyInstaller, wheel y SHA256SUMS (usa .venv-build/)
.github/workflows/release.yml  # publica el release al subir un tag v*
install.sh        # instalador: sshpass, pipx ≥ 1.2, pipx install ., config inicial
pyproject.toml    # definición del paquete — entry point: hophop → ssh_facility.main:main
                  # única fuente de dependencias; la versión se lee de ssh_facility.__version__
requirements.txt  # solo `-e .`: instala el proyecto editable en un venv de desarrollo
run.py            # entry point alternativo para desarrollo — python3 run.py
ssh_facility/
├── __init__.py   # __version__ (única fuente de la versión)
├── app.py        # TUI: todas las pantallas
├── config.py     # load_config() — lee y valida ~/.config/hophop/config.yaml
├── config.example.yaml  # plantilla del config; única fuente: la usan main.py (vía config.config_template()), install.sh y el binario
├── ssh_ops.py    # toda la lógica SSH y Docker
└── main.py       # entry point principal — función main()
```

## Pantallas en app.py

| Clase | Descripción |
|-------|-------------|
| `MainScreen` | Pantalla principal: árbol 50/50 de servidores + panel de info y acciones |
| `DockerMenuScreen` | Menú Docker modal a pantalla completa |
| `ConfirmScreen` | Modal genérico Sí/No (`ModalScreen[bool]`). Foco inicial en "No"; `S`/`Y` confirman, `N`/`Esc` cancelan. Se usa con `push_screen(ConfirmScreen(título, mensaje), callback)` |
| `ContainerSelectScreen` | Lista contenedores para `docker exec` |
| `CommandMenuScreen` | Lista comandos personalizados del servidor (desde config.yaml) |
| `ResultScreen` | Modal genérico para mostrar output (test de conexión, copy-key). Usa `RichLog` con altura calculada en `on_mount()` (máx. 20 líneas), porque `RichLog` no soporta `height: auto` |

El panel derecho de `MainScreen` usa `VerticalScroll` (no `Vertical`) para permitir scroll cuando la terminal es chica.
El `Horizontal` principal tiene `id="main-layout"` con `height: 1fr` para llenar la terminal verticalmente.

## Atajos de teclado — MainScreen

| Tecla | Acción |
|-------|--------|
| `Enter` | Seleccionar el servidor resaltado (lo maneja el `Tree`, no la pantalla) |
| `C` | Abrir sesión SSH interactiva completa (`app.suspend()`) |
| `D` | Menú Docker |
| `X` | Comandos personalizados del servidor |
| `T` | Probar conexión (hostname / whoami / uptime) |
| `P` | Copiar clave SSH pública al servidor |
| `R` | Recargar config.yaml |
| `Q` | Salir |

Las acciones operan sobre `self._selected_server`, que se actualiza solo con `Tree.NodeSelected` (`Enter` o clic), no con `NodeHighlighted` (mover el cursor con las flechas). Sin servidor seleccionado, las acciones retornan sin hacer nada.

**`C` es la única forma de abrir la shell SSH, no tocarla.** El `Tree` tiene el foco y consume `Enter` para seleccionar el nodo, así que un `Binding("enter", ...)` en `MainScreen` nunca se ejecuta. En una revisión anterior se eliminó `C` creyendo que era un alias de `Enter` y el usuario se quedó sin forma de entrar por SSH; se restauró.

## Menú Docker (DockerMenuScreen)

```
[1] Editar docker-compose.yml (nano)                        ← app.suspend()
[2] docker ps | grep <nombre>                               ← input de filtro, paramiko, output en TUI
[3] docker compose logs -f --tail 100 <servicio> | grep     ← 2 inputs: servicio + filtro opcional, app.suspend()
[4] docker compose up --force-recreate -d <servicios>       ← input de servicios, ConfirmScreen, paramiko
[5] docker compose up -d                                    ← ConfirmScreen, paramiko
[6] docker exec — entrar a contenedor                       ← ContainerSelectScreen → app.suspend()
[7] docker ps — listar contenedores                         ← paramiko, output en TUI
[8] docker compose restart                                  ← ConfirmScreen, paramiko
```

`docker compose stop` se sacó del menú (nunca estuvo implementado) y `restart` pasó de [9] a [8].

- **Confirmaciones**: [4], [5] y [8] pasan por `DockerMenuScreen._confirm_compose(title, question, action, compose_path)`, que muestra servidor + comando exacto y solo ejecuta si se confirma; si se cancela, el foco vuelve a la lista. En [4] con la lista de servicios vacía se recrean todos y la pregunta dice "TODOS". Para proteger otra acción de compose, llamar a `_confirm_compose()`.
- **Cancelación**: si el usuario cancela la confirmación, `_update_output()` muestra "Cancelado: no se ejecutó docker compose <action>." para que no parezca que la opción no hizo nada (el foco arranca en "No", así que un `Enter` cancela).
- **Timeouts de paramiko** (`ssh_ops.py`): `run_remote_command(..., timeout=DEFAULT_TIMEOUT)` con 30 s; `docker_compose_action()` usa `COMPOSE_TIMEOUT` = 600 s. Compose escribe el progreso solo en stderr, así que stdout no recibe nada hasta el final: con 30 s, cualquier recreación o reinicio de más de 30 s se cortaba. `TimeoutError` se devuelve como mensaje explicando que el comando puede seguir corriendo.
- **`NoValidConnectionsError`**: se importa de `paramiko.ssh_exception`; **no existe** como `paramiko.NoValidConnectionsError` (en ninguna versión de 3.x a 5.x). El código original usaba `except paramiko.NoValidConnectionsError`, y al evaluar ese `except` cualquier error que no fuera de autenticación (host caído, timeout) se convertía en `AttributeError` dentro del worker y **cerraba la app**. Era la causa de que la opción [4] "no anduviera" con recreaciones de más de 30 s.
- **Inputs**: `_hide_inputs()` oculta **y vacía** los cuatro inputs. Se llama al elegir cualquier opción y al confirmar [2] y [4], así nunca queda un input viejo visible ni un valor anterior cargado.
- **Etiqueta de error** (`#docker-error`): `_update_output()` la escribe si `is_error` y la vacía si no.

La opción [3] de logs pide primero el nombre del servicio, luego el filtro grep (opcional — Enter para omitir). El comando se construye como `cd <compose_path> && docker compose logs -f --tail 100 <servicio> | grep --line-buffered '<filtro>'`. Se ejecuta con `app.suspend()` (interactivo). Ctrl+C para salir de los logs, luego `exit` para volver al TUI.

## Comandos personalizados (CommandMenuScreen)

Al seleccionar un comando: `dismiss()` + `call_after_refresh` + `app.suspend()` + `ssh_ops.run_interactive_command()`. El comando remoto se ejecuta como `bash -c '<cmd>; exec bash'` para que el output quede visible y el usuario pueda seguir trabajando en la shell. Sale con `exit` o `Ctrl+D` para volver al TUI.

## Patrones importantes en app.py

- Comandos no interactivos: `@work(thread=True)` + `self.app.call_from_thread()` (no `self.call_from_thread()` — cambia en textual 8.x)
- Sesiones interactivas (SSH shell, docker exec, nano): `with self.app.suspend()`
- **dismiss() + suspend() desde un ModalScreen**: NO llamar `suspend()` directamente después de `dismiss()` — el dismiss es asíncrono y el suspend falla. Usar `call_after_refresh`:
  ```python
  self.dismiss()
  self.app.call_after_refresh(lambda: self._run_interactive(cmd))
  ```
  Lo usan `CommandMenuScreen` (comandos personalizados) y `ContainerSelectScreen` (`docker exec`). `ContainerSelectScreen` tenía el patrón viejo (`dismiss()` + `suspend()` directo) y funcionaba igual porque el timing le jugaba a favor; se corrigió para no depender de eso. Cualquier modal nuevo que abra una sesión interactiva al cerrarse tiene que usar este patrón.
- **Comandos interactivos que terminan rápido**: usar `bash -c '<cmd>; exec bash'` para que el output quede visible y el usuario quede en una shell antes de volver al TUI
- El árbol guarda el dict completo del servidor en `node.data`
- **Texto del config o de servidores en la TUI**: escaparlo con `rich.markup.escape()` (árbol, títulos, panel de info) o usar widgets con `markup=False` (`RichLog`, `Label`, `notify`). Si no, un nombre con corchetes se interpreta como markup de Rich y se muestra mal
- Para obtener el nombre de contenedor seleccionado: `event.item.id.removeprefix("c-")` (en textual 8.x `Label.renderable` no existe)
- `action_quit` debe definirse explícitamente en `MainScreen` llamando `self.app.exit()` — en textual 8.x los bindings de Screen no alcanzan el quit del App automáticamente
- Sesiones interactivas nuevas en `ssh_ops.py`: armar el comando con `_ssh_command(host, user, password, remote_cmd)`, que agrega `sshpass` si corresponde, `SSH_OPTS` y `-t` cuando hay comando remoto. No repetir esa lógica
- Paths remotos con `~`: usar `ssh_ops.expand_path()` que reemplaza `~` por `$HOME` antes de enviar el comando

## Compatibilidad textual 8.x

Estos cambios fueron necesarios al migrar de textual <0.60 a 8.x:
- `self.call_from_thread()` → `self.app.call_from_thread()`
- `label.renderable` → leer desde `item.id`
- `action_quit` en Screen no propaga al App sin definición explícita
- `ScrollableContainer(Static(...))` no hace scroll con teclado — usar `RichLog` para output con scroll. `RichLog` usa `.clear()` + `.write(text)` en lugar de `.update(text)`, y recibe foco con `.focus()` después de escribir
- `TextArea` no expande con `height: 1fr` — no usarlo para output de comandos, usar `RichLog`
- Para copiar texto del output: `Shift+drag` con el mouse en la terminal (selección nativa del terminal, bypasea el TUI)

## Pendientes

Estado al cierre de la última sesión de revisión. Versión: 0.1.0.

**Antes de publicar**
- `authors` en `pyproject.toml`: lo completa el autor.
- Probar el workflow de release por primera vez con un tag de pre-release (por ejemplo `v0.1.0-rc1`) antes del primer release real.
- Reemplazar el "pipx 1.2 o superior" (README y `PIPX_MIN` en `install.sh`) por la versión mínima realmente probada. Se sabe que 1.0.0 falla; 1.2 es una estimación.
- Verificar si existe el `.claudeignore` que menciona la sección Seguridad (no apareció en el listado del proyecto; `tree` no muestra ocultos).

**Para más adelante**
- Binario para ARM (`hophop-linux-arm64`): agregar al workflow una matriz con un runner `ubuntu-22.04-arm` y un job que junte los archivos antes de crear el release.
- Traducir al inglés los docstrings y comentarios del código, y evaluar traducir o hacer multilenguaje la interfaz (textos de la TUI, mensajes de `config.py` y de `install.sh`).
- `ssh_ops.py`:
  - `open_docker_exec()` usa siempre `bash`: falla en contenedores sin bash (Alpine). Se podría caer a `sh`.
  - El nombre del compose está fijo como `docker-compose.yml` (nano). No contempla `compose.yaml`.
  - `docker_ps()` con grep sin coincidencias devuelve `("", "")`: la TUI muestra el output vacío sin ningún mensaje.
  - Los comandos con comillas simples se rompen (`bash -c '<cmd>; exec bash'`, filtro de logs, grep de `docker ps`). Se resolvería con `shlex.quote()`.
  - Los paths de compose con espacios se rompen: `expand_path()` no les pone comillas.
- Opcional: tests.

**Descartado por decisión del autor** (no tocar sin que lo pida)
- Todo lo relacionado con contraseñas y seguridad: contraseña visible en `ps` por `sshpass -p`, `shell=True` en `copy_ssh_key()`, `StrictHostKeyChecking=no` / `AutoAddPolicy`, permisos `chmod 600` del config.
