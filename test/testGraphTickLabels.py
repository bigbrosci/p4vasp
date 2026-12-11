"""Axis text formatting: roundoff, fine zoom and large/small scales."""
import unittest
from p4vasp.GraphPM import createGraph


class TickLabelsTest(unittest.TestCase):
    def test_roundoff_on_both_axes(self):
        graph=createGraph('dos')[0]
        for axis in (graph.xaxis,graph.yaxis):
            axis.major=.2
            self.assertEqual(axis.formatTick(3*.2),'0.6')
            self.assertEqual(axis.formatTick(7*.2),'1.4')
            self.assertEqual(axis.formatTick(-3*.2),'-0.6')
            self.assertEqual(axis.formatTick(-0.),'0.0')
            axis.major=.25
            self.assertEqual(axis.formatTick(.25),'0.25')
            self.assertEqual(axis.formatTick(.5),'0.50')

    def test_same_decimals_on_an_axis(self):
        axis=createGraph('dos')[0].yaxis
        axis.major=.02
        labels=[axis.formatTick(-10.5+i*.02) for i in range(26)]
        self.assertIn('-10.10',labels)
        self.assertIn('-10.50',labels)
        self.assertEqual({len(l.split('.')[1]) for l in labels},{2},labels)
        axis.major=5
        self.assertEqual([axis.formatTick(v) for v in (-5,0,5,10)],['-5','0','5','10'])
        axis.major=.5
        self.assertEqual([axis.formatTick(v) for v in (1,1.5,2)],['1.0','1.5','2.0'])

    def test_zoom_does_not_merge_neighboring_ticks(self):
        axis=createGraph('dos')[0].yaxis
        for start,step in [(1.,1e-8),(1e9,.2),(0.,2e-12)]:
            axis.major=step
            values=[start+i*step for i in range(5)]
            labels=[axis.formatTick(value) for value in values]
            self.assertEqual(len(set(labels)),len(values),labels)
            for value,label in zip(values,labels):
                self.assertLess(abs(float(label)-value),step*.01)

    def test_step_axis_has_whole_numbers(self):
        graph=createGraph('econvergence')[0]
        axis=graph.xaxis
        self.assertTrue(axis.isIntegerAxis(),axis.label)
        graph.world_xmin,graph.world_xmax=1.,6.
        axis.major=axis.minor=1
        axis.autotick()
        self.assertGreaterEqual(axis.major,1)
        self.assertEqual(axis.major,int(axis.major))
        self.assertEqual(axis.minor,0)
        self.assertEqual([axis.formatTick(v) for v in (1.,2.,3.)],['1','2','3'])
        graph.world_xmin,graph.world_xmax=1.,400.
        axis.autotick()
        self.assertEqual(axis.major,int(axis.major))
        self.assertGreater(axis.major,1)
        # an energy axis keeps fractional ticks
        self.assertFalse(graph.yaxis.isIntegerAxis())

    def test_y_interval_rounds_up(self):
        graph=createGraph('econvergence')[0]
        graph.world_ymin,graph.world_ymax=-10.5,-10.02
        graph.yaxis.major=graph.yaxis.minor=1
        graph.yaxis.estimateTicksCount=lambda:8.4
        graph.yaxis.autotick()
        self.assertAlmostEqual(graph.yaxis.major,.1)   # not 0.02 or 0.05

if __name__=='__main__':unittest.main()
