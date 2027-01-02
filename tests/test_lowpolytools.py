import math
import shutil
import struct
import sys
import tempfile
import types
import unittest
import wave
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lowpolytools import expressions, kit, likeness, skull, speech
from lowpolytools.body import Body
from lowpolytools.__main__ import expression_table, load, names
from lowpolytools.geometry import Part, mirrored_skin, normal, ring_z
from lowpolytools.motion import CLIPS, clips_for
from lowpolytools.painting import Atlas
from lowpolytools.reference import mask, outline_jaw, silhouette_match
from lowpolytools.rig import Skeleton, Soft, Spring
from lowpolytools import profile
from lowpolytools.profile import leg_depths, trunk_depths
from lowpolytools.topology import folds, model, spare_points
from lowpolytools.review import CHIN_LIMIT, VISUAL, blockers, fingerprint, measure, measure_floating, measure_likeness, measure_pixels, measure_skull, measure_turned, bent_drawings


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


class Painting(unittest.TestCase):
    def test_regions_may_touch_but_not_overlap_each_other_or_the_swatches(self):
        atlas = Atlas((64, 64), (0, 0, 0))
        atlas.region((0, 0, 32, 32), (0, 0, 1, 1))
        atlas.region((32, 0, 64, 32), (0, 0, 1, 1))
        atlas.swatch((255, 0, 0))
        for box in ((30, 0, 40, 10), (0, 40, 10, 64), (0, 40, 65, 50)):
            with self.assertRaises(ValueError):
                atlas.region(box, (0, 0, 1, 1))


class PixelArt(unittest.TestCase):
    def test_expressions_use_whole_dots_on_the_grid_of_the_face(self):
        drawing = load("ember").DRAWING
        atlases, home = drawing.atlases()
        for atlas in atlases.values():
            self.assertLessEqual({p[3] for p in atlas.image.get_flattened_data()} if hasattr(atlas.image, "get_flattened_data")
                                 else {p[3] for p in atlas.image.getdata()}, {0, 255})
        for region in home.values():
            for i, v in enumerate(region.world):
                dots = (v - drawing.corner[i % 2]) / drawing.texel
                self.assertAlmostEqual(dots, round(dots), places=6)

    def test_every_character_has_a_pixel_art_face(self):
        for name in names():
            self.assertIsInstance(load(name).DRAWING, expressions.PixelFace, name)

    def test_there_is_no_other_way_to_draw_a_face(self):
        self.assertFalse(hasattr(expressions, "FaceDrawing"))
        character = load("kai")
        parts, atlases = character.build()
        self.assertTrue(measure_pixels(character, parts, atlases)["pass"])
        blurred = Atlas(atlases["eyes"].size)
        blurred.image = atlases["eyes"].image.resize((60, 60)).resize(blurred.size)
        self.assertFalse(measure_pixels(character, parts, {**atlases, "eyes": blurred})["pass"])
        smooth = types.SimpleNamespace(**{**vars(character), "DRAWING": object()})
        self.assertFalse(measure_pixels(smooth, parts, atlases)["pass"])

    def test_a_crooked_sprite_is_refused(self):
        with self.assertRaises(ValueError):
            expressions.PixelFace._rows("x", "kk\nk")


class Heads(unittest.TestCase):
    OUTLINE = [(4, 40), (20, 68), (50, 91), (95, 97), (138, 93)]

    def head(self, jaw=((168, 70), (186, 42), (202, 7)), mouth=170, **options):
        drawing = expressions.PixelFace.anime((100, 120), 2.5, mouth=mouth, **{"apart": 6, **options}, ink=(0, 0, 0, 255), iris=[(0, 0, i, 255) for i in range(4)])
        return drawing, kit.Head([*self.OUTLINE, *jaw], lambda x, y, d: (x - 100, -d, 200 - y), lambda p: (p[0] + 100, 200 - p[2]),
                                 drawing, mid=100, nose=143, front=86, back=86, out=7, chin=15)

    def test_every_expression_lies_flat(self):
        import bpy  # noqa: F401  (mathutils)
        drawing, head = self.head()
        atlases, home = drawing.atlases()
        skin, planes = head.mesh(lambda p, n: [(0, 0)] * len(p), None, None), head.planes(home, 1)
        default = dict(zip(("eyes", "mouth"), drawing.default))
        self.assertEqual(bent_drawings(skin, planes, atlases, default), [])
        nose = max(range(len(skin.verts)), key=lambda i: -skin.verts[i][1])
        self.assertAlmostEqual(skin.verts[nose][2], 57)       # the nose is a vertex of the skin, and the foremost one
        mouth = planes[1]                                     # a fold down the middle of the mouth is noticed
        left, right = ([i for i, v in enumerate(mouth.verts) if v[0] * s > 0] for s in (-1, 1))
        for i in left + right:
            mouth.verts[i] = (mouth.verts[i][0], mouth.verts[i][1] + abs(mouth.verts[i][0]) * .4, mouth.verts[i][2])
        self.assertTrue(any("mouth" in b for b in bent_drawings(skin, planes, atlases, default)))

    def test_a_turned_head_keeps_a_full_cheek(self):
        paint = lambda p, n: [(0, 0)] * len(p)
        drawing, head = self.head()
        skin, planes = head.mesh(paint, None, None), head.planes(drawing.atlases()[1], 1)
        self.assertTrue(measure_turned([skin, *planes])["pass"])
        for i, (x, y, z) in enumerate(skin.verts):      # a cheek that falls straight back beside the mouth
            if 20 < abs(x) < 80 and z < 45:
                skin.verts[i] = (x, y + 60, z)
        self.assertFalse(measure_turned([skin, *planes])["pass"])

    def test_the_skull_is_a_dome_and_a_lid_is_refused(self):
        paint = lambda p, n: [(0, 0)] * len(p)
        skin = self.head()[1].mesh(paint, paint, paint)
        self.assertTrue(measure_skull([skin])["pass"])
        top = max(v[2] for v in skin.verts) - 15
        skin.verts = [(x, y, min(z, top)) for x, y, z in skin.verts]
        self.assertFalse(measure_skull([skin])["pass"])

    def test_a_head_apart_from_its_neck_is_refused(self):
        import bpy  # noqa: F401  (mathutils)
        from types import SimpleNamespace as Any
        paint = lambda p, n: [(0, 0)] * len(p)
        _, head = self.head()
        skin = head.mesh(paint, paint, paint)
        chin, rings = min(v[2] for v in skin.verts), lambda z: ring_z(z, 18, 18, 18, 8)
        bone = lambda a, b: Any(head=(0, 0, a), tail=(0, 0, b))
        who = Any(HEIGHT=200, SKELETON=Any(bones={"neck": bone(chin - 30, chin), "head": bone(chin, 200)}))
        joined = head.neck(Part("NECK"), [rings(chin - 40), rings(chin - 1)], paint)
        short = Part("NECK").loft([rings(chin - 40), rings(chin - 1)], paint)
        lock = Part("HAIR_LOCK").loft([ring_z(z, 60, 60, 60, 8) for z in (chin - 40, chin + 90)], paint)
        self.assertTrue(measure_floating(who, [skin, joined])["pass"])
        self.assertFalse(measure_floating(who, [skin, short, lock])["pass"])

    def test_half_a_mouth_lies_flat_on_each_cheek(self):
        import bpy  # noqa: F401  (mathutils)
        drawing, head = self.head()
        atlases, home = drawing.atlases()
        skin, side = head.mesh(lambda p, n: [(0, 0)] * len(p), None, None), head.planes(home, 1)[2]
        self.assertEqual((side.name, len(side.faces)), ("MOUTH_SIDE", 2))
        self.assertEqual(bent_drawings(skin, [side], atlases, dict(zip(("eyes", "mouth"), drawing.default))), [])

    def test_a_drawing_that_does_not_fit_is_refused(self):
        with self.assertRaises(ValueError):
            self.head(mouth=200)
        with self.assertRaises(ValueError):
            self.head(apart=18)

    def test_a_blunt_chin_is_over_the_limit(self):
        share = []
        for jaw in (((168, 62), (186, 32), (202, 5)), ((168, 90), (186, 84), (202, 62))):
            _, head = self.head(jaw)
            share.append(outline_jaw([(x, z) for x, _, z in head.mesh(lambda p, n: [(0, 0)] * len(p), lambda p, n: [(0, 0)] * len(p), None).verts])[1])
        self.assertLess(share[0], CHIN_LIMIT)
        self.assertGreater(share[1], CHIN_LIMIT)


class Rig(unittest.TestCase):
    def test_a_mirrored_chain_keeps_each_side_together(self):
        s = Skeleton()
        s.add("chest", None, (0, 0, 0), (0, 0, 1))
        s.chain("wing", "chest", [(1, 0, 1), (2, 0, 1), (3, 0, 1)], "tail", mirror=True)
        self.assertEqual((s.bones["wing_2_l"].parent, s.bones["wing_2_l"].tail), ("wing_1_l", (-3, 0, 1)))
        self.assertEqual(s.bones["wing_1_l"].parent, "chest")

    def test_a_mirrored_skin_swaps_both_sides(self):
        skin = lambda p: {"leg_r": .7, "leg_l": .2, "hips": .1}
        self.assertEqual(mirrored_skin(skin)((1, 0, 0)), {"leg_l": .7, "leg_r": .2, "hips": .1})

    def test_long_legs_walk_slower(self):
        self.assertGreater(clips_for(load("ember"))["run"].seconds, CLIPS["run"].seconds)
        self.assertEqual(clips_for(load("ember"))["idle"].seconds, CLIPS["idle"].seconds)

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


def doll(size, head, body, dark=(40, 40, 40)):
    """A flat figure: hair, face with eyes and mouth, and a shirt. `head` and `body` are shares of the width."""
    im = Image.new("RGB", size, dark)
    draw, (w, h) = ImageDraw.Draw(im), size
    box = lambda x0, y0, x1, y1, tone: draw.rectangle((x0 * w, y0 * h, x1 * w, y1 * h), fill=tone)
    box(.5 - body / 2, .6, .5 + body / 2, 1, (90, 130, 190))
    box(.5 - head / 2, .1, .5 + head / 2, .6, (150, 70, 60))
    box(.5 - head * .4, .3, .5 + head * .4, .6, (250, 215, 190))
    for side in (-1, 1):
        box(.5 + side * head * .2 - head * .08, .4, .5 + side * head * .2 + head * .08, .46, (40, 90, 60))
    box(.5 - head * .06, .53, .5 + head * .06, .55, (180, 40, 60))
    return im


class Likeness(unittest.TestCase):
    def test_marks_are_found_and_the_same_figure_matches_at_any_size(self):
        small, large = doll((300, 400), .6, .3), doll((600, 800), .6, .3, (220, 230, 240))
        a, b = likeness.find(small), likeness.find(large)
        self.assertAlmostEqual(a["chin"], .6, delta=.02)
        self.assertAlmostEqual((a["eyes"][0][0] + a["eyes"][0][2]) / 2, .5 - .12, delta=.02)
        self.assertAlmostEqual((a["mouth"][1] + a["mouth"][3]) / 2, .54, delta=.02)
        self.assertEqual(likeness.compare(likeness.gauge(small, a), likeness.gauge(large, b))["off"], [])

    def test_a_small_head_on_a_large_body_is_refused(self):
        big, adult = doll((300, 400), .6, .3), doll((300, 400), .6, .58)
        off = likeness.compare(*(likeness.gauge(im, likeness.find(im)) for im in (big, adult)))["off"]
        self.assertEqual([t.split()[0] for t in off], ["body_width", "neck_width", "outline"])

    def test_a_fierce_look_is_told_from_a_sweet_one(self):
        def face(rise):   # rise of lid and brow from the nose outwards, in pixels
            im = Image.new("RGB", (400, 400), (250, 215, 190))
            draw = ImageDraw.Draw(im)
            for side in (-1, 1):
                near, far = 200 + side * 40, 200 + side * 140
                draw.polygon([(near, 200), (far, 200), (far, 250), (near, 250)], fill=(245, 245, 250))
                for y in (150, 200):
                    draw.line([(near, y + rise / 2), (far, y - rise / 2)], fill=(20, 20, 30), width=12)
            return likeness._gaze(im, {"skin": [250, 215, 190], "eyes": [[.15, .46, .4, .63], [.6, .46, .85, .63]]})
        fierce, sweet = face(30), face(-30)
        self.assertGreater(fierce["lid_slope"], .15)
        self.assertLess(sweet["lid_slope"], -.15)
        self.assertGreater(fierce["brow_slope"] - sweet["brow_slope"], .4)

    def test_a_small_face_is_found_from_a_rough_box(self):
        page = Image.new("RGB", (1200, 1200), (40, 40, 40))
        page.paste(doll((120, 160), .6, .3), (700, 500))
        marks = likeness.find(page, None, (720 / 1200, 530 / 1200, 800 / 1200, 605 / 1200))
        self.assertAlmostEqual(marks["chin"] * 1200, 500 + .6 * 160, delta=3)
        self.assertAlmostEqual((marks["eyes"][1][0] + marks["eyes"][1][2]) * 600, 700 + 120 * .62, delta=3)

    def test_a_difference_says_how_much_to_change(self):
        base = {"colours": {}, "px": {"head": .3, "tall": .25, "crown": 0}}
        found = likeness.compare({**base, "eye_gap": .3}, {**base, "eye_gap": .4}, units={"metres": 2, "dots": 800})
        self.assertIn("each eye 10.0 dots inwards", found["off"][0])

    def test_every_piece_is_set_beside_the_picture(self):
        a, b = doll((400, 800), .6, .4), doll((400, 800), .4, .4)
        wanted, own = (likeness.gauge(im, likeness.find(im)) for im in (a, b))
        self.assertGreater(wanted["face_width"], own["face_width"])
        table = likeness.table(wanted, own, units={"metres": 2, "dots": 800})
        for piece in ("head ", "face ", "eyes ", "body "):
            self.assertTrue(any(line.startswith(piece) for line in table), piece)
        found = likeness.locks({"hair_tips": [[-.2, .6, .1], [.3, .9, .1]]}, {"hair_tips": [[-.18, .7, .1]]})
        self.assertIn("-0.18, 0.70", found[0][1])
        self.assertIn("none there", found[1][1])

    def test_a_skull_is_measured_bald_and_estimated_under_hair(self):
        im = doll((400, 800), .6, .3)
        marks = likeness.find(im)
        for least, guess, most in skull.read(im, marks).values():
            self.assertLess(least, most)
            self.assertTrue(least <= guess <= most)
        least, guess, most = skull.read(im, {**marks, "bald": True})["skull_width"]
        self.assertEqual(least, most)
        self.assertAlmostEqual(guess, .6 * 400 / (.5 * 800), delta=.02)

    def test_a_skull_larger_than_the_hair_is_refused(self):
        wanted = {"skull_height": [.6, .9, 1.0]}
        self.assertEqual(skull.compare(wanted, {"skull_height": .8})[0], [])
        off, lines = skull.compare(wanted, {"skull_height": 1.1}, metres=.3)
        self.assertIn("0.060 m smaller", off[0])
        self.assertIn("estimated", lines[0])

    def test_a_bite_leaves_both_ends_and_opens_the_middle(self):
        atlas = Atlas((64, 64))
        r = atlas.region((0, 0, 50, 50), (0, 0, 50, 50), (255, 0, 0, 255))
        r.bite((49, 0), (49, 49), 20, step=2)
        alpha = lambda x, y: atlas.image.getpixel((x, y))[3]
        self.assertEqual([alpha(40, 24), alpha(20, 24), alpha(44, 1)], [0, 255, 255])

    def test_one_view_with_the_right_colours_is_enough(self):
        red, blue = ({"colours": {"hair": [c]}} for c in ([200, 40, 40], [40, 40, 200]))
        self.assertEqual(len(likeness.colours([(red, blue)])[0]), 1)
        self.assertEqual(likeness.colours([(red, blue), (blue, blue)])[0], [])

    def test_nothing_goes_unmeasured_in_silence(self):
        kai = load("kai")
        check = lambda found, unused=(): measure_likeness(kai, found, list(unused))["views_measured"]["pass"]
        seen = {"silhouette": .9, "reference": {"colours": {}}, "model": {"colours": {}}}
        self.assertTrue(check({"front": seen, "side": {"silhouette": .9}}))
        self.assertFalse(check({}), "no views")
        self.assertFalse(check({"front": {"silhouette": .9}}), "a face without its sheet")
        self.assertFalse(check({"front": {**seen, "silhouette": None}}), "no outline in any view")
        self.assertFalse(check({"front": seen}, ["second.png"]), "a picture that no view uses")

    def test_the_eye_of_a_model_is_measured_without_its_brow(self):
        face = load("kai").DRAWING
        atlases, _ = face.atlases()
        found = face.dots("neutral", "closed")
        self.assertEqual((len(found["eyes"]), len(found["mouth"])), (2, 1))
        rows = expressions.PixelFace._rows("neutral", face.eyes["neutral"])
        tall = (max(v for _, v in found["eyes"][0]) - min(v for _, v in found["eyes"][0])) * atlases["eyes"].image.height
        self.assertLessEqual(round(tall), len(rows))


class Mask(unittest.TestCase):
    def test_a_dark_figure_on_a_dark_background_is_found_by_its_tint(self):
        im = Image.new("RGB", (100, 160), (48, 44, 40))
        ImageDraw.Draw(im).rectangle((30, 20, 69, 139), fill=(34, 36, 58))
        self.assertAlmostEqual(sum(map(sum, mask(im))) / 16000, .3, delta=.02)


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


class Profile(unittest.TestCase):
    def figure(self, deep):
        """A body known only by its widths, as traced from a front view."""
        from types import SimpleNamespace
        s = Skeleton.humanoid(hips=(0, 0, .92), spine=(0, 0, 1.02), chest=(0, 0, 1.15), neck=(0, 0, 1.42), head=(0, 0, 1.48), top=(0, 0, 1.7),
                              shoulder=(.15, 0, 1.36), elbow=(.4, 0, 1.36), wrist=(.62, 0, 1.36), hand=(.75, 0, 1.36),
                              hip=(.08, 0, .88), knee=(.08, 0, .48), ankle=(.08, 0, .08), toe=(.08, -.15, 0))
        legs = [(.06, .08, .035), (.12, .08, .035), (.35, .08, .055), (.48, .08, .05), (.7, .08, .075), (.86, .08, .08)]
        trunk = [(.84, .16), (.9, .17), (1.0, .13), (1.06, .115), (1.15, .13), (1.25, .15), (1.36, .15), (1.42, .05)]
        if deep:
            s.stand()
            legs, trunk = leg_depths(legs, .08, .48, .85), trunk_depths(trunk, .85, 1.06, 1.42, bust=.4, glutes=.3)
        else:
            legs, trunk = [(z, x, a, a, a, 0) for z, x, a in legs], [(z, a, a * .7, a * .7) for z, a in trunk]
        paint = lambda pts, n: [(0, 0)] * len(pts)
        leg = kit.limb(Part("LEG_R", skin="upper_leg_r>lower_leg_r>foot_r"), legs, paint)
        body = kit.limb(Part("BODY", skin="hips>spine>chest>neck"), [(z, 0, a, f, b, 0) for z, a, f, b in trunk], paint)
        parts = [body, *kit.pair(leg)]
        before = [[(x, z) for x, _, z in p.verts] for p in parts]
        if deep:
            s.bend(parts)
        self.assertEqual(before, [[(x, z) for x, _, z in p.verts] for p in parts])   # the front view does not change
        return SimpleNamespace(SKELETON=s, HEIGHT=1.7), parts

    def test_a_column_fails(self):
        result = profile.measure(*self.figure(False))
        self.assertFalse(result["pass"])
        self.assertIn("small of the back", result["detail"])

    def test_widths_alone_give_a_believable_side(self):
        result = profile.measure(*self.figure(True))
        self.assertTrue(result["pass"], result["detail"])

    def test_what_hangs_moves_in_one_piece(self):
        character = load("ember")
        fixed, bones = character.SKELETON.stance.fixed, character.SKELETON.bones
        self.assertEqual(len({fixed[b] for b in bones if b.startswith("wing")}), 1)
        self.assertEqual(fixed["hair_r"], fixed["head"])
        self.assertEqual(fixed["hand_r"], fixed["upper_arm_l"])


class SharedBody(unittest.TestCase):
    """The body that new characters start from."""
    PAINT = staticmethod(lambda pts, n: [(0, 0)] * len(pts))
    SHIRT = [lambda x, y, s: 346 - y, lambda x, y, s: y - 183, lambda x, y, s: 222 - x]

    def test_it_has_the_height_asked_for_and_two_equal_sides(self):
        for body in (Body(), Body(height=1.3, head=1.5, legs=.7, torso=.9, hips=.8, bust=0, limbs=1.3)):
            points = [v for p in body.mesh(self.PAINT) + [body.face(load("base_female").DRAWING).mesh(self.PAINT, None, self.PAINT)] for v in p.verts]
            self.assertAlmostEqual(max(p[2] for p in points) - min(p[2] for p in points), body.height, 2)
            spots = {tuple(round(c, 5) + 0 for c in p) for p in points}
            self.assertEqual(spots, {(round(-x, 5) + 0, y, z) for x, y, z in spots})

    def test_joints_follow_the_proportions(self):
        short, long = Body(legs=.7), Body(legs=1.2)
        share = lambda b: b.skeleton().bones["upper_leg_r"].head[2] / b.height
        self.assertLess(share(short), share(long))
        for body in (short, long):   # the knee stays on the ring of the knee
            knee = body.skeleton().bones["lower_leg_r"].head
            near = min(body.mesh(self.PAINT)[0].verts, key=lambda v: math.dist(v, knee))
            self.assertLess(math.dist(near, knee), .05 * body.height)

    def test_only_neck_wrists_and_ankles_are_open(self):
        part = Body().mesh(self.PAINT)[0]
        edges = {(f[i - 1], f[i]) for f in part.faces for i in range(len(f))}
        border = {i for a, b in edges if (b, a) not in edges for i in (a, b)}
        self.assertEqual(len(border), 4 * 6 + len([i for i in border if abs(part.verts[i][0]) < .06 and part.verts[i][2] > 1]))

    def test_a_garment_bends_like_the_skin_under_it_and_stays_outside(self):
        body = Body(height=1.5, hips=.85)
        rig, skin = body.skeleton(), body.mesh(self.PAINT)[0]
        shirt = body.garment("SHIRT", self.SHIRT, .01, self.PAINT)
        matched, below = 0, rig.weights(skin)
        for v, own in zip(shirt.verts, rig.weights(shirt)):
            i = min(range(len(below)), key=lambda i: math.dist(skin.verts[i], v))
            if .005 < math.dist(skin.verts[i], v) < .0101:
                matched += 1
                for bone in {*own, *below[i]}:
                    self.assertAlmostEqual(own.get(bone, 0), below[i].get(bone, 0), 3)
        self.assertGreater(matched, 30)

    def test_a_lock_runs_from_the_crown_to_its_tip_outside_the_skin(self):
        character = load("lia")
        body, head = character.BODY, character.FACE
        region = Atlas((64, 160)).room((0, 0), (-24, 40, 24, 190), 1.25, (1, 2, 3, 255))
        for side in (1, -1):
            lock = kit.lock(Part("HAIR"), head, 100 * side, (120 * side, 170), 40, region, self.PAINT, hang=112)
            points = [body.from_space(v) for v in lock.verts]
            self.assertAlmostEqual(max(y for _, y in points), 170, 1)
            self.assertLess(min(y for _, y in points), head.outline[0][0])
            self.assertTrue(all(x * side > -1 for x, _ in points))
            outer = lock.faces[::2]
            for f in outer:
                n = normal([lock.verts[i] for i in f])
                self.assertGreater(sum(lock.verts[f[0]][k] * n[k] for k in range(2)) + n[2] * .1, 0)

    def test_covered_skin_is_left_out(self):
        whole, dressed = (Body().mesh(self.PAINT, under=u)[0].triangles() for u in ((), [self.SHIRT]))
        self.assertLess(dressed, whole * .7)


class Readme(unittest.TestCase):
    def test_it_keeps_up_with_the_tool(self):
        import re
        from lowpolytools import __main__ as main, motion
        root = Path(__file__).resolve().parent.parent
        text = (root / "README.md").read_text(encoding="utf-8")
        version = re.search(r'^version = "(.+?)"', (root / "pyproject.toml").read_text(), re.M)[1]
        commands = re.findall(r"^([a-z]+)\b.*? {2,}", main.__doc__, re.M)
        characters = [p.stem for p in (root / "lowpolytools/characters").glob("[a-z]*.py")]
        self.assertTrue(commands and characters and motion.CLIPS)
        self.assertIn(version, text)
        for name in commands:
            self.assertIn(f"lowpolytools {name}", text)
        for name in [*motion.CLIPS, *characters]:
            self.assertIn(f"`{name}`", text)
        for link in re.findall(r"\]\(([^)#:]+)\)", text):
            self.assertTrue((root / link).exists(), link)


if __name__ == "__main__":
    unittest.main()
