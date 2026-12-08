"""Car position and direction from the tyre contact points.

The contact points are world coordinates of the four tyres in the order FL, FR, RL, RR (x, y, z each;
y is up). Position and direction taken from them do not depend on the sign convention of the
``heading`` field and they agree with the graphics page coordinates to about 0.1 m.
"""
import math
from collections import namedtuple

Pose = namedtuple("Pose", "x y z fx fz yaw wheelbase")
Pose.__doc__ = """Car pose in world coordinates.

x, y, z    middle of the wheelbase [m] (y is up; the ground plane is x, z)
fx, fz     unit vector pointing forward in the ground plane
yaw        atan2(fz, fx) [rad]
wheelbase  distance between the axle midpoints in the ground plane [m]
"""


def pose_from_contact_points(cp, min_wheelbase=1.5, max_wheelbase=4.5):
    """Return a Pose, or None when the contact points are not usable.

    The game zeroes the contact points while wheels are off the ground (jumps, car on its roof), so
    None is a normal result there, not an error.
    """
    if len(cp) != 12 or not all(math.isfinite(v) for v in cp):
        return None
    fx, fy, fz = (cp[0] + cp[3]) * 0.5, (cp[1] + cp[4]) * 0.5, (cp[2] + cp[5]) * 0.5
    rx, ry, rz = (cp[6] + cp[9]) * 0.5, (cp[7] + cp[10]) * 0.5, (cp[8] + cp[11]) * 0.5
    dx, dz = fx - rx, fz - rz
    wb = math.hypot(dx, dz)
    if not min_wheelbase < wb < max_wheelbase:
        return None
    return Pose((fx + rx) * 0.5, (fy + ry) * 0.5, (fz + rz) * 0.5, dx / wb, dz / wb, math.atan2(dz, dx), wb)
