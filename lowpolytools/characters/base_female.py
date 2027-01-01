"""Base female body: bald, in a plain sports top and shorts, ready to be dressed. All its shape comes from body.Body.

To make a character of it, copy `lia.py`, not this file.
"""
from __future__ import annotations

from .. import kit
from ..body import Body
from ..expressions import FaceDrawing
from ..motion import Clip, Pose, mirror
from ..painting import Atlas

NAME = "base_female"
TRIANGLE_LIMIT = 1200
BODY = Body()
HEIGHT = BODY.height
_A = {"upper_arm_r": (0, 54, 0), "hand_r": (0, 6, 0)}
POSES = {"reference": Clip(1, lambda t: Pose({**_A, **mirror(_A)}), "arms as in the picture")}
REFERENCE_VIEWS = [("front", (.02, .02, .68, .99), 0, "reference"), ("side", (.665, .02, .91, .99), 0, "reference")]
# The picture has no perspective, and shows the other side.
VIEWS = {"front": (0, 0, None, .52, 1.18), "side": (-90, 0, None, .52, 1.18)}

C = dict(skin=(244, 214, 194), skin_mid=(224, 180, 162), cloth=(150, 158, 178), cloth_dark=(116, 122, 146), trim=(226, 228, 234))
C = {k: v + (255,) for k, v in C.items()}

DRAWING = FaceDrawing.anime(centre=(0, 117), spacing=37, width=23, height=25, mouth=(0, 146), mouth_size=.7, iris=(126, 138, 168, 255),
                            pupil_colour=(58, 60, 88, 255), ink=(62, 52, 64, 255))
FACE = BODY.face(DRAWING)
SKELETON = BODY.skeleton()


def build():
    atlas = Atlas((1024, 1024), C["skin"])
    faces, home = DRAWING.atlases()
    parts = BODY.mesh(BODY.paint(atlas, C)) + BODY.head_parts(FACE, atlas, home, C)
    return parts, {"body": atlas} | faces
