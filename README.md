# AI Vision V2 – Community Edition

An AI driver for **Assetto Corsa Rally**. It reads the game's telemetry, watches the screen and
drives the car through a virtual Xbox controller.

[![AI Vision v2: Škoda Fabia RS Rally2, Loutraki (Greece), 6:37.904](https://img.youtube.com/vi/xhcYPIQl7c0/hqdefault.jpg)](https://youtu.be/xhcYPIQl7c0)

*Video: AI Vision v2 on the Loutraki stage (Greece) in a Škoda Fabia RS Rally2.*

This page has two parts:

1. **[For users](#1-for-users-the-ai-driver)** – download the free build, install the virtual
   controller and let the AI drive.
2. **[For developers](#2-for-developers-the-telemetry-reader)** – `acr_shm`, the open-source
   telemetry reader the driver is built on.

The driver itself is closed source and comes as a ready-to-run build. The telemetry reader is open
source (MIT).

A fan project for offline driving. Please do not use it in online events or to post leaderboard
times. Not affiliated with the makers of the game.

---

## 1. For users: the AI driver

<img src="docs/window.png" alt="The program window" width="420">

The window is in Czech; the `README.txt` inside the download translates every button.

### What you need

- Windows 10 or 11, 64-bit, about 1 GB of free disk space
- Assetto Corsa Rally
- The ViGEmBus virtual controller driver (step 2)

No Python or other installation is needed.

### Step 1: download

Get `AI-Vision-V2-win64-v2.0.0.zip` from the
**[Releases](https://github.com/Duf1220/Ai-vision-V2/releases)** page and unzip the whole folder
somewhere you can write to (for example Documents, not "Program Files").

### Step 2: install the virtual controller (once)

The program steers through a virtual Xbox 360 controller. Windows needs the ViGEmBus driver for it.

1. Open the `driver` folder in the download and run `ViGEmBusSetup_x64.msi`. It is the original
   installer by Nefarius Software Solutions; you can also get it from the
   [ViGEmBus releases](https://github.com/nefarius/ViGEmBus/releases).
2. Confirm the administrator prompt and finish the installer. Restart Windows if it asks.

To remove it later: Windows Settings > Apps > "ViGEm Bus Driver" > Uninstall.

### Step 3: start the program

Double-click `AI Vision V2.bat`. Windows may ask for confirmation the first time because the
program is not signed. The badge in the top right corner must say **OVLADAČ PŘIPOJEN** (controller
connected). If it does not, the driver from step 2 is missing.

### Step 4: set up the game (once)

- **Settings > Inputs:** choose the gamepad as the active device, not the wheel.
- **Bindings:** steering = left stick, throttle = right trigger, brake = left trigger,
  handbrake = B. If the game wants you to move a control while binding, use the buttons at the
  bottom of the window (*Řízení vlevo / vpravo, Plyn, Brzda* = steer left / right, throttle,
  brake): click one, switch to the game within 5 seconds and click the item you are binding.
- Turn off steering smoothing, speed sensitivity and dead zones for the gamepad if the game allows.
- Use the automatic gearbox.
- Camera: bonnet or bumper view, always the same one. Run the game on the main monitor as a
  full-screen window.

The game listens to one device at a time: the one you touched last. If you drive to the start with
a wheel, stop, let go of the wheel and pedals, press START and click into the game.

### Step 5: drive

Two racing lines for the Škoda Fabia RS Rally2 are included: **loutraki_siroka** (Loutraki, Greece)
and **cwmbiga** (Cwmbiga, Wales).

1. Choose the line in *Etapa (stopa)* and keep *Jet po nahrané stopě* (drive the recorded line).
2. Press **START AUTOPILOT** or **F9**. You can press it while still in the game menu: the driver
   waits for the stage and leaves on the green light.
3. **F10** stops the driver at any time. **F8** hands the car over to you and back.

With *Učit se z jízdy* (learn from the run) ticked, the driver gets a little faster after every
clean run and slows down where it ran wide.

**What to expect.** With the unmodified game, the best recorded time of this build on Loutraki is
7:21.7. The 6:37.9 run in the video was driven with a modified car setup (more power and grip),
which is not part of the download.

### Other stages, other cars, driving by camera

The driver follows a line, so every stage needs one: record a reference run yourself, build the
line, calibrate the controller, start. Driving by camera without a line (*Jet podle obrazu*) uses a
network trained on the author's own driving, mostly on the two stages above; elsewhere expect it to
struggle until you record more driving and train it. The steps are in `README.txt` in the download.

### Good to know

- The driver stops by itself when the car is more than 7 m off the line, stands still for 5 s, the
  game is paused or the telemetry stops.
- The game is in early access. A game update can break the program.
- The build is free for personal, non-commercial use; see `LICENSE.txt` in the download.

---

## 2. For developers: the telemetry reader

`acr_shm` is a read-only reader of the game's shared memory in pure Python. No plugin, no bridge
program, no dependencies. It is the layer the AI driver stands on, published here under the MIT
licence.

- All 85 fields of the physics page (speed, pedals, steering, wheels, tyres, suspension, forces...)
- Session and position data from the graphics page, car and track names from the static page
- Car position and direction worked out from the tyre contact points
- A small command line tool: live monitor, JSON snapshot, CSV recorder

Windows only (that is where the game runs). Python 3.9 or newer.

The reader only **reads**: it sends no input and changes nothing in the game.

### Install

```
pip install git+https://github.com/Duf1220/Ai-vision-V2
```

or copy the `acr_shm` folder next to your script. There is nothing else to install.

### Use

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

### Command line

```
python -m acr_shm info                 car, track and the measured update rate
python -m acr_shm monitor              live view
python -m acr_shm dump physics         one snapshot as JSON (also: graphics, static)
python -m acr_shm fields physics       field names, offsets and types
python -m acr_shm record run.csv       CSV until Ctrl+C  [--hz 50] [--seconds 60] [--fields a,b,c]
```

`record` writes the time, the chosen physics fields, the pose (`x, y, z, yaw`) and the distance
travelled. `--hz 0` writes every physics packet.

### What the game really fills in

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

### Coordinates

The world has y pointing up, so the ground plane is x, z. `pose` gives the middle of the wheelbase,
a unit vector pointing forward (`fx`, `fz`), `yaw = atan2(fz, fx)` and the wheelbase. It is computed
from the contact points, so it does not depend on the sign convention of the `heading` field.

### Notes

- The game writes the pages without any lock. The reader re-reads a page when the packet id changed
  during the copy, which makes torn snapshots unlikely but not impossible.
- Please respect the rules of online events and leaderboards. Reading telemetry is common practice
  for dashboards, motion rigs and analysis; what you build on top of it is your responsibility.

### Tests

```
python -m unittest discover -s tests
```

The tests create their own fake pages under different names and never touch the game.

---

## Licence and credits

- The source code in this repository (`acr_shm`, tests, examples): MIT, see [LICENSE](LICENSE).
  Credits for the layout documentation are in [NOTICE.md](NOTICE.md).
- The AI driver build in Releases: free for personal, non-commercial use, closed source. Its
  licence and the list of third-party software are inside the download.

Not affiliated with or endorsed by Kunos Simulazioni, Supernova Games Studios or 505 Games.
