#!/usr/bin/env python3
"""Headless regression for the Convergence / Mechanics plots.

Boots the real p4v.py init on a synthetic 6-step relaxation and checks:
  * Convergence > Forces and > Selected forces hand their curves to the
    canvas (they used to stay empty with template axes 0..95), with the
    average first and the maximum second, as the legend says;
  * Convergence > Energy and > Forces still draw after another page
    (Electronic > Local potential) was shown first: the axes must be fitted
    before the redraw, not after;
  * the left control panel of Mechanics > VAC is not cropped by the paned.
Run with DISPLAY pointing at an Xvfb server.
"""
import os, sys, time, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'lib'), str(ROOT/'src'), str(ROOT/'test')]

src = (ROOT/'test'/'testVaspTools.py').read_text()
fixtures = {'__file__': str(ROOT/'test'/'testVaspTools.py')}
exec(src.split("class ")[0].split("def run(")[0], fixtures)
step = fixtures['step']
# forces: atoms 1 and 2 along z shrink 5,4,...; atom 3 is the "selected" one
steps = ''.join(step(0.40-0.004*i, -10.0-0.5*(1-0.5**i),
                     ['0.0 0.0 %g' % (5-i), '0.0 0.0 %g' % (5-i),
                      '0.0 %g %g' % (0.3*0.5**i, 0.4*0.5**i)]) for i in range(6))
head = src[src.index("VASPRUN = '''")+len("VASPRUN = '''"):src.index("''' % (step(")]
head = head.replace(' %s\n %s\n', ' '+steps+'\n')

folder = Path(tempfile.mkdtemp(prefix='p4v-conv-'))
(folder/'vasprun.xml').write_text(head)
os.chdir(folder)
sys.argv = ['p4v.py', str(folder/'vasprun.xml')]

from p4vasp.gtk3 import Gtk
from p4vasp import scheduler
from p4vasp.applet import getAppletFrame
assert Gtk.init_check()[0], 'no display'

ns = {'__name__': 'convergence_test', '__file__': str(ROOT/'p4v.py')}
exec(compile((ROOT/'p4v.py').read_text().split('\nschedule(init())')[0],
             str(ROOT/'p4v.py'), 'exec'), ns)
errors = []
ns['FrameMessageDriver'].error = lambda self, text: errors.append(text)
ns['schedule'](ns['init']())


def pump(t=1.5):
    end = time.monotonic()+t
    while time.monotonic() < end:
        for _ in range(40):
            next(scheduler())
            if Gtk.events_pending():
                Gtk.main_iteration()
        time.sleep(.01)


pump(6)
frame = getAppletFrame()
frame.root_window.resize(1200, 820)
pump(1)


def open_menu(*path):
    frame.getMenuItem(list(path)).activate()
    pump(2.5)
    return frame.embedded_applet


def curves(applet):
    """y values of every set the canvas will draw."""
    canvas = applet.canvas
    assert canvas is not None, 'no canvas'
    data = canvas.graphdata
    assert data, ('canvas has no data', type(applet).__name__)
    return [[[float(p[1]) for p in s] for s in g] for g in data]


def assert_fitted(applet, ylo, yhi):
    g = applet.world[0]
    assert g.world_xmax < 20, ('x axis not fitted to 6 steps', g.world_xmin, g.world_xmax)
    assert g.world_ymin <= ylo and g.world_ymax >= yhi, \
        ('y axis does not cover the data', g.world_ymin, g.world_ymax, ylo, yhi)
    assert g.world_ymax - g.world_ymin < 10*(yhi-ylo+1), \
        ('y axis far wider than the data', g.world_ymin, g.world_ymax)


# 1. Forces right after start-up
forces = open_menu('Convergence', 'Forces')
(avg, mx), = curves(forces)
assert len(avg) == len(mx) == 6, (len(avg), len(mx))
assert abs(mx[0]-5) < 1e-6 and abs(avg[0]-3.5) < 1e-3, ('first step avg/max', avg[0], mx[0])
assert all(a <= m for a, m in zip(avg, mx)), 'average set must come first'
assert_fitted(forces, min(avg), max(mx))
print('PASS Forces convergence draws avg/max with fitted axes')

# 2. Selected forces
sel = open_menu('Convergence', 'Selected forces')
(savg, smx), = curves(sel)
assert len(savg) == len(smx) == 6
assert all(a <= m for a, m in zip(savg, smx))
assert smx[0] > 0
print('PASS Selected forces convergence draws')

# 3. Another page first, then Energy and Forces must still be drawn and fitted
open_menu('Electronic', 'Local potential')
energy = open_menu('Convergence', 'Energy')
ys = [y for g in curves(energy) for s in g for y in s]
assert ys and min(ys) < -10, ys[:3]
assert_fitted(energy, min(ys), max(ys))
open_menu('Electronic', 'Local potential')
forces = open_menu('Convergence', 'Forces')
(avg, mx), = curves(forces)
assert_fitted(forces, min(avg), max(mx))
print('PASS Energy/Forces redraw with fitted axes after Local potential')

# 4. VAC control panel is not cropped by the paned
vac = open_menu('Mechanics', 'VAC')
paned = vac.xml.get_widget('hpaned1')
left = paned.get_child1()
pump(1)
# every control must end inside the panel (the old add1/add2 packing let
# GTK3 shrink it below its minimum, cutting the labels off on the left)
have = left.get_allocated_width()
for child in left.get_children():
    if not child.get_visible():
        continue
    x = child.translate_coordinates(left, 0, 0)[0]
    assert x >= 0 and x+child.get_allocated_width() <= have, \
        ('VAC control clipped', type(child).__name__, x, child.get_allocated_width(), have)
    assert child.get_allocated_width() >= child.get_preferred_width()[0], \
        ('VAC control squeezed', type(child).__name__)
assert paned.child_get_property(left, 'shrink') is False
print('PASS VAC left panel keeps its minimum width')

# 5. Analysis menu: DOS + bands, Energy and Forces convergence above Vibrations
menu = frame.getMenuItem(['Analysis']).get_submenu()
labels = [i.get_label() for i in menu.get_children()]
assert labels[:4] == ['DOS + bands', 'Energy convergence', 'Forces convergence', 'Vibrations'], labels
for label, cls in (('Energy convergence', 'EnergyConvergenceApplet'),
                   ('Forces convergence', 'ForcesConvergenceApplet'),
                   ('DOS + bands', 'ElectronicApplet')):
    frame.getMenuItem(['Analysis', label]).activate()
    pump(2.5)
    assert type(frame.embedded_applet).__name__ == cls, (label, type(frame.embedded_applet).__name__)
    if cls != 'ElectronicApplet':
        assert curves(frame.embedded_applet), label
# the original entries are still there
for path in (['Electronic', 'DOS + bands'], ['Convergence', 'Energy'], ['Convergence', 'Forces']):
    assert frame.getMenuItem(path).get_label() == path[-1], path
print('PASS Analysis menu shortcuts open DOS + bands and the convergence plots')

assert not [e for e in errors if 'Traceback' in e], errors
print('PASS: convergence plots, fit-then-redraw, VAC panel and Analysis menu')
os._exit(0)
