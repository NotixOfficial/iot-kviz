# Prazna zamena za RPi.GPIO kad je "gpio": false u settings.json.
# Program tada radi bez rpi-sim simulatora, a dugmad i daljinski
# koriste se iz konzole ili ih pritiskaju simulirani igraci.

import time

LOW, HIGH = 0, 1
OUT, IN = 0, 1
PUD_UP = 22


def setup(pin, direction, pull_up_down=None):
    pass


def input(pin):
    return HIGH


def output(pin, value):
    pass


def capture_pulses(pin, timeout):
    time.sleep(timeout)
    return None


def cleanup():
    pass


class PWM:
    def __init__(self, pin, frequency):
        pass

    def ChangeFrequency(self, frequency):
        pass

    def start(self, duty_cycle):
        pass

    def stop(self):
        pass
