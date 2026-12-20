#!/usr/bin/python3
"""A small desktop integration fixture. SPDX-License-Identifier: 0BSD"""
import os
import sys
import tempfile
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

note = Path(os.environ["WIN2FREE_DATA"]) / "note.txt"
window = Gtk.Window(title="Pocket Note")
window.set_default_size(540, 380)
layout = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
window.add(layout)
bar = Gtk.Box(spacing=12, margin=10)
layout.pack_start(bar, False, False, 0)
status = Gtk.Label(label="Changes save on close")
bar.pack_start(status, False, False, 0)
button = Gtk.Button(label="Save")
bar.pack_end(button, False, False, 0)
scroll = Gtk.ScrolledWindow()
layout.pack_start(scroll, True, True, 0)
editor = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=16,
                      right_margin=16, top_margin=16, bottom_margin=16)
scroll.add(editor)
buffer = editor.get_buffer()
if note.exists():
    buffer.set_text(note.read_text(encoding="utf-8"))
buffer.set_modified(False)


def save(*_):
    try:
        temporary = note.with_suffix(".tmp")
        temporary.write_text(buffer.get_text(*buffer.get_bounds(), True), encoding="utf-8")
        temporary.replace(note)
        buffer.set_modified(False)
        status.set_text("Saved")
        return True
    except OSError as error:
        dialog = Gtk.MessageDialog(transient_for=window, message_type=Gtk.MessageType.ERROR,
                                   buttons=Gtk.ButtonsType.CLOSE, text=str(error))
        dialog.run()
        dialog.destroy()
        return False


def close(*_):
    return buffer.get_modified() and not save()


buffer.connect("changed", lambda _: status.set_text("Changes save on close"))
button.connect("clicked", save)
window.connect("delete-event", close)
window.connect("destroy", lambda _: Gtk.main_quit() if Gtk.main_level() else None)
window.show_all()
if sys.argv[1:] == ["--smoke-test"]:
    assert window.get_mapped()
    with tempfile.TemporaryDirectory(dir=note.parent) as folder:
        note = Path(folder) / "smoke.txt"
        buffer.set_text("Test note")
        assert save() and note.read_text() == "Test note"
    window.destroy()
else:
    Gtk.main()
