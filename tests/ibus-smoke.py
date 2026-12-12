"""Exercise the IBus frontend against a separate Fcitx session."""

import argparse
from contextlib import contextmanager
from datetime import date
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import dbus
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib


IBUS = "org.freedesktop.IBus"
CONTROLLER = "org.fcitx.Fcitx.Controller1"
PREEDIT = 1 << 0
FOCUS = 1 << 3
KEY_SHIFT = 1 << 0
RELEASE = 1 << 30
LEFT_SHIFT = 0xffe1
RIGHT_SHIFT = 0xffe2
NIHAO_KEYS = (("n", 49), ("i", 23), ("h", 35), ("a", 30), ("o", 24), (" ", 57))


@contextmanager
def start_process(*args, **kwargs):
    with subprocess.Popen(args, **kwargs) as process:
        try:
            yield process
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def wait_for(predicate, description, seconds=10):
    deadline = time.monotonic() + seconds
    loop = GLib.MainContext.default()
    while time.monotonic() < deadline:
        while loop.pending():
            loop.iteration(False)
        if predicate():
            return
        time.sleep(0.02)
    raise RuntimeError(description)


def send_keys(context, keys):
    for char, code in keys:
        context.ProcessKeyEvent(ord(char), code, 0)
        context.ProcessKeyEvent(ord(char), code, RELEASE)


def verify_market(store, market, context, commits, preedits):
    for name in ("symbols", "datetime", "emoji", "pending-punctuation", "sp-single-letter"):
        store.import_plugin(market / name)
    plugins = store.plugins(store.read())
    store.set_plugin_setting(plugins["symbols"], "lead", "slash")

    def expect_commit(keys, expected):
        commits.clear()
        send_keys(context, keys)
        sequence = "".join(char for char, _ in keys).strip()
        wait_for(lambda: bool(commits), f"The imported plugin did not commit {sequence}")
        if commits != [expected]:
            raise RuntimeError(f"Imported {sequence}: expected {expected!r}, commits={commits!r}")

    expect_commit((("/", 53), ("f", 33), ("h", 35), (" ", 57)), "©")
    expect_commit((("o", 24), ("r", 19), ("q", 16), (" ", 57)), date.today().isoformat())
    expect_commit((("o", 24), ("b", 48), ("q", 16), (" ", 57)), "😂")

    commits.clear()
    preedits.clear()
    send_keys(context, (*NIHAO_KEYS[:-1], (",", 51)))
    wait_for(lambda: "你好，" in preedits, "The punctuation plugin did not queue the previous clause")
    if commits:
        raise RuntimeError(f"Queued punctuation reached the application: {commits!r}")
    expect_commit(NIHAO_KEYS, "你好，你好")
    expect_commit(((".", 52),), "。")
    expect_commit((("x", 45), ("i", 23), ("e", 18), ("x", 45), ("i", 23), ("e", 18), (" ", 57)), "谢谢")

    with store.edit() as config:
        config["layout"] = "zrm"
    expect_commit((("n", 49), (" ", 57)), "你")
    store.change_plugin("sp-single-letter", False)
    expect_commit((("n", 49), (" ", 57)), "n")

    # Use a single-key test hook so the timer result is visible through IBus.
    code = """return {
  on_filter = function(candidates, ctx)
    if nova.layout(ctx).raw ~= "n" then return candidates end
    if nova.is_idle(ctx) then return {{ text = "呢", start = 0, _end = 1 }} end
    nova.request_idle(ctx, 1000)
    return candidates
  end,
}""".encode("utf-8")
    with tempfile.TemporaryDirectory(prefix="nova-idle-plugin-") as directory:
        path = Path(directory)
        (path / "hook.lua").write_bytes(code)
        digest = hashlib.sha256(code).hexdigest()
        (path / "manifest.yaml").write_text(
            "id: smoke-idle\ntype: hook\nname: Smoke Idle\nversion: 1.0.0\n"
            "author: Nova\nlicense: GPL-3.0\ncapabilities: override_empty_tree\n"
            f"files:\n  hook.lua: {digest}\n", encoding="utf-8")
        store.import_plugin(path)
    commits.clear()
    preedits.clear()
    send_keys(context, (("n", 49),))
    wait_for(lambda: bool(preedits), "The market hook did not start composing", seconds=0.8)
    if "呢" in preedits:
        raise RuntimeError("The market hook ignored the configured idle delay")
    wait_for(lambda: "呢" in preedits, "The idle timer did not refresh the market hook candidate", seconds=4)
    expect_commit(((" ", 57),), "呢")

    store.change_plugin("smoke-idle", False)
    expect_commit((("n", 49), (" ", 57)), "n")
    print("nova: market symbols, date, emoji, pending punctuation, idle hooks and live disabling passed")


def verify_input(bus, with_rime, aux=None, store=None, market=None):
    controller = dbus.Interface(bus.get_object("org.fcitx.Fcitx5", "/controller"), CONTROLLER)
    ibus = dbus.Interface(bus.get_object(IBUS, "/org/freedesktop/IBus"), IBUS)
    path = ibus.CreateInputContext("nova-ibus-smoke")
    context = dbus.Interface(bus.get_object(IBUS, path), f"{IBUS}.InputContext")
    commits = []
    preedits = []
    context.connect_to_signal("CommitText", lambda text: commits.append(str(text[2])))
    context.connect_to_signal("UpdatePreeditText", lambda text, *_: preedits.append(str(text[2])))
    context.SetCapabilities(PREEDIT | FOCUS)
    context.FocusIn()

    # Both engines can deploy schemas asynchronously on first use.
    flow = ("nova", "rime", "nova") if with_rime else ("nova",)
    for engine in flow:
        controller.SetCurrentIM(engine)
        if controller.CurrentInputMethod() != engine:
            raise RuntimeError(f"Fcitx could not activate {engine}")
        preedits.clear()
        commits.clear()

        next_attempt = 0

        def committed():
            nonlocal next_attempt
            if commits:
                return True
            if time.monotonic() >= next_attempt:
                context.Reset()
                send_keys(context, NIHAO_KEYS)
                next_attempt = time.monotonic() + 1
            return False

        wait_for(committed, f"{engine} did not commit through IBus", seconds=25)
        if commits != ["你好"] or not any(preedits):
            raise RuntimeError(f"{engine}: commits={commits!r}, preedits={preedits!r}")
        print(f"{engine}: IBus preedit and commit 你好")

    # Right Shift changes Nova's language. Left Shift belongs to Fcitx, so
    # it switches to the system English keyboard and then back to Nova.
    context.ProcessKeyEvent(RIGHT_SHIFT, 54, 0)
    context.ProcessKeyEvent(RIGHT_SHIFT, 54, KEY_SHIFT | RELEASE)
    if controller.CurrentInputMethod() != "nova" or context.ProcessKeyEvent(ord("n"), 49, 0):
        raise RuntimeError("Right Shift did not enter Nova's English mode")
    context.ProcessKeyEvent(ord("n"), 49, RELEASE)
    for expected in ("keyboard-us", "nova"):
        context.ProcessKeyEvent(LEFT_SHIFT, 42, 0)
        context.ProcessKeyEvent(LEFT_SHIFT, 42, KEY_SHIFT | RELEASE)
        if controller.CurrentInputMethod() != expected:
            raise RuntimeError(f"Fcitx's temporary switch did not select {expected}")
    commits.clear()
    send_keys(context, NIHAO_KEYS)
    wait_for(lambda: commits == ["你好"], "Fcitx switched back to Nova but left its mode set to English", seconds=3)
    print("nova: Fcitx's temporary switch back to Nova restored Chinese input")

    if aux:
        commits.clear()
        context.Reset()
        send_keys(context, (("n", 49), ("i", 23), ("W", 17), ("Q", 16), (" ", 57)))
        wait_for(lambda: bool(commits), "Nova did not commit after rebuilt Wubi auxiliary input")
        if commits != ["你"]:
            raise RuntimeError(f"Wubi auxiliary code niWQ: commits={commits!r}")
        print("nova: rebuilt Wubi auxiliary code niWQ committed 你")

    if market is not None:
        verify_market(store, market, context, commits, preedits)
    context.FocusOut()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-rime", action="store_true", help="also test the installed fcitx5-rime add-on")
    parser.add_argument("--installer", type=Path, help="install an extracted release bundle using its default mode")
    parser.add_argument("--wubi-aux", action="store_true", help="locally rebuild and use the bundled Wubi auxiliary dictionary")
    parser.add_argument("--market-dir", type=Path, help="test import and live use of plugins from nova-plugins/plugins")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    DBusGMainLoop(set_as_default=True)

    with tempfile.TemporaryDirectory(prefix="nova-ibus-") as temp:
        directory = Path(temp)
        config = directory / "config"
        config.mkdir()
        (config / "config").write_text(
            "[Hotkey]\nModifierOnlyKeyTimeout=1000\n[Hotkey/AltTriggerKeys]\n0=Shift_L\n",
            encoding="utf-8",
        )
        runtime = directory / "runtime"
        runtime.mkdir(mode=0o700)
        engines = ["keyboard-us", "nova"]
        if args.with_rime:
            engines.append("rime")
        profile = ["[Groups/0]", "Name=Test", "Default Layout=us", "DefaultIM=nova"]
        for index, engine in enumerate(engines):
            profile.extend((f"[Groups/0/Items/{index}]", f"Name={engine}"))
        profile.extend(("[GroupOrder]", "0=Test"))
        (config / "profile").write_text("\n".join(profile) + "\n", encoding="utf-8")

        env = dict(os.environ, FCITX_DATA_HOME=str(directory / "data"),
                   FCITX_CONFIG_HOME=str(config), XDG_DATA_HOME=str(directory / "share"),
                   XDG_CONFIG_HOME=str(directory / "xdg-config"), XDG_RUNTIME_DIR=str(runtime),
                   XDG_SESSION_TYPE="wayland", XDG_CURRENT_DESKTOP="GNOME")
        for name in ("DISPLAY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET", "IBUS_ADDRESS"):
            env.pop(name, None)
        installer = [args.installer.resolve()] if args.installer else [root / "scripts/install.sh", "--standard-panel"]
        subprocess.run(installer, env=env, check=True)
        store = None
        if args.wubi_aux or args.market_dir:
            sys.path.insert(0, str(directory / "data/nova-tools"))
            from store import Store
            store = Store(directory / "data")
        if args.wubi_aux:
            store.select_aux("aux-wubi")

        with start_process("dbus-daemon", "--session", "--nofork", "--print-address=1",
                           stdout=subprocess.PIPE, text=True) as daemon:
            address = daemon.stdout.readline().strip()
            if not address:
                raise RuntimeError("Could not start the isolated D-Bus daemon")
            env["DBUS_SESSION_BUS_ADDRESS"] = address
            enabled = "keyboard,nova,dbus,ibusfrontend"
            if args.with_rime:
                enabled += ",rime"
            log = directory / "fcitx.log"
            with log.open("w") as output:
                with start_process("fcitx5", "-D", "--disable=all", f"--enable={enabled}",
                                   "--verbose", "default=4,key_trace=5",
                                   env=env, stdout=output, stderr=subprocess.STDOUT):
                    bus = dbus.bus.BusConnection(address)
                    try:
                        wait_for(lambda: bus.name_has_owner(IBUS) and bus.name_has_owner("org.fcitx.Fcitx5"),
                                 "Fcitx did not register its controller and IBus frontend")
                        verify_input(bus, args.with_rime, args.wubi_aux, store, args.market_dir)
                    except Exception:
                        print(log.read_text(encoding="utf-8", errors="replace"))
                        raise
                    finally:
                        bus.close()


if __name__ == "__main__":
    main()
