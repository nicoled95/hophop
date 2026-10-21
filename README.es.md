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

El binario de los releases solo necesita Linux x86_64 con glibc 2.35 o superior (Ubuntu 22.04, Debian 12 y posteriores). Para instalar desde el código:

- Python 3.10 o superior
- `pipx` 1.2 o superior
- `sshpass` (opcional): para que las sesiones interactivas usen la contraseña del config. Sin él, `ssh` la pide por teclado

`install.sh` instala `sshpass` y `pipx` si faltan, así que normalmente no hace falta instalarlos a mano.

> **El `pipx` de `apt` en Ubuntu 22.04 no sirve.** Esa versión (1.0.0) construye el paquete con el setuptools del sistema (59.x), que no lee el `pyproject.toml`, y la instalación termina como `UNKNOWN-0.0.0` sin el comando `hophop`. `install.sh` lo detecta y actualiza pipx con pip.

## Instalación

### Desde un release (binario único)

Es la forma más fácil: descargás el binario de la página de [Releases](https://github.com/nicoled95/hophop/releases). No necesita Python ni pipx.

```bash
mkdir -p ~/.local/bin
curl -fL https://github.com/nicoled95/hophop/releases/latest/download/hophop-linux-x86_64 -o ~/.local/bin/hophop
chmod +x ~/.local/bin/hophop
hophop --version
```

Para verificar la descarga antes de instalarla, usá el archivo `SHA256SUMS` publicado en el mismo release:

```bash
curl -fLO https://github.com/nicoled95/hophop/releases/latest/download/hophop-linux-x86_64
curl -fLO https://github.com/nicoled95/hophop/releases/latest/download/SHA256SUMS
sha256sum -c SHA256SUMS --ignore-missing
install -m 755 hophop-linux-x86_64 ~/.local/bin/hophop
```

Opcionalmente, instalá `sshpass` (`sudo apt install sshpass`) para que las sesiones interactivas usen la contraseña del config. En la primera ejecución, hophop crea el config con servidores de ejemplo y te dice dónde está: reemplazalos por los tuyos (ver [Configuración](#configuración)).

Para actualizar, volvé a descargar el binario. Para desinstalar, borralo: `rm ~/.local/bin/hophop`.

Cada release incluye también un wheel (`hophop-<versión>-py3-none-any.whl`) para quien prefiera pipx: `pipx install <URL del wheel>`.

#### Si te mandaron el binario directamente

Si alguien te pasó el archivo `hophop-linux-x86_64` (y en lo posible `SHA256SUMS`), por ejemplo porque el repositorio es privado, estos son los pasos. No necesitás cuenta de GitHub, ni Python, ni pipx.

**1. Instalarlo.** En la carpeta donde guardaste los archivos:

```bash
sha256sum -c SHA256SUMS --ignore-missing   # opcional: verifica que el archivo llegó bien
mkdir -p ~/.local/bin
install -m 755 hophop-linux-x86_64 ~/.local/bin/hophop
hophop --version
```

Si la terminal dice `hophop: command not found`, abrí una terminal nueva o ejecutalo con `~/.local/bin/hophop`. Opcionalmente, instalá `sshpass` (`sudo apt install sshpass`) para que las sesiones interactivas usen la contraseña del config en vez de pedirla.

**2. Primera ejecución.** Ejecutá `hophop`. La primera vez crea el archivo de configuración con servidores de ejemplo, te dice dónde está y sale:

```
⚙ Configuración creada en: /home/<usuario>/.config/hophop/config.yaml
```

**3. Configurar tus servidores.** La configuración siempre está en `~/.config/hophop/config.yaml`, sin importar dónde pusiste el binario. Abrila con cualquier editor:

```bash
nano ~/.config/hophop/config.yaml
chmod 600 ~/.config/hophop/config.yaml     # tiene contraseñas: que solo vos puedas leerla
```

Reemplazá los servidores de ejemplo por los tuyos. El archivo tiene comentarios que explican cada campo, y la sección [Configuración](#configuración) los describe todos. Después volvé a ejecutar `hophop`. Si algo está mal en el archivo, hophop te dice qué línea o qué servidor corregir.

Para cambiar la configuración más adelante, editá el mismo archivo. Si hophop está abierto, apretá `R` para recargarla sin reiniciar.

**4. Actualizarlo.** Cuando te pasen una versión nueva, reemplazá el binario de la misma forma (`install -m 755 hophop-linux-x86_64 ~/.local/bin/hophop`). Tu configuración se mantiene.

**5. Desinstalarlo.** Borrá el binario:

```bash
rm ~/.local/bin/hophop
```

Con eso se va el programa. Tu configuración (servidores y contraseñas) queda en `~/.config/hophop/`, así que si después reinstalás, hophop la vuelve a usar tal cual. Para borrarla también:

```bash
rm -rf ~/.config/hophop
```

No queda nada más en el sistema: el binario se descomprime en una carpeta temporal cada vez que arranca y la borra al cerrarse. Si instalaste `sshpass` solo para hophop, lo podés quitar con `sudo apt remove sshpass`.

### Desde el código

```bash
git clone https://github.com/nicoled95/hophop.git
cd hophop
./install.sh
```

El script:

1. Verifica que haya Python 3.10 o superior.
2. Instala `sshpass` si falta (con `apt`).
3. Se asegura de tener `pipx` 1.2 o superior y, si no, lo instala o actualiza.
4. Instala hophop con `pipx` (comando `hophop` en `~/.local/bin`).
5. Crea `~/.config/hophop/config.yaml` a partir de la plantilla `ssh_facility/config.example.yaml` (con servidores de ejemplo) si todavía no existe. Nunca pisa un config existente.

Se puede volver a correr las veces que haga falta: es también la forma de actualizar hophop después de cambiar el código.

Si tu pip usa el índice de una empresa (mirror) y la instalación falla, `./install.sh --pypi` descarga las dependencias de PyPI público solo para esta instalación (ver [Problemas de instalación](#problemas-de-instalación)).

Si venís de una instalación anterior (con `.venv/` y el lanzador `./ssf`), el script copia tu `config.yaml` de la carpeta del proyecto a `~/.config/hophop/` si allí no había uno, y te avisa qué archivos viejos podés borrar.

### Instalación manual

```bash
sudo apt install sshpass
python3 -m pip install --user --upgrade pipx
python3 -m pipx ensurepath
pipx install .
hophop    # la primera ejecución crea ~/.config/hophop/config.yaml con servidores de ejemplo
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

**La instalación falla con `pip seemed to fail to build package`.** Por ejemplo:

```
Fatal error from pip prevented installation. Full pip output in file:
    ~/.local/state/pipx/log/cmd_..._pip_errors.log

pip seemed to fail to build package:
    pycparser
```

El paquete que nombra (acá `pycparser`, una dependencia de paramiko) no es de hophop. pip no lo encontró ya armado (como wheel) en el índice configurado y falló al intentar construirlo. Suele pasar cuando pip está configurado para usar el índice de una empresa (un mirror, `index-url` / `extra-index-url` en `pip config list`) que no tiene ese paquete completo.

Instalá descargando las dependencias de PyPI público, solo para esta instalación y sin cambiar tu configuración de pip:

```bash
./install.sh --pypi
# o a mano:
pipx install . --force --pip-args="--index-url https://pypi.org/simple"
```

Al reinstalar más adelante, volvé a usar `--pypi`. Si tu red no permite salir a PyPI, instalá el [binario de un release](#desde-un-release-binario-único), que no usa pip, o pedile a quienes administran el mirror que agreguen el paquete que falta.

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

Si instalaste el binario de un release, alcanza con borrarlo: `rm ~/.local/bin/hophop`. `uninstall.sh` también lo detecta y lo borra.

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

- **Si el config no existe**, `hophop` lo crea a partir de la plantilla `config.example.yaml`, con servidores de ejemplo y comentarios que explican cada campo, te muestra la ruta y sale sin abrir la TUI. Reemplazá los servidores de ejemplo por los tuyos y volvé a ejecutar.
- **Si el config tiene errores** (YAML mal escrito, archivo vacío o datos obligatorios faltantes), `hophop` muestra todos los problemas juntos, con la línea o el grupo y servidor afectado, y sale sin abrir la TUI. Por ejemplo:

  ```
  ✗ Hay errores en ~/.config/hophop/config.yaml:
    • Grupo 'Producción', servidor 'web-01': falta host.
    • Línea 12, columna 5: error de sintaxis (...)
  ```

- **Si recargás con `R` y el config tiene errores**, la app no se cierra: mantiene los servidores que tenía cargados y muestra el error en una notificación. Corregís el archivo y volvés a apretar `R`.

## Uso

```bash
hophop             # abre la TUI
hophop --version   # muestra la versión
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
- **Confirmación** (4, 5, 8): muestra el servidor y el comando exacto. El foco arranca en "No", así que `Enter` cancela: confirmás con `S` (o `Y`), o pasás al botón "Sí" con `Tab` / `←` y apretás `Enter`. Cancelás con `N` o `Esc`, y el área de resultados muestra "Cancelado". En la 4, si dejás vacía la lista de servicios, se recrean **todos** y la confirmación lo avisa.
- **Duración**: recrear, levantar o reiniciar servicios puede tardar minutos. hophop espera hasta 10 minutos y muestra el resultado cuando termina; mientras tanto la app sigue respondiendo. Si tarda más, muestra un error que avisa que el comando puede seguir corriendo en el servidor.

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
│   ├── ssh_ops.py       # Operaciones SSH y Docker (paramiko + ssh/sshpass)
│   └── config.example.yaml  # Plantilla del config con servidores de ejemplo (se crea en el primer arranque)
├── install.sh           # Instalador (sshpass, pipx, hophop y config inicial)
├── build.sh             # Genera los archivos del release en dist/ (binario, wheel, checksums)
├── .github/workflows/
│   └── release.yml      # Publica un release en GitHub al subir un tag v*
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
| `dist/` | `./build.sh` | Archivos del release: binario, wheel y `SHA256SUMS` |
| `.venv-build/` | `./build.sh` | Entorno virtual con PyInstaller, se reutiliza entre builds |
| `hophop.spec` | Correr `pyinstaller` a mano | Configuración de PyInstaller. `build.sh` lo crea dentro de `build/`, no en la raíz |

Para limpiarlos:

```bash
rm -rf build dist hophop.egg-info ssh_facility/__pycache__ .venv-build hophop.spec
```

### Archivos fuera del proyecto

| Ruta | Descripción |
|------|-------------|
| `~/.config/hophop/config.yaml` | Configuración real con servidores y contraseñas. Nunca versionar |
| `~/.local/share/pipx/venvs/hophop/` | Entorno virtual donde `pipx` instala la app. En instalaciones hechas con versiones viejas de pipx puede estar en `~/.local/pipx/venvs/hophop/` |
| `~/.local/bin/hophop` | Ejecutable que crea `pipx` |

## Releases

Los releases se generan con `build.sh` y se publican automáticamente con GitHub Actions al subir un tag de versión.

### Generar localmente

```bash
./build.sh            # genera todo en dist/
./build.sh --clean    # además recrea .venv-build/ desde cero
./build.sh --help
```

| Archivo | Descripción |
|---------|-------------|
| `dist/hophop-linux-<arch>` | Binario único (PyInstaller). No necesita Python en la máquina destino |
| `dist/hophop-<versión>-py3-none-any.whl` | Wheel para instalar con pipx |
| `dist/SHA256SUMS` | Checksums para verificar las descargas |

Necesita Python 3.10 o superior con el módulo `venv` (`sudo apt install python3-venv` en Ubuntu/Debian). La primera vez tarda alrededor de un minuto porque instala PyInstaller en `.venv-build/`; las siguientes lo reutilizan. Al final verifica que el binario arranque y responda con la versión correcta. Probalo antes de publicar: `./dist/hophop-linux-x86_64`.

El binario depende de la versión de glibc del sistema donde se compila: funciona en esa versión de Linux y en las más nuevas, no en las más viejas. Por eso los releases oficiales los compila el workflow en Ubuntu 22.04, no tu máquina.

### Publicar una versión nueva

1. Actualizá `__version__` en `ssh_facility/__init__.py`, por ejemplo a `"0.2.0"`.
2. Opcional pero recomendado: corré `./build.sh` y probá el binario.
3. Commit, tag y push:

   ```bash
   git commit -am "Versión 0.2.0"
   git tag v0.2.0
   git push && git push origin v0.2.0
   ```

4. El workflow [`release.yml`](.github/workflows/release.yml) verifica que el tag coincida con la versión, corre `build.sh` en Ubuntu 22.04 y crea el release con los tres archivos y notas generadas automáticamente. Lo podés seguir en la pestaña **Actions** del repo; tarda unos minutos.

Reglas de los tags:

- `v<versión>` (por ejemplo `v0.2.0`) publica un release normal.
- `v<versión>-<sufijo>` (por ejemplo `v0.2.0-rc1`) publica un **pre-release**. Sirve para probar el proceso sin anunciar una versión; `releases/latest` ignora los pre-releases.
- Si el tag no coincide con `__version__`, el workflow falla sin publicar nada.

Si una corrida falla, corregí el problema, borrá el tag y volvé a crearlo:

```bash
git tag -d v0.2.0
git push origin :refs/tags/v0.2.0
# corregir, commitear y volver a taggear
```

El workflow declara el permiso que necesita para crear releases (`contents: write`). Si tu cuenta u organización lo restringe, habilitalo en **Settings → Actions → General → Workflow permissions → Read and write permissions**.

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
