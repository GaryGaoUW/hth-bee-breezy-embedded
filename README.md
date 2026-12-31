# Bee-Breezy

An autonomous air-purifying robot built in 2 days on a **Raspberry Pi 4B** for ecobee's Hack the Hive hackathon (Award Winner: **Special Mentions - Best Collaboration Effort** & **Biggest Lesson Learned**).

<p align="center">
  <img src="docs/bee-breezy-hero.jpg" width="420" alt="Finished Bee-Breezy robot">
</p>

## What It Does

- **Patrols on its own:** Uses a USB camera and lightweight OpenCV floor detection (~18 FPS on a Pi 4B) to avoid obstacles without LiDAR or cloud latency.
- **Detects bad air in real time:** Reads PM1/2.5/4/10, CO₂, temperature, and humidity every second from a Sensirion SEN63C air sensor.
- **Stops and purifies:** When smoke or CO₂ crosses a threshold, it stops moving and spins up two 12 V fans behind a carbon filter.
- **Explains what happened:** Captures a photo and sends it to the cloud backend (Firestore + Gemini), which pushes a plain-English diagnosis to the phone app. Once the air clears, it resumes patrolling.

<p align="center">
  <img src="docs/bee-breezy-ai-alert.png" width="480" alt="App screenshot with robot photo and AI air-quality explanation">
</p>

## Awards

Recognized at ecobee Hack the Hive Season 16 (11-member team):

- **Special Mentions — Best Collaboration Effort**
- **Special Mentions — Biggest Lesson Learned**

<p align="center">
  <img src="docs/bee-breezy-awards.png" width="480" alt="Hack the Hive S16 Award Winners: Special Mentions for Best Collaboration Effort and Biggest Lesson Learned">
</p>

## Build & Hardware

Everything runs directly on one **Raspberry Pi 4B (2 GB)** — no secondary microcontroller required.

| Part | What We Used |
|---|---|
| Compute | Raspberry Pi 4B (2 GB) |
| Vision | 3 MP 110° USB webcam |
| Drive | 4WD TT motor chassis + L298N motor driver |
| Purifier | 2x 12 V 8025 fans + carbon filter + second L298N |
| Air Sensor | Sensirion SEN63C (I2C, salvaged from an IKEA ALPSTUGA) |
| Power | 5 V/3 A USB-C for the Pi + 12 V USB-C PD for motors and fans |

<p align="center">
  <img src="docs/bee-breezy-wiring.jpg" width="45%" alt="Internal wiring with Raspberry Pi 4B, dual L298N drivers, power bank, and fan">
  <img src="docs/bee-breezy-3d-print.jpg" width="45%" alt="3D printing the yellow bee head enclosure">
</p>

## How It Navigates

Instead of heavy neural networks that run too slowly on a Pi 4B CPU, Bee-Breezy combines Canny edges with a learned floor-color model to measure how much open floor lies ahead, then uses a **peek-and-go** loop: drive forward while the path is clear, stop if blocked, peek left and right to find an opening, or back up and try again.

![Floor-scan navigation explained](docs/nav_explained.png)

## Project Structure

- `vision/server.py` — Web UI (`:8000`) with live video, manual drive, fan controls, and tuning sliders
- `vision/floor_nav.py` — Floor-scan + floor-color obstacle detection (OpenCV)
- `vision/pilot.py` — Peek-and-go navigation state machine
- `vision/motors.py` — Smooth PWM motor & fan control (`lgpio`) with watchdog and E-stop
- `vision/sen63c.py` — Pure-Python I2C driver for the SEN63C air sensor
- `vision/beebreezy_bridge.py` — Connects the robot to the Firestore/Gemini backend
- `vision/camera.py`, `vision/bumpers.py` — Threaded camera capture (with auto-reconnect) and virtual bumpers
- `scripts/`, `logs/` — Hardware bench tests and demo-day logs

## Quick Start

```bash
# On Raspberry Pi
sudo apt install -y git python3-opencv python3-numpy python3-flask python3-lgpio v4l-utils i2c-tools
git clone https://github.com/GaryGaoUW/hth-bee-breezy-embedded.git
cd hth-bee-breezy-embedded
python3 vision/server.py --drive gpio
```

Then open `http://<pi-ip>:8000` in a browser (motors stay off until you press **START**; press **Space** anytime for E-stop).  
To test on a laptop without a robot: `pip install -r requirements.txt && python vision/server.py --drive dry`.

## Challenges & What We'd Improve Next

1. **Smoke-seeking pivot:** We originally planned two MQ-135 smoke sensors (left and right) to steer toward the strongest smoke source. They reacted too weakly to smoke, so we switched to a single IKEA SEN63C that triggers purification in place whenever readings cross a threshold.
2. **Slow 3D printing:** Slicing the bee shell at fine detail took way too long — we finished assembling the robot ~30 minutes before the demo. Next time: print hackathon shells with coarser, faster draft settings.
3. **Environment-sensitive vision:** Global edge and floor-color thresholds still need manual tuning in each new room and can over- or under-detect depending on lighting and floor texture. Next time: use locally adaptive vision or add simple ToF/ultrasonic range sensors.
4. **No IMU or wheel encoders:** Without a gyro/accelerometer or encoders, turns rely on timed motor estimates and manual tuning. Next time: add a 6-axis IMU and encoders for reliable turns.
5. **Fixed camera angle:** The camera mount could not be adjusted easily on site. Next time: use a flexible gooseneck mount to quickly tune angle and height.
6. **Pi 4B compute limits:** Staying near 20 FPS on a Pi 4B 2 GB CPU only leaves room for lightweight edge-based CV. Next time: use a faster board (Pi 5, Jetson, or an NPU) to run learned depth or segmentation.
7. **Low FPS & motion blur:** Around 18 FPS with a standard webcam caused heavy motion blur while moving, which confused obstacle detection and forced pause-and-check stops. Next time: use a higher-FPS or global-shutter camera with short manual exposure.
