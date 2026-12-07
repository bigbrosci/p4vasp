"""Accept files and folders dragged onto a window (Finder, Explorer, Linux file managers).

GTK 3 delivers OS file drops as text/uri-list on X11, Wayland, Windows and
macOS Quartz. Plain-text paths are accepted too when they name existing items.
Children with their own drop targets (Builder rows, text entries) keep them.
"""
import os

from p4vasp.dropped_paths import uris_to_paths
from p4vasp.gtk3 import Gdk, GLib, Gtk

URI_INFO = 1
TEXT_INFO = 2


def dropped_paths(data, info):
    """Existing local paths carried by a Gtk.SelectionData."""
    if info == URI_INFO:
        uris = data.get_uris() or []
    else:
        uris = (data.get_text() or '').splitlines()
    paths = uris_to_paths(uris)
    if info != URI_INFO:
        paths = [path for path in paths if os.path.exists(path)]
    return paths


def enable_file_drop(widget, open_paths):
    """Call open_paths(list_of_paths) after the drop returns to the main loop."""
    targets = Gtk.TargetList.new([])
    targets.add_uri_targets(URI_INFO)
    targets.add_text_targets(TEXT_INFO)
    widget.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY)
    widget.drag_dest_set_target_list(targets)

    def received(_widget, _context, _x, _y, data, info, _time):
        paths = dropped_paths(data, info)
        if paths:
            # Return to the file manager first; loading may take a moment.
            GLib.idle_add(lambda: open_paths(paths) and False)

    widget.connect('drag-data-received', received)
    return received
