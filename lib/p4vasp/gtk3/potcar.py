"""Bounded POTCAR dialogs and shared per-element library preferences."""
from pathlib import Path
from p4vasp.gtk3 import Gtk
from p4vasp.gtk3.file_dialogs import fit_dialog, entry, error_label, FolderDialog, CompactFileDialog
from p4vasp.potcar import (settings, choose_library, libraries, library_label, library_root,
                           potentials, preferred, read_potential, save_preferences,
                           poscar_species, structure_species, plan, write_potcar, check_name, DEFAULT_LIBRARY)
from p4vasp.resource_data import ResourceStore


class LibraryChoice(Gtk.Box):
    def __init__(self, parent, config):
        super().__init__(spacing=6)
        self.parent_window = parent
        self.pack_start(Gtk.Label(label='Library'), False, False, 0)
        self.combo = Gtk.ComboBoxText.new_with_entry()
        self.combo.set_hexpand(True)
        self.combo.get_child().set_width_chars(12)
        self.combo.get_child().set_max_width_chars(28)
        for path in libraries(): self.combo.append_text(str(path))
        try: selected = str(choose_library(config))
        except (OSError, ValueError): selected = config['library'] or str(library_root()/DEFAULT_LIBRARY)
        self.combo.get_child().set_text(selected)
        self.pack_start(self.combo, True, True, 0)
        browse = Gtk.Button(label='Browse…'); browse.connect('clicked', self.browse)
        self.pack_start(browse, False, False, 0)

    def path(self): return Path(self.combo.get_child().get_text()).expanduser().resolve()

    def browse(self, *_):
        selected = FolderDialog(self.parent_window, self.path()).run()
        if selected: self.combo.get_child().set_text(selected)


class ElementPotential(Gtk.Box):
    """POTCAR fields inside the existing p4vasp data element editor."""
    def __init__(self, store, parent, symbol):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.store, self.symbol = store, symbol
        self.config = settings(store); self.expected = store.read('potcar')[1]
        self.library = LibraryChoice(parent, self.config)
        self.pack_start(self.library, False, False, 0)
        self.label = error_label(); self.pack_start(self.label, False, False, 0)
        self.buttons = {}; self.selected = None; self._selecting = False
        self.variants = Gtk.FlowBox()
        self.variants.set_selection_mode(Gtk.SelectionMode.NONE)
        self.variants.set_min_children_per_line(1); self.variants.set_max_children_per_line(4)
        self.variants.set_column_spacing(4); self.variants.set_row_spacing(4)
        self.pack_start(self.variants, False, False, 0)
        self.metadata = error_label(); self.metadata.set_selectable(True)
        self.pack_start(self.metadata, False, False, 0)
        self.library.combo.get_child().connect('changed', self.refresh)
        self.refresh()

    def refresh(self, *_):
        for child in self.variants.get_children(): self.variants.remove(child)
        self.buttons = {}; self.selected = None; self.metadata.set_text('')
        try:
            folder = self.library.path()
            choices = [n for n in potentials(folder) if check_name(n) == self.symbol]
            default = preferred(self.config, folder, self.symbol)
            for name in choices:
                button = Gtk.ToggleButton(label=name)
                button.set_tooltip_text('Select '+name+'; click Save to store this default.')
                button.connect('toggled', self.select, name)
                self.buttons[name] = button; self.variants.add(button)
            if default in self.buttons: self.buttons[default].set_active(True)
            self.variants.show_all()
            recommendation = self.config['recommendation']['standard'].get(self.symbol, 'Not listed')
            self.label.set_text(library_label(folder)+'\nOfficial standard DFT recommendation: '+recommendation)
            if not choices: self.metadata.set_text('No local potential for this element. Browse to an element/POTCAR library.')
            elif default not in choices: self.metadata.set_text('Preferred potential is unavailable. Select a local variant explicitly.')
        except (OSError, ValueError) as error: self.metadata.set_text(str(error))

    def select(self, button, name):
        if self._selecting: return
        self._selecting = True
        try:
            # Keep exactly one choice after selection; no implicit disk writes.
            self.selected = name
            for variant, other in self.buttons.items(): other.set_active(variant == name)
        finally: self._selecting = False
        self.describe()

    def describe(self, *_):
        name = self.selected
        if not name: return
        try:
            record = read_potential(potentials(self.library.path())[name], name)
            self.metadata.set_text('ZVAL: %g    ENMAX: %g eV\n%s' % (record['zval'], record['enmax'], record['title']))
        except (OSError, ValueError) as error: self.metadata.set_text(str(error))

    def validate(self):
        name = self.selected
        # No library/no choice does not prevent editing unrelated element fields.
        if not name: return None
        if self.store.read('potcar')[1] != self.expected:
            raise ValueError('POTCAR settings changed. Reopen this window before saving.')
        read_potential(potentials(self.library.path())[name], name)
        return name

    def save(self):
        name = self.validate()
        if not name: return None
        library = str(self.library.path())
        current = settings(self.store)
        if current['library'] == library and current['preferences'].get(library, {}).get(self.symbol) == name:
            return None
        result = save_preferences(self.store, self.library.path(), {self.symbol: name}, expected=self.expected)
        self.expected = self.store.read('potcar')[1]
        return result


class PotcarDialog(Gtk.Dialog):
    def __init__(self, parent, structure=None, store=None):
        super().__init__(title='Generate POTCAR', transient_for=parent, modal=True,
                         destroy_with_parent=True, use_header_bar=False)
        self.store = store or ResourceStore(); self.config = settings(self.store)
        self.expected = self.store.read('potcar')[1]
        self.add_button('Close', Gtk.ResponseType.CLOSE)
        self.add_button('Generate POTCAR', Gtk.ResponseType.APPLY)
        fit_dialog(self, parent, 650, 530)
        scroll = Gtk.ScrolledWindow(); scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); box.set_border_width(12)
        self.library = LibraryChoice(self, self.config); box.pack_start(self.library, False, False, 0)
        self.info = error_label(); self.info.set_selectable(True); box.pack_start(self.info, False, False, 0)
        source = Gtk.Box(spacing=6)
        self.source = error_label(); source.pack_start(self.source, True, True, 0)
        self.open_button = Gtk.Button(label='Open POSCAR…'); self.open_button.connect('clicked', self.open_poscar)
        source.pack_start(self.open_button, False, False, 0); box.pack_start(source, False, False, 0)
        self.grid = Gtk.Grid(column_spacing=10, row_spacing=5); box.pack_start(self.grid, False, False, 0)
        self.error = error_label(); self.error.set_selectable(True)
        self.defaults_button = Gtk.Button(label='Save defaults')
        self.defaults_button.connect('clicked', self.save_defaults)
        box.pack_start(self.defaults_button, False, False, 0)
        output = Gtk.Box(spacing=6)
        output.pack_start(Gtk.Label(label='Output'), False, False, 0)
        self.output = entry(Path.cwd()/'POTCAR'); self.output.set_width_chars(12); self.output.set_hexpand(True)
        output.pack_start(self.output, True, True, 0)
        browse = Gtk.Button(label='Folder…'); browse.connect('clicked', self.output_folder)
        output.pack_start(browse, False, False, 0); box.pack_start(output, False, False, 0)
        self.replace = Gtk.CheckButton(label='Replace existing POTCAR'); box.pack_start(self.replace, False, False, 0)
        box.pack_start(self.error, False, False, 0)
        scroll.add(box); self.get_content_area().pack_start(scroll, True, True, 0)
        try: self.species = structure_species(structure)
        except ValueError: self.species = []
        self.source.set_text('Current structure: '+' '.join(self.species) if self.species else 'Open a POSCAR to choose species order.')
        self.library.combo.get_child().connect('changed', self.refresh)
        self.connect('response', self.respond)
        self.refresh(); self.show_all()

    def refresh(self, *_):
        for child in self.grid.get_children(): self.grid.remove(child)
        self.choices = []; self.values = []
        try:
            folder = self.library.path(); available = potentials(folder)
            self.info.set_text(library_label(folder)+'\nStandard DFT recommendation: '+self.config['recommendation']['valid_since'])
            for column, text in enumerate(('Element', 'Potential', 'ZVAL / ENMAX (eV)')):
                self.grid.attach(Gtk.Label(label=text, xalign=0), column, 0, 1, 1)
            for row, symbol in enumerate(self.species, 1):
                element = check_name(symbol)
                names = [n for n in available if check_name(n) == element]
                combo = Gtk.ComboBoxText()
                for name in names: combo.append_text(name)
                default = symbol if symbol != element else preferred(self.config, folder, element)
                combo.set_active(names.index(default) if default in names else -1)
                combo.set_hexpand(True)
                label = Gtk.Label(xalign=0)
                self.choices.append(combo); self.values.append(label)
                self.grid.attach(Gtk.Label(label=element, xalign=0), 0, row, 1, 1)
                self.grid.attach(combo, 1, row, 1, 1); self.grid.attach(label, 2, row, 1, 1)
                combo.connect('changed', self.preview)
            self.grid.show_all(); self.preview()
        except (OSError, ValueError) as error: self.error.set_text(str(error))

    def records(self):
        if any(not combo.get_active_text() for combo in self.choices):
            raise ValueError('A preferred potential is unavailable. Select a local variant for every element.')
        return plan(self.species, self.library.path(), self.config,
                    {i: combo.get_active_text() for i, combo in enumerate(self.choices)})

    def preview(self, *_):
        self.error.set_text('')
        self.get_widget_for_response(Gtk.ResponseType.APPLY).set_sensitive(False)
        self.defaults_button.set_sensitive(False)
        try:
            records = self.records()
            for record, label in zip(records, self.values):
                label.set_text('%g / %g' % (record['zval'], record['enmax']))
                label.set_tooltip_text(record['title'])
            self.get_widget_for_response(Gtk.ResponseType.APPLY).set_sensitive(True)
            self.defaults_button.set_sensitive(True)
        except (OSError, ValueError) as error: self.error.set_text(str(error))

    def save_defaults(self, *_):
        try:
            records = self.records(); choices = {}
            for record in records:
                if record['symbol'] in choices and choices[record['symbol']] != record['name']:
                    raise ValueError('Different variants for the same element cannot be saved as one default.')
                choices[record['symbol']] = record['name']
            save_preferences(self.store, self.library.path(), choices, expected=self.expected)
            self.expected = self.store.read('potcar')[1]; self.config = settings(self.store)
            self.error.set_text('Saved personal library and element defaults.')
        except (OSError, ValueError) as error: self.error.set_text(str(error))

    def open_poscar(self, *_):
        filename = CompactFileDialog(self, Path.cwd(), 'Open POSCAR').run()
        if filename:
            try:
                self.species = poscar_species(filename)
                self.source.set_text('POSCAR: '+str(filename)); self.refresh()
            except (OSError, ValueError) as error: self.error.set_text(str(error))

    def output_folder(self, *_):
        folder = FolderDialog(self, Path(self.output.get_text()).expanduser().parent).run()
        if folder: self.output.set_text(str(Path(folder)/'POTCAR'))

    def respond(self, dialog, response):
        if response != Gtk.ResponseType.APPLY: self.destroy(); return
        try:
            records = self.records(); output = Path(self.output.get_text()).expanduser()
            if output.resolve().is_relative_to(self.library.path()):
                raise ValueError('Output must be outside the source library.')
            write_potcar(records, output, self.replace.get_active())
            self.error.set_text('Saved '+str(output)+'\nOrder: '+' → '.join(r['name'] for r in records))
        except (OSError, ValueError) as error: self.error.set_text(str(error))


def show_potcar(parent, structure=None):
    try: return PotcarDialog(parent, structure)
    except (OSError, ValueError) as error:
        from p4vasp import msg
        msg().confirm_error('Cannot open POTCAR generator: '+str(error))


class PotcarSummary(Gtk.Dialog):
    """Read-only, copyable generation report; no source or output selectors."""
    def __init__(self, parent, result=None, error=None, unchanged=False):
        super().__init__(title='POTCAR information', transient_for=parent, modal=True,
                         destroy_with_parent=True, use_header_bar=False)
        self.result = result
        self.add_button('Close', Gtk.ResponseType.CLOSE)
        fit_dialog(self, parent, 720, 380)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); box.set_border_width(12)
        def label(text):
            widget = Gtk.Label(label=text, xalign=0)
            widget.set_selectable(True); widget.set_line_wrap(True); widget.set_max_width_chars(85)
            widget.set_width_chars(45)
            box.pack_start(widget, False, False, 0)
            return widget
        if error is not None:
            label('POTCAR was not generated.\n'+str(error))
        else:
            label(('POTCAR already matches the selected defaults: ' if unchanged else 'Saved POTCAR: ')+str(result['output']))
            label('Version / library: '+result['version'])
            scroll = Gtk.ScrolledWindow(); scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
            scroll.set_min_content_height(min(180,28*(len(result['records'])+1)))
            scroll.set_max_content_height(220); scroll.set_propagate_natural_height(True)
            self.table = Gtk.Grid(column_spacing=18, row_spacing=6)
            headers = ('Element', 'Atoms', 'Potential', 'ENMAX (eV)', 'ZVAL', 'Electrons')
            rows = [headers] + [(r['symbol'],str(r['count']),r['name'],'%g'%r['enmax'],
                                '%g'%r['zval'],'%g'%r['electrons']) for r in result['records']]
            for row, values in enumerate(rows):
                for column, text in enumerate(values):
                    cell = Gtk.Label(label=text, xalign=0); cell.set_selectable(True)
                    if row == 0: cell.get_style_context().add_class('heading')
                    self.table.attach(cell,column,row,1,1)
            scroll.add(self.table); box.pack_start(scroll, False, False, 0)
            label('POTCAR cutoff (max ENMAX): %g eV    Neutral valence electrons: %g' % (result['cutoff'], result['electrons']))
            label('ENMAX is the POTCAR cutoff; INCAR ENCUT and charge-dependent NELECT are unchanged.\nFull initial structure; display copies/hidden atoms are excluded. Save structure edits separately.')
        self.get_content_area().pack_start(box, False, False, 0)
        self.connect('response', lambda dialog, response: dialog.destroy())
        self.show_all()
        # Wrapped labels settle their height after the first allocation. Avoid
        # retaining an oversized initial dialog request on XWayland/WSLg.
        from p4vasp.gtk3 import GLib
        GLib.idle_add(self.resize, *self.get_default_size())


def generate_from_view(parent, system):
    """One-click defaults; only a different existing output needs confirmation."""
    from p4vasp.potcar import prepare_for_system
    from p4vasp import msg
    try:
        result = prepare_for_system(system, ResourceStore())
        output = result['output']; records = result['records']
        payload = b''.join(r['data'] for r in records)
        if output.is_symlink(): raise ValueError('Refusing to replace a symbolic link.')
        if output.exists():
            original = output.read_bytes()
            if original == payload:
                return PotcarSummary(parent, result, unchanged=True)
            confirm = Gtk.MessageDialog(transient_for=parent, modal=True, destroy_with_parent=True,
                                        message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
                                        text='Replace the existing POTCAR?', use_header_bar=False)
            confirm.format_secondary_text(str(output))
            confirm.add_buttons('Cancel',Gtk.ResponseType.CANCEL,'Replace',Gtk.ResponseType.ACCEPT)
            def replace(dialog, response):
                dialog.destroy()
                if response != Gtk.ResponseType.ACCEPT: return
                try:
                    if output.is_symlink() or output.read_bytes() != original:
                        raise ValueError('POTCAR changed while confirming. Click POTCAR again to review.')
                    write_potcar(records,output,overwrite=True)
                    msg().status('Saved '+str(output))
                    PotcarSummary(parent,result)
                except (OSError,ValueError) as error: PotcarSummary(parent,error=error)
            confirm.connect('response',replace); confirm.show_all()
            return confirm
        write_potcar(records,output)
        msg().status('Saved '+str(output))
        return PotcarSummary(parent,result)
    except (OSError,ValueError) as error:
        return PotcarSummary(parent,error=error)
