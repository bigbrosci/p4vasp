"""Models › NEB: settings on the left, an image viewer/player on the right.

Interpolates images between two end states (ASE worker) and saves 00/…/NN/POSCAR.
The viewer steps or plays through the images like an XDATCAR trajectory.
"""
from io import StringIO
import itertools
import math
import os
from pathlib import Path

from p4vasp.gtk3 import Gtk, GLib
from p4vasp.gtk3.file_dialogs import CompactFileDialog, entry
from p4vasp.gtk3.file_drop import enable_file_drop
from p4vasp.ase_neb import MAX_IMAGES, NebTask, folder_contents, neb_incar, parameters, write_folders

STATE_NAMES = ('CONTCAR', 'POSCAR')
PLAY_INTERVAL = 200  # ms per image, as for XDATCAR playback


def state_file(path):
    """A dropped/chosen calculation folder means its CONTCAR, else its POSCAR."""
    path = Path(path)
    if path.is_dir():
        for name in STATE_NAMES:
            if (path/name).is_file(): return path/name
        raise ValueError('%s has no CONTCAR or POSCAR.' % path)
    return path


def contact_text(contact):
    (i, j), (a, b) = contact['atoms'], contact['symbols']
    return '%s%d–%s%d %.2f Å (flag < %.2f)' % (a, i, b, j, contact['distance'], contact['limit'])


def parse_poscar(text):
    from p4vasp.Structure import Structure
    structure = Structure()
    structure.read(StringIO(text))
    return structure


def mic_distance(data, i, j):
    """Shortest periodic distance between two atoms of a structure_data dict."""
    p, q, cell = data['positions'][i], data['positions'][j], data['cell']
    best = math.inf
    for shift in itertools.product((-1, 0, 1), repeat=3):
        d = [q[k] - p[k] + sum(shift[m]*cell[m][k] for m in range(3)) for k in range(3)]
        best = min(best, math.sqrt(sum(v*v for v in d)))
    return best


class NebViewer(Gtk.Box):
    """Read-only image viewer with XDATCAR-style stepping and playback."""
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        from p4vasp.Selection import Selection
        from p4vasp.gtk3.structure_view import StructureView
        self.frames = []      # [(label, structure_data)]
        self.index = 0
        self.play_id = None
        self.view = StructureView(self, editable=False, selected=Selection())
        self.view.wrap_positions = False   # keep boundary-crossing atoms continuous
        self.view.show_cell = True
        self.view.set_size_request(260, 240)
        self.view.set_hexpand(True); self.view.set_vexpand(True)
        self.pack_start(self.view, True, True, 0)

        controls = Gtk.Box(spacing=4)
        self.buttons = {}
        for name, icon, tip in (('first', 'media-skip-backward', 'First image'),
                                ('back', 'media-seek-backward', 'Previous image'),
                                ('play', 'media-playback-start', 'Play the path'),
                                ('forward', 'media-seek-forward', 'Next image'),
                                ('last', 'media-skip-forward', 'Last image')):
            button = Gtk.Button.new_from_icon_name(icon+'-symbolic', Gtk.IconSize.BUTTON)
            button.set_tooltip_text(tip); button.set_name('neb_'+name)
            button.connect('clicked', self.clicked, name)
            controls.pack_start(button, False, False, 0)
            self.buttons[name] = button
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 1)
        self.scale.set_digits(0); self.scale.set_draw_value(False); self.scale.set_hexpand(True)
        self.scale_handler = self.scale.connect('value-changed', lambda s: self.show(int(round(s.get_value()))))
        controls.pack_start(self.scale, True, True, 0)
        self.loop = Gtk.CheckButton(label='Loop')
        self.loop.set_tooltip_text('Repeat the path while playing')
        controls.pack_start(self.loop, False, False, 0)
        self.pack_start(controls, False, False, 0)
        self.label = Gtk.Label(xalign=0)
        self.label.set_line_wrap(True); self.label.set_selectable(True)
        self.pack_start(self.label, False, False, 0)
        self.connect('destroy', lambda *_: self.stop())
        self.set_frames([])

    # Owner interface used by StructureView (read-only) ------------------------
    def editable_source(self): return None

    def edit(self, *args): return None

    def notifyAtomSelection(self, selection, origin): self.update_label()

    # Frames -------------------------------------------------------------------
    def set_frames(self, frames, index=0, *, keep_camera=False):
        """frames: [(label, Structure)]. Keeps the selection while atom counts match."""
        from p4vasp.gtk3.structure_view import structure_data
        self.stop()
        converted = [(label, structure_data(structure)) for label, structure in frames if structure is not None and len(structure)]
        count = len(converted[0][1]['positions']) if converted else 0
        if not count or any(atom >= count for atom in self.view.selected.getAtoms()):
            self.view.selected.setSelection([])
        self.frames = converted
        with self.scale.handler_block(self.scale_handler):
            self.scale.set_range(0, max(1, len(converted)-1))
            self.scale.clear_marks()
            for i in range(len(converted)): self.scale.add_mark(i, Gtk.PositionType.BOTTOM, None)
        for button in self.buttons.values(): button.set_sensitive(len(converted) > 1)
        self.scale.set_sensitive(len(converted) > 1)
        if not converted:
            self.view.data = None; self.view.queue_draw()
            self.label.set_text('Choose the end states to view them here.')
            return
        self.show(min(index, len(converted)-1), refit=not keep_camera)

    def show(self, index, *, refit=False):
        if not self.frames: return
        index = max(0, min(index, len(self.frames)-1))
        camera = (self.view.rotation, self.view.pan, self.view.zoom,
                  getattr(self.view, 'center', None), getattr(self.view, 'extent', None))
        self.index = index
        self.view.set_data(self.frames[index][1])
        if not refit and camera[3] is not None:
            self.view.rotation, self.view.pan, self.view.zoom, self.view.center, self.view.extent = camera
        self.view.queue_draw()
        with self.scale.handler_block(self.scale_handler): self.scale.set_value(index)
        self.update_label()

    def update_label(self):
        if not self.frames: return
        label, data = self.frames[self.index]
        text = '%s  (%d of %d)' % (label, self.index+1, len(self.frames))
        atoms = list(self.view.selected.getAtoms())
        if len(atoms) == 2:
            i, j = atoms
            text += ' · %s%d–%s%d %.3f Å' % (data['symbols'][i], i, data['symbols'][j], j, mic_distance(data, i, j))
        elif atoms:
            text += ' · selected: ' + ', '.join('%s%d' % (data['symbols'][i], i) for i in sorted(atoms)[:8])
        else:
            text += ' · Space or Shift-drag selects atoms; two give their distance in every image.'
        self.label.set_text(text)

    # Playback -----------------------------------------------------------------
    def clicked(self, _button, name):
        if name == 'play':
            if self.play_id is not None: self.stop(); return
            if self.index >= len(self.frames)-1: self.show(0)
            self.play_id = GLib.timeout_add(PLAY_INTERVAL, self.tick)
            self.buttons['play'].set_image(Gtk.Image.new_from_icon_name('media-playback-pause-symbolic', Gtk.IconSize.BUTTON))
            self.buttons['play'].set_tooltip_text('Pause')
            return
        self.stop()
        target = {'first': 0, 'back': self.index-1, 'forward': self.index+1, 'last': len(self.frames)-1}[name]
        self.show(target)

    def tick(self):
        if self.index < len(self.frames)-1:
            self.show(self.index+1); return True
        if self.loop.get_active() and len(self.frames) > 1:
            self.show(0); return True
        self.play_id = None
        self.stop()
        return False

    def stop(self):
        if self.play_id is not None:
            GLib.source_remove(self.play_id)
            self.play_id = None
        if hasattr(self, 'buttons'):
            self.buttons['play'].set_image(Gtk.Image.new_from_icon_name('media-playback-start-symbolic', Gtk.IconSize.BUTTON))
            self.buttons['play'].set_tooltip_text('Play the path')

    @property
    def playing(self): return self.play_id is not None


class NebPage(Gtk.Paned):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL)
        self.result = None
        self.sources = None
        self.task = None
        self.alive = True
        self.directory = None
        self.saved = None
        controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        controls.set_border_width(8)
        self.controls = controls
        grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        self.paths = {}
        for row, key in enumerate(('initial', 'final')):
            widget = entry('')
            widget.set_placeholder_text('POSCAR/CONTCAR or its folder — drop it here')
            browse = Gtk.Button(label='Browse…')
            browse.connect('clicked', self.browse, key)
            enable_file_drop(widget, lambda paths, key=key: self.set_state(key, paths[0]))
            widget.connect('changed', self.changed)
            self.paths[key] = widget
            grid.attach(Gtk.Label(label=key.capitalize()+' state', xalign=0), 0, row, 1, 1)
            grid.attach(widget, 1, row, 2, 1)
            grid.attach(browse, 3, row, 1, 1)
        self.images = Gtk.SpinButton.new_with_range(1, MAX_IMAGES, 1)
        self.images.set_value(4)  # default IMAGES = 4
        self.images.connect('value-changed', self.changed)
        self.method = Gtk.ComboBoxText()
        self.method.append('idpp', 'IDPP (recommended)')
        self.method.append('linear', 'Linear')
        self.method.set_active_id('idpp')
        self.method.connect('changed', self.changed)
        grid.attach(Gtk.Label(label='Images', xalign=0), 0, 2, 1, 1)
        grid.attach(self.images, 1, 2, 1, 1)
        grid.attach(Gtk.Label(label='Method', xalign=0), 0, 3, 1, 1)
        grid.attach(self.method, 1, 3, 1, 1)
        self.settings = grid
        controls.pack_start(grid, False, False, 0)

        actions = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=8, row_spacing=6,
                              max_children_per_line=4, homogeneous=False)
        self.build_button = Gtk.Button(label='Interpolate')
        self.cancel_button = Gtk.Button(label='Cancel')
        self.save_button = Gtk.Button(label='Save images…')
        self.open_button = Gtk.Button(label='Open in p4vasp')
        self.open_button.set_tooltip_text('Add every saved image to the Structures list.')
        for button in (self.build_button, self.cancel_button, self.save_button, self.open_button):
            actions.add(button)
        controls.pack_start(actions, False, False, 0)
        self.write_incar = Gtk.CheckButton(label='Write INCAR with the images')
        self.write_incar.set_active(True)
        self.write_incar.set_tooltip_text('Copies the INCAR beside the initial (else final) state and sets the NEB tags '
                                          'from the INCAR presets plus IMAGES; without one, uses the presets.')
        controls.pack_start(self.write_incar, False, False, 0)
        self.write_potcar = Gtk.CheckButton(label='Write POTCAR from the local library')
        self.write_potcar.set_active(True)
        self.write_potcar.set_tooltip_text('Same as the POTCAR button in Show: species of the initial state, '
                                           'potentials from your saved defaults in the local database.')
        controls.pack_start(self.write_potcar, False, False, 0)

        self.summary = Gtk.Label(xalign=0)
        self.summary.set_line_wrap(True); self.summary.set_selectable(True); self.summary.set_max_width_chars(60)
        controls.pack_start(self.summary, False, False, 0)
        self.status = Gtk.Label(xalign=0, label=(
            'Choose relaxed initial and final states with the same atoms in the same order and the same cell. '
            'Images are written as 00/…/NN/POSCAR in a new folder; set IMAGES in INCAR to the image count.'))
        self.status.set_line_wrap(True); self.status.set_max_width_chars(60)
        controls.pack_start(self.status, False, False, 0)
        from p4vasp.gtk3.install_hint import InstallHint
        self.install_hint = InstallHint('ASE', 'install-science.sh')
        controls.pack_end(self.install_hint, False, False, 0)

        left = Gtk.ScrolledWindow()
        left.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        left.set_size_request(320, -1)
        left.add(controls)
        self.viewer = NebViewer()
        self.viewer.set_border_width(6)
        self.pack1(left, resize=False, shrink=False)
        self.pack2(self.viewer, resize=True, shrink=False)
        self.set_position(420)

        self.build_button.connect('clicked', self.build)
        self.cancel_button.connect('clicked', self.cancel)
        self.save_button.connect('clicked', self.save)
        self.open_button.connect('clicked', self.open_saved)
        self.connect('destroy', self.destroyed)
        self.set_busy(False)

    # Inputs -----------------------------------------------------------------
    def set_state(self, key, path):
        try: path = state_file(path)
        except ValueError as error:
            self.status.set_text(str(error)); return
        self.paths[key].set_text(str(path))
        self.directory = path.parent

    def browse(self, _button, key):
        other = self.paths['final' if key == 'initial' else 'initial'].get_text().strip()
        start = Path(other).parent if other else self.directory
        path = CompactFileDialog(self.parent_window(), start, 'Choose %s state' % key).run()
        if path: self.set_state(key, path)

    def changed(self, *_):
        self.result = None
        self.sources = None
        self.saved = None
        self.summary.set_text('')
        self.set_busy(self.task is not None)
        self.show_end_states()

    def show_end_states(self):
        """Before interpolation, view whichever end states can be read."""
        frames = []
        for key in ('initial', 'final'):
            name = self.paths[key].get_text().strip()
            if not name: continue
            try:
                path = state_file(name)
                with open(path, encoding='utf-8-sig') as stream: frames.append(('%s · %s' % (key.capitalize(), path.name), parse_poscar(stream.read())))
            except Exception:
                continue
        if len(frames) == 2 and len(frames[0][1]) != len(frames[1][1]): frames = frames[:1]
        self.viewer.set_frames(frames)

    def request(self):
        texts = {}
        for key, widget in self.paths.items():
            name = widget.get_text().strip()
            if not name: raise ValueError('Choose the %s state (POSCAR or CONTCAR).' % key)
            path = state_file(name)
            try:
                with open(path, encoding='utf-8-sig') as stream: texts[key] = stream.read()
            except OSError as error:
                raise ValueError('Cannot read %s: %s' % (path, error.strerror or error)) from None
        request = dict(texts, images=self.images.get_value_as_int(), method=self.method.get_active_id())
        parameters(request)
        return request

    # Worker -------------------------------------------------------------------
    def set_busy(self, busy):
        done = not busy and self.result is not None
        self.settings.set_sensitive(not busy)
        self.build_button.set_sensitive(not busy)
        self.cancel_button.set_sensitive(busy)
        self.save_button.set_sensitive(done)
        self.open_button.set_sensitive(not busy and self.saved is not None)

    def build(self, *_):
        if self.task is not None: return
        try: request = self.request()
        except ValueError as error:
            self.status.set_text(str(error)); return
        self.changed()
        task = NebTask(request, lambda result, error: GLib.idle_add(self.finished, task, request, result, error))
        self.task = task
        self.set_busy(True)
        self.status.set_text('Interpolating %d images with ASE (%s)…' % (request['images'], request['method']))
        task.start()

    def finished(self, task, request, result, error):
        if not self.alive or self.task is not task: return False
        self.task = None
        if task.cancelled.is_set(): error = 'NEB interpolation cancelled.'
        if error:
            self.result = None
            self.status.set_text(error)
        else:
            self.result, self.sources = result, (request['initial'], request['final'])
            self.summary.set_text(self.describe(result))
            try:
                self.show_images()
                self.status.set_text('Images ready. Step or play them on the right, then save them to a new folder.')
            except Exception as error:
                self.status.set_text('Images ready, but the viewer could not show them: %s' % error)
        self.set_busy(False)
        return False

    def show_images(self):
        folders, contents = self.result['folders'], self.contents()
        last = len(folders)-1
        frames = [('Image %s%s' % (folder, ' · initial' if i == 0 else ' · final' if i == last else ''),
                   parse_poscar(contents[folder+'/POSCAR'])) for i, folder in enumerate(folders)]
        self.viewer.set_frames(frames, keep_camera=bool(self.viewer.frames))

    def describe(self, result):
        lines = ['%s · %d atoms · %d images (%s) · ASE %s' % (
                     result['formula'], result['atoms'], len(result['images']), result['method'], result['ase_version']),
                 'Atoms moving > 0.05 Å: %d · largest end-state displacement %.3f Å (minimum image)' % (
                     result['moving_atoms'], result['max_displacement']),
                 'INCAR: IMAGES = %d' % len(result['images'])]
        idpp = result.get('idpp')
        if idpp:
            if idpp['converged']:
                lines.append('IDPP converged in %d steps (max force %.3f < %.2f eV/Å on the IDPP surface).' % (
                    idpp['steps'], idpp['residual'], idpp['fmax']))
            else:
                lines.append('Warning: IDPP stopped after %d steps without converging (max force %.3f > %.2f eV/Å); '
                             'check the images or use more images.' % (idpp['steps'], idpp['residual'], idpp['fmax']))
        if result['moved_fixed']:
            lines.append('Warning: fixed (F) coordinates differ between end states for atoms %s.' %
                         ', '.join(map(str, result['moved_fixed'][:12])))
        flagged = [(folder, contacts) for folder, contacts in zip(result['folders'], result['contacts']) if contacts]
        if flagged:
            lines.append('Short contacts (check before running):')
            for folder, contacts in flagged[:8]:
                lines.append('  %s: %s%s' % (folder, contact_text(contacts[0]),
                                             ' (+%d more)' % (len(contacts)-1) if len(contacts) > 1 else ''))
        else:
            lines.append('No short contacts in the end states or images.')
        return '\n'.join(lines)

    def cancel(self, *_):
        if self.task is not None:
            self.task.cancel()
            self.cancel_button.set_sensitive(False)
            self.status.set_text('Cancelling NEB interpolation…')

    # Output -------------------------------------------------------------------
    def base_incar(self):
        """(text, path) of the INCAR beside the initial, else final, state; (None, None) if none."""
        for key in ('initial', 'final'):
            try: path = state_file(self.paths[key].get_text().strip()).parent/'INCAR'
            except ValueError: continue
            if path.is_file():
                with open(path, encoding='utf-8-sig') as stream: return stream.read(), path
        return None, None

    def incar(self):
        """(INCAR text, description) for the current result."""
        text, path = self.base_incar()
        return neb_incar(len(self.result['images']), text, str(path) if path else None, self.result['formula'])

    def potcar(self):
        """POTCAR plan for the initial state's species (raises ValueError with the reason)."""
        from p4vasp.potcar import prepare_for_poscar_text
        from p4vasp.resource_data import ResourceStore
        return prepare_for_poscar_text(self.sources[0], ResourceStore())

    def contents(self, incar=None, potcar=None):
        return folder_contents(self.result, *self.sources, incar=incar, potcar=potcar)

    def default_parent(self):
        """Beside the end states: their common parent folder."""
        folders = [str(state_file(w.get_text().strip()).parent) for w in self.paths.values()]
        try: return Path(os.path.commonpath(folders))
        except ValueError: return Path(folders[0])

    def save(self, *_):
        if self.result is None: return
        from p4vasp.gtk3.single_atom import InputFolderDialog
        try: parent = self.default_parent()
        except ValueError: parent = self.directory
        incar, incar_source = (self.incar() if self.write_incar.get_active() else (None, None))
        potcar = None
        if self.write_potcar.get_active():
            try: potcar = self.potcar()
            except (OSError, ValueError) as error:
                self.status.set_text('POTCAR: %s Fix the library or defaults in Settings › General (library) or Settings › Elements (defaults), '
                                     'or untick Write POTCAR to save without it.' % error)
                return
        contents = self.contents(incar, potcar['payload'] if potcar else None)

        def writer(folder, name):
            if potcar and Path(folder).expanduser().resolve().is_relative_to(potcar['library']):
                raise ValueError('Choose a folder outside the POTCAR library.')
            return write_folders(contents, folder, name)
        output = InputFolderDialog(self.parent_window(), 'NEB', parent,
            title='Save NEB images', folder_name='neb',
            summary='Creates a new folder with %s/POSCAR … %s/POSCAR%s. End states are copied unchanged.' % (
                    self.result['folders'][0], self.result['folders'][-1],
                    (' and INCAR (from %s)' % incar_source if incar else '') +
                    (', POTCAR (%s)' % ', '.join(r['name'] for r in potcar['records']) if potcar else '')),
            writer=writer, action_label='Save images').run()
        if output is not None:
            self.saved = Path(output)
            self.directory = self.saved.parent
            self.status.set_text(self.saved_message(output, incar_source if incar else None, potcar))
            self.set_busy(False)

    def saved_message(self, output, incar_source, potcar):
        images = len(self.result['images'])
        parts = ['Saved %d folders in %s.' % (len(self.result['folders']), output)]
        if incar_source: parts.append('INCAR from %s (IMAGES = %d).' % (incar_source, images))
        else: parts.append('Set IMAGES = %d in INCAR.' % images)
        if potcar:
            parts.append('POTCAR: %s · %s · max ENMAX %.1f eV · %g valence electrons.' % (
                potcar['version'], ', '.join(r['name'] for r in potcar['records']),
                potcar['cutoff'], potcar['electrons']))
        missing = [name for name, present in (('INCAR', incar_source), ('KPOINTS', False), ('POTCAR', potcar)) if not present]
        parts.append('Add %s before running.' % ' and '.join(missing))
        return ' '.join(parts)

    def open_saved(self, *_):
        if self.saved is None: return
        from p4vasp.applet import getAppletFrame
        frame = getAppletFrame()
        if frame is None or not hasattr(frame, 'openDroppedPaths'):
            self.status.set_text('Open %s with File › Open.' % self.saved); return
        opened = frame.openDroppedPaths([str(self.saved)])
        self.status.set_text('Opened %d images in the Structures list.' % len(opened))

    def parent_window(self):
        window = self.get_toplevel()
        return window if isinstance(window, Gtk.Window) else None

    def destroyed(self, *_):
        self.alive = False
        self.viewer.stop()
        if self.task is not None: self.task.cancel()
