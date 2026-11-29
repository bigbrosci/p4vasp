"""Open CONTCAR, measure in the main window, and select on its embedded model."""
import os
from pathlib import Path
import sys
import tempfile
import time

import cairo
from p4vasp import scheduler
from p4vasp.applet import getAppletFrame
from p4vasp.applet.MeasureApplet import MeasureApplet
from p4vasp.applet.StructurePreviewApplet import StructurePreviewApplet
from p4vasp.gtk3 import Gdk, Gtk
from p4vasp.Selection import selection

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ('Cu chain\n2\n8 0 0\n0 8 0\n0 0 8\nCu\n4\nCartesian\n'
           '2 2 2\n3 2 2\n3 3 2\n3.5 3 3\n')

def pump(until=lambda: True):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        next(scheduler())
        for _ in range(25):
            if not Gtk.events_pending():
                break
            Gtk.main_iteration_do(False)
        if until():
            return
        time.sleep(.01)
    raise AssertionError('Timed out waiting for Measure UI')

def pick(view, atom):
    x,y,_ = view.project(view.display_positions()[atom])
    event = Gdk.Event.new(Gdk.EventType.MOTION_NOTIFY)
    event.x,event.y = x,y
    view.emit('motion-notify-event', event)
    event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    event.keyval = Gdk.KEY_space
    view.emit('key-press-event', event)

assert Gtk.init_check()[0]
with tempfile.TemporaryDirectory(prefix='measure gtk ') as name:
    path = Path(name)/'CONTCAR'
    path.write_text(FIXTURE)
    sys.argv = ['p4v.py', str(path)]
    namespace = {'__name__': 'measure_regression'}
    exec(compile((ROOT/'p4v.py').read_text().split('\nschedule(init())')[0], str(ROOT/'p4v.py'), 'exec'), namespace)
    namespace['schedule'](namespace['init']())
    pump(lambda: getAppletFrame() is not None and
         isinstance(getAppletFrame().embedded_applet, StructurePreviewApplet) and
         getAppletFrame().embedded_applet.view.data is not None)
    frame = getAppletFrame()
    window = frame.root_window
    window.resize(900,650)
    initial = frame.embedded_applet
    pump(lambda: initial.view.get_mapped() and initial.view.get_allocated_width() > 300)
    pick(initial.view, 0)
    pick(initial.view, 1)
    assert selection().getAtoms() == [0,1]
    frame.getMenuItem(['Structure','Measure']).activate()
    pump(lambda: isinstance(frame.embedded_applet, MeasureApplet) and
         frame.embedded_applet.model_view.get_mapped())
    measure = frame.embedded_applet
    assert measure.window is None
    assert measure.model_view.get_toplevel() is window
    assert measure.treeview.get_toplevel() is window
    model_x,_ = measure.model_view.translate_coordinates(window,0,0)
    table_x,_ = measure.treeview.translate_coordinates(window,0,0)
    assert model_x < table_x
    assert measure.model_view.get_allocated_width() >= 200
    assert measure.treeview.get_allocated_width() >= 200
    assert selection().getAtoms() == [0,1]
    assert measure.treeview.get_model().iter_n_children(None) == 2
    assert float(measure.treeview.get_model()[1][1]) == 2
    measure.structureopt.set_active(1)
    assert measure.step == -2
    measure.dist_button.set_active(True)
    assert '2.000000' in measure.treeview.get_model()[0][2]
    pick(measure.model_view, 2)
    assert selection().getAtoms() == [0,1,2] and measure.step == -2
    pick(measure.model_view, 3)
    assert selection().getAtoms() == [0,1,2,3]
    measure.zmat_button.set_active(True)
    table = measure.treeview.get_model()
    assert float(table[2][2]) == 90 and float(table[3][3]) == 63.43
    window.check_resize()
    image = cairo.ImageSurface(cairo.FORMAT_ARGB32,window.get_allocated_width(),window.get_allocated_height())
    window.draw(cairo.Context(image))
    image.write_to_png('/tmp/p4vasp-measure-split.png')
    measure.xml.get_widget('button_close').clicked()
    pump(lambda: isinstance(frame.embedded_applet, StructurePreviewApplet))
    assert selection().getAtoms() == [0,1,2,3]
    assert path.read_text() == FIXTURE
    print('PASS: CONTCAR selection, in-window model and tables, live distance/angles, frame selection, and return to model',flush=True)
os._exit(0)
