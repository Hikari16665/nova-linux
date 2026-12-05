"""Exercise the IBus frontend against a separate Fcitx session."""

import argparse
from contextlib import contextmanager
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


def verify_input(bus, with_rime, aux=None):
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
                for char, code in NIHAO_KEYS:
                    context.ProcessKeyEvent(ord(char), code, 0)
                    context.ProcessKeyEvent(ord(char), code, RELEASE)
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
    for char, code in NIHAO_KEYS:
        context.ProcessKeyEvent(ord(char), code, 0)
        context.ProcessKeyEvent(ord(char), code, RELEASE)
    wait_for(lambda: commits == ["你好"], "Fcitx switched back to Nova but left its mode set to English", seconds=3)
    print("nova: Fcitx's temporary switch back to Nova restored Chinese input")

    if aux:
        commits.clear()
        context.Reset()
        for char, code in (("n", 49), ("i", 23), ("W", 17), ("Q", 16), (" ", 57)):
            context.ProcessKeyEvent(ord(char), code, 0)
            context.ProcessKeyEvent(ord(char), code, RELEASE)
        wait_for(lambda: bool(commits), "Nova did not commit after rebuilt Wubi auxiliary input")
        if commits != ["你"]:
            raise RuntimeError(f"Wubi auxiliary code niWQ: commits={commits!r}")
        print("nova: rebuilt Wubi auxiliary code niWQ committed 你")

    context.FocusOut()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-rime", action="store_true", help="also test the installed fcitx5-rime add-on")
    parser.add_argument("--installer", type=Path, help="install an extracted release bundle using its default mode")
    parser.add_argument("--wubi-aux", action="store_true", help="locally rebuild and use the bundled Wubi auxiliary dictionary")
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
        if args.wubi_aux:
            sys.path.insert(0, str(directory / "data/nova-tools"))
            from store import Store
            Store(directory / "data").select_aux("aux-wubi")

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
                        verify_input(bus, args.with_rime, args.wubi_aux)
                    except Exception:
                        print(log.read_text(encoding="utf-8", errors="replace"))
                        raise
                    finally:
                        bus.close()


if __name__ == "__main__":
    main()
