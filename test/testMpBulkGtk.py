"""Bulk › Materials Project and Settings › General key, in never-shown GTK widgets.

No network and no real key: the worker is test/mp_fake_worker.py (real mp_import, canned HTTP)
run with the science Python; HOME is a temporary folder. Works under GDK_BACKEND=broadway.
"""
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
KEY = 'TESTKEY_not_real_0123456789'
SCIENCE = os.environ.get('P4VASP_SCIENCE_PYTHON') or str(ROOT/'.venv-science/bin/python')
assert Path(SCIENCE).exists(), 'needs the science Python: bash install/install-science.sh'

from p4vasp.gtk3 import Gtk  # noqa: E402
assert Gtk.init_check()[0]
from p4vasp import mp_key  # noqa: E402
from p4vasp.resource_data import ResourceStore  # noqa: E402


def spin(until, seconds=60):
    limit = time.monotonic()+seconds
    while time.monotonic() < limit:
        while Gtk.events_pending(): Gtk.main_iteration()
        if until(): return
        time.sleep(.01)
    raise AssertionError('timed out')


with tempfile.TemporaryDirectory() as tmp, patch.object(Path, 'home', return_value=Path(tmp)/'home'), \
        patch.dict(os.environ, {name: '' for name in mp_key.ENVIRONMENT}):
    tmp = Path(tmp); (tmp/'home').mkdir()
    (tmp/'data/resources').mkdir(parents=True)
    for name in ('general.json', 'potcar.json'):
        shutil.copyfile(ROOT/'data/resources'/name, tmp/'data/resources'/name)
    store = ResourceStore(tmp, tmp/'backups', tmp/'profile')

    # Settings › General: invalid key saves nothing; valid key saved owner-only, never in resources/backups.
    from p4vasp.gtk3.general_settings import GeneralSettings
    settings = GeneralSettings(store, lambda: None)
    window = Gtk.Window(); window.add(settings)
    assert settings.mp_key.get_text() == '' and not settings.mp_key.get_visibility()
    assert 'No key' in settings.mp_info.get_text()
    settings.sphere.set_value(3.0); settings.mp_key.set_text('bad key!')
    assert settings.save() is False and 'Not saved' in settings.status.get_text()
    assert not mp_key.key_path().exists() and not (tmp/'profile/general.json').exists()
    settings.sphere.set_value(2.0); settings.mp_key.set_text(KEY)
    assert 'not saved yet' in settings.mp_info.get_text()
    assert settings.save() is True, settings.status.get_text()
    assert 'Materials Project key' in settings.status.get_text()
    assert stat.S_IMODE(mp_key.key_path().stat().st_mode) & 0o077 == 0
    assert mp_key.load() == (KEY, 'settings')
    assert '…6789 (saved)' in settings.mp_info.get_text()
    for path in tmp.rglob('*'):
        if path.is_file() and path != mp_key.key_path():
            assert KEY not in path.read_text(errors='ignore'), path
    settings.mp_show.set_active(True); assert settings.mp_key.get_visibility()

    # Bulk › Materials Project: search, import conventional cell, save without the key.
    from p4vasp.gtk3.bulk import BulkPage
    page = BulkPage()
    host = Gtk.Window(); host.add(page)
    assert not page.mp_import_button.get_sensitive()
    fake = [SCIENCE, str(ROOT/'test/mp_fake_worker.py')]
    with patch('p4vasp.mp_import.worker_command', return_value=fake):
        page.mp_query.set_text('Si; rm'); page.mp_search_button.clicked()
        assert page.task is None and 'formula' in page.status.get_text()
        page.mp_query.set_text('Si'); page.mp_search_button.clicked()
        assert page.task is not None and not page.mp_search_button.get_sensitive()
        spin(lambda: page.task is None)
        assert [row[0] for row in page.mp_rows] == ['mp-149', 'mp-165'], page.status.get_text()
        assert page.mp_rows[0][2] == 'Fd-3m (227)' and page.mp_rows[0][5] == 'stable'
        assert page.mp_selected() == 'mp-149' and page.mp_import_button.get_sensitive()
        page.mp_cell.set_active(2)  # conventional
        page.mp_import_button.clicked(); spin(lambda: page.task is None)
        assert page.result is not None, page.status.get_text()
        assert page.result['atoms'] == 8 and page.result['source']['cell'] == 'conventional'
        assert 'mp-149 (Si) · Materials Project 2026.01.01' in page.summary.get_text()
        assert page.save_button.get_sensitive() and page.preview_button.get_sensitive()
        assert KEY not in json.dumps(page.result)

        saved = {}
        class Dialog:
            def __init__(self, parent, symbol, directory=None, **options): saved.update(options)
            def run(self): return saved['writer'](tmp/'out', saved['folder_name'])
        (tmp/'out').mkdir()
        with patch('p4vasp.gtk3.bulk.InputFolderDialog', Dialog):
            page.save_button.clicked()
        folder = tmp/'out'/'mp-149_Si8'
        assert sorted(p.name for p in folder.iterdir()) == ['POSCAR', 'mp_source.json'], list(folder.iterdir())
        source = json.loads((folder/'mp_source.json').read_text())
        assert source['material_id'] == 'mp-149' and source['database_version'] == '2026.01.01'
        for path in folder.iterdir(): assert KEY not in path.read_text()
        assert 'no API key' in saved['summary']

        # Surface › Use bulk result reads poscar/formula/request.
        assert page.result['request']['name'] == 'Si' and page.result['poscar'].startswith('mp-149 Si')

        # Layout: ASE top left, MP bottom left, structure right; the import is shown embedded.
        assert page.left_pane.get_child1() is page.ase_section and page.left_pane.get_child2() is page.mp_section
        assert page.paned.get_child2() is page.structure_section
        assert page.structure_view.data is not None and len(page.structure_view.data['symbols']) == 8
        assert 'Materials Project mp-149' in page.structure_title.get_text()

        # ASE settings leave an MP import alone; the MP supercell clears it.
        page.repeat[0].set_text('2'); assert page.result is not None
        page.mp_repeat[0].set_text('2'); assert page.result is None
        assert page.structure_view.data is None and page.structure_title.get_text() == 'Structure'

        # No key: nothing starts.
        mp_key.save('')
        page.mp_search_button.clicked()
        assert page.task is None and 'No Materials Project API key' in page.status.get_text()
    print('PASS Materials Project bulk import and General API key')
