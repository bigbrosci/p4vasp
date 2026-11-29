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
from p4vasp.applet.BuilderApplet import BuilderApplet
from p4vasp.applet.StructurePreviewApplet import StructurePreviewApplet
from p4vasp.applet.StructureWindowControlApplet import StructureWindowControlApplet
from p4vasp.gtk3 import Gdk, Gtk
from p4vasp.Selection import selection

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ('Cu chain\n2\n8 0 0\n0 8 0\n0 0 8\nCu\n4\nCartesian\n'
           '2 2 2\n3 2 2\n3 3 2\n3.5 3 3\n')

def pump(until=lambda: True):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        for _ in range(8):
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
    assert initial.view.zoom==2
    assert initial.view_tools.get_mapped()
    first=initial.view_tools.get_children()[0].get_nth_item(0)
    rotation=initial.view.rotation
    first.emit('clicked')
    assert initial.view.rotation!=rotation
    initial.view.rotation=rotation
    pick(initial.view, 0)
    pick(initial.view, 1)
    assert selection().getAtoms() == [0,1]
    frame.selection_entry.set_text('0 1')
    assert selection().getAtoms() == [0,1]
    frame.getMenuItem(['Structure','Measure']).activate()
    pump(lambda: isinstance(frame.embedded_applet, MeasureApplet) and
         frame.embedded_applet.model_view.get_mapped())
    measure = frame.embedded_applet
    assert measure.window is None
    assert measure.view_tools.get_mapped()
    assert measure.model_view.zoom==2
    zoom=measure.model_view.zoom
    measure.view_tools.get_children()[1].get_nth_item(1).emit('clicked')
    assert measure.model_view.zoom>zoom
    measure.model_view.zoom=zoom
    assert measure.model_view.get_toplevel() is window
    assert measure.treeview.get_toplevel() is window
    model_x,_ = measure.model_view.translate_coordinates(window,0,0)
    table_x,_ = measure.treeview.translate_coordinates(window,0,0)
    assert model_x < table_x
    assert measure.model_view.get_allocated_width() >= 200
    assert measure.treeview.get_allocated_width() >= 200
    assert selection().getAtoms() == [0,1]
    assert measure.treeview.get_model().iter_n_children(None) == 2
    assert measure.treeview.get_model()[0][0].startswith('<b>0</b>')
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
    startup=frame.embedded_applet
    startup.view_tools.get_children()[0].get_nth_item(6).emit('clicked')  # Orthographic
    pump(lambda: frame.embedded_applet is frame.model_owner and frame.model_owner is not None)
    assert frame.model_owner.swin.view.get_toplevel() is window
    assert selection().getAtoms()==[0,1,2,3]

    def click(applet):
        frame.xml.get_widget('astart p4vasp.applet.'+applet+'.'+applet).emit('clicked')
        pump()

    frame.getMenuItem(['Structure','Measure']).activate()
    pump(lambda: isinstance(frame.embedded_applet, MeasureApplet))
    measure=frame.embedded_applet
    measure.model_view.zoom=1.35
    rotation=measure.model_view.rotation
    click('StructureWindowApplet')
    owner=frame.model_owner
    viewer=owner.swin
    assert frame.embedded_applet is owner and viewer._legacy is None
    assert viewer.widget.get_parent() is frame.applet_box and viewer.view.get_mapped()
    assert viewer.view.rotation==rotation and viewer.view.zoom==1.35
    assert selection().getAtoms()==[0,1,2,3]
    orientation,view_actions=viewer.view_tools.get_children()
    assert orientation.get_parent().get_parent() is viewer.widget
    assert orientation.get_mapped() and view_actions.get_mapped()
    assert orientation.get_n_items()==9 and view_actions.get_n_items()==11
    orientation.get_nth_item(0).emit('clicked')  # Front
    assert viewer.view.rotation!=rotation
    rotation=viewer.view.rotation
    for applet_class in (StructureWindowControlApplet,BuilderApplet):
        click(applet_class.__name__)
        sidebar=frame.embedded_applet
        assert isinstance(sidebar,applet_class)
        assert viewer.view.get_toplevel() is sidebar.panel.get_toplevel() is window
        assert viewer.view.get_mapped() and sidebar.panel.get_mapped()
        assert orientation.get_mapped() and view_actions.get_mapped()
        left,_=viewer.view.translate_coordinates(window,0,0)
        right,_=sidebar.panel.translate_coordinates(window,0,0)
        assert left < right and viewer.view.get_allocated_width()>200
        assert not [widget for widget in Gtk.Window.list_toplevels()
                    if widget is not window and widget.get_visible()]
        if isinstance(sidebar,StructureWindowControlApplet):
            assert sidebar.xml.get_widget('toolbar1').get_parent() is None
            assert sidebar.xml.get_widget('toolbar2').get_parent() is None
            orientation.get_nth_item(4).emit('clicked')  # Top
            assert viewer.view.rotation!=rotation
            orientation.get_nth_item(7).emit('clicked')  # Perspective
            assert viewer._legacy_visible and orientation.get_visible()
            orientation.get_nth_item(6).emit('clicked')  # Orthographic
            assert owner.swin is viewer and viewer.view.get_visible()
            rotation=viewer.view.rotation
        else:
            zoom=viewer.view.zoom
            view_actions.get_nth_item(1).emit('clicked')  # Zoom in
            assert viewer.view.zoom>zoom
            assert [row[0] for row in sidebar.treeview.get_model()]==['0','1','2','3']
            structure=owner.system.INITIAL_STRUCTURE
            sidebar.edited_h(None,'0','2.5',sidebar.model,0)
            assert structure[0][0]==2.5 and viewer.view.data['positions'][0][0]==5.
            assert selection().getAtoms()==[0,1,2,3]
            assert sidebar.treeselect.count_selected_rows()==4
        window.check_resize()
        image=cairo.ImageSurface(cairo.FORMAT_ARGB32,window.get_allocated_width(),window.get_allocated_height())
        window.draw(cairo.Context(image))
        image.write_to_png('/tmp/p4vasp-workspace-'+applet_class.__name__+'.png')
    click('StructureWindowApplet')
    assert frame.embedded_applet is owner and viewer.widget.get_parent() is frame.applet_box
    assert viewer.view.rotation==rotation
    assert path.read_text() == FIXTURE
    print('PASS: CONTCAR Measure, in-window Show/Control/Build, shared selection and camera, and live Build edit',flush=True)
os._exit(0)
