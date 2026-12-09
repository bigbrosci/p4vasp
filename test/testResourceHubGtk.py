"""Displayed GTK hub, browser dispatch and temporary-file editor integration."""
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch
from p4vasp.gtk3 import Gtk
from p4vasp.applet.DBApplet import DBApplet
from p4vasp.applet.ModelsApplet import ModelsApplet
from p4vasp.gtk3.element_table import ElementTable
from p4vasp.resource_data import ResourceStore, FILES
from p4vasp.applet.ResourceHubApplet import ResourceEditor

root = Path(__file__).resolve().parents[1]
assert Gtk.init_check()[0], 'A display is required'
with tempfile.TemporaryDirectory() as temporary:
    folder = Path(temporary)
    for relative in FILES.values():
        path = folder/'data'/relative; path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root/'data'/relative, path)
    applet = DBApplet(); applet.store = ResourceStore(folder, folder/'backups')
    window = Gtk.OffscreenWindow(); window.set_size_request(640, 480)
    window.add(applet.createPanel()); applet.initUI(); window.show_all()
    for _ in range(10):
        while Gtk.events_pending(): Gtk.main_iteration()
    assert len(applet.online_buttons) == 24
    assert applet.online_buttons[19].get_child().get_text()=='periodic table'
    assert applet.online_buttons[20].get_child().get_text()=='VTST Tools'
    resource_tabs=applet.useful_tools.get_parent()
    assert [resource_tabs.get_tab_label_text(resource_tabs.get_nth_page(i)) for i in range(resource_tabs.get_n_pages())]==['Databases','Useful tools and links','Help and Support']
    for i, button in enumerate(applet.online_buttons):
        assert applet.online.child_get_property(button, 'left-attach') == i % 4
        assert applet.online.child_get_property(button, 'top-attach') == i // 4
        assert button.get_allocation().width > 40
    from p4vasp.gtk3 import Gdk
    for index, url in [(0, 'https://opencatalystproject.org/'), (2, 'https://materialsproject.org/'), (16, 'https://janaf.nist.gov/'), (17, 'http://www-wales.ch.cam.ac.uk/CCD.html'), (18, 'https://cccbdb.nist.gov/'), (19, 'https://periodictable.com/'), (20, 'https://henkelmangroup.github.io/vtsttools/')]:
        applet.online_buttons[index].clicked()
        assert applet.link_entry.get_text()==url
        assert Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()==url
    for button, (name, url) in zip(applet.online_buttons[21:], (
        ('ASE', 'https://docs.ase-lib.org/index.html#'),
        ('Pymatgen', 'https://github.com/materialsproject/pymatgen'),
        ('RDKit', 'https://www.rdkit.org'),
    )):
        assert button.get_child().get_text() == name
        button.clicked()
        assert applet.link_entry.get_text() == url
        assert Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() == url
    with patch('p4vasp.applet.ResourceHubApplet.Gtk.Clipboard.get', side_effect=RuntimeError('unavailable')):
        applet.online_buttons[0].clicked()
        assert 'Ctrl+C' in applet.link_status.get_text()
        assert applet.link_entry.get_text()=='https://opencatalystproject.org/'
    applet.online_buttons[0].clicked()
    import time
    for _ in range(20):
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(0.01)
    assert applet.link_entry.get_allocation().height>20
    window.get_pixbuf().savev('/tmp/p4vasp-online-links.png','png',[],[])
    resource_tabs.set_current_page(1)
    assert len(applet.tool_buttons) == 6
    for index, url in enumerate(['https://vasp.at/wiki/Main_page', 'https://www.bigbrosci.com/zh-cn/latest/', 'https://docs.ase-lib.org/', 'https://pymatgen.org/', 'https://phonopy.github.io/phonopy/', 'https://cantera.org/']):
        applet.tool_buttons[index].clicked()
        assert applet.tool_entry.get_text() == url
        assert Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() == url
    with patch('p4vasp.applet.ResourceHubApplet.Gtk.Clipboard.get', side_effect=RuntimeError('unavailable')):
        applet.tool_buttons[1].clicked()
        assert 'Ctrl+C' in applet.tool_status.get_text()
    for _ in range(20):
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(0.01)
    assert applet.tool_buttons[1].create_pango_layout('大师兄网站').get_unknown_glyphs_count() == 0
    window.get_pixbuf().savev('/tmp/p4vasp-useful-tools.png', 'png', [], [])
    window.remove(applet.panel)
    models=ModelsApplet()
    window.add(models.createPanel());models.initUI();window.show_all()
    notebook=models.notebook
    assert [notebook.get_tab_label_text(notebook.get_nth_page(i)) for i in range(notebook.get_n_pages())]==['single atom','gas phase','bulk','surface','adsorption','NEB']
    window.remove(models.panel)
    table=ElementTable(applet.store,lambda:window,lambda *args:None)
    window.add(table);window.show_all()
    while Gtk.events_pending(): Gtk.main_iteration()
    properties=table.open_element('H')
    properties.fields[2].set_text('1.02');properties.fields[7].set_text('2.5')
    properties.save_button.clicked()
    assert table.data.rows[0][2]=='1.02' and table.data.rows[0][7]=='2.5'
    properties=table.open_element('H');properties.fields[4].set_text('256')
    properties.save_button.clicked();assert '255' in properties.error.get_text()
    properties.response(Gtk.ResponseType.CANCEL)
    assert table.data.rows[0][4]!='256'
    for _ in range(20):
        while Gtk.events_pending():Gtk.main_iteration()
        time.sleep(.01)
    assert len(table.buttons)==118
    assert table.grid.get_allocation().height>100
    for button in table.buttons.values():
        x,y=button.translate_coordinates(table.grid,0,0)
        assert x>=0 and y>=0
        assert x+button.get_allocated_width()<=table.grid.get_allocated_width()
        assert y+button.get_allocated_height()<=table.grid.get_allocated_height()
    window.get_pixbuf().savev('/tmp/p4vasp-element-table.png','png',[],[])
    assert table.data.rows[117][0]=='Og' and table.data.rows[117][3:7]==['']*4
    window.set_size_request(1100,480)
    for _ in range(20):
        while Gtk.events_pending():Gtk.main_iteration()
        time.sleep(.01)
    window.get_pixbuf().savev('/tmp/p4vasp-periodic-bottom.png','png',[],[])
    editor = ResourceEditor(None, applet.store, 'websites', 'Website catalog', 'name', lambda key: applet.refresh())
    for key in ('elements', 'incar'):
        check = ResourceEditor(None, applet.store, key, key, 'mass' if key == 'elements' else 'categories')
        assert check.contents() == applet.store.read(key)[0]
        check.buffer.set_text(check.contents()+'\n')
        with patch.object(check, 'discard', return_value=False):
            check.close_requested()
            assert check.get_visible()
        check.destroy()
    old = applet.store.read('websites')[1]
    editor.buffer.set_text(editor.contents().replace('Open Catalyst Project', 'Changed title'))
    editor.response(editor, Gtk.ResponseType.APPLY)
    assert applet.store.read('websites')[1] != old
    assert not editor.buffer.get_modified()
    assert list((folder/'backups/websites').glob('*.bak'))
    editor.buffer.set_text('invalid json')
    with patch('p4vasp.applet.ResourceHubApplet.message') as error:
        editor.response(editor, Gtk.ResponseType.APPLY)
        assert error.called
    assert applet.store.read('websites')[1] != b'invalid json'
    editor.destroy(); window.destroy()
print('PASS: four-column displayed grid, periodic element editor, clipboard copy and URL display, editor save/validation/backup')
