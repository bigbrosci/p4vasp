"""Real GTK tabs: defer hidden work, preserve edits, refresh local XYZ library."""
import importlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from p4vasp.gtk3 import Gtk

module = importlib.import_module('p4vasp.applet.ModelsApplet')
gas_module = importlib.import_module('p4vasp.gtk3.gas_phase')


@unittest.skipUnless(Gtk.init_check()[0], 'Requires a display')
class ModelsLazyTest(unittest.TestCase):
    def test_deferred_pages_keep_state_and_refresh_library(self):
        errors = []
        import sys
        original = sys.excepthook
        sys.excepthook = lambda *args: errors.append(args)
        try:
            with tempfile.TemporaryDirectory() as temporary:
                folder = Path(temporary)
                library = folder / 'xyz'
                library.mkdir()
                (library / 'H.xyz').write_text('1\nHydrogen\nH 0 0 0\n')
                with patch('p4vasp.gtk3.gas_phase.library_path', return_value=library), \
                     patch.object(gas_module, 'scan_library', wraps=gas_module.scan_library) as scans, \
                     patch.object(module, 'GasPhasePage', wraps=module.GasPhasePage) as gas_factory, \
                     patch.object(module, 'BulkPage', wraps=module.BulkPage) as bulk_factory, \
                     patch.object(module, 'SurfacePage', wraps=module.SurfacePage) as surface_factory:
                    applet = module.ModelsApplet()
                    window = Gtk.OffscreenWindow()
                    try:
                        window.add(applet.createPanel())
                        applet.initUI()
                        window.show_all()
                        self.assertEqual([gas_factory.call_count, bulk_factory.call_count], [0, 0])
                        self.assertEqual(applet.notebook.get_n_pages(),6)
                        self.assertFalse(hasattr(applet,'neb_page'))
                        self.assertFalse(hasattr(applet,'element_table'))
                        self.assertEqual(scans.call_count, 0)
                        self.assertEqual(surface_factory.call_count, 0)
                        tabs = applet.notebook
                        tabs.set_current_page(1)
                        gas = applet.gas_phase_page
                        self.assertEqual(len(gas.model), 1)
                        self.assertEqual(scans.call_count, 1)
                        gas.tree.get_selection().select_iter(gas.model.get_iter_first())
                        self.assertIsNotNone(gas.molecule)
                        gas.charge.set_text('-1')
                        tabs.set_current_page(2)
                        bulk = applet.bulk_page
                        bulk.name.set_text('Si')
                        tabs.set_current_page(3)
                        self.assertIsNone(applet.surface_page.result)
                        surface=applet.surface_page
                        surface.layers.set_text('5')
                        self.assertFalse(applet.surface_page.save_button.get_sensitive())
                        (library / 'He.xyz').write_text('1\nHelium\nHe 0 0 0\n')
                        tabs.set_current_page(1)
                        self.assertIs(applet._page_contents[1], gas)
                        self.assertEqual(len(gas.model), 2)
                        self.assertEqual(scans.call_count, 2)
                        self.assertEqual(gas.charge.get_text(), '-1')
                        tabs.set_current_page(2)
                        self.assertIs(applet.bulk_page, bulk)
                        self.assertEqual(bulk.name.get_text(), 'Si')
                        self.assertTrue(bulk.get_parent().get_visible())
                        while Gtk.events_pending():
                            Gtk.main_iteration_do(False)
                        self.assertTrue(bulk.get_mapped())
                        window.get_pixbuf().savev('/tmp/p4vasp-models-lazy-bulk.png', 'png', [], [])
                        self.assertEqual([gas_factory.call_count, bulk_factory.call_count], [1, 1])
                        tabs.set_current_page(3)
                        self.assertIs(applet.surface_page,surface)
                        self.assertEqual(surface.layers.get_text(),'5')
                        self.assertEqual(surface_factory.call_count,1)
                        tabs.set_current_page(5)
                        self.assertEqual(tabs.get_tab_label_text(tabs.get_nth_page(5)), 'NEB')
                        neb = applet.neb_page
                        while Gtk.events_pending():
                            Gtk.main_iteration_do(False)
                        self.assertTrue(neb.get_mapped() and neb.build_button.get_mapped())
                        self.assertFalse(neb.save_button.get_sensitive())
                        shot = os.environ.get('P4VASP_NEB_SHOT')
                        if shot: window.get_pixbuf().savev(shot, 'png', [], [])
                        tabs.set_current_page(5)
                        self.assertIs(applet.neb_page, neb)
                        while Gtk.events_pending():
                            Gtk.main_iteration_do(False)
                        self.assertFalse(errors, errors)
                    finally:
                        window.destroy()
        finally:
            sys.excepthook = original


if __name__ == '__main__':
    unittest.main()
