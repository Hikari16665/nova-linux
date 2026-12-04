#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
temp=$(mktemp -d "${TMPDIR:-/tmp}/nova-fcitx-smoke.XXXXXX")
cleanup() {
    if [[ ${NOVA_KEEP_TEST:-0} == 1 ]]; then
        printf 'Test files: %s\n' "$temp"
    else
        python3 -c 'import shutil,sys; shutil.rmtree(sys.argv[1])' "$temp"
    fi
}
trap cleanup EXIT
export FCITX_DATA_HOME="$temp/data" FCITX_CONFIG_HOME="$temp/config" XDG_DATA_HOME="$temp/share"
unset DISPLAY WAYLAND_DISPLAY WAYLAND_SOCKET
"$root/scripts/install.sh" --standard-panel
"$root/.build/engine/nova-smoke"
