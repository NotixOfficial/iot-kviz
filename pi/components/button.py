import threading
import time

from logger import log


class Button:
    def __init__(self, name, settings, GPIO, publisher, player, callback):
        self.name = name
        self.pin = settings['pin']
        self.period = settings['period']
        self.debounce = settings['debounce']
        self.GPIO = GPIO
        self.publisher = publisher
        self.player = player
        self.callback = callback
        self.manual = threading.Event()
        GPIO.setup(self.pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

    def press(self):
        # pritisak iz konzole ili od simuliranog igraca, obradi ga nit dugmeta
        self.manual.set()

    def is_pressed(self):
        if self.manual.is_set():
            self.manual.clear()
            return True
        # pull-up otpornik drzi pin na HIGH, a pritisnuto dugme ga spaja na masu
        return self.GPIO.input(self.pin) == self.GPIO.LOW

    def run(self, stop_event):
        was_pressed = False
        last_change = 0
        # stanje dugmeta se cita u petlji, na svaki period
        while not stop_event.is_set():
            pressed = self.is_pressed()
            # prebrza promena je treperenje kontakta, pa se preskace
            if pressed != was_pressed and time.time() - last_change > self.debounce:
                was_pressed = pressed
                last_change = time.time()
                self.changed(pressed)
            time.sleep(self.period)

    def changed(self, pressed):
        log(self.name, 'pritisnuto' if pressed else 'pusteno')
        self.publisher.send('dugme', self.name, {'value': int(pressed)})
        if pressed:
            self.callback(self.player)
