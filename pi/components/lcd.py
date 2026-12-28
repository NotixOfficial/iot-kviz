import queue
import threading

from logger import log

WIDTH = 16
# toliko koraka tekst stoji na pocetku i na kraju, da moze da se procita
HOLD = 4

# LCD nema nasa slova
LATIN = str.maketrans({'č': 'c', 'ć': 'c', 'š': 's', 'ž': 'z', 'đ': 'dj',
                       'Č': 'C', 'Ć': 'C', 'Š': 'S', 'Ž': 'Z', 'Đ': 'Dj'})


def open_display(address):
    # isto kao na vezbama 3: PCF8574 je I2C modul na poledjini ekrana
    from lcd1602.PCF8574 import PCF8574_GPIO
    from lcd1602.Adafruit_LCD1602 import Adafruit_CharLCD
    mcp = PCF8574_GPIO(address)
    display = Adafruit_CharLCD(pin_rs=0, pin_e=2, pins_db=[4, 5, 6, 7], GPIO=mcp)
    mcp.output(3, 1)    # pozadinsko osvetljenje
    display.begin(16, 2)
    return display


def visible_part(text, step):
    # 16 znakova koji se vide u datom koraku skrolovanja
    extra = len(text) - WIDTH
    if extra <= 0:
        return text.ljust(WIDTH)
    # jedan krug: tekst stoji na pocetku, pomera se do kraja, pa stoji na kraju
    step = step % (extra + 2 * HOLD)
    if step < HOLD:
        position = 0
    elif step < HOLD + extra:
        position = step - HOLD
    else:
        position = extra
    return text[position:position + WIDTH]


class LCD:
    def __init__(self, name, settings, display, publisher):
        self.name = name
        self.period = settings['period']
        self.display = display    # None kad se radi bez simulatora
        self.publisher = publisher
        self.queue = queue.Queue()
        self.drawn = ['', '']

    def show(self, line1, line2=''):
        lines = [line1.translate(LATIN), line2.translate(LATIN)]
        # nit ekrana postavi ovaj dogadjaj kad se ceo tekst bar jednom vidi
        shown = threading.Event()
        self.queue.put((lines, shown))
        return shown

    def run(self, stop_event):
        lines, shown = ['', ''], threading.Event()
        step = 0
        while not stop_event.is_set():
            try:
                # dok nema novog teksta, na svaki period se pomera stari
                new_text = self.queue.get(timeout=self.period)
                shown.set()    # stari tekst je zamenjen, pa ga vise niko ne ceka
                lines, shown = new_text
                step = 0
                self.changed(lines)
            except queue.Empty:
                step += 1
            self.draw(lines, step)
            extra = max(len(line) for line in lines) - WIDTH
            if step >= HOLD + max(0, extra):
                shown.set()
        self.draw(['', ''], 0)

    def changed(self, lines):
        text = ' | '.join(lines)
        log(self.name, text)
        self.publisher.send('lcd', self.name, {'value': text})

    def draw(self, lines, step):
        if self.display is None:
            return
        for row in range(2):
            text = visible_part(lines[row], step)
            # ispis reda traje oko 60 ms, pa pisemo samo red koji se promenio
            if text != self.drawn[row]:
                self.display.setCursor(0, row)
                self.display.message(text)
                self.drawn[row] = text
