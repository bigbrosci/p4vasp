"""Settings › General: POTCAR library folder and default sphere size."""
import json
from pathlib import Path

from p4vasp.gtk3 import Gtk
from p4vasp.gtk3.file_dialogs import entry
from p4vasp.resource_data import SPHERE_SIZE_RANGE


class GeneralSettings(Gtk.Box):
    def __init__(self, store, parent_window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.set_border_width(12)
        self.store, self.parent_window = store, parent_window
        grid = Gtk.Grid(column_spacing=10, row_spacing=8)

        grid.attach(self.heading('POTCAR'), 0, 0, 3, 1)
        self.library = entry('')
        self.library.set_placeholder_text('Empty: find the library in database/ automatically')
        self.library.connect('changed', lambda *_: self.describe_library())
        browse = Gtk.Button(label='Browse…'); browse.connect('clicked', self.browse)
        auto = Gtk.Button(label='Auto'); auto.set_tooltip_text('Clear: detect the library under database/')
        auto.connect('clicked', lambda *_: self.library.set_text(''))
        grid.attach(Gtk.Label(label='Library folder', xalign=0), 0, 1, 1, 1)
        grid.attach(self.library, 1, 1, 1, 1)
        buttons = Gtk.Box(spacing=6); buttons.pack_start(browse, False, False, 0); buttons.pack_start(auto, False, False, 0)
        grid.attach(buttons, 2, 1, 1, 1)
        self.library_info = Gtk.Label(xalign=0); self.library_info.set_line_wrap(True); self.library_info.set_selectable(True)
        grid.attach(self.library_info, 1, 2, 2, 1)

        grid.attach(self.heading('Structure display'), 0, 3, 3, 1)
        low, high = SPHERE_SIZE_RANGE
        self.sphere = Gtk.SpinButton.new_with_range(low, high, .1)
        self.sphere.set_digits(1)
        grid.attach(Gtk.Label(label='Default sphere size (×)', xalign=0), 0, 4, 1, 1)
        grid.attach(self.sphere, 1, 4, 1, 1)
        note = Gtk.Label(xalign=0, label='Used when a structure view opens (preview, Show, Control). '
                                           'The Sphere slider still changes the open view.')
        note.set_line_wrap(True)
        grid.attach(note, 1, 5, 2, 1)
        self.pack_start(grid, False, False, 0)

        actions = Gtk.Box(spacing=6)
        self.save_button = Gtk.Button(label='Save'); self.save_button.connect('clicked', self.save)
        self.reload_button = Gtk.Button(label='Reload'); self.reload_button.connect('clicked', lambda *_: self.load())
        actions.pack_start(self.save_button, False, False, 0); actions.pack_start(self.reload_button, False, False, 0)
        self.pack_start(actions, False, False, 0)
        self.status = Gtk.Label(xalign=0); self.status.set_line_wrap(True); self.status.set_selectable(True)
        self.pack_start(self.status, False, False, 0)
        self.load()

    @staticmethod
    def heading(text):
        label = Gtk.Label(xalign=0); label.set_markup('<b>%s</b>' % text)
        return label

    # Values ---------------------------------------------------------------------
    def load(self):
        from p4vasp.general_settings import load
        try:
            self.potcar_text, self.potcar_original = self.store.read('potcar')
            self.library.set_text(json.loads(self.potcar_text)['library'])
            self.sphere.set_value(float(load(self.store)['sphere_size']))
            self.status.set_text('Personal settings are stored in ~/.p4vasp/resources and survive Git updates.')
        except Exception as error:
            self.status.set_text('Cannot load settings: %s' % error)
        self.describe_library()

    def library_config(self):
        config = json.loads(self.potcar_text)
        value = self.library.get_text().strip()
        config['library'] = str(Path(value).expanduser().resolve()) if value else ''
        return config

    def describe_library(self):
        from p4vasp.potcar import choose_library, library_label, potentials
        try:
            folder = choose_library(self.library_config())
            self.library_info.set_text('Using %s — %s, %d potentials.' % (
                folder, library_label(folder), len(potentials(folder))))
            return folder
        except Exception as error:
            self.library_info.set_text('Not usable: %s' % error)
            return None

    def browse(self, *_):
        from p4vasp.gtk3.file_dialogs import FolderDialog
        from p4vasp.potcar import library_root
        start = self.library.get_text().strip() or str(library_root())
        path = FolderDialog(self.parent_window(), start).run()
        if path: self.library.set_text(path)

    def save(self, *_):
        from p4vasp import general_settings
        value = self.library.get_text().strip()
        if value and self.describe_library() is None:
            self.status.set_text('Not saved: choose a folder that holds element/POTCAR folders, or click Auto.')
            return False
        try:
            config = self.library_config()
            saved = []
            if config['library'] != json.loads(self.potcar_text)['library']:
                self.store.save('potcar', json.dumps(config, ensure_ascii=False, indent=2)+'\n', self.potcar_original)
                saved.append('POTCAR library')
            size = round(self.sphere.get_value(), 1)
            if size != float(general_settings.load(self.store)['sphere_size']):
                general_settings.save(self.store, dict(sphere_size=size))
                saved.append('sphere size %.1f×' % size)
        except Exception as error:
            self.status.set_text('Not saved: %s' % error)
            return False
        self.load()
        self.status.set_text(('Saved %s. New structure views use the new sphere size.' % ' and '.join(saved))
                             if saved else 'No changes to save.')
        return True
