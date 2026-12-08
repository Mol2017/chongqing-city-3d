"""Modern towers, L5 shapes that follow a plan outline. Each takes the outline as a list of xy
points (or a shapely polygon, e.g. `b.zone(name).polygon` or `zone.inset(d)`) and returns a mesh
for `b.add(...)`. Use them when no L4 skill fits: a facade on part of a height, a screen on a
custom outline.
"""
from cityagent.sdk import *
from cityagent.skills.modern_common import *


def shape_wall_ribbons(points=((-10, -6), (10, -6), (10, 6), (-10, 6)), bands=((1.0, 3.0), (4.6, 6.6)), proud=0.08,
                       simplify=0.05):
    """Ribbon glazing hugging every wall of a plan, curved parts included: one flat quad per wall
    segment per (z0, z1) band, standing `proud` m off the wall. Cost: 2 triangles per segment per band."""
    m = _ribbons(_as_poly(points), [tuple(bd) for bd in bands], proud, simplify)
    if m is None:
        raise ValueError("shape_wall_ribbons: no band with a positive height")
    return m


def shape_wall_fins(points=((-10, -6), (10, -6), (10, 6), (-10, 6)), z0=0.0, z1=12.0, spacing=3.0, depth=0.3,
                    width=0.2):
    """Vertical fins from z0 to z1 about every `spacing` m round a plan: long walls are divided
    evenly (a fin at each end), curves get one fin per `spacing` of arc. Cost: 8 triangles per fin."""
    walls = Zone("_", _as_poly(points), z0, z1).edges(min_length=0.3, simplify=0.05)
    return merge([_fin(e, u, z0, z1, depth, width) for e, u in _stations(walls, spacing)])


def shape_wall_ring(points=((-10, -6), (10, -6), (10, 6), (-10, 6)), thickness=0.4, z0=0.0, height=1.2):
    """Hollow ring wall following a plan outline, `thickness` m deep, from z0 up `height`: parapets,
    screens, balustrades, copings, kerbs. Cost: 8 triangles per outline corner."""
    return _ring_wall(_as_poly(points), thickness, z0, height)
