"""Tests against fake pages created in this process (never the real game pages).

Run: python -m unittest discover -s tests
"""
import csv
import io
import math
import mmap
import os
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from acr_shm import NotRunning, Reader, layout, pose_from_contact_points  # noqa: E402
from acr_shm import __main__ as cli  # noqa: E402

NAMES = {"physics": "acrshm_test_physics", "graphics": "acrshm_test_graphics", "static": "acrshm_test_static"}
WHEELS = (10.8, 0.3, 21.27, 9.2, 0.3, 21.27, 10.8, 0.3, 18.73, 9.2, 0.3, 18.73)   # FL FR RL RR, car facing +z


def put(mm, table, name, *values):
    off, st, kind, count = table[name]
    if kind == "s":
        mm[off:off + 2 * count] = values[0].encode("utf-16-le").ljust(2 * count, b"\0")
    else:
        st.pack_into(mm, off, *values)


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class ReaderTest(unittest.TestCase):
    def setUp(self):
        self.phys = mmap.mmap(-1, layout.PHYSICS_SIZE, tagname="Local\\" + NAMES["physics"])
        self.gfx = mmap.mmap(-1, layout.GRAPHICS_SIZE, tagname="Local\\" + NAMES["graphics"])
        self.stat = mmap.mmap(-1, layout.STATIC_SIZE, tagname="Local\\" + NAMES["static"])
        for m in (self.phys, self.gfx, self.stat):
            m[:] = bytes(len(m))
        put(self.phys, layout.PHYSICS, "packet_id", 7)
        put(self.phys, layout.PHYSICS, "gas", 0.75)
        put(self.phys, layout.PHYSICS, "gear", 3)
        put(self.phys, layout.PHYSICS, "rpm", 5400)
        put(self.phys, layout.PHYSICS, "speed_kmh", 72.0)
        put(self.phys, layout.PHYSICS, "velocity", 0.0, 0.0, 20.0)
        put(self.phys, layout.PHYSICS, "tyre_contact_point", *WHEELS)
        put(self.phys, layout.PHYSICS, "abs_vibration", 0.5)
        put(self.gfx, layout.GRAPHICS, "distance_traveled", 1234.5)
        put(self.gfx, layout.GRAPHICS, "player_car_id", 42)
        ids = [0] * 60
        ids[2] = 42
        put(self.gfx, layout.GRAPHICS, "car_id", *ids)
        xyz = [0.0] * 180
        xyz[6:9] = (10.0, 0.3, 20.0)
        put(self.gfx, layout.GRAPHICS, "car_coordinates", *xyz)
        put(self.stat, layout.STATIC, "car_model", "Test Car R2")
        put(self.stat, layout.STATIC, "track", "Test Stage")
        self.r = Reader(names=NAMES)

    def tearDown(self):
        self.r.close()
        for m in (self.phys, self.gfx, self.stat):
            m.close()

    def test_layout(self):
        self.assertEqual(layout.PHYSICS_USED, 800)
        self.assertEqual(layout.PHYSICS["tyre_contact_point"][0], 420)
        self.assertEqual(struct.calcsize("<60i"), 240)
        self.assertEqual(layout.GRAPHICS["car_id"][0], 256 + 720)

    def test_physics(self):
        p = self.r.physics()
        self.assertEqual(p.packet_id, 7)
        self.assertAlmostEqual(p.gas, 0.75)
        self.assertEqual((p.gear, p.rpm), (3, 5400))
        self.assertEqual(p.gear_name, "2")
        self.assertAlmostEqual(p.speed, 20.0, places=4)
        self.assertEqual(p["velocity"], (0.0, 0.0, 20.0))
        self.assertAlmostEqual(p.abs_vibration, 0.5)
        self.assertEqual(len(p.as_dict()), len(layout.PHYSICS))
        with self.assertRaises(AttributeError):
            p.no_such_field

    def test_pose(self):
        ps = self.r.physics().pose
        self.assertAlmostEqual(ps.x, 10.0, places=4)
        self.assertAlmostEqual(ps.z, 20.0, places=4)
        self.assertAlmostEqual(ps.wheelbase, 2.54, places=4)
        self.assertAlmostEqual(ps.fz, 1.0, places=5)
        self.assertAlmostEqual(ps.yaw, math.pi / 2, places=5)
        self.assertIsNone(pose_from_contact_points((0.0,) * 12))
        self.assertIsNone(pose_from_contact_points((math.nan,) * 12))

    def test_graphics_static(self):
        g = self.r.graphics()
        self.assertAlmostEqual(g.distance_traveled, 1234.5)
        x, y, z = g.player_position
        self.assertAlmostEqual(x, 10.0)
        self.assertAlmostEqual(z, 20.0)
        s = self.r.static()
        self.assertEqual((s.car_model, s.track), ("Test Car R2", "Test Stage"))

    def test_poll_and_frames(self):
        self.assertIsNotNone(self.r.poll())
        self.assertIsNone(self.r.poll())
        put(self.phys, layout.PHYSICS, "packet_id", 8)
        self.assertEqual(self.r.poll().packet_id, 8)
        self.assertLess(self.r.age(), 1.0)
        self.assertEqual(list(self.r.frames(timeout=0.05)), [])

    def test_cli(self):
        out = io.StringIO()
        with redirect_stdout(out):
            cli.cmd_dump(self.r, type("A", (), {"page": "physics"}))
            cli.cmd_fields(None, type("A", (), {"page": "graphics"}))
        self.assertIn('"speed_kmh": 72.0', out.getvalue())
        self.assertIn("distance_traveled", out.getvalue())
        self.assertEqual(cli.columns(["gas", "velocity"]), ["gas", "velocity_0", "velocity_1", "velocity_2"])
        with self.assertRaises(SystemExit):
            cli.columns(["nope"])

    def test_record(self):
        path = os.path.join(tempfile.mkdtemp(), "out.csv")
        r, phys = self.r, self.phys

        def frames(timeout=None, idle=0.0):          # three packets 0.1 s apart
            for i in range(3):
                put(phys, layout.PHYSICS, "packet_id", 100 + i)
                p = r.physics()
                p.t = 10.0 + 0.1 * i
                yield p
        r.frames = frames
        with redirect_stdout(io.StringIO()):
            cli.cmd_record(r, type("A", (), {"out": path, "hz": 0.0, "seconds": 0.0, "fields": "speed_kmh,velocity"}))
        with open(path, encoding="utf-8") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[0], ["t", "packet_id", "speed_kmh", "velocity_0", "velocity_1", "velocity_2",
                                   "x", "y", "z", "yaw", "distance_traveled"])
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[2][0], "0.1000")
        self.assertEqual(rows[1][6], "10.000")
        self.assertEqual(rows[1][-1], "1234.50")


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class MissingTest(unittest.TestCase):
    def test_not_running(self):
        with self.assertRaises(NotRunning):
            Reader(names={"physics": "acrshm_test_missing"})


if __name__ == "__main__":
    unittest.main()
