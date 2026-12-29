import queue

from logger import log

# NEC kodovi tastera, isti kao na vezbama samo bez cifre 3 na pocetku, jer decode preskace zaglavlje
CODES = {
    0x00ff6897: '1', 0x00ff9867: '2', 0x00ffb04f: '3',
    0x00ff30cf: '4', 0x00ff18e7: '5', 0x00ff7a85: '6',
    0x00ff10ef: '7', 0x00ff38c7: '8', 0x00ff5aa5: '9',
    0x00ff42bd: '*', 0x00ff4ab5: '0', 0x00ff52ad: '#',
    0x00ff629d: 'UP', 0x00ffa857: 'DOWN', 0x00ff22dd: 'LEFT',
    0x00ffc23d: 'RIGHT', 0x00ff02fd: 'OK'
}


def decode(frame, threshold):
    # poruka ima 67 impulsa: zaglavlje (9 ms i 4.5 ms), 32 bita po dva impulsa i kraj
    if frame is None or len(frame) != 67:
        return None
    code = 0
    for level, width in frame[3::2]:
        # duga pauza (1687 us) je 1, a kratka (562 us) je 0
        bit = 1 if width > threshold else 0
        code = code * 2 + bit
    return CODES.get(code)


class IRReceiver:
    def __init__(self, name, settings, GPIO, publisher, callback):
        self.name = name
        self.pin = settings['pin']
        self.period = settings['period']
        self.threshold = settings['threshold_us']
        self.keys = settings['keys']
        self.GPIO = GPIO
        self.publisher = publisher
        self.callback = callback
        self.manual = queue.Queue()
        GPIO.setup(self.pin, GPIO.IN)

    def press(self, key):
        # taster iz konzole ili od simuliranog igraca, moze i slovo odgovora
        for number, letter in self.keys.items():
            if key == letter:
                key = number
        if key in CODES.values():
            self.manual.put(key)
        else:
            print(f'Nema tastera {key}, postoje: {" ".join(CODES.values())}')

    def read_key(self):
        if not self.manual.empty():
            return self.manual.get()
        # simulator vraca sve impulse jedne poruke, ili None ako nista ne stigne
        frame = self.GPIO.capture_pulses(self.pin, timeout=self.period)
        return decode(frame, self.threshold)

    def run(self, stop_event):
        while not stop_event.is_set():
            key = self.read_key()
            if key is not None:
                self.received(key)

    def received(self, key):
        letter = self.keys.get(key)
        log(self.name, f'taster {key}' + (f', odgovor {letter}' if letter else ''))
        self.publisher.send('ir', self.name, {'value': key})
        if letter:
            self.callback(letter)
