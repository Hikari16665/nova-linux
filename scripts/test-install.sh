#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
temp=$(mktemp -d "${TMPDIR:-/tmp}/nova-install-test.XXXXXX")
trap 'python3 -c '\''import shutil,sys; shutil.rmtree(sys.argv[1])'\'' "$temp"' EXIT
export XDG_DATA_HOME="$temp/share" FCITX_DATA_HOME="$temp/fcitx5"

# Reuse the build payload under two paths to check that release IDs travel with it.
for tree in "$temp/source" "$temp/relocated"; do
    mkdir -p "$tree/.build"
    cp -R -- "$root/package" "$root/data" "$root/resources" "$tree/"
    cp -a --reflink=auto -- "$root/.build/stage" "$root/.build/nova-data" "$tree/.build/"
done

mkdir -p "$FCITX_DATA_HOME/nova" "$FCITX_DATA_HOME/rime" "$FCITX_DATA_HOME/addon"
printf 'Nova user data\n' > "$FCITX_DATA_HOME/nova/custom_phrase.txt"
printf 'Rime user data\n' > "$FCITX_DATA_HOME/rime/default.custom.yaml"
printf '# User configuration\n' > "$FCITX_DATA_HOME/addon/classicui.conf"

"$temp/source/package/install.sh" --standard-panel
standard=$(readlink -- "$FCITX_DATA_HOME/nova-data")
test -s "$standard/build/nova.prism.bin"
test -s "$XDG_DATA_HOME/icons/hicolor/512x512/apps/fcitx-nova.png"
"$temp/relocated/package/install.sh" --standard-panel
test "$(readlink -- "$FCITX_DATA_HOME/nova-data")" = "$standard"
cmp -s <(printf '# User configuration\n') "$FCITX_DATA_HOME/addon/classicui.conf"

if "$temp/source/package/install.sh" --nova-panel >"$temp/conflict.log" 2>&1; then
    printf 'The installer overwrote a user-owned candidate panel configuration.\n' >&2
    exit 1
fi
grep -Fq 'A custom classicui.conf already exists' "$temp/conflict.log"
cmp -s <(printf '# User configuration\n') "$FCITX_DATA_HOME/addon/classicui.conf"
test "$(readlink -- "$FCITX_DATA_HOME/nova-data")" = "$standard"
mv -- "$FCITX_DATA_HOME/addon/classicui.conf" "$temp/classicui.conf"

"$temp/source/package/install.sh" --nova-panel
custom=$(readlink -- "$FCITX_DATA_HOME/nova-data")
test "$custom" != "$standard"
test -s "$custom/nova_themes/light.yaml"
panel=$(sed -n 's/^Library=//p' "$FCITX_DATA_HOME/addon/classicui.conf")
test -n "$panel"
test -s "$panel.so"
if ! ldd -r "$panel.so" >"$temp/panel-libraries" 2>&1 ||
    grep -Eq 'not found|undefined symbol' "$temp/panel-libraries"; then
    cat "$temp/panel-libraries" >&2
    exit 1
fi

printf 'Upgrade fixture\n' > "$temp/relocated/.build/nova-data/nova-install-test.txt"
"$temp/relocated/package/install.sh" --nova-panel
upgraded=$(readlink -- "$FCITX_DATA_HOME/nova-data")
test "$upgraded" != "$custom"
test -s "$upgraded/nova-install-test.txt"
test -s "$custom/build/nova.prism.bin"
test ! -e "$custom/nova-install-test.txt"

"$temp/source/package/install.sh" --standard-panel
test "$(readlink -- "$FCITX_DATA_HOME/nova-data")" = "$standard"
test ! -e "$FCITX_DATA_HOME/addon/classicui.conf"
cmp -s <(printf 'Nova user data\n') "$FCITX_DATA_HOME/nova/custom_phrase.txt"
cmp -s <(printf 'Rime user data\n') "$FCITX_DATA_HOME/rime/default.custom.yaml"
printf 'Install, relocation, candidate panel upgrade, and Nova/Rime user data checks passed.\n'
