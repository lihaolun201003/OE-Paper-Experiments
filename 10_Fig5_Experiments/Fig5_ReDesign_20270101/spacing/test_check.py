"""Regression tests. Run python -B -m unittest spacing.test_check at project root."""
from collections import defaultdict
from unittest import TestCase
from spacing.check import (Line, ROOT, adjacent_witnesses, inspect_board,
                           line_meet, route_info)

HIST = ROOT.parent/"Unified_3D_Waveguide_Router"/"08_Results"/"formal"/"8854"


class Certificates(TestCase):
    def test_interior_only(self):
        a = Line(1,"adjacent",0,0,(0.,0.),(2.,2.))
        b = Line(2,"same",2,0,(0.,2.),(2.,0.))
        self.assertEqual(line_meet(a,b)["parameters_exact"],["1/2","1/2"])
        self.assertIsNone(line_meet(a,b._replace(p=(1.,1.))))
        self.assertIsNone(line_meet(a,b._replace(p=(1.,2.),q=(3.,4.))))
        wanted = ["all","adjacent","same","opposite"]
        self.assertEqual(set(adjacent_witnesses({25:[a],75:[b]},wanted)),set(wanted)-{"opposite"})
        self.assertFalse(adjacent_witnesses({25:[a],125:[b]},wanted))
        self.assertFalse(adjacent_witnesses({25:[a],75:[b._replace(route=1)]},wanted))

    def test_radius_inconsistency(self):
        one = {"route_id":1,"relation":"adjacent","parts":[
            {"kind":"transition","start":[0.,0.],"end":[2.9,0.],"z1":0.175,"z0":0.025,"radius_mm":15.}]}
        with self.assertRaisesRegex(ValueError,"vertical S radius"):
            route_info(one,defaultdict(list))

    def test_regression(self):
        if not (HIST/"B0"/"validation.json").exists():
            self.skipTest("historical regression data absent")
        for stage, expected in (("B0",0),("D3",50)):
            result = inspect_board(HIST/stage)
            for g in result["groups"].values():
                self.assertEqual(g["global_min_including_crossings_um"],expected)
                self.assertEqual(g["min_clearance_um"],50)
                self.assertEqual(g["min_radius_mm"],15)
        with self.assertRaisesRegex(ValueError,"different geometry"):
            inspect_board(HIST/"B0",HIST/"D3")
