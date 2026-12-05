"""v4 axe flight: knocked out of MUTE's hands by the kojiri (B16, global 1038), spins up into the dusk sky (B17)
and lands in C01 at global 1110 exactly where the v3 axe came to rest (C01 frame 30)."""
import math
from mathutils import Matrix, Vector, Quaternion

KNOCK, LAND = 1038, 1110
APEX_Z = 11.0
SPINS = 3


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def flight(g, m_knock, m_land):
    """World matrix of the axe for KNOCK <= g <= LAND (ballistic centre, spin about the blade axis, then lands flat)."""
    t = (g - KNOCK) / float(LAND - KNOCK)
    t = min(max(t, 0.0), 1.0)
    l0, r0, _ = m_knock.decompose()
    l1, r1, _ = m_land.decompose()
    p = l0.lerp(l1, t)
    # parabola through l0 (t=0), apex at t=0.42, l1 (t=1)
    h0, h1 = l0.z, l1.z
    ta = 0.42
    a = (h0 - APEX_Z) / ta ** 2
    if t <= ta:
        z = APEX_Z + a * (t - ta) ** 2
    else:
        a2 = (h1 - APEX_Z) / (1 - ta) ** 2
        z = APEX_Z + a2 * (t - ta) ** 2
    p.z = z
    spin = Quaternion(Vector((1.0, 0.0, 0.0)), 2 * math.pi * SPINS * ease(t))
    q = r0.slerp(r1, ease(t)) @ spin
    return Matrix.Translation(p) @ q.to_matrix().to_4x4()
