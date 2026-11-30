"""Models tab layout, three independent selections and placement workflow."""
import os
from pathlib import Path
import tempfile
import time
from unittest.mock import patch

import cairo
from p4vasp.applet.ModelsApplet import ModelsApplet
from p4vasp.gtk3 import Gdk, Gtk
from p4vasp.gtk3.structure_shortcuts import StructureShortcuts
from p4vasp.Selection import selection
from p4vasp.Structure import Structure
from testAdsorption import ADSORBATE, SUBSTRATE


def pump():
    until = time.monotonic() + .3
    while time.monotonic() < until:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.005)


def key(view, keyval, state=0):
    event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    event.keyval = keyval
    event.state = state
    assert view.emit('key-press-event', event)


def choose(panel, index):
    view = panel.view
    view.pointer = view.project(view.display_positions()[index])[:2]
    key(view, Gdk.KEY_space)
    assert view.selected.getAtoms() == [index]


assert Gtk.init_check()[0]
with tempfile.TemporaryDirectory() as directory:
    folder = Path(directory)
    molecule, slab, output = (folder / name for name in ('molecule.vasp', 'slab.vasp', 'POSCAR'))
    molecule.write_text(ADSORBATE)
    slab.write_text(SUBSTRATE)
    window = Gtk.Window()
    window.set_default_size(900, 650)
    StructureShortcuts(window, lambda: None, lambda: None)
    models = ModelsApplet()
    window.add(models.createPanel())
    models.initUI()
    window.show_all()
    models.notebook.set_current_page(4)
    pump()
    page = models.adsorption_page
    assert models.notebook.get_tab_label_text(models.notebook.get_nth_page(4)) == 'adsorption'
    assert not page.build_button.get_sensitive()
    for panel, path in ((page.species, molecule), (page.substrate, slab)):
        assert panel.view.get_mapped() and panel.view.get_allocated_height() >= 130
        buttons, *_ = panel.content.get_children()
        open_button = buttons.get_children()[0]
        with patch('p4vasp.gtk3.adsorption.CompactFileDialog.run', return_value=path):
            open_button.clicked()
    pump()
    assert page.build_button.get_sensitive()
    assert page.species.view.get_toplevel() is page.substrate.view.get_toplevel() is page.result.view.get_toplevel() is window
    assert page.species.view.translate_coordinates(window, 0, 0)[1] < page.substrate.view.translate_coordinates(window, 0, 0)[1]
    assert page.substrate.view.translate_coordinates(window, 0, 0)[0] < page.result.view.translate_coordinates(window, 0, 0)[0]
    selection().setSelection([9])
    for panel, field in ((page.species, page.anchors), (page.substrate, page.site)):
        choose(panel, 0)
        page.capture(None, panel, field)
    assert selection().getAtoms() == [9]
    assert page.species.view.selected.getAtoms() == page.substrate.view.selected.getAtoms() == [0]
    assert page.site_label.get_text() == 'Top site'
    page.site.set_text('0, 1')
    assert page.site_label.get_text() == 'Bridge site'
    page.build_button.clicked()
    assert page.result.structure is not None
    page.site.set_text('0')
    page.build_button.clicked()
    assert page.save_button.get_sensitive(), page.status.get_text()
    combined = page.result.structure
    assert len(combined) == 4 and combined.selective[0] == [False, False, False]
    page.result.view.set_selection([3])
    before = tuple(combined[3])
    key(page.result.view, Gdk.KEY_Right)
    moved = tuple(combined[3])
    assert moved != before
    page.result.view.grab_focus()
    ctrl = Gdk.ModifierType.CONTROL_MASK
    key(window, Gdk.KEY_z, ctrl)
    assert tuple(combined[3]) == before
    key(window, Gdk.KEY_z, ctrl | Gdk.ModifierType.SHIFT_MASK)
    assert tuple(combined[3]) == moved
    view = page.result.view
    x, y, _ = view.project(view.display_positions()[3])
    for event_type, signal, offset in (
        (Gdk.EventType.BUTTON_PRESS, 'button-press-event', 0),
        (Gdk.EventType.BUTTON_RELEASE, 'button-release-event', 10),
    ):
        event = Gdk.Event.new(event_type)
        event.window = view.get_window()
        event.button = 1
        event.state = ctrl
        event.x, event.y = x+offset, y
        assert view.emit(signal, event)
    dragged = tuple(combined[3])
    assert dragged != moved
    key(window, Gdk.KEY_z, ctrl)
    assert tuple(combined[3]) == moved
    key(window, Gdk.KEY_z, ctrl | Gdk.ModifierType.SHIFT_MASK)
    assert tuple(combined[3]) == dragged
    with patch('p4vasp.gtk3.adsorption.CompactFileDialog.run', return_value=output):
        page.save_button.clicked()
    assert Structure(str(output)).toString() == combined.toString()
    key(page.species.view, Gdk.KEY_Right)
    assert page.result.structure is None and not page.save_button.get_sensitive()
    page.build_button.clicked()
    pump()
    image = cairo.ImageSurface(cairo.FORMAT_ARGB32, window.get_allocated_width(), window.get_allocated_height())
    window.draw(cairo.Context(image))
    image.write_to_png('/tmp/p4vasp-adsorption-workspace.png')
    bad = folder / 'broken.vasp'
    bad.write_text('Incomplete POSCAR\n1\n')
    open_substrate = page.substrate.content.get_children()[0].get_children()[0]
    with patch('p4vasp.gtk3.adsorption.CompactFileDialog.run', return_value=bad):
        open_substrate.clicked()
    assert 'Could not open broken.vasp' in page.status.get_text()
    assert page.result.structure is not None
    page.substrate.view.set_selection([1])
    key(page.substrate.view, Gdk.KEY_Delete)
    assert len(page.substrate.structure) == 1 and page.site.get_text() == ''
    assert page.result.structure is None

    page.load_structure(page.substrate, Structure(str(slab)))
    page.dual_mode.set_active(True)
    dual = page.binding_fields.get_visible_child()
    assert page.binding_fields.get_visible_child_name() == 'dual'
    page.species.view.set_selection([0, 1])
    dual.get_child_at(2, 0).clicked()
    assert not page.a1.get_text() and 'exactly one' in page.status.get_text()
    for row, (panel, picked, field, expected) in enumerate((
        (page.species, [0], page.a1, '0'),
        (page.species, [1], page.b1, '1'),
        (page.substrate, [0, 1], page.a2, '0, 1'),
        (page.substrate, [1], page.b2, '1'),
    )):
        panel.view.set_selection(picked)
        button = dual.get_child_at(2, row)
        button.clicked()
        assert field.get_text() == expected and not panel.view.selected.getAtoms()
    page.build_button.clicked()
    assert page.result.structure is not None and page.save_button.get_sensitive()
    assert 'Spacing differs' in page.status.get_text()
    pump()
    assert page.save_button.get_mapped()
    image = cairo.ImageSurface(cairo.FORMAT_ARGB32, window.get_allocated_width(), window.get_allocated_height())
    window.draw(cairo.Context(image))
    image.write_to_png('/tmp/p4vasp-dual-binding.png')
    page.single_mode.set_active(True)
    assert page.binding_fields.get_visible_child_name() == 'single'
    assert page.a2.get_text() == '0, 1'

    assert molecule.read_text() == ADSORBATE and slab.read_text() == SUBSTRATE
    assert selection().getAtoms() == [9]
    print('PASS Models adsorption layout, files, independent picking, placement, view editing and POSCAR save', flush=True)
os._exit(0)
