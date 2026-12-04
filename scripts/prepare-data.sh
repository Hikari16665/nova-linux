#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
build="$root/.build"
downloads="$build/downloads"
stage="$build/nova-data"
model_url=https://github.com/nova-ime/nova-model/releases/download/v1
dict_url=https://github.com/amzxyz/rime-wanxiang/releases/download/v18.1.8/rime-wanxiang-zrm-fuzhu.zip

mkdir -p "$downloads" "$stage/nova_lm" "$stage/nova_themes" "$stage/plugins"
download() {
    local url=$1 path=$2
    if [[ ! -s "$path" ]]; then
        curl --fail --location --silent --show-error --retry 2 -o "$path.part" "$url"
        mv -f -- "$path.part" "$path"
    fi
}
for file in SHA256SUMS gpt2.gguf charmap.tsv; do
    download "$model_url/$file" "$downloads/$file"
done
(cd "$downloads" && sha256sum --check SHA256SUMS)

download "$dict_url" "$downloads/zrm.zip"
printf '%s  %s\n' cd4ce8e745fbedd5a269f80e92023a7f88e8a994e8ded26b2192e8e0a4e5e644 "$downloads/zrm.zip" | sha256sum --check
tables=(zi.pro jichu.pro cuoyin.pro duoyin.pro diming.pro mingren.pro yiren.pro)
if [[ ! -s "$downloads/nova_wx.dict.yaml" || ! -s "$downloads/nova_wx_jp.dict.yaml" ||
      "$downloads/zrm.zip" -nt "$downloads/nova_wx.dict.yaml" ]]; then
    unzip -oq "$downloads/zrm.zip" -d "$downloads/zrm"
    python3 -I "$root/scripts/wanxiang/wx2nova.py" \
        "$downloads/zrm/dicts" "$downloads/nova_wx.dict.yaml" nova_wx "${tables[@]}"
fi

cp -R -- "$root/nova-schema/." "$stage/"
cp -R -- "$root/plugins/." "$stage/plugins/"
cp -- "$root/.deps/rime-prelude/"{key_bindings,punctuation}.yaml "$stage/"
cp -- "$root/nova-ui/themes/"*.yaml "$stage/nova_themes/"
cp -- "$downloads/"{gpt2.gguf,charmap.tsv} "$stage/nova_lm/"
cp -- "$downloads/"{nova_wx,nova_wx_jp}.dict.yaml "$stage/"
if [[ ! -s "$stage/aux-base.tsv.gz" || "$downloads/nova_wx_jp.dict.yaml" -nt "$stage/aux-base.tsv.gz" ]]; then
    awk -F '\t' 'body { gsub(/~/, "", $2); print $1 "\t" $2 "\t" $3 } /^\.\.\.$/ { body=1 }' \
        "$downloads/nova_wx_jp.dict.yaml" | gzip -n > "$stage/aux-base.tsv.gz.part"
    mv -f -- "$stage/aux-base.tsv.gz.part" "$stage/aux-base.tsv.gz"
fi

"$build/engine/nova-deploy" "$stage"
rm -f -- "$stage/"{nova_wx,nova_wx_jp}.dict.yaml "$stage/"{installation,user}.yaml
