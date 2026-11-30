"""Four-panel Models workspace for preparing an adsorption geometry."""
from io import StringIO
from pathlib import Path
import re

from gi.repository import Pango

from p4vasp.adsorption import build_adsorption, build_dual_adsorption, substrate_site
from p4vasp.atom_movement import delete_selected, move_selected, rotate_selected, translate_selected
from p4vasp.gas_phase_inputs import poscar, read_xyz, suggested_cell
from p4vasp.gtk3 import Gtk
from p4vasp.gtk3.file_dialogs import CompactFileDialog
from p4vasp.gtk3.structure_view import StructureView, structure_data
from p4vasp.Selection import Selection
from p4vasp.Structure import Structure
from p4vasp.structure_history import StructureHistory
from p4vasp.util import ParseException


def parse_poscar(text):
    structure = Structure()
    structure.read(StringIO(text))
    return structure


def molecule_structure(molecule):
    return parse_poscar(poscar(molecule, suggested_cell(molecule)))


class AdsorptionPreview(Gtk.Frame):
    def __init__(self, title, changed, *, show_cell=True):
        super().__init__(label=title)
        self.structure = None
        self.history = None
        self.changed = changed
        self.view = StructureView(self, selected=Selection())
        self.view.restore_local_structure = self.restore
        self.view.wrap_positions = False
        self.view.show_cell = show_cell
        self.view.default_zoom = 1.
        self.view.set_size_request(195, 130)
        self.view.set_hexpand(True)
        self.view.set_vexpand(True)
        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin=5)
        self.add(self.content)
        self.content.pack_start(self.view, True, True, 0)
        self.selection_label = Gtk.Label(xalign=0)
        self.selection_label.set_ellipsize(Pango.EllipsizeMode.END)
        self.content.pack_start(self.selection_label, False, False, 0)
        self.notifyAtomSelection(self.view.selected, self)

    def set_structure(self, structure, *, keep_camera=False):
        data = structure_data(structure) if structure is not None and len(structure) else None
        if data:
            camera = (self.view.pan, self.view.zoom, getattr(self.view, 'center', None),
                      getattr(self.view, 'extent', None))
            self.view.set_data(data)
            if keep_camera and camera[2] is not None:
                self.view.pan, self.view.zoom, self.view.center, self.view.extent = camera
            elif not keep_camera:
                self.view.pan = (0., 0., 0.)
        else:
            self.view.data = None
        if structure is not self.structure:
            self.history = StructureHistory(structure, self.view.selected) if structure is not None else None
            self.structure = structure
        if not keep_camera:
            self.view.set_selection([])
        else:
            self.notifyAtomSelection(self.view.selected, self)

    def notifyAtomSelection(self, selection, origin):
        atoms = sorted(set(selection.getAtoms()))
        indices = ', '.join(map(str, atoms))
        text = f'Selected: {indices or "none"}'
        self.selection_label.set_text(text)
        self.selection_label.set_tooltip_text(text)
        self.view.queue_draw()

    def editable_source(self):
        return self.structure

    def edit(self, operation, direction=None):
        atoms = self.view.selected.getAtoms()
        if not atoms:
            return
        before = self.history.snapshot()
        try:
            if operation == 'delete':
                changed = delete_selected(self.structure, atoms)
                if changed:
                    self.view.set_selection([])
            elif operation == 'move':
                changed = move_selected(self.structure, atoms, direction)
            elif operation == 'translate':
                changed = translate_selected(self.structure, atoms, direction)
            else:
                changed = rotate_selected(self.structure, atoms, direction) is not None
            if changed:
                self.history.record(before)
                self.set_structure(self.structure, keep_camera=True)
                self.changed(self, operation)
        except (ValueError, ArithmeticError) as error:
            self.changed(self, str(error), failed=True)

    def restore(self, *, redo):
        if self.history is None or not self.history.restore(redo):
            return False
        self.set_structure(self.structure, keep_camera=True)
        self.changed(self, 'restore')
        return True


class AdsorptionPage(Gtk.Grid):
    def __init__(self, gas_molecule, surface_result):
        super().__init__(column_spacing=8, row_spacing=8, margin=8,
                         column_homogeneous=True, row_homogeneous=True)
        self.directory = Path.cwd()
        self.species = AdsorptionPreview('Species', self.structure_changed, show_cell=False)
        self.substrate = AdsorptionPreview('Surface / substrate', self.structure_changed)
        self.result = AdsorptionPreview('Adsorption model', self.structure_changed)
        for panel, column, row in ((self.species, 0, 0), (self.substrate, 0, 1), (self.result, 1, 1)):
            self.attach(panel, column, row, 1, 1)

        self.add_sources(self.species, 'Open POSCAR / XYZ', 'Use gas phase', gas_molecule, molecule_structure)
        self.add_sources(self.substrate, 'Open POSCAR', 'Use surface result', surface_result,
                         lambda result: parse_poscar(result['poscar']))

        frame = Gtk.Frame(label='Placement')
        controls = Gtk.Grid(column_spacing=6, row_spacing=6, margin=6)
        frame.add(controls)
        self.attach(frame, 1, 0, 1, 1)
        self.single_mode = Gtk.RadioButton.new_with_label_from_widget(None, 'Single binding')
        self.dual_mode = Gtk.RadioButton.new_with_label_from_widget(self.single_mode, 'Dual binding')
        modes = Gtk.Box(spacing=5, homogeneous=True)
        for button in (self.single_mode, self.dual_mode):
            button.set_mode(False)
            modes.pack_start(button, True, True, 0)
        controls.attach(modes, 0, 0, 3, 1)
        self.binding_fields = Gtk.Stack(hhomogeneous=True, vhomogeneous=False)
        controls.attach(self.binding_fields, 0, 1, 3, 1)

        single = Gtk.Grid(column_spacing=6, row_spacing=6)
        self.binding_fields.add_named(single, 'single')
        self.anchors = self.index_controls(single, 0, 'Anchoring atoms', self.species)
        self.site = self.index_controls(single, 1, 'Substrate site', self.substrate)
        self.site_label = Gtk.Label(label='Choose 1–4 distinct substrate atoms.', xalign=0, wrap=True)
        single.attach(self.site_label, 0, 2, 3, 1)
        self.site.connect('changed', self.update_site_label)

        dual = Gtk.Grid(column_spacing=6, row_spacing=6)
        self.binding_fields.add_named(dual, 'dual')
        self.a1, self.b1, self.a2, self.b2 = (
            self.index_controls(dual, row, name, preview, capture_name=name.split()[0])
            for row, (name, preview) in enumerate((
                ('A1 species atom', self.species), ('B1 species atom', self.species),
                ('A2 substrate site', self.substrate), ('B2 substrate site', self.substrate)))
        )
        self.binding_fields.set_visible_child_name('single')
        self.dual_mode.connect('toggled', self.switch_binding)

        self.distance = Gtk.Entry(text='2.0', width_chars=7, max_width_chars=9)
        controls.attach(Gtk.Label(label='Distance (Å)', xalign=0), 0, 2, 1, 1)
        controls.attach(self.distance, 1, 2, 1, 1)
        self.build_button = Gtk.Button(label='Place species')
        self.build_button.connect('clicked', self.place)
        controls.attach(self.build_button, 2, 2, 1, 1)
        self.status = Gtk.Label(xalign=0, wrap=True, max_width_chars=36, yalign=0)
        controls.attach(self.status, 0, 3, 3, 1)
        self.status.set_text('Enter 0-based indices or select with Space and use the selection buttons.')
        self.save_button = Gtk.Button(label='Save POSCAR')
        self.save_button.set_sensitive(False)
        self.save_button.connect('clicked', self.save)
        self.result.content.pack_end(self.save_button, False, False, 0)
        self.build_button.set_sensitive(False)
        for field in (self.anchors, self.site, self.a1, self.b1, self.a2, self.b2, self.distance):
            field.connect('changed', self.clear_result)

    def switch_binding(self, button):
        self.binding_fields.set_visible_child_name('dual' if button.get_active() else 'single')
        self.clear_result()
        if button.get_active():
            self.status.set_text('Select and capture A1, B1, A2, then B2.')
        else:
            self.status.set_text('Choose anchor and site indices, then place the species.')

    def index_controls(self, grid, row, title, preview, *, capture_name=None):
        field = Gtk.Entry(width_chars=8, max_width_chars=12, hexpand=True)
        field.set_tooltip_text('Enter one or more 0-based indices separated by spaces or commas. Multiple atoms define their geometric center.')
        pick = Gtk.Button(label=f'Get {capture_name}' if capture_name else 'Use selection')
        pick.connect('clicked', self.capture, preview, field, capture_name)
        grid.attach(Gtk.Label(label=title, xalign=0), 0, row, 1, 1)
        grid.attach(field, 1, row, 1, 1)
        grid.attach(pick, 2, row, 1, 1)
        return field

    def add_sources(self, panel, open_label, source_label, source, convert):
        actions = Gtk.Box(spacing=5)
        for label, callback, args in ((open_label, self.open_file, (panel,)),
                                      (source_label, self.load_source, (panel, source, convert))):
            button = Gtk.Button(label=label)
            button.connect('clicked', callback, *args)
            actions.pack_start(button, False, False, 0)
        panel.content.pack_start(actions, False, False, 0)
        panel.content.reorder_child(actions, 0)

    def parent_window(self):
        parent = self.get_toplevel()
        return parent if isinstance(parent, Gtk.Window) else None

    def open_file(self, button, panel):
        dialog = CompactFileDialog(self.parent_window(), self.directory, button.get_label())
        path = dialog.run()
        if path:
            self.directory = path.parent
            try:
                if panel is self.species and path.suffix.lower() == '.xyz':
                    structure = molecule_structure(read_xyz(path))
                else:
                    with path.open(encoding='utf-8-sig') as stream:
                        structure = Structure()
                        structure.read(stream)
                self.load_structure(panel, structure)
            except (ValueError, ParseException, OSError, ArithmeticError, IndexError) as error:
                self.status.set_text(f'Could not open {path.name}. {error}')

    def load_source(self, button, panel, get_source, convert):
        source = get_source()
        if source is None:
            self.status.set_text('Select a molecule in gas phase first.' if panel is self.species
                                 else 'Build a slab in surface first.')
            return
        try:
            self.load_structure(panel, convert(source))
        except (ValueError, ParseException, ArithmeticError, IndexError) as error:
            self.status.set_text(str(error))

    def load_structure(self, panel, structure):
        if not len(structure) or sum(structure.atomspertype) != len(structure):
            raise ValueError('The file must contain atoms with valid species counts.')
        panel.set_structure(structure)
        self.structure_changed(panel, 'load')

    def capture(self, button, panel, field, name=None):
        indices = sorted(set(panel.view.selected.getAtoms()))
        if name:
            try:
                if panel is self.species:
                    self.species_atom(indices)
                    description = 'species atom'
                else:
                    description = substrate_site(indices, len(panel.structure or ()))[0].lower() + ' site'
            except ValueError as error:
                self.status.set_text(str(error))
                return
            field.set_text(', '.join(map(str, indices)))
            panel.view.set_selection([])
            self.status.set_text(f'Captured {name} ({description}).')
            return
        field.set_text(', '.join(map(str, indices)))
        if not indices:
            self.status.set_text('Hover an atom and press Space, or Shift-drag to select several.')

    def clear_result(self, *_):
        self.result.set_structure(None)
        self.save_button.set_sensitive(False)

    def structure_changed(self, panel, operation, *, failed=False):
        if failed:
            self.status.set_text(operation)
        elif panel is self.result:
            self.save_button.set_sensitive(bool(panel.structure))
        else:
            self.clear_result()
            if operation in ('load', 'delete', 'restore'):
                fields = (self.anchors, self.a1, self.b1) if panel is self.species else (self.site, self.a2, self.b2)
                for field in fields:
                    field.set_text('')
            self.build_button.set_sensitive(bool(self.species.structure) and bool(self.substrate.structure))
            self.status.set_text('Choose anchor and site indices, then place the species.')

    @staticmethod
    def indices(field):
        text = field.get_text().strip()
        try:
            return [int(token) for token in re.split(r'[\s,]+', text)] if text else []
        except ValueError as error:
            raise ValueError('Use 0-based integer indices separated by spaces or commas.') from error

    def update_site_label(self, *_):
        try:
            site, _ = substrate_site(self.indices(self.site), len(self.substrate.structure or ()))
            self.site_label.set_text(f'{site} site')
        except ValueError as error:
            self.site_label.set_text(str(error))

    def species_atom(self, indices):
        if len(indices) != 1 or not 0 <= indices[0] < len(self.species.structure or ()):
            raise ValueError('Choose exactly one species atom for each anchor.')
        return indices[0]

    def place(self, *_):
        try:
            distance = float(self.distance.get_text())
            if self.dual_mode.get_active():
                anchors = [self.species_atom(self.indices(field)) for field in (self.a1, self.b1)]
                sites = [self.indices(field) for field in (self.a2, self.b2)]
                structure, mismatch = build_dual_adsorption(
                    self.species.structure, self.substrate.structure, anchors, sites, distance)
                status = 'Dual binding placed with the molecule’s geometry preserved.'
                if mismatch > 1e-6:
                    status = f'Spacing differs. Each anchor is {mismatch:.3g} Å from its target.'
            else:
                structure = build_adsorption(self.species.structure, self.substrate.structure,
                                             self.indices(self.anchors), self.indices(self.site), distance)
                status = 'Placed along the surface normal toward +c.'
            self.result.set_structure(structure)
        except (ValueError, ArithmeticError) as error:
            self.status.set_text(str(error))
            return
        self.save_button.set_sensitive(True)
        self.status.set_text(status)

    def save(self, *_):
        dialog = CompactFileDialog(self.parent_window(), self.directory, 'Save adsorption POSCAR', 'POSCAR')
        path = dialog.run()
        if path:
            try:
                with path.open('x', encoding='utf-8') as stream:
                    self.result.structure.write(stream)
            except OSError as error:
                self.status.set_text(str(error))
                return
            self.directory = path.parent
            self.status.set_text(f'Saved {path.name}.')
