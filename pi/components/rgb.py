import queue

from logger import log

# boja -> vrednosti za crveni, zeleni i plavi pin
COLORS = {
    'ugasena': (0, 0, 0),
    'crvena': (1, 0, 0),
    'zelena': (0, 1, 0),
    'plava': (0, 0, 1),
    'zuta': (1, 1, 0),
    'ljubicasta': (1, 0, 1),
    'tirkizna': (0, 1, 1),
    'bela': (1, 1, 1)
}

VICTORY = ['crvena', 'zuta', 'zelena', 'tirkizna', 'plava', 'ljubicasta'] * 2 + ['zelena']


class RGB:
    def __init__(self, name, settings, GPIO, publisher):
        self.name = name
        self.pins = settings['pins']
        self.period = settings['period']
        self.GPIO = GPIO
        self.publisher = publisher
        self.queue = queue.Queue()
        for pin in self.pins:
            GPIO.setup(pin, GPIO.OUT)

    def set_color(self, color):
        self.queue.put([color])

    def play_victory(self):
        self.queue.put(VICTORY)

    def run(self, stop_event):
        while not stop_event.is_set():
            try:
                colors = self.queue.get(timeout=self.period)
            except queue.Empty:
                continue
            for color in colors:
                self.write(color)
                # kod niza boja svaka svetli jedan period
                if len(colors) > 1 and stop_event.wait(self.period):
                    break
        self.write('ugasena')

    def write(self, color):
        for pin, value in zip(self.pins, COLORS[color]):
            self.GPIO.output(pin, value)
        log(self.name, color)
        self.publisher.send('rgb', self.name, {'value': color})
