"""Linux storage and activation for Nova's platform-neutral data plugins."""

from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import gzip
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile

import novaplugin

OPTIONS = {
    "full_shape": ("全角字符", False),
    "ascii_punct": ("中文状态下使用英文标点", False),
    "english": ("中英混输", True),
    "inline_candidate": ("在输入框中显示首选", True),
}
TYPES = {
    "shuangpin": "双拼", "table": "形码", "aux": "辅助码", "dict": "词库",
    "theme": "主题", "keymap": "键位", "phrase": "短语", "algebra": "拼写规则", "punct": "符号与标点",
    "hook": "Lua 钩子",
}
DEFAULT_ENABLED = {"zrm", "flypy", "mspy", "sogou", "aux-zrm", "aux-flypy", "aux-moqi"}
THEMES = {"auto": "跟随系统", "light": "浅色", "dark": "深色",
          "colorblind-light": "浅色高辨识度", "colorblind": "深色高辨识度"}
LAYOUT_TYPES = {"shuangpin", "table"}
PROPERTIES = {"dict": "nova_dicts", "keymap": "nova_keymap_dirs",
              "phrase": "nova_phrases_dirs", "algebra": "nova_algebra_dirs",
              "punct": "nova_punct_dirs", "hook": "nova_hooks"}
MAX_BYTES = 32 * 1024 * 1024


def fcitx_data():
    return Path(os.environ.get("FCITX_DATA_HOME") or
                Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "fcitx5")


def setting_choices(spec):
    return {value.strip(): label.strip()
            for item in spec["options"].split("|")
            for value, _, label in [item.partition(":")]}


@dataclass(frozen=True)
class Plugin:
    manifest: dict
    path: Path
    imported: bool = False

    @property
    def id(self):
        return self.manifest["id"]

    @property
    def type(self):
        return self.manifest["type"]


def read_package(path):
    if path.is_dir():
        if path.is_symlink():
            raise ValueError("请选择普通文件夹。")
        members = [p for p in path.iterdir() if p.name not in novaplugin.IGNORED]
        if any(p.is_symlink() or not p.is_file() for p in members):
            raise ValueError("插件只能包含普通文件。")
        sizes = [p.stat().st_size for p in members]
        reader = novaplugin.read_folder
    else:
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            if len({info.filename for info in members}) != len(members):
                raise ValueError("压缩包里有重复文件名。")
            if any(stat.S_IFMT(info.external_attr >> 16) not in
                   {0, stat.S_IFREG, stat.S_IFDIR} for info in members):
                raise ValueError("压缩包只能包含目录和普通文件。")
            sizes = [info.file_size for info in members]
        reader = novaplugin.read_zip
    if len(members) > 128 or sum(sizes) > MAX_BYTES:
        raise ValueError("插件最多包含 128 个文件，解压后不得超过 32 MiB。")
    files, manifest, errors = reader(path)
    if errors or manifest is None:
        raise ValueError("\n".join(errors or ["缺少 manifest.yaml。"]))
    return files, manifest


def upgrade_aux_payload(files, text):
    manifest, errors = novaplugin.parse_manifest(text)
    if errors:
        raise ValueError("\n".join(errors))
    if manifest.get("type") != "aux" or "aux.tsv" not in files or "codes.tsv" in files:
        return files, text

    # Preserve the hash from the old manifest. The current validator checks
    # it after the rename, so an altered file cannot be silently re-sealed.
    hashes = manifest.get("files")
    if not isinstance(hashes, dict) or "aux.tsv" not in hashes or "codes.tsv" in hashes:
        raise ValueError("辅助码插件的清单缺少唯一的 aux.tsv 条目。")
    renamed = {("codes.tsv" if filename == "aux.tsv" else filename): checksum
               for filename, checksum in hashes.items()}
    if any(not novaplugin.FILE_RE.fullmatch(name) or not isinstance(checksum, str)
           or not re.fullmatch(r"[0-9a-fA-F]{64}", checksum)
           for name, checksum in renamed.items()):
        raise ValueError("辅助码插件的清单包含无效的文件名或 SHA-256。")
    mapping = "files:\n" + "".join(f"  {name}: {checksum}\n" for name, checksum in sorted(renamed.items()))
    updated, count = re.subn(r"(?m)^files:[^\n]*(?:\n[ \t]+[^\n]*)*\n?", lambda _: mapping, text)
    if count != 1:
        raise ValueError("辅助码插件的清单缺少唯一的 aux.tsv 条目。")
    files = dict(files)
    files["codes.tsv"] = files.pop("aux.tsv")
    return files, updated


def atomic_text(path, text):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=".pending-", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def snapshot(parent, key, populate):
    target = parent / key
    if not target.exists():
        parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent, prefix=".pending-") as work:
            pending = Path(work) / "payload"
            pending.mkdir()
            populate(pending)
            pending.rename(target)
    return target


class Store:
    def __init__(self, data=None, *, shared=None, deploy=None):
        self.data = (Path(data) if data is not None else fcitx_data()).absolute()
        self.user = self.data / "nova"
        self.shared = Path(shared) if shared is not None else self.data / "nova-data"
        self.deploy = Path(deploy) if deploy is not None else self.data / "nova-tools/nova-deploy"
        self.settings = self.user / "settings.json"

    def read(self):
        try:
            return json.loads(self.settings.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}

    @contextmanager
    def edit(self):
        self.user.mkdir(parents=True, exist_ok=True)
        with (self.user / "settings.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            settings = self.read()
            yield settings
            self.write(settings)

    def plugins(self, config):
        found = {}
        paths = [(p, False) for p in (self.shared / "plugins").glob("*/manifest.yaml")]
        for pid, fingerprint in config.get("imported", {}).items():
            if novaplugin.ID_RE.fullmatch(pid) and re.fullmatch("[0-9a-f]{64}", fingerprint):
                paths.append((self.user / "plugins" / pid / fingerprint / "manifest.yaml", True))
        for path, imported in paths:
            try:
                manifest, errors = novaplugin.parse_manifest(path.read_text(encoding="utf-8"))
                if (not errors and manifest.get("type") in TYPES and
                        novaplugin.ID_RE.fullmatch(manifest.get("id", ""))):
                    found[manifest["id"]] = Plugin(manifest, path.parent, imported)
            except OSError:
                if not imported:
                    raise
        return dict(sorted(found.items()))

    def enabled(self, config, plugin):
        return config.get("enabled", {}).get(plugin.id, plugin.imported or plugin.id in DEFAULT_ENABLED)

    def write(self, config):
        plugins = self.plugins(config)
        enabled = {pid: p for pid, p in plugins.items() if self.enabled(config, p)}
        layout = enabled.get(config.get("layout"))
        properties = {}
        if layout and layout.type in LAYOUT_TYPES:
            properties.update(nova_layout_dir=self.plugin_dir(layout),
                              nova_layout_type=layout.type,
                              nova_layout_override="1" if layout.imported else "")
        elif config.get("layout") != "quanpin":
            config["layout"] = "quanpin"
        for kind, prop in PROPERTIES.items():
            properties[prop] = "\n".join(self.plugin_dir(p) for p in enabled.values() if p.type == kind)
        if properties["nova_hooks"]:
            for directory in ("plugin_data", "plugin_settings"):
                (self.user / directory).mkdir(mode=0o700, exist_ok=True)
        config["properties"] = properties
        theme = config.get("theme", "auto")
        path = self.theme_file(theme, enabled)
        if path is not None and ("\n" in str(path) or "\r" in str(path)):
            raise ValueError("主题路径不能包含换行。")
        config["theme_path"] = str(path) if path else ""
        atomic_text(self.settings, json.dumps(config, ensure_ascii=False, sort_keys=True) + "\n")

    def theme_file(self, selection, plugins):
        if selection == "custom":
            return self.user / "theme.yaml"
        if selection in THEMES:
            return self.shared / "nova_themes" / f"{selection}.yaml" if selection != "auto" else None
        if selection.startswith("plugin:"):
            plugin = plugins.get(selection.removeprefix("plugin:"))
            if plugin and plugin.type == "theme":
                return plugin.path / "theme.yaml"
        return None

    def edit_theme(self, text):
        with self.edit() as config:
            atomic_text(self.user / "theme.yaml", text)
            config["theme"] = "custom"

    def plugin_settings(self, plugin):
        specs = plugin.manifest.get("settings", {})
        values = {key: spec["default"] for key, spec in specs.items()}
        path = self.user / "plugin_settings" / f"{plugin.id}.tsv"
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                key, sep, value = line.partition("\t")
                if sep and key in specs:
                    values[key] = value
        except FileNotFoundError:
            pass
        return values

    def set_plugin_setting(self, plugin, key, value):
        with self.edit():
            spec = plugin.manifest.get("settings", {}).get(key, {})
            if not spec or any(char in value for char in "\t\r\n"):
                raise ValueError("无效的插件设置。")
            kind = spec["type"]
            if kind == "select":
                valid = value in setting_choices(spec)
            elif kind == "bool":
                valid = value in {"true", "false"}
            else:
                number = novaplugin.parse_finite_num(value)
                valid = number is not None and float(spec["min"]) <= number <= float(spec["max"])
            if not valid:
                raise ValueError("插件设置值超出范围。")
            directory = self.user / "plugin_settings"
            directory.mkdir(mode=0o700, exist_ok=True)
            path = directory / f"{plugin.id}.tsv"
            fields = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
            fields = [line for line in fields if not line.startswith(f"{key}\t")]
            fields.append(f"{key}\t{value}")
            atomic_text(path, "\n".join(fields) + "\n")

    def aux_statistics(self):
        occurrence, frequency = Counter(), Counter()
        with gzip.open(self.shared / "aux-base.tsv.gz", "rt", encoding="utf-8") as entries:
            for line in entries:
                word, _, weight = line.rstrip("\n").split("\t")
                for char in word.replace("·", ""):
                    occurrence[char] += 1
                    frequency[char] += int(weight)
        return occurrence, frequency

    @staticmethod
    def plugin_dir(plugin):
        path = str(plugin.path.resolve())
        if "\n" in path or "\r" in path:
            raise ValueError("插件路径不能包含换行。")
        return path + "/"

    def import_plugin(self, source):
        files, text = upgrade_aux_payload(*read_package(source))
        manifest, errors = novaplugin.parse_manifest(text)
        if errors:
            raise ValueError("\n".join(errors))
        if manifest.get("type") not in TYPES:
            raise ValueError("此版本尚未支持该插件类型。")
        manifest, errors, warnings = novaplugin.check(
            files, text, syllables=novaplugin.load_syllables(self.shared / "nova_quanpin.txt"),
            base=self.aux_statistics() if manifest["type"] == "aux" else None)
        if errors:
            raise ValueError("\n".join(errors))
        fingerprint = hashlib.sha256(text.encode()).hexdigest()
        pid = manifest["id"]
        with self.edit() as config:
            old = self.plugins(config).get(pid)
            if old and old.type != manifest["type"]:
                raise ValueError("同 ID 插件的类型必须一致。")
            if config.get("aux") == pid:
                raise ValueError("请先切换到其他辅助码，再替换正在使用的插件。")

            def populate(path):
                (path / "manifest.yaml").write_text(text, encoding="utf-8")
                for name, content in files.items():
                    (path / name).write_bytes(content)

            snapshot(self.user / "plugins" / pid, fingerprint, populate)
            config.setdefault("imported", {})[pid] = fingerprint
            config.setdefault("enabled", {})[pid] = True
        return manifest["name"], warnings

    def upgrade(self, previous_shared=None):
        if not self.settings.is_file():
            return
        with self.edit() as config:
            plugins = self.plugins(config)
            sources = {pid: plugin.path for pid, plugin in plugins.items()
                       if plugin.imported and plugin.type == "aux" and (plugin.path / "aux.tsv").is_file()}
            if previous_shared is not None:
                # Keep plugins the user already selected when they leave the bundled set.
                active = {pid for pid, enabled in config.get("enabled", {}).items() if enabled}
                active.update((config.get("layout"), config.get("aux")))
                theme = config.get("theme", "")
                if theme.startswith("plugin:"):
                    active.add(theme.removeprefix("plugin:"))
                for pid in active:
                    if (not isinstance(pid, str) or not novaplugin.ID_RE.fullmatch(pid) or
                            pid in plugins or pid in config.get("imported", {})):
                        continue
                    path = previous_shared / "plugins" / pid
                    if (path / "manifest.yaml").is_file():
                        sources[pid] = path

            for pid, source in sorted(sources.items()):
                files, before = read_package(source)
                if pid == "wubi86" and pid not in plugins:
                    before = re.sub(r"(?m)^name: 极点五笔 86$", "name: 五笔 86", before)
                files, updated = upgrade_aux_payload(files, before)
                manifest, errors, _ = novaplugin.check(files, updated)
                if errors or manifest.get("id") != pid:
                    raise ValueError(f"{pid}：{', '.join(errors) or '插件 ID 不匹配'}")
                fingerprint = hashlib.sha256(updated.encode()).hexdigest()

                def populate(path):
                    (path / "manifest.yaml").write_text(updated, encoding="utf-8")
                    for name, content in files.items():
                        (path / name).write_bytes(content)

                snapshot(self.user / "plugins" / pid, fingerprint, populate)
                config.setdefault("imported", {})[pid] = fingerprint

            for key in ("sp_abbrev", "last_alts", "quanpin_partial"):
                config.get("options", {}).pop(key, None)
            config.pop("overview", None)
            if config.get("aux_build"):
                current = self.plugins(config).get(config.get("aux"))
                if current and current.type == "aux" and self.enabled(config, current):
                    config["aux_build"] = str(self.compile_aux(current))
                else:
                    config.pop("aux_build")
                    config["aux"] = "aux-zrm"

    def change_plugin(self, pid, enabled=None):
        with self.edit() as config:
            plugin = self.plugins(config)[pid]
            active = {config.get("layout"), config.get("aux"),
                      config.get("theme", "").removeprefix("plugin:")}
            if enabled is not True and pid in active:
                raise ValueError("请先切换正在使用的插件。")
            overrides = config.setdefault("enabled", {})
            if enabled is None:
                if not plugin.imported:
                    raise ValueError("内置插件无法删除。")
                config["imported"].pop(pid)
                overrides.pop(pid, None)
            else:
                overrides[pid] = enabled
        if enabled is None:
            self.clean_removed_plugin(pid)

    def clean_removed_plugin(self, pid):
        with (self.user / "settings.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if pid not in self.read().get("imported", {}):
                shutil.rmtree(self.user / "plugins" / pid)

    def select_aux(self, pid):
        with self.edit() as config:
            if pid == "aux-zrm":
                config.pop("aux_build", None)
            else:
                plugin = self.plugins(config).get(pid)
                if not plugin or plugin.type != "aux" or not self.enabled(config, plugin):
                    raise ValueError("辅助码插件当前不可用。")
                config["aux_build"] = str(self.compile_aux(plugin))
            config["aux"] = pid

    def compile_aux(self, plugin):
        # Read the same condensed no-aux entries used to build the stock lexicon.
        shared = self.shared.resolve(strict=True)
        source = shared / "aux-base.tsv.gz"
        aux = (plugin.path / "codes.tsv").read_bytes()
        key = hashlib.sha256(os.fsencode(shared) + b"\0" + aux).hexdigest()

        def populate(output):
            codes = {}
            for line in aux.decode("utf-8-sig").splitlines():
                if line and not line.startswith("#"):
                    char, values = line.split("\t")
                    codes[char] = values.split(",")
            with tempfile.TemporaryDirectory(dir=output.parent, prefix=".compile-") as tmp:
                work = Path(tmp)
                for path in shared.iterdir():
                    if path.name not in {"build", source.name}:
                        (work / path.name).symlink_to(path)
                header = '---\nname: {}\nversion: "wx"\nsort: by_weight\nuse_preset_vocabulary: false\n'
                with (work / "nova_wx.dict.yaml").open("w", encoding="utf-8") as main, \
                     (work / "nova_wx_jp.dict.yaml").open("w", encoding="utf-8") as short, \
                     gzip.open(source, "rt", encoding="utf-8") as entries:
                    main.write(header.format("nova_wx") + "import_tables: [nova_wx_jp]\n...\n")
                    short.write(header.format("nova_wx_jp") + "...\n")
                    for line in entries:
                        word, raw, count = line.rstrip("\n").split("\t")
                        syllables = raw.split()
                        abbrev = " ".join(s + "~" for s in syllables)
                        short.write(f"{word}\t{abbrev}\t{count}\n")
                        alternatives = [
                            [f"{sp};{a}" for a in codes.get(ch, [])] or [sp]
                            for ch, sp in zip(word, syllables)
                        ] if len(word) == len(syllables) else [[sp] for sp in syllables]
                        for sequence in itertools.islice(itertools.product(*alternatives), 4):
                            main.write(f"{word}\t{' '.join(sequence)}\t{count}\n")
                subprocess.run([str(self.deploy), str(work)], check=True, timeout=300)
                for path in (work / "build").iterdir():
                    shutil.move(path, output / path.name)

        return snapshot(self.user / "aux-builds", key, populate)
