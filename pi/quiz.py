import random
import threading
import time

from logger import log
from questions import answers_text

# Stanja igre:
#   kraj       nema partije
#   pitanje    pitanje je na ekranu, ceka se zvucni signal
#   javljanje  posle signala, prvi koji pritisne dugme odgovara
#   odgovor    jedan igrac bira odgovor, dugmad su zakljucana
#   pauza      prikazuje se rezultat, dugmad su zakljucana


class GameStopped(Exception):
    # partija je prekinuta komandom stop ili gasenjem programa
    pass


class Quiz:
    def __init__(self, settings, questions, lcd, buzzer, rgb, publisher):
        self.name = 'KVIZ'
        self.settings = settings['quiz']
        self.players = settings['players']
        self.questions = questions
        self.lcd = lcd
        self.buzzer = buzzer
        self.rgb = rgb
        self.publisher = publisher

        self.state = 'kraj'
        self.game = None
        self.count = 0
        self.question = None
        self.blocked = []     # igraci koji nemaju pravo na trenutno pitanje
        self.player = None    # igrac koji odgovara
        self.signal_time = 0
        self.buzz_time = 0

        # lock stiti state, blocked, player i vremena, jer ih menjaju nit kviza
        # i niti dugmadi
        self.lock = threading.Lock()
        self.start_event = threading.Event()     # komanda start, vazi do kraja partije
        self.cancel_event = threading.Event()    # komanda stop ili gasenje programa
        self.signal_now = threading.Event()      # komanda signal
        self.shown = threading.Event()           # LCD ga postavi kad ispise celo pitanje

    # Metode koje pozivaju druge niti: konzola i dugmad

    def start_game(self, count):
        if self.start_event.is_set():
            log(self.name, 'partija je vec u toku')
            return
        self.count = count
        self.cancel_event.clear()
        self.start_event.set()

    def stop_game(self):
        self.cancel_event.set()

    def give_signal(self):
        # signal odmah, bez cekanja na ispis pitanja i bez pauze
        self.signal_now.set()
        self.shown.set()

    def button_pressed(self, player):
        # pod lock-om je samo provera i promena stanja, a ispis i slanje su posle
        with self.lock:
            if self.state == 'kraj':
                return
            if player in self.blocked or self.state in ('odgovor', 'pauza'):
                status = 'zakljucano'
            elif self.state == 'pitanje':
                self.blocked.append(player)
                status = 'prerano'
            else:
                # prvi koji udje ovde menja stanje, pa je za ostale zakljucano
                self.state = 'odgovor'
                self.player = player
                self.buzz_time = time.time()
                status = 'prihvaceno'

        fields = {'status': status}
        if status == 'prihvaceno':
            reaction = round(self.buzz_time - self.signal_time, 3)
            fields['vreme_reakcije'] = reaction
            log(self.name, f'{player}: prvi pritisak, reakcija {reaction} s')
        elif status == 'prerano':
            log(self.name, f'{player}: pritisak pre signala, nema pravo na ovo pitanje')
        else:
            log(self.name, f'{player}: dugme je zakljucano')
        self.publisher.send('javljanje', self.name, fields, self.tags(player))

    # Tok partije, radi ga nit kviza

    def run(self, stop_event):
        while not stop_event.is_set():
            if not self.start_event.wait(0.2):
                continue
            try:
                self.play_game()
            except GameStopped:
                log(self.name, 'partija je prekinuta')
                self.lcd.show('Partija je', 'prekinuta')
                self.rgb.set_color('ugasena')
            self.set_state('kraj')
            self.start_event.clear()

    def set_state(self, state):
        with self.lock:
            self.state = state

    def pause(self, seconds):
        if self.cancel_event.wait(seconds):
            raise GameStopped()

    def wait_event(self, event, seconds):
        # samo event.wait(seconds) ne bi primetio komandu stop, pa cekamo u malim koracima
        end = time.time() + seconds
        while not event.is_set() and time.time() < end:
            self.pause(0.02)

    def wait_while(self, state, seconds):
        # ceka da dugme promeni stanje, najduze zadati broj sekundi
        end = time.time() + seconds
        while self.state == state and time.time() < end:
            self.pause(0.02)

    def play_game(self):
        self.game = time.strftime('%Y-%m-%d %H:%M:%S')
        log(self.name, f'partija {self.game}, igraci: {", ".join(self.players)}')
        questions = random.sample(self.questions, self.count)
        for number, question in enumerate(questions, start=1):
            log(self.name, f'pitanje {number}/{self.count} ({question["kategorija"]}): {question["pitanje"]}')
            self.play_question(question)
        log(self.name, 'kraj partije')

    def play_question(self, question):
        self.question = question
        self.blocked = []
        self.show_question()
        # signal ide tek kad celo pitanje predje preko ekrana (najduze 60 s)
        self.wait_event(self.shown, 60)
        # pauza je nasumicna, da igraci ne bi unapred znali trenutak signala
        self.wait_event(self.signal_now, random.uniform(*self.settings['signal_delay']))
        self.wait_buzz()
        self.show_correct_answer()

    def show_question(self):
        self.signal_now.clear()
        self.rgb.set_color('zuta')
        self.shown = self.lcd.show(self.question['pitanje'], answers_text(self.question))
        self.set_state('pitanje')

    def wait_buzz(self):
        # vraca False ako se niko ne javi
        with self.lock:
            allowed = len(self.blocked) < len(self.players)
            if allowed:
                self.state = 'javljanje'
                self.signal_time = time.time()
        if not allowed:
            log(self.name, 'niko nema pravo na ovo pitanje')
            return False
        self.buzzer.play('signal')
        self.rgb.set_color('plava')
        log(self.name, 'signal, igraci mogu da se jave')
        self.wait_while('javljanje', self.settings['buzz_limit'])
        with self.lock:
            nobody = self.state == 'javljanje'
            if nobody:
                self.state = 'pauza'
        if nobody:
            log(self.name, 'niko se nije javio')
            self.buzzer.play('kraj_vremena')
            return False
        return True

    def show_correct_answer(self):
        self.set_state('pauza')
        letter = self.question['tacan']
        text = f'{letter}: {self.question["odgovori"][letter]}'
        log(self.name, f'tacan odgovor je {text}')
        self.rgb.set_color('ugasena')
        self.lcd.show('Tacan odgovor:', text)
        self.pause(self.settings['pause'])

    # Pomocna metoda, pozivaju je i niti dugmadi

    def tags(self, player):
        return {
            'partija': self.game,
            'igrac': player,
            'pitanje': self.question['pitanje'],
            'kategorija': self.question['kategorija']
        }
