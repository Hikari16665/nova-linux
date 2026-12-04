#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
temp=$(mktemp -d "${TMPDIR:-/tmp}/nova-install-test.XXXXXX")
trap 'python3 -c '\''import shutil,sys; shutil.rmtree(sys.argv[1])'\'' "$temp"' EXIT
export XDG_DATA_HOME="$temp/share" FCITX_DATA_HOME="$temp/fcitx5"
mode=${1:---nova-panel}
case "$mode" in
    --nova-panel|--standard-panel) ;;
    *) printf 'Usage: %s [--nova-panel|--standard-panel]\n' "$0" >&2; exit 2 ;;
esac

# Reuse the build payload under two paths to check that release IDs travel with it.
for tree in "$temp/source" "$temp/relocated"; do
    mkdir -p "$tree/.build"
    cp -R -- "$root/package" "$root/data" "$root/resources" "$root/settings" "$tree/"
    cp -a --reflink=auto -- "$root/.build/stage" "$root/.build/nova-data" "$tree/.build/"
done

mkdir -p "$FCITX_DATA_HOME/nova" "$FCITX_DATA_HOME/rime" "$FCITX_DATA_HOME/addon"
printf 'Nova user data\n' > "$FCITX_DATA_HOME/nova/custom_phrase.txt"
printf 'Rime user data\n' > "$FCITX_DATA_HOME/rime/default.custom.yaml"
printf '# User configuration\n' > "$FCITX_DATA_HOME/addon/classicui.conf"

"$temp/source/package/install.sh" --standard-panel
standard=$(readlink -- "$FCITX_DATA_HOME/nova-data")
test -s "$standard/build/nova.prism.bin"
test -x "$FCITX_DATA_HOME/nova-tools/nova-settings"
test -x "$FCITX_DATA_HOME/nova-tools/nova-deploy"
test -s "$XDG_DATA_HOME/applications/org.novaime.Settings.desktop"
test -s "$XDG_DATA_HOME/icons/hicolor/512x512/apps/fcitx-nova.png"
"$temp/relocated/package/install.sh" --standard-panel
test "$(readlink -- "$FCITX_DATA_HOME/nova-data")" = "$standard"
cmp -s <(printf '# User configuration\n') "$FCITX_DATA_HOME/addon/classicui.conf"

original=$standard
if [[ "$mode" == --nova-panel ]]; then
    if "$temp/source/package/install.sh" --nova-panel >"$temp/conflict.log" 2>&1; then
        printf 'The installer overwrote a user-owned candidate panel configuration.\n' >&2
        exit 1
    fi
    grep -Fq 'A custom classicui.conf already exists' "$temp/conflict.log"
    cmp -s <(printf '# User configuration\n') "$FCITX_DATA_HOME/addon/classicui.conf"
    test "$(readlink -- "$FCITX_DATA_HOME/nova-data")" = "$standard"
    mv -- "$FCITX_DATA_HOME/addon/classicui.conf" "$temp/classicui.conf"

    "$temp/source/package/install.sh" --nova-panel
    original=$(readlink -- "$FCITX_DATA_HOME/nova-data")
    test "$original" != "$standard"
    test -s "$original/nova_themes/light.yaml"
    panel=$(sed -n 's/^Library=//p' "$FCITX_DATA_HOME/addon/classicui.conf")
    test -n "$panel"
    test -s "$panel.so"
    if ! ldd -r "$panel.so" >"$temp/panel-libraries" 2>&1 ||
        grep -Eq 'not found|undefined symbol' "$temp/panel-libraries"; then
        cat "$temp/panel-libraries" >&2
        exit 1
    fi
fi

printf 'Upgrade fixture\n' > "$temp/relocated/.build/nova-data/nova-install-test.txt"
"$temp/relocated/package/install.sh" "$mode"
upgraded=$(readlink -- "$FCITX_DATA_HOME/nova-data")
test "$upgraded" != "$original"
test -s "$upgraded/nova-install-test.txt"
test -s "$original/build/nova.prism.bin"
test ! -e "$original/nova-install-test.txt"

"$temp/source/package/install.sh" --standard-panel
test "$(readlink -- "$FCITX_DATA_HOME/nova-data")" = "$standard"
if [[ "$mode" == --nova-panel ]]; then
    test ! -e "$FCITX_DATA_HOME/addon/classicui.conf"
else
    cmp -s <(printf '# User configuration\n') "$FCITX_DATA_HOME/addon/classicui.conf"
fi
cmp -s <(printf 'Nova user data\n') "$FCITX_DATA_HOME/nova/custom_phrase.txt"
cmp -s <(printf 'Rime user data\n') "$FCITX_DATA_HOME/rime/default.custom.yaml"
printf 'Install, relocation, upgrade and Nova/Rime user data checks passed (%s).\n' "$mode"
