#!/usr/bin/python3
"""Optional desktop action for applications without a Linux file picker."""
import os
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib


def choose():
    # GtkFileChooserNative uses the desktop portal when explicitly requested.
    # Fall back to the local GTK dialog on desktops without that service.
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        names = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                              "org.freedesktop.DBus", "ListActivatableNames",
                              None, None, Gio.DBusCallFlags.NONE, 1500, None)
        if "org.freedesktop.portal.Desktop" in names.unpack()[0]:
            os.environ["GTK_USE_PORTAL"] = "1"
    except GLib.Error:
        pass
    from gi.repository import Gtk
    dialog = Gtk.FileChooserNative.new("Open files", None, Gtk.FileChooserAction.OPEN,
                                       "_Open", "_Cancel")
    dialog.set_select_multiple(True)
    dialog.set_local_only(False)
    if dialog.run() != Gtk.ResponseType.ACCEPT:
        return
    paths = [file.get_path() for file in dialog.get_files()]
    dialog.destroy()
    if not paths or not all(paths):
        error = Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR,
                                  buttons=Gtk.ButtonsType.CLOSE,
                                  text="Open the share in Files first. This app needs a mounted local path.")
        error.run()
        return
    program = Path(__file__).with_name("run")
    os.execv(program, [str(program), *paths])


if __name__ == "__main__":
    choose()
