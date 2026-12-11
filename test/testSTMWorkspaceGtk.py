"""Exercise the embedded STM view and original controls with a synthetic PARCHG."""
import os
from pathlib import Path
import sys
import tempfile
import time

import cairo
from p4vasp import scheduler
from p4vasp.applet import applets, getAppletFrame
from p4vasp.applet.STMWindowApplet import STMWindowApplet
from p4vasp.applet.STMWindowControlApplet import STMWindowControlApplet
from p4vasp.gtk3 import Gtk

ROOT = Path(__file__).resolve().parents[1]
STRUCTURE = 'STM fixture\n1\n4 0 0\n0 4 0\n0 0 6\nCu\n1\nDirect\n.5 .5 .5\n'


def pump(until=lambda: True):
    deadline = time.monotonic()+15
    while time.monotonic()<deadline:
        for _ in range(8):
            next(scheduler())
        for _ in range(30):
            if not Gtk.events_pending():
                break
            Gtk.main_iteration_do(False)
        if until():
            return
        time.sleep(.01)
    raise AssertionError('STM workspace did not settle')


assert Gtk.init_check()[0]
with tempfile.TemporaryDirectory(prefix='embedded STM ') as folder:
    root=Path(folder)
    os.chdir(root)
    poscar=root/'POSCAR'
    poscar.write_text(STRUCTURE)
    charge=root/'PARCHG'
    values=[1+x+y+2*z for z in range(4) for y in range(4) for x in range(4)]
    charge.write_text(STRUCTURE+'\n4 4 4\n'+' '.join(map(str,values))+'\n')
    original=charge.read_bytes()
    sys.argv=['p4v.py',str(poscar)]
    ns={'__name__':'stm_workspace_regression'}
    exec(compile((ROOT/'p4v.py').read_text().split('\nschedule(init())')[0],str(ROOT/'p4v.py'),'exec'),ns)
    ns['schedule'](ns['init']())
    pump(lambda: getAppletFrame() is not None and getAppletFrame().embedded_applet is not None)
    frame=getAppletFrame()
    window=frame.root_window
    window.resize(1000,720)
    # STM is on the Analysis page (sidebar Analysis > STM card).
    frame.xml.get_widget('astart p4vasp.applet.AnalysisApplet.AnalysisApplet').emit('clicked')
    pump(lambda: getattr(frame.embedded_applet,'hub',None) is not None)
    frame.embedded_applet.hub.card('STM').clicked()
    pump(lambda: isinstance(frame.embedded_applet,STMWindowControlApplet)
         and frame.embedded_applet.embedded_stm.view.plane is not None)
    control=frame.embedded_applet
    stm=control.embedded_stm
    view=stm.view
    assert not any(isinstance(applet,STMWindowApplet) for applet in applets())
    assert not [w for w in Gtk.Window.list_toplevels() if w is not window and w.get_visible()]
    assert view.get_mapped() and view.get_toplevel() is window
    right=control.xml.get_widget('applet_frame')
    assert right.get_mapped() and right.get_toplevel() is window
    assert view.translate_coordinates(window,0,0)[0]<right.translate_coordinates(window,0,0)[0]
    assert view.plane.sizeX()==4 and view.plane.sizeY()==4
    first_values=[view.plane.get(0,j) for j in range(4)]
    control.psadj.set_value(1);pump()
    assert stm.n==1 and [view.plane.get(0,j) for j in range(4)]!=first_values
    assert len(list(view.extra_objects()))==32
    control.csadj1.set_value(2);pump()
    assert len(list(view.extra_objects()))==64
    stm.value=7.
    control.xml.get_widget('currentmodebutton').set_active(True);pump()
    assert stm.mode==1 and view.plane is not None
    control.xml.get_widget('heightmodebutton').set_active(True);pump()
    assert stm.mode==0
    control.xml.get_widget('view_structure_button').set_active(True);pump()
    assert len(view.positions)==1
    control.on_foto_button_clicked_handler(None)
    assert (root/'p4vasp_STM_0001.tga').read_bytes()[2]==2
    window.check_resize()
    image=cairo.ImageSurface(cairo.FORMAT_ARGB32,window.get_allocated_width(),window.get_allocated_height())
    window.draw(cairo.Context(image));image.write_to_png('/tmp/p4vasp-stm-workspace.png')
    frame.xml.get_widget('astart p4vasp.applet.StructureWindowApplet.StructureWindowApplet').emit('clicked')
    pump(lambda: frame.embedded_applet is frame.model_owner)
    assert control.panel is None
    assert charge.read_bytes()==original and poscar.read_text()==STRUCTURE
    print('PASS: STM toolbar, embedded sampled PARCHG, left/right controls, height, replication, overlay and screenshot',flush=True)
os._exit(0)
