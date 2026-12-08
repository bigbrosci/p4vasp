"""Selecting an atom with repeated cells circles only the copy that was picked.

GTK only (no ASE); works under GDK_BACKEND=broadway, no window is shown.
Run from the repository root or test/: python3 test/testStructureViewSelection.py
"""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'lib'))

from p4vasp.gtk3 import Gtk  # noqa: E402,F401
from p4vasp.gtk3.structure_view import StructureView  # noqa: E402
from p4vasp.Selection import Selection  # noqa: E402


class Owner:
    def notifyAtomSelection(self, selection, origin): pass
    def editable_source(self): return None
    def edit(self, *args): pass


def cu_cell():
    a = 3.615
    return dict(symbols=['Cu']*4, positions=[[0, 0, 0], [0, a/2, a/2], [a/2, 0, a/2], [a/2, a/2, 0]],
                cell=[[a, 0, 0], [0, a, 0], [0, 0, a]], radii=[1.28]*4, colors=[[.8, .5, .2]]*4,
                constrained=set(), masses=[63.5]*4)


view = StructureView(Owner(), editable=False, selected=Selection())
view.set_data(cu_cell())
view.set_repeats((3, 3, 1))
copies = [n for n, i in enumerate(view.indices) if i == 1]
assert len(copies) >= 9, copies

# A copy away from the home cell, picked as Space/box selection does.
far = max(copies, key=lambda n: sum(v*v for v in view.offsets[n]))
view.toggle([1], {1: view.offset_key(view.offsets[far])})
assert view.circled_images({1}) == {far}, view.circled_images({1})

# Selected from elsewhere (no picked copy): one circle, on the home copy.
view.set_selection([(2, 0, 0, 0)])
assert 1 not in view.marked_images
home = view.circled_images({2})
assert len(home) == 1
assert sum(v*v for v in view.offsets[home.pop()]) == min(sum(v*v for v in view.offsets[n])
                                                         for n, i in enumerate(view.indices) if i == 2)

# Picked copy disappears when the repeats shrink: still exactly one circle.
view.set_selection([])
view.toggle([1], {1: view.offset_key(view.offsets[far])})
view.set_repeats((1, 1, 1))
assert len(view.circled_images({1})) == 1

# Deselect clears the picked copy; a new structure clears everything.
view.toggle([1])
assert view.marked_images == {} and view.circled_images(set()) == set()
view.toggle([3], {3: (9., 9., 9.)}); view.set_data(cu_cell())
assert view.marked_images == {}
print('structure view selection: OK')
