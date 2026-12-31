#!/usr/bin/env python3
# full_speed.py - 2 motors (L298N, ENA/ENB jumpers ON) + 2 fans (MOSFET modules) at 100%
#   Motor A: IN1=GPIO5,  IN2=GPIO6
#   Motor B: IN3=GPIO20, IN4=GPIO21
#   Fan 1:   SIG=GPIO16
#   Fan 2:   SIG=GPIO17
import sys
from time import sleep, monotonic
from gpiozero import Motor, PWMOutputDevice

motor_a = Motor(forward=5,  backward=6)
motor_b = Motor(forward=20, backward=21)
fan_1 = PWMOutputDevice(16, frequency=500)
fan_2 = PWMOutputDevice(17, frequency=500)

run_for = float(sys.argv[1]) if len(sys.argv) > 1 else None   # seconds, or None = until Ctrl+C

def all_off():
    motor_a.stop()
    motor_b.stop()
    fan_1.off()
    fan_2.off()

try:
    print("Fans on")
    fan_1.value = 1.0
    fan_2.value = 1.0
#    sleep(1)                       # stagger start so the supply isn't hit all at once

    print("Motors forward, full speed")
    motor_a.forward(1.0)
    motor_b.forward(1.0)

    start = monotonic()
    print("Running - Ctrl+C to stop" if run_for is None else f"Running for {run_for:.0f} s")
    while run_for is None or monotonic() - start < run_for:
        sleep(0.1)
except KeyboardInterrupt:
    pass
finally:
    all_off()
    print("All off")
