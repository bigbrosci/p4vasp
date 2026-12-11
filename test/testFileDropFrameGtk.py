"""Dropping files/folders on the real main window opens them in Structures.

Shows the main window: run on a headless display (Xvfb/Broadway) or with consent.
Real OS drags from Finder/Explorer/file managers still need a manual check.
"""
import os
from pathlib import Path
import sys
import tempfile
import time

from p4vasp import scheduler
from p4vasp.applet import getAppletFrame
from p4vasp.SystemPM import getCurrentSystemPM, systemlist
from p4vasp.gtk3 import Gdk, GLib, Gtk
from p4vasp.gtk3.system_list import display_name

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "test"))


def poscar(path, comment, n=1):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("%s\n1\n7 0 0\n0 7 0\n0 0 7\nO H\n1 %d\nDirect\n.5 .5 .5\n%s" % (
        comment, n, "".join(".%d .5 .5\n" % (6+k) for k in range(n))))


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


assert Gtk.init_check()[0]
with tempfile.TemporaryDirectory() as directory:
    os.chdir(directory)
    top = Path(directory).resolve()
    poscar(top / "start/POSCAR", "start")
    for i in range(3):
        poscar(top / "neb" / ("%02d" % i) / "POSCAR", "image%d" % i, i+1)
    poscar(top / "single/CONTCAR", "relaxed", 2)
    poscar(top / "loose.vasp", "loose", 3)
    (top / "notes.txt").write_text("not a structure\n")
    (top / "empty").mkdir()

    sys.argv = ["p4v.py", "start/POSCAR"]
    source = ROOT / "p4v.py"
    namespace = {"__name__": "file_drop_regression"}
    exec(compile(source.read_text().split("\nschedule(init())")[0], str(source), "exec"), namespace)
    namespace["schedule"](namespace["init"]())
    pump(1.5)
    frame = getAppletFrame()
    window = frame.root_window
    panel = frame.system_list_panel
    targets = window.drag_dest_get_target_list()
    assert targets is not None and targets.find(Gdk.Atom.intern("text/uri-list", False))[0]
    assert len(systemlist()) == 1

    opened = frame.openDroppedPaths([str(top / "neb"), str(top / "single"), str(top / "loose.vasp")])
    pump(0.8)
    assert len(opened) == 5, opened
    assert len(systemlist()) == 6, [s.URL for s in systemlist()]
    assert getCurrentSystemPM().INITIAL_STRUCTURE.comment.strip() == "loose"
    assert panel.widget.get_mapped() and len(labels(panel)) == 6, labels(panel)
    assert frame.system_options.get_active() >= 0
    assert frame.system_item_targets[frame.system_options.get_active()] is getCurrentSystemPM()

    # Dropping an open item again activates it rather than duplicating it.
    frame.openDroppedPaths([str(top / "neb" / "01")])
    pump(0.5)
    assert len(systemlist()) == 6
    assert getCurrentSystemPM().INITIAL_STRUCTURE.comment.strip() == "image1"
    assert labels(panel)[panel.listbox.get_selected_row().get_index()] == display_name(getCurrentSystemPM())

    # Unusable drops report an error and leave the open systems unchanged.
    assert frame.openDroppedPaths([str(top / "notes.txt"), str(top / "empty")]) == []
    pump(0.3)
    assert len(systemlist()) == 6
    assert getCurrentSystemPM().INITIAL_STRUCTURE.comment.strip() == "image1"

    # A calculation folder opens like `p4v` started inside it: DOSCAR gives a
    # DOSCAR system whose structure comes from POSCAR; vasprun.xml wins.
    from dos_projected_fixtures import projected_calculation
    from p4vasp.SystemPM import DoscarSystemPM, XMLSystemPM
    dos_folder = projected_calculation(top / "dos calc")
    poscar(dos_folder / "CONTCAR", "relaxed FeNi")
    xml_folder = projected_calculation(top / "xml calc", xml=True)
    assert frame.openDroppedPaths([str(xml_folder), str(dos_folder)]) == [
        str(xml_folder / "vasprun.xml"), str(dos_folder / "DOSCAR")]
    pump(0.8)
    assert len(systemlist()) == 8
    xml_system = [s for s in systemlist() if isinstance(s, XMLSystemPM)]
    assert len(xml_system) == 1
    current = getCurrentSystemPM()
    assert isinstance(current, DoscarSystemPM), type(current)
    assert current.INITIAL_STRUCTURE.comment.strip() == "FeNi test"
    assert current.TOTAL_DOS is not None and current.PARTIAL_DOS is not None
    assert abs(float(current.E_FERMI)) >= 0
    # Opening the DOS panel reads the dropped folder's DOSCAR.
    buttons = {item.get_name().rsplit(".", 1)[-1]: item for item in frame.toolbar.get_children()}
    buttons["AnalysisApplet"].emit("clicked")
    pump(1.5)
    frame.embedded_applet.hub.card("DOS + bands").clicked()
    pump(1.5)
    assert frame.embedded_applet.system is current, frame.embedded_applet

    shot = os.environ.get("P4VASP_FILE_DROP_SHOT")
    if shot:
        gdk_window = window.get_window()
        Gdk.pixbuf_get_from_window(gdk_window, 0, 0, gdk_window.get_width(),
                                   gdk_window.get_height()).savev(shot, "png", [], [])
    print("file drop frame: OK", flush=True)
    os._exit(0)
