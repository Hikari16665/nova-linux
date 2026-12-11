"""Exercise the installed Nova settings, including the cross-platform archive format."""

import hashlib
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import tempfile
import zipfile

from gi.repository import Gio, GLib


def load_settings(directory):
    import sys
    sys.path.insert(0, str(directory))
    loader = importlib.machinery.SourceFileLoader("settings_app", str(directory / "nova-settings"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def finish_tasks(app):
    context = GLib.MainContext.default()
    while app.busy:
        context.iteration(True)


def descendants(widget):
    child = widget.get_first_child()
    while child is not None:
        yield child
        yield from descendants(child)
        child = child.get_next_sibling()


def verify_market_settings(app, market):
    from gi.repository import Gtk

    app.import_files([market / "symbols", market / "idle-reveal"])
    finish_tasks(app)
    app.stack.set_visible_child_name("plugins")
    controls = app.panel("plugins")
    lead = next(widget for widget in descendants(controls) if isinstance(widget, Gtk.DropDown) and
                widget.get_model().get_string(0).startswith("o 键"))
    require(lead.get_selected() == 0, f"The imported symbol lead key defaulted to {lead.get_selected()}")
    lead.set_selected(1)
    finish_tasks(app)

    checkbox = next(widget for widget in descendants(app.panel("plugins"))
                    if isinstance(widget, Gtk.CheckButton))
    checkbox.set_active(False)
    finish_tasks(app)

    delay = next(widget for widget in descendants(app.panel("plugins")) if isinstance(widget, Gtk.SpinButton))
    delay.set_value(0.5)
    finish_tasks(app)

    store = app.store
    plugins = store.plugins(store.read())
    require(store.plugin_settings(plugins["symbols"])["lead"] == "slash", "The slash setting was not saved")
    timing = store.plugin_settings(plugins["idle-reveal"])
    require(timing == {"auto_show": "false", "idle_sec": "0.5"}, "The hook settings were not saved")
    print("Market plugin settings controls passed.")


def main():
    data = Path(os.environ["FCITX_DATA_HOME"])
    installed = load_settings(data / "nova-tools")
    app = installed.Settings()
    app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
    app.register()
    app.activate()
    require(app.window.get_visible(), "GTK settings window did not open")
    require(len(app.pages) == 7, "A settings page is missing")

    store = app.store
    with tempfile.TemporaryDirectory() as directory:
        package = Path(directory) / "example.novaplugin"
        payload = "跨平台插件验证\tnova\n".encode()
        manifest = ("id: smoke-phrase\ntype: phrase\nname: Smoke Phrase\nversion: 1.0\n"
                    "author: Nova\nlicense: GPL-3.0\nfiles:\n"
                    f"  phrases.tsv: {hashlib.sha256(payload).hexdigest()}\n")
        with zipfile.ZipFile(package, "w") as archive:
            archive.writestr("manifest.yaml", manifest)
            archive.writestr("phrases.tsv", payload)
        app.import_files([package])
        finish_tasks(app)
        config = store.read()
        plugin = store.plugins(config)["smoke-phrase"]
        require(store.enabled(config, plugin), "Imported plugin was not enabled")
        require(config["properties"]["nova_phrases_dirs"] == str(plugin.path) + "/",
                "The imported phrase directory did not reach runtime settings")

        with zipfile.ZipFile(package, "a") as archive:
            archive.writestr("../outside.tsv", payload)
        try:
            store.import_plugin(package)
        except ValueError:
            pass
        else:
            raise RuntimeError("Invalid archive was accepted")
        require(not (Path(directory) / "outside.tsv").exists(), "Archive wrote outside the plugin directory")
        store.change_plugin("smoke-phrase", False)
        require(not store.read()["properties"]["nova_phrases_dirs"],
                "Disabled phrase plugin is still active")
        store.change_plugin("smoke-phrase")
        require(not plugin.path.exists(), "Removed plugin files are still installed")

    app.redraw()
    app.stack.set_visible_child_name("look")
    app.theme_editor()
    from gi.repository import Gtk
    dialogs = [win for win in Gtk.Window.get_toplevels() if isinstance(win, Gtk.Dialog)]
    require(len(dialogs) == 1, "The custom theme editor did not open")
    dialogs[0].response(Gtk.ResponseType.ACCEPT)
    finish_tasks(app)
    config = store.read()
    require(config["theme"] == "custom" and Path(config["theme_path"]).is_file(),
            "The custom theme was not saved")

    app.stack.set_visible_child_name("options")
    require(app.stack.get_visible_child_name() == "options", "Could not open the options page")
    if market := os.environ.get("NOVA_TEST_MARKET"):
        verify_market_settings(app, Path(market))
    app.window.destroy()
    print("Settings window, data plugin import, activation, disable and removal passed.")


if __name__ == "__main__":
    main()
