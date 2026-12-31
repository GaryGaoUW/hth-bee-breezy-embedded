#!/usr/bin/env python3
# motors_test.py - test both motors on L298N, PWM on IN pins (ENA/ENB jumpers ON)
#   Motor A (left):  IN1=GPIO5,  IN2=GPIO6
#   Motor B (right): IN3=GPIO20, IN4=GPIO21
from gpiozero import Motor
from time import sleep

motor_a = Motor(forward=5,  backward=6)
motor_b = Motor(forward=20, backward=21)

for m in (motor_a, motor_b):
    m.forward_device.frequency = 1000      # smoother than default 100 Hz
    m.backward_device.frequency = 1000

def drive(left, right, secs, label):
    print(f"{label:<22} A={left:+.1f}  B={right:+.1f}")
    motor_a.value = left
    motor_b.value = right
    sleep(secs)

def stop(secs=1):
    motor_a.stop()
    motor_b.stop()
    sleep(secs)

try:
    # 1. each motor on its own
    drive(1, 0,    2, "Motor A forward");   stop()
    drive(-1, 0,   2, "Motor A backward");  stop()
    drive(0, 1,    2, "Motor B forward");   stop()
    drive(0, -1,   2, "Motor B backward");  stop()

    # 2. both together
    print("Both forward, ramping up")
    for s in range(0, 101, 10):
        motor_a.value = motor_b.value = s / 100
        sleep(0.2)
    sleep(1); stop()

    drive(-0.5, -0.5, 2, "Both backward");    stop()
    drive(0.5, -0.5,  2, "Spin right");       stop()
    drive(-0.5, 0.5,  2, "Spin left");        stop()
    drive(0.7, 0.4,   2, "Curve right");      stop()
    drive(0.4, 0.7,   2, "Curve left");       stop()
finally:
    motor_a.stop()
    motor_b.stop()
    print("Stopped")
