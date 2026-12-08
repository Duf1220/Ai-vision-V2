# AI Vision V2 – Community Edition

Telemetry reader for **Assetto Corsa Rally**: the open part of the AI Vision V2 project.

[![AI Vision v2: Škoda Fabia RS Rally2, Loutraki (Greece), 6:37.904](https://img.youtube.com/vi/xhcYPIQl7c0/hqdefault.jpg)](https://youtu.be/xhcYPIQl7c0)

*Video: AI Vision v2 drives the Loutraki stage (Greece) in a Škoda Fabia RS Rally2 in 6:37.904.*

The video shows the complete AI driver. The driver itself is not part of this repository. The
community edition publishes the layer everything else stands on: `acr_shm`, a read-only reader of the
game's shared memory in pure Python. No plugin, no bridge program, no dependencies.

- All 85 fields of the physics page (speed, pedals, steering, wheels, tyres, suspension, forces...)
- Session and position data from the graphics page, car and track names from the static page
- Car position and direction worked out from the tyre contact points
- A small command line tool: live monitor, JSON snapshot, CSV recorder

Windows only (that is where the game runs). Python 3.9 or newer.

It only **reads**: there are no driving aids, no input injection and nothing that changes the game.

## Install

```
pip install git+https://github.com/Duf1220/Ai-vision-V2
```

or copy the `acr_shm` folder next to your script. There is nothing else to install.

## Use

```python
from acr_shm import Reader, NotRunning

try:
    reader = Reader()
except NotRunning:
    raise SystemExit("Start the game and load a stage first.")

with reader:
    for p in reader.frames():              # one item per new physics packet (about 333 per second)
        print(p.speed_kmh, p.gear_name, p.gas, p.brake, p.steer_angle)
        pose = p.pose                      # None while the wheels are off the ground
        if pose:
            print(pose.x, pose.z, pose.yaw)
```

`reader.physics()`, `reader.graphics()` and `reader.static()` return a snapshot of a page at any
time. Fields are read by name, `p.rpm` or `p["rpm"]`; a field with several values gives a tuple
(`p.velocity`, `p.slip_ratio`, `p.tyre_contact_point`). `p.as_dict()` gives everything as a dict.

`reader.poll()` returns the physics page only if the game produced a new packet since the last call,
otherwise `None`. `reader.age()` tells how long ago that was.

## Command line

```
python -m acr_shm info                 car, track and the measured update rate
python -m acr_shm monitor              live view
python -m acr_shm dump physics         one snapshot as JSON (also: graphics, static)
python -m acr_shm fields physics       field names, offsets and types
python -m acr_shm record run.csv       CSV until Ctrl+C  [--hz 50] [--seconds 60] [--fields a,b,c]
```

`record` writes the time, the chosen physics fields, the pose (`x, y, z, yaw`) and the distance
travelled. `--hz 0` writes every physics packet.

## What the game really fills in

The layout is the one of Assetto Corsa Competizione with a few added physics fields, but AC Rally
does not fill everything. Checked in the game (early access, December 2026, gravel stages in Wales
and Greece, Skoda Fabia RS Rally2):

| Works | Notes |
|---|---|
| Update rate | about 333 physics packets per second while driving |
| `packet_id` | stands still in menus and while paused: `poll()` returns `None` there |
| `gas`, `brake`, `steer_angle`, `rpm`, `speed_kmh` | as expected; `steer_angle` reached about 0.76 at full lock with this car |
| `gear` | 0 = reverse, 1 = neutral, 2 = first gear. `gear_name` gives `R`, `N`, `1`... |
| `velocity` | world frame, m/s, matches the motion of the car |
| `tyre_contact_point` | world coordinates of the four tyres (FL, FR, RL, RR), y is up |
| `slip_ratio`, `current_max_rpm` | filled |
| `distance_traveled` (graphics) | filled, metres since the start of the stage |
| `car_coordinates` (graphics) | player's car position, agrees with the contact points to about 0.1 m |
| `car_model`, `track` (static) | filled |

| Does not work | Notes |
|---|---|
| `status` (graphics) | always 0, so it cannot tell replay / live / pause apart |
| `current_time_ms` (graphics) | always 0: there is no stage time in the shared memory |
| `brake_pressure` | always 0 |
| `tyre_contact_point` in the air | zero while wheels are off the ground or the car is on its roof, so `pose` is `None` |

Everything else is decoded according to the layout but has **not** been checked against the game.
If you verify a field, or find one that is wrong, please open an issue.

The player name fields of the static page are deliberately not read.

## Coordinates

The world has y pointing up, so the ground plane is x, z. `pose` gives the middle of the wheelbase,
a unit vector pointing forward (`fx`, `fz`), `yaw = atan2(fz, fx)` and the wheelbase. It is computed
from the contact points, so it does not depend on the sign convention of the `heading` field.

## Notes

- The game writes the pages without any lock. The reader re-reads a page when the packet id changed
  during the copy, which makes torn snapshots unlikely but not impossible.
- Please respect the rules of online events and leaderboards. Reading telemetry is common practice
  for dashboards, motion rigs and analysis; what you build on top of it is your responsibility.

## Tests

```
python -m unittest discover -s tests
```

The tests create their own fake pages under different names and never touch the game.

## Licence and credits

MIT, see [LICENSE](LICENSE). Credits for the layout documentation are in [NOTICE.md](NOTICE.md).
Not affiliated with or endorsed by Kunos Simulazioni, Supernova Games Studios or 505 Games.
