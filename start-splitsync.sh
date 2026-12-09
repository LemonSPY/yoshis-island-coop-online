#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
gui=1
if [[ ${1:-} == --terminal ]]; then
    gui=0
    shift
fi
gui_args=()
if (( gui )); then gui_args=(--gui); fi

apt_install() {
    local admin=()
    if (( EUID != 0 )); then
        command -v sudo >/dev/null || {
            printf 'Install the listed Debian packages from a root shell: %s\n' "$*" >&2
            exit 1
        }
        admin=(sudo)
    fi
    printf 'SplitSync needs these Debian packages: %s\n' "$*"
    "${admin[@]}" apt-get update
    if [[ ${SIDEKICK_ACCEPT_PACKAGES:-0} == 1 ]]; then
        "${admin[@]}" apt-get install -y "$@"
    else
        "${admin[@]}" apt-get install "$@"
    fi
}

python_ok() {
    command -v python3 >/dev/null && python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))'
}

if ! python_ok; then
    if command -v apt-get >/dev/null; then
        apt_install python3
    fi
    if ! python_ok; then
        printf 'SplitSync needs Python 3.10 or newer. Install python3 with your distribution package manager.\n' >&2
        exit 1
    fi
fi

if (( ! gui )); then
    exec python3 "$root/sidekick/source/main.py" "$@"
fi

if ! command -v apt-get >/dev/null && ! python3 -c 'import venv' >/dev/null 2>&1; then
    printf 'Install Python venv support using your distribution package manager.\n' >&2
    exit 1
fi

env_dir="$root/.sidekick-env/linux-$(uname -m)"
if command -v apt-get >/dev/null; then
    packages=()
    python3 -c 'import ensurepip' >/dev/null 2>&1 || packages+=(python3-venv)
    glib=libglib2.0-0
    if apt-cache show libglib2.0-0t64 >/dev/null 2>&1; then glib=libglib2.0-0t64; fi
    for package in "$glib" libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-keysyms1 \
                   libxcb-xinerama0 libxcb-image0 libgl1 libegl1 libdbus-1-3 libfontconfig1 \
                   libfreetype6 libsm6 fonts-dejavu-core; do
        dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null | grep -qx installed || packages+=("$package")
    done
    if (( ${#packages[@]} )); then apt_install "${packages[@]}"; fi
fi
if [[ ! -x "$env_dir/bin/python" ]]; then
    printf 'Creating SplitSync’s private Python environment...\n'
    python3 -m venv "$env_dir"
fi

if ! "$env_dir/bin/python" -c 'import PySide6.QtWidgets' >/dev/null 2>&1; then
    printf 'Downloading the GUI dependencies from PyPI...\n'
    "$env_dir/bin/python" -m pip install -r "$root/sidekick/requirements-gui.txt"
fi
exec "$env_dir/bin/python" "$root/sidekick/source/main.py" "${gui_args[@]}" "$@"
