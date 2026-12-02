"""Hosted Control/Build reflow, bounds, callbacks and coordinate edit precision."""
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback
import cairo
from p4vasp import scheduler
from p4vasp.gtk3 import Gtk
from p4vasp.applet import getAppletFrame
from p4vasp.Selection import selection
ROOT=Path(__file__).resolve().parents[1]

def main():
    assert Gtk.init_check()[0]
    Gtk.Settings.get_default().set_property('gtk-enable-animations',False)
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        data=b'Water\n1\n7 0 0\n0 7 0\n0 0 7\nO H\n1 2\nSelective dynamics\nDirect\n.123456789123 .5 .5 T T T\n.63 .5 .5 T T T\n.47 .63 .5 T T T\n'
        Path('POSCAR').write_bytes(data);Path('CONTCAR').write_bytes(data)
        sys.argv=['p4v.py',str(Path('POSCAR').resolve())]
        ns={'__name__':'model_panels_regression'}
        exec(compile((ROOT/'p4v.py').read_text().split('\nschedule(init())')[0],str(ROOT/'p4v.py'),'exec'),ns)
        ns['schedule'](ns['init']())
        errors=[];sys.excepthook=lambda *args:errors.append(''.join(traceback.format_exception(*args)))
        def pump(seconds=.25):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                next(scheduler())
                for _ in range(25):
                    if not Gtk.events_pending():break
                    Gtk.main_iteration_do(False)
                time.sleep(.004)
        pump(1)
        frame=getAppletFrame();win=frame.root_window
        for kind in ('StructureWindowControlApplet','BuilderApplet'):
            frame.xml.get_widget('astart p4vasp.applet.'+kind+'.'+kind).emit('clicked');pump()
            applet=frame.embedded_applet
            scroll=applet.panel.get_parent().get_parent()
            assert isinstance(scroll,Gtk.ScrolledWindow)
            for width,height in ((1150,900),(900,650),(760,600)):
                win.resize(width,height);pump(.4)
                assert scroll.get_policy()==(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
                assert not scroll.get_hscrollbar().get_mapped()
                assert applet.panel.get_allocated_width()<=scroll.get_allocated_width()
                # Hiding a scrollbar is insufficient: all controls must fit.
                def check(widget):
                    if not widget.get_visible():return
                    if isinstance(widget,(Gtk.Button,Gtk.Entry,Gtk.ComboBox,Gtk.Scale)):
                        x,y=widget.translate_coordinates(applet.panel,0,0)
                        assert x>=0 and x+widget.get_allocated_width()<=applet.panel.get_allocated_width(),(kind,widget.get_name(),x,widget.get_allocated_width())
                    if isinstance(widget,Gtk.Container):
                        for child in widget.get_children():check(child)
                check(applet.panel)
                if kind=='BuilderApplet':
                    assert not applet.treeviewscrolled.get_hscrollbar().get_mapped()
                    area=applet.treeview.get_cell_area(Gtk.TreePath.new_from_string('0'),applet.treeview.get_columns()[-1])
                    assert area.x+area.width<=applet.treeview.get_allocated_width()
                if width==1150:
                    assert not scroll.get_vscrollbar().get_mapped(),kind
                    win.present();pump()
                    shot=cairo.ImageSurface(cairo.FORMAT_ARGB32,win.get_allocated_width(),win.get_allocated_height())
                    win.draw(cairo.Context(shot));shot.write_to_png('/tmp/p4vasp-compact-'+kind+'.png')
            if kind=='StructureWindowControlApplet':
                applet.csadj1.set_value(2);assert frame.model_owner.swin.getMultiple()[0]==2
                applet.csadj1.set_value(1)
                applet.sss_adj.set_value(1.4);assert abs(frame.model_owner.swin.getRadiusFactor()-.7)<1e-8
                applet.sss_adj.set_value(1)
            else:
                assert applet.xml.get_widget('new_atom_button').get_sensitive()
                assert applet.xml.get_widget('a11').get_sensitive()
                source=applet.getCurrentStructure();stored=source[0][0]
                column=applet.treeview.get_columns()[2];renderer=column.get_cells()[0]
                model=applet.treeview.get_model();it=model.get_iter(Gtk.TreePath.new_from_string('0'))
                column.cell_set_cell_data(model,it,False,False)
                assert renderer.get_property('text')=='%.6g'%stored
                entry=Gtk.Entry();renderer.emit('editing-started',entry,'0')
                assert float(entry.get_text())==stored and entry.get_text()!=renderer.get_property('text')
                renderer.emit('edited','0',entry.get_text());assert source[0][0]==stored
                selection().setSelection([0]);selection().notify(None)
                applet.xml.get_widget('unsel_button').clicked();assert not any(source.selective[0])
                applet.xml.get_widget('sel_button').clicked();assert all(source.selective[0])
                applet.xml.get_widget('specie_entry').set_text('0')
                applet.xml.get_widget('new_atom_button').clicked();assert len(source)==4
                selection().setSelection([3]);selection().notify(None)
                applet.xml.get_widget('del_button').clicked();assert len(source)==3
                applet.text_button.set_active(True);pump();assert applet.text_editor.get_visible()
                applet.table_button.set_active(True);pump();assert applet.table_editor.get_visible()
        assert not errors,errors
        assert Path('POSCAR').read_bytes()==data and Path('CONTCAR').read_bytes()==data
        print('PASS hosted panels: no horizontal clipping/scrolling at three sizes, Control/Build actions, full-precision edits, text/table and unchanged files',flush=True)

if __name__=='__main__':
    try:main()
    except BaseException:traceback.print_exc();os._exit(1)
    os._exit(0)
