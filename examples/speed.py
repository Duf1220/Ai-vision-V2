"""Print speed, gear and position ten times a second.  Run: python examples/speed.py"""
import time

from acr_shm import NotRunning, Reader

try:
    reader = Reader()
except NotRunning:
    raise SystemExit("Start Assetto Corsa Rally and load a stage first.")

with reader:
    while True:
        p = reader.physics()
        pose = p.pose
        where = "x %.1f  z %.1f" % (pose.x, pose.z) if pose else "wheels off the ground"
        print("%5.1f km/h  gear %s  %s" % (p.speed_kmh, p.gear_name, where))
        time.sleep(0.1)
