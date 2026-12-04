"""The open structures are listed beside the panels; one click activates one."""
import os
from pathlib import Path
import sys
import tempfile
import time

from p4vasp import scheduler
from p4vasp.applet import getAppletFrame
from p4vasp.SystemPM import getCurrentSystemPM, systemlist
from p4vasp.gtk3 import Gtk
from p4vasp.gtk3.system_list import display_name

ROOT = Path(__file__).resolve().parents[1]


def pump(seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        next(scheduler())
        for _ in range(25):
            if not Gtk.events_pending():
                break
            Gtk.main_iteration_do(False)
        time.sleep(0.004)


def labels(panel):
    return [row.get_child().get_text() for row in panel.listbox.get_children()]


def selected(panel):
    row = panel.listbox.get_selected_row()
    return None if row is None else row.get_child().get_text()


assert Gtk.init_check()[0]
with tempfile.TemporaryDirectory() as directory:
    os.chdir(directory)
    names = ["a/POSCAR", "b/POSCAR", "c/CONTCAR"]
    for i, name in enumerate(names):
        path = Path(name)
        path.parent.mkdir()
        path.write_text("S%d\n1\n7 0 0\n0 7 0\n0 0 7\nO H\n1 %d\nDirect\n.5 .5 .5\n%s" % (
            i, i+1, "".join(".%d .5 .5\n" % (6+k) for k in range(i+1))))
    sys.argv = ["p4v.py"] + names
    source = ROOT / "p4v.py"
    namespace = {"__name__": "system_list_regression"}
    exec(compile(source.read_text().split("\nschedule(init())")[0], str(source), "exec"), namespace)
    namespace["schedule"](namespace["init"]())
    pump(1.5)
    frame = getAppletFrame()
    panel = frame.system_list_panel
    window = frame.root_window
    window.resize(1100, 720)
    pump(0.5)

    assert len(systemlist()) == 3
    assert labels(panel) == names, labels(panel)
    assert panel.widget.get_mapped() and panel.listbox.get_mapped()
    assert selected(panel) == display_name(getCurrentSystemPM())
    # Clicking rows activates them; rows keep the opening order.
    for index in (2, 0, 1, 2):
        row = panel.listbox.get_row_at_index(index)
        panel.listbox.select_row(row)
        pump(0.3)
        assert display_name(getCurrentSystemPM()) == names[index]
        assert labels(panel) == names
        assert selected(panel) == names[index]
        active = frame.system_options.get_active()
        assert frame.system_item_targets[active] is getCurrentSystemPM()
    # The dropdown still works and moves the list highlight.
    for i, target in enumerate(frame.system_item_targets):
        if display_name(target) == names[0]:
            frame.system_options.set_active(i)
            break
    pump(0.3)
    assert display_name(getCurrentSystemPM()) == names[0]
    assert selected(panel) == names[0]
    # Shown again with the visible model on another toolbar panel.
    buttons = {item.get_name().rsplit(".", 1)[-1]: item for item in frame.toolbar.get_children()}
    buttons["BuilderApplet"].emit("clicked")
    pump(0.6)
    assert panel.widget.get_mapped()
    panel.listbox.select_row(panel.listbox.get_row_at_index(1))
    pump(0.6)
    assert display_name(getCurrentSystemPM()) == names[1]
    assert display_name(frame.embedded_applet.system) == names[1]
    shot = os.environ.get("P4VASP_SYSTEM_LIST_SHOT")
    if shot:
        from p4vasp.gtk3 import Gdk
        gdk_window = window.get_window()
        width, height = gdk_window.get_width(), gdk_window.get_height()
        Gdk.pixbuf_get_from_window(gdk_window, 0, 0, width, height).savev(shot, "png", [], [])
    # Panels that hide System/Selection hide the list as well.
    if "ModelsApplet" in buttons:
        buttons["ModelsApplet"].emit("clicked")
        pump(0.6)
        assert not panel.widget.get_visible()
        buttons["BuilderApplet"].emit("clicked")
        pump(0.6)
        assert panel.widget.get_visible()
    print("system list panel: OK", flush=True)
    os._exit(0)
