import queue

from logger import log

# melodija je niz (frekvencija u Hz, trajanje u sekundama), 0 je pauza
MELODIES = {
    'signal': [(880, 0.4)],
    'kraj_vremena': [(300, 0.2), (0, 0.1), (300, 0.2), (0, 0.1), (200, 0.5)],
    'pobeda': [(523, 0.15), (659, 0.15), (784, 0.15), (1047, 0.3), (784, 0.15), (1047, 0.6)]
}


class Buzzer:
    def __init__(self, name, settings, GPIO, publisher):
        self.name = name
        self.period = settings['period']
        self.publisher = publisher
        self.queue = queue.Queue()
        GPIO.setup(settings['pin'], GPIO.OUT)
        self.pwm = GPIO.PWM(settings['pin'], 440)

    def play(self, melody):
        # samo ostavlja melodiju u red, svira je nit buzzera
        self.queue.put(melody)

    def run(self, stop_event):
        while not stop_event.is_set():
            try:
                melody = self.queue.get(timeout=self.period)
            except queue.Empty:
                continue
            log(self.name, f'melodija {melody}')
            for frequency, duration in MELODIES[melody]:
                self.set_tone(frequency)
                # kao sleep, ali se prekida ako se program gasi
                if stop_event.wait(duration):
                    break
            self.set_tone(0)

    def set_tone(self, frequency):
        if frequency > 0:
            self.pwm.ChangeFrequency(frequency)
            self.pwm.start(50)
            log(self.name, f'ton {frequency} Hz')
        else:
            self.pwm.stop()
            log(self.name, 'iskljucen')
        self.publisher.send('buzzer', self.name, {'value': frequency})
