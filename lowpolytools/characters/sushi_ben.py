"""Sushi Ben: low-poly blockout of the anime character in the reference image (pink hair, light blue shirt,
open tan trench coat with pink lining, gold cuffs, black pencil skirt, brown tights, black heels, T-pose).

Units: metres, Y up, front = +Z, feet on y = 0. Total height about 2.05.
Face is painted as flat polygons lifted off the head (eyes, brows, mouth, blush), as in the project style.
Budget target: a whole character 800 to 1200 triangles.
"""
from __future__ import annotations

import math

from ..mesh import Mesh, box, decal, ellipsoid, flat_polygon, lathe, polygon_points, tube, _norm

# Palette: flat, desaturated, as the project style asks (no photo textures).
SKIN = (0.93, 0.79, 0.68)
SKIN_BLUSH = (0.88, 0.62, 0.58)
HAIR = (0.62, 0.30, 0.45)
HAIR_DARK = (0.44, 0.20, 0.33)
EYE = (0.46, 0.46, 0.70)
INK = (0.13, 0.11, 0.14)
WHITE = (0.96, 0.96, 0.97)
SHIRT = (0.80, 0.90, 0.94)
SKIRT = (0.17, 0.16, 0.19)
COAT = (0.78, 0.64, 0.46)
LINING = (0.66, 0.40, 0.50)
GOLD = (0.88, 0.71, 0.32)
ORNAMENT = (0.28, 0.22, 0.22)
TIGHTS = (0.42, 0.31, 0.26)
SHOE = (0.12, 0.11, 0.12)

# Head ellipsoid: centre x, y, z and radii (rx, ry, rz).
HX, HY, HZ = 0.0, 1.64, 0.0
RX, RY, RZ = 0.165, 0.185, 0.155
HEAD = (HX, HY, HZ, RX, RY, RZ)


def _surface(x: float, y: float, lift: float) -> tuple[float, float, float]:
    """Point on the front of the head at absolute (x, y), pushed `lift` along the surface normal."""
    u, w = x / RX, (y - HY) / RY
    z = HZ + RZ * math.sqrt(max(0.0, 1.0 - u * u - w * w))
    n = _norm((x / (RX * RX), (y - HY) / (RY * RY), (z - HZ) / (RZ * RZ)))
    return (x + n[0] * lift, y + n[1] * lift, z + n[2] * lift)


def _face_decal(points_abs, colour, lift, name):
    return decal([(x, y - HY) for x, y in points_abs], colour, HEAD, lift=lift, name=name)


def build_shoes_and_legs() -> Mesh:
    m = Mesh("legs")
    for s in (-1, 1):
        x = 0.095 * s
        m.add_mesh(box((x, 0.05, 0.03), (0.11, 0.09, 0.26), SHOE, "shoe"))
        m.add_mesh(tube((x, 0.0, -0.085), (x, 0.085, -0.092), 0.018, 0.010, SHOE, sides=4, name="heel"))
        m.add_mesh(lathe([(0.08, 0.040), (0.30, 0.058), (0.50, 0.050), (0.70, 0.075), (0.90, 0.095)],
                         TIGHTS, sides=6, centre=(x, 0.0), name="leg"))
    return m


def build_skirt_and_top() -> Mesh:
    m = Mesh("torso")
    m.add_mesh(lathe([(0.79, 0.165), (0.86, 0.160), (0.94, 0.158), (1.00, 0.152)],
                     SKIRT, sides=10, name="skirt"))
    m.add_mesh(lathe([(0.98, 0.150), (1.10, 0.160), (1.24, 0.185), (1.34, 0.170), (1.42, 0.135)],
                     SHIRT, sides=10, name="shirt"))
    m.add_mesh(tube((0.0, 1.36, 0.0), (0.0, 1.52, 0.0), 0.07, 0.065, SKIN, sides=8, name="neck"))
    # White V collar, lifted just off the shirt surface at the neck.
    m.add_mesh(flat_polygon([(-0.075, 1.43, 0.14), (0.075, 1.43, 0.14), (0.0, 1.33, 0.19)],
                            WHITE, (0.0, 1.36, 0.0), name="collar"))
    return m


def build_coat() -> Mesh:
    """Open-front trench: outer shell (tan) and pink lining, both missing a 76 degree sector at the front."""
    profile = [(0.36, 0.25), (0.60, 0.215), (0.86, 0.195), (1.08, 0.200),
               (1.26, 0.215), (1.36, 0.225), (1.42, 0.190)]
    m = Mesh("coat")
    m.add_mesh(lathe(profile, COAT, sides=10, cut=(-38, 38), cap=False, name="coat_shell"))
    inner = [(y, r - 0.012) for y, r in profile]
    m.add_mesh(lathe(inner, LINING, sides=10, cut=(-38, 38), cap=False, flip=True, name="coat_lining"))
    return m


def build_arms() -> Mesh:
    m = Mesh("arms")
    for s in (-1, 1):
        m.add_mesh(tube((s * 0.14, 1.34, 0.0), (s * 0.44, 1.30, 0.0), 0.085, 0.060, COAT,
                        sides=8, name="sleeve"))
        m.add_mesh(tube((s * 0.44, 1.30, 0.0), (s * 0.50, 1.295, 0.0), 0.066, 0.062, GOLD,
                        sides=8, name="cuff"))
        m.add_mesh(box((s * 0.47, 1.30, 0.064), (0.05, 0.04, 0.012), ORNAMENT, "cuff_mark"))
        m.add_mesh(ellipsoid((s * 0.56, 1.30, 0.0), (0.05, 0.055, 0.035), SKIN, segs=8, rings=4, name="hand"))
        m.add_mesh(tube((s * 0.55, 1.29, 0.02), (s * 0.62, 1.26, 0.05), 0.02, 0.008, SKIN,
                        sides=4, name="thumb"))
    return m


def build_head() -> Mesh:
    m = Mesh("head")
    m.add_mesh(ellipsoid((HX, HY, HZ), (RX, RY, RZ), SKIN, segs=10, rings=6, name="face_skin"))

    # Face: anime eyes, brows, smug mouth, blush. All flat polygons lifted off the head.
    for s in (-1, 1):
        ex, ey = s * 0.065, 1.625
        m.add_mesh(_face_decal(polygon_points(ex, ey, 0.030, 0.038, n=10), EYE, 0.012, "iris"))
        m.add_mesh(_face_decal(polygon_points(ex, ey - 0.004, 0.015, 0.019, n=8), INK, 0.016, "pupil"))
        m.add_mesh(_face_decal(polygon_points(ex + 0.011, ey + 0.014, 0.008, 0.009, n=8), WHITE, 0.020, "glint"))
        # Thick upper lash line as a short tube on the surface.
        m.add_mesh(tube(_surface(ex - 0.034, ey + 0.012, 0.010),
                        _surface(ex + 0.034, ey + 0.012, 0.010), 0.007, 0.005,
                        INK, sides=4, cap=True, name="lash"))
        m.add_mesh(tube(_surface(s * 0.040, 1.700, 0.012), _surface(s * 0.100, 1.716, 0.012),
                        0.007, 0.005, HAIR_DARK, sides=4, name="brow"))
        m.add_mesh(_face_decal(polygon_points(s * 0.095, 1.600, 0.022, 0.012, n=8), SKIN_BLUSH, 0.010, "blush"))

    mouth = [(-0.040, 1.552), (0.040, 1.560), (0.030, 1.535), (0.0, 1.522), (-0.030, 1.535)]
    m.add_mesh(_face_decal(mouth, INK, 0.012, "mouth"))
    teeth = [(-0.030, 1.548), (0.032, 1.556), (0.027, 1.546), (-0.026, 1.540)]
    m.add_mesh(_face_decal(teeth, WHITE, 0.016, "teeth"))
    return m


def build_hair() -> Mesh:
    m = Mesh("hair")
    helmet = ellipsoid((0.0, 1.665, -0.01), (0.18, 0.20, 0.17), HAIR, segs=10, rings=6, name="helmet")
    # Leave the face open: drop front triangles below the forehead line.
    helmet.keep(lambda t: not ((t[0][2] + t[1][2] + t[2][2]) / 3 > 0.06
                               and (t[0][1] + t[1][1] + t[2][1]) / 3 < 1.72))
    m.add_mesh(helmet)
    # Pointed fringe strands on the forehead.
    for x0, x1, tip in [(-0.10, -0.08, -0.05), (-0.03, -0.01, -0.01), (0.05, 0.07, 0.07)]:
        m.add_mesh(tube(_surface(x0, 1.735, 0.02), (tip, 1.670, 0.20), 0.040, 0.004, HAIR,
                        sides=3, name="fringe"))
    # High ponytail with a darker inner tuft and two upper spikes.
    m.add_mesh(tube((0.0, 1.80, -0.12), (0.03, 2.02, -0.22), 0.085, 0.010, HAIR, sides=6, name="ponytail"))
    m.add_mesh(tube((0.0, 1.78, -0.13), (0.00, 1.93, -0.25), 0.050, 0.008, HAIR_DARK, sides=4, name="tail_core"))
    m.add_mesh(tube((-0.05, 1.86, -0.02), (-0.08, 1.98, 0.03), 0.040, 0.006, HAIR, sides=3, name="spike"))
    m.add_mesh(tube((0.06, 1.86, -0.04), (0.10, 1.96, -0.02), 0.040, 0.006, HAIR, sides=3, name="spike"))
    # Long side locks down to the shoulders.
    for s in (-1, 1):
        m.add_mesh(tube((s * 0.17, 1.72, -0.02), (s * 0.18, 1.42, -0.05), 0.050, 0.020, HAIR_DARK,
                        sides=4, name="side_lock"))
    return m


def build() -> Mesh:
    m = Mesh("sushi_ben")
    for part in (build_shoes_and_legs(), build_skirt_and_top(), build_coat(), build_arms(),
                 build_head(), build_hair()):
        m.add_mesh(part)
    return m
