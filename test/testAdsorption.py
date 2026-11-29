"""Placement geometry and structure preservation without a GTK display."""
from io import StringIO
import unittest

from p4vasp.adsorption import build_adsorption
from p4vasp.Structure import Structure, physical_geometry


def read(text):
    result = Structure()
    result.read(StringIO(text))
    return result


ADSORBATE = '''CO
2
8 0 0
0 8 0
0 0 8
C O
1 1
Direct
0.1 0.1 0.1
0.1 0.1 0.2
'''

SUBSTRATE = '''Tilted Cu slab
2 3 1
3 0 0
0 3 1
0 0 12
Cu
2
Selective dynamics
Cartesian
0 0 0 F F F
1 0 0 T F T
'''


class TestAdsorption(unittest.TestCase):
    def test_bridge_placement_scaled_tilted_cell_and_roundtrip(self):
        species, slab = read(ADSORBATE), read(SUBSTRATE)
        originals = species.toString(), slab.toString()
        result = build_adsorption(species, slab, [0], [0, 1], 2)
        saved = read(result.toString())
        slab_points, cell = physical_geometry(slab)
        self.assertEqual([list(point) for point in saved][:2], slab_points)
        self.assertEqual([list(vector) for vector in saved.basis], cell)
        self.assertEqual(saved.atomspertype, [2, 1, 1])
        self.assertEqual([list(flags) for flags in saved.selective],
                         [[False] * 3, [True, False, True], [True] * 3, [True] * 3])
        for actual, expected in zip(saved[2], [1., -2 / 82**.5, 18 / 82**.5]):
            self.assertAlmostEqual(actual, expected)
        self.assertAlmostEqual(saved[3][2] - saved[2][2], 1.6)
        self.assertEqual((species.toString(), slab.toString()), originals)

    def test_centroid_and_input_validation(self):
        species, slab = read(ADSORBATE), read(SUBSTRATE)
        result = build_adsorption(species, slab, [0, 1, 1], [0], 2)
        self.assertAlmostEqual((result[2][2] + result[3][2]) / 2, 18 / 82**.5)
        for anchors, site, distance in (([], [0], 2), ([2], [0], 2), ([0], [-1], 2),
                                        ([0], [0], 0), ([0], [0], float('nan'))):
            with self.subTest(anchors=anchors, site=site, distance=distance), self.assertRaises(ValueError):
                build_adsorption(species, slab, anchors, site, distance)


if __name__ == '__main__':
    unittest.main()
