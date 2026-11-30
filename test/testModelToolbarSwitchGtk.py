"""Exercise the shared model widget across real toolbar panel switches."""
import os
from pathlib import Path
import sys
import tempfile
import time

from p4vasp import scheduler
from p4vasp.applet import getAppletFrame
from p4vasp.gtk3 import Gdk, Gtk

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


assert Gtk.init_check()[0]
with tempfile.TemporaryDirectory() as directory:
    os.chdir(directory)
    path = Path("CONTCAR")
    geometry = b"Water\n1\n7 0 0\n0 7 0\n0 0 7\nO H\n1 2\nDirect\n.5 .5 .5\n.63 .5 .5\n.47 .63 .5\n"
    path.write_bytes(geometry)
    sys.argv = ["p4v.py", str(path.resolve())]
    source = ROOT / "p4v.py"
    namespace = {"__name__": "model_toolbar_switch_regression"}
    exec(compile(source.read_text().split("\nschedule(init())")[0], str(source), "exec"), namespace)
    namespace["schedule"](namespace["init"]())
    pump(1)
    frame = getAppletFrame()
    assert frame.embedded_applet.view.get_mapped()
    buttons = {item.get_name().rsplit(".", 1)[-1]: item for item in frame.toolbar.get_children()}
    model = None
    for name in ("IncarApplet", "BuilderApplet", "IncarApplet", "StructureWindowControlApplet") * 3:
        buttons[name].emit("clicked")
        pump(0.25)
        applet = frame.embedded_applet
        assert type(applet).__name__ == name and applet.panel.get_mapped()
        if name == "IncarApplet":
            if model is not None:
                assert model.get_parent() is None
            continue
        viewer = frame.model_owner._cairo_window
        if model is None:
            model = viewer.widget
        assert viewer.widget is model and viewer.view.get_mapped()
        assert len(viewer.view.data["positions"]) == 3
        if name == "BuilderApplet":
            assert applet.treeview.get_mapped()
            assert applet.treeview.get_model().iter_n_children(None) == 3
    buttons["BuilderApplet"].emit("clicked")
    pump(0.25)
    builder = frame.embedded_applet
    view = frame.model_owner._cairo_window.view
    view.set_selection([0])
    source = builder.getCurrentStructure()
    before = tuple(source[0])
    x, y, _ = view.project(view.display_positions()[0])
    for event_type, signal, offset in (
        (Gdk.EventType.BUTTON_PRESS, "button-press-event", 0),
        (Gdk.EventType.BUTTON_RELEASE, "button-release-event", 18),
    ):
        event = Gdk.Event.new(event_type)
        event.window = view.get_window()
        event.button = 1
        event.state = Gdk.ModifierType.CONTROL_MASK
        event.x, event.y = x+offset, y
        assert view.emit(signal, event)
    assert tuple(source[0]) != before
    table = builder.treeview.get_model()
    row = table[0]
    assert all(abs(row[axis+2] - source[0][axis]) < 1e-6 for axis in range(3))
    assert path.read_bytes() == geometry
    print("PASS CONTCAR toolbar switches and atom drag refresh the Build table", flush=True)
os._exit(0)
