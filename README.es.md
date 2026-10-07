# hophop

[English](README.md) | **Español**

TUI (Terminal User Interface) para gestionar conexiones SSH a múltiples servidores organizados en grupos, con soporte integrado para operaciones Docker y comandos personalizados por servidor.

## Características

- Servidores organizados en grupos
- Sesiones SSH interactivas con una sola tecla (`C`)
- Menú Docker: `ps`, `exec`, logs en vivo con filtro, `compose up` y `restart`, edición de `docker-compose.yml`. Las acciones que reinician o recrean servicios piden confirmación
- Comandos personalizados por servidor (`X`): se ejecutan en una terminal interactiva y te dejan en una shell del servidor al terminar
- Copia de clave SSH pública para dejar de usar contraseñas
- Configuración en YAML, validada al arrancar y recargable sin reiniciar la app (`R`)

## Requisitos

- Python 3.10 o superior
- `pipx` 1.2 o superior
- `sshpass` (opcional): para que las sesiones interactivas usen la contraseña del config. Sin él, `ssh` la pide por teclado

`install.sh` instala `sshpass` y `pipx` si faltan, así que normalmente no hace falta instalarlos a mano.

> **El `pipx` de `apt` en Ubuntu 22.04 no sirve.** Esa versión (1.0.0) construye el paquete con el setuptools del sistema (59.x), que no lee el `pyproject.toml`, y la instalación termina como `UNKNOWN-0.0.0` sin el comando `hophop`. `install.sh` lo detecta y actualiza pipx con pip.

## Instalación

```bash
git clone <repo> hophop
cd hophop
./install.sh
```

El script:

1. Verifica que haya Python 3.10 o superior.
2. Instala `sshpass` si falta (con `apt`).
3. Se asegura de tener `pipx` 1.2 o superior y, si no, lo instala o actualiza.
4. Instala hophop con `pipx` (comando `hophop` en `~/.local/bin`).
5. Crea `~/.config/hophop/config.yaml` a partir de `config.example.yaml` si todavía no existe. Nunca pisa un config existente.

Se puede volver a correr las veces que haga falta: es también la forma de actualizar hophop después de cambiar el código.

Si venís de una instalación anterior (con `.venv/` y el lanzador `./ssf`), el script copia tu `config.yaml` de la carpeta del proyecto a `~/.config/hophop/` si allí no había uno, y te avisa qué archivos viejos podés borrar.

### Instalación manual

```bash
sudo apt install sshpass
python3 -m pip install --user --upgrade pipx
python3 -m pipx ensurepath
pipx install .
cp config.example.yaml ~/.config/hophop/config.yaml   # si no tenés uno
```

### Problemas de instalación

**La instalación dice `Successfully installed UNKNOWN-0.0.0`.** Se está usando un `pipx` viejo. Corré `./install.sh`, o actualizalo a mano y reinstalá:

```bash
python3 -m pip install --user --upgrade pipx
hash -r
pipx --version        # debe ser 1.2 o superior
rm -rf build hophop.egg-info
pipx install . --force
```

Si `pipx --version` sigue mostrando `1.0.0`, el de `apt` está antes en el `PATH`: desinstalalo con `sudo apt remove pipx` o usá `python3 -m pipx`.

**Después de cambiar el código, `hophop` sigue igual.** `pipx` instala una copia del código, no usa la carpeta del proyecto. Reinstalá con `./install.sh` o `pipx install . --force`.

**El comando `hophop` no aparece.** Abrí una terminal nueva para que tome el `PATH` actualizado, o ejecutalo con `~/.local/bin/hophop`.

## Desinstalación

```bash
./uninstall.sh
```

El script:

1. Desinstala hophop de `pipx` (el comando `hophop` y su entorno virtual).
2. Pregunta si borrar tu configuración (`~/.config/hophop/`), que tiene tus servidores y contraseñas. La respuesta por defecto es **no**: si después reinstalás, hophop la vuelve a usar tal cual.
3. Borra los archivos generados en la carpeta del proyecto (`build/`, `*.egg-info`, `__pycache__/`).

No desinstala `sshpass` ni `pipx`, porque pueden usarlos otros programas, y no toca la carpeta del proyecto. Al final lista los restos de instalaciones anteriores (`.venv/`, `ssf`, un `config.yaml` en la carpeta del proyecto) para que los borres a mano si querés.

| Opción | Efecto |
|--------|--------|
| `--purge` | Borra también la configuración, sin preguntar |
| `--keep-config` | Conserva la configuración, sin preguntar |
| `-h`, `--help` | Muestra la ayuda |

Si se ejecuta sin terminal (por ejemplo, desde otro script), nunca borra la configuración salvo que le pases `--purge`.

Para desinstalar a mano: `pipx uninstall hophop` y, si querés, `rm -rf ~/.config/hophop`.

## Configuración

Editá `~/.config/hophop/config.yaml` con tus servidores:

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

  - name: Staging
    servers:
      - name: staging-01
        host: 10.0.0.5
        user: root
        password: otra_contraseña
        docker_compose_path: /srv/docker
```

| Campo | Obligatorio | Descripción |
|-------|-------------|-------------|
| `name` | Sí | Nombre del servidor en el árbol |
| `host` | Sí | IP o hostname |
| `user` | Sí | Usuario SSH |
| `password` | No | Contraseña SSH (texto plano). Sin ella se usan las claves de `~/.ssh` |
| `docker_compose_path` | No | Carpeta remota del `docker-compose.yml`. Por defecto, el home del usuario |
| `commands` | No | Comandos personalizados: lista de `name` + `cmd` |

Cada grupo necesita `name`; `servers` puede faltar o estar vacío.

> El archivo contiene contraseñas en texto plano. Asegurate de restringir permisos: `chmod 600 ~/.config/hophop/config.yaml`

### Primera ejecución y errores del config

- **Si el config no existe**, `hophop` lo crea con una plantilla comentada, te muestra la ruta y sale sin abrir la TUI. Completalo y volvé a ejecutar.
- **Si el config tiene errores** (YAML mal escrito, archivo vacío o datos obligatorios faltantes), `hophop` muestra todos los problemas juntos, con la línea o el grupo y servidor afectado, y sale sin abrir la TUI. Por ejemplo:

  ```
  ✗ Hay errores en ~/.config/hophop/config.yaml:
    • Grupo 'Producción', servidor 'web-01': falta host.
    • Línea 12, columna 5: error de sintaxis (...)
  ```

- **Si recargás con `R` y el config tiene errores**, la app no se cierra: mantiene los servidores que tenía cargados y muestra el error en una notificación. Corregís el archivo y volvés a apretar `R`.

## Uso

```bash
hophop
```

Flujo básico: movete con `↑` / `↓` hasta el servidor, seleccionalo con `Enter` (o con un clic) y usá las teclas de acción. Por ejemplo, `C` te deja directamente en una shell del servidor, sin menús de por medio; al salir con `exit` volvés a hophop.

Las acciones siempre operan sobre el servidor **seleccionado**, el que muestra sus datos en el panel derecho, no sobre el que está resaltado en el árbol. Si no hay ninguno seleccionado, las teclas no hacen nada.

### Atajos de teclado

| Tecla | Acción |
|-------|--------|
| `↑` / `↓` | Navegar la lista de servidores |
| `Enter` | Seleccionar el servidor (muestra sus datos) |
| `C` | Abrir sesión SSH interactiva directa en el servidor |
| `D` | Menú Docker |
| `X` | Comandos personalizados del servidor |
| `T` | Probar conexión (hostname / whoami / uptime) |
| `P` | Copiar tu clave SSH pública al servidor |
| `R` | Recargar configuración (mantiene el servidor seleccionado) |
| `Q` | Salir |
| `Esc` | Cerrar modal / volver |

### Menú Docker (`D`)

| # | Comando | Cómo se ejecuta |
|---|---------|-----------------|
| 1 | Editar `docker-compose.yml` en el servidor (nano) | Interactivo |
| 2 | `docker ps \| grep <nombre>` | Pide el filtro, muestra el resultado en la TUI |
| 3 | `docker compose logs -f --tail 100 <servicio> \| grep <filtro>` | Pide servicio y filtro (opcional), interactivo |
| 4 | `docker compose up --force-recreate -d <servicios>` | Pide los servicios, **pide confirmación** |
| 5 | `docker compose up -d` | **Pide confirmación** |
| 6 | `docker exec` — entrar a un contenedor | Lista los contenedores, interactivo |
| 7 | `docker ps` — listar contenedores | Muestra el resultado en la TUI |
| 8 | `docker compose restart` | **Pide confirmación** |

- **Interactivas** (1, 3, 6): suspenden la TUI y te dan la terminal. En los logs (3) salís con `Ctrl+C` y después `exit`; en el resto, con `exit` o saliendo del programa.
- **Confirmación** (4, 5, 8): muestra el servidor y el comando exacto. El foco arranca en "No"; confirmás con `S` (o `Y`) y cancelás con `N` o `Esc`. En la 4, si dejás vacía la lista de servicios, se recrean **todos** y la confirmación lo avisa.

### Comandos personalizados (`X`)

Lista los comandos definidos en `commands` para el servidor seleccionado. Al elegir uno, la TUI se suspende, el comando corre con salida en vivo y al terminar quedás en una shell del servidor. Salís con `exit` o `Ctrl+D` para volver a la TUI.

## Estructura del proyecto

```
hophop/
├── ssh_facility/
│   ├── __init__.py      # Versión del paquete (__version__)
│   ├── main.py          # Punto de entrada (comando `hophop`): valida el config y abre la TUI
│   ├── app.py           # TUI: pantallas y lógica de interfaz
│   ├── config.py        # Carga y validación del config YAML
│   ├── crypto.py        # Vault cifrado (presente, sin uso activo)
│   └── ssh_ops.py       # Operaciones SSH y Docker (paramiko + ssh/sshpass)
├── config.example.yaml  # Plantilla de configuración (sin credenciales reales)
├── install.sh           # Instalador (sshpass, pipx, hophop y config inicial)
├── uninstall.sh         # Desinstalador (pipx y, opcionalmente, el config)
├── run.py               # Ejecutar desde el código sin instalar: python3 run.py
├── pyproject.toml       # Definición del paquete: dependencias y entry point
├── requirements.txt     # Solo `-e .`: instalación editable para desarrollo
├── LICENSE              # Texto de la licencia GPL-3.0
├── .gitignore
├── CLAUDE.md            # Contexto técnico del proyecto
├── README.md            # README en inglés (el que muestra GitHub)
└── README.es.md         # README en castellano
```

### Desarrollo

Para trabajar sobre el código sin reinstalar después de cada cambio:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt   # instala el proyecto en modo editable
.venv/bin/hophop                            # o: .venv/bin/python run.py
```

### Archivos generados

Estos archivos y carpetas aparecen solos al instalar o ejecutar la app. No se editan, se pueden borrar sin problema (se regeneran) y están excluidos en `.gitignore`.

| Ruta | Se genera al | Contenido |
|------|--------------|-----------|
| `build/` | `pipx install .` | Copia del código usada para construir el paquete. Puede quedar desactualizada respecto a `ssh_facility/` |
| `hophop.egg-info/` | `pipx install .` | Metadatos del paquete: versión, dependencias, entry points, lista de archivos incluidos |
| `ssh_facility/__pycache__/` | Ejecutar la app | Bytecode compilado (`.pyc`), uno por versión de Python usada |

Para limpiarlos:

```bash
rm -rf build hophop.egg-info ssh_facility/__pycache__
```

### Archivos fuera del proyecto

| Ruta | Descripción |
|------|-------------|
| `~/.config/hophop/config.yaml` | Configuración real con servidores y contraseñas. Nunca versionar |
| `~/.local/share/pipx/venvs/hophop/` | Entorno virtual donde `pipx` instala la app. En instalaciones hechas con versiones viejas de pipx puede estar en `~/.local/pipx/venvs/hophop/` |
| `~/.local/bin/hophop` | Ejecutable que crea `pipx` |

## Dependencias

| Librería | Uso |
|----------|-----|
| `textual` 8.x | TUI interactivo |
| `paramiko` | Ejecución de comandos remotos no interactivos |
| `pyyaml` | Lectura de la configuración |
| `sshpass` *(sistema, opcional)* | Sesiones SSH interactivas con contraseña |

## Licencia

Copyright (C) 2026 @nicoled95

hophop es software libre: podés redistribuirlo y modificarlo bajo los términos de la [GNU General Public License](LICENSE), versión 3 o (a tu elección) cualquier versión posterior, publicada por la Free Software Foundation.

En resumen: podés usar, estudiar, modificar y compartir hophop. Si distribuís una versión modificada, tiene que publicarse también bajo GPL-3.0 o posterior, con su código fuente, y conservando los avisos de copyright de los autores originales.

hophop se distribuye sin ninguna garantía. Ver el archivo [LICENSE](LICENSE) para el texto completo.
