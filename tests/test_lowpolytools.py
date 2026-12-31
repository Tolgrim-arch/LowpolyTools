import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lowpolytools import expressions
from lowpolytools.__main__ import expression_table, load, names
from lowpolytools.geometry import Part, normal
from lowpolytools.review import VISUAL, blockers, fingerprint, measure


class Geometry(unittest.TestCase):
    def test_slab_faces_the_viewer_whatever_the_outline_order(self):
        paint = lambda pts, n: [(0, 0)] * len(pts)
        outline = [(0, 0, 0), (1, 0, 0), (0, 0, 1)]
        for pts in (outline, outline[::-1]):
            part = Part("p").slab(pts, .1, paint, paint)
            self.assertLess(normal([part.verts[i] for i in part.faces[0]])[1], 0)

    def test_mirror_keeps_faces_outward(self):
        paint = lambda pts, n: [(0, 0)] * len(pts)
        part = Part("a_r", bone="a_r").slab([(1, 0, 0), (2, 0, 0), (1, 0, 1)], .1, paint, paint).mirrored("a_l", "a_l")
        self.assertLess(normal([part.verts[i] for i in part.faces[0]])[1], 0)


class Characters(unittest.TestCase):
    def test_every_character_passes_the_measured_checks(self):
        for name in names():
            character = load(name)
            for check, result in measure(character, *character.build()).items():
                self.assertTrue(result["pass"], f"{name}: {check}: {result['detail']}")


class Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mark = fingerprint(*load("sushi_ben").build())

    def result(self, **over):
        visual = {k: {"verdict": "pass", "note": "compared the outline with the front view"} for k in VISUAL}
        return {"fingerprint": self.mark, "reference": "r.png", "measured": {}, "visual": visual} | over

    def test_complete_review_passes(self):
        self.assertEqual(blockers(self.result(), self.mark), [])

    def test_it_stops_pending_failed_unexplained_or_outdated_reviews(self):
        for verdict in ({"verdict": "pending", "note": ""}, {"verdict": "fail", "note": "the chin is too round here"},
                        {"verdict": "pass", "note": "ok"}):
            result = self.result()
            result["visual"]["hair"] = verdict
            self.assertEqual(len(blockers(result, self.mark)), 1)
        self.assertTrue(blockers(self.result(), "another model"))
        self.assertTrue(blockers(self.result(reference=None), self.mark))
        self.assertTrue(blockers(self.result(measured={"x": {"pass": False, "detail": "bad"}}), self.mark))


class Expressions(unittest.TestCase):
    def test_offsets_are_unique_and_inside_the_atlas(self):
        for plane, count in (("EYES", len(expressions.EYES)), ("MOUTH", len(expressions.MOUTHS))):
            offsets = {tuple(v) for v in expression_table()[plane].values()}
            self.assertEqual(len(offsets), count)
            self.assertTrue(all(0 <= u < 1 and 0 <= v < 1 for u, v in offsets))


if __name__ == "__main__":
    unittest.main()
