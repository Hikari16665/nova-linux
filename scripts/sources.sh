#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
deps="$root/.deps"
mkdir -p "$deps"

pin() {
    local name=$1 repository=$2 revision=$3
    local destination="$deps/$name"
    if [[ ! -d "$destination/.git" ]]; then
        git init -q "$destination"
        git -C "$destination" remote add origin "https://github.com/$repository.git"
    fi
    if [[ $(git -C "$destination" rev-parse --verify HEAD 2>/dev/null || :) != "$revision" ]]; then
        git -C "$destination" fetch --depth 1 "https://github.com/$repository.git" "$revision"
        git -C "$destination" checkout --detach FETCH_HEAD
    fi
}

pin nova-macos nova-ime/nova-macos 189a5dba2676e959496fc9e4c7659256d2ff5049
pin librime rime/librime a251145d3aafa33871824a40bbec04c966bd8b56
pin librime-lua hchunhui/librime-lua 6da5d6cedb853380ed1b5b9b6979cb1a9c028353
pin lua-thirdparty hchunhui/librime-lua 9e5bb71db1544913f8005dadc3df8439c00d08b7
pin ggml ggml-org/ggml 417a024b4fb6bc3116d41af7c067166a039bdf12
pin rime-prelude rime/rime-prelude 082425ea0684bca36474415d4a0e8db9b016487e
pin fcitx5 fcitx/fcitx5 27cca6e0239938b2d53937061d0980c087856b22

nova_patch="$deps/nova-macos/nova-lm/librime-nova.patch"
if ! git -C "$deps/librime" apply --reverse --check "$nova_patch" 2>/dev/null; then
    git -C "$deps/librime" apply "$nova_patch"
fi
model_patch="$root/patches/nova-model-lifecycle.patch"
if ! git -C "$deps/nova-macos" apply --reverse --check "$model_patch" 2>/dev/null; then
    git -C "$deps/nova-macos" apply "$model_patch"
fi
mkdir -p "$deps/librime/plugins/nova-lm"
ln -sfn "$root/cmake/nova-lm.cmake" "$deps/librime/plugins/nova-lm/CMakeLists.txt"
ln -sfn "$deps/librime-lua" "$deps/librime/plugins/lua"
ln -sfn "$deps/lua-thirdparty" "$deps/librime-lua/thirdparty"
