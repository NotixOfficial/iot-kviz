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
        self.points = {player: 0 for player in self.players}
        self.question = None
        self.blocked = []     # igraci koji nemaju pravo na trenutno pitanje
        self.player = None    # igrac koji odgovara
        self.answer = None
        self.signal_time = 0
        self.buzz_time = 0
        self.answer_time = 0

        # lock stiti state, blocked, player, answer i vremena, jer ih menjaju
        # nit kviza, niti dugmadi i nit daljinskog
        self.lock = threading.Lock()
        self.start_event = threading.Event()     # komanda start, vazi do kraja partije
        self.cancel_event = threading.Event()    # komanda stop ili gasenje programa
        self.signal_now = threading.Event()      # komanda signal
        self.shown = threading.Event()           # LCD ga postavi kad ispise celo pitanje

    # Metode koje pozivaju druge niti: konzola, dugmad i daljinski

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

    def answer_received(self, letter):
        with self.lock:
            # taster vazi samo dok neko odgovara
            if self.state == 'odgovor':
                self.state = 'pauza'
                self.answer = letter
                self.answer_time = time.time() - self.buzz_time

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
        # ceka da dugme ili daljinski promeni stanje, najduze zadati broj sekundi
        end = time.time() + seconds
        while self.state == state and time.time() < end:
            self.pause(0.02)

    def play_game(self):
        self.game = time.strftime('%Y-%m-%d %H:%M:%S')
        self.points = {player: 0 for player in self.players}
        log(self.name, f'partija {self.game}, igraci: {", ".join(self.players)}')
        self.send_points()
        questions = random.sample(self.questions, self.count)
        for number, question in enumerate(questions, start=1):
            log(self.name, f'pitanje {number}/{self.count} ({question["kategorija"]}): {question["pitanje"]}')
            self.play_question(question)
        self.show_winner()

    def play_question(self, question):
        self.question = question
        self.blocked = []
        first = True
        while len(self.blocked) < len(self.players):
            self.show_question()
            if first:
                # prvi signal ide tek kad celo pitanje predje preko ekrana (najduze 60 s)
                self.wait_event(self.shown, 60)
                first = False
            # pauza je nasumicna, da igraci ne bi unapred znali trenutak signala
            self.wait_event(self.signal_now, random.uniform(*self.settings['signal_delay']))
            if not self.wait_buzz():
                break
            if self.wait_answer():
                return
            # odgovor nije tacan, pa ostali mogu ponovo da se jave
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

    def wait_answer(self):
        # vraca True ako je odgovor tacan
        self.rgb.set_color('ljubicasta')
        self.lcd.show(f'{self.player} odgovara', answers_text(self.question))
        self.wait_while('odgovor', self.settings['answer_limit'])
        with self.lock:
            late = self.state == 'odgovor'
            if late:
                # vreme je isteklo, posle ovoga daljinski vise ne vazi
                self.state = 'pauza'
                self.answer = None
                self.answer_time = time.time() - self.buzz_time
        correct = self.answer == self.question['tacan']
        points = self.count_points(correct)
        self.points[self.player] += points
        self.show_result(correct, points)
        self.send_points()
        if not correct:
            self.blocked.append(self.player)
        self.pause(self.settings['pause'])
        return correct

    def count_points(self, correct):
        if not correct:
            return -self.settings['points_wrong']
        # sto je odgovor brzi, veci je dodatak na osnovne poene
        speed = 1 - self.answer_time / self.settings['answer_limit']
        return self.settings['points_correct'] + round(self.settings['points_speed'] * speed)

    def show_result(self, correct, points):
        if self.answer is None:
            text = 'Isteklo vreme!'
            self.buzzer.play('kraj_vremena')
        elif correct:
            text = 'Tacno!'
        else:
            text = 'Netacno!'
        self.rgb.set_color('zelena' if correct else 'crvena')
        self.lcd.show(text, f'{self.player}: {self.points[self.player]} ({points:+d})')
        log(self.name, f'{self.player}, odgovor {self.answer or "-"} za {self.answer_time:.2f} s: {text} {points:+d}')
        self.publisher.send('odgovor', self.name, {
            'izabrani': self.answer or '-',
            'tacan': int(correct),
            'vreme_reakcije': round(self.buzz_time - self.signal_time, 3),
            'vreme_odgovora': round(self.answer_time, 3),
            'poeni': points
        }, self.tags(self.player))

    def show_correct_answer(self):
        self.set_state('pauza')
        letter = self.question['tacan']
        text = f'{letter}: {self.question["odgovori"][letter]}'
        log(self.name, f'tacan odgovor je {text}')
        self.rgb.set_color('ugasena')
        self.lcd.show('Tacan odgovor:', text)
        self.pause(self.settings['pause'])

    def show_winner(self):
        ranking = self.ranking()
        best = ranking[0][1]
        winners = [player for player, points in ranking if points == best]
        if len(winners) == 1:
            title = f'Pobednik: {winners[0]}'
        else:
            title = f'Nereseno: {", ".join(winners)}'
        table = ' '.join(f'{place}.{player} {points}' for place, (player, points) in enumerate(ranking, start=1))
        log(self.name, f'{title} ({table})')
        self.lcd.show(title, table)
        self.buzzer.play('pobeda')
        self.rgb.play_victory()
        self.pause(self.settings['pause'])

    def send_points(self):
        # ukupni poeni svih igraca, za rang listu i kretanje poena
        for player, points in self.points.items():
            self.publisher.send('poeni', self.name, {'value': points}, {'partija': self.game, 'igrac': player})

    # Pomocne metode, pozivaju ih i druge niti (tags dugmad, a ranking konzola)

    def ranking(self):
        return sorted(self.points.items(), key=lambda item: item[1], reverse=True)

    def tags(self, player):
        return {
            'partija': self.game,
            'igrac': player,
            'pitanje': self.question['pitanje'],
            'kategorija': self.question['kategorija']
        }
