# Bee-Breezy Embedded – Autonomous Air-Purifying Robot

Autonomous 4WD air-purifying rover built on a **Raspberry Pi 4B (2 GB)** for ecobee's Hack the Hive S16 hackathon. It patrols indoor spaces using classical OpenCV obstacle avoidance (~18 FPS), monitors air quality in real time with a Sensirion SEN63C I2C sensor, stops to run dual carbon-filter fans when readings cross thresholds, and syncs telemetry, photos, AI explanations, and remote commands with the cloud backend.

- **Raspberry Pi 4B (2 GB)**: vision (`OpenCV`), peek-and-go navigation, direct GPIO/PWM motor & fan control (`lgpio`), pure-Python SEN63C I2C driver, Flask live-tuning UI, and HTTP bridge to the cloud backend (no external MCU needed).
- **Hardware**: 3 MP 110° USB UVC camera (`1024x768` MJPG downscaled to `320x240`), 4WD TT motor chassis on L298N #1, 2x 8025 12 V fans + carbon filter on L298N #2, Sensirion SEN63C (salvaged from an IKEA ALPSTUGA), separate 5 V/3 A Pi power and 12 V USB-C PD power for motors/fans with common ground.

## Repository Layout

| Path | Purpose |
|---|---|
| `vision/server.py` | Flask `:8000` server: live JPEG stream, `/status`, `/snapshot.jpg`, `/photo.jpg`, live sliders + `SAVE` (`params.json`), START/STOP/MANUAL/LEARN FLOOR/FAN, E-stop, Pi under-voltage monitor |
| `vision/floor_nav.py` | Perception: Canny edges + CIE Lab Mahalanobis floor model, trapezoid corridor, blank/motion/sharpness metrics, EMA + hysteresis |
| `vision/pilot.py` | Peek-and-go navigation state machine (`SETTLE`/`MOVE`, `FWD`/`PEEK`/`BACK`/`HALT`) + legacy continuous mode |
| `vision/motors.py` | 50 Hz `Drive` ramp loop, `L298N` lgpio soft PWM, reverse dwell (`0.15 s`), watchdog (`0.3 s`), open-loop heading integrator, `Fan`, `--drive gpio\|dry` |
| `vision/sen63c.py` | Pure-Python Linux `i2c-dev` SEN63C driver (CRC-8) + 1 Hz `AirMonitor` with reconnect/reset |
| `vision/beebreezy_bridge.py` | Embedded bridge for `ecobee/hth-bee-breezy`: 1 Hz status sync, remote commands, auto-purify, and `/photo.jpg` camera patch |
| `vision/camera.py` | Background capture thread (`V4L2`/`MSMF`), `1024x768` anti-crop, `BUFFERSIZE=1`, auto-reopen via `/dev/v4l/by-id`, `.avi` replay |
| `vision/bumpers.py` | Optional GPIO pull-up limit switches (`Bumpers`) or camera-based `VirtualBumpers` (contact + stuck) |
| `vision/motor_test.py` | Motor bench test using `motors.py` (`lgpio`) |
| `scripts/motor.py`, `full_speed.py` | Early `gpiozero` bench scripts (motor sweep & 100% load test used during power/PD debugging) |
| `docs/nav_explained.png` | Diagram of floor-scan perception and corridor thresholds |
| `logs/nav_server.log`, `beebreezy.log` | Archived demo-day navigation and backend bridge logs |

## Pi Setup

```bash
sudo apt install -y git python3-opencv python3-numpy python3-flask python3-lgpio v4l-utils i2c-tools
git clone https://github.com/GaryGaoUW/hth-bee-breezy-embedded.git
```

## Laptop Setup (for Development / Replay)

```bash
pip install -r requirements.txt
python vision/server.py --drive dry            # then open http://localhost:8000
python vision/server.py --src 1 --drive dry    # if the USB camera isn't camera 0
```

Develop on the laptop, then `git pull` on the Pi and run with `--drive gpio`.

## Vision (No Robot Needed)

```bash
cd hth-bee-breezy-embedded
python3 vision/server.py                       # live camera
python3 vision/server.py --record run1.avi     # also record raw frames
python3 vision/server.py --src run1.avi        # replay a recording
```

Open `http://<pi-ip>:8000` in a browser. The left panel shows free floor (green), the perspective corridor (magenta), `ignore_top` (orange), live dashed `GO` / `STOP` / `PEEK GO` lines, and the decision (`F`/`L`/`R`/`B`); the right panel shows edges (white), non-floor pixels (red), and the floor reference strip (yellow).

Use the sliders to tune live and press **SAVE** to persist non-default values to `vision/params.json` (auto-loaded on restart):

- Raise `canny_lo`/`canny_hi` until floor texture disappears while obstacles remain.
- Set `ignore_bottom` if the robot's own chassis is visible at the bottom, and `ignore_top` (default `60` px) to ignore distant background objects.
- Adjust `forward_frac` (default `0.35`) and `stop_frac` (default `0.85`) against the live corridor lines; press **LEARN FLOOR** (or **START**) while facing clear floor to re-fit the Lab floor model.
- Smoothing (`smooth_alpha = 0.4`, `hysteresis = 0.05`, `turn_margin = 15`, `hold_frames = 3`) prevents single noisy frames from twitching commands.

## How the Navigation Works

![Floor-scan navigation explained](docs/nav_explained.png)

## Driving the Motors (Pi GPIO → L298N)

Wiring (BCM numbers): left wheels (2 motors in parallel) on OUT1/OUT2 with `ENA=12 IN1=5 IN2=6`, right wheels on OUT3/OUT4 with `ENB=13 IN3=20 IN4=26`. **Remove the ENA/ENB jumpers** and connect Pi GND to L298N GND.

```bash
python3 vision/motor_test.py                   # wheels-off-ground motor sanity check
python3 vision/server.py --drive gpio          # real motors + fans + virtual bumpers + SEN63C
python vision/server.py --src 1 --drive dry    # simulate on a laptop (no GPIO)
```

Motors stay stopped until you press **START** on the web page. **STOP** or the space bar stops them immediately. They also stop if vision stalls for `0.3 s` (`watchdog_s`), on Pi under-voltage (`vcgencmd get_throttled`), or when the process exits (`atexit`/`SIGTERM`).

- **Speed & ramping:** `max_speed` (default `0.30`) caps forward speed; auto speed scales proportionally from `min_auto` (`0.35`) at `forward_frac` up to `max_speed` at `full_frac` (`0.60`). Non-zero speeds map linearly to 1 kHz PWM `min_duty..max_duty` (`0.30..0.60` on a 12 V supply) in a decoupled 50 Hz loop with soft acceleration (`accel = 1.5`), fast braking (`decel = 5.0`), and a `0.15 s` zero-speed dwell before reversing direction.
- **Peek-and-go (default):** drives forward continuously (up to `forward_max = 3.0 s`) while clear and brakes on 2 raw frames below `stop_frac × GO`. When blocked, it settles (`0.6 s`, discarding the first `0.2 s`), then peeks left and right using open-loop integrated wheel heading (`peek_time = 0.5 s` ≈ 45°, then opposite, then `2x` and `3x` wider), stopping early if 2 sharp frames (Laplacian variance ≥ `0.35 ×` still sharpness) exceed `peek_good × GO`. Marginal passable directions are remembered; if none is clear, it backs up (`0.35 s`) and re-peeks. Halts after `max_peeks` (`3`) unproductive rounds, `max_recoveries` (`4`) consecutive contacts/stucks, or Pi under-voltage. **Do not run on a table or near stairs**: the camera cannot detect drop-offs.
- **Bumpers:** `--bumpers virtual` (default) infers contact (`near_frac >= 0.50` of the front strip is non-floor) and stuck (9-frame rolling median `motion < 2.5` for `0.6 s` after `0.5 s` arming, or `tiny` image change `< 2.0` across 3 forward drives / a peek turn). Real pull-up switches: `--bumpers 17,27,22`.
- **Manual driving:** press **MANUAL**, then hold the UI arrows or arrow keys / WASD (re-sent every `120 ms`; stops after `0.6 s` timeout on release or disconnect). Manual mode disables `bump_guard` so the operator has full authority.
- **Calibration:** adjust `trim` if the robot drifts while driving straight; set `invert_left` or `invert_right` if a side spins backward.

**First run:** lift the robot so the wheels are off the ground, and keep a hand on the 12 V power switch.

## Air Sensor (SEN63C, e.g. from IKEA ALPSTUGA)

Pure-Python Linux `i2c-dev` driver in `vision/sen63c.py` (ported from Sensirion's drivers, no external packages, per-word CRC-8). Wiring to the Pi header: SDA → pin 3 (GPIO2), SCL → pin 5 (GPIO3), VDD → 3.3 V (pin 1), GND → pin 6. Enable I2C (`dtparam=i2c_arm=on`).

```bash
/usr/sbin/i2cdetect -y 1          # sensor appears at 0x6b
python3 vision/sen63c.py          # print readings once per second
```

The server reads it automatically (`--air auto`), displays PM1/PM2.5/PM4/PM10, CO₂, RH, and temperature in the web UI, logs readings every 30 s, and auto-resets if no data arrives for 10 s (hot-plug recovery). CO₂ needs ~1 minute to settle after power-up.

## Fans

Fans run on L298N #2: GPIO18 (pin 12) → ENA + ENB, IN1/IN3 hard-wired to the board's 5 V, IN2/IN4 → GND (prevents reverse spin in software), fans on OUT1/OUT2 and OUT3/OUT4. The server drives them at 1 kHz PWM (`--fan-pin 18`, `min_level = 30%` startup floor) with OFF / 50% / 100% buttons or `POST /fan?level=0..100`. `PURIFY` runs fans at 100%, `STOP` turns them off, and exit handlers zero PWM on shutdown.

## BeeBreezy Backend (Firestore, Photos, AI)

The app backend (`ecobee/hth-bee-breezy`) runs alongside the nav server on the Pi. `vision/beebreezy_bridge.py` implements its `REAL_SERIAL_MODULE` contract (`on_reading`, `send_command`, `send_setting`) over local HTTP (`127.0.0.1:8000`) and monkey-patches the backend's `Camera` on import to fetch full-resolution `1024x768` frames from `/photo.jpg` (since only one process can own the V4L2 camera).

Setup on the Pi (once): clone the backend to `~/hth-bee-breezy`, create `.venv`, install requirements, place `service-account.json`, and configure `.env`:

```bash
SERIAL_MODE=real
REAL_SERIAL_MODULE=beebreezy_bridge
SENSOR_PROFILE=pm
BEE_SENSOR=pm
FIRESTORE_DATABASE=hth-bee-breezy
# Optional auto-PURIFY triggers (defaults shown; 0 = disabled)
BRIDGE_PURIFY_PM1=25  BRIDGE_PURIFY_PM25=25  BRIDGE_PURIFY_PM4=40  BRIDGE_PURIFY_PM10=50
BRIDGE_PURIFY_CO2=2000
BRIDGE_PURIFY_MIN_S=20  BRIDGE_PURIFY_CLEAR_S=10
```

Start the backend (with `vision/server.py --drive gpio` already running):

```bash
cd ~/hth-bee-breezy && set -a && . ./.env && set +a
PYTHONPATH=~/hth-bee-breezy-embedded/vision nohup .venv/bin/python -m backend.main > ~/beebreezy.log 2>&1 &
.venv/bin/python scripts/acceptance.py      # PASS = readings reaching Firestore
```

**Auto-purify loop:** while patrolling, if ANY metric (PM1/2.5/4/10 or CO₂) crosses its trigger, the robot stops, runs the fan at 100%, captures `/photo.jpg`, uploads the photo + Gemini explanation to Firestore, and resumes patrolling once the triggering metrics stay below 60% of their threshold for `BRIDGE_PURIFY_CLEAR_S` (after at least `BRIDGE_PURIFY_MIN_S`). Supported app commands: `START`, `STOP`, `MANUAL_PURIFY`, `MANUAL_DRIVE`, `FAN`, `SET_SPEED`, `AUTO_PURIFY`, `LEARN_FLOOR`, `DIAGNOSE`.

## Challenges & Future Improvements

1. **Smoke-seeking pivot (dual MQ-135 → single SEN63C):** The original concept paired visual obstacle avoidance with two left/right MQ-135 smoke sensors so the robot could steer up the concentration gradient toward the pollution source. In practice the MQ-135s reacted weakly and inconsistently to smoke, so we pivoted to a single digital SEN63C salvaged from an IKEA ALPSTUGA for real-time threshold detection (report + stop and purify in place). *Next:* multi-point or directional fast-response PM/VOC sensing if active source-seeking is revisited.
2. **Slow 3D printing & tight assembly timeline:** Printing the shell at a fine layer resolution took far too long, pushing assembly to ~30 minutes before the demo (though the final enclosure looked great). *Next:* use coarser draft print profiles for hackathon enclosures and freeze mechanical fit earlier.
3. **Environment-sensitive CV & no local adaptation:** Global Canny edge thresholds and a single floor color model still require substantial manual slider tuning per room/floor; global thresholds either over-trigger on textured floors or miss low-contrast obstacles and cannot adapt locally across regions of the frame. *Next:* spatially adaptive perception, lightweight learned segmentation, or fusing ToF/ultrasonic/LiDAR range sensors.
4. **No IMU or wheel encoders:** Without an accelerometer/gyroscope or odometry, turning and obstacle detours rely on open-loop motor-time integration plus manual `peek_time` and `trim` tuning, which drifts with floor friction and battery voltage. *Next:* add a 6-axis IMU + wheel encoders for closed-loop heading and distance control.
5. **Fixed camera mount:** Camera height and pitch were fixed and hard to tweak on site, even though tilt strongly affects perspective scaling and floor glare. *Next:* use a flexible gooseneck / adjustable camera mount for quick field alignment.
6. **Raspberry Pi 4B (2 GB) compute ceiling:** Staying near ~20 FPS on a Pi 4B CPU leaves headroom only for lightweight classical CV (Canny + Lab statistics); heavier models like MiDaS depth (~1.4 FPS) cannot run in real time. *Next:* upgrade to higher-compute edge hardware (e.g. Pi 5, Jetson Orin Nano, or an NPU accelerator) for neural depth/segmentation.
7. **Low FPS & motion blur while moving:** At ~18 FPS with an auto-exposure rolling-shutter webcam, motion blur during driving and pivoting severely degraded obstacle perception (requiring 0.6 s settle stops and Laplacian sharpness gating). *Next:* use a higher-FPS, global-shutter or manual short-exposure camera alongside faster compute.
