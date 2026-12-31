"""Checks for the Sushi Ben blockout and the GLB writer. Run: python3 -m unittest discover -s tests -v"""
import json
import math
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lowpolytools.characters import sushi_ben  # noqa: E402
from lowpolytools.glb import write_glb  # noqa: E402


class SushiBenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mesh = sushi_ben.build()

    def test_triangle_budget_is_character_scale(self):
        # Project style: a whole character is about 800 to 1200 triangles. Allow a small margin.
        self.assertLessEqual(len(self.mesh), 1400)
        self.assertGreaterEqual(len(self.mesh), 800)

    def test_no_degenerate_triangles(self):
        for a, b, c, _ in self.mesh.tris:
            e1 = [b[i] - a[i] for i in range(3)]
            e2 = [c[i] - a[i] for i in range(3)]
            cross = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]]
            self.assertGreater(math.sqrt(sum(x * x for x in cross)), 0.0)

    def test_standing_height_and_feet_on_floor(self):
        lo, hi = self.mesh.bounds()
        self.assertAlmostEqual(lo[1], 0.0, delta=0.01)
        self.assertGreater(hi[1], 1.9)
        self.assertLess(hi[1], 2.2)

    def test_glb_roundtrip_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sushi_ben.glb")
            info = write_glb(self.mesh, path)
            with open(path, "rb") as fh:
                data = fh.read()
            magic, version, length = struct.unpack_from("<4sII", data, 0)
            self.assertEqual(magic, b"glTF")
            self.assertEqual(version, 2)
            self.assertEqual(length, len(data))
            json_len, json_type = struct.unpack_from("<I4s", data, 12)
            self.assertEqual(json_type, b"JSON")
            gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
            self.assertEqual(gltf["accessors"][0]["count"], 3 * len(self.mesh))
            self.assertEqual(info["triangles"], len(self.mesh))


if __name__ == "__main__":
    unittest.main()
