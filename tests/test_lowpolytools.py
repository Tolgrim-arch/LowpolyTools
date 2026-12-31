import math
import shutil
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lowpolytools import expressions, kit, speech
from lowpolytools.__main__ import expression_table, load, names
from lowpolytools.geometry import Part, normal
from lowpolytools.motion import CLIPS
from lowpolytools.reference import outline_jaw, silhouette_match
from lowpolytools.rig import Skeleton, Soft, Spring
from lowpolytools.topology import folds, model, spare_points
from lowpolytools.review import CHIN_LIMIT, VISUAL, blockers, fingerprint, measure


class Geometry(unittest.TestCase):
    def test_slab_faces_the_viewer_whatever_the_outline_order(self):
        paint = lambda pts, n: [(0, 0)] * len(pts)
        outline = [(0, 0, 0), (1, 0, 0), (0, 0, 1)]
        for pts in (outline, outline[::-1]):
            part = Part("p").slab(pts, .1, paint, paint)
            self.assertLess(normal([part.verts[i] for i in part.faces[0]])[1], 0)

    def test_mirror_keeps_faces_outward(self):
        paint = lambda pts, n: [(0, 0)] * len(pts)
        part = Part("A_R", skin="hand_r").slab([(1, 0, 0), (2, 0, 0), (1, 0, 1)], .1, paint, paint).mirrored()
        self.assertLess(normal([part.verts[i] for i in part.faces[0]])[1], 0)
        self.assertEqual((part.name, part.skin), ("A_L", "hand_l"))


class Rig(unittest.TestCase):
    def test_a_garment_from_hips_to_leg_is_split_by_height_not_front_to_back(self):
        # The hips bone points up and the leg down; averaging both once left half of the shorts behind.
        skeleton = load("kai").SKELETON
        for y in (-.08, .08):
            self.assertGreater(skeleton.chain_weights("hips>upper_leg_r", (.085, y, .30))["upper_leg_r"], .99)
            self.assertLess(skeleton.chain_weights("hips>upper_leg_r", (.085, y, .52))["upper_leg_r"], .01)

    def test_every_clip_loops_and_uses_bones_that_exist(self):
        for name, clip in CLIPS.items():
            start, end = clip.pose(0).turn, clip.pose(1 - 1e-6).turn
            self.assertLessEqual(set(start), set(load("kai").SKELETON.bones), name)
            for bone, angles in start.items():
                for a, b in zip(angles, end[bone]):
                    self.assertAlmostEqual(a, b, delta=.1, msg=f"{name} {bone}")


class Speech(unittest.TestCase):
    def test_text_closes_the_mouth_on_labials_and_pauses(self):
        track, seconds = speech.mouth_track("Hola, mamá.")
        shapes = [s for _, s in track]
        self.assertEqual(shapes[0], "closed")
        self.assertEqual(shapes[-1], "closed")
        self.assertIn("oh", shapes)
        self.assertGreaterEqual(shapes.count("closed"), 4)
        self.assertGreater(seconds, track[-1][0])

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_recording_decides_when_the_mouth_moves(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "voice.wav"
            with wave.open(str(path), "wb") as out:   # half a second of silence, one of tone, half of silence
                out.setparams((1, 2, 16000, 0, "NONE", ""))
                tone = [int(12000 * math.sin(i * .1)) if 8000 <= i < 24000 else 0 for i in range(32000)]
                out.writeframes(struct.pack(f"<{len(tone)}h", *tone))
            track, seconds = speech.mouth_track("ala bala", path)
        self.assertAlmostEqual(seconds, 2, delta=.05)
        self.assertEqual(speech.at(track, .3), "closed")
        self.assertEqual(speech.at(track, 1.8), "closed")
        self.assertTrue(any(s != "closed" for t, s in track if .45 < t < 1.5))


class Reference(unittest.TestCase):
    def test_silhouette_match_tells_shapes_apart_whatever_their_size(self):
        def figure(size, shape):
            im = Image.new("RGB", size, (40, 40, 40))
            ImageDraw.Draw(im).polygon([(x * size[0], y * size[1]) for x, y in shape], fill=(220, 180, 150))
            return im
        tall, wide = [(.4, .1), (.6, .1), (.6, .9), (.4, .9)], [(.1, .4), (.9, .4), (.9, .6), (.1, .6)]
        self.assertGreater(silhouette_match(figure((200, 200), tall), figure((400, 400), tall)), .9)
        self.assertLess(silhouette_match(figure((200, 200), tall), figure((200, 200), wide)), .3)


class Topology(unittest.TestCase):
    def tube(self, heights):
        rings = [[(x * .1, y * .1, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z in heights]
        return Part("P", skin="a").loft(rings, lambda pts, n: [(.5, .5)] * len(pts))

    def test_a_ring_on_a_straight_stretch_is_spare_unless_a_joint_uses_it(self):
        part = self.tube((0, .5, 1))
        self.assertEqual(sorted(spare_points(part, [{"a": 1}] * 12, 1)), [4, 5, 6, 7])
        joint = [{"a": 1}] * 8 + [{"b": 1}] * 4
        self.assertEqual(spare_points(part, joint, 1), [])

    def test_rings_in_the_wrong_order_count_as_folds(self):
        self.assertEqual(folds(self.tube((0, .5, 1)), 1), 0)
        self.assertGreater(folds(self.tube((0, 1, .5)), 1), 0)


class Jaw(unittest.TestCase):
    def chin(self, tip, sharp):
        face = kit.Face([*kit.jaw((130, 50, 0, .2, .2), tip, sharp), (60, 48, 0, .2, .2), (0, 20, 0, .1, .1)],
                        lambda x, y, d: (x / 300, -d, -y / 300), None)
        points = [(x, z) for ring in [face.mesh(lambda pts, n: [(0, 0)] * len(pts), None, None)] for x, _, z in ring.verts]
        return outline_jaw(points)

    def test_a_sharp_jaw_is_narrower_than_a_round_one(self):
        soft, sharp = self.chin((180, 4, 0, .18, -.08), .2), self.chin((180, 4, 0, .18, -.08), .9)
        self.assertLess(sharp[1], soft[1])
        self.assertEqual(sharp, sorted(sharp))

    def test_a_blunt_chin_is_over_the_limit(self):
        self.assertGreater(self.chin((180, 25, 0, .18, .05), .1)[1], CHIN_LIMIT)


class Secondary(unittest.TestCase):
    def rig(self, spring, tail=(0, 0, 1.0)):
        s = Skeleton.humanoid(hips=(0, 0, .9), spine=(0, 0, 1), chest=(0, 0, 1.2), neck=(0, 0, 1.4), head=(0, 0, 1.5),
                              top=(0, 0, 1.7), shoulder=(.2, 0, 1.35), elbow=(.45, 0, 1.35), wrist=(.7, 0, 1.35), hand=(.85, 0, 1.35),
                              hip=(.1, 0, .9), knee=(.1, 0, .5), ankle=(.1, 0, .1), toe=(.1, -.15, .02))
        s.soles = {"r": [(.1, 0, 0)], "l": [(-.1, 0, 0)]}
        s.add("bit", "chest", (0, .3, 1.3), (0, .3 + tail[1], 1.3 - tail[2] * .3), spring)
        return s

    def swings(self, spring, clip="run", **k):
        from lowpolytools import secondary
        return secondary.report(self.rig(spring, **k), {clip: CLIPS[clip]})[0]

    def test_each_setting_does_what_it_says(self):
        base = Spring(2, .3, 0, 0, 80, 0)
        moved = lambda **k: self.swings(base.but(**k))["moved"][0]
        self.assertLess(moved(stiffness=6), moved())
        self.assertLess(moved(damping=1.5), moved())
        self.assertLessEqual(moved(limit=2), 2 * 2 * math.pi / 180 + .01)
        self.assertGreater(self.swings(base.but(gravity=1), "bow")["swing"][0], self.swings(base, "bow")["swing"][0] + 15)

    def test_only_elastic_bones_change_length(self):
        from lowpolytools import secondary
        for elasticity in (0, .2):
            skeleton = self.rig(Spring(3, .3, elasticity, 0, 40, 0))
            slides = [secondary.clip_pose(skeleton, CLIPS["cheer"], i / 10)[1].get("bit") for i in range(10)]
            self.assertEqual(any(v is not None and v.length > .001 for v in slides), bool(elasticity))

    def test_a_loop_closes_and_a_video_starts_in_motion(self):
        from lowpolytools import secondary
        skeleton = self.rig("hair")
        self.assertLess(self.swings("hair", "walk")["seam"][0], 1.5)
        one, two = (secondary.Timeline(skeleton, CLIPS, [(0, "walk")], 1).at(0)[0]["bit"], secondary.clip_pose(skeleton, CLIPS["walk"], 0)[0]["bit"])
        self.assertLess(one.rotation_difference(two).angle, .05)

    def test_soft_skin_fades_with_distance_and_mirrors(self):
        s = self.rig("hair")
        s.add("bust_r", "chest", (.1, 0, 1.3), (.1, -.1, 1.3), "bust", mirror=True)
        soft = Soft("spine>chest", ("bust_r",))
        near, far = (s._raw(soft, p).get("bust_r", 0) for p in ((.1, -.05, 1.3), (.1, .3, 1.3)))
        self.assertGreater(near, .8)
        self.assertEqual(far, 0)
        self.assertEqual(soft.mirrored().bones, ("bust_l",))


class Characters(unittest.TestCase):
    def test_every_character_passes_the_measured_checks(self):
        for name in names():
            character = load(name)
            for check, result in measure(character, *model(character)).items():
                self.assertTrue(result["pass"], f"{name}: {check}: {result['detail']}")


class Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mark = fingerprint(load("sushi_ben"), *load("sushi_ben").build())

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
        self.assertEqual(blockers(self.result(reference=None, brief="a kid with spiky hair, " * 4), self.mark), [])
        self.assertTrue(blockers(self.result(measured={"x": {"pass": False, "detail": "bad"}}), self.mark))


class Expressions(unittest.TestCase):
    def test_offsets_are_unique_and_start_at_the_default(self):
        for plane, count in (("EYES", len(expressions.EYES)), ("MOUTH", len(expressions.MOUTHS))):
            for name in names():
                table = expression_table(load(name))
                self.assertEqual(len({tuple(v) for v in table[plane].values()}), count)
                self.assertEqual(tuple(table[plane][table["default"][plane]]), (0, 0))
                self.assertTrue(all(-1 < u < 1 and -1 < v < 1 for u, v in table[plane].values()))


if __name__ == "__main__":
    unittest.main()
