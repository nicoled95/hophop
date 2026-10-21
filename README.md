# hophop

**English** | [Español](README.es.md)

Terminal UI (TUI) to manage SSH connections to multiple servers organized in groups, with built-in Docker operations and custom commands per server.

> **Note:** the app's interface is currently in Spanish. The keyboard shortcuts and everything described here work the same regardless of language.

## Features

- Servers organized in groups
- Interactive SSH sessions with a single key (`C`)
- Docker menu: `ps`, `exec`, live logs with filter, `compose up` and `restart`, editing `docker-compose.yml`. Actions that restart or recreate services ask for confirmation
- Custom commands per server (`X`): they run in an interactive terminal and leave you in a shell on the server when they finish
- Copy your public SSH key to a server to stop using passwords
- YAML configuration, validated at startup and reloadable without restarting the app (`R`)

## Requirements

The release binary only needs Linux x86_64 with glibc 2.35 or later (Ubuntu 22.04, Debian 12 and newer). To install from source:

- Python 3.10 or later
- `pipx` 1.2 or later
- `sshpass` (optional): lets interactive sessions use the password from the config. Without it, `ssh` asks for it at the prompt

`install.sh` installs `sshpass` and `pipx` if they're missing, so you usually don't need to install them by hand.

> **The `apt` version of `pipx` on Ubuntu 22.04 does not work.** That version (1.0.0) builds the package with the system setuptools (59.x), which doesn't read `pyproject.toml`, and the install ends up as `UNKNOWN-0.0.0` with no `hophop` command. `install.sh` detects this and upgrades pipx with pip.

## Installation

### From a release (single binary)

The easiest way: download the binary from the [Releases](https://github.com/nicoled95/hophop/releases) page. It doesn't need Python or pipx.

```bash
mkdir -p ~/.local/bin
curl -fL https://github.com/nicoled95/hophop/releases/latest/download/hophop-linux-x86_64 -o ~/.local/bin/hophop
chmod +x ~/.local/bin/hophop
hophop --version
```

To verify the download before installing it, use the `SHA256SUMS` file published in the same release:

```bash
curl -fLO https://github.com/nicoled95/hophop/releases/latest/download/hophop-linux-x86_64
curl -fLO https://github.com/nicoled95/hophop/releases/latest/download/SHA256SUMS
sha256sum -c SHA256SUMS --ignore-missing
install -m 755 hophop-linux-x86_64 ~/.local/bin/hophop
```

Optionally install `sshpass` (`sudo apt install sshpass`) so interactive sessions use the password from the config. On the first run, hophop creates the config with example servers and tells you where it is: replace them with yours (see [Configuration](#configuration)).

To update, download the binary again. To uninstall, delete it: `rm ~/.local/bin/hophop`.

Each release also includes a wheel (`hophop-<version>-py3-none-any.whl`) for those who prefer pipx: `pipx install <wheel URL>`.

#### If you received the binary directly

If someone sent you the `hophop-linux-x86_64` file (and ideally `SHA256SUMS`), for example because the repository is private, these are the steps. You don't need a GitHub account, Python or pipx.

**1. Install it.** In the folder where you saved the files:

```bash
sha256sum -c SHA256SUMS --ignore-missing   # optional: checks the file arrived intact
mkdir -p ~/.local/bin
install -m 755 hophop-linux-x86_64 ~/.local/bin/hophop
hophop --version
```

If the terminal says `hophop: command not found`, open a new terminal or run it as `~/.local/bin/hophop`. Optionally install `sshpass` (`sudo apt install sshpass`) so interactive sessions use the password from the config instead of asking for it.

**2. First run.** Run `hophop`. The first time, it creates the configuration file with example servers, tells you where it is and exits:

```
⚙ Configuración creada en: /home/<user>/.config/hophop/config.yaml
```

**3. Configure your servers.** The configuration always lives in `~/.config/hophop/config.yaml`, no matter where you put the binary. Open it with any editor:

```bash
nano ~/.config/hophop/config.yaml
chmod 600 ~/.config/hophop/config.yaml     # it holds passwords: only you can read it
```

Replace the example servers with yours. The file has comments explaining each field, and the [Configuration](#configuration) section describes them all. Then run `hophop` again. If something is wrong in the file, hophop tells you which line or server to fix.

To change the configuration later, edit the same file. If hophop is open, press `R` to reload it without restarting.

**4. Update it.** When you get a new version, replace the binary the same way (`install -m 755 hophop-linux-x86_64 ~/.local/bin/hophop`). Your configuration is kept.

**5. Uninstall it.** Delete the binary:

```bash
rm ~/.local/bin/hophop
```

That removes the program. Your configuration (servers and passwords) stays in `~/.config/hophop/`, so if you reinstall later hophop picks it up as it was. To delete it too:

```bash
rm -rf ~/.config/hophop
```

Nothing else is left on the system: the binary unpacks itself into a temporary folder each time it runs and deletes it when it exits. If you installed `sshpass` only for hophop, you can remove it with `sudo apt remove sshpass`.

### From source

```bash
git clone https://github.com/nicoled95/hophop.git
cd hophop
./install.sh
```

The script:

1. Checks for Python 3.10 or later.
2. Installs `sshpass` if missing (with `apt`).
3. Makes sure `pipx` 1.2 or later is available, installing or upgrading it if needed.
4. Installs hophop with `pipx` (the `hophop` command goes to `~/.local/bin`).
5. Creates `~/.config/hophop/config.yaml` from the `ssh_facility/config.example.yaml` template (with example servers) if it doesn't exist yet. It never overwrites an existing config.

You can run it as many times as you need: it's also how you update hophop after changing the code.

If your pip uses a company index (mirror) and the install fails, `./install.sh --pypi` downloads the dependencies from the public PyPI for this install only (see [Troubleshooting](#troubleshooting)).

If you're coming from an older install (with `.venv/` and the `./ssf` launcher), the script copies your `config.yaml` from the project folder to `~/.config/hophop/` if there wasn't one there, and tells you which old files you can delete.

### Manual installation

```bash
sudo apt install sshpass
python3 -m pip install --user --upgrade pipx
python3 -m pipx ensurepath
pipx install .
hophop    # the first run creates ~/.config/hophop/config.yaml with example servers
```

### Troubleshooting

**The install says `Successfully installed UNKNOWN-0.0.0`.** An old `pipx` is being used. Run `./install.sh`, or upgrade it by hand and reinstall:

```bash
python3 -m pip install --user --upgrade pipx
hash -r
pipx --version        # must be 1.2 or later
rm -rf build hophop.egg-info
pipx install . --force
```

If `pipx --version` still shows `1.0.0`, the `apt` version comes first in your `PATH`: remove it with `sudo apt remove pipx` or use `python3 -m pipx`.

**The install fails with `pip seemed to fail to build package`.** For example:

```
Fatal error from pip prevented installation. Full pip output in file:
    ~/.local/state/pipx/log/cmd_..._pip_errors.log

pip seemed to fail to build package:
    pycparser
```

The package named there (here `pycparser`, a paramiko dependency) isn't part of hophop. pip couldn't find it prebuilt (as a wheel) in the configured index and failed trying to build it. It usually happens when pip is configured to use a company index (a mirror, `index-url` / `extra-index-url` in `pip config list`) that doesn't have that package complete.

Install by downloading the dependencies from the public PyPI, for this install only and without changing your pip configuration:

```bash
./install.sh --pypi
# or by hand:
pipx install . --force --pip-args="--index-url https://pypi.org/simple"
```

When reinstalling later, use `--pypi` again. If your network doesn't allow access to PyPI, install the [release binary](#from-a-release-single-binary), which doesn't use pip, or ask the mirror's admins to add the missing package.

**After changing the code, `hophop` still behaves the same.** `pipx` installs a copy of the code; it doesn't use the project folder. Reinstall with `./install.sh` or `pipx install . --force`.

**The `hophop` command is not found.** Open a new terminal so it picks up the updated `PATH`, or run it as `~/.local/bin/hophop`.

## Uninstall

```bash
./uninstall.sh
```

The script:

1. Removes hophop from `pipx` (the `hophop` command and its virtual environment).
2. Asks whether to delete your configuration (`~/.config/hophop/`), which holds your servers and passwords. The default answer is **no**: if you reinstall later, hophop picks it up as it was.
3. Deletes the generated files in the project folder (`build/`, `*.egg-info`, `__pycache__/`).

It does not remove `sshpass` or `pipx`, since other programs may use them, and it doesn't touch the project folder itself. At the end it lists any leftovers from older installs (`.venv/`, `ssf`, a `config.yaml` in the project folder) so you can delete them by hand.

| Option | Effect |
|--------|--------|
| `--purge` | Also deletes the configuration, without asking |
| `--keep-config` | Keeps the configuration, without asking |
| `-h`, `--help` | Shows the help |

When run without a terminal (for example, from another script), it never deletes the configuration unless you pass `--purge`.

To uninstall by hand: `pipx uninstall hophop` and, if you want, `rm -rf ~/.config/hophop`.

If you installed the release binary, deleting it is enough: `rm ~/.local/bin/hophop`. `uninstall.sh` also detects it and removes it.

## Configuration

Edit `~/.config/hophop/config.yaml` with your servers:

```yaml
groups:
  - name: Production
    servers:
      - name: web-01
        host: 192.168.1.10
        user: ubuntu
        password: my_password
        docker_compose_path: /opt/app
        commands:
          - name: nginx logs
            cmd: docker logs -f nginx
          - name: Disk usage
            cmd: df -h

  - name: Staging
    servers:
      - name: staging-01
        host: 10.0.0.5
        user: root
        password: another_password
        docker_compose_path: /srv/docker
```

| Field | Required | Description |
|-------|----------|-------------|
| `name` | Yes | Server name shown in the tree |
| `host` | Yes | IP or hostname |
| `user` | Yes | SSH user |
| `password` | No | SSH password (plain text). Without it, the keys in `~/.ssh` are used |
| `docker_compose_path` | No | Remote folder containing `docker-compose.yml`. Defaults to the user's home |
| `commands` | No | Custom commands: a list of `name` + `cmd` |

Each group needs a `name`; `servers` can be missing or empty.

> The file contains passwords in plain text. Make sure to restrict its permissions: `chmod 600 ~/.config/hophop/config.yaml`

### First run and config errors

- **If the config doesn't exist**, `hophop` creates it from the `config.example.yaml` template, with example servers and comments explaining each field, shows you the path and exits without opening the TUI. Replace the example servers with yours and run it again.
- **If the config has errors** (invalid YAML, empty file or missing required fields), `hophop` shows all the problems at once, with the line or the affected group and server, and exits without opening the TUI. For example (messages are in Spanish):

  ```
  ✗ Hay errores en ~/.config/hophop/config.yaml:
    • Grupo 'Production', servidor 'web-01': falta host.
    • Línea 12, columna 5: error de sintaxis (...)
  ```

- **If you reload with `R` and the config has errors**, the app doesn't close: it keeps the servers it had loaded and shows the error in a notification. Fix the file and press `R` again.

## Usage

```bash
hophop             # opens the TUI
hophop --version   # shows the version
```

Basic flow: move with `↑` / `↓` to the server, select it with `Enter` (or a click) and use the action keys. For example, `C` drops you straight into a shell on the server, with no menus in between; leaving with `exit` takes you back to hophop.

Actions always apply to the **selected** server (the one whose details are shown in the right panel), not the one highlighted in the tree. If no server is selected, the keys do nothing.

### Keyboard shortcuts

| Key | Action |
|-----|--------|
| `↑` / `↓` | Move through the server list |
| `Enter` | Select the server (shows its details) |
| `C` | Open an interactive SSH session directly on the server |
| `D` | Docker menu |
| `X` | Server's custom commands |
| `T` | Test connection (hostname / whoami / uptime) |
| `P` | Copy your public SSH key to the server |
| `R` | Reload configuration (keeps the selected server) |
| `Q` | Quit |
| `Esc` | Close dialog / go back |

### Docker menu (`D`)

| # | Command | How it runs |
|---|---------|-------------|
| 1 | Edit `docker-compose.yml` on the server (nano) | Interactive |
| 2 | `docker ps \| grep <name>` | Asks for the filter, shows the result in the TUI |
| 3 | `docker compose logs -f --tail 100 <service> \| grep <filter>` | Asks for service and filter (optional), interactive |
| 4 | `docker compose up --force-recreate -d <services>` | Asks for the services, **asks for confirmation** |
| 5 | `docker compose up -d` | **Asks for confirmation** |
| 6 | `docker exec` — enter a container | Lists the containers, interactive |
| 7 | `docker ps` — list containers | Shows the result in the TUI |
| 8 | `docker compose restart` | **Asks for confirmation** |

- **Interactive** (1, 3, 6): they suspend the TUI and hand you the terminal. In the logs (3), leave with `Ctrl+C` and then `exit`; in the others, with `exit` or by quitting the program.
- **Confirmation** (4, 5, 8): shows the server and the exact command. Focus starts on "No", so pressing `Enter` cancels: confirm with `S` (Sí) or `Y`, or move to the "Sí" button with `Tab` / `←` and press `Enter`. Cancel with `N` or `Esc`; the output area then shows "Cancelado". In option 4, if you leave the service list empty, **all** services are recreated and the confirmation says so.
- **Duration**: recreating, starting or restarting services can take minutes. hophop waits up to 10 minutes and shows the result when it finishes; the app keeps responding in the meantime. If it takes longer, it shows an error saying the command may still be running on the server.

### Custom commands (`X`)

Lists the commands defined under `commands` for the selected server. When you pick one, the TUI is suspended, the command runs with live output, and when it finishes you're left in a shell on the server. Leave with `exit` or `Ctrl+D` to return to the TUI.

## Project structure

```
hophop/
├── ssh_facility/
│   ├── __init__.py      # Package version (__version__)
│   ├── main.py          # Entry point (`hophop` command): validates the config and opens the TUI
│   ├── app.py           # TUI: screens and interface logic
│   ├── config.py        # Loads and validates the YAML config
│   ├── ssh_ops.py       # SSH and Docker operations (paramiko + ssh/sshpass)
│   └── config.example.yaml  # Config template with example servers (created on the first run)
├── install.sh           # Installer (sshpass, pipx, hophop and initial config)
├── build.sh             # Builds the release files in dist/ (binary, wheel, checksums)
├── .github/workflows/
│   └── release.yml      # Publishes a release on GitHub when a v* tag is pushed
├── uninstall.sh         # Uninstaller (pipx and, optionally, the config)
├── run.py               # Run from source without installing: python3 run.py
├── pyproject.toml       # Package definition: dependencies and entry point
├── requirements.txt     # Just `-e .`: editable install for development
├── LICENSE              # GPL-3.0 license text
├── .gitignore
├── CLAUDE.md            # Technical project context (in Spanish)
├── README.md            # This file
└── README.es.md         # README in Spanish
```

### Development

To work on the code without reinstalling after every change:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt   # installs the project in editable mode
.venv/bin/hophop                            # or: .venv/bin/python run.py
```

### Generated files

These files and folders appear on their own when you install or run the app. Don't edit them; they can be safely deleted (they're regenerated) and are excluded in `.gitignore`.

| Path | Created by | Contents |
|------|------------|----------|
| `build/` | `pipx install .` | Copy of the code used to build the package. May become outdated relative to `ssh_facility/` |
| `hophop.egg-info/` | `pipx install .` | Package metadata: version, dependencies, entry points, list of included files |
| `ssh_facility/__pycache__/` | Running the app | Compiled bytecode (`.pyc`), one per Python version used |
| `dist/` | `./build.sh` | Release files: binary, wheel and `SHA256SUMS` |
| `.venv-build/` | `./build.sh` | Virtual environment with PyInstaller, reused between builds |
| `hophop.spec` | Running `pyinstaller` by hand | PyInstaller config. `build.sh` creates it inside `build/`, not in the root |

To clean them up:

```bash
rm -rf build dist hophop.egg-info ssh_facility/__pycache__ .venv-build hophop.spec
```

### Files outside the project

| Path | Description |
|------|-------------|
| `~/.config/hophop/config.yaml` | Real configuration with servers and passwords. Never commit it |
| `~/.local/share/pipx/venvs/hophop/` | Virtual environment where `pipx` installs the app. Installs made with old pipx versions may have it in `~/.local/pipx/venvs/hophop/` |
| `~/.local/bin/hophop` | Executable created by `pipx` |

## Releases

Releases are built with `build.sh` and published automatically by GitHub Actions when a version tag is pushed.

### Building locally

```bash
./build.sh            # generates everything in dist/
./build.sh --clean    # also recreates .venv-build/ from scratch
./build.sh --help
```

| File | Description |
|------|-------------|
| `dist/hophop-linux-<arch>` | Single binary (PyInstaller). Doesn't need Python on the target machine |
| `dist/hophop-<version>-py3-none-any.whl` | Wheel to install with pipx |
| `dist/SHA256SUMS` | Checksums to verify the downloads |

It needs Python 3.10 or later with the `venv` module (`sudo apt install python3-venv` on Ubuntu/Debian). The first run takes about a minute because it installs PyInstaller in `.venv-build/`; later runs reuse it. At the end it checks that the binary runs and reports the right version. Try it before publishing: `./dist/hophop-linux-x86_64`.

The binary depends on the glibc version of the system where it's built: it works on that Linux version and newer ones, not older ones. That's why official releases are built on Ubuntu 22.04 by the workflow, not on your machine.

### Publishing a new version

1. Update `__version__` in `ssh_facility/__init__.py`, for example to `"0.2.0"`.
2. Optional but recommended: run `./build.sh` and try the binary.
3. Commit, tag and push:

   ```bash
   git commit -am "Version 0.2.0"
   git tag v0.2.0
   git push && git push origin v0.2.0
   ```

4. The [`release.yml`](.github/workflows/release.yml) workflow checks that the tag matches the version, runs `build.sh` on Ubuntu 22.04 and creates the release with the three files and automatically generated notes. You can follow it in the repo's **Actions** tab; it takes a few minutes.

Tag rules:

- `v<version>` (for example `v0.2.0`) publishes a normal release.
- `v<version>-<suffix>` (for example `v0.2.0-rc1`) publishes a **pre-release**. Useful to test the process without announcing a version; `releases/latest` ignores pre-releases.
- If the tag doesn't match `__version__`, the workflow fails without publishing anything.

If a run fails, fix the problem, delete the tag and create it again:

```bash
git tag -d v0.2.0
git push origin :refs/tags/v0.2.0
# fix, commit, and tag again
```

The workflow declares the permission it needs to create releases (`contents: write`). If your account or organization restricts it, enable it in **Settings → Actions → General → Workflow permissions → Read and write permissions**.

## Dependencies

| Library | Purpose |
|---------|---------|
| `textual` 8.x | Interactive TUI |
| `paramiko` | Non-interactive remote commands |
| `pyyaml` | Reading the configuration |
| `sshpass` *(system, optional)* | Interactive SSH sessions with a password |

## License

Copyright (C) 2026 @nicoled95

hophop is free software: you can redistribute it and/or modify it under the terms of the [GNU General Public License](LICENSE) as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version.

In short: you can use, study, modify and share hophop. If you distribute a modified version, it must also be released under GPL-3.0 or later, with its source code, keeping the copyright notices of the original authors.

hophop is distributed WITHOUT ANY WARRANTY. See the [LICENSE](LICENSE) file for the full text.
