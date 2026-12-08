"""Command line: python -m acr_shm {info,monitor,dump,fields,record}

  info                 car, track, versions and the measured update rate
  monitor              live view of the main values
  dump [PAGE]          one snapshot as JSON (physics, graphics or static; default physics)
  fields [PAGE]        names of the described fields
  record OUT.csv       write a CSV until Ctrl+C  [--hz 50] [--seconds N] [--fields a,b,c]
"""
import argparse
import csv
import json
import sys
import time

from . import NotRunning, Reader
from .reader import Graphics, Physics, Static

PAGES = {"physics": Physics, "graphics": Graphics, "static": Static}
DEFAULT_FIELDS = "speed_kmh,gas,brake,steer_angle,gear,rpm,velocity,g_force,slip_ratio"


def cmd_info(r, a):
    s = r.static()
    print("car:   ", s.car_model or "-")
    print("track: ", s.track or "-")
    print("shared memory version:", s.sm_version or "-", "  game version:", s.ac_version or "-")
    n, t0 = 0, time.perf_counter()
    for _ in r.frames(timeout=1.0):
        n += 1
        if time.perf_counter() - t0 >= 1.0:
            break
    dt = time.perf_counter() - t0
    print("physics packets: %.0f per second" % (n / dt) if n else
          "physics packets: none (the game is paused, in a menu or loading)")


def cmd_monitor(r, a):
    print("Ctrl+C to stop.")
    n, t0, rate = 0, time.perf_counter(), 0.0
    shown = 0.0
    while True:
        p = r.poll()
        now = time.perf_counter()
        if p is not None:
            n += 1
        else:
            time.sleep(0.0005)
        if now - t0 >= 1.0:
            rate, n, t0 = n / (now - t0), 0, now
        if now - shown >= 0.1:
            shown = now
            p = r.physics()
            g = r.graphics()
            ps = p.pose
            pos = "x %8.1f z %8.1f yaw %6.1f deg" % (ps.x, ps.z, ps.yaw * 57.29578) if ps else "pose n/a" + " " * 27
            sys.stdout.write("\r%5.1f km/h  gear %2s  rpm %5d  gas %3.0f%%  brake %3.0f%%  steer %+5.2f  %s  "
                             "dist %7.0f m  %3.0f Hz " % (p.speed_kmh, p.gear_name, p.rpm, p.gas * 100, p.brake * 100,
                                                         p.steer_angle, pos, g.distance_traveled, rate))
            sys.stdout.flush()


def cmd_dump(r, a):
    page = {"physics": r.physics, "graphics": r.graphics, "static": r.static}[a.page]()
    d = page.as_dict()
    if a.page == "physics":
        ps = page.pose
        d["pose"] = ps._asdict() if ps else None
    json.dump(d, sys.stdout, indent=1)
    print()


def cmd_fields(r, a):
    for name, (off, st, kind, count) in PAGES[a.page].FIELDS.items():
        kinds = {"i": "int32", "f": "float32", "s": "utf-16 string"}
        print("%-26s offset %4d  %s%s" % (name, off, kinds[kind], " x %d" % count if count > 1 else ""))


def columns(names):
    cols = []
    for name in names:
        if name not in Physics.FIELDS:
            raise SystemExit("unknown physics field: %s (see: python -m acr_shm fields)" % name)
        count = Physics.FIELDS[name][3]
        cols += [name] if count == 1 else ["%s_%d" % (name, i) for i in range(count)]
    return cols


def cmd_record(r, a):
    names = [n.strip() for n in a.fields.split(",") if n.strip()]
    head = ["t", "packet_id"] + columns(names) + ["x", "y", "z", "yaw", "distance_traveled"]
    step = 1.0 / a.hz if a.hz > 0 else 0.0
    rows, t0, nxt = 0, None, 0.0
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(head)
        print("recording to %s, Ctrl+C to stop" % a.out)
        try:
            for p in r.frames():
                if t0 is None:
                    t0 = p.t
                t = p.t - t0
                if a.seconds and t > a.seconds:
                    break
                if t < nxt:
                    continue
                nxt = t + step if step == 0.0 or t - nxt > step else nxt + step
                row = ["%.4f" % t, p.packet_id]
                for name in names:
                    v = p[name]
                    row += list(v) if isinstance(v, tuple) else [v]
                ps = p.pose
                row += ["%.3f" % ps.x, "%.3f" % ps.y, "%.3f" % ps.z, "%.5f" % ps.yaw] if ps else ["", "", "", ""]
                row.append("%.2f" % r.graphics().distance_traveled)
                w.writerow(row)
                rows += 1
        except KeyboardInterrupt:
            pass
    print("%d rows written" % rows)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="acr_shm", description="Assetto Corsa Rally telemetry reader")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info")
    sub.add_parser("monitor")
    for name in ("dump", "fields"):
        sp = sub.add_parser(name)
        sp.add_argument("page", nargs="?", default="physics", choices=sorted(PAGES))
    sp = sub.add_parser("record")
    sp.add_argument("out")
    sp.add_argument("--hz", type=float, default=50.0, help="rows per second, 0 = every physics packet")
    sp.add_argument("--seconds", type=float, default=0.0, help="stop after this time, 0 = until Ctrl+C")
    sp.add_argument("--fields", default=DEFAULT_FIELDS, help="comma separated physics fields")
    a = ap.parse_args(argv)
    if a.cmd == "fields":
        return cmd_fields(None, a)
    if a.cmd == "record":
        columns([n.strip() for n in a.fields.split(",") if n.strip()])
    try:
        r = Reader()
    except NotRunning:
        raise SystemExit("Assetto Corsa Rally shared memory not found. Start the game and load a stage.")
    with r:
        try:
            {"info": cmd_info, "monitor": cmd_monitor, "dump": cmd_dump, "record": cmd_record}[a.cmd](r, a)
        except KeyboardInterrupt:
            print()


if __name__ == "__main__":
    main()
