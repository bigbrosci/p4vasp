"""ASE-backed bulk settings, structure preview and portable replay export."""
from io import StringIO
import re
from p4vasp.gtk3 import Gtk, GLib
from p4vasp.gtk3.file_dialogs import entry
from p4vasp.gtk3.single_atom import InputFolderDialog
from p4vasp.ase_bulk import CRYSTALS, BulkTask, parameters


class BulkPage(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_border_width(8)
        self.result = None
        self.task = None
        self.alive = True
        self.directory = None
        self.preview_window = None
        grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        self.name = entry('Cu')
        self.name.set_placeholder_text('Element / formula: Cu, Si, NaCl')
        self.crystal = Gtk.ComboBoxText()
        for name in CRYSTALS: self.crystal.append_text(name)
        self.crystal.set_active(1)
        self.mode = Gtk.ComboBoxText()
        for name in ('primitive', 'orthorhombic', 'cubic'): self.mode.append_text(name)
        self.mode.set_active(0)
        for row, (title, widget) in enumerate((('Element / formula', self.name),
                ('Crystal structure', self.crystal), ('Cell type', self.mode))):
            grid.attach(Gtk.Label(label=title, xalign=0), 0, row, 1, 1)
            grid.attach(widget, 1, row, 3, 1)
        self.fields = {}
        for index, (key, label, value) in enumerate((('a','a (Å)','3.615'), ('b','b (Å)',''),
                ('c','c (Å)',''), ('alpha','alpha (°)',''), ('u','u (fraction)','0.375'))):
            widget = entry(value)
            self.fields[key] = widget
            grid.attach(Gtk.Label(label=label, xalign=0), (index%2)*2, 3+index//2, 1, 1)
            grid.attach(widget, (index%2)*2+1, 3+index//2, 1, 1)
        repeats = Gtk.Box(spacing=6)
        self.repeat = [entry('1') for _ in range(3)]
        for title, widget in zip(('n1', 'n2', 'n3'), self.repeat):
            repeats.pack_start(Gtk.Label(label=title), False, False, 0)
            repeats.pack_start(widget, True, True, 0)
        grid.attach(Gtk.Label(label='Supercell', xalign=0), 0, 6, 1, 1)
        grid.attach(repeats, 1, 6, 3, 1)
        self.settings = grid
        self.pack_start(grid, False, False, 0)
        self.mp_section = self.create_mp_section()
        self.pack_start(self.mp_section, False, False, 0)
        actions = Gtk.Box(spacing=8)
        self.build_button = Gtk.Button(label='Build bulk')
        self.cancel_button = Gtk.Button(label='Cancel')
        self.preview_button = Gtk.Button(label='Preview 3D')
        self.save_button = Gtk.Button(label='Save POSCAR')
        for button in (self.build_button, self.cancel_button, self.preview_button, self.save_button):
            actions.pack_start(button, False, False, 0)
        self.pack_start(actions, False, False, 0)
        self.summary = Gtk.Label(xalign=0)
        self.summary.set_line_wrap(True)
        self.summary.set_selectable(True)
        self.summary.set_max_width_chars(70)
        self.pack_start(self.summary, False, False, 0)
        self.status = Gtk.Label(label='Build a periodic crystal with ASE. Lattice values are user inputs, not optimized results.', xalign=0)
        self.status.set_line_wrap(True)
        self.status.set_max_width_chars(70)
        self.pack_start(self.status, False, False, 0)
        self.build_button.connect('clicked', self.build)
        self.cancel_button.connect('clicked', self.cancel)
        self.preview_button.connect('clicked', self.preview)
        self.save_button.connect('clicked', self.save)
        for widget in (self.name, self.crystal, self.mode, *self.fields.values(), *self.repeat):
            widget.connect('changed', self.changed)
        from p4vasp.gtk3.install_hint import InstallHint
        self.install_hint = InstallHint('ASE', 'install-science.sh')
        self.pack_end(self.install_hint, False, False, 0)
        self.connect('destroy', self.destroyed)
        self.update_fields()
        self.set_busy(False)

    # Materials Project ------------------------------------------------------------
    def create_mp_section(self):
        from p4vasp.mp_import import CELLS
        expander = Gtk.Expander(label='Import from Materials Project')
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_border_width(4)
        row = Gtk.Box(spacing=6)
        self.mp_query = entry('')
        self.mp_query.set_placeholder_text('mp-149, Fe2O3 or Li-Fe-O')
        self.mp_query.connect('activate', self.mp_search)
        self.mp_search_button = Gtk.Button(label='Search')
        self.mp_search_button.connect('clicked', self.mp_search)
        row.pack_start(self.mp_query, True, True, 0); row.pack_start(self.mp_search_button, False, False, 0)
        box.pack_start(row, False, False, 0)
        # ID, formula, space group, E above hull, sites, notes
        self.mp_rows = Gtk.ListStore(str, str, str, str, str, str)
        self.mp_view = Gtk.TreeView(model=self.mp_rows)
        for index, title in enumerate(('ID', 'Formula', 'Space group', 'E above hull (eV/atom)', 'Sites', 'Notes')):
            column = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=index)
            column.set_resizable(True); column.set_sort_column_id(index)
            self.mp_view.append_column(column)
        self.mp_view.get_selection().connect('changed', lambda *_: self.set_busy(self.task is not None))
        self.mp_view.connect('row-activated', lambda *_: self.mp_import())
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_min_content_height(130)
        scrolled.add(self.mp_view)
        box.pack_start(scrolled, True, True, 0)
        row = Gtk.Box(spacing=6)
        self.mp_cell = Gtk.ComboBoxText()
        for name in CELLS: self.mp_cell.append_text(name)
        self.mp_cell.set_active(0)
        self.mp_import_button = Gtk.Button(label='Import selected')
        self.mp_import_button.connect('clicked', lambda *_: self.mp_import())
        row.pack_start(Gtk.Label(label='Cell'), False, False, 0); row.pack_start(self.mp_cell, False, False, 0)
        row.pack_start(self.mp_import_button, False, False, 0)
        box.pack_start(row, False, False, 0)
        note = Gtk.Label(xalign=0, label='Imports the computed (DFT-relaxed) structure; Supercell n1–n3 above applies. '
                                         'Set the API key in Settings › p4vasp data › General.')
        note.set_line_wrap(True); note.set_max_width_chars(70)
        box.pack_start(note, False, False, 0)
        expander.add(box)
        return expander

    def mp_selected(self):
        model, rows = self.mp_view.get_selection().get_selected()
        return model[rows][0] if rows is not None else None

    def mp_task(self, request, label, done):
        from p4vasp.mp_key import load
        from p4vasp.mp_import import worker_command
        if self.task is not None: return
        key = load()[0]
        if not key:
            self.status.set_text('No Materials Project API key. Add it in Settings › p4vasp data › General.')
            return
        request = dict(request, api_key=key)
        task = BulkTask(request, lambda result, error: GLib.idle_add(done, task, result, error),
                        timeout=60, command_factory=worker_command, label=label)
        self.task = task
        self.set_busy(True)
        self.status.set_text(label+'…')
        task.start()

    def mp_search(self, *_):
        from p4vasp.mp_import import parse_query
        query = self.mp_query.get_text().strip()
        try: parse_query(query)
        except ValueError as error:
            self.status.set_text(str(error)); return
        self.mp_task(dict(action='search', query=query), 'Searching the Materials Project', self.mp_found)

    def mp_found(self, task, result, error):
        if not self.alive or self.task is not task: return False
        self.task = None
        if task.cancelled.is_set(): error = 'Materials Project search cancelled.'
        if error:
            self.status.set_text(error)
        else:
            self.mp_rows.clear()
            for row in result['rows']:
                hull = row['energy_above_hull']
                notes = ', '.join(note for note, flag in (('stable', row['is_stable']), ('theoretical', row['theoretical'])) if flag)
                self.mp_rows.append([row['material_id'], row['formula'],
                                     '%s (%s)' % (row['spacegroup'], row['spacegroup_number']) if row['spacegroup'] else '',
                                     '' if hull is None else '%.3f' % hull, '' if row['nsites'] is None else str(row['nsites']), notes])
            shown = len(result['rows'])
            self.status.set_text(('No matching entries.' if not shown else
                                  'Showing %d of %d entries, lowest energy above hull first. Select one and click Import selected.'
                                  % (shown, result['total'])))
            if shown: self.mp_view.get_selection().select_path(Gtk.TreePath.new_first())
        self.set_busy(False)
        return False

    def mp_import(self):
        material_id = self.mp_selected()
        if material_id is None or self.task is not None: return
        request = dict(action='fetch', material_id=material_id, cell=self.mp_cell.get_active_text(),
                       repeat=[w.get_text().strip() for w in self.repeat])
        self.result = None
        self.summary.set_text('')
        self.close_preview()
        self.mp_task(request, 'Importing %s from the Materials Project' % material_id, self.finished)

    def update_fields(self):
        active = CRYSTALS[self.crystal.get_active_text()]
        for key, widget in self.fields.items(): widget.set_sensitive(key in active)

    def changed(self, *_):
        self.update_fields()
        self.result = None
        self.summary.set_text('')
        self.preview_button.set_sensitive(False)
        self.save_button.set_sensitive(False)
        self.status.set_text('Settings changed. Click Build bulk to generate the new structure.')
        self.close_preview()

    def request(self):
        result = {'name': self.name.get_text().strip(), 'crystal': self.crystal.get_active_text(),
                  'mode': self.mode.get_active_text(), 'repeat': [w.get_text().strip() for w in self.repeat]}
        result.update({key: widget.get_text().strip() for key, widget in self.fields.items()})
        parameters(result)
        return result

    def set_busy(self, busy):
        self.settings.set_sensitive(not busy)
        self.mp_query.set_sensitive(not busy)
        self.mp_search_button.set_sensitive(not busy)
        self.mp_import_button.set_sensitive(not busy and self.mp_selected() is not None)
        self.build_button.set_sensitive(not busy)
        self.cancel_button.set_sensitive(busy)
        self.preview_button.set_sensitive(not busy and self.result is not None)
        self.save_button.set_sensitive(not busy and self.result is not None)

    def build(self, *_):
        if self.task is not None: return
        try: request = self.request()
        except ValueError as error:
            self.status.set_text(str(error)); return
        self.result = None
        self.summary.set_text('')
        self.close_preview()
        task = BulkTask(request, lambda result, error: GLib.idle_add(self.finished, task, result, error))
        self.task = task
        self.set_busy(True)
        self.status.set_text('Building bulk with ASE…')
        task.start()

    def finished(self, task, result, error):
        if not self.alive or self.task is not task: return False
        self.task = None
        if task.cancelled.is_set(): error = task.label+' cancelled.'
        if error:
            self.result = None
            self.status.set_text(error)
        else:
            self.result = result
            rows = '\n'.join('  '+'  '.join('%.6g'%v for v in row) for row in result['cell'])
            source = result.get('source')
            if source:
                origin = '%s (%s) · Materials Project %s · %s cell\nSpace group %s (%s) · E above hull %s eV/atom' % (
                    source['material_id'], source['formula_pretty'], source['database_version'] or '', source['cell'],
                    source['spacegroup'], source['spacegroup_number'],
                    '?' if source['energy_above_hull'] is None else '%.3f' % source['energy_above_hull'])
                self.summary.set_text('%s · %d atoms\n%s\nCell vectors (Å):\n%s\nVolume: %.6g Å³' %
                                      (result['formula'], result['atoms'], origin, rows, result['volume']))
                self.status.set_text('Imported a computed (DFT-relaxed) structure. Preview or save POSCAR to a new folder; '
                                     'check the functional and lattice before reuse.')
            else:
                self.summary.set_text('%s · %d atoms · ASE %s\nCell vectors (Å):\n%s\nVolume: %.6g Å³' %
                                      (result['formula'], result['atoms'], result['ase_version'], rows, result['volume']))
                self.status.set_text('Bulk generated. Preview or save POSCAR to a new folder. Open the saved file in p4vasp for editing.')
        self.set_busy(False)
        return False

    def cancel(self, *_):
        if self.task is not None:
            self.task.cancel()
            self.cancel_button.set_sensitive(False)
            self.status.set_text('Cancelling bulk generation…')

    def preview(self, *_):
        if self.result is None: return
        try:
            from p4vasp.Structure import Structure
            from p4vasp.gtk3.gas_phase import show_model_preview
            structure = Structure()
            structure.read(StringIO(self.result['poscar']))
            self.preview_window = show_model_preview(structure, 'Bulk preview — '+self.result['formula'],show_cell=True)
            self.preview_window.fitToStructure(include_cell=True)
            self.preview_window.redraw()
        except Exception as error: self.status.set_text(str(error))

    def parent_window(self):
        window = self.get_toplevel()
        return window if isinstance(window, Gtk.Window) else None

    def save(self, *_):
        if self.result is None: return
        from p4vasp.bulk_replay import bulk_contents
        from p4vasp.single_atom_inputs import write_contents
        result = self.result
        source = result.get('source')
        if source:
            import json
            name = re.sub('[^A-Za-z0-9_-]', '_', source['material_id']+'_'+result['formula'])
            contents = {'POSCAR': result['poscar'], 'mp_source.json': json.dumps(source, indent=2, ensure_ascii=False)+'\n'}
            summary = ('Creates a new folder with POSCAR and mp_source.json (Materials Project ID, database version, '
                       'cell choice and date; no API key).')
        else:
            name = re.sub('[^A-Za-z0-9_-]', '_', result['formula'])+'_bulk'
            contents = bulk_contents(result)
            summary = 'Creates a new folder with POSCAR, rebuild_bulk.py and rebuild_bulk.sh.'
        output = InputFolderDialog(self.parent_window(), result['formula'], self.directory,
            title='Save bulk POSCAR', folder_name=name, summary=summary,
            writer=lambda parent, name: write_contents(contents, parent, name),
            action_label='Save POSCAR').run()
        if output is not None:
            self.directory = output.parent
            self.status.set_text('Saved POSCAR and replay scripts in '+str(output))

    def close_preview(self):
        if self.preview_window is not None:
            if self.preview_window.win.getTitle().startswith('Bulk preview'):
                import cp4vasp
                self.preview_window.win.hide(); cp4vasp.VisSync()
            self.preview_window = None

    def destroyed(self, *_):
        self.alive = False
        if self.task is not None: self.task.cancel()
        self.close_preview()
