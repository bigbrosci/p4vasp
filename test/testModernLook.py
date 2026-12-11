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

# Accent color: optional, one of the six names; it recolors the window CSS,
# the 3D view accent/background and the line icons, in light and dark mode.
from p4vasp.general_settings import ACCENTS
from p4vasp.gtk3 import theme
assert ACCENTS == ('blue', 'pink', 'purple', 'green', 'orange', 'teal')
for name in ACCENTS:
    validate('general', json.dumps(dict(base, accent=name)))
try:
    validate('general', json.dumps(dict(base, accent='rainbow')))
except ValueError:
    pass
else:
    raise AssertionError('invalid accent accepted')
assert '@define-color p4v_accent #1a85f2;' in theme.color_definitions('light')
assert '@define-color p4v_accent #e0457b;' in theme.color_definitions('light', 'pink')
assert '@define-color p4v_sidebar #f9e4ed;' in theme.color_definitions('light', 'pink')
assert '@define-color p4v_accent #ff7aa8;' in theme.color_definitions('dark', 'pink')
assert viewer_theme.themed(False, 'blue')['accent'] == viewer_theme.LIGHT['accent']
pink = viewer_theme.themed(False, 'pink')
assert pink['accent'] == (.88, .27, .48) and pink['background_top'] == viewer_theme.LIGHT['background_top']
assert viewer_theme.themed(True, 'pink')['dark'] and not pink['dark']
assert viewer_theme.themed(False, 'pink') is pink           # cached: same dict each frame
assert viewer_theme.themed(False, 'rainbow') is viewer_theme.themed(False, 'blue')
original_palette = viewer_theme.palette
try:
    viewer_theme.palette = lambda: pink
    assert icons.colors()['accent'] == pink['accent']
finally:
    viewer_theme.palette = original_palette
from p4vasp.gtk3.general_settings import AccentPicker
picker = AccentPicker()
assert list(picker.buttons) == list(ACCENTS) and picker.get_active_id() == 'blue'
picker.set_active_id('pink'); assert picker.get_active_id() == 'pink'
picker.set_active_id('rainbow'); assert picker.get_active_id() == 'blue'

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

# macOS-style sidebar tiles: every tile draws, and hover eases the tile up then back.
for name in icons.TILE_COLORS:
    cr = cairo.Context(surface); icons.draw_tile(cr, name, 24, lift=.5, press=.5)
assert set(icons.SIDEBAR.values()) <= set(icons.TILE_COLORS)
import time
window = Gtk.Window(); button = Gtk.Button(); tile = icons.Icon('open', 36, tile=True)
button.add(tile); window.add(button); window.show_all()
def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(.005)
pump(.2)
tile.set_state_flags(Gtk.StateFlags.PRELIGHT, False); pump(.6)
assert tile.lift > .95, tile.lift
tile.unset_state_flags(Gtk.StateFlags.PRELIGHT); pump(.6)
assert tile.lift < .05, tile.lift
window.destroy()

# Renderer: every bond is drawn; spheres come from a small cache.
from p4vasp.gtk3.structure_view import StructureView
class Owner:
    def notifyAtomSelection(self, *args): pass
data = dict(symbols=['Pt', 'Pt', 'O'], positions=[[0., 0., 0.], [2.77, 0., 0.], [0., 0., 3.0]],
            cell=[[8., 0., 0.], [0., 8., 0.], [0., 0., 8.]], radii=[1.36, 1.36, .66],
            colors=[[.8, .8, .9], [.8, .8, .9], [1., 0., 0.]], constrained=set(), masses=[195., 195., 16.])
view = StructureView(Owner()); view.set_data(data)
window = Gtk.OffscreenWindow(); window.set_size_request(400, 300); window.add(view); window.show_all()
target = cairo.ImageSurface(cairo.FORMAT_ARGB32, 400, 300)
drawn = []
original_bond = view.draw_bond
view.draw_bond = lambda cr, a, b, *rest: drawn.append((a, b)) or original_bond(cr, a, b, *rest)
view.on_draw(view, cairo.Context(target))
assert len(drawn) == len(view.bonds) > 0  # every bond is drawn, also when spheres overlap it
sprites = len(view._sprites); view.on_draw(view, cairo.Context(target))
assert len(view._sprites) == sprites  # a second identical frame creates no new sphere images
# Mouse help: only on the small "?" badge beside the atom count, never on the
# whole view (a view-wide tooltip popped up at start-up on macOS).
assert view.get_tooltip_text() is None and view.get_has_tooltip()
assert 'X marks atoms' in view.help_text and view.help_rect is not None
class Tip:
    text = None
    def set_text(self, text): self.text = text
bx, by, bw, bh = view.help_rect
tip = Tip(); assert view.help_tooltip(view, bx + bw / 2, by + bh / 2, False, tip) and tip.text == view.help_text
tip = Tip(); assert not view.help_tooltip(view, 200, 150, False, tip) and tip.text is None
assert by + bh <= 300 and bx + bw <= 400
window.destroy()

# Graph canvas: the Grace page color becomes white, unknown colors pass through.
assert modern_rgb(1., 1., 222/255.) == (1., 1., 1.)
assert modern_rgb(.123, .456, .789) == (.123, .456, .789)
print('PASS: appearance validation, palette fallback, icons and tiles draw, tile hover animation, bonds drawn, sphere cache, help badge tooltip, graph color map')
