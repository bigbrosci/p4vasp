"""Modern look: appearance setting, palettes, user-color fallback and vector icons."""
import json
import cairo
from p4vasp.resource_data import validate
from p4vasp.gtk3 import Gtk, icons
import p4vasp.viewer_theme as viewer_theme
from p4vasp.gtk3.mode_view import ModeView
from p4vasp.viewer_style import BOND_COLOR
from p4vasp.piddle.piddleGTK3.core import modern_rgb

assert Gtk.init_check()[0], 'A display is required'

# Appearance is optional, and only light/dark/system are accepted.
base = dict(version=1, sphere_size=2.0)
validate('general', json.dumps(base))
for value in ('light', 'dark', 'system'):
    validate('general', json.dumps(dict(base, appearance=value)))
try:
    validate('general', json.dumps(dict(base, appearance='purple')))
except ValueError:
    pass
else:
    raise AssertionError('invalid appearance accepted')

# The modern palette is used only while a view keeps its default colors.
view = ModeView()
assert view.modern('background') and view.modern('cell_color') and view.modern('bond_color')
view.background = (.2, .3, .4); view.bond_color = (1., 0., 0.)
assert not view.modern('background') and not view.modern('bond_color') and view.modern('cell_color')
assert view.background_rgb() == (.2, .3, .4)
view.bond_color = BOND_COLOR
assert view.modern('bond_color')

# Every icon draws in both palettes without errors and paints something.
surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 24, 24)
original = viewer_theme.palette
try:
    for palette in (viewer_theme.LIGHT, viewer_theme.DARK):
        viewer_theme.palette = lambda palette=palette: palette
        for name, draw in icons.DRAW.items():
            cr = cairo.Context(surface); cr.set_operator(cairo.OPERATOR_CLEAR); cr.paint()
            cr.set_operator(cairo.OPERATOR_OVER); cr.set_line_width(1.8)
            draw(cr, icons.colors())
            surface.flush()
            assert any(surface.get_data()[3::4]), name
finally:
    viewer_theme.palette = original
for mapping in (icons.SIDEBAR, icons.TOOLBAR, icons.GRAPH):
    assert set(mapping.values()) <= set(icons.DRAW), mapping

# Graph canvas: the Grace page color becomes white, unknown colors pass through.
assert modern_rgb(1., 1., 222/255.) == (1., 1., 1.)
assert modern_rgb(.123, .456, .789) == (.123, .456, .789)
print('PASS: appearance validation, palette fallback for user colors, all icons draw, graph color map')
