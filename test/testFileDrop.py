"""Drop target registration and dispatch on a window that is never shown."""
import os
import tempfile
import time

from p4vasp.gtk3 import Gdk, GLib, Gtk
from p4vasp.gtk3.file_drop import TEXT_INFO, URI_INFO, enable_file_drop


class FakeSelection:
    def __init__(self, uris=None, text=None):
        self.uris, self.text = uris, text

    def get_uris(self):
        return self.uris

    def get_text(self):
        return self.text


def pump(condition, seconds=2):
    deadline = time.monotonic() + seconds
    while not condition() and time.monotonic() < deadline:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        GLib.MainContext.default().iteration(False)
        time.sleep(0.005)


assert Gtk.init_check()[0]
window = Gtk.Window()  # not shown: no pop-up on the desktop
calls = []
received = enable_file_drop(window, calls.append)
targets = window.drag_dest_get_target_list()
names = {targets.find(Gdk.Atom.intern(name, False))[0] for name in ('text/uri-list', 'text/plain', 'UTF8_STRING')}
assert names == {True}, names

with tempfile.TemporaryDirectory() as tmp:
    poscar = os.path.join(tmp, 'a b', 'POSCAR')
    os.makedirs(os.path.dirname(poscar))
    open(poscar, 'w').close()
    uri = GLib.filename_to_uri(poscar, None)
    received(window, None, 0, 0, FakeSelection(uris=[uri, 'https://x/y']), URI_INFO, 0)
    assert calls == [], 'loading must wait for the main loop'
    pump(lambda: calls)
    assert calls == [[poscar]], calls
    # Text drops are accepted only when they name existing paths.
    received(window, None, 0, 0, FakeSelection(text=poscar + '\nnot a path\n'), TEXT_INFO, 0)
    received(window, None, 0, 0, FakeSelection(text='just some words'), TEXT_INFO, 0)
    pump(lambda: len(calls) > 1)
    pump(lambda: False, 0.1)
    assert calls == [[poscar], [poscar]], calls
window.destroy()
print('file drop: OK')
