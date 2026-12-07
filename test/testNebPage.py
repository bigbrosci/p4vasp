"""Models › NEB page in a never-shown window: inputs, worker run, viewer/playback, save contents.

Uses the GUI interpreter; interpolation runs in the science worker (.venv-science).
"""
import os
from pathlib import Path
import sys
import tempfile
import time

from p4vasp.gtk3 import GLib, Gtk
from p4vasp.gtk3.neb import NebPage, state_file
from p4vasp.model_worker import scientific_python
from p4vasp.ase_neb import write_folders

sys.path.insert(0, str(Path(__file__).resolve().parent))
from testAseNeb import FINAL, INITIAL  # noqa: E402


def pump(condition, seconds=120):
    deadline = time.monotonic() + seconds
    while not condition() and time.monotonic() < deadline:
        while Gtk.events_pending(): Gtk.main_iteration_do(False)
        time.sleep(0.01)
    assert condition(), 'timed out'


if scientific_python('ase') is None:
    print('NEB page: SKIPPED (no science environment)'); sys.exit(0)
assert Gtk.init_check()[0]
window = Gtk.Window()  # never shown: no pop-up on the desktop
page = NebPage(); window.add(page)
assert not page.save_button.get_sensitive() and not page.open_button.get_sensitive()
assert page.method.get_active_id() == 'idpp' and page.images.get_value_as_int() == 4

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root/'IS').mkdir(); (root/'FS').mkdir()
    (root/'IS/POSCAR').write_text('ignored when CONTCAR exists')
    (root/'IS/CONTCAR').write_text(INITIAL)
    (root/'FS/POSCAR').write_text(FINAL)
    assert state_file(root/'IS') == root/'IS/CONTCAR' and state_file(root/'FS') == root/'FS/POSCAR'

    # Empty and mismatched inputs report a message and start nothing.
    page.build_button.clicked()
    assert 'initial' in page.status.get_text() and page.task is None
    viewer = page.viewer
    assert viewer.frames == [] and not viewer.buttons['play'].get_sensitive()
    page.set_state('initial', root/'IS')
    assert [label for label, _ in viewer.frames] == ['Initial · CONTCAR']
    page.set_state('final', root/'FS')
    assert page.paths['initial'].get_text() == str(root/'IS/CONTCAR')
    assert [label for label, _ in viewer.frames] == ['Initial · CONTCAR', 'Final · POSCAR']
    assert viewer.buttons['play'].get_sensitive()
    page.images.set_value(3)
    page.build_button.clicked()
    assert page.task is not None and page.cancel_button.get_sensitive() and not page.build_button.get_sensitive()
    pump(lambda: page.task is None)
    assert page.result is not None, page.status.get_text()
    summary = page.summary.get_text()
    assert 'IMAGES = 3' in summary and 'idpp' in summary and 'No short contacts' in summary, summary
    assert 'IDPP converged in' in summary and 'eV/Å' in summary, summary
    assert page.save_button.get_sensitive()
    # Viewer: all images, stepping, camera kept, selection distance followed.
    labels = [label for label, _ in viewer.frames]
    assert labels == ['Image 00 · initial', 'Image 01', 'Image 02', 'Image 03', 'Image 04 · final'], labels
    assert viewer.index == 0 and viewer.view.wrap_positions is False
    viewer.view.zoom = 1.7; viewer.view.pan = (1., 2., 0.)
    viewer.buttons['forward'].clicked(); assert viewer.index == 1
    assert viewer.view.zoom == 1.7 and viewer.view.pan == (1., 2., 0.)
    viewer.buttons['last'].clicked(); assert viewer.index == 4
    viewer.buttons['back'].clicked(); assert viewer.index == 3
    viewer.buttons['first'].clicked(); assert viewer.index == 0
    viewer.scale.set_value(2); assert viewer.index == 2
    # Middle image: atom 3 crossed the x boundary and stays continuous (x = 6 Å, not 0).
    assert abs(viewer.frames[2][1]['positions'][3][0] - 6.) < 1e-6, viewer.frames[2][1]['positions'][3]
    viewer.view.selected.setSelection([2, 3]); viewer.update_label()
    distances = []
    for index in range(5):
        viewer.show(index); text = viewer.label.get_text()
        assert 'O2–H3' in text, text
        distances.append(float(text.rsplit(' ', 2)[-2]))
    assert distances[0] != distances[-1] and min(distances) > 0, distances
    # Play to the end and stop; Loop wraps around.
    viewer.buttons['first'].clicked(); viewer.buttons['play'].clicked()
    assert viewer.playing
    pump(lambda: not viewer.playing, 10)
    assert viewer.index == 4
    viewer.loop.set_active(True); viewer.buttons['play'].clicked()  # restarts from 00
    pump(lambda: viewer.index == 4, 10); pump(lambda: viewer.index == 0, 10)
    assert viewer.playing
    viewer.buttons['play'].clicked(); assert not viewer.playing  # pause
    assert not page.open_button.get_sensitive()
    assert page.default_parent() == root
    contents = page.contents()
    assert list(contents) == ['00/POSCAR', '01/POSCAR', '02/POSCAR', '03/POSCAR', '04/POSCAR']
    assert contents['00/POSCAR'] == INITIAL and contents['04/POSCAR'] == FINAL
    target = write_folders(contents, root, 'neb')
    assert sorted(p.name for p in target.iterdir()) == ['00', '01', '02', '03', '04']
    # INCAR: preset-based without an end-state INCAR, else copied from beside the initial state.
    assert page.write_incar.get_active()
    incar, source = page.incar()
    assert 'presets' in source and 'IMAGES = 3' in incar and 'SPRING' in incar, incar
    (root/'IS/INCAR').write_text('SYSTEM = test\nENCUT = 520\nIBRION = 2\nISPIN = 2\n')
    incar, source = page.incar()
    assert str(root/'IS/INCAR') in source, source
    assert incar.startswith('SYSTEM = test\nENCUT = 520\nISPIN = 2\n') and 'IBRION = 2' not in incar, incar
    assert 'IMAGES = 3' in incar and incar.count('IBRION') == 1, incar
    with_incar = page.contents(incar)
    assert list(with_incar)[0] == 'INCAR' and list(with_incar)[1:] == list(contents)
    target = write_folders(with_incar, root, 'neb2')
    assert (target/'INCAR').read_text() == incar
    # POTCAR from a synthetic local library (never the user's real potentials).
    import shutil
    from unittest.mock import patch
    from p4vasp.resource_data import ResourceStore
    from testPotcar import fake
    ROOT = Path(__file__).resolve().parents[1]
    (root/'store/data/resources').mkdir(parents=True)
    shutil.copyfile(ROOT/'data/resources/potcar.json', root/'store/data/resources/potcar.json')
    store = ResourceStore(root/'store', root/'store/backups', root/'store/profile')
    for name in ('Cu', 'Cu_pv', 'O', 'H'): fake(root/'potcars/PBE.64', name)
    assert page.write_potcar.get_active()
    with patch('p4vasp.potcar.library_root', return_value=root/'potcars'), \
         patch('p4vasp.resource_data.ResourceStore', return_value=store):
        potcar = page.potcar()
    assert [r['symbol'] for r in potcar['records']] == ['Cu', 'O', 'H']
    assert [r['count'] for r in potcar['records']] == [2, 1, 1]
    target = write_folders(page.contents(incar, potcar['payload']), root, 'neb3')
    assert (target/'POTCAR').read_bytes() == b''.join((root/'potcars/PBE.64'/r['name']/'POTCAR').read_bytes()
                                                      for r in potcar['records'])
    message = page.saved_message(target, source, potcar)
    assert 'PBE.64' in message and 'valence electrons' in message and 'Add KPOINTS before running.' in message, message
    message = page.saved_message(target, None, None)
    assert 'Set IMAGES = 3' in message and 'Add INCAR and KPOINTS and POTCAR' in message, message
    # A missing library stops the save before any dialog, with the reason.
    (root/'nolib').mkdir()
    with patch('p4vasp.potcar.library_root', return_value=root/'nolib'), \
         patch('p4vasp.resource_data.ResourceStore', return_value=store):
        page.save()
    assert page.status.get_text().startswith('POTCAR:') and 'untick' in page.status.get_text(), page.status.get_text()
    assert not (root/'neb4').exists()

    # Changing a setting clears the result so stale images cannot be saved.
    page.images.set_value(4)
    assert page.result is None and not page.save_button.get_sensitive()
    assert len(viewer.frames) == 2 and viewer.view.selected.getAtoms() == [2, 3]

    # A mismatched final state is refused by the worker with a readable message.
    (root/'bad').mkdir(); (root/'bad/POSCAR').write_text(FINAL.replace('Cu O H', 'Cu H O'))
    page.set_state('final', root/'bad')
    page.build_button.clicked(); pump(lambda: page.task is None)
    assert page.result is None and 'atom order' in page.status.get_text(), page.status.get_text()

    # Cancel stops a running job.
    page.set_state('final', root/'FS')
    page.build_button.clicked(); page.cancel_button.clicked()
    pump(lambda: page.task is None)
    assert page.result is None and 'cancel' in page.status.get_text().lower(), page.status.get_text()
window.destroy()
print('NEB page: OK', flush=True)
os._exit(0)
