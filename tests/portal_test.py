"""End-to-end desktop-portal test on an isolated bus and synthetic video node."""
import base64
import contextlib
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import time

SCRIPT = Path(__file__).resolve()
HELPER = SCRIPT.parents[1] / "linux/portal.py"
DEST = "org.freedesktop.portal.Desktop"
BASE = "/org/freedesktop/portal/desktop"
SESSION = BASE + "/session/test"
TEST_SOURCE = "gemini-test-pattern"


def test_bus():
    with tempfile.TemporaryDirectory(prefix="gemini-pw-", dir="/tmp") as directory:
        env = dict(PATH=os.environ["PATH"], HOME=directory, XDG_CONFIG_HOME=directory + "/config",
                   XDG_RUNTIME_DIR=directory, PIPEWIRE_RUNTIME_DIR=directory,
                   XDG_CACHE_HOME=directory + "/cache", XDG_STATE_HOME=directory + "/state",
                   XDG_DATA_HOME=directory + "/data", GEMINI_TEST_RUNTIME=directory)
        subprocess.run(["dbus-run-session", "--", sys.executable, "-I", "-B", SCRIPT, "--inside"],
                       check=True, env=env, cwd=directory)


def service():
    """Reply to the test helper only on the private dbus-run-session bus."""
    from gi.repository import Gio, GLib
    variant = GLib.Variant
    node = json.loads(Path("node.json").read_text())
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

    def invoke(conn, sender, obj, interface, method, params, invocation):
        if method == "OpenPipeWireRemote":
            with socket.socket(socket.AF_UNIX) as sock:
                sock.connect(str(Path.cwd() / "pipewire-0"))
                fds = Gio.UnixFDList.new()
                index = fds.append(sock.fileno())
                invocation.return_value_with_unix_fd_list(variant("(h)", (index,)), fds)
            return
        if method == "Close":
            Path("closed").touch()
            invocation.return_value(None)
            return
        options = params.unpack()[-1]
        path = BASE + "/request/" + sender[1:].replace(".", "_") + "/" + options["handle_token"]
        result = {}
        if method == "CreateSession":
            result["session_handle"] = variant("s", SESSION)
        elif method == "SelectSources":
            assert options["types"] == 3 and not options["multiple"] and options["persist_mode"] == 0
        elif method == "Start":
            properties = {"pipewire-serial": variant("t", node["info"]["props"]["object.serial"]),
                          "source_type": variant("u", 2)}
            result["streams"] = variant("a(ua{sv})", [(node["id"], properties)])
        else:
            raise AssertionError(method)
        invocation.return_value(variant("(o)", (path,)))
        cancelled = method == "SelectSources" and Path("cancel").exists()
        conn.emit_signal(sender, path, "org.freedesktop.portal.Request", "Response",
                         variant("(ua{sv})", (int(cancelled), result)))

    for name, path in (("ScreenCast", BASE), ("Session", SESSION)):
        xml = Path(f"/usr/share/dbus-1/interfaces/org.freedesktop.portal.{name}.xml").read_text()
        interface = Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0]
        bus.register_object(path, interface, invoke, None, None)
    reply = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                          "RequestName", variant("(su)", (DEST, 4)), None,
                          Gio.DBusCallFlags.NONE, 1500, None)
    assert reply.unpack()[0] == 1
    Path("ready").touch()
    GLib.MainLoop().run()


def wait_until(check):
    for _ in range(60):
        if check():
            return
        time.sleep(0.1)
    raise RuntimeError(f"Timed out waiting for {check}")


def find_source():
    data = json.loads(subprocess.check_output(["pw-dump"], timeout=4))
    for node in data:
        if (node["type"] == "PipeWire:Interface:Node"
                and node["info"]["props"].get("node.name") == TEST_SOURCE):
            Path("node.json").write_text(json.dumps(node))
            return True
    return False


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def frames(process):
    def read(size):
        result = json.loads(process.stdout.readline())
        assert result["kind"] == 2
        data = base64.b64decode(result["image"].split(",")[1], validate=True)
        assert data[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", data[16:24]) == size
        return data

    read((320, 180))
    print("frame", file=process.stdin, flush=True)
    first = read((640, 360))
    time.sleep(0.5)
    print("frame", file=process.stdin, flush=True)
    assert read((640, 360)) != first
    print("stop", file=process.stdin, flush=True)
    assert process.wait(4) == 0 and Path("closed").is_file()


def run():
    with contextlib.ExitStack() as stack:
        def spawn(*args, **kwargs):
            proc = subprocess.Popen(args, **kwargs)
            stack.callback(stop, proc)
            return proc

        with open("test.log", "w") as log:
            spawn("pipewire", stderr=log)
            wait_until(Path("pipewire-0").exists)
            spawn("wireplumber", stderr=log)
            spawn("gst-launch-1.0", "-q", "videotestsrc", "is-live=true", "pattern=ball", "!",
                  "video/x-raw,format=BGRx,width=640,height=360,framerate=8/1", "!",
                  "pipewiresink", "mode=provide",
                  "stream-properties=props,media.class=Video/Source,node.name=" + TEST_SOURCE, stderr=log)
            wait_until(find_source)
            spawn(sys.executable, "-I", "-B", SCRIPT, "--service")
            wait_until(Path("ready").exists)
            command = ["timeout", "20s", sys.executable, "-I", "-B", "-u", HELPER]
            Path("cancel").touch()
            assert not subprocess.check_output(command) and Path("closed").exists()
            Path("cancel").unlink()
            Path("closed").unlink()
            frames(spawn(*command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
    print("PASS private D-Bus, cancel, PipeWire, preview, changing frames and close")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        test_bus()
    else:
        directory = Path(os.environ["GEMINI_TEST_RUNTIME"])
        if not (directory == Path.cwd() == Path(os.environ["XDG_RUNTIME_DIR"])
                and directory.name.startswith("gemini-pw-") and directory.parent == Path("/tmp")):
            raise RuntimeError("Run this test without arguments")
        if sys.argv[1] == "--inside":
            run()
        elif sys.argv[1] == "--service":
            service()
