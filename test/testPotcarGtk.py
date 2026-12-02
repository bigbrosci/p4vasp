"""Real GTK generator/menu and element-default editing with synthetic potentials."""
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback
from unittest.mock import patch
import cairo
from p4vasp import scheduler
from p4vasp.gtk3 import Gtk
from p4vasp.resource_data import ResourceStore
from p4vasp.gtk3.element_table import ElementTable
from p4vasp.potcar import settings, preferred
from p4vasp.applet import getAppletFrame
from testPotcar import fake, POSCAR, ROOT


def pump(seconds=.2):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        next(scheduler())
        for _ in range(30):
            if not Gtk.events_pending(): break
            Gtk.main_iteration_do(False)
        time.sleep(.005)


def main():
    assert Gtk.init_check()[0]
    errors=[]; sys.excepthook=lambda *args: errors.append(''.join(traceback.format_exception(*args)))
    with tempfile.TemporaryDirectory() as temporary:
        folder=Path(temporary); os.chdir(folder)
        library=folder/'potcars'/'PBE.64'
        for name in ('Cu','Cu_pv','Cu_sv','Cu_GW','Cu_pv_GW','Cu_h','O'):fake(library,name)
        source=folder/'POSCAR';source.write_text(POSCAR)
        store=ResourceStore(ROOT,folder/'backups',folder/'profile')
        with patch('p4vasp.potcar.library_root',return_value=folder/'potcars'), \
             patch('p4vasp.gtk3.potcar.ResourceStore',return_value=store):
            sys.argv=['p4v.py',str(source)]
            ns={'__name__':'potcar_gui_test'}
            exec(compile((ROOT/'p4v.py').read_text().split('\nschedule(init())')[0],str(ROOT/'p4v.py'),'exec'),ns)
            ns['schedule'](ns['init']());pump(1)
            frame=getAppletFrame();parent=frame.root_window;parent.resize(1000,700);pump()
            frame.getMenuItem(['File','Generate POTCAR…']).activate();pump()
            from p4vasp.gtk3.potcar import PotcarDialog
            dialog=next(w for w in Gtk.Window.list_toplevels() if isinstance(w,PotcarDialog))
            assert dialog.species==['Cu','O','Cu']
            assert [c.get_active_text() for c in dialog.choices]==['Cu_pv','O','Cu_pv']
            assert dialog.get_widget_for_response(Gtk.ResponseType.APPLY).get_mapped()
            assert dialog.get_widget_for_response(Gtk.ResponseType.APPLY).get_sensitive()
            dialog.output.set_text(str(folder/'POTCAR'));dialog.response(Gtk.ResponseType.APPLY)
            expected=b''.join((library/n/'POTCAR').read_bytes() for n in ('Cu_pv','O','Cu_pv'))
            assert (folder/'POTCAR').read_bytes()==expected
            dialog.response(Gtk.ResponseType.APPLY);assert 'exists' in dialog.error.get_text()
            dialog.replace.set_active(True);dialog.response(Gtk.ResponseType.APPLY)
            assert 'Saved' in dialog.error.get_text()
            dialog.defaults_button.clicked();assert settings(store)['library']==str(library)
            for width,height in ((650,530),(460,400)):
                dialog.resize(width,height);pump()
                assert dialog.get_widget_for_response(Gtk.ResponseType.APPLY).get_mapped()
                scroll=dialog.get_content_area().get_children()[0]
                assert not scroll.get_hscrollbar().get_mapped()
            dialog.resize(650,530);pump();dialog.present();pump()
            shot=cairo.ImageSurface(cairo.FORMAT_ARGB32,dialog.get_allocated_width(),dialog.get_allocated_height())
            dialog.draw(cairo.Context(shot));shot.write_to_png('/tmp/p4vasp-potcar-generator.png')
            dialog.response(Gtk.ResponseType.CLOSE);pump()
            table=ElementTable(store,lambda:parent,lambda *args:errors.append(args))
            editor=table.open_element('Cu');pump()
            assert editor.potential.buttons['Cu_pv'].get_active()
            before=store.read('potcar')[1]
            editor.potential.buttons['Cu'].clicked()
            assert editor.potential.selected=='Cu'
            assert sum(b.get_active() for b in editor.potential.buttons.values())==1
            editor.potential.buttons['Cu'].clicked()
            assert editor.potential.buttons['Cu'].get_active()
            assert store.read('potcar')[1]==before  # Only Save persists the choice.
            assert 'ZVAL:' in editor.potential.metadata.get_text()
            editor.save_button.clicked();pump()
            assert preferred(settings(store),library,'Cu')=='Cu'
            editor=table.open_element('Cu');pump()
            assert editor.potential.selected=='Cu' and editor.potential.buttons['Cu'].get_active()
            for width in (520,420):
                editor.resize(width,720);pump()
                for button in editor.potential.buttons.values():
                    assert button.get_mapped()
                    x,_=button.translate_coordinates(editor.potential,0,0)
                    assert x>=0 and x+button.get_allocated_width()<=editor.potential.get_allocated_width()
            editor.present();pump()
            assert editor.save_button.get_mapped()
            shot=cairo.ImageSurface(cairo.FORMAT_ARGB32,editor.get_allocated_width(),editor.get_allocated_height())
            editor.draw(cairo.Context(shot));shot.write_to_png('/tmp/p4vasp-potcar-element.png')
            # A failed preference write rolls back other element edits.
            original_radius=table.data.rows[28][3]
            editor.fields[3].set_text('1.234')
            with patch.object(editor.potential,'save',side_effect=OSError('synthetic save failure')):
                editor.save_button.clicked()
            assert 'synthetic save failure' in editor.error.get_text()
            assert table.data.rows[28][3]==original_radius
            editor.response(Gtk.ResponseType.CANCEL);table.destroy()
            frame.xml.get_widget('astart p4vasp.applet.IncarApplet.IncarApplet').emit('clicked');pump()
            assert frame.embedded_applet.potcar_button.get_mapped()
            frame.embedded_applet.potcar_button.clicked();pump()
            dialog=next(w for w in Gtk.Window.list_toplevels() if isinstance(w,PotcarDialog) and w.get_visible())
            assert [c.get_active_text() for c in dialog.choices]==['Cu','O','Cu']
            dialog.response(Gtk.ResponseType.CLOSE)
            assert source.read_text()==POSCAR and not errors,errors
            print('PASS POTCAR File/INCAR entry points, bounded generator, exact output, overwrite policy, element save/reopen and shared defaults',flush=True)


if __name__=='__main__':
    try:main()
    except BaseException:traceback.print_exc();os._exit(1)
    os._exit(0)
